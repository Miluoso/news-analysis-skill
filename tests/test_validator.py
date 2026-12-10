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


class MetaTest(unittest.TestCase):
    def test_every_rule_is_emitted_by_code(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "scripts", "validate_report.py"),
                  encoding="utf-8") as fh:
            src = fh.read()
        for rule in v.RULES:
            self.assertIn(f'"{rule}"', src, f"规则 {rule} 没有对应的检查代码")

    def test_rule_count(self):
        self.assertGreaterEqual(len(v.RULES), 15)


if __name__ == "__main__":
    unittest.main()
