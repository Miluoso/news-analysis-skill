#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""报告校验器：把 SKILL.md 里的硬规则变成可执行的检查。

模型可能漏掉十条规则里的三条，脚本不会。生成报告后先跑这一遍，
不通过就改，改完再存。CI 也跑同一个脚本。

用法：
    python scripts/validate_report.py examples/daily-2026-12-10.md
    python scripts/validate_report.py archive/weekly/*.md --json
    python scripts/validate_report.py --kind daily --mode lite report.md

退出码：0 全部通过（可能有 warning）；1 存在 error；2 参数/读取失败。
"""

import argparse
import json
import os
import re
import sys

# ---------------------------------------------------------------- 规则表

RULES = {
    "H1": "篇幅上限（按模式）",
    "H2": "结构完整且顺序固定",
    "H3": "概率/强度/成熟度必须带依据",
    "H4": "结论可追溯（周报/月报）",
    "H5": "覆盖完整（STEEPLED 八维、四档情景）",
    "H6": "动作必须是动词，禁用空动作",
    "H7": "触发条件/关注指标必须可观察",
    "H8": "不编造：三问全否即停，无数据不填数",
}

LIMITS = {
    # kind: {mode: {total, story?, stories?}}
    "daily": {"lite": {"total": 1600, "story": 400, "stories": 3},
              "full": {"total": 1900, "story": 260, "stories": 5}},
    "weekly": {"lite": {"total": 1300}, "full": {"total": 1800}},
    "monthly": {"lite": {"total": 1600}, "full": {"total": 2500}},
}

STEPS = [
    ("信源", r"信源：|信源可信度|信源与可信度"),
    ("事实", r"事实剥离|发生了什么|事实[：:]"),
    ("观点", r"整体观点|影响层级|观点[：:]"),
    ("驱动", r"驱动归因|驱动因素|驱动[：:]"),
    ("框架", r"报道框架|叙事类型|框架[：:]"),
    ("舆情", r"群众反映|舆情|公众反应"),
    ("后续", r"后续判断|后续会怎样|后续与行动|后续[：:]"),
]

STEEPLED = ["社会", "技术", "经济", "环境", "政治", "法律", "伦理", "人口统计"]

ACTION_WORDS = ("暂缓", "锁定", "切换", "储备", "核验", "重算", "退出", "签", "压减", "计提",
                "重排", "测算", "核对", "冻结", "减仓", "询价", "报备", "替换", "验证", "复核")
BANNED_ACTION = ("关注", "留意", "保持敏感", "持续跟踪", "多加", "重视")
VAGUE_PRED = ("未来可能上涨", "未来可能下跌", "可能会涨", "可能会跌", "或许会", "大概会")
TRACE = re.compile(r"(D\d+[-－]\d+|D\d+|新闻\s*\d+|周\s*\d+[-－]\d+|W\d+[-－]\d+|#\d+)")
PROB = ("极不可能", "不太可能", "很可能", "极有可能", "可能")


class Issue:
    def __init__(self, rule, level, msg, line=None, hint=None):
        self.rule = rule
        self.level = level
        self.msg = msg
        self.line = line
        self.hint = hint

    def as_dict(self):
        return {"rule": self.rule, "level": self.level, "msg": self.msg,
                "line": self.line, "hint": self.hint}

    def __str__(self):
        loc = f" 行{self.line}" if self.line else ""
        h = f" → {self.hint}" if self.hint else ""
        return f"[{self.level.upper():5}] {self.rule}{loc}  {self.msg}{h}"


# ---------------------------------------------------------------- 工具

def strip_code(text):
    return re.sub(r"```.*?```", "``` ```", text, flags=re.S)


def visible_chars(text):
    """统计正文字数：去掉表格行、图片与链接语法、markdown 符号，保留代码块内容。"""
    body = [ln for ln in text.splitlines() if not ln.strip().startswith("|")]
    t = "\n".join(body)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"[#>*`\s\-]", "", t)
    return len(t)


def lines_of(text):
    """检测用：保留代码块内容，否则 ``` 里的信源块会被漏掉。"""
    return text.splitlines()


def find_line(lines, pattern):
    rx = re.compile(pattern)
    for i, ln in enumerate(lines, 1):
        if rx.search(ln):
            return i
    return None


def sections(text):
    """按二级标题切片：{'标题': '正文'}"""
    out, cur, buf = {}, "_preamble", []
    for ln in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", ln)
        if m:
            out[cur] = "\n".join(buf)
            cur, buf = m.group(1), []
        else:
            buf.append(ln)
    out[cur] = "\n".join(buf)
    return out


def guess_kind(path, text):
    name = os.path.basename(path).lower()
    for key, kind in (("daily", "daily"), ("weekly", "weekly"), ("monthly", "monthly"),
                      ("日报", "daily"), ("周报", "weekly"), ("月报", "monthly")):
        if key in name:
            return kind
    head = text[:400]
    if "月报" in head:
        return "monthly"
    if "周报" in head:
        return "weekly"
    if "日报" in head:
        return "daily"
    return None


# ---------------------------------------------------------------- 检查项

def check_length(text, kind, mode, issues):
    limit = LIMITS[kind][mode]
    n = visible_chars(text)
    if n > limit["total"]:
        issues.append(Issue("H1", "error", f"总字数 {n} 超出上限 {limit['total']}（{mode} 模式）",
                            hint="先压缩报道框架与驱动归因，不要砍依据"))


def check_daily(text, mode, issues):
    lines = lines_of(text)
    heads = [i for i, ln in enumerate(lines) if re.match(r"^##\s", ln)]
    blocks = []
    for i in heads:
        if not re.match(r"^##\s*新闻", lines[i]):
            continue
        nxt = next((j for j in heads if j > i), len(lines))
        blocks.append(("\n".join(lines[i:nxt]), i + 1))

    if not blocks:
        issues.append(Issue("H2", "error", "找不到新闻分节（## 新闻 …）", hint="每条新闻用 ## 新闻 N · 标题"))
        return
    expect = LIMITS["daily"][mode].get("stories", 5)
    if len(blocks) != expect:
        issues.append(Issue("H2", "warn", f"{mode} 模式要求 {expect} 条，实际 {len(blocks)} 条",
                            hint="不足要写空缺补位说明"))

    per = LIMITS["daily"][mode]["story"]
    for body, ln in blocks:
        n = visible_chars(body)
        if n > int(per * 1.1):  # 7 个步骤标签本身有开销，留 10% 余量
            issues.append(Issue("H1", "warn", f"单条 {n} 字，明显超过单条上限 {per}", ln))
        # 7 步齐全且顺序
        positions = []
        for name, pat in STEPS:
            m = re.search(pat, body)
            positions.append((name, m.start() if m else -1))
        missing = [n for n, p in positions if p < 0]
        if missing:
            issues.append(Issue("H2", "error", f"缺少步骤：{'、'.join(missing)}", ln,
                                "7 步不可合并、不可省"))
        else:
            seq = [p for _, p in positions]
            if seq != sorted(seq):
                issues.append(Issue("H2", "error", "步骤顺序被打乱", ln, "按 1→7 固定顺序"))
        # 信源必须带理由
        seg = body[:400]
        if re.search(r"信源", seg) and not re.search(r"依据|理由|因为|第一手|可核查|交叉", seg):
            issues.append(Issue("H3", "error", "信源可信度没写理由", ln, "至少写出最关键的一条依据"))
        # 概率带依据
        if any(p in body for p in PROB) and not re.search(r"依据|先例|量化|时间表|无法评估", body):
            issues.append(Issue("H3", "error", "出现概率表述但没有依据", ln, "写不出依据就写“概率无法评估”"))
        # 投射层降级
        if "投射层" in body and "降一级" not in body and "降级" not in body:
            issues.append(Issue("H3", "warn", "标了投射层但没写置信度降一级", ln))

    # 整体评估：条件化预测两条分支
    sec = sections(text)
    overall = next((v for k, v in sec.items() if "整体评估" in k), "")
    if overall:
        if len(re.findall(r"(如果|若)[^\n]{0,40}?(走向|则|→)", overall)) < 2:
            issues.append(Issue("H2", "error", "整体评估缺少两条分支的条件化预测",
                                hint="A 发生→X；A 未发生→Y"))
        if not re.search(r"弱信号|强信号|既定趋势", overall):
            issues.append(Issue("H2", "error", "整体评估缺少三层信号分层"))
    # 职业模块
    career = next((v for k, v in sec.items() if "职业" in k), "")
    if not career:
        issues.append(Issue("H2", "error", "缺少职业影响模块"))
    else:
        if not re.search(r"传导|直接|间接|无直接", career):
            issues.append(Issue("H8", "error", "职业模块没有三问映射或传导路径"))
        if re.search(r"无直接|全.{0,3}否|均.{0,3}否", career) and "编造" not in career and "不" not in career:
            issues.append(Issue("H8", "warn", "三问全否时应写明不编造传导链"))
        if "弱传导" in career and "替代解释" not in career:
            issues.append(Issue("H8", "warn", "传导强度为弱时应加“不宜作为决策唯一依据”提示"))


def check_weekly(text, mode, issues):
    lines = lines_of(text)
    for dim in STEEPLED:
        if dim not in text:
            issues.append(Issue("H5", "error", f"STEEPLED 缺“{dim}”这一维", hint="八维必须全扫，“无”也要写理由"))
    if not re.search(r"竞争性假设|ACH", text):
        issues.append(Issue("H2", "error", "缺少 ACH 竞争性假设检验"))
    else:
        heads = re.findall(r"H[123]\b|假设[一二三123]", text)
        if len(set(heads)) < 2:
            issues.append(Issue("H2", "error", "ACH 至少并列 2 个假设"))
    if "强信号" not in text or "弱信号" not in text:
        issues.append(Issue("H5", "error", "趋势分析里强弱信号必须同时出现（既定趋势可写“无”）"))
    if not re.search(r"追溯", text):
        issues.append(Issue("H4", "error", "缺少追溯清单"))
    # 每条趋势都要有编号引用
    trend_heads = [(i, ln) for i, ln in enumerate(lines) if re.match(r"^###+\s*趋势", ln)]
    for idx, (i, ln) in enumerate(trend_heads):
        end = trend_heads[idx + 1][0] if idx + 1 < len(trend_heads) else len(lines)
        block = "\n".join(lines[i:end])
        if not TRACE.search(block):
            issues.append(Issue("H4", "error", f"趋势「{ln.strip('# ').strip()}」没有任何编号引用", i + 1,
                                "追不到日报编号的趋势要删掉"))
    # 下周关注：来源 + 阈值 + 频率
    watch = next((v for k, v in sections(text).items() if "下周关注" in k), "")
    if not watch:
        issues.append(Issue("H7", "error", "缺少下周关注（指标登记）"))
    else:
        rows = [r for r in watch.splitlines() if r.strip().startswith("|") and "---" not in r]
        data_rows = rows[1:] if rows else []
        if len(data_rows) < 2:
            issues.append(Issue("H7", "error", "下周关注至少 2 项"))
        for r in data_rows:
            cells = [c.strip() for c in r.strip("|").split("|")]
            if len(cells) < 5 or any(c in ("", "—", "-") for c in cells[-3:]):
                issues.append(Issue("H7", "error", f"关注项字段不全：{r.strip()[:40]}",
                                    hint="指标 / 来源 / 阈值 / 频率缺一项就删掉该行"))
    # 评分卡与处置一致
    sc = next((v for k, v in sections(text).items() if "评分卡" in k), "")
    if sc:
        for r in [x for x in sc.splitlines() if x.strip().startswith("|") and "---" not in x][1:]:
            cells = [c.strip() for c in r.strip("|").split("|")]
            nums = [int(c) for c in cells if c.isdigit()]
            if len(nums) >= 5:
                total, action = nums[-1], cells[-1]
                if total >= 14 and "深度" not in action:
                    issues.append(Issue("H2", "error", f"评分 {total} 应进入趋势深度分析，实际写“{action}”"))
                elif 10 <= total <= 13 and not ("简析" in action or "复核" in action):
                    issues.append(Issue("H2", "warn", f"评分 {total} 应为“简析+下周复核”，实际写“{action}”"))
                elif total <= 9 and not ("记录" in action or "不展开" in action):
                    issues.append(Issue("H2", "warn", f"评分 {total} 应仅记录，实际写“{action}”"))


def check_monthly(text, mode, issues):
    sec = sections(text)
    names = " ".join(sec.keys())
    for need in ("总览", "轨迹", "评分"):
        if need not in names:
            issues.append(Issue("H2", "error", f"缺少{need}表"))
    trends = set(re.findall(r"\bT\d+\b", text))
    if not trends:
        issues.append(Issue("H4", "error", "没有任何 T 编号，无法追溯"))
    if "黑天鹅" not in text:
        issues.append(Issue("H5", "error", "缺少黑天鹅情景"))
    for k in ("基准", "乐观", "悲观"):
        if k not in text:
            issues.append(Issue("H5", "error", f"缺少{k}情景"))
    if "预警" not in text:
        issues.append(Issue("H7", "error", "情景缺少早期预警信号"))
    if not re.search(r"触发条件|阈值", text):
        issues.append(Issue("H7", "error", "情景缺少动态触发条件"))
    # 情景分析里不允许出现“反复震荡”的趋势
    scen = next((v for k, v in sec.items() if "情景" in k), "")
    if "震荡" in scen and "暂不推演" not in scen:
        issues.append(Issue("H2", "error", "反复震荡的趋势不应进入情景分析", hint="标注“暂不推演”"))
    # 表 A 每行要有 T 编号；表 B 的“—”只在首期允许
    ind = next((v for k, v in sec.items() if "行业" in k), "")
    if not ind:
        issues.append(Issue("H2", "warn", "没找到行业前景评估模块"))
    m = re.search(r"表\s*A(.+?)(?=表\s*B|$)", ind, re.S)
    if m:
        rows = [r for r in m.group(1).splitlines() if r.strip().startswith("|") and "---" not in r][1:]
        for r in rows:
            if "行业" in r and ("综合" in r or "排名" in r):
                continue
            if re.search(r"T\d+", r) or "—" in r or "无 T" in r or "未覆盖" in r:
                continue
            issues.append(Issue("H4", "error", f"行业行未挂 T 编号：{r.strip()[:36]}"))
    b = re.search(r"表\s*B(.+)$", ind, re.S)
    if b:
        rows = [r for r in b.group(1).splitlines() if r.strip().startswith("|") and "---" not in r][1:]
        empty_hist = [r for r in rows[:6] if len([c for c in r.strip("|").split("|")][1:3]) == 2
                      and any(c.strip() == "—" for c in r.strip("|").split("|")[1:3])]
        if empty_hist and "首期" not in ind:
            issues.append(Issue("H2", "warn", "表 B 的往期列是“—”，但没注明首期无基线"))


def check_common(text, issues):
    lines = lines_of(text)
    for i, ln in enumerate(lines, 1):
        if re.search(r"行动|建议|立即做|准备做|下一步", ln):
            for w in BANNED_ACTION:
                if w in ln:
                    if not any(v in ln for v in ACTION_WORDS):
                        issues.append(Issue("H6", "error", f"动作里出现空动作“{w}”", i,
                                            "换成暂缓/锁定/切换/储备/核验"))
        for v in VAGUE_PRED:
            if v in ln:
                issues.append(Issue("H3", "error", f"无约束预测“{v}”", i, "改写成两条分支"))
    # 图必须有读图结论
    for i, ln in enumerate(lines, 1):
        if re.match(r"^!\[.*\]\(.*charts/", ln):
            tail = "\n".join(lines[i:i + 3])
            if "读图" not in tail:
                issues.append(Issue("H2", "warn", "图表后没有读图结论", i))
    # 不得出现“暂无数据但给了数字”的痕迹：百分比要带来源口径提示
    if re.search(r"情感分布[：:]", text) and "样本" not in text:
        issues.append(Issue("H8", "warn", "写了情感分布但没标样本量"))


# ---------------------------------------------------------------- 主流程

def validate(text, kind, mode):
    issues = []
    check_common(text, issues)
    check_length(text, kind, mode, issues)
    {"daily": check_daily, "weekly": check_weekly, "monthly": check_monthly}[kind](text, mode, issues)
    return issues


def main():
    ap = argparse.ArgumentParser(description="按团队硬规则校验报告")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--kind", choices=["daily", "weekly", "monthly"], help="默认按文件名/内容猜")
    ap.add_argument("--mode", choices=["lite", "full"], default="lite")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    all_issues, failed = {}, False
    for p in args.paths:
        if not os.path.exists(p):
            print(f"找不到文件：{p}", file=sys.stderr)
            return 2
        text = open(p, encoding="utf-8-sig").read()
        kind = args.kind or guess_kind(p, text)
        if not kind:
            print(f"无法判断报告类型：{p}（用 --kind 指定）", file=sys.stderr)
            return 2
        issues = validate(text, kind, args.mode)
        all_issues[p] = {"kind": kind, "mode": args.mode,
                         "chars": visible_chars(text),
                         "issues": [i.as_dict() for i in issues]}
        if any(i.level == "error" for i in issues):
            failed = True

    if args.json:
        print(json.dumps(all_issues, ensure_ascii=False, indent=2))
    else:
        for p, r in all_issues.items():
            errs = sum(1 for i in r["issues"] if i["level"] == "error")
            warns = len(r["issues"]) - errs
            print(f"\n{p}  [{r['kind']}/{r['mode']}]  {r['chars']} 字  error {errs} / warn {warns}")
            for i in r["issues"]:
                print("  " + str(Issue(**{k: i[k] for k in ("rule", "level", "msg", "line", "hint")})))
            if not r["issues"]:
                print("  通过")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())


