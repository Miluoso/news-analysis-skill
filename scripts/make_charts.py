#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新闻分析 Skill · 报告图表生成

输出 SVG，纯标准库，无第三方依赖、无网络请求。产物可直接提交进 git。
视觉基调：财经研报排版，纸色底、细线、低饱和配色、衬线标题，图表本身不带装饰。

用法：
    python scripts/make_charts.py --data examples/chart-data.example.json --out charts/
    python scripts/make_charts.py --data my.json --out charts/ --only weekly-trend
"""

import argparse
import json
import math
import os
from xml.sax.saxutils import escape

# ---------------------------------------------------------------- 设计变量

W = 900

PAPER = "#FCFBF8"
INK = "#17181A"
GRAPHITE = "#4B4B4D"
MUTED = "#84837E"
RULE = "#E3DFD4"
RULE_SOFT = "#EDEAE2"

TEAL = "#2F5D57"
CLAY = "#A45B3C"
SLATE = "#4A6480"
SAND = "#A38B62"
STONE = "#7A786F"

SERIES = [TEAL, CLAY, SLATE, SAND, STONE]

SCENARIO = {
    "基准": TEAL,
    "乐观": SLATE,
    "悲观": CLAY,
    "黑天鹅": "#2A2A2C",
}

SERIF = ("'Source Han Serif SC','Noto Serif CJK SC','Songti SC',"
         "'STSong',Georgia,serif")
SANS = ("'Source Han Sans SC','Noto Sans CJK SC','PingFang SC',"
        "'Microsoft YaHei','Helvetica Neue',Arial,sans-serif")

MARGIN_L = 92
MARGIN_R = 214
HEAD = 100
FOOT = 62


def esc(s):
    return escape(str(s))


def fmt(v):
    if isinstance(v, float):
        if abs(v - round(v)) < 1e-9:
            return str(int(round(v)))
        return f"{v:.1f}"
    return str(v)


# ---------------------------------------------------------------- SVG 原语

def text(x, y, s, size=10, fill=INK, anchor="start", family=SANS,
         weight="400", spacing=None, opacity=None):
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"{ls}{op}>{esc(s)}</text>')


def rule(x1, y1, x2, y2, stroke=RULE, width=1.0, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{width}" shape-rendering="crispEdges"{d}/>')


def circle(cx, cy, r, fill="none", stroke="none", width=1.0, opacity=None):
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{width}"{op}/>')


def polyline(points, stroke, width=1.6):
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return (f'<polyline points="{pts}" fill="none" stroke="{stroke}" stroke-width="{width}" '
            f'stroke-linejoin="round" stroke-linecap="round"/>')


def polygon(points, fill="none", stroke="none", width=1.0, opacity=None):
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{width}"{op}/>')


def rect(x, y, w, h, fill, opacity=None):
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}"{op}/>'


MIN_POINTS = 3


def insufficient_overlay(points, h):
    """数据点少于 3 个时叠加提示，避免读者把单期数值当趋势。"""
    if points >= MIN_POINTS:
        return ""
    msg = f"样本不足（{points} 期），暂缓趋势判断"
    return (rect(0, 88, W, h - 110, "#FCFBF8", opacity="0.55")
            + text(W / 2, h / 2, msg, size=20, fill=MUTED, anchor="middle", family=SERIF))


def frame(body, kicker, title, h, note=None, points=None):
    parts = [rect(0, 0, W, h, PAPER)]
    parts.append(text(40, 40, kicker.upper(), size=8.5, fill=MUTED, spacing="2.2"))
    parts.append(text(40, 70, title, size=19, fill=INK, family=SERIF, spacing="0.3"))
    parts.append(rule(40, 88, W - 40, 88, RULE))
    if note:
        parts.append(text(40, h - 22, note, size=10, fill=MUTED))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
            f'viewBox="0 0 {W} {h}" role="img" aria-label="{esc(title)}">\n'
            f'<title>{esc(title)}</title>\n' + "".join(parts) + "".join(body)
            + (insufficient_overlay(points, h) if points is not None else "") + "\n</svg>\n")


def end_label(x, y, name, color, sub=None):
    """线尾标签：短色条 + 名称（+ 可选次级信息）。"""
    out = [rect(x, y - 3.4, 9, 1.8, color)]
    out.append(text(x + 14, y + 0.5, name, size=11, fill=INK))
    if sub:
        out.append(text(x + 14, y + 14, sub, size=9.5, fill=MUTED))
    return "".join(out)


def _stack_labels(items, min_gap=17.0):
    """线尾标签防重叠：按 y 排序后强制最小间距。"""
    ordered = sorted(items, key=lambda d: d["y"])
    for i in range(1, len(ordered)):
        prev, cur = ordered[i - 1], ordered[i]
        if cur["y"] - prev["y"] < min_gap:
            cur["y"] = prev["y"] + min_gap
    return ordered


def _write(path, svg):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)


# ---------------------------------------------------------------- 图 W1

def weekly_trend(data, path):
    weeks = data["weeks"]
    trends = data["trends"][:4]
    lanes = [("既定趋势", 3), ("强信号", 2), ("弱信号", 1)]
    h = 392
    x0, x1 = MARGIN_L, W - MARGIN_R
    y0, y1 = HEAD + 18, h - FOOT

    def px(i):
        if len(weeks) == 1:
            return (x0 + x1) / 2
        return x0 + (x1 - x0) * i / (len(weeks) - 1)

    def py(level):
        return y1 - (y1 - y0) * (level - 1) / 2.0

    body = []
    for label, lv in lanes:
        y = py(lv)
        body.append(rule(x0, y, x1, y, RULE, 1.0))
        body.append(text(x0 - 14, y + 3.4, label, size=9.5, fill=MUTED, anchor="end"))
    for i, wk in enumerate(weeks):
        body.append(text(px(i), y1 + 22, wk, size=9.5, fill=MUTED, anchor="middle"))

    labels = []
    for idx, t in enumerate(trends):
        color = SERIES[idx % len(SERIES)]
        levels = t["levels"]
        pts = [(px(i), py(lv)) for i, lv in enumerate(levels) if lv is not None]
        if len(pts) > 1:
            body.append(polyline(pts, color))
        prev = None
        for i, lv in enumerate(levels):
            if lv is None:
                continue
            cx, cy = px(i), py(lv)
            if prev is not None and lv != prev:
                body.append(circle(cx, cy, 3.6, fill=PAPER, stroke=color, width=1.8))
                body.append(circle(cx, cy, 1.5, fill=color))
            else:
                body.append(circle(cx, cy, 2.4, fill=color))
            prev = lv
        last = next(((i, lv) for i, lv in reversed(list(enumerate(levels))) if lv is not None), None)
        if last:
            i, lv = last
            labels.append({"x": px(i) + 12, "y": py(lv), "name": t["name"][:16], "color": color})

    for lab in _stack_labels(labels, 18.0):
        body.append(end_label(lab["x"], lab["y"], lab["name"], lab["color"]))

    svg = frame(body, "Weekly · Trend trajectory", "趋势强度轨迹", h, data.get("trend_note") or data.get("note"),
                 points=len(data.get("weeks") or []))
    _write(path, svg)
    return path


# ---------------------------------------------------------------- 图 W2

def weekly_scorecard(data, path):
    items = data["signals"][:9]
    h = 480
    x0, x1 = MARGIN_L, W - MARGIN_R
    y0, y1 = HEAD + 26, h - FOOT - 12

    def px(v):
        return x0 + (x1 - x0) * (v - 1) / 4.0

    def py(v):
        return y1 - (y1 - y0) * (v - 1) / 4.0

    body = []
    # 网格：仅浅色参考线，不设底色
    for v in range(1, 6):
        body.append(rule(x0, py(v), x1, py(v), RULE_SOFT, 1.0))
        body.append(text(x0 - 14, py(v) + 3.2, v, size=9.5, fill=MUTED, anchor="end"))
        body.append(text(px(v), y1 + 22, v, size=9.5, fill=MUTED, anchor="middle"))
    body.append(rule(x0, y0, x0, y1, RULE, 1.0))
    body.append(text((x0 + x1) / 2, y1 + 44, "影响程度", size=9, fill=MUTED, anchor="middle"))
    body.append(f'<text x="40" y="{(y0 + y1) / 2:.1f}" font-family="{SANS}" font-size="9" '
                f'fill="{MUTED}" text-anchor="middle" transform="rotate(-90 40 {(y0 + y1) / 2:.1f})">新颖性</text>')
    # 中位参考线
    body.append(rule(px(3), y0, px(3), y1, RULE, 1.0, dash="2 4"))
    body.append(rule(x0, py(3), x1, py(3), RULE, 1.0, dash="2 4"))

    for i, s in enumerate(items):
        cx, cy = px(s["impact"]), py(s["novelty"])
        r = 7 + (s["actionability"] - 1) * 3.4
        total = s["impact"] + s["novelty"] + s["actionability"] + s.get("source_quality", 3)
        color = TEAL if total >= 14 else (SAND if total >= 10 else STONE)
        body.append(circle(cx, cy, r, fill=color, opacity="0.10"))
        body.append(circle(cx, cy, r, stroke=color, width=1.3))
        name = s["name"][:10]
        need = len(name) * 10.2 + 10
        if cx + r + need < x1 + 24:
            body.append(text(cx + r + 8, cy + 3.4, name, size=10, fill=GRAPHITE))
        else:
            body.append(text(cx - r - 8, cy + 3.4, name, size=10, fill=GRAPHITE, anchor="end"))

    svg = frame(body, "Weekly · Signal scorecard", "信号评分卡", h,
                data.get("scorecard_note") or data.get("note"))
    _write(path, svg)
    return path


# ---------------------------------------------------------------- 图 M1

def monthly_radar(data, path):
    trends = data["trends"][:3]
    dims = ["影响程度", "不确定性", "传导速度", "波及广度"]
    h = 452
    cx, cy, R = 330, 240, 118
    n = len(dims)

    def ang(i):
        return -math.pi / 2 + 2 * math.pi * i / n

    body = []
    for ring in range(5, 0, -1):
        pts = [(cx + R * ring / 5 * math.cos(ang(i)), cy + R * ring / 5 * math.sin(ang(i)))
               for i in range(n)]
        body.append(polygon(pts, stroke=RULE if ring == 5 else RULE_SOFT, width=1.0))
    for i in range(n):
        ex, ey = cx + R * math.cos(ang(i)), cy + R * math.sin(ang(i))
        body.append(rule(cx, cy, ex, ey, RULE_SOFT, 1.0))
        lx = cx + (R + 34) * math.cos(ang(i))
        ly = cy + (R + 34) * math.sin(ang(i))
        anchor = "middle" if abs(math.cos(ang(i))) < 0.3 else ("start" if math.cos(ang(i)) > 0 else "end")
        body.append(text(lx, ly + 3.5, dims[i], size=10, fill=GRAPHITE, anchor=anchor))

    for idx, t in enumerate(trends):
        color = SERIES[idx % len(SERIES)]
        vals = t["values"]
        pts = [(cx + R * vals[i] / 5 * math.cos(ang(i)), cy + R * vals[i] / 5 * math.sin(ang(i)))
               for i in range(n)]
        body.append(polygon(pts, fill=color, stroke=color, width=1.6, opacity="0.07"))
        body.append(polygon(pts, fill="none", stroke=color, width=1.6))
        for p in pts:
            body.append(circle(p[0], p[1], 2.6, fill=PAPER, stroke=color, width=1.3))

    for idx, t in enumerate(trends):
        ly = 152 + idx * 26
        color = SERIES[idx % len(SERIES)]
        body.append(rect(W - 300, ly - 8, 9, 1.8, color))
        body.append(text(W - 284, ly - 2, t.get("id", "T%d" % (idx + 1)), size=9.5, fill=MUTED))
        body.append(text(W - 264, ly - 2, t["name"][:18], size=11, fill=INK))

    svg = frame(body, "Monthly · Multi-dimension profile", "多维评分", h,
                data.get("radar_note") or data.get("note"), points=1)
    _write(path, svg)
    return path


# ---------------------------------------------------------------- 图 M2

def monthly_industry(data, path):
    months = data["months"]
    series = data["industries"][:6]
    h = 392
    x0, x1 = MARGIN_L, W - MARGIN_R
    y0, y1 = HEAD + 18, h - FOOT

    def px(i):
        if len(months) == 1:
            return (x0 + x1) / 2
        return x0 + (x1 - x0) * i / (len(months) - 1)

    def py(v):
        return y1 - (y1 - y0) * (v - 1) / 4.0

    body = []
    for v in range(1, 6):
        body.append(rule(x0, py(v), x1, py(v), RULE if v in (1, 3, 5) else RULE_SOFT, 1.0))
        body.append(text(x0 - 14, py(v) + 3.2, v, size=9.5, fill=MUTED, anchor="end"))
    body.append(rule(x0, y0, x0, y1, RULE, 1.0))
    for i, m in enumerate(months):
        body.append(text(px(i), y1 + 22, m, size=9.5, fill=MUTED, anchor="middle"))

    labels = []
    for idx, s in enumerate(series):
        color = SERIES[idx % len(SERIES)]
        pts = [(px(i), py(v)) for i, v in enumerate(s["scores"])]
        if len(pts) > 1:
            body.append(polyline(pts, color))
        for p in pts:
            body.append(circle(p[0], p[1], 2.6, fill=PAPER, stroke=color, width=1.3))
        if pts:
            rank = s.get("rank")
            sub = None
            if rank:
                arrow = "↑" if s.get("rank_change", 0) > 0 else ("↓" if s.get("rank_change", 0) < 0 else "")
                sub = f"#{rank}{arrow} · {fmt(s['scores'][-1])}"
            labels.append({"x": pts[-1][0] + 12, "y": pts[-1][1],
                           "name": s["name"][:14], "color": color, "sub": sub})

    for lab in _stack_labels(labels, 30.0):
        body.append(end_label(lab["x"], lab["y"], lab["name"], lab["color"], lab.get("sub")))

    note = data.get("industry_note") or (data.get("note") if len(months) > 1 else None)
    svg = frame(body, "Monthly · Industry outlook", "行业前景走势", h, note, points=len(months))
    _write(path, svg)
    return path


# ---------------------------------------------------------------- 图 M3

def monthly_scenario(data, path):
    rows = data["scenarios"][:4]
    x0 = 196
    x1 = W - 60
    top = HEAD + 26
    row_h, gap = 26, 30
    n = max(len(rows), 1)
    h = top + n * (row_h + gap) + 96
    order = ["基准", "乐观", "悲观", "黑天鹅"]

    body = []
    for idx, r in enumerate(rows):
        y = top + idx * (row_h + gap)
        body.append(text(x0 - 16, y + row_h / 2 + 3.6, r["name"][:16], size=10.5, fill=GRAPHITE, anchor="end"))
        cursor = x0
        total = sum(r["probs"][k] for k in order if k in r["probs"]) or 100.0
        for k in order:
            if k not in r["probs"]:
                continue
            p = r["probs"][k]
            wseg = (x1 - x0) * p / total
            body.append(rect(cursor + 1, y, max(wseg - 2, 1), row_h, SCENARIO[k], opacity="0.88"))
            if wseg >= 54:
                body.append(text(cursor + wseg / 2, y + row_h / 2 + 3.6, f"{p:g}%",
                                 size=9.5, fill="#FFFFFF", anchor="middle", weight="500"))
            cursor += wseg

    ly = top + n * (row_h + gap) + 10
    lx = x0
    for k in order:
        body.append(rect(lx, ly, 8, 8, SCENARIO[k], opacity="0.88"))
        body.append(text(lx + 14, ly + 7.8, k, size=9.5, fill=MUTED))
        lx += 78

    svg = frame(body, "Monthly · Scenario probability", "情景概率分布", h,
                data.get("scenario_note") or data.get("note"))
    _write(path, svg)
    return path


# ---------------------------------------------------------------- 入口

BUILDERS = {
    "weekly-trend": ("weekly", "weekly_trend.svg", weekly_trend),
    "weekly-scorecard": ("weekly", "weekly_scorecard.svg", weekly_scorecard),
    "monthly-radar": ("monthly", "monthly_radar.svg", monthly_radar),
    "monthly-industry": ("monthly", "monthly_industry.svg", monthly_industry),
    "monthly-scenario": ("monthly", "monthly_scenario.svg", monthly_scenario),
}


def main():
    ap = argparse.ArgumentParser(description="生成周报/月报图表 SVG")
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", default="charts")
    ap.add_argument("--only", action="append")
    args = ap.parse_args()

    with open(args.data, encoding="utf-8") as f:
        data = json.load(f)

    for key in (args.only or list(BUILDERS)):
        if key not in BUILDERS:
            raise SystemExit(f"未知图表：{key}，可选：{', '.join(BUILDERS)}")
        section, filename, fn = BUILDERS[key]
        payload = data.get(section)
        if not payload:
            print(f"跳过 {key}（数据缺少 {section} 段）")
            continue
        out = os.path.join(args.out, filename)
        fn(payload, out)
        print(f"已生成 {out}")


if __name__ == "__main__":
    main()

