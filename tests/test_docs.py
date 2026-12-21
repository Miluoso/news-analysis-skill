#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""文档数字锁：README 里写的数量必须等于仓库实测值。

覆盖测试数、硬规则条数、人审项数、文献条数、新闻源数、图表数。
改了任何一项而没同步文档，这个文件会直接失败。

    python -m unittest discover -s tests -v
"""

import ast
import glob
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import validate_report as v  # noqa: E402


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        return fh.read()


def count_tests():
    """统计 tests/ 下所有 TestCase 里的 test_ 方法数。"""
    total = 0
    for path in glob.glob(os.path.join(ROOT, "tests", "test_*.py")):
        tree = ast.parse(read(os.path.join("tests", os.path.basename(path))))
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            bases = [b.id if isinstance(b, ast.Name) else getattr(b, "attr", "")
                     for b in node.bases]
            if "TestCase" not in bases:
                continue
            total += sum(1 for item in node.body
                         if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"))
    return total


class DocNumbersTest(unittest.TestCase):

    def test_test_count(self):
        """README 写的测试数 = tests/ 里实际的方法数。"""
        readme = read("README.md")
        claimed = [int(n) for n in re.findall(r"(\d+)\s*项测试", readme)]
        self.assertTrue(claimed, "README 未标注测试数")
        self.assertEqual(set(claimed), {count_tests()}, "README 测试数与实测不一致")
        en = [int(n) for n in re.findall(r"(\d+)\s+offline tests", read("README.en.md"))]
        self.assertTrue(en, "README.en.md 未标注测试数")
        self.assertEqual(set(en), {count_tests()}, "README.en.md 测试数与实测不一致")

    def test_no_stale_test_count(self):
        """旧测试数不能残留在任何对外文档里。"""
        stale = read("README.md") + read("README.en.md") + read("SKILL.md")
        self.assertNotIn("49 项测试", stale)
        self.assertNotIn("49 tests", stale)

    def test_rule_count(self):
        """README 的硬规则条数 = 校验器 RULES 条数。"""
        readme = read("README.md")
        claimed = [int(n) for n in re.findall(r"(\d+)\s*条硬规则", readme)]
        self.assertTrue(claimed)
        self.assertEqual(set(claimed), {len(v.RULES)})

    def test_checklist_count(self):
        """README 的人审项数 = references/98 的编号条目数。"""
        readme = read("README.md")
        claimed = [int(n) for n in re.findall(r"共\s*(\d+)\s*项", readme)]
        self.assertTrue(claimed)
        items = re.findall(r"^\d+\.\s+\*\*", read("references/98-质检清单.md"), re.M)
        self.assertEqual(set(claimed), {len(items)})

    def test_reference_count(self):
        """README 的文献条数 = references/95 的编号文献数。"""
        readme = read("README.md")
        claimed = [int(n) for n in re.findall(r"完整清单（(\d+)\s*条", readme)]
        self.assertTrue(claimed)
        entries = re.findall(r"^\d+\.\s+", read("references/95-文献依据.md"), re.M)
        self.assertEqual(set(claimed), {len(entries)})

    def test_source_count(self):
        """README 的源数 = config/sources.yaml 的源条目数。"""
        readme = read("README.md")
        claimed = [int(n) for n in re.findall(r"（(\d+)\s*源", readme)]
        self.assertTrue(claimed)
        ids = re.findall(r"^\s*-\s+id:", read("config/sources.yaml"), re.M)
        self.assertEqual(set(claimed), {len(ids)})
        en = [int(n) for n in re.findall(r"\((\d+) sources", read("README.en.md"))]
        self.assertTrue(en, "README.en.md 未标注源数")
        self.assertEqual(set(en), {len(ids)}, "README.en.md 源数与实测不一致")

    def test_chart_count(self):
        """README 引用的图表数 = charts/ 里的 SVG 文件数。"""
        readme = read("README.md")
        linked = re.findall(r"!\[[^\]]*\]\((charts/[^)]+\.svg)\)", readme)
        files = sorted(os.path.basename(p) for p in
                       glob.glob(os.path.join(ROOT, "charts", "*.svg")))
        self.assertEqual(sorted(os.path.basename(p) for p in linked), files)


if __name__ == "__main__":
    unittest.main()
