#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""记分：Brier、BSS、三项分解、bootstrap 置信区间，按 horizon / basis 分组。

    python scripts/score_forecasts.py
    python scripts/score_forecasts.py --json --bootstrap 5000

口径（见 references/14-预测台账.md）：
    BS       = mean((p - y)^2)                     0–1，越低越好
    baseline = 记录里冻结的 baseline 字段（预测作出时写入）
    BSS      = 1 - BS / BS_baseline                >0 才优于基线
    分解     = BS_unc = ȳ(1-ȳ)；BS_rel、BS_res 按 10 桶近似
    CI       = bootstrap 重抽样 2.5/97.5 分位
样本门槛：N<100 只报「方法演示」，不报准确率。
"""

import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from log_predictions import load  # noqa: E402

DEFAULT_LEDGER = "archive/predictions/predictions.jsonl"
BINS = 10
MIN_BIN = 10
MIN_REPORT = 100


def brier(pairs):
    return sum((p - y) ** 2 for p, y in pairs) / len(pairs)


def bootstrap_ci(pairs, b=2000, seed=7):
    rnd = random.Random(seed)
    n = len(pairs)
    stats = []
    for _ in range(b):
        sample = [pairs[rnd.randrange(n)] for _ in range(n)]
        stats.append(brier(sample))
    stats.sort()
    lo = stats[int(0.025 * len(stats))]
    hi = stats[int(0.975 * len(stats)) - 1]
    return round(max(0.0, lo), 4), round(min(1.0, hi), 4)


def decomposition(pairs):
    """按等宽 10 桶近似 Murphy 分解。"""
    n = len(pairs)
    y_bar = sum(y for _, y in pairs) / n
    buckets = {}
    for p, y in pairs:
        k = min(BINS - 1, int(p * BINS))
        buckets.setdefault(k, []).append((p, y))
    rel = res = 0.0
    for k, seg in buckets.items():
        nk = len(seg)
        fk = sum(p for p, _ in seg) / nk
        ok = sum(y for _, y in seg) / nk
        rel += nk * (fk - ok) ** 2
        res += nk * (ok - y_bar) ** 2
    return {
        "unc": round(y_bar * (1 - y_bar), 4),
        "rel": round(rel / n, 4),
        "res": round(res / n, 4),
        "bins": [{"range": f"{k*10}–{k*10+10}%", "n": len(seg),
                  "pred": round(sum(p for p, _ in seg) / len(seg), 3),
                  "obs": round(sum(y for _, y in seg) / len(seg), 3)}
                 for k, seg in sorted(buckets.items())],
    }


def report(rows, boot=2000):
    done = [r for r in rows if r.get("outcome") is not None]
    out = {"total": len(rows), "resolved": len(done), "pending": len(rows) - len(done)}
    if not done:
        return out
    pairs = [(float(r["p"]), int(r["outcome"])) for r in done]
    bs = brier(pairs)
    base_pairs = [(float(r.get("baseline") or 0.5), int(r["outcome"])) for r in done]
    bs_base = brier(base_pairs)
    lo, hi = bootstrap_ci(pairs, boot)
    dec = decomposition(pairs)
    out.update({
        "bs": round(bs, 4),
        "bs_baseline": round(bs_base, 4),
        "bss": round(1 - bs / bs_base, 4) if bs_base else None,
        "ci95": [lo, hi],
        "decomposition": {k: dec[k] for k in ("unc", "rel", "res")},
        "bins": dec["bins"],
        "groups": {},
        "stage": "方法演示" if len(done) < MIN_REPORT else "可报准确率",
    })
    for key in ("horizon", "basis"):
        g = {}
        for r in done:
            g.setdefault(r.get(key) or "未标注", []).append((float(r["p"]), int(r["outcome"])))
        out["groups"][key] = {k: {"n": len(v), "bs": round(brier(v), 4)} for k, v in sorted(g.items())}
    return out


def main():
    ap = argparse.ArgumentParser(description="预测记分")
    ap.add_argument("--ledger", default=DEFAULT_LEDGER)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--bootstrap", type=int, default=2000)
    args = ap.parse_args()

    rows = load(args.ledger)
    if not rows:
        print(f"台账为空或不存在：{args.ledger}", file=sys.stderr)
        return 2
    s = report(rows, args.bootstrap)
    if args.json:
        print(json.dumps(s, ensure_ascii=False, indent=2))
        return 0
    print(f"台账 {s['total']} 条：已回填 {s['resolved']}，待回填 {s['pending']}")
    if not s["resolved"]:
        print("尚无已回填预测，Brier 无法计算。")
        return 0
    print(f"BS {s['bs']}  基线 BS {s['bs_baseline']}  BSS {s['bss']}  95%CI [{s['ci95'][0]}, {s['ci95'][1]}]")
    d = s["decomposition"]
    print(f"分解：unc {d['unc']}  rel {d['rel']}  res {d['res']}（rel 越小越好，res 越大越好）")
    print(f"阶段：{s['stage']}（回填 {s['resolved']} 条，门槛 {MIN_REPORT} 条）")
    for key, g in s["groups"].items():
        print(f"按 {key}：")
        for k, v in g.items():
            print(f"  {k:<14} n={v['n']:<3} BS={v['bs']}")
    print("\n可靠度分箱（桶内 <10 条不作判读）：")
    for b in s["bins"]:
        flag = "" if b["n"] >= MIN_BIN else "  [样本不足]"
        print(f"  {b['range']:>8}  n={b['n']:<3} 预测 {b['pred']:.2f}  实际 {b['obs']:.2f}{flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
