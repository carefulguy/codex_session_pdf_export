# Codex Session Export

Export a Codex conversation or a dated research journal to Markdown and PDF. The exporter combines local JSONL logs in chronological order, builds a linked prompt index and renders Mermaid diagrams and LaTeX equations. It runs locally without an API key.

[Sample PDF](examples/example.pdf) · [Markdown](examples/example.md) · [Synthetic input](examples/example.jsonl)

## Install from a checkout

The commands below target Ubuntu 24.04 or WSL with Ubuntu, Python 3.10+ and Node.js 22.13+ with npm. Run them from the repository root. If Node is older, use `nvm install 22` and `nvm use 22` first.

```bash
sudo apt update
sudo apt install python3-venv pandoc libpango-1.0-0 libpangoft2-1.0-0 fonts-dejavu-core
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
npm install -g @mermaid-js/mermaid-cli@12.2.0
codex-session-export --check
codex-session-export examples/example.jsonl --toc -o exports/demo.pdf
```

Keep the source checkout in place. The editable Python installation uses the MathJax package installed alongside it by npm. The same commands work with `python convert.py` in place of `codex-session-export`. Activate the Python environment in each new shell.

If Mermaid cannot find Chrome, install the browser using the Puppeteer version bundled with Mermaid.

```bash
"$(npm root -g)/@mermaid-js/mermaid-cli/node_modules/.bin/puppeteer" browsers install chrome-headless-shell
```

If your system already has a compatible browser, pass `--puppeteer browser.json` with its executablePath. Keep browser sandboxing enabled. Check the sample for two diagrams and an aligned equation. The dependency check tests binary availability and math loading. The sample exercises the actual browser.

## Convert existing Markdown to PDF

```bash
codex-session-export notes.md
codex-session-export report.markdown --toc -o exports/report.pdf
```

You can also run `python convert.py notes.md --toc`. Markdown input preserves the source file and skips conversation labels. The optional contents page links to document headings. The PDF defaults to the current directory, with generated chart and math assets beside it. Existing Markdown files are never rewritten in this mode. Session date filters and --progress apply only to JSONL input. As with session exports, external images are excluded.

## Export a journal

```bash
codex-session-export --latest --toc -o exports/latest.pdf
codex-session-export --today --toc -o exports/today.pdf
codex-session-export --from-date 2026-01-01 --to-date 2026-01-07 --toc
codex-session-export --all-sessions --table-of-contents -o exports/journal.pdf
codex-session-export path/to/rollout.jsonl --progress -o exports/session.pdf
```

Each JSONL export has a sibling Markdown file and an assets directory. Choose a fresh output name to keep previous versions. Without -o the output goes into the working directory.

- Search defaults to `$CODEX_HOME/sessions` or `~/.codex/sessions`. Change it with `--sessions-dir`. Latest selects the most recently modified file.
- Date bounds are inclusive in local time. Dates alone scan all sessions. A file or --latest limits the search. A conversation crossing midnight may be split. Undated records are excluded by date filters and sort last when merging.
- The index uses the first 100 characters of each user prompt. Merged exports identify sessions by number. Forked histories can repeat content.
- Text comes from response items with a fallback for event-only files. Tool traces and developer messages are excluded. Add --progress to include intermediate assistant commentary.
- Separate arrow chains and vertical diagrams from prose with blank lines. Explicit Mermaid fences are the most reliable for branches. MathJax supports inline and display math, multiline alignments and LaTeX fences. Unrecognized ASCII layouts may need editing. Failed renders retain source text with a warning.

## Privacy

Use only trusted input. Logs may contain credentials, names, internal paths or proprietary material. No automatic redaction is performed. Review exports before sharing. Keep private files outside the repository or under exports/. The examples directory contains synthetic data and its three sample files are intentionally tracked. Never replace those with personal transcripts. Check `git diff --cached` before committing.

## Development

Run `python -m unittest discover -s tests` after installation. CI also renders a sample and checks its assets. The project is independent of OpenAI. Distributed under the [MIT license](LICENSE).

## ChatGPT Markdown exports

Run `codex-session-export chat.md --toc -o conversation.pdf`. The converter recognizes ChatGPT exports with quoted prompts and activity summaries. Use `--chatgpt` for exports with quoted prompts but no activity marker. Use `--no-chatgpt` to preserve ordinary Markdown quotations instead.

In ChatGPT mode, top-level blockquotes are labeled as user prompts and balanced activity summaries (including nested tool logs) are omitted. If the assistant also quoted prose, review these labels. The converter separates a display equation from a diagram fence joined to its last line, flags truncated formulas and keeps the surrounding prose separate. Missing source content cannot be recovered automatically.
