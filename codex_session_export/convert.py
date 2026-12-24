"""Convert a Markdown document or Codex JSONL conversation to PDF."""
import argparse
from .chatgpt import ACTIVITY, prepare
from .selection import contents, local_time, options, select
import html
import json
import re
import subprocess
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})([^\n]*)\n(.*?)^ {0,3}\1[ \t]*$", re.M | re.S)
ARROW = re.compile(r"\s*(?:--?>|→|⇒|⟶)\s*")
MATH = re.compile(r"""(`+[^`\n]+`+)|\$\$(.+?)\$\$|\\\[(.+?)\\\]|\\\((.+?)\\\)|(?<![\\$])\$(?!\s)([^$\n]+?)(?<!\s)\$| (\\begin\{(align\*?|equation\*?|gather\*?|multline\*?|aligned)\}.+?\\end\{\7\})""", re.S | re.X)


def read_session(path, progress):
    # A rollout can record the same text as both an event and a response.
    responses, events = [], []
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except ValueError:
                if not line.endswith("\n"):
                    print(f"Skipping incomplete last record in {path}", file=sys.stderr)
                    break
                raise ValueError(f"{path}:{number} is not valid JSON") from None
            payload = record.get("payload") or {}
            kind = payload.get("type")
            if record.get("type") == "event_msg" and kind in ("user_message", "agent_message"):
                target = events
                role = "user" if kind == "user_message" else "assistant"
                body = payload.get("message", "")
            elif record.get("type") == "response_item" and kind == "message":
                target = responses
                role = payload.get("role")
                body = "\n".join(part["text"] for part in payload.get("content", [])
                                 if part.get("type") in ("input_text", "output_text"))
            else:
                continue
            if role not in ("user", "assistant") or not body.strip():
                continue
            if not progress and payload.get("phase") == "commentary":
                continue
            if body.lstrip().startswith(("<environment_context>", "# AGENTS.md instructions", "<turn_aborted>")):
                continue
            target.append((role, body.strip("\n"), local_time(record.get("timestamp"))))
    return responses or events


def messages(path, progress):
    return [(role, text) for role, text, _ in read_session(path, progress)]


def chart(text):
    """Accept explicit edges, short label chains and vertical arrow diagrams."""
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    if not lines:
        return
    if re.match(r"^(?:graph|flowchart)\s+(?:TD|TB|LR|RL|BT)\b", lines[0]):
        return text.strip()
    if all(re.fullmatch(r"[\w]+(?:\[.*?\])?\s*-->\s*(?:\|.*?\|)?[\w]+(?:\[.*?\])?;?", s) for s in lines):
        return "flowchart TD\n" + "\n".join(lines)
    vertical = any(re.fullmatch("[↓▼vV]", line) for line in lines)
    if vertical:
        sequence = [s for s in lines if not re.fullmatch("[|│]+", s)]
        if len(sequence) % 2 == 0 or not all(re.fullmatch("[↓▼vV]", s) for s in sequence[1::2]):
            return
        lines = [" → ".join(sequence[::2])]
    labels = {}
    edges = []
    for line in lines:
        parts = ARROW.split(line)
        if len(parts) < 2 or any(not re.fullmatch(r"[\w][\w /()&.,:+-]{0,48}", part) for part in parts):
            return
        ids = [labels.setdefault(label, f"N{len(labels)}") for label in parts]
        edges.append(" --> ".join(ids))
    direction = "TD" if vertical or len(lines) > 1 else "LR"
    nodes = [f'{key}["{label}"]' for label, key in labels.items()]
    return "\n".join([f"flowchart {direction}", *nodes, *edges])


def normalize(text):
    """Keep programming examples literal. Promote only standalone diagram/math blocks."""
    def paragraphs(chunk):
        for block in re.split(r"\n[ \t]*\n", chunk.strip("\n")):
            if not block:
                continue
            graph = chart(block)
            if graph:
                yield "diagram", graph
            elif re.match(r"^(?:\\\[|\$\$|\\begin\{)", block):
                yield "text", block
            elif re.match(r"^[\w\\{}^_() ]+\s*=", block) and re.search(r"\\[a-zA-Z]+", block):
                yield "text", "$$\n" + block + "\n$$"
            else:
                yield "text", block
    start = 0
    for match in FENCE.finditer(text):
        yield from paragraphs(text[start:match.start()])
        language, body = match[2].strip().lower(), match[3].strip("\n")
        if language == "mermaid":
            yield "diagram", body
        elif language in ("math", "latex", "tex"):
            yield "text", body if MATH.fullmatch(body.strip()) else "$$\n" + body + "\n$$"
        elif language in ("", "text", "plaintext") and chart(body):
            yield "diagram", chart(body)
        else:
            yield "code", match[0]
        start = match.end()
    yield from paragraphs(text[start:])


def run(command, source):
    return subprocess.run(command, input=source, text=True, capture_output=True, check=True).stdout


def conversation_sections(turns):
    multiple = len({turn[3] for turn in turns}) > 1
    for number, (role, body, when, session_id) in enumerate(turns, 1):
        heading = f"## {number} · {role.capitalize()}"
        if when:
            heading += f" · {when:%Y-%m-%d %H:%M %Z}"
        if multiple:
            heading += f" · Session {session_id}"
        yield heading + f" {{#codex-message-{number}}}", body


def read_markdown(args):
    if args.today or args.from_date or args.to_date or args.progress:
        raise ValueError("Date filters and --progress apply only to Codex sessions.")
    source = args.session.expanduser()
    text = source.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError(f"Empty Markdown document: {source}")
    mode = getattr(args, "chatgpt", None)
    if mode is None:
        mode = bool(ACTIVITY.search(text) and re.search(r"^> ", text, re.M))
    return prepare(text, chat=mode)


def render_html(markdown, include_headings=False):
    command = ["pandoc", "-f", "markdown-raw_html-raw_tex-tex_math_dollars-implicit_figures",
               "-t", "html5", "--no-highlight"]
    if include_headings:
        command.extend(["--toc", "--toc-depth=6", "--template", str(HERE / "document.html")])
    return run(command, markdown)


def export(args):
    from weasyprint import HTML, CSS
    from weasyprint.urls import URLFetchingError
    from weasyprint.urls import URLFetcher
    document = args.session and args.session.suffix.lower() in (".md", ".markdown")
    if document:
        source = read_markdown(args)
        default_output = Path(args.session.stem + ".pdf")
        turns = []
    else:
        turns, default_output = select(args, read_session)
    pdf = args.output or default_output
    if pdf.suffix.lower() != ".pdf":
        raise ValueError("Output must end in .pdf")
    assets = pdf.parent / (pdf.stem + "_assets")
    assets.mkdir(parents=True, exist_ok=True)
    equations, markdown, printable = [], [], []
    count = 0

    def remember_math(match):
        if match[1]:
            return match[0]
        source = next(value for value in match.groups()[1:6] if value)
        display = not (match[4] or match[5])
        if display and r"\\" in source and r"\begin" not in source:
            source = r"\begin{aligned}" + source + r"\end{aligned}"
        equations.append((source.strip(), display, match[0]))
        return f"CODEXMATHPLACE{len(equations)}END"

    if args.table_of_contents and not document:
        index = contents(turns)
        markdown.extend(index)
        printable.extend(index)
    sections = [(None, source)] if document else conversation_sections(turns)
    for heading, body in sections:
        if heading:
            markdown.append(heading)
            printable.append(heading)
        for kind, value in normalize(body):
            if kind == "diagram":
                count += 1
                diagram = assets / f"flow-{count}.png"
                command = ["mmdc", "-i", "-", "-o", str(diagram), "-s", "2"]
                if args.puppeteer:
                    command += ["-p", str(args.puppeteer)]
                markdown.append("```mermaid\n" + value + "\n```")
                try:
                    run(command, value)
                    printable.append(f"![Flowchart {count}](<{diagram.resolve().as_uri()}>)")
                except (OSError, subprocess.CalledProcessError) as error:
                    print(f"Flowchart {count} retained as text: {getattr(error,'stderr',error)}", file=sys.stderr)
                    printable.append("```text\n" + value + "\n```")
            else:
                markdown.append(value)
                printable.append(MATH.sub(remember_math, value) if kind == "text" else value)
    # An input document may already be the PDF's same-stem Markdown file.
    if not document:
        pdf.with_suffix(".md").write_text("\n\n".join(markdown)+"\n", encoding="utf8")
    body = render_html("\n\n".join(printable), document and args.table_of_contents)
    if equations:
        requests = [(source, display) for source, display, _ in equations]
        images = json.loads(run(["node",str(HERE/"math.cjs")],json.dumps(requests)))
        for i, (svg, (_, display, original)) in enumerate(zip(images, equations), 1):
            if not svg:
                print(f"Equation {i} retained as text", file=sys.stderr)
                replacement = "<code>" + html.escape(original) + "</code>"
            else:
                path = assets / f"math-{i}.svg"
                path.write_text(svg)
                style = "display" if display else "inline"
                replacement = f'<img class="{style}" src="{html.escape(path.resolve().as_uri())}">'
            body = body.replace(f"CODEXMATHPLACE{i}END", replacement)

    class LocalAssets(URLFetcher):
        def fetch(self, url, *args, **kwargs):
            if not url.startswith(assets.resolve().as_uri()+"/"):
                raise URLFetchingError("Only generated images are allowed")
            return super().fetch(url, *args, **kwargs)

    styles = [CSS(filename=HERE / "style.css")]
    if document:
        styles.append(CSS(string='@page { @top-left { content: none } }'))
    HTML(string=body, url_fetcher=LocalAssets()).write_pdf(pdf, stylesheets=styles)
    summary = "Markdown document" if document else f"{len(turns)} messages"
    print(f"{pdf}: {summary}, {count} charts, {len(equations)} formulas")


def check_dependencies():
    """Check the binaries used by the installed CLI, including the Node runtime."""
    for command in ("node", "pandoc", "mmdc"):
        if not shutil.which(command):
            raise ValueError(f"Missing {command}. Follow the installation steps in README.md.")
    version = run(["node", "--version"], "").strip().lstrip("v")
    if tuple(map(int, version.split(".")[:2])) < (22, 13):
        raise ValueError(f"Node {version} is too old. Run nvm install 22 and nvm use 22.")
    try:
        run(["node", str(HERE / "math.cjs")], "[]")
    except subprocess.CalledProcessError:
        raise ValueError("MathJax is unavailable. Run npm ci in the editable checkout.") from None
    try:
        import weasyprint
        from weasyprint.urls import URLFetcher
    except (ImportError, OSError) as error:
        raise ValueError("Install WeasyPrint 70 and its native libraries.") from error
    print(f"Node {version}, Pandoc, Mermaid CLI, MathJax and WeasyPrint {weasyprint.__version__} found.")
    print("Render the example to verify browser access.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options(parser)
    parser.add_argument("--chatgpt", action=argparse.BooleanOptionalAction, default=None,
                        help="Label quoted prompts and omit activity disclosures. Auto-detected for ChatGPT exports.")
    parser.add_argument("-o","--output",type=Path,help="PDF path. Only JSONL exports also write a Markdown file.")
    parser.add_argument("--progress",action="store_true",help="Include intermediate assistant updates")
    parser.add_argument("--puppeteer",type=Path,help="Optional browser configuration for Mermaid CLI")
    parser.add_argument("--check", action="store_true", help="Check rendering dependencies and exit")
    args = parser.parse_args()
    try:
        if args.check:
            check_dependencies()
        else:
            export(args)
    except subprocess.CalledProcessError as error:
        parser.error(f"{error.cmd[0]} failed. Run --check. {error.stderr[:400]}")
    except (ValueError, FileNotFoundError, ImportError) as error:
        parser.error(str(error))
