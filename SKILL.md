---
name: news-analysis
description: 新闻分析：日报（当日新闻逐条拆解）、周报（信号对账 + STEEPLED 八维 + ACH + 二阶后果）、月报（趋势三表 + 四档情景 + 行业前景排行），含职业影响。当用户要求"今日日报 / 本周周报 / 本月月报 / 分析这条新闻 / 趋势预测 / 对我的职业有什么影响 / 行业前景"时使用。
license: MIT
version: 0.6.0
---

# 新闻分析

三层：日报采数据，周报提炼趋势，月报推演情景。周报读日报存档，月报读周报存档，不凭空生成。

## 一、三档输出

| | 日报 | 周报 | 月报 |
|---|---|---|---|
| **lite（默认）** | 3 条，≤1600 字 | 1 个趋势深度，≤1300 字 | 1 个情景分析，≤1600 字 |
| **full** | 5 条，≤1900 字 | 1–2 个趋势，≤1800 字 | 1–2 个情景，≤2500 字 |
| **deep** | 10–15 条，单条 900–1500 字，八步框架 | — | — |

默认 lite；用户说“完整版”切 full；说“深度内参”“逐条读透”切 deep。字数不含表格。

deep 仅用于日报：八步框架、STEEPLED 八维下沉到单条、四板块分组、大盘总结三节，规范见 `references/12-深度内参.md`。单条 900 字下限由校验器强制。

## 二、执行顺序（五步，不要跳）

1. **读输入**：出周报先读 `archive/daily/` 最近 7 天；出月报先读 `archive/weekly/` 最近 4 周。不足 5 天日报就在开头写“覆盖不足 X/7，置信度降级”。日报没有存档可读时，用用户给的新闻或 `scripts/fetch_news.py` 抓的候选。
2. **按模板写**：日报 `references/10-日报.md`，周报 `references/20-周报.md`，月报 `references/30-月报.md`。模板里的表格列名照抄，别改。
3. **跑校验（必做）**：

```bash
python scripts/validate_report.py archive/daily/daily-YYYY-MM-DD.md --mode lite
```

有 `[ERROR]` 就按提示改，改完重跑，直到输出“通过”。**没跑校验的报告不算完成。**

4. **存档**：`archive/daily/YYYY-MM-DD.md`、`archive/weekly/weekly-YYYY-Www.md`、`archive/monthly/monthly-YYYY-MM.md`。
5. **记账**：日报定稿后把概率写进台账，到期回填，月度看 BSS 是否为正（优于冻结基线）：

```bash
python scripts/log_predictions.py archive/daily/YYYY-MM-DD.md
python scripts/validate_ledger.py
python scripts/score_forecasts.py
```

## 三、十五条硬规则

每条都有对应校验项，编号在 `scripts/validate_report.py` 里一一落实；改规则要同时改脚本和测试。

| 编号 | 规则 | 通过标准 |
|---|---|---|
| H1 | 篇幅按模式上限 | 正文字数（不含表格）不超 lite/full 上限 |
| H2 | 结构完整、顺序固定、领域覆盖可查 | 日报每条 7 步不缺不乱；整体评估有两条分支；四域缺哪域就必须写明该域空缺；周报有 ACH 与五段；月报三表齐全 |
| H3 | 概率、强度、成熟度都要有依据 | 概率词前后 60 字内必须有先例、量化信号或时间表，否则判为不合格；写不出就写“概率无法评估” |
| H4 | 信号必须落层 | 日报告整体评估分弱信号、强信号、既定趋势（无则写“无”）；周报每条趋势显式标成熟度 |
| H5 | 结论可追溯 | 周报每条趋势、月报每个行业都要挂日报编号或 T 编号，追不到就删 |
| H6 | STEEPLED 八维不缺 | 社会、技术、经济、环境、政治、法律、伦理、人口统计逐维出现，“无”也要写理由 |
| H7 | 四档情景齐全 | 基准、乐观、悲观、黑天鹅都在，且每档带早期预警与动态触发条件 |
| H8 | 触发条件与指标可观察 | 指标名 + 来源 + 阈值 + 审查频率，缺一项删该项；禁“如果趋势延续”这类不可判定表述 |
| H9 | 动作必须是动词 | 禁“关注”“留意”“保持敏感”，用暂缓、锁定、切换、储备、核验 |
| H10 | 职业三问与传导强度 | 三问逐一回答；强度分强/中/弱，弱的要加“不宜作为决策唯一依据” |
| H11 | 不编造 | 三问全否就停；无数据写“无数据”，不填数字；情感分布要带样本量 |
| H12 | 框架触发的情绪提示 | 出现细节框架、人情味、冲突叙事时，必须加“本报道可能放大情绪反应” |
| H13 | 信源可信度必须写理由 | 信源块内要有至少一条依据（第一手、可核验、交叉确认、原文可查） |
| H14 | 图表只画有分数的，并配读图结论 | 缺读图结论判为不合格；数据不足写“暂缓出图” |
| H15 | 评分卡分数与处置一致 | ≥14 进深度分析，10–13 简析下周复核，≤9 仅记录 |

其余细节（九条驱动、舆论四要素、评分公式、时间五档）在 `references/` 里，写到对应模块再读。

## 四、交付后

- 图表：周报 2 张（趋势轨迹、评分卡），月报 2–3 张（雷达、行业走势、情景概率），预测台账 1 张（可靠度曲线 + Brier 三项分解，`python scripts/make_calibration.py`）。命令：`python scripts/make_charts.py --data <json> --out charts/`，每张图下面写一句读图结论。
- 用户反馈某条判断错了，改 `archive/` 里的原文件并注明修改原因，不要只在对话里改口。

## 五、文件索引

| 文件 | 用途 |
|---|---|
| `references/00-数据采集与存档.md` | 抓取、去重、选条、存档命名 |
| `references/10-日报.md` | 7 步、整体评估、职业影响 |
| `references/12-深度内参.md` | deep 档：八步框架、板块分组、大盘总结 |
| `references/14-预测台账.md` | 台账字段、Brier/BSS 口径、红线 |
| `references/16-竞争性假设.md` | 三假设独立提出、证伪收敛、审稿人 |
| `references/20-周报.md` | 信号汇总、趋势深度、二阶后果、机会、下周指标 |
| `references/30-月报.md` | 三表、四档情景、行业排行 |
| `references/40-可视化.md` | 五张图的字段与配色 |
| `references/42-图表选型.md` | 问题→图型选型表与设计约束 |
| `references/90-框架来源.md` | 每个框架的方法出处 |
| `references/95-文献依据.md` | 每个维度的依据与出处 |
| `references/98-质检清单.md` | 机器查不了的语义复核，抽查用 |
| `scripts/validate_report.py` | 硬规则校验（提交前必跑） |
| `scripts/log_predictions.py` | 抽取概率写入 JSONL、回填结果 |
| `scripts/freeze_baseline.py` | 冻结气候态基线 |
| `scripts/score_forecasts.py` | BS / BSS / 分解 / bootstrap CI / 三种基线 |
| `scripts/score_brier.py` | 同一算法的简版入口：BS / 命中率 / 区分度 / 分箱 |
| `scripts/make_calibration.py` | 校准图 SVG（可靠度曲线 + Brier 三项分解，含空态与方法演示水印） |
| `scripts/validate_ledger.py` | 台账字段与时间顺序校验 |
| `scripts/probe_sources.py` | 更换网络或抓取异常时先体检信息源 |
| `scripts/fetch_news.py` / `make_charts.py` | 抓取 / 出图 |

真实运行记录：`archive/` 里有 2026-12-12 的日报、周报、月报各一份，另有同日竞争性假设记录（真实抓取，覆盖不足处已声明）。安装：整个目录（含 
eferences/、scripts/）放进 skills 目录即可；仓库 dist/news-analysis-skill.zip 是打包好的同一份。
