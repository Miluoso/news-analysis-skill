#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验器自身的测试：合格样例通过，违规样例必须被抓到。

    python -m unittest discover -s tests -v
"""

import os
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

**2.1** 成熟度=既定趋势。强信号：D6-2 细则落地。弱信号：无，已过苗头阶段。

**2.1b 竞争性假设**

| 假设 | 可推翻的证据 |
|---|---|
| H1 结构性 | 无第三国跟进 |
| H2 噪音 | 细则含 5 年期限 |

**2.2 STEEPLED**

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

## 五、下周关注

| # | 关注项 | 为什么重要 | 指标 | 来源 | 阈值 | 频率 |
|---|---|---|---|---|---|---|
| 1 | 审批时长 | 主驱动 | 天数 | 公告 | ≥90 天 | 每周 |
| 2 | 招标量 | 升级信号 | GWh | 周报 | <3GWh | 每周 |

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


def codes(text, kind, mode="lite"):
    return [(i.rule, i.level) for i in v.validate(text, kind, mode)]


class ValidatorTest(unittest.TestCase):
    def test_daily_ok(self):
        self.assertFalse([c for c in codes(DAILY_OK, "daily") if c[1] == "error"])

    def test_weekly_ok(self):
        self.assertFalse([c for c in codes(WEEKLY_OK, "weekly") if c[1] == "error"])

    def test_monthly_ok(self):
        self.assertFalse([c for c in codes(MONTHLY_OK, "monthly") if c[1] == "error"])

    def test_banned_action_caught(self):
        bad = DAILY_OK.replace("7. 行动：地方银行重排一季度信贷计划。",
                               "7. 行动：建议持续关注利率变化。")
        rules = [c for c in codes(bad, "daily") if c[1] == "error"]
        self.assertIn("H6", [r for r, _ in rules])

    def test_missing_step_caught(self):
        bad = DAILY_OK.replace("4. 框架：事件框架加经济后果。", "")
        self.assertIn("H2", [r for r, lv in codes(bad, "daily") if lv == "error"])

    def test_steepled_missing_dim(self):
        bad = WEEKLY_OK.replace("| 环境 | 无 |", "")
        self.assertIn("H5", [r for r, lv in codes(bad, "weekly") if lv == "error"])

    def test_missing_black_swan(self):
        bad = MONTHLY_OK.replace("黑天鹅", "极端")
        self.assertIn("H5", [r for r, lv in codes(bad, "monthly") if lv == "error"])

    def test_vague_prediction_caught(self):
        bad = DAILY_OK.replace("**整体走向**：偏向分化。", "**整体走向**：未来可能上涨。")
        self.assertIn("H3", [r for r, lv in codes(bad, "daily") if lv == "error"])

    def test_watch_row_missing_fields(self):
        bad = WEEKLY_OK.replace("| 1 | 审批时长 | 主驱动 | 天数 | 公告 | ≥90 天 | 每周 |",
                                "| 1 | 审批时长 | 主驱动 | 天数 | — | — | — |")
        self.assertIn("H7", [r for r, lv in codes(bad, "weekly") if lv == "error"])

    def test_length_limit(self):
        bad = DAILY_OK + ("填充" * 900)
        self.assertIn("H1", [r for r, lv in codes(bad, "daily") if lv == "error"])


if __name__ == "__main__":
    unittest.main()
