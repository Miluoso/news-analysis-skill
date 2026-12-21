#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校准图：可靠度曲线 + Brier 三项分解，输出 SVG。

    python scripts/make_calibration.py
    python scripts/make_calibration.py --out charts/forecast_calibration.svg

规则：桶内样本 <10 只画空心占位点，不参与判读；回填总数 <100 在图面标“方法演示”；
尚无已回填预测时仍输出空态图（只有坐标、口径与分解栏，不画任何点）。
配色与字体沿用 make_charts.py / 40-可视化.md，画布宽 900px。
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from log_predictions import load  # noqa: E402
from score_forecasts import MIN_REPORT, report  # noqa: E402

PAPER, INK, TEAL, CLAY, SLATE, STONE = "#FCFBF8", "#17181A", "#2F5D57", "#A45B3C", "#4A6480", "#7A786F"
RULE = "#E3DFD4"
SERIF = ("'Source Han Serif SC','Noto Serif CJK SC','Songti SC',"
         "'STSong',Georgia,serif")
SANS = ("'Source Han Sans SC','Noto Sans CJK SC','PingFang SC',"
        "'Microsoft YaHei','Helvetica Neue',Arial,sans-serif")
MIN_BIN = 10
EMPTY_NOTE = "尚无已回填预测：只画坐标与口径，不画点、不报数"


def _fmt(value):
    return "—" if value is None else f"{value:.3f}"


def svg_calibration(stats, width=900, height=520):
    pad = 64
    plot_w = 460
    plot_h = height - 2 * pad - 70
    panel_x = pad + plot_w + 70
    panel_w = 190
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" role="img" aria-label="预测可靠度图与 Brier 分解">',
             f'<rect width="{width}" height="{height}" fill="{PAPER}"/>',
             f'<text x="{pad}" y="{pad - 24}" font-family="{SERIF}" font-size="19" fill="{INK}">'
             f'可靠度：预测概率与实际发生率</text>',
             f'<text x="{panel_x}" y="{pad - 24}" font-family="{SANS}" font-size="13" fill="{SLATE}">'
             f'Brier 三项分解</text>']

    def X(v):
        return pad + v * plot_w

    def Y(v):
        return height - pad - 50 - v * plot_h

    parts.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(0)}" stroke="{STONE}" stroke-width="1"/>')
    parts.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(0)}" y2="{Y(1)}" stroke="{STONE}" stroke-width="1"/>')
    parts.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(1)}" stroke="{STONE}" '
                 f'stroke-width="1" stroke-dasharray="4 4"/>')
    for t in (0, 0.25, 0.5, 0.75, 1.0):
        parts.append(f'<text x="{X(t)}" y="{Y(0) + 20}" text-anchor="middle" font-size="11" '
                     f'font-family="{SANS}" fill="{STONE}">{int(t * 100)}%</text>')
        parts.append(f'<text x="{X(0) - 10}" y="{Y(t) + 4}" text-anchor="end" font-size="11" '
                     f'font-family="{SANS}" fill="{STONE}">{int(t * 100)}%</text>')
    parts.append(f'<text x="{X(0.5)}" y="{Y(0) + 38}" text-anchor="middle" font-size="11" '
                 f'font-family="{SANS}" fill="{STONE}">预测概率</text>')

    bins = stats.get("bins", [])
    for b in bins:
        lo = int(b["range"].split("–")[0]) / 100
        hi = int(b["range"].split("–")[1].replace("%", "")) / 100
        cx, cy = X((lo + hi) / 2), Y(b["obs"])
        if b["n"] >= MIN_BIN:
            r = 5 + min(6, b["n"] / 10)
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{TEAL}" opacity="0.85"/>')
        else:
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.5" fill="none" stroke="{STONE}"/>')

    if not bins:
        parts.append(f'<text x="{X(0.5)}" y="{Y(0.55)}" text-anchor="middle" font-size="13" '
                     f'font-family="{SANS}" fill="{CLAY}">{EMPTY_NOTE}</text>')

    # 分解栏：rel（可靠性，越小越好）、res（分辨度，越大越好）、unc（不确定性，由基准率决定）
    dec = stats.get("decomposition") or {}
    rows = [("可靠性 rel", dec.get("rel"), "越小越好", CLAY),
            ("分辨度 res", dec.get("res"), "越大越好", TEAL),
            ("不确定性 unc", dec.get("unc"), "由基准率决定", STONE)]
    scale = max([v for _, v, _, _ in rows if isinstance(v, (int, float))] or [0.25])
    scale = max(scale, 0.25)
    for i, (label, value, hint, color) in enumerate(rows):
        y = pad + 8 + i * 62
        parts.append(f'<text x="{panel_x}" y="{y}" font-family="{SANS}" font-size="12" fill="{INK}">'
                     f'{label}</text>')
        parts.append(f'<rect x="{panel_x}" y="{y + 8}" width="{panel_w}" height="10" fill="none" '
                     f'stroke="{STONE}" stroke-width="0.8"/>')
        if isinstance(value, (int, float)):
            w = max(1.0, min(panel_w, value / scale * panel_w))
            parts.append(f'<rect x="{panel_x}" y="{y + 8}" width="{w:.1f}" height="10" fill="{color}" '
                         f'opacity="0.8"/>')
        parts.append(f'<text x="{panel_x}" y="{y + 36}" font-family="{SANS}" font-size="11" '
                     f'fill="{SLATE}">{_fmt(value) if isinstance(value, (int, float)) else "—"} · {hint}</text>')

    ci = stats.get("ci95") or ["—", "—"]
    bss_ci = stats.get("bss_ci95") or ["—", "—"]
    note = (f"BS {stats.get('bs', '—')}  95%CI [{ci[0]}, {ci[1]}]  "
            f"BSS {stats.get('bss', '—')} 95%CI [{bss_ci[0]}, {bss_ci[1]}]  "
            f"N={stats.get('resolved', 0)}")
    parts.append(f'<text x="{pad}" y="{height - 16}" font-size="11" font-family="{SANS}" '
                 f'fill="{SLATE}">{note}</text>')

    stage = stats.get("stage") or "方法演示"
    if (stats.get("resolved") or 0) < MIN_REPORT:
        parts.append(f'<text x="{width - pad}" y="{height - 16}" text-anchor="end" font-size="12" '
                     f'font-family="{SANS}" fill="{CLAY}">方法演示 · 样本不足（N&lt;{MIN_REPORT}）</text>')
    if bins:
        parts.append(f'<text x="{X(0) + 4}" y="{Y(1) - 8}" font-size="11" font-family="{SANS}" '
                     f'fill="{CLAY}">实心点为样本 ≥{MIN_BIN} 的桶，空心点仅占位；图注阶段：{stage}</text>')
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
        stats = {"resolved": 0, "bins": [], "stage": "方法演示", "decomposition": {}}
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg_calibration(stats))
    if stats.get("resolved"):
        print(f"已生成 {args.out}（N={stats['resolved']}，BS={stats['bs']}，{stats['stage']}）")
    else:
        print(f"已生成空态校准图 {args.out}（N=0，方法演示：尚无已回填预测）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
