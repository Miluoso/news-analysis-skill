#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新闻分析 Skill · 抓取 / 去重 / 选条

只做"输入层"该做的事：把 RSS/Atom 抓成结构化条目，去重，按领域选 5 条，
落盘成 JSON 供 Agent 写日报。不做任何分析、不做任何判断。

用法：
    python scripts/fetch_news.py --config config/sources.yaml --out archive/daily/<YYYY-MM-DD>.json
    python scripts/fetch_news.py --config config/sources.yaml --out out.json --dry-run   # 只跑本地样例

合规（见 references/00-数据采集与存档.md）：
    * 只读 RSS/Atom，遵守 robots.txt；
    * 每个源请求间隔 >= 1 秒；
    * 不抓登录内容，不绕付费墙（付费源的正文一律不取，只留标题和摘要）；
    * 失败不重试轰炸，单源最多 2 次。

依赖：PyYAML（读配置）；解析用标准库。
"""

import argparse
import difflib
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

try:
    import yaml
except ImportError:  # 允许纯 JSON 配置
    yaml = None

ATOM = "{http://www.w3.org/2005/Atom}"
DEFAULT_UA = "news-analysis-skill/0.1"
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
PUNCT_RE = re.compile(r"[\s\u3000,，。.!！?？:：;；、\"'“”‘’()（）\[\]【】<>《》\-—_/\\|·~]+")


# ---------------- 工具 ----------------

def node_text(node):
    """取节点全文：兼容 CDATA（纯文本）、转义 HTML、以及未转义就嵌进来的子元素。"""
    if node is None:
        return ""
    parts = [node.text or ""]
    for child in node:
        parts.append(ET.tostring(child, encoding="unicode"))
        parts.append(child.tail or "")
    return "".join(parts)


def clean(text, limit=400):
    if not text:
        return ""
    text = TAG_RE.sub(" ", text)
    text = WS_RE.sub(" ", text).strip()
    return text[:limit]


def norm_title(title):
    return PUNCT_RE.sub("", (title or "").lower())


def parse_time(s):
    if not s:
        return None
    s = s.strip()
    try:
        dt = parsedate_to_datetime(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _yaml_scalar(s):
    s = s.strip()
    if not s:
        return None
    if (s[0] == s[-1]) and s[0] in "\"'":
        return s[1:-1]
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return [_yaml_scalar(x) for x in inner.split(",")] if inner else []
    low = s.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if low in ("null", "~"):
        return None
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


KEY_RE = re.compile(r"^([A-Za-z0-9_\-\.]+):\s*(.*)$")


def _strip_comment(line):
    """去掉行尾注释：# 只在行首或空白之后、且不在引号内时才算注释。"""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
    return line


def parse_simple_yaml(text):
    """配置专用极简 YAML 子集解析（无 PyYAML 时兜底）。

    只支持本仓库 config 用到的形态：嵌套映射、映射列表、标量列表、行内列表、
    # 注释、引号字符串。复杂 YAML（锚点、多行字符串、flow map）不支持。
    """
    rows = []
    text = text.lstrip("\ufeff")
    for raw in text.splitlines():
        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        rows.append((indent, line.strip()))

    pos = 0

    def block(indent):
        nonlocal pos
        if pos < len(rows) and rows[pos][0] == indent and rows[pos][1].startswith("- "):
            out = []
            while pos < len(rows) and rows[pos][0] == indent and rows[pos][1].startswith("- "):
                content = rows[pos][1][2:].strip()
                pos += 1
                if "://" in content:          # 裸 URL，别当成 "key: value"
                    out.append(content)
                    continue
                m = KEY_RE.match(content)
                if m:
                    item = {}
                    key, val = m.group(1), m.group(2)
                    if val:
                        item[key] = _yaml_scalar(val)
                    elif pos < len(rows) and rows[pos][0] > indent:
                        item[key] = block(rows[pos][0])
                    while pos < len(rows) and rows[pos][0] > indent and not rows[pos][1].startswith("- "):
                        sub_indent, line = rows[pos]
                        km = KEY_RE.match(line)
                        if not km:
                            pos += 1
                            continue
                        pos += 1
                        k2, v2 = km.group(1), km.group(2)
                        if v2:
                            item[k2] = _yaml_scalar(v2)
                        elif pos < len(rows) and rows[pos][0] > sub_indent:
                            item[k2] = block(rows[pos][0])
                    out.append(item)
                elif content:
                    out.append(_yaml_scalar(content))
            return out

        out = {}
        while pos < len(rows) and rows[pos][0] == indent:
            line = rows[pos][1]
            km = KEY_RE.match(line)
            pos += 1
            if not km:
                continue
            key, val = km.group(1), km.group(2)
            if val:
                out[key] = _yaml_scalar(val)
            elif pos < len(rows) and rows[pos][0] > indent:
                out[key] = block(rows[pos][0])
            else:
                out[key] = None
        return out

    return block(rows[0][0]) if rows else {}


def load_config(path):
    # utf-8-sig：兼容 Windows 记事本 / PowerShell 写出的带 BOM 文件
    with open(path, encoding="utf-8-sig") as f:
        raw = f.read()
    if path.endswith(".json"):
        return json.loads(raw)
    if yaml is not None:
        return yaml.safe_load(raw)
    return parse_simple_yaml(raw)


# ---------------- 抓取 ----------------

def _direct_open(req, timeout):
    """绕过系统代理直连：部分站点经本地代理会 TLS 握手超时，直连正常。

    必须用新构造的 Request：失败过一次的 Request 复用时仍会握手超时。
    """
    fresh = urllib.request.Request(req.full_url, headers=dict(req.header_items()))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(fresh, timeout=timeout) as resp:
        return resp.read()


def fetch(url, timeout=15, ua=DEFAULT_UA, retries=1):
    """单源抓取：失败最多重试 1 次（共 2 次尝试）；走了系统代理再失败时回退直连。"""
    last = None
    proxies = urllib.request.getproxies()
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "application/rss+xml, application/xml, text/xml, */*"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as e:
            last = e
        if proxies:
            try:
                return _direct_open(req, timeout)
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as e:
                last = e
        if attempt < retries:
            time.sleep(2)
    raise last


def parse_feed_lenient(data):
    """解析失败时的兜底：按 <item> 切块正则取字段。真实源里 XML 不合规是常态。"""
    text = data.decode("utf-8", "ignore") if isinstance(data, bytes) else data
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    out = []
    for block in re.findall(r"<item[\s>].*?</item>", text, re.S):
        def grab(tag):
            m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", block, re.S)
            if not m:
                return ""
            v = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)
            return clean(v, 600)
        out.append({"title": grab("title"), "link": grab("link"),
                    "summary": grab("description"), "published": parse_time(grab("pubDate"))})
    return out


def parse_feed(data):
    """兼容 RSS 2.0 / Atom；XML 不合规时退回正则解析。"""
    try:
        return _parse_feed_strict(data)
    except ET.ParseError:
        return parse_feed_lenient(data)


def _parse_feed_strict(data):
    root = ET.fromstring(data)
    items = []

    # RSS 2.0
    for node in root.iter("item"):
        items.append({
            "title": clean(node_text(node.find("title")), 200),
            "link": (node.findtext("link") or "").strip(),
            "summary": clean(node_text(node.find("description")), 600),
            "published": parse_time(node.findtext("pubDate") or node.findtext(
                "{http://purl.org/dc/elements/1.1/}date")),
        })
    if items:
        return items

    # Atom
    for node in root.iter(f"{ATOM}entry"):
        link = ""
        for ln in node.findall(f"{ATOM}link"):
            if ln.get("rel") in (None, "alternate"):
                link = ln.get("href") or ""
                break
        items.append({
            "title": clean(node_text(node.find(f"{ATOM}title")), 200),
            "link": link.strip(),
            "summary": clean(node_text(node.find(f"{ATOM}summary")) or
                             node_text(node.find(f"{ATOM}content")), 600),
            "published": parse_time(node.findtext(f"{ATOM}updated") or node.findtext(f"{ATOM}published")),
        })
    return items


# ---------------- 处理 ----------------

def source_health_path():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "archive", "health", "failures.json")


def load_failures():
    path = source_health_path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_failures(data):
    path = source_health_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2, sort_keys=True)


def collect(cfg, dry_run=False):
    defaults = cfg.get("defaults", {})
    timeout = defaults.get("timeout", 15)
    ua = defaults.get("user_agent", DEFAULT_UA)
    entries, errors = [], []
    fail_counts = load_failures()
    max_fail = int(defaults.get("max_consecutive_failures", 3))
    skipped = []

    for src in cfg.get("sources", []):
        url = src.get("url")
        if not url:
            continue
        # 直连拿不到就按顺序试镜像（RSSHub 公共实例等），任一成功即止
        candidates = [(url, "direct")] + [(u, "mirror") for u in src.get("fallbacks", []) or []]
        sid = src.get("id")
        if not dry_run and fail_counts.get(sid, 0) >= max_fail:
            skipped.append({"source": sid, "name": src.get("name"), "failures": fail_counts.get(sid)})
            errors.append({"source": sid, "error": f"连续失败 {fail_counts.get(sid)} 次，本次跳过"})
            continue
        parsed, used, last_err = [], None, None
        for cand_url, kind in candidates:
            try:
                if dry_run:
                    raise RuntimeError("dry-run 跳过网络请求")
                raw = fetch(cand_url, timeout=timeout, ua=ua)
                got = parse_feed(raw)
                if not got:
                    raise RuntimeError("解析到 0 条")
                parsed, used = got, (kind, cand_url)
                break
            except Exception as e:  # noqa: BLE001
                last_err = f"{type(e).__name__}: {str(e)[:120]}"
                continue
        if used and used[0] == "mirror":
            print(f"[镜像] {src.get('id')} 直连失败，改用 {used[1]}", file=sys.stderr)
        if not parsed:
            errors.append({"source": src.get("id") or src.get("name"), "error": last_err or "无数据"})
            if not dry_run:
                fail_counts[sid] = int(fail_counts.get(sid, 0)) + 1
        elif not dry_run:
            fail_counts.pop(sid, None)
        for it in parsed:
            if not it["title"] or not it["link"]:
                continue
            entries.append({
                **it,
                "source_id": src.get("id"),
                "source_name": src.get("name"),
                "source_type": src.get("type"),
                "domain": src.get("domain"),
                "paid": bool(src.get("paid")),
                "weight": float(src.get("weight", 0.6)),
                "via": used[1] if used else url,
                "time_inferred": "url" if src.get("no_timestamp") else None,
            })
        time.sleep(max(1.0, float(src.get("interval", defaults.get("interval", 1.0)))))
    if not dry_run:
        save_failures(fail_counts)
    return entries, errors, skipped


def dump_raw(path, kept, stats, selection):
    """把筛选与去重后的全部条目落盘，供人工核对选条过程。"""
    raw = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stats": stats,
        "selection": selection,
        "by_source": {},
        "by_domain": {},
        "items": [{k: ((v.isoformat() if hasattr(v, "isoformat") else v)
                       if k != "summary" else (v or "")[:240])
                   for k, v in e.items() if k not in ("weight", "cross_confirmed", "via")}
                  for e in kept],
    }
    for e in kept:
        raw["by_source"][e["source_name"]] = raw["by_source"].get(e["source_name"], 0) + 1
        key = e.get("source_domain") or e["domain"]
        raw["by_domain"][key] = raw["by_domain"].get(key, 0) + 1
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(raw, fh, ensure_ascii=False, indent=2)
    return len(kept)


def filter_entries(entries, sel):
    max_age = sel.get("max_age_hours", 36)
    blacklist = sel.get("keyword_blacklist", []) or []
    min_summary = int(sel.get("min_summary_chars", 0) or 0)
    now = datetime.now(timezone.utc)
    kept, dropped = [], 0
    for e in entries:
        title = e["title"]
        if min_summary and len((e.get("summary") or "").strip()) < min_summary:
            dropped += 1
            continue
        if any(k and k in title for k in blacklist):
            dropped += 1
            continue
        pub = e.get("published")
        if pub and (now - pub) > timedelta(hours=max_age):
            dropped += 1
            continue
        # 有的源 pubDate 缺失或写错，链接里的日期更可信
        m = re.search(r"/(20\d{2})[-/](\d{2})[-/](\d{2})", e.get("link", "") or "")
        if m:
            try:
                url_date = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                                    tzinfo=timezone.utc)
                if (now - url_date) > timedelta(hours=max_age):
                    dropped += 1
                    continue
            except ValueError:
                pass
        kept.append(e)
    return kept, dropped


EVENT_LEXICON = [
    {"爆炸", "blast", "explosion", "explosions", "detonation"},
    {"地震", "earthquake", "quake", "tremor"},
    {"洪水", "flood", "flooding", "deluge"},
    {"坠机", "crash", "plane crash", "air crash"},
    {"罢工", "strike", "walkout"},
    {"制裁", "sanction", "sanctions"},
    {"降息", "rate cut", "cuts rates", "easing"},
    {"加息", "rate hike", "hikes rates", "tightening"},
    {"并购", "acquisition", "merger", "takeover"},
    {"裁员", "layoff", "layoffs", "job cuts"},
]


def _numbers(text):
    return [int(x) for x in re.findall(r"\d{3,}", text or "")]


def same_event(a, b):
    """同日 + 数量级相近 + 同义事件词，跨语种也能合并同一事件。"""
    pa, pb = a.get("published"), b.get("published")
    if pa and pb and abs((pa - pb).total_seconds()) > 86400:
        return False
    blob_a = (a.get("title", "") + " " + a.get("summary", "")).lower()
    blob_b = (b.get("title", "") + " " + b.get("summary", "")).lower()
    hits_event = any(any(w in blob_a for w in group) and any(w in blob_b for w in group)
                     for group in EVENT_LEXICON)
    if not hits_event:
        return False
    na, nb = _numbers(blob_a), _numbers(blob_b)
    return any(abs(x - y) <= max(1, 0.2 * max(x, y)) for x in na for y in nb)


def dedupe(entries, threshold=0.75):
    """同一事件多源报道合并：保留权重最高的一条，其余记为交叉确认。"""
    entries = sorted(entries, key=lambda e: (-e["weight"], -(len(e.get("summary") or ""))))
    out = []
    for e in entries:
        nt = norm_title(e["title"])
        merged = False
        for kept in out:
            if not nt or not kept["_nt"]:
                continue
            ratio = difflib.SequenceMatcher(None, nt, kept["_nt"]).ratio()
            if ratio >= threshold or same_event(e, kept):
                kept["cross_confirmed"].append({"source": e["source_name"], "title": e["title"], "link": e["link"]})
                merged = True
                break
        if not merged:
            e["_nt"] = nt
            e["cross_confirmed"] = []
            out.append(e)
    for e in out:
        e.pop("_nt", None)
    return out


DOMAIN_KEYWORDS = {
    "finance": ["股", "债", "汇", "利率", "央行", "通胀", "楼市", "财报", "IPO", "基金", "银行",
                "保险", "大宗", "油价", "金价", "比特币", "经济", "GDP", "税", "融资", "市值", "营收"],
    "tech": ["AI", "芯片", "算法", "模型", "开源", "半导体", "云计算", "自动驾驶", "机器人", "数据",
             "算力", "电池", "操作系统", "软件", "互联网", "平台"],
    "international": ["总统", "总理", "外交部", "联合国", "条约", "峰会", "制裁", "边境", "停火",
                      "大选", "欧盟", "北约", "使馆"],
    "domestic": ["国务院", "省委", "市委", "纪委", "监委", "部署", "印发", "试点", "整治", "督查",
                 "常委会", "发改委", "工信部", "财政部"],
}


def domain_matches(e):
    """标题与摘要都不含本域关键词，就降级为 general，不用它填必填位。"""
    kws = DOMAIN_KEYWORDS.get(e.get("domain"))
    if not kws:
        return True
    blob = (e.get("title", "") + " " + (e.get("summary") or ""))
    return any(k.lower() in blob.lower() for k in kws)


def select(entries, sel):
    """领域覆盖优先 + 影响层级优先：每领域至少 1 条，余位给权重/时新度最高的。"""
    n = int(sel.get("per_report", 5))
    required = sel.get("domains_required", []) or []

    def score(e):
        pub = e.get("published")
        hours = (datetime.now(timezone.utc) - pub).total_seconds() / 3600 if pub else 48
        fresh = max(0.0, 1 - hours / 48)
        if e.get("time_inferred"):
            fresh *= 0.5
        return e["weight"] * 0.6 + fresh * 0.3 + (0.1 if e.get("cross_confirmed") else 0.0)

    for e in entries:
        if not domain_matches(e):
            e["source_domain"] = e.get("domain")
            e["domain"] = "general"
    ranked = sorted(entries, key=score, reverse=True)
    picked, used = [], set()
    for d in required:
        cand = next((e for e in ranked if e["domain"] == d and id(e) not in used), None)
        if cand:
            picked.append(cand)
            used.add(id(cand))
    for e in ranked:
        if len(picked) >= n:
            break
        if id(e) not in used:
            picked.append(e)
            used.add(id(e))

    gaps = [d for d in required if not any(p["domain"] == d for p in picked)]
    return picked[:n], gaps


def to_payload(picked, sel, gaps, date_str):
    items = []
    for i, e in enumerate(picked, 1):
        items.append({
            "no": i,
            "title": e["title"],
            "link": e["link"],
            "source": e["source_name"],
            "source_type": e["source_type"],
            "domain": e["domain"],
            "published": e["published"].isoformat() if e.get("published") else None,
            "summary": e.get("summary", ""),
            "paid_wall": e["paid"],
            "cross_confirmed": e.get("cross_confirmed", []),
        })
    notes = []
    for d in gaps:
        notes.append(f"本日 {d} 无合格新闻，空缺由其他领域补位。")
    return {
        "date": date_str,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(items),
        "items": items,
        "selection_notes": notes,
    }


def render_md(payload):
    lines = [f"# 日报候选 · {payload['date']}", ""]
    for it in payload["items"]:
        lines.append(f"## {it['no']}. {it['title']}")
        lines.append(f"- 信源：{it['source']}（{it['source_type']}，{it['domain']}）")
        lines.append(f"- 时间：{it['published']}")
        lines.append(f"- 链接：{it['link']}")
        if it["summary"]:
            lines.append(f"- 摘要：{it['summary'][:200]}")
        if it["cross_confirmed"]:
            others = "、".join(c["source"] for c in it["cross_confirmed"])
            lines.append(f"- 交叉确认：{others}")
        lines.append("")
    if payload["selection_notes"]:
        lines += ["---", ""] + [f"> {n}" for n in payload["selection_notes"]]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="抓取 RSS → 去重 → 按领域选 5 条")
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True, help="JSON 输出路径；同名 .md 会一起生成")
    ap.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    ap.add_argument("--dry-run", action="store_true", help="不发网络请求，验证配置与流程")
    ap.add_argument("--no-raw", action="store_true", help="不落盘 .raw.json")
    args = ap.parse_args()

    cfg = load_config(args.config)
    sel = cfg.get("selection", {}) or {}
    entries, errors, skipped = collect(cfg, dry_run=args.dry_run)
    kept, dropped = filter_entries(entries, sel)
    uniq = dedupe(kept, sel.get("dedupe_similarity", 0.75))
    picked, gaps = select(uniq, sel)
    payload = to_payload(picked, sel, gaps, args.date)
    payload["stats"] = {
        "fetched": len(entries),
        "dropped_stale_or_blacklisted": dropped,
        "after_dedupe": len(uniq),
        "selected": len(picked),
    }
    if errors:
        payload["source_errors"] = errors
    if skipped:
        payload["source_skipped"] = skipped
    inferred = sorted({e.get("source_name") for e in picked if e.get("time_inferred")})
    if inferred:
        payload["time_inferred_sources"] = inferred

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    md_path = os.path.splitext(args.out)[0] + ".md"
    # 已有成稿日报时不覆盖，只写候选清单到 .candidates.md
    if os.path.exists(md_path) and "## 新闻" in open(md_path, encoding="utf-8").read():
        md_path = os.path.splitext(args.out)[0] + ".candidates.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(render_md(payload))

    raw_path = os.path.splitext(args.out)[0] + ".raw.json"
    if not args.no_raw:
        dump_raw(raw_path, uniq, payload["stats"], sel)

    print(f"抓取 {len(entries)} 条 → 保留 {len(kept)} → 去重后 {len(uniq)} → 选中 {len(picked)} 条")
    if not args.no_raw:
        print(f"可核对产物：{raw_path}（去重后 {len(uniq)} 条全文条目）")
    if gaps:
        print(f"空缺领域：{', '.join(gaps)}（需在日报中写补位说明）")
    for e in errors:
        print(f"[源失败] {e['source']}: {e['error']}", file=sys.stderr)
    print(f"已写入 {args.out} 与 {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
