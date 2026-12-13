import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import ach_panel as ap  # noqa: E402


def claim(**kw):
    base = {
        "id": "C1",
        "claim": "某判断",
        "hypotheses": [
            {"id": "H1", "text": "机制一", "evidence_for": ["e1"], "evidence_against": []},
            {"id": "H2", "text": "机制二", "evidence_for": ["e2"], "evidence_against": []},
            {"id": "H3", "text": "机制三", "evidence_for": ["e3"], "evidence_against": []},
        ],
        "indicators": [{"name": "指标一", "watch": "≥1"}],
    }
    base.update(kw)
    return base


class StructureTest(unittest.TestCase):
    def test_two_hypotheses_rejected(self):
        c = claim(hypotheses=[
            {"id": "H1", "text": "机制一", "evidence_for": ["e"], "evidence_against": ["x"]},
            {"id": "H2", "text": "机制二", "evidence_for": ["e"], "evidence_against": ["y"]},
        ])
        codes = [f.code for f in ap.check_structure({"claims": [c]})]
        self.assertIn("A1", codes)

    def test_unfalsifiable_hypothesis_rejected(self):
        c = claim()
        codes = [f.code for f in ap.check_structure({"claims": [c]})]
        self.assertIn("A2", codes)

    def test_duplicate_text_rejected(self):
        c = claim(hypotheses=[
            {"id": "H1", "text": "同一机制", "evidence_for": ["e"], "evidence_against": ["x"]},
            {"id": "H2", "text": "同一机制", "evidence_for": ["e"], "evidence_against": ["x"]},
            {"id": "H3", "text": "另一机制", "evidence_for": ["e"], "evidence_against": ["x"]},
        ])
        codes = [f.code for f in ap.check_structure({"claims": [c]})]
        self.assertIn("A1", codes)

    def test_missing_indicator_warns(self):
        c = claim(indicators=[])
        levels = [(f.code, f.level) for f in ap.check_structure({"claims": [c]})]
        self.assertIn(("A3", "warning"), levels)


class ConvergenceTest(unittest.TestCase):
    def test_converged_when_margin_ge_two(self):
        c = claim(hypotheses=[
            {"id": "H1", "text": "机制一", "evidence_for": ["e"], "evidence_against": [{"text": "a", "weight": 1}]},
            {"id": "H2", "text": "机制二", "evidence_for": ["e"], "evidence_against": [{"text": "a", "weight": 1},
                                                                                   {"text": "b", "weight": 1},
                                                                                   {"text": "c", "weight": 1}]},
            {"id": "H3", "text": "机制三", "evidence_for": ["e"], "evidence_against": [{"text": "a", "weight": 1},
                                                                                   {"text": "b", "weight": 1},
                                                                                   {"text": "c", "weight": 1}]},
        ])
        _, best, margin, state = ap.score_claim(c)
        self.assertEqual(best["id"], "H1")
        self.assertEqual(state, "收敛")
        self.assertGreaterEqual(margin, 2)

    def test_unconverged_when_tie(self):
        c = claim(hypotheses=[
            {"id": "H1", "text": "机制一", "evidence_for": ["e"], "evidence_against": [{"text": "a", "weight": 1}]},
            {"id": "H2", "text": "机制二", "evidence_for": ["e"], "evidence_against": [{"text": "a", "weight": 1}]},
            {"id": "H3", "text": "机制三", "evidence_for": ["e"], "evidence_against": [{"text": "a", "weight": 1}]},
        ])
        _, _, margin, state = ap.score_claim(c)
        self.assertEqual(state, "未收敛")
        self.assertEqual(margin, 0)


class DivergenceTest(unittest.TestCase):
    def test_report_stronger_than_evidence_flagged(self):
        c = claim(report_assertion_hypothesis="H1")
        for h in c["hypotheses"]:
            h["evidence_against"] = [{"text": "a", "weight": 1}]
        c["hypotheses"][2]["evidence_against"] = [{"text": "a", "weight": 0.5}]
        findings, verdicts = ap.analyze({"claims": [c]})
        self.assertEqual(verdicts[0]["kept"], "H3")
        self.assertIn("A5", [f.code for f in findings])


class SkepticTest(unittest.TestCase):
    def _write(self, text):
        fd, path = tempfile.mkstemp(suffix=".md")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_unconverged_is_info_not_warning(self):
        c = claim()
        c["hypotheses"][0]["evidence_against"] = [{"text": "a", "weight": 1}]
        c["hypotheses"][1]["evidence_against"] = [{"text": "a", "weight": 1}, {"text": "b", "weight": 0.5}]
        c["hypotheses"][2]["evidence_against"] = [{"text": "a", "weight": 1}, {"text": "b", "weight": 0.5}]
        findings, _ = ap.analyze({"claims": [c]})
        levels = {(f.code, f.level) for f in findings}
        self.assertIn(("A4", "info"), levels)
        self.assertNotIn("warning", {lvl for _, lvl in levels if _ == "A4"})

    def test_official_primary_not_flagged_as_single_source(self):
        text = ("# 日报 · 2026-12-12\n\n**元信息**：lite 3 条。\n\n## 新闻 1 · 某结论\n\n```\n信源：中新网　官方通报转述　可信度：高\n```\n"
                "依据：官方通报原文可查，属一手发布。\n\n1. 事实：某部门发布通报。\n2. 观点：区域级；概率 41–60%，依据是同类通报。\n"
                "3. 驱动：政治驱动；排除经济。\n4. 框架：通报框架。\n5. 舆情：无数据。\n6. 后续：1 月看结果，置信度中。\n7. 行动：核查对接人。\n")
        path = self._write(text)
        try:
            codes = [f.code for f in ap.skeptic(path)]
            self.assertNotIn("S1", codes)
        finally:
            os.remove(path)

    def test_single_source_flagged(self):
        text = ("# 日报 · 2026-12-12\n\n**元信息**：lite 3 条。\n\n## 新闻 1 · 某结论\n\n```\n信源：某媒体　行业媒体　可信度：中\n```\n"
                "依据：单一媒体报道，未见公告。\n\n1. 事实：某公司宣布裁员 100 人。\n2. 观点：公司级；概率 41–60%，依据是同赛道裁员。\n"
                "3. 驱动：市场驱动；排除政策。\n4. 框架：事件框架。\n5. 舆情：无数据。\n6. 后续：1 周看公告，置信度中。\n7. 行动：暂缓招聘。\n")
        path = self._write(text)
        try:
            codes = [f.code for f in ap.skeptic(path)]
            self.assertIn("S1", codes)
        finally:
            os.remove(path)

    def test_missing_quantifier_flagged(self):
        raw = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_raw.json")
        with open(raw, "w", encoding="utf-8") as fh:
            json.dump({"items": [{"title": "某结论",
                                  "summary": "通报显示涉及 320 人、金额 1.2 亿元"}]}, fh, ensure_ascii=False)
        text = ("# 日报 · 2026-12-12\n\n**元信息**：lite 3 条。\n\n## 新闻 1 · 某结论\n\n```\n信源：某媒体　官方　可信度：高\n```\n"
                "依据：官方通报原文可查。\n\n1. 事实：有关部门发布通报。\n2. 观点：区域级；概率 41–60%，依据是同类通报。\n"
                "3. 驱动：政治驱动；排除经济。\n4. 框架：通报框架。\n5. 舆情：无数据。\n6. 后续：1 月看结果，置信度中。\n7. 行动：核查对接人。\n")
        path = self._write(text)
        try:
            codes = [f.code for f in ap.skeptic(path, raw_path=raw)]
            self.assertIn("S2", codes)
        finally:
            os.remove(path)
            os.remove(raw)


if __name__ == "__main__":
    unittest.main()
