#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""预测记分：读取台账，算 Brier 分数、命中率与区分度。

    python scripts/score_brier.py
    python scripts/score_brier.py --ledger archive/predictions/ledger.csv --json

指标定义：
  Brier     mean((p - outcome)^2)，p 取预测区间中点；0 最好，0.25 相当于无信息基线（结果均衡时）
  基线      全部用样本内基准率当常数预测的 Brier，用来判断模型是否优于“什么都不判断”
  命中率    p ≥ 0.5 判为“会发生”，与实际的吻合比例
  区分度    mean(p | 实际发生) - mean(p | 实际未发生)，越大说明越能分开两类
  可靠度    按概率分箱的实际发生率，用来看是否系统性高估或低估
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from log_predictions import load_ledger  # noqa: E402

BINS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0)]


def score(rows):
    done = [r for r in rows if r.get("status") == "resolved" and r.get("outcome") in ("0", "1")]
    out = {"total": len(rows), "pending": len(rows) - len(done), "resolved": len(done)}
    if not done:
        return out
    pairs = [(float(r["p_mid"]), int(r["outcome"])) for r in done]
    base = sum(o for _, o in pairs) / len(pairs)
    out.update({
        "brier": round(sum((p - o) ** 2 for p, o in pairs) / len(pairs), 4),
        "base_rate": round(base, 4),
        "brier_baseline": round(sum((base - o) ** 2 for _, o in pairs) / len(pairs), 4),
        "hit_rate": round(sum(1 for p, o in pairs if (p >= 0.5) == (o == 1)) / len(pairs), 4),
        "discrimination": round(
            (sum(p for p, o in pairs if o == 1) / max(1, sum(1 for _, o in pairs if o == 1)))
            - (sum(p for p, o in pairs if o == 0) / max(1, sum(1 for _, o in pairs if o == 0))), 4),
        "bins": [],
    })
    for lo, hi in BINS:
        seg = [(p, o) for p, o in pairs if lo <= p < hi or (hi == 1.0 and p == 1.0)]
        if seg:
            out["bins"].append({"range": f"{int(lo*100)}–{int(hi*100)}%", "n": len(seg),
                                "predicted": round(sum(p for p, _ in seg) / len(seg), 3),
                                "observed": round(sum(o for _, o in seg) / len(seg), 3)})
    return out


def main():
    ap = argparse.ArgumentParser(description="预测记分")
    ap.add_argument("--ledger", default="archive/predictions/ledger.csv")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rows = load_ledger(args.ledger)
    if not rows:
        print(f"台账为空或不存在：{args.ledger}（先用 log_predictions.py 记账）", file=sys.stderr)
        return 2
    s = score(rows)
    if args.json:
        print(json.dumps(s, ensure_ascii=False, indent=2))
        return 0
    print(f"台账 {s['total']} 条：已回填 {s['resolved']}，待回填 {s['pending']}")
    if not s["resolved"]:
        print("还没有已回填的预测，Brier 无法计算。")
        return 0
    verdict = "优于基线" if s["brier"] < s["brier_baseline"] else "不优于基线"
    print(f"Brier 分数 {s['brier']} | 基线（基准率 {s['base_rate']}）{s['brier_baseline']} → {verdict}")
    print(f"命中率 {s['hit_rate']} | 区分度 {s['discrimination']}")
    print("\n分箱可靠度：")
    for b in s["bins"]:
        print(f"  {b['range']:>8}  n={b['n']:<3} 预测 {b['predicted']:.2f}  实际 {b['observed']:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
