#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""冻结基线：只用预测作出之前的历史窗口算气候态概率 q，写入 baselines.json。

    python scripts/freeze_baseline.py --ledger archive/predictions/predictions.jsonl
    python scripts/freeze_baseline.py --from 2026-11-10 --to 2026-12-10

为什么要单独一个脚本：基线若用评估集自己算，就是 look-ahead；
所以基线只能从「截止日之前已回填」的记录里算，并把窗口与规则写进文件。

事件类型键：优先用 basis（先例 / 量化信号 / 官方时间表 / 未标注），
样本不足时退回全局 q，并在文件里标注来源与样本量。
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from log_predictions import load  # noqa: E402

DEFAULT_LEDGER = "archive/predictions/predictions.jsonl"
DEFAULT_OUT = "archive/predictions/baselines.json"


def climate(rows, until):
    """按事件类型统计 until 之前已回填记录的发生率。"""
    by_type, all_done = {}, []
    for r in rows:
        if r.get("outcome") is None:
            continue
        resolved = r.get("resolved_at") or ""
        if until and resolved > until:
            continue
        all_done.append(r["outcome"])
        by_type.setdefault(r.get("basis") or "未标注", []).append(r["outcome"])
    q_all = round(sum(all_done) / len(all_done), 4) if all_done else 0.5
    by = {}
    for k, vals in by_type.items():
        by[k] = {"q": round(sum(vals) / len(vals), 4), "n": len(vals)}
    return q_all, len(all_done), by


def main():
    ap = argparse.ArgumentParser(description="冻结气候态基线")
    ap.add_argument("--ledger", default=DEFAULT_LEDGER)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--until", default=None, help="只用该时间点之前回填的记录，默认当前时刻")
    args = ap.parse_args()

    rows = load(args.ledger)
    until = args.until or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    q_all, n_all, by = climate(rows, until)
    payload = {
        "frozen_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "window_until": until,
        "rule": "气候态：该类型已回填记录的发生频率；样本 <20 时退回全局 q",
        "global": {"q": q_all, "n": n_all},
        "by_type": {k: v for k, v in by.items() if v["n"] >= 20} or {},
    }
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(f"基线已冻结：全局 q={q_all}（n={n_all}），类型级 {len(payload['by_type'])} 个 → {args.out}")
    if n_all < 20:
        print("样本不足 20，类型级基线不启用，记分时按全局 q 或 0.5 处理。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
