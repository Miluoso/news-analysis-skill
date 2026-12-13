#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验器测试：合格样例通过，逐条规则被故意破坏时必须被抓到。

    python -m unittest discover -s tests -v
"""

import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import validate_report as v  # noqa: E402

DAILY_OK = """# 日报 · 2026-12-10

**元信息**：3 条

## 新闻 1 · 甲

```
信源：某官网　官方机构　可信度：高
```
依据：第一手文件，可交叉核验。

1. 事实：12-10 发文，利率降 25BP 至 1.50%，12-15 起执行。
2. 观点：行业级；无预期锚点，增量显著；利好偏多；扩面“可能（41–60%）”，依据是无先例。
3. 驱动：政策驱动，年末缺口。排除市场驱动，曲线未动。
4. 框架：事件框架加经济后果。
5. 舆情：暂无显著反应（官方公告）。触发点：否。
6. 后续：1–4 周看投放，观察社融分项，置信度中。报道层。
7. 行动：地方银行重排一季度信贷计划。

## 新闻 2 · 乙

```
信源：某公报　官方机构　可信度：高
```
依据：原文可查。

1. 事实：12-10 公布条例，税率 7.8%–35.3%，12-20 生效。
2. 观点：市场级；不及预期；利空偏空；下调“可能（41–60%）”，依据是有先例。
3. 驱动：地缘政治驱动。排除伦理驱动。
4. 框架：事件框架，叙事为经济后果。
5. 舆情：从业者分两派。触发点：是。议题：地区对立。
6. 后续：1–4 周看投资节奏，置信度中。投射层，短期置信度降一级。
7. 行动：出口车企重算单车税负。

## 新闻 3 · 丙

```
信源：某委官网　官方机构　可信度：高
```
依据：全文可查。

1. 事实：12-10 允许储能参与现货市场，2027-01-01 起在 8 省执行。
2. 观点：行业级；首次明确上限；利好偏多；扩围“很可能（61–90%）”，依据是有时间表。
3. 驱动：政策驱动。排除技术驱动。
4. 框架：主导价值框架。
5. 舆情：集成商态度正面。触发点：否。
6. 后续：1–4 周看细则密度，置信度：高。背景化层。
7. 行动：集成商重排产品序列。

## 3 条新闻整体评估

**共性信号**：涉及 1、2、3，强度：中。

**弱信号**：政策落地取决于细则（新闻 1、3）。

**强信号**：税率已生效（新闻 2）。

**既定趋势**：无。

**整体走向**：偏向分化。支撑为降息，制约为加税。

**条件化预测**：如果社融转正，走向为传导至实体；如果继续负增长，走向为分化加剧。

## 职业影响（硬件产品经理）

映射判断：直接出现？否。行业被影响？是。决策相关？是。

间接传导：加税 → 建厂 → 采购转移。强度：中。

行动建议：本周内按 35.3% 重算欧洲订单毛利。
"""

WEEKLY_OK = """# 周报 · 2026-W48

## 一、信号汇总

| 主题 | 次数 |
|---|---|
| 管制 | 5 |

## 二、趋势深度分析

### 趋势 A：出口管制收紧

成熟度=既定趋势。强信号：D6-2 细则含清单与生效日期。弱信号：无，趋势已过苗头阶段。

**ACH 竞争性假设**

| 假设 | 可推翻的证据 |
|---|---|
| H1 结构性 | 无第三国跟进 |
| H2 噪音 | 细则含 5 年期限 |

**STEEPLED**

| 维度 | 判断 |
|---|---|
| 社会 | 弱 |
| 技术 | 中 |
| 经济 | 强 |
| 环境 | 无 |
| 政治 | 强 |
| 法律 | 强 |
| 伦理 | 无 |
| 人口统计 | 无 |

## 四、机会预判

| 类型 | 内容 | 触发条件 |
|---|---|---|
| 机会 | 国产替代 | 验证 ≤6 个月（公告） |

## 五、下周关注

| # | 关注项 | 为什么重要 | 指标 | 来源 | 阈值 | 频率 |
|---|---|---|---|---|---|---|
| 1 | 审批时长 | 主驱动 | 天数 | 公告 | ≥90 天 | 每周 |
| 2 | 招标量 | 升级信号 | GWh | 周报 | <3GWh | 每周 |

## 六、评分卡

| 信号 | 新颖性 | 影响 | 信源 | 可行动性 | 综合 | 处置 |
|---|---|---|---|---|---|---|
| 出口新规 | 5 | 4 | 5 | 3 | 17 | 进入趋势深度分析 |
| 电价调整 | 2 | 4 | 4 | 3 | 13 | 本周简析，下周复核 |

## 附：追溯

出口管制 → D1-2、D6-2。
"""

MONTHLY_OK = """# 月报 · 2026-11

## 一、趋势总览

| # | 趋势 |
|---|---|
| T1 | AI 资本周期 |

## 二、走势轨迹

| 趋势 | 第1周 |
|---|---|
| T1 | 弱 |

## 三、多维评分矩阵

| 趋势 | 影响 |
|---|---|
| T1 | 5 |

## 五、情景分析

- 基准：描述。预警：订单增速回落。触发条件：阈值 ≥15%。
- 乐观：描述。预警：价格转正。
- 悲观：描述。预警：二手价格跌。
- 黑天鹅：描述。为什么不能忽略：假设反转。预警：清单出现算力条目。反复震荡的趋势暂不推演。

## 六、行业前景

### 表 A

| 排名 | 行业 | 综合 | 支撑趋势 |
|---|---|---|---|
| 1 | AI 算力 | 4.5 | T1 |

### 表 B

| 行业 | 前两期 | 上期 | 本期 |
|---|---|---|---|
| AI 算力 | 4 | 2 | 1 |

## 附：追溯

T1 → D45-1。
"""


def violations(text, kind, mode="lite"):
    return [(i.rule, i.level) for i in v.validate(text, kind, mode)]


def has(text, kind, rule, mode="lite"):
    return rule in [r for r, _ in violations(text, kind, mode)]


class BaselineTest(unittest.TestCase):
    def test_daily_ok(self):
        self.assertFalse([x for x in violations(DAILY_OK, "daily") if x[1] == "error"])

    def test_weekly_ok(self):
        self.assertFalse([x for x in violations(WEEKLY_OK, "weekly") if x[1] == "error"])

    def test_monthly_ok(self):
        self.assertFalse([x for x in violations(MONTHLY_OK, "monthly") if x[1] == "error"])


class RuleMutationTest(unittest.TestCase):
    """逐条规则：故意破坏一处，必须报对应编号。"""

    def test_H1_length(self):
        self.assertTrue(has(DAILY_OK + "填充" * 900, "daily", "H1"))

    def test_H2_missing_step(self):
        self.assertTrue(has(DAILY_OK.replace("4. 框架：事件框架加经济后果。", ""), "daily", "H2"))

    def test_H2_step_order(self):
        swapped = DAILY_OK.replace("3. 驱动：政策驱动，年末缺口。排除市场驱动，曲线未动。", "") \
                          .replace("4. 框架：事件框架加经济后果。", "4. 框架：事件框架加经济后果。\n3. 驱动：政策驱动。")
        self.assertTrue(has(swapped, "daily", "H2"))

    def test_H2_two_branches(self):
        self.assertTrue(has(DAILY_OK.replace("如果继续负增长，走向为分化加剧。", ""), "daily", "H2"))

    def test_H3_vague_prediction(self):
        self.assertTrue(has(DAILY_OK.replace("**整体走向**：偏向分化。", "**整体走向**：未来可能上涨。"), "daily", "H3"))

    def test_H3_probability_without_evidence(self):
        bad = re.sub(r"，依据是无先例。", "。", DAILY_OK)
        self.assertNotEqual(bad, DAILY_OK)
        self.assertTrue(has(bad, "daily", "H3"))

    def test_H4_tier_missing(self):
        self.assertTrue(has(DAILY_OK.replace("**弱信号**：政策落地取决于细则（新闻 1、3）。", ""), "daily", "H4"))

    def test_H4_weekly_maturity(self):
        bad = WEEKLY_OK.replace("成熟度=既定趋势。", "")
        self.assertTrue(has(bad, "weekly", "H4"))

    def test_H5_untraceable_trend(self):
        bad = WEEKLY_OK.replace("强信号：D6-2 细则含清单与生效日期。", "强信号：有细则落地。") \
                        .replace("出口管制 → D1-2、D6-2。", "")
        self.assertTrue(has(bad, "weekly", "H5"))

    def test_H6_steepled_dim(self):
        self.assertTrue(has(WEEKLY_OK.replace("| 环境 | 无 |", ""), "weekly", "H6"))

    def test_H7_black_swan(self):
        self.assertTrue(has(MONTHLY_OK.replace("黑天鹅", "极端"), "monthly", "H7"))

    def test_H7_warning_signal(self):
        self.assertTrue(has(MONTHLY_OK.replace("预警", "说明"), "monthly", "H7"))

    def test_H8_watch_fields(self):
        bad = WEEKLY_OK.replace("| 1 | 审批时长 | 主驱动 | 天数 | 公告 | ≥90 天 | 每周 |",
                                "| 1 | 审批时长 | 主驱动 | 天数 | — | — | — |")
        self.assertTrue(has(bad, "weekly", "H8"))

    def test_H8_vague_trigger(self):
        bad = WEEKLY_OK.replace("验证 ≤6 个月（公告）", "如果趋势延续")
        self.assertTrue(has(bad, "weekly", "H8"))

    def test_H9_filler_action(self):
        bad = DAILY_OK.replace("7. 行动：地方银行重排一季度信贷计划。", "7. 行动：建议持续关注利率变化。")
        self.assertTrue(has(bad, "daily", "H9"))

    def test_H10_career_missing(self):
        self.assertTrue(has(re.sub(r"## 职业影响[\s\S]*$", "", DAILY_OK), "daily", "H10"))

    def test_H11_no_fabrication(self):
        bad = DAILY_OK.replace("5. 舆情：从业者分两派。", "5. 舆情：情感分布：负面60%/中立30%/正面10%。从业者分两派。")
        self.assertIn(("H11", "warn"), violations(bad, "daily"))

    def test_H12_emotion_note(self):
        bad = DAILY_OK.replace("4. 框架：事件框架加经济后果。", "4. 框架：细节框架，叙事含人情味。")
        self.assertTrue(has(bad, "daily", "H12"))

    def test_H13_source_reason(self):
        bad = DAILY_OK.replace("依据：第一手文件，可交叉核验。", "")
        self.assertTrue(has(bad, "daily", "H13"))

    def test_H14_chart_reading_note(self):
        bad = WEEKLY_OK.replace("## 附：追溯", "![图](../charts/weekly_trend.svg)\n\n## 附：追溯")
        self.assertTrue(has(bad, "weekly", "H14"))

    def test_H15_scorecard_action(self):
        bad = WEEKLY_OK.replace("| 出口新规 | 5 | 4 | 5 | 3 | 17 | 进入趋势深度分析 |",
                                "| 出口新规 | 5 | 4 | 5 | 3 | 17 | 仅记录 |")
        self.assertTrue(has(bad, "weekly", "H15"))


class FetchRulesTest(unittest.TestCase):
    """抓取层规则的单元测试：同一事件合并、领域关键词闸门、摘要长度门槛。"""

    def setUp(self):
        import importlib, sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
        self.f = importlib.reload(importlib.import_module("fetch_news"))

    def test_same_event_cross_language(self):
        from datetime import datetime, timezone
        t = datetime(2026, 12, 12, 2, tzinfo=timezone.utc)
        a = {"title": "Massive blast at Serbian explosives factory",
             "summary": "more than 600 people received treatment", "published": t}
        b = {"title": "塞尔维亚首都郊区爆炸致约700人受伤",
             "summary": "发生爆炸，已造成约700人受伤", "published": t}
        self.assertTrue(self.f.same_event(a, b))

    def test_same_event_rejects_different_topic(self):
        from datetime import datetime, timezone
        t = datetime(2026, 12, 12, 2, tzinfo=timezone.utc)
        a = {"title": "央行下调利率", "summary": "降息 25 个基点", "published": t}
        b = {"title": "地震致 700 人受伤", "summary": "地震伤亡统计", "published": t}
        self.assertFalse(self.f.same_event(a, b))

    def test_domain_gate(self):
        ok = {"domain": "finance", "title": "央行下调利率", "summary": "降息 25 个基点"}
        bad = {"domain": "finance", "title": "安徽发布暴雪蓝色预警", "summary": "气象台发布预警"}
        self.assertTrue(self.f.domain_matches(ok))
        self.assertFalse(self.f.domain_matches(bad))


class DomainCoverageTest(unittest.TestCase):
    def _report(self, gap_line):
        return ("# 日报 · x\n\n" + gap_line + "\n\n## 新闻 1 · a\n\n```\n信源：x　官方　可信度：高\n```\n"
                "依据：文件可查。\n\n1. 事实：a。\n2. 观点：b。\n3. 驱动：c。\n4. 框架：d。\n"
                "5. 舆情：e。\n6. 后续：f。\n7. 行动：g。\n")

    def test_domain_gap_requires_statement(self):
        import tempfile, json as _json
        with tempfile.TemporaryDirectory() as d:
            md = os.path.join(d, "2026-12-10.md")
            js = os.path.join(d, "2026-12-10.json")
            with open(md, "w", encoding="utf-8") as fh:
                fh.write(self._report("**空缺说明**：无。"))
            with open(js, "w", encoding="utf-8") as fh:
                _json.dump({"items": [{"domain": "tech"}]}, fh)
            errs = [i.rule for i in v.validate(open(md, encoding="utf-8").read(), "daily", "lite",
                                               report_path=md) if i.level == "error"]
            self.assertIn("H2", errs)

    def test_domain_gap_declared_passes(self):
        import tempfile, json as _json
        with tempfile.TemporaryDirectory() as d:
            md = os.path.join(d, "2026-12-10.md")
            js = os.path.join(d, "2026-12-10.json")
            with open(md, "w", encoding="utf-8") as fh:
                fh.write(self._report("**空缺说明**：国际、财经、国内三域空缺（由科技补位）。"))
            with open(js, "w", encoding="utf-8") as fh:
                _json.dump({"items": [{"domain": "tech"}]}, fh)
            cov = [i for i in v.validate(open(md, encoding="utf-8").read(), "daily", "lite",
                                         report_path=md) if i.rule == "H2" and "空缺" in i.msg]
            self.assertEqual(cov, [])


class MetaTest(unittest.TestCase):
    def test_every_rule_is_emitted_by_code(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "scripts", "validate_report.py"),
                  encoding="utf-8") as fh:
            src = fh.read()
        for rule in v.RULES:
            self.assertIn(f'"{rule}"', src, f"规则 {rule} 没有对应的检查代码")

    def test_rule_count(self):
        self.assertGreaterEqual(len(v.RULES), 15)



def build_deep(story_extra="", n_stories=10):
    """构造 deep 档日报：10 条，每条含八步、八维表、排除、预期差、双依据。"""
    filler = "本条依据来自当期披露文件与同期可比案例，量级与口径已交叉核对。" * 6
    story = """## 新闻 {i} · 测试条目 {i}

```
信源：测试源　官方机构　可信度：高
```
依据：第一手文件，条款与金额可逐项核对。

1. 事实：正文披露金额 {amt} 亿元、覆盖 12 省，执行日期 2027-01-01。
2. 观点：行业级；预期 X 为 8 亿元，实际 Y 为 {amt} 亿元，超预期；利好，未被提前定价；概率“很可能（61–90%）”，依据一：2019 年同类文件 3 个月内出台细则；依据二：主管部门年度工作要点列明时间表。
3. 驱动：政策驱动为主。八维见下表。排除干扰因素：同期汇率波动幅度仅 0.3%，不足以解释本条变化。
4. 框架：事件框架，叙事为经济后果。
5. 舆情：协会正面，渠道观望，用户端无感。触发点：否。
6. 后续：1–4 周看细则密度，置信度中。报道层。
7. 行动：采购部门重算一季度成本台账。
8. 其他群体：中小供应商受挤压，因资质门槛抬升；地方财政受益，因税基扩大。

| 维度 | 驱动逻辑 |
|---|---|
| 社会 | 就业结构调整 |
| 技术 | 设备更新周期 |
| 经济 | 成本传导 |
| 环境 | 能耗口径收紧 |
| 政治 | 产业政策取向 |
| 法律 | 合规义务 |
| 伦理 | 数据使用边界 |
| 人口统计 | 劳动力年龄结构 |

论证一：以 201{ii} 年同类文件为参照，细则在 {ii} 个月内出台，覆盖 {amt} 省，涉及金额 {big} 亿元；本次口径为 {amt} 省、金额更高，节奏相近但约束更硬。

论证二：渠道端库存周期 {ii} 周，若细则在二季度落地，采购价格将在三季度传导，测算影响毛利率 {ii} 个基点，误差区间正负 2 个基点。

论证三：资金安排上，专项额度 {big} 亿元分 {ii} 批下达，首批占比 40%，其余挂钩执行进度；历史同类安排的首批到位率为 78%。

论证四：可比案例共 {ii} 起，其中 {ii} 起在出台后一季度内出现价格调整，幅度中位数 3.5%，最高 6.1%，最低 1.2%；本次起点与中位数接近，尾部风险来自执行节奏。

论证五：供应链侧，上游集中度 {ii}0%，替代方案需 {ii} 个月认证周期，短期缺乏议价空间；下游集中度 12%，议价能力弱，成本传导预计在一个季度内完成。

{extra}
"""
    parts = ["# 日报 · 深度内参 测试\n", "**元信息**：deep 档 10 条\n"]
    boards = ["宏观与政策", "国际与地缘", "资本市场与金融", "科技与前沿产业"]
    for i in range(1, n_stories + 1):
        if i <= 3:
            parts.append(f"### 板块：{boards[0]}\n")
        elif i == 4:
            parts.append(f"### 板块：{boards[1]}\n")
        elif i == 7:
            parts.append(f"### 板块：{boards[2]}\n")
        elif i == 9:
            parts.append(f"### 板块：{boards[3]}\n")
        body = story.format(i=i, ii=i, amt=6 + i, big=30 + i * 3, extra=story_extra)
        pad = 0
        while v.visible_chars(body) < 950:
            pad += 1
            body += (f"\n补充 {pad}：第 {i} 条的补充论证给出区间 {i}{pad} 个百分点，"
                     f"对应金额 {i}{pad}0 万元，来源为当期披露与同业对比，误差不超过 5%。")
        parts.append(body)
    parts.append("""## 整体评估

**共性信号**：十条指向同一政策节奏，强度：中。

**弱信号**：细则密度不足。

**强信号**：执行日期已锁定。

**既定趋势**：成本上行。

**条件化预测**：如果细则在 3 月前落地，走向为成本前置；如果没有落地，走向为延后。

## 职业影响（产品经理）

映射判断：直接出现？否。行业被影响？是。决策相关？是。

传导链：细则落地 → 采购成本上行 → 选型表重算。强度：中。

行动：本月内重算两版报价并核对台账。

## 大盘总结

**共性信号**：跨域共振集中在政策与资本两端，强度中。

**跨域**：新闻 1、4、7 同源，政治与资本两端同时异动。

**风险矩阵**：政策落地为上行，细则延迟为下行，各有可观察触发条件。

**方法论**：先看执行日期，再看资金安排，最后看传导周期。

""" + filler)
    return "\n".join(parts)


class DeepModeTest(unittest.TestCase):
    def test_deep_passes(self):
        text = build_deep()
        errs = [i for i in v.validate(text, "daily", "deep") if i.level == "error"]
        self.assertFalse(errs, [f"{i.rule}:{i.msg}" for i in errs][:3])

    def test_deep_story_floor(self):
        text = "# 日报 · 深度内参\n\n## 新闻 1 · 短条目\n\n```\n信源：某机构　官方　可信度：高\n```\n依据：文件可查。\n\n1. 事实：金额 5 亿元。\n"
        errs = [i.rule for i in v.validate(text, "daily", "deep") if i.level == "error"]
        self.assertIn("H1", errs)

    def test_deep_steepled_row(self):
        text = build_deep().replace("| 环境 | 能耗口径收紧 |", "")
        errs = [i.rule for i in v.validate(text, "daily", "deep") if i.level == "error"]
        self.assertIn("H6", errs)

    def test_deep_expectation_gap(self):
        text = build_deep().replace("预期 X 为 8 亿元，实际 Y 为", "较上年增长")
        errs = [i.rule for i in v.validate(text, "daily", "deep") if i.level == "error"]
        self.assertIn("H2", errs)

    def test_deep_board_missing(self):
        text = build_deep().replace("### 板块：科技与前沿产业", "")
        errs = [i.rule for i in v.validate(text, "daily", "deep") if i.level == "error"]
        self.assertIn("H2", errs)



class LedgerTest(unittest.TestCase):
    """台账：概率映射、时间冻结、记分公式、字段校验。"""

    def setUp(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
        import log_predictions as lp
        import score_forecasts as sf
        import validate_ledger as vl
        self.lp, self.sf, self.vl = lp, sf, vl

    def test_band_to_point(self):
        self.assertEqual(self.lp.point_from_band(0, 10), 0.05)
        self.assertEqual(self.lp.point_from_band(41, 60), 0.505)
        self.assertEqual(self.lp.point_from_band(61, 90), 0.755)
        self.assertEqual(self.lp.point_from_band(35, 45), 0.4)

    def test_horizon_and_deadline(self):
        self.assertEqual(self.lp.horizon_tag("1–4 周"), "1m")
        self.assertEqual(self.lp.horizon_tag("半年以上"), "12m+")
        from datetime import datetime, timezone
        base = datetime(2026, 12, 10, tzinfo=timezone.utc)
        self.assertEqual(self.lp.resolve_deadline(base, "1w").date().isoformat(), "2026-12-17")
        self.assertEqual(self.lp.resolve_deadline(base, "3m").date().isoformat(), "2027-03-13")

    def test_parse_claims_from_example(self):
        path = os.path.join(os.path.dirname(__file__), "..", "examples", "daily-2026-12-10.md")
        claims = self.lp.parse_claims(path)
        self.assertTrue(claims)
        for c in claims:
            self.assertTrue(0 <= c["p"] <= 1)
            self.assertIn("–", c["p_band"])

    def test_brier_and_bss(self):
        rows = [
            {"p": 0.755, "outcome": 1, "baseline": 0.5, "horizon": "1m", "basis": "先例"},
            {"p": 0.505, "outcome": 0, "baseline": 0.5, "horizon": "1m", "basis": "先例"},
            {"p": 0.505, "outcome": None, "baseline": 0.5, "horizon": "1m", "basis": "先例"},
        ]
        r = self.sf.report(rows, boot=200)
        self.assertEqual(r["resolved"], 2)
        self.assertAlmostEqual(r["bs"], round(((0.755 - 1) ** 2 + 0.505 ** 2) / 2, 4))
        self.assertAlmostEqual(r["bs_baseline"], 0.25)
        self.assertGreater(r["bss"], 0)
        self.assertEqual(r["stage"], "方法演示")

    def test_three_baselines_and_extra_metrics(self):
        rows = [
            {"p": 0.755, "outcome": 1, "baseline": 0.5, "horizon": "1m", "basis": "先例"},
            {"p": 0.505, "outcome": 0, "baseline": 0.5, "horizon": "1m", "basis": "官方时间表"},
        ]
        r = self.sf.report(rows, boot=100)
        self.assertEqual(set(r["baselines"]), {"fixed_0.5", "climate", "mechanical_rule"})
        self.assertAlmostEqual(r["baselines"]["fixed_0.5"]["bs"], 0.25)
        self.assertIn("hit_rate", r)
        self.assertIn("discrimination", r)

    def test_export_csv(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ledger = os.path.join(d, "l.jsonl")
            out = os.path.join(d, "l.csv")
            with open(ledger, "w", encoding="utf-8") as fh:
                fh.write('{"id":"P-1","made_at":"2026-12-01T00:00:00+00:00","text":"t","event_def":"e",'
                         '"p":0.505,"p_band":"41–60%","basis":"先例","horizon":"1m",'
                         '"resolve_by":"2027-01-01T00:00:00+00:00","outcome":null,"resolved_at":null,'
                         '"outcome_src":null,"source_refs":["x#1"],"baseline":0.5,"notes":""}\n')
            n = self.lp.export_csv(ledger, out)
            self.assertEqual(n, 1)
            with open(out, encoding="utf-8") as fh:
                head = fh.readline()
            self.assertIn("p_band", head)

    def test_ledger_rules(self):
        import json as _json
        import tempfile
        good = {"id": "P-1", "made_at": "2026-12-01T00:00:00+00:00", "text": "t",
                "event_def": "e", "p": 0.505, "p_band": "41–60%", "basis": "先例",
                "horizon": "1m", "resolve_by": "2027-01-01T00:00:00+00:00", "outcome": None,
                "resolved_at": None, "outcome_src": None, "source_refs": ["x#1"], "baseline": 0.5,
                "notes": ""}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "l.jsonl")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(_json.dumps(good, ensure_ascii=False) + "\n")
            self.assertEqual(self.vl.validate(path), [])
            bad = dict(good, resolved_at="2026-12-05T00:00:00+00:00")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(_json.dumps(bad, ensure_ascii=False) + "\n")
            issues = self.vl.validate(path)
            self.assertTrue(any(i.startswith("L3") for i in issues))
            early = dict(good, outcome=1, resolved_at="2026-12-05T00:00:00+00:00", outcome_src="u")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(_json.dumps(early, ensure_ascii=False) + "\n")
            issues = self.vl.validate(path)
            self.assertTrue(any(i.startswith("L4") for i in issues))


if __name__ == "__main__":
    unittest.main()

class LedgerStatusTest(unittest.TestCase):
    def test_voided_requires_reason_and_no_outcome(self):
        import json as _json
        import sys as _sys
        import tempfile
        _sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
        import validate_ledger as vl
        base = {"id": "P-2026-12-13-001", "made_at": "2026-12-13T00:00:00+00:00",
                "text": "x", "event_def": "x", "p": 0.505, "p_band": "41–60%",
                "basis": "先例", "horizon": "1m", "resolve_by": "2027-01-13T00:00:00+00:00",
                "outcome": None, "resolved_at": None, "outcome_src": None,
                "source_refs": [], "baseline": 0.5, "notes": ""}
        bad = dict(base, status="voided")
        good = dict(base, status="voided", void_reason="草稿条目被替换")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "l.jsonl")
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(_json.dumps(bad, ensure_ascii=False) + "\n" + _json.dumps(good, ensure_ascii=False) + "\n")
            issues = vl.validate(path)
            self.assertTrue(any("L8" in i and "void_reason" in i for i in issues))
            self.assertFalse(any("L8" in i and "不带" in i for i in issues))


class CoverageAndChecklistTest(unittest.TestCase):
    def test_weekly_without_coverage_label_fails(self):
        text = "# 周报 · 2026-W50\n\n**元信息**：覆盖不足。\n\n## 一、信号汇总\n\n内容。\n"
        codes = [i.rule for i in v.validate(text, "weekly", "lite") if i.level == "error"]
        self.assertIn("H2", codes)

    def test_monthly_with_coverage_label_passes_that_rule(self):
        text = "# 月报 · 2026-12\n\n**元信息**：覆盖 1/4 周。\n"
        self.assertFalse([i for i in v.validate(text, "monthly", "lite") if "覆盖度" in i.msg])

    def test_checklist_writes_ten_items(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "review.yaml")
            v.write_checklist(out, "x.md")
            body = open(out, encoding="utf-8").read()
            self.assertEqual(body.count("  - id: S"), 10)
            self.assertIn("verdict:", body)
