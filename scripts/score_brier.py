#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""记分（旧口径入口）：Brier、基线对比、命中率、区分度、分箱可靠度。

保留这个入口，是为了让早期只看这几项的人不必换命令；计算全部委托给
score_forecasts，口径只在一处维护，避免两套数字打架。

    python scripts/score_brier.py
    python scripts/score_brier.py --json
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from log_predictions import load  # noqa: E402
from score_forecasts import report  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="记分（BS / 基线 / 命中率 / 区分度 / 分箱）")
    ap.add_argument("--ledger", default="archive/predictions/predictions.jsonl")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rows = load(args.ledger)
    if not rows:
        print(f"台账为空或不存在：{args.ledger}", file=sys.stderr)
        return 2
    s = report(rows)
    if args.json:
        print(json.dumps(s, ensure_ascii=False, indent=2))
        return 0
    print(f"台账 {s['total']} 条：已回填 {s['resolved']}，待回填 {s['pending']}")
    if not s.get("resolved"):
        print("尚无已回填预测，Brier 无法计算。")
        return 0
    print(f"Brier 分数 {s['bs']} | 基线（气候态）{s['bs_baseline']} → "
          f"{'优于基线' if (s['bss'] or 0) > 0 else '不优于基线'}（BSS {s['bss']}）")
    print(f"命中率 {s['hit_rate']} | 区分度 {s['discrimination']} | 95%CI [{s['ci95'][0]}, {s['ci95'][1]}]")
    print("分箱可靠度（桶内 <10 条不作判读）：")
    for b in s["bins"]:
        flag = "" if b["n"] >= 10 else "  [样本不足]"
        print(f"  {b['range']:>8}  n={b['n']:<3} 预测 {b['pred']:.2f}  实际 {b['obs']:.2f}{flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
