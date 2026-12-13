#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""预测台账：把报告里的概率预测写成 append-only JSONL，供回测与记分。

用法：
    python scripts/log_predictions.py archive/daily/<YYYY-MM-DD>.md
    python scripts/log_predictions.py archive/daily/*.md
    python scripts/log_predictions.py --list
    python scripts/log_predictions.py --resolve P-<YYYY-MM-DD>-001 --outcome 1 --src "https://…"

字段（见 references/14-预测台账.md）：
    id / made_at / text / event_def / p / p_band / basis / horizon /
    resolve_by / outcome / resolved_at / outcome_src / source_refs / baseline / notes

三条硬约束：
    1. p 用五级区间中点，原始区间保留在 p_band；
    2. resolve_by 在写入时算出并冻结，事后不得改；
    3. outcome 写入时必须是 null，回填只走 --resolve。
"""

import argparse
import glob
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

DEFAULT_LEDGER = "archive/predictions/predictions.jsonl"

# 五级区间 → 中点概率（区间 0–10 / 11–40 / 41–60 / 61–90 / 91–100）
BAND_POINT = [(0, 10, 0.05), (11, 40, 0.255), (41, 60, 0.505), (61, 90, 0.755), (91, 100, 0.955)]
VERBAL = {"极不可能": (0, 10), "不太可能": (11, 40), "可能": (41, 60),
          "很可能": (61, 90), "极有可能": (91, 100)}
HORIZON_DAYS = {"1w": 7, "1m": 31, "3m": 93, "12m+": 366}
RANGE = re.compile(r"(\d{1,3})\s*[–\-~至]\s*(\d{1,3})\s*%")
HORIZON = re.compile(r"(\d+\s*[–\-~至]\s*\d+\s*(?:周|个月|月|天|年)|半年以上|一年内|长期)")


def point_from_band(low, high):
    """区间 → 点概率：落在五级区间内用固定中点，其余用区间中点。"""
    for lo, hi, pt in BAND_POINT:
        if lo <= low and high <= hi:
            return pt
    return round((low + high) / 200, 4)


def horizon_tag(text):
    """从表述推断视野档位。"""
    if not text:
        return "1m"
    m = re.search(r"(\d+)\s*[–\-~至]\s*(\d+)\s*(周|个月|月|天|年)", text)
    if not m:
        if "半年以上" in text or "长期" in text:
            return "12m+"
        if "一年内" in text:
            return "12m+"
        return "1m"
    n, unit = int(m.group(2)), m.group(3)
    days = {"天": 1, "周": 7, "个月": 31, "月": 31, "年": 366}[unit] * n
    if days <= 10:
        return "1w"
    if days <= 45:
        return "1m"
    if days <= 120:
        return "3m"
    return "12m+"


def resolve_deadline(made_at, horizon):
    return (made_at + timedelta(days=HORIZON_DAYS.get(horizon, 31))).replace(microsecond=0)


def report_date(path):
    base = os.path.basename(path)
    m = re.search(r"(20\d{2})-(\d{2})-(\d{2})", base)
    if m:
        return "-".join(m.groups())
    m = re.search(r"(20\d{2})-W(\d{2})", base)
    if m:
        return f"{m.group(1)}-W{m.group(2)}"
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def story_blocks(text):
    lines = text.splitlines()
    heads = [i for i, ln in enumerate(lines) if re.match(r"^##\s", ln)]
    out = []
    for i in heads:
        if not re.match(r"^##\s*(新闻|情报|趋势)", lines[i]):
            continue
        nxt = next((j for j in heads if j > i), len(lines))
        title = re.sub(r"^##\s*", "", lines[i]).strip()
        out.append((title, "\n".join(lines[i + 1:nxt])))
    return out


def parse_claims(path):
    """抽取报告里的概率预测：区间、依据类型、期限。"""
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read()
    claims = []
    for title, body in story_blocks(text):
        for sent in re.split(r"[。；\n]", body):
            words = [w for w in VERBAL if w in sent]
            if not words:
                continue
            rng = RANGE.search(sent)
            low, high = (int(rng.group(1)), int(rng.group(2))) if rng else VERBAL[words[0]]
            if not (0 <= low <= high <= 100):
                continue
            hz = HORIZON.search(sent)
            horizon = horizon_tag(hz.group(1) if hz else "")
            basis = []
            if re.search(r"先例|同比|历史|参照", sent):
                basis.append("先例")
            if re.search(r"量化|数据|指标|统计|\d+\s*%|\d+\s*亿", sent):
                basis.append("量化信号")
            if re.search(r"时间表|生效|执行日起|文件|公告|决议", sent):
                basis.append("官方时间表")
            claims.append({
                "story": title,
                "text": re.split(r"[，,]", sent)[0][:80].strip() or sent[:80],
                "event_def": sent.strip()[:160],
                "p_low": low, "p_high": high,
                "p": point_from_band(low, high),
                "p_band": f"{low}–{high}%",
                "basis": "+".join(basis) or "未标注",
                "horizon": horizon,
            })
    return claims


def make_id(date, seq):
    return f"P-{date}-{seq:03d}"


def load(path):
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def append(path, recs):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        for r in recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def baseline_for(event_key, baselines):
    return float(baselines.get(event_key, 0.5))


def log_reports(paths, ledger, baselines_path, now=None):
    rows = load(ledger)
    seen = {(r.get("source_refs") or [""])[0] + "|" + r.get("text", "") for r in rows}
    baselines = {}
    if os.path.exists(baselines_path):
        with open(baselines_path, encoding="utf-8") as fh:
            baselines = json.load(fh).get("by_type", {})
    now = now or datetime.now(timezone.utc)
    added = []
    counters = {}
    for p in paths:
        date = report_date(p)
        counters.setdefault(date, max([int(r["id"].split("-")[-1]) for r in rows
                                      if r["id"].startswith(f"P-{date}-")] or [0]))
        for c in parse_claims(p):
            ref = f"{os.path.basename(p)}#{c['story']}"
            if f"{ref}|{c['text']}" in seen:
                continue
            counters[date] += 1
            rec = {
                "id": make_id(date, counters[date]),
                "made_at": now.replace(microsecond=0).isoformat(),
                "text": c["text"],
                "event_def": c["event_def"],
                "p": c["p"],
                "p_band": c["p_band"],
                "basis": c["basis"],
                "horizon": c["horizon"],
                "resolve_by": resolve_deadline(now, c["horizon"]).isoformat(),
                "outcome": None,
                "resolved_at": None,
                "outcome_src": None,
                "source_refs": [ref],
                "baseline": baseline_for(c["basis"], baselines),
                "notes": "",
            }
            added.append(rec)
            seen.add(f"{ref}|{c['text']}")
    if added:
        append(ledger, added)
    return added, rows + added


def parse_iso(value):
    """解析 ISO 时间；无时区按 UTC 处理，避免 aware/naive 混比。"""
    try:
        dt = datetime.fromisoformat(str(value))
    except (ValueError, TypeError):
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def resolve(ledger, pid, outcome, src=None, when=None):
    rows = load(ledger)
    hit = None
    for r in rows:
        if r["id"] == pid:
            hit = r
            break
    if not hit:
        return None
    when = when or datetime.now(timezone.utc)
    deadline = parse_iso(hit.get("resolve_by")) or when
    if when < deadline:
        raise ValueError(f"未到判定截止日 {hit['resolve_by']}，不得提前回填")
    hit["outcome"] = int(outcome)
    hit["resolved_at"] = when.replace(microsecond=0).isoformat()
    hit["outcome_src"] = src or ""
    with open(ledger, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return hit


CSV_FIELDS = ["id", "made_at", "text", "event_def", "p", "p_band", "basis", "horizon",
              "resolve_by", "outcome", "resolved_at", "outcome_src", "source_refs",
              "baseline", "notes"]


def export_csv(ledger, out):
    """JSONL → CSV，便于表格查看；JSONL 始终是唯一事实来源。"""
    import csv
    rows = load(ledger)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in rows:
            row = {k: r.get(k, "") for k in CSV_FIELDS}
            if isinstance(row["source_refs"], list):
                row["source_refs"] = ";".join(row["source_refs"])
            w.writerow(row)
    return len(rows)


def main():
    ap = argparse.ArgumentParser(description="预测台账（JSONL）")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--ledger", default=DEFAULT_LEDGER)
    ap.add_argument("--baselines", default="archive/predictions/baselines.json")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--resolve")
    ap.add_argument("--outcome", type=int, choices=[0, 1])
    ap.add_argument("--src", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--due", action="store_true", help="列出已到期或 7 天内到期的待回填记录")
    ap.add_argument("--export-csv", dest="export_csv", default=None)
    args = ap.parse_args()

    if args.export_csv:
        n = export_csv(args.ledger, args.export_csv)
        print(f"已导出 {n} 条 → {args.export_csv}（JSONL 仍为唯一事实来源）")
        return 0

    if args.resolve:
        if args.outcome is None:
            print("回填需要 --outcome 0 或 1", file=sys.stderr)
            return 2
        try:
            row = resolve(args.ledger, args.resolve, args.outcome, args.src)
        except ValueError as e:
            print(str(e), file=sys.stderr)
            return 2
        if not row:
            print(f"台账里没有 {args.resolve}", file=sys.stderr)
            return 2
        print(json.dumps(row, ensure_ascii=False, indent=2) if args.json
              else f"已回填 {row['id']}：outcome={row['outcome']}")
        return 0

    if args.due:
        rows = load(args.ledger)
        now = datetime.now(timezone.utc)
        due = []
        for r in rows:
            if r.get("outcome") is not None or r.get("status") == "voided":
                continue
            deadline = parse_iso(r.get("resolve_by"))
            if not deadline:
                continue
            days = (deadline - now).days
            if days <= 7:
                due.append((days, r))
        due.sort(key=lambda x: x[0])
        if not due:
            print("没有 7 天内到期的待回填记录")
        else:
            print("到期提醒（负数表示已逾期）：")
            for days, r in due:
                print(f"  {r['id']}  {days:+d} 天  {r.get('text', '')[:30]}  到期 {r.get('resolve_by')}")
        return 0

    if args.list:
        rows = load(args.ledger)
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            for r in rows:
                print(f"{r['id']}  p={r['p']:<6} {r['horizon']:<4} 到期 {r['resolve_by'][:10]}  "
                      f"{'已回填' if r['outcome'] is not None else ('已作废' if r.get('status') == 'voided' else '待回填')}  {r['text'][:30]}")
            voided = sum(1 for r in rows if r.get("status") == "voided")
        pending = sum(1 for r in rows if r["outcome"] is None and r.get("status") != "voided")
        print(f"\n共 {len(rows)} 条，待回填 {pending} 条" + (f"，作废 {voided} 条" if voided else ""))
        return 0

    if not args.paths:
        ap.print_help()
        return 2
    paths = []
    for pattern in args.paths:
        hits = sorted(glob.glob(pattern))
        paths.extend(hits or ([pattern] if os.path.exists(pattern) else []))
    added, rows = log_reports(paths, args.ledger, args.baselines)
    print(f"新增 {len(added)} 条，台账共 {len(rows)} 条：{args.ledger}")
    for r in added:
        print(f"  {r['id']}  p={r['p']}  {r['p_band']}  {r['horizon']}  到期 {r['resolve_by'][:10]}  {r['text'][:34]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
