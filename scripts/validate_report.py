#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""报告校验器：把 SKILL.md 里的 15 条硬规则变成可执行检查。

模型可能漏规则，脚本不会。生成报告后先跑这一遍，不通过就改，改完再存档。
CI 跑同一个脚本，另外还有一组“故意破坏”测试，确保每条规则真的能抓到问题。

用法：
    python scripts/validate_report.py archive/daily/<YYYY-MM-DD>.md
    python scripts/validate_report.py examples/*.md --json
    python scripts/validate_report.py --kind daily --mode full report.md

退出码：0 通过（可带 warning）；1 有 error；2 参数或读取失败。
"""

import argparse
import json
import os
import re
import sys

# ---------------------------------------------------------------- 规则表

RULES = {
    "H1": "篇幅不超模式上限",
    "H2": "结构完整、顺序固定",
    "H3": "概率、强度、成熟度都要有依据",
    "H4": "信号必须落层（弱/强/既定）",
    "H5": "结论可追溯到日报编号或 T 编号",
    "H6": "STEEPLED 八维不缺",
    "H7": "四档情景齐全且含黑天鹅",
    "H8": "触发条件与关注指标可观察",
    "H9": "动作必须是动词",
    "H10": "职业三问与传导强度",
    "H11": "不编造：无数据不填数",
    "H12": "框架触发的情绪提示",
    "H13": "信源可信度必须写理由",
    "H14": "图表只画有分数的，并配读图结论",
    "H15": "评分卡分数与处置一致",
}

LIMITS = {
    "daily": {"lite": {"total": 1600, "story": 400, "stories": 3},
              "full": {"total": 1900, "story": 260, "stories": 5},
              "deep": {"total": None, "story": 1500, "story_min": 900, "stories": (10, 15)}},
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

# 日报四域与中文标签：JSON 里没有的域，报告必须写明空缺
DOMAINS = [("international", "国际"), ("finance", "财经"), ("tech", "科技"), ("domestic", "国内")]

ACTION_WORDS = ("暂缓", "锁定", "切换", "储备", "核验", "重算", "退出", "签", "压减", "计提",
                "重排", "测算", "核对", "冻结", "减仓", "询价", "报备", "替换", "验证", "复核",
                "核算", "比对", "准备", "观察", "停止", "启动")
BANNED_ACTION = ("关注", "留意", "保持敏感", "持续跟踪", "多加", "重视")
VAGUE_PRED = ("未来可能上涨", "未来可能下跌", "可能会涨", "可能会跌", "或许会", "大概会")
EMOTION_FRAMES = ("细节框架", "人情味", "冲突")
TRACE = re.compile(r"(D\d+[-－]\d+|D\d+|新闻\s*\d+|周\s*\d+[-－]\d+|W\d+[-－]\d+|#\d+|T\d+)")
PROB = ("极不可能", "不太可能", "很可能", "极有可能", "可能")


class Issue:
    def __init__(self, rule, level, msg, line=None, hint=None):
        self.rule = rule
        self.level = level
        self.msg = msg
        self.line = line
        self.hint = hint

    def as_dict(self):
        return {"rule": self.rule, "level": self.level,
                "msg": self.msg, "line": self.line, "hint": self.hint}

    def __str__(self):
        loc = f" 行{self.line}" if self.line else ""
        h = f" → {self.hint}" if self.hint else ""
        return f"[{self.level.upper():5}] {self.rule}{loc}  {self.msg}{h}"


# ---------------------------------------------------------------- 工具

def visible_chars(text):
    """正文统计：去掉表格行、图片与链接语法、markdown 符号，保留代码块内容。"""
    body = [ln for ln in text.splitlines() if not ln.strip().startswith("|")]
    t = "\n".join(body)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"[#>*`\s\-]", "", t)
    return len(t)


def lines_of(text):
    return text.splitlines()


def sections(text):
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
    for key, kind in (("月报", "monthly"), ("周报", "weekly"), ("日报", "daily")):
        if key in head:
            return kind
    return None


# ---------------------------------------------------------------- 通用检查

def check_common(text, issues):
    for i, ln in enumerate(lines_of(text), 1):
        if re.search(r"行动|建议|立即做|准备做|下一步", ln):
            for w in BANNED_ACTION:
                if w in ln and not any(v in ln for v in ACTION_WORDS):
                    issues.append(Issue("H9", "error", f"动作里出现空动作“{w}”", i,
                                        "换成暂缓/锁定/切换/储备/核验"))
        for v in VAGUE_PRED:
            if v in ln:
                issues.append(Issue("H3", "error", f"无约束预测“{v}”", i, "改写成两条分支"))
    # 概率必须给区间，否则无法进台账（H3）：只看正文，不看表格与“可能上升”这类普通表述
    for i, ln in enumerate(lines_of(text), 1):
        if ln.strip().startswith("|"):
            continue
        for w in PROB:
            if not re.search(rf"{w}\s*[（(]|概率[^。；]{{0,12}}{w}", ln):
                continue
            if not re.search(r"\d{1,3}\s*[–\-~至]\s*\d{1,3}\s*%", ln):
                issues.append(Issue("H3", "warn", f"概率表述“{w}”未给区间，无法计入台账", i,
                                    "写成“很可能（61–90%）”这样的区间"))
                break

    # 图表与读图（H14）
    lines = lines_of(text)
    for i, ln in enumerate(lines):
        if re.match(r"^!\[.*\]\(.*(charts/|\.svg|\.png)", ln):
            tail = "\n".join(lines[i:i + 3])
            if "读图" not in tail:
                issues.append(Issue("H14", "error", "图表后没有读图结论", i + 1,
                                    "每张图下面写一句这张图让你做什么"))
    # 反空转（H11）：整句重复、空话堆叠（跳过表格行与信源/元信息这类模板行）
    prose = "\n".join(l for l in lines_of(text)
                      if not l.strip().startswith(("|", "信源", "**元信息", "```"))
                      and not re.match(r"^\s*\d+[.、]\s*(事实|观点|驱动|框架|舆情|后续|行动)[：:]", l))
    sents = [x.strip() for x in re.split(r"[。！？\n]", prose) if len(x.strip()) >= 18]
    dups = {x for x in sents if sents.count(x) > 1}
    if dups:
        issues.append(Issue("H11", "warn", f"有 {len(dups)} 句在不同位置重复出现",
                            hint="重复句通常意味着没话说，删掉或换成具体内容"))
    hollow = ("显著提升", "整体向好", "值得关注", "具有重要意义", "未来可期", "不容忽视",
              "持续赋能", "全面提升", "深度赋能")
    hits = sum(text.count(w) for w in hollow)
    if hits >= 3:
        issues.append(Issue("H11", "warn", f"空话词出现 {hits} 次", hint="换成数字、主体或动作"))
    # 情感分布必须有样本量（H11）
    for i, ln in enumerate(lines, 1):
        if re.search(r"情感分布[：:]\s*[^，。]{0,12}\d+\s*%", ln) and "样本" not in ln:
            issues.append(Issue("H11", "warn", "写了情感分布但没标样本量", i))


def check_length(text, kind, mode, issues):
    limit = LIMITS[kind][mode]
    n = visible_chars(text)
    if limit.get("total") and n > limit["total"]:
        issues.append(Issue("H1", "error", f"总字数 {n} 超出上限 {limit['total']}（{mode} 模式）",
                            hint="先压报道框架与驱动归因，不要砍依据"))


# ---------------------------------------------------------------- 日报

def load_source_domains(report_path):
    """读同名 .json，取当日入选条目的领域分布；没有就返回 None。"""
    if not report_path:
        return None
    base = os.path.splitext(report_path)[0]
    for cand in (base + ".json", base + ".raw.json"):
        if os.path.exists(cand):
            try:
                with open(cand, encoding="utf-8-sig") as fh:
                    data = json.load(fh)
            except (OSError, ValueError):
                continue
            items = data.get("items") or []
            got = {i.get("domain") for i in items if i.get("domain")}
            if got:
                return got
    return None


def check_domain_coverage(text, mode, issues, report_path=None, source_json=None):
    """H2：规则写“每域至少 1 条”，就必须可校验——缺域要么有条目，要么有显式空缺说明。"""
    domains = None
    if source_json and os.path.exists(source_json):
        try:
            with open(source_json, encoding="utf-8-sig") as fh:
                domains = {i.get("domain") for i in (json.load(fh).get("items") or [])}
        except (OSError, ValueError):
            domains = None
    if domains is None:
        domains = load_source_domains(report_path)
    if not domains:
        return
    for key, label in DOMAINS:
        if key in domains:
            continue
        gap = re.search(rf"空缺[^\n]{{0,40}}{label}|{label}[^\n]{{0,20}}空缺", text)
        if not gap:
            issues.append(Issue("H2", "error", f"{label}域当日无条目，但报告未写空缺说明",
                                hint="写明该域空缺及由哪个域补位"))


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
        issues.append(Issue("H2", "error", "找不到新闻分节（## 新闻 …）", hint="每条新闻一个二级标题"))
        return
    expect = LIMITS["daily"][mode].get("stories", 5)
    if isinstance(expect, tuple):
        low, high = expect
        if not (low <= len(blocks) <= high):
            issues.append(Issue("H2", "error", f"{mode} 模式要求 {low}–{high} 条，实际 {len(blocks)} 条"))
    elif len(blocks) != expect:
        issues.append(Issue("H2", "warn", f"{mode} 模式要求 {expect} 条，实际 {len(blocks)} 条",
                            hint="不足要写空缺补位说明"))

    per = LIMITS["daily"][mode]["story"]
    floor = LIMITS["daily"][mode].get("story_min")
    for body, ln in blocks:
        n = visible_chars(body)
        if floor and n < floor:
            issues.append(Issue("H1", "error", f"单条 {n} 字，低于深度档下限 {floor}",
                                ln, "展开到预期差、八维与传导链，不要写成电报体"))
        if n > int(per * 1.1):
            issues.append(Issue("H1", "warn", f"单条 {n} 字，超过单条预算 {per}", ln))

        positions = []
        for name, pat in STEPS:
            m = re.search(pat, body)
            positions.append((name, m.start() if m else -1))
        missing = [n for n, p in positions if p < 0]
        if missing:
            issues.append(Issue("H2", "error", f"缺少步骤：{'、'.join(missing)}", ln, "7 步不可合并、不可省"))
        elif [p for _, p in positions] != sorted(p for _, p in positions):
            issues.append(Issue("H2", "error", "步骤顺序被打乱", ln, "按 1→7 固定顺序"))

        # 信源理由（H13）：只看信源块本身，不把别的步骤的“依据”算进来
        cut = re.search(r"\n\s*(1[.、]|[①一]\s*事实)", body)
        seg = body[:cut.start()] if cut else body[:400]
        if "信源" in seg and not re.search(r"依据|理由|第一手|可核查|交叉|原文可查|文件全文", seg):
            issues.append(Issue("H13", "error", "信源可信度没写理由", ln, "至少写出最关键的一条依据"))

        # 概率依据（H3）：依据要落在概率表述附近，且必须具体——出现数字、文件名或具名主体
        for w in PROB:
            for m in re.finditer(w, body):
                window = body[max(0, m.start() - 60): m.end() + 60]
                if not re.search(r"依据|先例|量化|时间表|无法评估|名单|有.{0,6}记录", window):
                    issues.append(Issue("H3", "error", f"概率表述“{w}”附近没有依据", ln,
                                        "紧跟着写先例/量化信号/时间表，写不出就写“概率无法评估”"))
                    break
                seg = re.search(r"依据[：:][^。；]{0,60}", window)
                if seg and not re.search(r"\d|公告|文件|法规|季报|财报|名单|通报|报告|「|“", seg.group(0)):
                    issues.append(Issue("H3", "warn", f"依据太空：“{seg.group(0)[:26]}”", ln,
                                        "给到数字、文件名或具名主体，否则等同于没写"))

        # 时间层次降级（H3）
        if "投射层" in body and not re.search(r"降一级|降级", body):
            issues.append(Issue("H3", "warn", "标了投射层但没写置信度降一级", ln))

        if mode == "deep":
            rows = [c.strip().strip("|").split("|")[0].strip()
                    for c in body.splitlines() if c.strip().startswith("|")]
            miss = [d for d in STEEPLED if d not in rows]
            if miss:
                issues.append(Issue("H6", "error", f"单条 STEEPLED 缺行：{'、'.join(miss)}", ln))
            if "排除" not in body:
                issues.append(Issue("H2", "error", "缺排除干扰因素", ln, "写明哪个看似相关的因素不是主因"))
            if not (re.search(r"预期", body) and re.search(r"实际", body)):
                issues.append(Issue("H2", "error", "缺预期差（预期 X / 实际 Y）", ln))
            evid = len(re.findall(r"依据[一二三1-3]|依据[：:]", body))
            if evid < 2:
                issues.append(Issue("H3", "error", f"概率依据只有 {evid} 条，深度档要求 2 条以上", ln))
            if len(re.findall(r"^[-*]\s*(?:\*\*)?\[?[^\n]{0,12}(?:群体|方)", body, re.M)) < 2 and "其他群体" not in body:
                issues.append(Issue("H2", "warn", "其他受影响群体不足 2 个", ln))

        # 框架情绪提示（H12）
        if any(f in body for f in EMOTION_FRAMES) and not re.search(r"情绪|放大", body):
            issues.append(Issue("H12", "error", "出现细节/人情味/冲突框架，但没写情绪放大提示", ln,
                                "加一句“本报道可能放大情绪反应”"))

    if mode == "deep":
        for board in ("宏观", "国际", "资本", "科技"):
            if board not in text:
                issues.append(Issue("H2", "error", f"缺板块：{board}", hint="十条按四大板块分组"))
        tail = next((v for k, v in sections(text).items() if "总结" in k or "大盘" in k), "")
        for need in ("共性信号", "跨域", "风险矩阵", "方法论"):
            if need not in tail:
                issues.append(Issue("H2", "error", f"大盘总结缺“{need}”"))

    sec = sections(text)
    overall = next((v for k, v in sec.items() if "整体评估" in k), "")
    if not overall:
        issues.append(Issue("H2", "error", "缺少整体评估"))
    else:
        if len(re.findall(r"(如果|若)[^\n]{0,40}?(走向|则|→)", overall)) < 2:
            issues.append(Issue("H2", "error", "条件化预测缺两条分支", hint="A 发生→X；A 未发生→Y"))
        for tier in ("弱信号", "强信号"):
            if tier not in overall:
                issues.append(Issue("H4", "error", f"整体评估缺“{tier}”分层"))
        if "既定趋势" not in overall:
            issues.append(Issue("H4", "warn", "没写“既定趋势”一档（没有就写“无”）"))

    career = next((v for k, v in sec.items() if "职业" in k), "")
    if not career:
        issues.append(Issue("H10", "error", "缺少职业影响模块"))
    else:
        if len(re.findall(r"[？?]", career)) < 2 and not re.search(r"直接|间接|传导", career):
            issues.append(Issue("H10", "error", "职业模块没做三问映射"))
        if "弱传导" in career and "替代解释" not in career:
            issues.append(Issue("H10", "warn", "传导强度为弱时应加“不宜作为决策唯一依据”"))
        if re.search(r"无直接|无关联", career) and "编造" not in career and "不" not in career:
            issues.append(Issue("H11", "warn", "三问全否时应写明不编造传导链"))


# ---------------------------------------------------------------- 周报

def check_weekly(text, mode, issues):
    lines = lines_of(text)
    # H6：八维必须作为表格行出现，不能靠正文别处提到某个词蒙过去
    rows = []
    for ln in lines:
        if ln.strip().startswith("|"):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if cells:
                rows.append(cells[0])
    missing = [d for d in STEEPLED if d not in rows]
    if len(missing) == len(STEEPLED):      # 没有 STEEPLED 表，退回正文检查
        missing = [d for d in STEEPLED if d not in text]
        if missing:
            issues.append(Issue("H6", "error", f"STEEPLED 缺：{'、'.join(missing)}",
                                hint="八维全扫，“无”也要写理由"))
    elif missing:
        issues.append(Issue("H6", "error", f"STEEPLED 表缺行：{'、'.join(missing)}",
                            hint="八维各占一行，标“无”也要写理由"))

    trend_heads = [(i, ln) for i, ln in enumerate(lines) if re.match(r"^###+\s*趋势", ln)]
    trend_bodies = []
    for idx, (i, ln) in enumerate(trend_heads):
        end = trend_heads[idx + 1][0] if idx + 1 < len(trend_heads) else len(lines)
        trend_bodies.append(("\n".join(lines[i:end]), i + 1, ln))

    for body, ln, head in trend_bodies:
        if not re.search(r"成熟度|既定趋势", body):
            issues.append(Issue("H4", "error", f"趋势「{head.strip('# ')}」没标成熟度", ln,
                                "写清处于弱信号、强信号还是既定趋势"))
        if not TRACE.search(body):
            issues.append(Issue("H5", "error", f"趋势「{head.strip('# ')}」没有任何编号引用", ln,
                                "追不到日报编号的趋势要删掉"))
        if "弱信号" not in body and "无，趋势已过苗头" not in body:
            issues.append(Issue("H4", "warn", f"趋势「{head.strip('# ')}」没写弱信号（没有就写“无”）", ln))

    if not re.search(r"竞争性假设|ACH", text):
        issues.append(Issue("H2", "error", "缺少 ACH 竞争性假设检验"))
    else:
        if len(set(re.findall(r"H[123]\b|假设[一二三123]", text))) < 2:
            issues.append(Issue("H2", "error", "ACH 至少并列 2 个假设"))

    if not re.search(r"追溯", text):
        issues.append(Issue("H5", "error", "缺少追溯清单"))

    watch = next((v for k, v in sections(text).items() if "下周关注" in k), "")
    if not watch:
        issues.append(Issue("H8", "error", "缺少下周关注（指标登记）"))
    else:
        rows = [r for r in watch.splitlines() if r.strip().startswith("|") and "---" not in r]
        data_rows = rows[1:] if rows else []
        if len(data_rows) < 2:
            issues.append(Issue("H8", "error", "下周关注至少 2 项"))
        for r in data_rows:
            cells = [c.strip() for c in r.strip("|").split("|")]
            if len(cells) < 5 or any(c in ("", "—", "-") for c in cells[-3:]):
                issues.append(Issue("H8", "error", f"关注项字段不全：{r.strip()[:40]}",
                                    hint="指标/来源/阈值/频率缺一项就删掉该行"))

    chance = next((v for k, v in sections(text).items() if "机会" in k), "")
    if chance:
        for bad in ("如果趋势延续", "如果情况恶化"):
            if bad in chance:
                issues.append(Issue("H8", "error", f"触发条件不可判定：“{bad}”"))

    sc = next((v for k, v in sections(text).items() if "评分卡" in k), "")
    if sc:
        for r in [x for x in sc.splitlines() if x.strip().startswith("|") and "---" not in x][1:]:
            cells = [c.strip() for c in r.strip("|").split("|")]
            nums = [int(c) for c in cells if c.isdigit()]
            if len(nums) >= 5:
                total, action = nums[-1], cells[-1]
                if total >= 14 and "深度" not in action:
                    issues.append(Issue("H15", "error", f"评分 {total} 应进趋势深度分析，实际“{action}”"))
                elif 10 <= total <= 13 and not ("简析" in action or "复核" in action):
                    issues.append(Issue("H15", "warn", f"评分 {total} 应“简析+下周复核”，实际“{action}”"))
                elif total <= 9 and not ("记录" in action or "不展开" in action):
                    issues.append(Issue("H15", "warn", f"评分 {total} 应仅记录，实际“{action}”"))


# ---------------------------------------------------------------- 月报

def check_monthly(text, mode, issues):
    sec = sections(text)
    names = " ".join(sec.keys())
    for need in ("总览", "轨迹", "评分"):
        if need not in names:
            issues.append(Issue("H2", "error", f"缺少{need}表"))

    if not re.findall(r"\bT\d+\b", text):
        issues.append(Issue("H5", "error", "没有任何 T 编号，无法追溯"))

    scen = next((v for k, v in sec.items() if "情景" in k), "") or text
    for k in ("基准", "乐观", "悲观", "黑天鹅"):
        if k not in scen:
            issues.append(Issue("H7", "error", f"情景分析里缺少{k}"))
    if "预警" not in scen:
        issues.append(Issue("H7", "error", "情景缺少早期预警信号"))
    if not re.search(r"触发条件|阈值", scen):
        issues.append(Issue("H7", "error", "情景缺少动态触发条件"))
    if "震荡" in scen and "暂不推演" not in scen:
        issues.append(Issue("H2", "error", "反复震荡的趋势不应进情景分析", hint="标注“暂不推演”"))

    ind = next((v for k, v in sec.items() if "行业" in k), "")
    if not ind:
        issues.append(Issue("H2", "warn", "没找到行业前景评估模块"))
        return
    m = re.search(r"表\s*A(.+?)(?=表\s*B|$)", ind, re.S)
    if m:
        rows = [r for r in m.group(1).splitlines() if r.strip().startswith("|") and "---" not in r][1:]
        for r in rows:
            if "行业" in r and ("综合" in r or "排名" in r):
                continue
            if re.search(r"T\d+", r) or "—" in r or "无 T" in r or "未覆盖" in r:
                continue
            issues.append(Issue("H5", "error", f"行业行未挂 T 编号：{r.strip()[:36]}"))
    b = re.search(r"表\s*B(.+)$", ind, re.S)
    if b:
        rows = [r for r in b.group(1).splitlines() if r.strip().startswith("|") and "---" not in r][1:]
        empty_hist = [r for r in rows[:6]
                      if len([c for c in r.strip("|").split("|")][1:3]) == 2
                      and any(c.strip() == "—" for c in r.strip("|").split("|")[1:3])]
        if empty_hist and "首期" not in ind:
            issues.append(Issue("H2", "warn", "表 B 往期列是“—”，但没注明首期无基线"))


# ---------------------------------------------------------------- 主流程

def validate(text, kind, mode, report_path=None, source_json=None):
    issues = []
    check_common(text, issues)
    check_length(text, kind, mode, issues)
    if kind == "daily":
        check_domain_coverage(text, mode, issues, report_path, source_json)
    {"daily": check_daily, "weekly": check_weekly, "monthly": check_monthly}[kind](text, mode, issues)
    return issues


SEMANTIC_ITEMS = [
    "数量级对不对",
    "时间对不对",
    "主体有没有错位",
    "依据是不是真依据",
    "概率与影响层级是否匹配",
    "传导链每一层是否独立成立",
    "有没有把相关写成因果",
    "空话清理",
    "重复检查",
    "读图结论是否落到动作",
]


def write_checklist(path, report):
    lines = [f"# 语义层人审清单", f"report: {report}", "reviewer: \"\"", "reviewed_at: \"\"", "items:"]
    for i, name in enumerate(SEMANTIC_ITEMS, 1):
        lines.append(f"  - id: S{i}")
        lines.append(f"    check: {name}")
        lines.append("    verdict: \"\"   # pass | fail | na")
        lines.append("    note: \"\"")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description="按硬规则校验报告")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--kind", choices=["daily", "weekly", "monthly"])
    ap.add_argument("--mode", choices=["lite", "full", "deep"], default="lite")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--source-json", default=None, help="当日抓取 JSON，用于核验领域覆盖")
    ap.add_argument("--checklist", default=None, help="把 10 项语义人审写成 YAML 骨架，输出到该路径")
    args = ap.parse_args()

    payload, failed = {}, False
    for p in args.paths:
        if not os.path.exists(p):
            print(f"找不到文件：{p}", file=sys.stderr)
            return 2
        text = open(p, encoding="utf-8-sig").read()
        kind = args.kind or guess_kind(p, text)
        if not kind:
            print(f"无法判断报告类型：{p}（用 --kind 指定）", file=sys.stderr)
            return 2
        if args.mode == "deep" and kind != "daily":
            print(f"{p}: 深度档仅用于日报，周报月报请用 lite/full", file=sys.stderr)
            return 2
        issues = validate(text, kind, args.mode, report_path=p, source_json=args.source_json)
        if args.checklist:
            write_checklist(args.checklist, p)
        payload[p] = {"kind": kind, "mode": args.mode, "chars": visible_chars(text),
                      "issues": [i.as_dict() for i in issues]}
        if any(i.level == "error" for i in issues):
            failed = True

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for p, r in payload.items():
            errs = sum(1 for i in r["issues"] if i["level"] == "error")
            warns = len(r["issues"]) - errs
            print(f"\n{p}  [{r['kind']}/{r['mode']}]  {r['chars']} 字  error {errs} / warn {warns}")
            for i in r["issues"]:
                print("  " + str(Issue(**{k: i[k] for k in ("rule", "level", "msg", "line", "hint")})))
            if not r["issues"]:
                print("  通过")
        print("\n说明：以上为形式层校验（结构、字段、编号、字数、词表、重复句）。"
              "语义层（依据是否成立、因果链是否独立、量级是否自洽）不在其中，按 "
              "references/98-质检清单.md 的 10 项人审，可用 --checklist 生成签字表。")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
