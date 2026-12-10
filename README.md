# 新闻分析 Skill

5 条新闻写成日报，7 天日报合成周报，4 周周报合成月报。三层逐级收窄，每个判断都能回到具体的某条新闻。

## 包含什么

| 模块 | 内容 |
|---|---|
| 日报 | 5 条新闻（国际、财经、科技、国内各至少 1 条，第 5 条给当日影响层级最高的），单条 7 步拆解，5 条整体评估，职业影响 |
| 周报 | 主导主题、信号升级与消退、跨域收敛标记、信号评分卡、趋势深度分析、二阶后果推演、机会预判、下周指标登记 |
| 月报 | 趋势总览表、走势轨迹表、多维评分矩阵、四档情景、行业前景排行、职业影响累计 |
| 职业影响 | 三问映射判断、传导路径与强度、1 个月内可执行的动作 |
| 行业前景 | 政策、技术、需求、资本四维评分，减去合规扣分，按月排名并对比上期 |
| 可视化 | 周报 2 张图（趋势强度轨迹、信号评分卡），月报 3 张图（多维雷达、行业走势、情景概率） |

日报单条 7 步固定为：信源可信度、事实剥离、影响层级与概率、驱动归因、报道框架、群众反映、后续判断与行动。

## 特点

- 步骤顺序固定，不合并、不跳步。单条超过 220 字要压缩到 220 字以内。
- 结论可追溯。周报和月报里的每条趋势必须指回日报新闻编号，指不回去的整段删除。
- 用证伪代替证实。周报对每条趋势列 2 到 3 个竞争性假设（结构性转变、短期噪音、被误读），保留被推翻证据最少的那个。
- STEEPLED 八维全扫。社会、技术、经济、环境、政治、法律、伦理、人口统计，标“无显著关联”也要写理由，不退回五维 STEEP。
- 概率必须带依据。写不出先例、量化信号或时间表的，直接写“概率无法评估”，不许给孤立数字。
- 动作必须是动词。禁用“关注”“留意”“保持敏感”，只接受暂缓、锁定、切换、储备一类可执行动作。
- 允许说没关系。职业影响先过三个映射问题，全答“否”就停下，不编造传导链。
- 图表只画有分数的维度。数据不足时写“暂缓出图”，不拿空图凑版面。
- 输出按固定文件名存档，供下一层读取。周报不重新分析新闻，月报不重新分析周报。

## 输出示例

趋势强度轨迹：X 轴周次，Y 轴弱信号 / 强信号 / 既定趋势，实心大点是强度跨级的那一周。

![趋势强度轨迹](charts/weekly_trend.svg)

信号评分卡：X 轴影响，Y 轴新颖性，气泡大小是可行动性。

![信号评分卡](charts/weekly_scorecard.svg)

多维雷达：只画进入情景分析的趋势，四轴为影响程度、不确定性、传导速度、波及广度。

![多维评分雷达](charts/monthly_radar.svg)

行业前景走势：线尾标行业名、本期排名与分数。

![行业前景走势](charts/monthly_industry.svg)

情景概率：基准、乐观、悲观、黑天鹅四档堆叠，黑天鹅不足 10% 也要画。

![情景概率分布](charts/monthly_scenario.svg)

完整样例：[日报](examples/daily-2026-12-10.md)、[周报](examples/weekly-2026-W48.md)、[月报](examples/monthly-2026-11.md)。

## 快速开始

```bash
git clone https://github.com/Miluoso/news-analysis-skill.git
```

1. 把 `SKILL.md` 放进 Agent 的 skills 目录。
2. 复制 `config/sources.example.yaml` 为 `config/sources.yaml`，填信息源。每类至少 2 个独立来源，转引自同一家通讯社的不算两个。
3. 用中文下指令：`今日日报`、`本周周报`、`本月月报`。
4. 需要定时，把抓取脚本挂到 cron，日报 08:00、周报周一 09:00、月报每月 1 日 10:00。

```bash
python scripts/fetch_news.py --config config/sources.yaml --out archive/daily/2026-12-10.json
python scripts/make_charts.py --data examples/chart-data.example.json --out charts/
```

## 目录

```
news-analysis-skill/
├── SKILL.md                      # 主指令：节奏、人格、可视化、硬规则
├── references/
│   ├── 00-数据采集与存档.md        # 源配置、抓取、去重、选条、存档命名
│   ├── 10-日报.md                 # 单条 7 步 + 整体评估 + 职业影响
│   ├── 20-周报.md                 # 信号汇总、STEEPLED、ACH、Futures Wheel
│   ├── 30-月报.md                 # 三表、四档情景、行业前景排行
│   ├── 40-可视化.md               # 图表字段与配色
│   └── 90-框架来源.md             # 每个维度的理论出处
├── config/sources.example.yaml   # 信息源配置模板
├── scripts/
│   ├── fetch_news.py             # RSS 抓取 + 去重 + 领域分配
│   └── make_charts.py            # SVG 图表生成（纯标准库）
├── charts/                       # 示例图表
├── examples/                     # 日报 / 周报 / 月报 / 图表数据样例
├── tests/test_pipeline.py        # 离线自测：解析、去重、选条、配置
└── archive/                      # daily/ weekly/ monthly/ 输出存档
```

Python 3.8 以上。`fetch_news.py` 优先用 PyYAML 读配置，没装则用内置解析器。图表生成无第三方依赖。

```bash
python -m unittest discover -s tests -v    # 10 项离线测试，不联网
```

## 输出约束

- 篇幅：日报单条 220 字、整体评估 300 字、职业模块 250 字、其他群体 100 字；周报 1800 字；月报 2500 字。
- 事实剥离不得混入评论，只有观点没有事实时须标注信息源性质。
- 条件化预测必须有两条分支，不接受“未来可能上涨”这类表述。
- 月报必须有黑天鹅情景，且每档情景都带早期预警信号和动态触发条件。
- 首次月报的对比列写“—”，并注明无历史基线。

---

## English

5 stories a day become a daily note; 7 daily notes become a weekly; 4 weeklies become a monthly. Each layer narrows the previous one, and every claim traces back to a numbered story.

**What it covers**

| Module | Contents |
|---|---|
| Daily | 5 stories (international, finance, tech, domestic, plus the highest-impact one), 7 fixed steps per story, cross-story assessment, career impact |
| Weekly | dominant themes, signal upgrades and decay, cross-domain convergence, signal scorecard, deep trend analysis, second-order consequences, opportunity scan, next-week indicators |
| Monthly | trend overview, trajectory table, scoring matrix, four scenarios, industry outlook ranking, cumulative career impact |
| Career | three mapping questions, transmission path with strength, one action doable within a month |
| Industry | policy, technology, demand, capital scores minus compliance penalty, ranked month over month |
| Charts | 2 per week (trend trajectory, scorecard), 3 per month (radar, industry trend, scenario probability) |

The 7 daily steps: source credibility, fact extraction, impact level and probability, driver attribution, framing, public reaction, outlook and action.

**Design rules**

- Fixed step order; steps are never merged or skipped. One story stays within 220 characters.
- Traceability: every weekly or monthly trend must cite daily story IDs, or it gets deleted.
- Falsification over confirmation: 2–3 competing hypotheses per trend, keep the one with the fewest refutations (ACH).
- All eight STEEPLED dimensions are scanned; "no significant link" still needs a reason.
- Probabilities require stated evidence; otherwise the output says "not assessable".
- Actions must be verbs. "Pay attention" and "stay alert" are rejected.
- The career module may answer "no relation" and stop instead of inventing a transmission chain.
- Charts plot scored dimensions only; insufficient data means no chart.

**Usage**

Put `SKILL.md` into your agent's skills directory, copy `config/sources.example.yaml` to `config/sources.yaml`, then ask for `今日日报` / `本周周报` / `本月月报`. Python 3.8+; chart generation has no third-party dependencies.

## License

MIT
