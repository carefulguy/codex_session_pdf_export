import argparse
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from codex_session_export import selection
from codex_session_export.convert import read_session


def write_session(path, text, hour):
    timestamp = datetime.now().astimezone().replace(hour=hour).isoformat()
    event = {"timestamp": timestamp, "type": "event_msg",
             "payload": {"type": "user_message", "message": text}}
    path.write_text(json.dumps(event) + "\n")


class Filters(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        write_session(self.root / 'a.jsonl', 'Later', 17)
        write_session(self.root / 'b.jsonl', 'Earlier', 9)
        os.utime(self.root / 'a.jsonl', (1,1))

    def selected(self, *args):
        parser = argparse.ArgumentParser()
        selection.options(parser)
        parser.set_defaults(progress=False, sessions_dir=self.root)
        return selection.select(parser.parse_args(args), read_session)[0]

    def test_latest(self):
        self.assertEqual(self.selected('--latest')[0][1], 'Earlier')

    def test_today(self):
        self.assertEqual([m[1] for m in self.selected('--today')], ['Earlier','Later'])

    def test_dates(self):
        today = str(datetime.now().date())
        self.assertEqual(len(self.selected('--from-date',today,'--to-date',today)),2)
        with self.assertRaises(ValueError):
            self.selected('--from-date','2026-01-02','--to-date','2026-01-01')

    def test_index(self):
        self.assertIn('#codex-message-2', selection.contents(self.selected('--all-sessions'))[0])
