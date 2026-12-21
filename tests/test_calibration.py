#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校准图与 BSS 口径测试：基线翻转、三项分解恒等式、空态与方法演示水印。

    python -m unittest discover -s tests
"""

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import make_calibration as mc  # noqa: E402
import score_forecasts as sf  # noqa: E402

TEAL = mc.TEAL
STONE = mc.STONE


def rows_from(pairs, baseline=0.5, horizon="1m", basis="量化信号"):
    return [{"id": f"P-{i}", "p": p, "outcome": y, "baseline": baseline,
             "horizon": horizon, "basis": basis, "status": "active"}
            for i, (p, y) in enumerate(pairs)]


class BaselineSkillTest(unittest.TestCase):

    def test_bss_flips_with_baseline(self):
        """同一组 BS=0.17：对 50% 基线 +32%，对 20% 基线 -6.25%。"""
        self.assertAlmostEqual(sf.skill_score(0.17, 0.25), 0.32, places=4)
        self.assertAlmostEqual(sf.skill_score(0.17, 0.16), -0.0625, places=4)

    def test_decomposition_identity(self):
        """Murphy 分解：桶内预测同值时 BS = rel - res + unc（10 桶近似，容差 1e-3）。"""
        pairs = [(0.1, 0), (0.1, 0), (0.3, 1), (0.3, 0), (0.5, 1),
                 (0.5, 1), (0.7, 1), (0.7, 0), (0.9, 1), (0.9, 1)]
        bs = sf.brier(pairs)
        dec = sf.decomposition(pairs)
        self.assertAlmostEqual(dec["rel"] - dec["res"] + dec["unc"], round(bs, 4), delta=1e-3)

    def test_report_keeps_stage_at_small_n(self):
        """回填不足 100 条时阶段必须是方法演示，且三种基线各自给 BSS。"""
        s = sf.report(rows_from([(0.6, 1)] * 20 + [(0.4, 0)] * 20), boot=200)
        self.assertEqual(s["stage"], "方法演示")
        self.assertEqual(s["resolved"], 40)
        self.assertEqual(set(s["baselines"]), {"fixed_0.5", "climate", "mechanical_rule"})
        self.assertAlmostEqual(s["bss"], 1 - s["bs"] / s["bs_baseline"], places=3)

    def test_bootstrap_bss_interval(self):
        """BSS 的 bootstrap 区间有序，且基线随样本一起重抽样。"""
        triples = [(0.6, 1, 0.5)] * 30 + [(0.4, 0, 0.5)] * 30
        lo, hi = sf.bootstrap_bss(triples, b=300)
        self.assertLessEqual(lo, hi)
        self.assertGreater(lo, 0)


class CalibrationSvgTest(unittest.TestCase):

    def test_empty_state_chart(self):
        """没有回填记录时输出空态图：有坐标与分解栏，不画任何点，写明方法演示。"""
        svg = mc.svg_calibration({"resolved": 0, "bins": [], "stage": "方法演示", "decomposition": {}})
        self.assertIn("方法演示", svg)
        self.assertIn(mc.EMPTY_NOTE, svg)
        self.assertIn("三项分解", svg)
        self.assertNotIn("<circle", svg)
        self.assertNotIn(f'fill="{TEAL}"', svg)

    def test_bin_threshold_solid_vs_hollow(self):
        """桶内样本 >=10 画实心点，<10 只画空心占位点。"""
        stats = {"resolved": 14, "stage": "方法演示",
                 "decomposition": {"rel": 0.01, "res": 0.05, "unc": 0.24},
                 "bins": [{"range": "61–70%", "n": 12, "pred": 0.65, "obs": 0.58},
                          {"range": "71–80%", "n": 2, "pred": 0.75, "obs": 0.5}]}
        svg = mc.svg_calibration(stats)
        self.assertEqual(svg.count("<circle"), 2)
        self.assertIn(f'fill="{TEAL}"', svg)
        self.assertIn(f'fill="none" stroke="{STONE}"', svg)
        self.assertIn("≥10", svg)
        self.assertIn("方法演示", svg)

    def test_no_watermark_at_full_sample(self):
        """回填达到 100 条后不再挂方法演示水印。"""
        stats = {"resolved": 120, "stage": "可报准确率",
                 "decomposition": {"rel": 0.01, "res": 0.05, "unc": 0.24},
                 "bins": [{"range": "61–70%", "n": 12, "pred": 0.65, "obs": 0.58}],
                 "bs": 0.17, "bss": 0.12, "ci95": [0.14, 0.2], "bss_ci95": [0.02, 0.22]}
        svg = mc.svg_calibration(stats)
        self.assertNotIn("方法演示", svg)
        self.assertIn("N=120", svg)

    def test_cli_writes_empty_chart(self):
        """命令行在台账未回填时也要落盘空态图，而不是退出不产出。"""
        with tempfile.TemporaryDirectory() as tmp:
            ledger = os.path.join(tmp, "predictions.jsonl")
            with open(ledger, "w", encoding="utf-8", newline="\n") as fh:
                for r in rows_from([(0.505, None), (0.755, None)]):
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            out = os.path.join(tmp, "forecast_calibration.svg")
            argv = sys.argv[:]
            try:
                sys.argv = ["make_calibration.py", "--ledger", ledger, "--out", out]
                self.assertEqual(mc.main(), 0)
            finally:
                sys.argv = argv
            self.assertTrue(os.path.exists(out))
            with open(out, encoding="utf-8") as fh:
                body = fh.read()
            self.assertIn(mc.EMPTY_NOTE, body)
            self.assertNotIn("<circle", body)


if __name__ == "__main__":
    unittest.main()
