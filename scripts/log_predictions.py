#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""预测台账：把报告里的概率表述抽成可核验的记录，事后回填结果。

    python scripts/log_predictions.py archive/daily/2026-12-10.md
    python scripts/log_predictions.py --list
    python scripts/log_predictions.py --resolve 3f9ea48d --outcome 1
    python scripts/log_predictions.py archive/daily/*.md --ledger archive/predictions/ledger.csv

台账字段：id / 报告 / 日期 / 条目 / 断言 / 概率下界 / 概率上界 / 取值 / 期限 / 状态 / 结果 / Brier / 回填时间
概率取区间中点作为 p，Brier 分量 (p - outcome)^2，由 score_brier.py 汇总。
"""

import argparse
import csv
import glob
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

DEFAULT_LEDGER = "archive/predictions/ledger.csv"
FIELDS = ["id", "report", "date", "story", "claim", "p_low", "p_high", "p_mid",
          "horizon", "status", "outcome", "brier", "resolved_at"]

# 概率词 → 缺省区间（无数字时使用，仅作记录，不参与打分）
VERBAL = {"极不可能": (0, 10), "不太可能": (10, 40), "可能": (41, 60),
          "很可能": (61, 90), "极有可能": (91, 100)}

RANGE = re.compile(r"(\d{1,3})\s*[–\-~至]\s*(\d{1,3})\s*%")
HORIZON = re.compile(r"(\d+\s*[–\-~至]\s*\d+\s*(?:周|个月|月|天|年)|半年以上|一年内|长期)")


def report_date(path):
    m = re.search(r"(20\d{2})-(\d{2})-(\d{2})", os.path.basename(path))
    if m:
        return "-".join(m.groups())
    m = re.search(r"(20\d{2})-W(\d{2})", os.path.basename(path))
    if m:
        return f"{m.group(1)}-W{m.group(2)}"
    return ""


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
    """返回 [{story, claim, p_low, p_high, p_mid, horizon}]"""
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read()
    claims = []
    for title, body in story_blocks(text):
        for sent in re.split(r"[。；\n]", body):
            hit = [w for w in VERBAL if w in sent]
            if not hit:
                continue
            rng = RANGE.search(sent)
            if rng:
                low, high = int(rng.group(1)), int(rng.group(2))
            else:
                low, high = VERBAL[hit[0]]
            if not (0 <= low <= high <= 100):
                continue
            pre = re.split(r"[，,]", sent)[0][:60].strip()
            claim = pre or sent[:60]
            hz = HORIZON.search(sent)
            claims.append({
                "story": title,
                "claim": claim,
                "p_low": low, "p_high": high,
                "p_mid": round((low + high) / 200, 4),
                "horizon": hz.group(1) if hz else "",
            })
    return claims


def entry_id(report, story, claim):
    raw = f"{os.path.basename(report)}|{story}|{claim}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:8]


def load_ledger(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def save_ledger(path, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def append(paths, ledger):
    rows = load_ledger(ledger)
    seen = {r["id"] for r in rows}
    added = 0
    for p in paths:
        date = report_date(p)
        for c in parse_claims(p):
            rid = entry_id(p, c["story"], c["claim"])
            if rid in seen:
                continue
            rows.append({"id": rid, "report": os.path.basename(p), "date": date,
                         **{k: c[k] for k in ("story", "claim", "p_low", "p_high", "p_mid", "horizon")},
                         "status": "pending", "outcome": "", "brier": "", "resolved_at": ""})
            seen.add(rid)
            added += 1
    save_ledger(ledger, rows)
    return added, rows


def resolve(ledger, rid, outcome):
    rows = load_ledger(ledger)
    for r in rows:
        if r["id"] == rid:
            r["status"] = "resolved"
            r["outcome"] = str(int(outcome))
            r["brier"] = round((float(r["p_mid"]) - int(outcome)) ** 2, 4)
            r["resolved_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
            save_ledger(ledger, rows)
            return r
    return None


def main():
    ap = argparse.ArgumentParser(description="预测台账：抽取概率、回填结果")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--ledger", default=DEFAULT_LEDGER)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--resolve")
    ap.add_argument("--outcome", type=int, choices=[0, 1])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.resolve:
        if args.outcome is None:
            print("回填需要 --outcome 0 或 1", file=sys.stderr)
            return 2
        row = resolve(args.ledger, args.resolve, args.outcome)
        if not row:
            print(f"台账里没有 {args.resolve}", file=sys.stderr)
            return 2
        print(json.dumps(row, ensure_ascii=False, indent=2) if args.json
              else f"已回填 {row['id']}：outcome={row['outcome']} brier={row['brier']}")
        return 0

    if args.list:
        rows = load_ledger(args.ledger)
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            for r in rows:
                print(f"{r['id']}  {r['date']:10}  p={r['p_mid']}  {r['status']:8} "
                      f"outcome={r['outcome'] or '—'}  {r['story'][:22]}  {r['claim'][:30]}")
            print(f"\n共 {len(rows)} 条，待回填 {sum(1 for r in rows if r['status'] != 'resolved')} 条")
        return 0

    if not args.paths:
        ap.print_help()
        return 2
    paths = []
    for pattern in args.paths:
        paths.extend(sorted(glob.glob(pattern)) or ([pattern] if os.path.exists(pattern) else []))
    added, rows = append(paths, args.ledger)
    print(f"新增 {added} 条，台账共 {len(rows)} 条：{args.ledger}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
