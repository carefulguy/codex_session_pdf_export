"""Recover boundaries in exported Markdown without interpreting raw HTML."""
import re
import sys

ACTIVITY = re.compile(r"^<details>\s*<summary>[^\n]*(?:previous messages?|thought|explored|reasoning)", re.I | re.M)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
JOINED = re.compile(r"(?<=\S)(`{3,}(?:text|plaintext|mermaid|flowchart|graph)?)[ \t]*$", re.I)


def activity_end(lines, start):
    """Only drop balanced disclosures. Quoted activity can contain nested logs."""
    depth = 0
    for index in range(start, len(lines)):
        for tag in re.findall(r"</?details>", lines[index], re.I):
            depth += -1 if tag.startswith("</") else 1
            if depth == 0:
                return index + 1
    return start


def finish_equation(lines, start, closing):
    """Mark a truncated term instead of guessing its missing characters."""
    formula = "\n".join(lines[start:])
    missing = formula.count("{") - formula.count("}")
    if missing >= 0:
        lines.extend([r"\ldots" + "}" * missing, closing])
    else:
        lines[start - 1:] = ["```text", formula, "```"]
    lines.extend(["", "*Equation incomplete in the source Markdown.*", ""])
    print("Incomplete equation before a diagram. Check the source Markdown.", file=sys.stderr)


def prepare(text, chat=False):
    lines = text.splitlines()
    output = []
    index = 0
    fence = None
    closing = None
    while index < len(lines):
        line = lines[index]
        index += 1
        if fence:
            if re.fullmatch(r" {0,3}" + fence[1][0] + "{" + str(len(fence[1])) + r",}\s*", line):
                fence = None
            elif (chat and fence[2].strip() in ("text", "plaintext")
                  and re.search(r"[^`]\x60$", line) and line.count("`") == 1
                  and index < len(lines) and not lines[index].strip()
                  and any(c in "\n".join(output[fence_start:]) for c in "│▼─")):
                output.extend([line[:-1] + "…", fence[1], ""])
                fence = None
                print("Recovered a truncated diagram in the source Markdown.", file=sys.stderr)
                continue
            output.append(line)
            continue

        if chat and ACTIVITY.match(line):
            end = activity_end(lines, index - 1)
            if end >= index:
                index = end
                output.append("")
                continue

        joined = JOINED.search(line)
        if joined and (closing or line[:joined.start()].endswith((r"\]", "$$"))):
            output.append(line[:joined.start()])
            line = joined[1]
            if closing and output[-1].rstrip().endswith(closing):
                closing = None

        fence = FENCE.match(line)
        if fence:
            if closing:
                finish_equation(output, equation_start, closing)
                closing = None
            fence_start = len(output)
        elif closing and line.rstrip().endswith(closing):
            closing = None
        elif line.strip() in (r"\[", "$$"):
            closing = r"\]" if line.strip() == r"\[" else "$$"
            equation_start = len(output) + 1

        if chat and line.startswith(">"):
            output.extend(["", "::: {.user-prompt}", "**User prompt**", ""])
            while True:
                output.append(re.sub(r"^> ?", "", line))
                if index >= len(lines) or not lines[index].startswith(">"):
                    break
                line = lines[index]
                index += 1
            output.extend(["", ":::", ""])
        else:
            output.append(line)
    return "\n".join(output)
