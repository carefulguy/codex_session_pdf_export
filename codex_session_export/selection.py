"""Select Codex messages using local calendar dates."""
import os
import re
from datetime import date, datetime
from pathlib import Path


def local_time(timestamp):
    if not timestamp:
        return None
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone()


def options(parser):
    source = parser.add_mutually_exclusive_group()
    source.add_argument("session", nargs="?", type=Path, help="One Codex JSONL or Markdown (.md, .markdown) file")
    source.add_argument("--latest", action="store_true", help="Most recently modified session")
    source.add_argument("--all-sessions", action="store_true", help="Merge sessions in timestamp order")
    parser.add_argument("--sessions-dir", type=Path,
                        default=Path(os.getenv("CODEX_HOME", "~/.codex")).expanduser() / "sessions",
                        help="Search this folder recursively instead of the Codex sessions folder")
    parser.add_argument("--today", action="store_true", help="Only messages dated today in local time")
    for bound in ("from", "to"):
        parser.add_argument(f"--{bound}-date", type=date.fromisoformat, metavar="YYYY-MM-DD",
                            help=f"Include messages {bound} this local date, inclusive")
    parser.add_argument("--table-of-contents", "--toc", action="store_true",
                        help="Add a linked list of prompts or Markdown headings and PDF page numbers")


def select(args, reader):
    first, last = args.from_date, args.to_date
    if args.today:
        if first or last:
            raise ValueError("Use --today or a date range, not both")
        first = last = date.today()
    if first and last and first > last:
        raise ValueError("--from-date must be on or before --to-date")
    if args.session:
        files = [args.session.expanduser()]
    else:
        if not (args.latest or args.all_sessions or first or last):
            raise ValueError("Specify a file, --latest, --all-sessions or a date filter")
        files = sorted(args.sessions_dir.expanduser().rglob("*.jsonl"))
        if not files:
            raise ValueError(f"No JSONL files in {args.sessions_dir}")
        if args.latest:
            files = [max(files, key=lambda path: path.stat().st_mtime_ns)]

    merged = not (args.session or args.latest)
    stem = "codex_sessions" if merged else files[0].stem
    if first or last:
        stem += "_" + (str(first) if first == last else f"{first or 'start'}_to_{last or 'end'}")
    turns = []
    for index, path in enumerate(files, 1):
        for role, body, when in reader(path, args.progress):
            if not when and (first or last):
                continue
            if first and when.date() < first or last and when.date() > last:
                continue
            turns.append((role, body, when, index))
    if merged:
        turns.sort(key=lambda turn: turn[2].timestamp() if turn[2] else float("inf"))
    if not turns:
        raise ValueError("No matching messages. Date filters require timestamped records.")
    return turns, Path(stem + ".pdf")


def contents(turns):
    entries = []
    for number, (role, body, _, _) in enumerate(turns, 1):
        if role == "user":
            title = " ".join(body.split())
            if len(title) > 100:
                title = title[:97].rstrip() + "…"
            title = re.sub(r"([\\\[\]_*~`<>^$])", r"\\\1", title)
            entries.append(f"- [{number} · {title}](#codex-message-{number})")
    if not entries:
        return []
    return ["::: {.contents}\n# Prompts\n\n" + "\n".join(entries) + "\n:::"]
