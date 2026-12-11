#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校准图：可靠性图 + Brier 分解，输出 SVG。

    python scripts/make_calibration.py
    python scripts/make_calibration.py --out charts/forecast_calibration.svg

规则：桶内样本 <10 不画点，只在注记里说明；总数 <100 时图注标明“方法演示”。
配色沿用 40-可视化.md：纸底 #FCFBF8、墨 #17181A、青 #2F5D57、陶 #A45B3C、岩 #4A6480。
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from log_predictions import load  # noqa: E402
from score_forecasts import report  # noqa: E402

PAPER, INK, TEAL, CLAY, SLATE, STONE = "#FCFBF8", "#17181A", "#2F5D57", "#A45B3C", "#4A6480", "#7A786F"
MIN_BIN = 10


def svg_calibration(stats, width=720, height=560):
    pad = 64
    plot_w = width - 2 * pad - 150
    plot_h = height - 2 * pad - 60
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" role="img" aria-label="预测可靠度图">',
             f'<rect width="{width}" height="{height}" fill="{PAPER}"/>',
             f'<text x="{pad}" y="{pad - 22}" font-family="Georgia,serif" font-size="17" fill="{INK}">'
             f'可靠度：预测概率与实际发生率</text>']

    def X(v):
        return pad + v * plot_w

    def Y(v):
        return height - pad - 40 + (0 - v) * 0 + (1 - v) * plot_h

    parts.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(0)}" stroke="{STONE}" stroke-width="1"/>')
    parts.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(0)}" y2="{Y(1)}" stroke="{STONE}" stroke-width="1"/>')
    parts.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(1)}" stroke="{STONE}" '
                 f'stroke-width="1" stroke-dasharray="4 4"/>')
    for t in (0, 0.25, 0.5, 0.75, 1.0):
        parts.append(f'<text x="{X(t)}" y="{Y(0) + 20}" text-anchor="middle" font-size="11" '
                     f'font-family="Georgia,serif" fill="{STONE}">{int(t*100)}%</text>')
        parts.append(f'<text x="{X(0) - 10}" y="{Y(t) + 4}" text-anchor="end" font-size="11" '
                     f'font-family="Georgia,serif" fill="{STONE}">{int(t*100)}%</text>')

    for b in stats.get("bins", []):
        lo = int(b["range"].split("–")[0]) / 100
        hi = int(b["range"].split("–")[1].replace("%", "")) / 100
        cx, cy = X((lo + hi) / 2), Y(b["obs"])
        if b["n"] >= MIN_BIN:
            r = 5 + min(6, b["n"] / 10)
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{TEAL}" opacity="0.85"/>')
        else:
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.5" fill="none" stroke="{STONE}"/>')

    note = (f"BS {stats.get('bs')}  BSS {stats.get('bss')}  "
            f"95%CI [{stats.get('ci95', ['—', '—'])[0]}, {stats.get('ci95', ['—', '—'])[1]}]  "
            f"N={stats.get('resolved')}（{stats.get('stage', '')}）")
    parts.append(f'<text x="{pad}" y="{height - 18}" font-size="12" font-family="Georgia,serif" '
                 f'fill="{SLATE}">{note}</text>')
    parts.append(f'<text x="{X(0) + 4}" y="{Y(1) - 8}" font-size="11" font-family="Georgia,serif" '
                 f'fill="{CLAY}">实心点为样本 ≥{MIN_BIN} 的桶，空心点仅占位</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser(description="生成校准图")
    ap.add_argument("--ledger", default="archive/predictions/predictions.jsonl")
    ap.add_argument("--out", default="charts/forecast_calibration.svg")
    args = ap.parse_args()

    rows = load(args.ledger)
    if not rows:
        print(f"台账为空：{args.ledger}", file=sys.stderr)
        return 2
    stats = report(rows)
    if not stats.get("resolved"):
        print("尚无已回填预测，不生成校准图（避免空图误读）。")
        return 0
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg_calibration(stats))
    print(f"已生成 {args.out}（N={stats['resolved']}，BS={stats['bs']}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
