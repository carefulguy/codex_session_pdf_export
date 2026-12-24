import unittest
from codex_session_export.chatgpt import prepare
from codex_session_export.convert import normalize, render_html, MATH


class ChatExportTests(unittest.TestCase):
    def test_nested_disclosures(self):
        source = """> First
>
> Second

<details><summary>3 previous messages</summary>
> <details><summary>Explored</summary>
> History
> </details>
</details>
Answer"""
        result = render_html(prepare(source, True))
        self.assertEqual(result.count('class="user-prompt"'), 1)
        self.assertNotIn("History", result)
        for text in ["First", "Second", "Answer"]:
            self.assertIn(text, result)

    def test_quotes_and_literal_examples(self):
        self.assertEqual(prepare("> A quotation"), "> A quotation")
        code = "```text\n> command\n<details>Example</details>\n```"
        self.assertEqual(prepare(code, True), code)

    def test_joined_fence(self):
        for term in [r"x = y\]", "x = y^{ab"]:
            source = "\\[\n" + term + "```text\nA → B\n```\nAfter"
            blocks = list(normalize(prepare(source)))
            self.assertTrue(MATH.fullmatch(blocks[0][1]))
            self.assertEqual(blocks[-2][0], "diagram")
            self.assertEqual(blocks[-1], ("text", "After"))

    def test_damaged_ascii(self):
        source = "```text\nA\n│\nB`\n\nParagraph\n\n```python\nprint(1)\n```"
        blocks = list(normalize(prepare(source, True)))
        self.assertIn(("text", "Paragraph"), blocks)
        self.assertEqual(blocks[-1][0], "code")
