import argparse
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from codex_session_export.convert import export, render_html
from codex_session_export.selection import options


class MarkdownTests(unittest.TestCase):
    def test_heading_links_and_code(self):
        body = render_html("# Introduction\n\n## Data\n\n```python\nprint(1)\n```", True)
        self.assertIn('href="#data"', body)
        self.assertIn('id="data"', body)
        self.assertIn('print(1)', body)

    def test_source_and_sibling_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.MARKDOWN"
            path.write_text("# Draft\n\nKeep this **text**.")
            parser = argparse.ArgumentParser()
            options(parser)
            args = parser.parse_args([str(path)])
            args.progress = False
            args.output = path.with_suffix(".pdf")
            sibling = path.with_suffix(".md")
            sibling.write_text("Other document")
            with patch("weasyprint.HTML.write_pdf"):
                export(args)
            self.assertEqual(sibling.read_text(), "Other document")
            self.assertEqual(path.read_text(), "# Draft\n\nKeep this **text**.")
            args.today = True
            with self.assertRaisesRegex(ValueError, "only to Codex"):
                export(args)
