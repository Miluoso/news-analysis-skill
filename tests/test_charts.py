import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import make_charts as mc  # noqa: E402


class InsufficientOverlayTest(unittest.TestCase):
    def test_overlay_when_fewer_than_three_points(self):
        self.assertIn("样本不足", mc.insufficient_overlay(1, 300))
        self.assertIn("暂缓趋势判断", mc.insufficient_overlay(2, 300))

    def test_no_overlay_with_enough_points(self):
        self.assertEqual(mc.insufficient_overlay(3, 300), "")
        self.assertEqual(mc.insufficient_overlay(12, 300), "")


class RenderTest(unittest.TestCase):
    def test_single_point_chart_carries_notice(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "t.svg")
            data = {"weeks": ["W50"], "trends": [{"name": "A", "levels": [3]}], "note": "读图：x"}
            mc.weekly_trend(data, out)
            self.assertIn("样本不足（1 期）", open(out, encoding="utf-8").read())


class DueReminderTest(unittest.TestCase):
    def test_due_lists_overdue_pending(self):
        import json as _json
        rec = {"id": "P-2020-01-01-001", "made_at": "2020-01-01T00:00:00+00:00",
               "text": "x", "event_def": "x", "p": 0.505, "p_band": "41–60%", "basis": "先例",
               "horizon": "1m", "resolve_by": "2020-02-01T00:00:00+00:00", "outcome": None,
               "resolved_at": None, "outcome_src": None, "source_refs": [], "baseline": 0.5,
               "notes": "", "status": "active"}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "l.jsonl")
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(_json.dumps(rec, ensure_ascii=False) + "\n")
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "log_predictions.py"),
                                "--ledger", path, "--due"], capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            self.assertEqual(r.returncode, 0)
            self.assertIn("到期提醒", r.stdout)
            self.assertIn("P-2020-01-01-001", r.stdout)
