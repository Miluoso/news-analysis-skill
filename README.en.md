# News analysis

Three to five stories a day become a daily note. Seven daily notes reconcile into a weekly. Four weeklies become a monthly. Each layer has a fixed structure and a length limit, and no layer is written without the one below it.

| | What it does | Output | lite (default) | full |
|---|---|---|---|---|
| Daily | Break down the day's stories | 7 steps each + cross-story assessment + career impact | 3 stories, ≤1,600 chars | 5 stories, ≤1,900 chars |
| Weekly | Reconcile 7 daily notes | signal tables, deep trend, second-order consequences, opportunities, next-week indicators | 1 trend, ≤1,300 chars | 1–2 trends, ≤1,800 chars |
| Monthly | Push 4 weeklies into scenarios | three trend tables, four scenarios, industry ranking | 1 scenario, ≤1,600 chars | 1–2 scenarios, ≤2,500 chars |

Character counts exclude tables.

## Install

The repository root is the skill (`SKILL.md` plus `references/` and `scripts/`). A packaged zip is built with:

```bash
python scripts/package_skill.py     # writes dist/news-analysis-skill.zip
```

Point your agent's "install local skill" at the zip or at the cloned folder, then ask for a daily report.

## Validation

Rules are not left to good intentions. `scripts/validate_report.py` turns the fifteen hard rules into executable checks (95 offline tests) and must run before a report is stored:

```bash
python scripts/validate_report.py archive/daily/2026-12-12.md --mode full
```

It checks length limits, the seven steps and their order, both branches of a conditional forecast, evidence within 60 characters of any probability, maturity labels on weekly trends, all eight STEEPLED dimensions, traceability to story IDs, banned filler actions, indicator rows missing a source or threshold, emotional-framing notes, the monthly black swan and warning signals, scorecard-to-action consistency, and whether each probability carries an explicit interval (required for the ledger), and whether each chart has a reading note. Errors exit non-zero.

Fifteen rules, each with an ID, live in section three of `SKILL.md`. `scripts/ach_panel.py` adds five hypothesis checks (A1–A5) and four reviewer checks (S1–S4). A second script keeps the six artefacts in sync and validates document links:

```bash
python scripts/check_consistency.py
```

It verifies that rule IDs match the validator, that every rule has a deliberate-break test, that the sample reports pass, that the README states the right rule count, that the package contains the required files, that every script and document path named in the docs exists, that no document cites an archive file that is missing, and that the link checker itself catches a deliberately broken reference. CI runs unit tests, report validation and this check on each push.

## Sources

Check source health before fetching:

The repository ships `config/sources.yaml` (16 sources, at least two independent sources per domain), so the skill works after install. To swap sources, edit that one file.

```bash
python scripts/probe_sources.py --config config/sources.yaml
```

Health results are written to `archive/health/health.json` with a timestamp, per-source item counts, the newest item time and any anomaly notes. This README does not state a fixed reachable count; read that file for the latest probe.

Sources do fail. The fetcher degrades automatically: after three consecutive failures a source is skipped and recorded under `source_skipped`, without blocking the rest; a success resets the counter (`archive/health/failures.json`). Public RSSHub instances are a stopgap; self-host for production (`docker run -d -p 1200:1200 diygod/rsshub`). Xinhua Politics publishes no timestamps, so it is flagged `no_timestamp: true`: its entries lose half their freshness weight and the report says the time is inferred from the link.

| Domain | Sources |
|---|---|
| International | BBC, Reuters, New York Times Chinese, France 24, CGTN, Global Times |
| Finance | Caixin, CLS, Wallstreetcn, Eastmoney |
| Tech | TechCrunch, TMTPost, The Verge |
| Domestic | China News, Xinhua Politics, Jiemian |

Sources with restricted direct access are reached through public RSSHub instances; each source lists a primary URL plus ordered `fallbacks`:

```yaml
- id: bbc
  name: BBC News
  domain: international
  url: https://hub.slarker.me/bbc/world
  fallbacks:
    - https://rsshub.ktachibana.party/bbc/world
    - https://rsshub.liumingye.cn/bbc/world
```

Working instances: `hub.slarker.me`, `rsshub.ktachibana.party`, `rsshub.liumingye.cn`, covering bbc, reuters, nytimes, caixin and cls routes. The fetcher switches down the fallback chain and logs `[镜像]` when it does. Entries are filtered by the date embedded in the URL (429 removed in this run). To stay independent of public instances, self-host: `docker run -d -p 1200:1200 diygod/rsshub`.

## Run record

2026-12-12, real RSS run; the reports in `archive/` are its output:

| Stage | File | Data |
|---|---|---|
| Fetch | `archive/daily/2026-12-12.json` | 751 items → 435 filtered → 290 after dedupe → 5 selected (international 1, finance 1, tech 1, domestic 1, filler 1) |
| Raw candidates | `archive/daily/2026-12-12.raw.json` | all 290 deduped items with per-source and per-domain counts |
| Daily | [archive/daily/2026-12-12.md](archive/daily/2026-12-12.md) | 1,866 chars, 5 stories, four domains covered, validation passed |
| Hypotheses | [archive/ach/2026-12-12.md](archive/ach/2026-12-12.md) | 5 claims × 3 competing hypotheses, ACH matrix and skeptic review |
| Weekly | [archive/weekly/weekly-2026-W50.md](archive/weekly/weekly-2026-W50.md) | 1,029 chars, 1/7 days covered, confidence downgraded, validation passed |
| Monthly | [archive/monthly/monthly-2026-12.md](archive/monthly/monthly-2026-12.md) | 953 chars, first issue, 1/4 weeks covered, validation passed |

## Prediction ledger

Every probability is appended to a JSONL ledger, resolved when due, and scored against a frozen baseline with the Brier score and BSS.

```bash
python scripts/log_predictions.py archive/daily/2026-12-12.md
python scripts/freeze_baseline.py
python scripts/log_predictions.py --resolve P-2026-12-12-001 --outcome 1 --src "URL"
python scripts/score_forecasts.py
python scripts/make_calibration.py
python scripts/validate_ledger.py
```

Records carry the point probability, the original band, evidence type, horizon, a frozen resolution deadline, the outcome and its source. JSONL is the single source of truth and CSV is an export view (`--export-csv`). Two entry points share one engine: `score_forecasts.py` reports BS, the uncertainty/reliability/resolution decomposition, bootstrap 95% intervals for both BS and BSS, per-horizon and per-evidence groups, and BSS against three references (fixed 0.5, climate, mechanical rule); `score_brier.py` reports BS, hit rate, discrimination and reliability bins. Below 100 resolutions the output is labelled a method demonstration.

This layer is a standalone data-science practice: probabilities are frozen with their baseline and deadline when logged, then scored on resolution with Brier, BSS, the three-term decomposition, bootstrap intervals and a reliability curve. The scoring path does not depend on the news topic and runs on any set of probabilities. BSS changes sign with the reference: the same BS of 0.17 is +32% against a 50% baseline and -6.25% against a 20% one, which is why the baseline is frozen at logging time rather than chosen afterwards. See [references/14-预测台账.md](references/14-预测台账.md).

## Validation scope

The validator covers the formal layer: structure, required fields, IDs, length, word lists, repeated sentences. Semantic judgement (whether evidence holds, whether each link in a causal chain stands alone, whether magnitudes are consistent) is out of scope and handled by the manual checklist in [references/98-质检清单.md](references/98-质检清单.md), 10 items.

## Daily

**Picking the stories.** Lite takes three, full takes five; at least one each from international, finance, tech and domestic, and any extra slot goes to the highest-impact story of the day. Multiple reports of one event are merged into a single entry, keeping the most credible source and recording the rest as cross-confirmation. If a domain has nothing usable, the note says which domain filled the slot.

**Seven steps per story, 220 characters each.**

1. **Source and credibility** — name, source type (wire, mainstream, trade, self-published, single anonymous), a credibility call, and the single strongest reason from four tests: reliability (first-hand or relayed, correction record, identifiable author), information quality (checkable evidence, publication time matching the event, independent corroboration), independence (same origin as other entries), manipulability (forgery cost, availability of primary material). A single anonymous or low-credibility source forces "confidence: low" in step 7.
2. **Fact extraction** — subject, time, action, quantified data, binding conditions. Statements with no funding or enforceable clause are tagged "no binding force"; vague dates such as "recently" are tagged "timeliness unverifiable".
3. **Assessment** — impact level (market, industry, company or individual, judged by the number of decision units affected); expectation gap (actual vs expected, or "no anchor, limited / significant new information"); direction (positive, negative, neutral, with bullish or bearish noted); probability on a five-band scale (0–10%, 11–40%, 41–60%, 61–90%, 91–100%) with stated evidence — precedent, quantitative signal, official timetable. Without evidence the output reads "probability not assessable".
4. **Driver attribution** — pick one of six drivers (policy, technology, market, geopolitics, social pressure, ethics) with a stated basis, and name the secondary factor ruled out.
5. **Framing** — base frame (value, event, detail); up to two narrative types (responsibility, human interest, conflict, economic consequence, solution, ethics); explain how the headline and lead are built. Detail, human-interest or conflict framings trigger a mandatory note that the report may amplify emotional response.
6. **Public reaction and trigger** — subject, attitude (sentiment split plus sample size where comment data exists, alongside stated position, which may differ), spread (platform and trend). When no discussion exists, state the nature of the source. Then mark trigger: yes or no, with at most two issue categories.
7. **Outlook and action** — short-term direction, key variable, confidence, plus a time horizon (update, report, background, projection; projection drops confidence one level). Actions target 2–3 groups and start with a verb: hold, lock, switch, stock, verify. "Pay attention" is rejected.

**Two other groups.** Under 100 characters, two groups, one line each: direction plus the single most important variable.

**Cross-story assessment (300 characters, fixed order).** Common signal and its strength (three or more aligned is strong; two aligned, or three in one domain pointing different ways, is medium; one, or two opposed, is weak). Then three tiers: weak signal, strong signal, established trend. Then one overall direction from tighten, ease, diverge, stalemate, escalate, de-escalate, with supporting and constraining factors traced to story numbers. Then a conditional forecast with two branches. Then one opportunity and one risk.

**Career impact (250 characters).** Three mapping questions first: does the job appear directly, is its industry directly affected, is a decision or income line tied to one of the outlooks. Three "no" answers stop the module with "no direct or reasonably inferable link". Otherwise: direct impact with evidence, indirect transmission with a path and strength (1–2 layers and quantifiable is strong, 2–3 medium, 3+ weak, and weak carries a warning not to use it alone), and one action doable within a month.

## Weekly

Aggregation of seven daily notes; no story is re-analysed. Fewer than five notes triggers an explicit coverage warning and lower confidence.

1. **Signal tables** — dominant themes appearing three or more times, with counts, story IDs, strength and week-over-week change; upgrades and decays of last week's signals with this week's evidence, plus a check of last week's conditional forecast; cross-domain convergence across five domains, flagged as a resonance week when two or more turn abnormal, marker only, no forecast; and a scorecard on novelty, impact, source quality and actionability (1–5 each), where 14+ enters deep analysis, 10–13 gets a short note, 9 or less is logged only.
2. **Deep trend analysis** (1–2 trends, 500 characters each) — maturity and trajectory, competing hypotheses (ACH: 2–3 hypotheses, each with the evidence that would refute it, keeping the least refuted), all eight STEEPLED dimensions with "no significant link" still requiring a reason, impact across five time bands with the 12–36 month band carrying confidence, three audience rings with magnitude, and actions at three horizons including monitored indicators with source, current value, threshold and review cadence.
3. **Second-order consequences** — futures wheel: one first-order consequence per STEEPLED dimension, one or two second-order consequences from two of them, one third-order consequence with confidence. Every link must read "because A, possibly B"; links without a causal chain are deleted. Ends with two checks: which layer is easiest to overlook, and what watching only first-order effects would miss.
4. **Opportunity scan** — up to two opportunities and two risks, each with an observable trigger (indicator, source, threshold) grounded in this week's evidence.
5. **Next week** — two or three items, each with why it matters, the indicator, its source, the threshold and the review cadence.

## Monthly

1. **Three tables** — trend overview (first appearance, weeks present, strength track, end-of-month maturity, impact level, certainty, STEEPLED driver, direction); trajectory table for strengthening and new trends with the week where strength jumped and the event behind it; scoring matrix on impact, uncertainty, transmission speed and breadth, where impact ≥4 with uncertainty ≥3 enters scenario analysis, impact ≥4 with uncertainty ≤2 gets a direct call, and speed 5 with breadth ≥4 is forced into scenario analysis.
2. **Framework judgement** (150 characters, four sentences) — dominant trend, biggest variable, what needs preparing first, next month's watch items and thresholds.
3. **Four scenarios** — base 50–60%, optimistic 10–25%, pessimistic 10–25%, black swan under 10%. Each carries a description, early warning signals and a dynamic trigger. The black swan is mandatory and must explain how it invalidates the other three.
4. **Industry ranking** — only industries touched by at least two stories or one trend. Policy, technology, demand and capital scored 1–5, minus a compliance penalty of 0–2; composite = mean of four minus penalty. A second table compares the previous two periods, the last period and this period, with the turning month; dropped industries are listed separately with a reason.
5. **Career accumulation** — frequency of direct impact, the most frequent transmission path and how often it recurred, and whether last month's action was executed, with effect and obstacles.

## Why these dimensions

Each dimension targets a specific failure mode rather than adding angles for completeness.

- **Probabilities need evidence.** Tetlock tracked 284 experts and 82,361 forecasts over two decades; beyond about a year, accuracy approached chance. Brier (1950) made probability forecasts scorable, and only scorable claims can be improved. Hence five bands, each with stated precedent, quantitative signal or official timetable, otherwise "not assessable".
- **Fixed steps over intuition.** Meehl (1954) on clinical versus statistical prediction; Grove et al. (2000) found mechanical rules equal or superior in a meta-analysis. The fixed seven steps and fixed table columns follow that logic.
- **Falsification over confirmation.** Most participants in Wason's (1960) 2-4-6 task only tested confirming cases; Nickerson (1998) reviews the bias. So every weekly trend goes through ACH (Heuer 1999): competing hypotheses, refuting evidence, keep the least refuted.
- **Eight dimensions, not five.** STEEP omits law, ethics and demographics, which often decide regulatory and reputational outcomes. All eight are scanned, and "no significant link" still needs a reason.
- **Time bands.** Accuracy decays with horizon, so five bands tag every claim with a shelf life; the longest carries confidence.
- **Framing matters.** Entman (1993) on the four functions of frames, Iyengar (1991) on episodic framing driving individual attribution, Vallone et al. (1985) on the hostile media effect. Hence step 5 and its mandatory emotional-amplification note.
- **Signals need tiers.** Ansoff (1975) introduced weak-signal response precisely so organisations act before the picture is complete.
- **Consequences need causal chains.** The futures wheel (Glenn, early 1970s) runs to a third ring, and every ring must read "because A, possibly B".
- **Scenarios need a black swan.** Shell made scenario planning routine in the 1970s (Wack 1985; Schwartz 1991); the point is decisions that survive several futures, not one forecast. The black swan band (Taleb 2007) is judged by whether it invalidates the other three, not by its probability.
- **Indicators must be decidable.** Base-rate neglect (Tversky & Kahneman 1974), planning-fallacy underestimation (Buehler et al. 1994) and Flyvbjerg et al. (2002) on 258 transport projects, 86% over budget and a mean overrun of 28% with no improvement across seventy years, all point the same way. So next-week items need indicator, source, threshold and cadence, or they get deleted.

Full rationale, failure modes and 26 references: [`references/95-文献依据.md`](references/95-文献依据.md).

## Charts

Two for the weekly (trend trajectory, signal scorecard), three for the monthly (multi-dimension radar, industry trend, scenario probability). Only scored dimensions are plotted, insufficient data means no chart, and every chart carries a one-line reading.

![Trend trajectory](charts/weekly_trend.svg)
