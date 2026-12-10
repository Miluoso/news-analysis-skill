#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新闻分析 Skill · 报告可视化生成器

生成周报 2 张、月报 3 张 SVG 图表，纯标准库实现（无第三方依赖、无网络请求），
产物可直接提交进 git，GitHub / Markdown 原生渲染。

用法：
    python scripts/make_charts.py --data examples/chart-data.example.json --out charts/
    python scripts/make_charts.py --data my.json --out charts/ --only weekly-trend
"""

import argparse
import json
import math
import os
from xml.sax.saxutils import escape

# ---------- 全局样式 ----------
PALETTE = ["#2F6BFF", "#12A150", "#E4572E", "#8E44AD", "#0FA3B1", "#C9A227"]
PLOT_BG = "#FFFFFF"
GRID = "#E5E8ED"
AXIS = "#A8AEB8"
TEXT = "#1F2329"
SUB = "#6B7280"
FONT = ("-apple-system, BlinkMacSystemFont, 'PingFang SC', 'Microsoft YaHei', "
        "'Segoe UI', 'Noto Sans CJK SC', sans-serif")

SCENARIO_COLORS = {"基准": "#2F6BFF", "乐观": "#12A150", "悲观": "#E4572E", "黑天鹅": "#3A3A3A"}

W = 900
H = 460


def esc(s):
    return escape(str(s))


def fmt(v):
    """去掉多余的 .0"""
    if isinstance(v, float) and abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def text(x, y, s, size=12, fill=TEXT, anchor="start", weight="400", opacity=None, extra=""):
    o = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"{o}{extra}>{esc(s)}</text>')


def line(x1, y1, x2, y2, stroke=GRID, width=1, dash=None, opacity=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{width}"{d}{o}/>')


def circle(cx, cy, r, fill="none", stroke="none", width=1, opacity=None):
    o = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{width}"{o}/>')


def polyline(points, stroke, width=2.4, opacity=None, fill="none"):
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    o = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<polyline points="{pts}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"{o}/>')


def polygon(points, fill="none", stroke="none", width=1, opacity=None):
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    o = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{width}"{o}/>')


def rect(x, y, w, h, fill, rx=0, opacity=None, stroke="none"):
    o = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}"{o}/>')


def doc(body, title, w=W, h=H):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">
<title>{esc(title)}</title>
<rect width="{w}" height="{h}" fill="{PLOT_BG}"/>
{body}
</svg>
'''


def header(title, subtitle):
    return (text(40, 42, title, size=19, weight="600") +
            text(40, 66, subtitle, size=12, fill=SUB))


# ---------- 图 W1 趋势强度轨迹 ----------
def weekly_trend(data, path):
    weeks = data["weeks"]
    trends = data["trends"][:4]
    levels = [("弱信号", 1), ("强信号", 2), ("既定趋势", 3)]

    left, right, top, bottom = 96, 250, 104, 88
    x0, x1 = left, W - right
    y0, y1 = top, H - bottom

    def px(i):
        if len(weeks) == 1:
            return (x0 + x1) / 2
        return x0 + (x1 - x0) * i / (len(weeks) - 1)

    def py(level):
        return y1 - (y1 - y0) * (level - 1) / 2.0

    body = [header("图 W1 · 趋势强度轨迹",
                   "X 轴周次 / Y 轴信号成熟度 · 实心大点为强度跨级变化的拐点周")]
    # 泳道
    for name, lv in levels:
        y = py(lv)
        body.append(line(x0, y, x1, y, GRID, 1))
        body.append(text(x0 - 12, y + 4, name, size=11, fill=SUB, anchor="end"))
        # 泳道淡底
        body.append(rect(x0, y - 19, x1 - x0, 38, "#F7F8FA", rx=0, opacity="0.55"))
    for i, wk in enumerate(weeks):
        body.append(text(px(i), y1 + 26, wk, size=11.5, fill=SUB, anchor="middle"))

    # 折线
    for idx, t in enumerate(trends):
        color = PALETTE[idx % len(PALETTE)]
        pts = [(px(i), py(lv)) for i, lv in enumerate(t["levels"]) if lv is not None]
        if len(pts) > 1:
            body.append(polyline(pts, color))
        # 拐点（与前一点不同）
        prev = None
        for i, lv in enumerate(t["levels"]):
            if lv is None:
                continue
            cx, cy = px(i), py(lv)
            is_turn = prev is not None and lv != prev
            if is_turn:
                body.append(circle(cx, cy, 7.5, fill=color, stroke="#FFFFFF", width=2.5))
            else:
                body.append(circle(cx, cy, 4.2, fill="#FFFFFF", stroke=color, width=2.4))
            prev = lv
        # 线尾直标
        last = next(((i, lv) for i, lv in reversed(list(enumerate(t["levels"]))) if lv is not None), None)
        if last:
            i, lv = last
            body.append(text(px(i) + 14, py(lv) + 4, t["name"][:14], size=12, fill=color, weight="500"))

    if data.get("note"):
        body.append(text(40, H - 26, data["note"], size=11.5, fill=SUB))
    svg = doc("".join(body), "图 W1 趋势强度轨迹")
    _write(path, svg)
    return path


# ---------- 图 W2 信号评分卡气泡 ----------
def weekly_scorecard(data, path):
    items = data["signals"][:9]
    left, right, top, bottom = 92, 96, 104, 92
    x0, x1 = left, W - right
    y0, y1 = top, H - bottom

    def px(v):  # 1..5
        return x0 + (x1 - x0) * (v - 1) / 4.0

    def py(v):
        return y1 - (y1 - y0) * (v - 1) / 4.0

    body = [header("图 W2 · 信号评分卡",
                   "X 轴影响 / Y 轴新颖性 / 气泡大小=可行动性 · 右上角优先展开")]

    for v in range(1, 6):
        body.append(line(px(v), y0, px(v), y1, GRID, 1))
        body.append(line(x0, py(v), x1, py(v), GRID, 1))
        body.append(text(px(v), y1 + 26, v, size=11.5, fill=SUB, anchor="middle"))
        body.append(text(x0 - 14, py(v) + 4, v, size=11.5, fill=SUB, anchor="end"))
    body.append(text((x0 + x1) / 2, y1 + 52, "影响 (1→5)", size=12, fill=SUB, anchor="middle"))
    body.append(text(40, (y0 + y1) / 2, "新颖性 (1→5)", size=12, fill=SUB, anchor="middle",
                     extra=f' transform="rotate(-90 40 {(y0 + y1) / 2:.1f})"'))

    # 象限参考线（象限名只标在标题栏，避免压住气泡）
    body.append(line(px(3), y0, px(3), y1, AXIS, 1.2, dash="5 5", opacity="0.8"))
    body.append(line(x0, py(3), x1, py(3), AXIS, 1.2, dash="5 5", opacity="0.8"))
    body.append(text(px(3) + 6, y0 + 14, "高新颖", size=10, fill="#B0B6BF"))
    body.append(text(x1 - 4, py(3) + 16, "高影响", size=10, fill="#B0B6BF", anchor="end"))

    for i, s in enumerate(items):
        cx, cy = px(s["impact"]), py(s["novelty"])
        r = 9 + (s["actionability"] - 1) * 4.0
        total = s["impact"] + s["novelty"] + s["actionability"] + s.get("source_quality", 3)
        if total >= 14:
            fill, op = "#2F6BFF", "0.72"
        elif total >= 10:
            fill, op = "#8A9099", "0.55"
        else:
            fill, op = "#C9CDD4", "0.7"
        # 轻微错开避免重叠
        jitter = ((i % 3) - 1) * 6
        body.append(circle(cx + jitter, cy, r, fill=fill, opacity=op))
        body.append(circle(cx + jitter, cy, r, stroke="#FFFFFF", width=1.6))
        body.append(text(cx + jitter, cy + r + 15, s["name"][:10], size=11, fill=TEXT, anchor="middle"))

    # 气泡大小说明（放在标题栏右侧，不压气泡）
    lg = f'<g>{text(W - 210, 40, "气泡大小 = 可行动性", size=11, fill=SUB, anchor="end")}' \
         f'{circle(W - 186, 36, 6, fill="#C9CDD4", opacity="0.85")}' \
         f'{circle(W - 168, 36, 10, fill="#C9CDD4", opacity="0.85")}</g>'
    body.append(lg)
    if data.get("note"):
        body.append(text(40, H - 24, data["note"], size=11.5, fill=SUB))
    _write(path, doc("".join(body), "图 W2 信号评分卡"))
    return path


# ---------- 图 M1 多维评分雷达 ----------
def monthly_radar(data, path):
    trends = data["trends"][:3]
    dims = ["影响程度", "不确定性", "传导速度", "波及广度"]
    cx, cy, R = W / 2 - 40, H / 2 + 22, 132
    n = len(dims)

    def ang(i):
        return -math.pi / 2 + 2 * math.pi * i / n

    body = [header("图 M1 · 多维评分雷达",
                   "四个维度均 1–5 分 · 只画进入情景分析的趋势（最多 3 条）")]
    for ring in range(1, 6):
        pts = [(cx + R * ring / 5 * math.cos(ang(i)), cy + R * ring / 5 * math.sin(ang(i))) for i in range(n)]
        body.append(polygon(pts, stroke=GRID, width=1, fill=PLOT_BG if ring == 5 else "none"))
        body.append(text(cx + 4, cy - R * ring / 5 + 4, ring, size=10, fill="#B9BFC7"))
    for i, d in enumerate(dims):
        ex, ey = cx + R * math.cos(ang(i)), cy + R * math.sin(ang(i))
        body.append(line(cx, cy, ex, ey, GRID, 1))
        lx, ly = cx + (R + 30) * math.cos(ang(i)), cy + (R + 30) * math.sin(ang(i))
        anchor = "middle" if abs(math.cos(ang(i))) < 0.3 else ("start" if math.cos(ang(i)) > 0 else "end")
        body.append(text(lx, ly + 4, d, size=12, fill=SUB, anchor=anchor))

    for idx, t in enumerate(trends):
        color = PALETTE[idx % len(PALETTE)]
        vals = t["values"]
        pts = [(cx + R * vals[i] / 5 * math.cos(ang(i)), cy + R * vals[i] / 5 * math.sin(ang(i)))
               for i in range(n)]
        body.append(polygon(pts, fill=color, stroke=color, width=2.2, opacity="0.16"))
        body.append(polyline(pts + [pts[0]], color, width=2.2))
        for p in pts:
            body.append(circle(p[0], p[1], 3.6, fill=color))

    # 图例
    for idx, t in enumerate(trends):
        ly = 104 + idx * 24
        body.append(rect(W - 250, ly - 9, 14, 14, PALETTE[idx % len(PALETTE)], rx=3))
        body.append(text(W - 230, ly + 2, f"{t['name'][:16]}  ({t.get('id', 'T' + str(idx + 1))})",
                         size=12, fill=TEXT))
    if data.get("note"):
        body.append(text(40, H - 22, data["note"], size=11.5, fill=SUB))
    _write(path, doc("".join(body), "图 M1 多维评分雷达"))
    return path


# ---------- 图 M2 行业前景走势 ----------
def monthly_industry(data, path):
    months = data["months"]
    series = data["industries"][:6]
    left, right, top, bottom = 84, 250, 104, 84
    x0, x1 = left, W - right
    y0, y1 = top, H - bottom

    def px(i):
        if len(months) == 1:
            return (x0 + x1) / 2
        return x0 + (x1 - x0) * i / (len(months) - 1)

    def py(v):
        return y1 - (y1 - y0) * (v - 1) / 4.0

    body = [header("图 M2 · 行业前景走势",
                   "Y 轴综合前景分（1–5）· 线尾标注行业与本期排名 · 首期只有单点时不画折线")]
    for v in range(1, 6):
        body.append(line(x0, py(v), x1, py(v), GRID, 1))
        body.append(text(x0 - 12, py(v) + 4, fmt(float(v)), size=11, fill=SUB, anchor="end"))
    for i, m in enumerate(months):
        body.append(text(px(i), y1 + 26, m, size=11.5, fill=SUB, anchor="middle"))

    for idx, s in enumerate(series):
        color = PALETTE[idx % len(PALETTE)]
        pts = [(px(i), py(v)) for i, v in enumerate(s["scores"])]
        if len(pts) > 1:
            body.append(polyline(pts, color))
        for p in pts:
            body.append(circle(p[0], p[1], 4.0, fill="#FFFFFF", stroke=color, width=2.3))
        if pts:
            rank = s.get("rank")
            arrow = ""
            if s.get("rank_change"):
                arrow = " ↑" if s["rank_change"] > 0 else " ↓"
            label = s["name"][:12] + (f" #{rank}{arrow}" if rank else "") + f"  {fmt(s['scores'][-1])}"
            body.append(text(pts[-1][0] + 14, pts[-1][1] + 4, label, size=12, fill=color, weight="500"))

    if len(months) == 1:
        body.append(text(40, H - 24, "首期仅单点数据，折线暂缓；排名见月报表 A。", size=11.5, fill=SUB))
    elif data.get("note"):
        body.append(text(40, H - 24, data["note"], size=11.5, fill=SUB))
    _write(path, doc("".join(body), "图 M2 行业前景走势"))
    return path


# ---------- 图 M3 情景概率堆叠条 ----------
def monthly_scenario(data, path):
    rows = data["scenarios"][:4]
    left, right, top = 190, 60, 108
    x0, x1 = left, W - right
    row_h, gap = 52, 26
    n = max(len(rows), 1)
    h = top + n * (row_h + gap) + 92
    body = [header("图 M3 · 情景概率分布",
                   "每个趋势一行，四档情景概率堆叠 · 概率之和不必等于 100%")]

    order = ["基准", "乐观", "悲观", "黑天鹅"]
    for idx, r in enumerate(rows):
        y = top + idx * (row_h + gap)
        body.append(text(x0 - 18, y + row_h / 2 + 5, r["name"][:14], size=12.5, fill=TEXT, anchor="end"))
        body.append(rect(x0, y, x1 - x0, row_h, "#F2F3F5", rx=6))
        cursor = x0
        total = sum(r["probs"][k] for k in order if k in r["probs"]) or 100.0
        for k in order:
            if k not in r["probs"]:
                continue
            p = r["probs"][k]
            wseg = (x1 - x0) * p / total
            body.append(rect(cursor, y, wseg, row_h, SCENARIO_COLORS[k], opacity="0.92"))
            label = f"{p:g}%"
            if wseg >= 46:
                body.append(text(cursor + wseg / 2, y + row_h / 2 + 5, label, size=12,
                                 fill="#FFFFFF", anchor="middle", weight="600"))
            else:
                body.append(text(cursor + wseg + 6, y + row_h / 2 + 5, label, size=11, fill=SUB))
            cursor += wseg

    # 图例
    lx = x0
    ly = top + n * (row_h + gap) + 16
    for k in order:
        body.append(rect(lx, ly, 12, 12, SCENARIO_COLORS[k], rx=3))
        body.append(text(lx + 18, ly + 11, k, size=11.5, fill=SUB))
        lx += 84
    note = data.get("scenario_note") or data.get("note")
    if note:
        body.append(text(40, h - 20, note, size=11, fill=SUB))
    _write(path, doc("".join(body), "图 M3 情景概率分布", h=h))
    return path


def _write(path, svg):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)


BUILDERS = {
    "weekly-trend": ("weekly_trend", "weekly_trend.svg"),
    "weekly-scorecard": ("weekly_scorecard", "weekly_scorecard.svg"),
    "monthly-radar": ("monthly_radar", "monthly_radar.svg"),
    "monthly-industry": ("monthly_industry", "monthly_industry.svg"),
    "monthly-scenario": ("monthly_scenario", "monthly_scenario.svg"),
}

DISPATCH = {
    "weekly_trend": weekly_trend,
    "weekly_scorecard": weekly_scorecard,
    "monthly_radar": monthly_radar,
    "monthly_industry": monthly_industry,
    "monthly_scenario": monthly_scenario,
}


def main():
    ap = argparse.ArgumentParser(description="生成周报/月报可视化 SVG")
    ap.add_argument("--data", required=True, help="图表数据 JSON")
    ap.add_argument("--out", default="charts", help="输出目录")
    ap.add_argument("--only", action="append", help="只生成指定图表，可重复")
    args = ap.parse_args()

    with open(args.data, encoding="utf-8") as f:
        data = json.load(f)

    targets = args.only or list(BUILDERS)
    made = []
    for key in targets:
        if key not in BUILDERS:
            raise SystemExit(f"未知图表：{key}，可选：{', '.join(BUILDERS)}")
        section, filename = BUILDERS[key]
        payload = data.get(section.split("_")[0])
        if not payload:
            print(f"跳过 {key}（数据里没有 {section.split('_')[0]} 段）")
            continue
        out = os.path.join(args.out, filename)
        DISPATCH[section](payload, out)
        made.append(out)
        print(f"已生成 {out}")
    if not made:
        print("没有生成任何图表，请检查 --data 文件结构。")
    return made


if __name__ == "__main__":
    main()
