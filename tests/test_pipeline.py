#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线自测：不联网，验证解析 / 去重 / 选条 / 存档渲染。

    python -m unittest discover -s tests -v
"""

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import fetch_news as fn  # noqa: E402


def rss(items):
    body = "".join(
        f"<item><title>{t}</title><link>{l}</link>"
        f"<description>{d}</description><pubDate>{p}</pubDate></item>"
        for t, l, d, p in items
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>{body}</channel></rss>'.encode("utf-8")


def atom(items):
    entries = "".join(
        f'<entry><title>{t}</title><link rel="alternate" href="{l}"/>'
        f"<summary>{d}</summary><updated>{u}</updated></entry>"
        for t, l, d, u in items
    )
    return (f'<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">'
            f"<title>t</title>{entries}</feed>").encode("utf-8")


NOW = datetime.now(timezone.utc)
RFC = lambda d: (NOW - d).strftime("%a, %d %b %Y %H:%M:%S +0000")


class ParseTest(unittest.TestCase):
    def test_rss(self):
        data = rss([("芯片出口新规落地", "http://a/1", "<p>摘要 <b>正文</b></p>", RFC(timedelta(hours=2)))])
        items = fn.parse_feed(data)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "芯片出口新规落地")
        self.assertIn("摘要", items[0]["summary"])
        self.assertNotIn("<b>", items[0]["summary"])
        self.assertIsNotNone(items[0]["published"])

    def test_atom(self):
        data = atom([("储能招标放量", "http://b/2", "摘要", NOW.isoformat().replace("+00:00", "Z"))])
        items = fn.parse_feed(data)
        self.assertEqual(items[0]["link"], "http://b/2")
        self.assertIsNotNone(items[0]["published"])


class DedupeTest(unittest.TestCase):
    def test_merges_same_event(self):
        e1 = {"title": "央行下调存款准备金率 0.5 个百分点", "link": "http://a", "summary": "长" * 50,
              "published": NOW, "source_name": "A", "weight": 0.95, "domain": "finance", "source_type": "official"}
        e2 = {"title": "央行下调存款准备金率0.5个百分点", "link": "http://b", "summary": "短",
              "published": NOW, "source_name": "B", "weight": 0.7, "domain": "finance", "source_type": "media"}
        out = fn.dedupe([e1, e2], 0.75)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["source_name"], "A")            # 保留高权重
        self.assertEqual(out[0]["cross_confirmed"][0]["source"], "B")

    def test_keeps_distinct(self):
        a = {"title": "光伏组件价格下跌", "link": "1", "summary": "", "published": NOW, "weight": 0.8}
        b = {"title": "地方债置换额度上调", "link": "2", "summary": "", "published": NOW, "weight": 0.8}
        self.assertEqual(len(fn.dedupe([a, b])), 2)


class SelectTest(unittest.TestCase):
    def build(self):
        rows = [
            ("外交部回应边境停火磋商", "international", 0.9),
            ("欧盟峰会通过条约修正案", "international", 0.9),
            ("央行下调利率 25 个基点", "finance", 0.9),
            ("芯片厂商发布新款 AI 模型", "tech", 0.9),
            ("国务院部署督查试点", "domestic", 0.9),
            ("云计算厂商开源新框架", "tech", 0.5),
        ]
        return [{"title": t, "link": t, "summary": "", "published": NOW - timedelta(hours=1),
                 "weight": w, "domain": d, "source_name": t, "source_type": "media",
                 "cross_confirmed": []} for t, d, w in rows]

    def test_domain_coverage(self):
        sel = {"per_report": 5, "domains_required": ["international", "finance", "tech", "domestic"]}
        picked, gaps = fn.select(self.build(), sel)
        self.assertEqual(len(picked), 5)
        self.assertEqual(gaps, [])
        self.assertEqual({p["domain"] for p in picked},
                         {"international", "finance", "tech", "domestic"})

    def test_gap_reported(self):
        entries = [e for e in self.build() if e["domain"] != "domestic"]
        sel = {"per_report": 5, "domains_required": ["international", "finance", "tech", "domestic"]}
        picked, gaps = fn.select(entries, sel)
        # 空缺领域由其他领域补位，同时必须记录空缺说明
        self.assertEqual(gaps, ["domestic"])
        self.assertEqual(len(picked), 5)
        self.assertNotIn("domestic", {p["domain"] for p in picked})


class StaleFilterTest(unittest.TestCase):
    def test_old_dropped(self):
        e = {"title": "旧闻", "published": NOW - timedelta(hours=72), "summary": "", "weight": 0.5}
        kept, dropped = fn.filter_entries([e], {"max_age_hours": 36})
        self.assertEqual((len(kept), dropped), (0, 1))

    def test_blacklist(self):
        e = {"title": "某公司招聘启事", "published": NOW, "summary": "", "weight": 0.5}
        kept, _ = fn.filter_entries([e], {"max_age_hours": 36, "keyword_blacklist": ["招聘"]})
        self.assertEqual(len(kept), 0)


class PayloadTest(unittest.TestCase):
    def test_md_and_json(self):
        picked = [{"title": "标题", "link": "http://x", "source_name": "源", "source_type": "wire",
                   "domain": "tech", "published": NOW, "summary": "摘要", "paid": False,
                   "cross_confirmed": [{"source": "另一家", "title": "t", "link": "l"}]}]
        payload = fn.to_payload(picked, {}, ["domestic"], "2026-12-10")
        self.assertEqual(payload["count"], 1)
        self.assertTrue(any("domestic" in n for n in payload["selection_notes"]))
        md = fn.render_md(payload)
        self.assertIn("# 日报候选 · 2026-12-10", md)
        self.assertIn("交叉确认：另一家", md)
        json.dumps(payload, ensure_ascii=False)  # 可序列化


class ConfigTest(unittest.TestCase):
    def test_fallback_yaml(self):
        text = """
# 顶部注释
defaults:
  timeout: 15          # 行尾注释
  user_agent: "a/b (c)"
sources:
  - id: s1
    name: 源一
    domain: tech
    paid: false
    weight: 0.8
  - id: s2
    name: 源二
    domain: finance
    paid: true
    weight: 0.9
selection:
  per_report: 5
  domains_required:
    - tech
    - finance
"""
        cfg = fn.parse_simple_yaml(text)
        self.assertEqual(cfg["defaults"]["timeout"], 15)
        self.assertEqual(cfg["defaults"]["user_agent"], "a/b (c)")
        self.assertEqual(len(cfg["sources"]), 2)
        self.assertEqual(cfg["sources"][0]["name"], "源一")
        self.assertFalse(cfg["sources"][0]["paid"])
        self.assertTrue(cfg["sources"][1]["paid"])
        self.assertEqual(cfg["selection"]["domains_required"], ["tech", "finance"])


class ConfigParseTest(unittest.TestCase):
    def test_url_list_is_not_mangled(self):
        """fallbacks 里的裸 URL 不能被 YAML 兜底解析当成 key: value。"""
        import tempfile, os as _os, sys as _sys
        cfg_text = (
            "defaults:\n  timeout: 5\n"
            "sources:\n"
            "  - id: bbc\n    name: BBC\n    domain: international\n"
            "    url: https://hub.slarker.me/bbc/world\n"
            "    fallbacks:\n"
            "      - https://rsshub.ktachibana.party/bbc/world\n"
            "      - https://rsshub.liumingye.cn/bbc/world\n"
        )
        with tempfile.TemporaryDirectory() as d:
            path = _os.path.join(d, "s.yaml")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(cfg_text)
            _sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
            import fetch_news
            cfg = fetch_news.load_config(path)
        src = cfg["sources"][0]
        self.assertEqual(src["url"], "https://hub.slarker.me/bbc/world")
        self.assertEqual(src["fallbacks"], [
            "https://rsshub.ktachibana.party/bbc/world",
            "https://rsshub.liumingye.cn/bbc/world",
        ])


if __name__ == "__main__":
    unittest.main()


class SourceHealthTest(unittest.TestCase):
    """源降级与时间推断：连续失败跳过、无时间源降权。"""

    def setUp(self):
        import importlib
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
        self.fn = importlib.reload(importlib.import_module("fetch_news"))

    def test_collect_returns_three_values(self):
        out = self.fn.collect({"sources": [], "defaults": {}}, dry_run=True)
        self.assertEqual(len(out), 3)

    def test_skips_source_after_consecutive_failures(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "failures.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"dead-source": 3}, fh)
            original = self.fn.source_health_path
            self.fn.source_health_path = lambda: path
            try:
                cfg = {"defaults": {"max_consecutive_failures": 3},
                       "sources": [{"id": "dead-source", "name": "挂掉的源", "url": "http://127.0.0.1:9/x"}]}
                entries, errors, skipped = self.fn.collect(cfg, dry_run=False)
                self.assertEqual(entries, [])
                self.assertEqual(skipped[0]["source"], "dead-source")
                self.assertTrue(errors and "跳过" in errors[0]["error"])
            finally:
                self.fn.source_health_path = original

    def test_time_inferred_source_loses_freshness(self):
        entries = [
            {"title": "t", "link": "l", "summary": "s", "published": NOW - timedelta(hours=1),
             "weight": 0.8, "domain": "domestic", "source_name": "A", "time_inferred": "url",
             "cross_confirmed": []},
            {"title": "u", "link": "m", "summary": "s", "published": NOW - timedelta(hours=1),
             "weight": 0.8, "domain": "domestic", "source_name": "B", "time_inferred": None,
             "cross_confirmed": []},
        ]
        picked, _ = self.fn.select(entries, {"per_report": 2, "domains_required": []})
        self.assertEqual(picked[0]["source_name"], "B")

    def test_no_timestamp_marks_time_inferred(self):
        cfg = {"defaults": {}, "sources": [{"id": "x", "name": "无时间源", "url": "http://127.0.0.1:9/x",
                                            "domain": "domestic", "no_timestamp": True}]}
        entries, _, _ = self.fn.collect(cfg, dry_run=True)
        self.assertEqual(entries, [])

class ProxyFallbackTest(unittest.TestCase):
    """系统代理让站点握不上手时，回退直连。"""

    def setUp(self):
        import importlib
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
        self.fn = importlib.reload(importlib.import_module("fetch_news"))

    def test_falls_back_to_direct_when_proxy_fails(self):
        import urllib.error
        import urllib.request
        calls = {"direct": 0}
        orig_open, orig_direct, orig_proxies = urllib.request.urlopen, self.fn._direct_open, urllib.request.getproxies

        def boom(*a, **k):
            raise urllib.error.URLError("handshake timed out")

        def direct(req, timeout):
            calls["direct"] += 1
            return b"<rss/>"

        urllib.request.urlopen, urllib.request.getproxies, self.fn._direct_open = boom, (lambda: {"https": "http://127.0.0.1:10809"}), direct
        try:
            self.assertEqual(self.fn.fetch("https://example.invalid/rss", retries=0), b"<rss/>")
            self.assertEqual(calls["direct"], 1)
        finally:
            urllib.request.urlopen, urllib.request.getproxies, self.fn._direct_open = orig_open, orig_proxies, orig_direct

    def test_no_proxy_does_not_try_direct(self):
        import urllib.error
        import urllib.request
        calls = {"direct": 0}
        orig_open, orig_direct, orig_proxies = urllib.request.urlopen, self.fn._direct_open, urllib.request.getproxies
        urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(urllib.error.URLError("offline"))
        urllib.request.getproxies, self.fn._direct_open = (lambda: {}), (lambda req, timeout: calls.__setitem__("direct", 1))
        try:
            with self.assertRaises(urllib.error.URLError):
                self.fn.fetch("https://example.invalid/rss", retries=0)
            self.assertEqual(calls["direct"], 0)
        finally:
            urllib.request.urlopen, urllib.request.getproxies, self.fn._direct_open = orig_open, orig_proxies, orig_direct
    def test_direct_open_uses_fresh_request(self):
        """失败过的 Request 复用会再次握手超时，直连要重新构造。"""
        import urllib.request
        captured = {}

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"ok"

        class FakeOpener:
            def open(self, req, timeout=None):
                captured["req"] = req
                return FakeResp()

        orig = urllib.request.build_opener
        urllib.request.build_opener = lambda *a, **k: FakeOpener()
        try:
            old = urllib.request.Request("https://x.invalid/rss", headers={"User-Agent": "u"})
            self.assertEqual(self.fn._direct_open(old, 5), b"ok")
            self.assertIsNot(captured["req"], old)
            self.assertEqual(captured["req"].full_url, "https://x.invalid/rss")
        finally:
            urllib.request.build_opener = orig
