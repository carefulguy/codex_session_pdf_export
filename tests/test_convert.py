import unittest
from pathlib import Path
from codex_session_export.convert import chart, normalize, MATH, messages


class SessionTests(unittest.TestCase):
    def test_messages(self):
        roles = [role for role, _ in messages(Path(__file__).resolve().parents[1] / "examples" / "example.jsonl",False)]
        self.assertEqual(roles, ["user","assistant"])

    def test_charts(self):
        for text in ["Camera → Gate → Output", "Input\n│\n▼\nOutput",
                     "A[Start] --> B[End]", "flowchart LR\n A --> B"]:
            self.assertTrue(chart(text))
        self.assertIsNone(chart("print(a + b)"))

    def test_code(self):
        source = "```python\n# A -> B\nprice = '$x$'\n```"
        self.assertEqual(list(normalize(source)), [("code",source)])

    def test_math(self):
        for formula in ["$$\nx = 1\n+ 3\n$$", "\\[\nx\n\\]",
                        "\\begin{align*}\nx &= 1\\\\\ny &= 2\n\\end{align*}"]:
            self.assertIsNotNone(MATH.fullmatch(formula))
        self.assertEqual(list(normalize("```latex\nx=1\n+2\n```")),
                         [("text","$$\nx=1\n+2\n$$")])
