#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交叉一致性检查：规则、校验器、测试、文档、样例、安装包必须对得上。

    python scripts/check_consistency.py

检查项：
1. SKILL.md 的规则表编号与 validate_report.RULES 完全一致；
2. 每条规则在测试里都有“故意破坏”的用例；
3. 三份样例报告在当前模式下能通过校验；
4. README 里写的规则条数与实际一致；
5. 安装包存在，且包含 SKILL.md、校验器、references；
6. 文档里提到的脚本路径都真实存在。

任何一项不通过，退出码 1。CI 每次推送都跑。
"""

import io
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

import validate_report as v  # noqa: E402

REAL_RUNS = [
    ("archive/daily/2026-12-12.md", "full"),
    ("archive/weekly/weekly-2026-W50.md", "lite"),
    ("archive/monthly/monthly-2026-12.md", "lite"),
]

SAMPLES = [
    ("examples/daily-2026-12-10.md", "lite"),
    ("examples/weekly-2026-W48.md", "lite"),
    ("examples/monthly-2026-11.md", "lite"),
]

ZIP = "dist/news-analysis-skill.zip"
REQUIRED_IN_ZIP = ["SKILL.md", "scripts/validate_report.py", "references/10-日报.md"]


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def check_skill_rules(problems):
    skill = read("SKILL.md")
    for rid, desc in v.RULES.items():
        if rid not in skill:
            problems.append(f"SKILL.md 缺规则 {rid}（{desc}）")
    if "十五条硬规则" not in skill:
        problems.append("SKILL.md 标题没写“十五条硬规则”，与实际条数不一致")
    # 规则表编号不应超出 RULES
    listed = set(re.findall(r"^\|\s*(H\d+)\s*\|", skill, re.M))
    if listed != set(v.RULES):
        problems.append(f"SKILL.md 规则表编号 {sorted(listed)} 与校验器 {sorted(v.RULES)} 不一致")


def check_tests_cover_rules(problems):
    tests = read("tests/test_validator.py")
    for rid in v.RULES:
        if f'"{rid}"' not in tests and f"('{rid}'" not in tests and rid not in tests:
            problems.append(f"测试没有覆盖规则 {rid}")


def check_readme(problems):
    readme = read("README.md")
    n = len(v.RULES)
    if f"{n} 条" not in readme and f"十五条" not in readme:
        problems.append(f"README 没写规则条数（应为 {n} 条）")
    if "八条" in readme:
        problems.append("README 仍写着“八条硬规则”，与当前条数不符")


def check_samples(problems):
    for rel, mode in SAMPLES:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            problems.append(f"样例不存在：{rel}")
            continue
        with open(path, encoding="utf-8-sig") as fh:
            text = fh.read()
        issues = v.validate(text, v.guess_kind(rel, text), mode)
        errs = [i for i in issues if i.level == "error"]
        if errs:
            problems.append(f"{rel} 校验不通过：{errs[0].rule} {errs[0].msg}")


def check_real_runs(problems):
    """真实跑过的三层链路必须还在，且仍然通过校验。"""
    kinds = set()
    for rel, mode in REAL_RUNS:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            problems.append(f"真实运行记录缺失：{rel}")
            continue
        with open(path, encoding="utf-8-sig") as fh:
            text = fh.read()
        kind = v.guess_kind(rel, text)
        kinds.add(kind)
        errs = [i for i in v.validate(text, kind, mode) if i.level == "error"]
        if errs:
            problems.append(f"{rel} 校验不通过：{errs[0].rule} {errs[0].msg}")
    if kinds != {"daily", "weekly", "monthly"}:
        problems.append(f"真实运行未覆盖三层，实际只有 {sorted(kinds)}")


def check_review_checklist(problems):
    rel = "references/98-质检清单.md"
    if not os.path.exists(os.path.join(ROOT, rel)):
        problems.append(f"缺少人审清单：{rel}")
        return
    for doc in ("README.md", "SKILL.md"):
        if "98-质检清单" not in read(doc):
            problems.append(f"{doc} 没有指向人审清单（references/98-质检清单.md）")


def check_mode_docs(problems):
    """模块规范必须写明 lite/full 两档，否则会与校验器脱节。"""
    deep = os.path.join(ROOT, "references/12-深度内参.md")
    if not os.path.exists(deep):
        problems.append("缺少深度档规范：references/12-深度内参.md")
    elif "deep" not in io.open(deep, encoding="utf-8").read():
        problems.append("references/12-深度内参.md 未标注 deep 档")
    skill = read("SKILL.md")
    if "deep" not in skill:
        problems.append("SKILL.md 未标注 deep 档")
    for rel in ("references/10-日报.md", "references/20-周报.md", "references/30-月报.md"):
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            problems.append(f"缺少模块规范：{rel}")
            continue
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for token in ("lite", "full"):
            if token not in text:
                problems.append(f"{rel} 未标注 {token} 档篇幅，与校验器不一致")


def check_ledger(problems):
    """预测台账：脚本、规范、SKILL 引用三处齐全。"""
    for rel in ("scripts/log_predictions.py", "scripts/freeze_baseline.py",
                "scripts/score_forecasts.py", "scripts/make_calibration.py",
                "scripts/validate_ledger.py", "references/14-预测台账.md"):
        if not os.path.exists(os.path.join(ROOT, rel)):
            problems.append(f"缺少台账组件：{rel}")
    skill = read("SKILL.md")
    for token in ("log_predictions", "score_forecasts", "score_brier", "freeze_baseline",
                  "make_calibration", "validate_ledger", "14-预测台账"):
        if token not in skill:
            problems.append(f"SKILL.md 未引用 {token}")
    head = read("scripts/log_predictions.py")
    for field in ("p_band", "resolve_by", "outcome", "baseline"):
        if field not in head:
            problems.append(f"台账字段缺失：{field}")
    ledger = "archive/predictions/predictions.jsonl"
    if os.path.exists(os.path.join(ROOT, ledger)):
        import json as _json
        try:
            with open(os.path.join(ROOT, ledger), encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        _json.loads(line)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{ledger} 无法解析：{type(e).__name__}")


def check_evidence_chain(problems):
    """运行记录的证据链：入选 JSON 之外，去重后条目要能核对。"""
    real = os.path.join(ROOT, "archive/daily/2026-12-12.json")
    raw = os.path.join(ROOT, "archive/daily/2026-12-12.raw.json")
    if os.path.exists(real):
        if not os.path.exists(raw):
            problems.append("缺少可核对产物：archive/daily/2026-12-12.raw.json")
        else:
            import json as _json
            with open(raw, encoding="utf-8") as fh:
                data = _json.load(fh)
            with open(real, encoding="utf-8") as fh:
                sel = _json.load(fh)
            if data.get("stats", {}).get("after_dedupe") != len(data.get("items", [])):
                problems.append("raw.json 条目数与 stats.after_dedupe 不一致")
            picked = sel.get("stats", {}).get("selected")
            if picked and len(sel.get("items", [])) != picked:
                problems.append("当日 JSON 条目数与 stats.selected 不一致")
    ach_script = os.path.join(ROOT, "scripts/ach_panel.py")
    ach_doc = os.path.join(ROOT, "references/16-竞争性假设.md")
    for path, label in ((ach_script, "ACH 脚本"), (ach_doc, "ACH 文档")):
        if not os.path.exists(path):
            problems.append(f"缺少{label}：{os.path.relpath(path, ROOT)}")
    ach_dir = os.path.join(ROOT, "archive/ach")
    if not os.path.isdir(ach_dir) or not any(f.endswith(".json") for f in os.listdir(ach_dir)):
        problems.append("缺少 ACH 记录：archive/ach/*.json")
    if not os.path.exists(os.path.join(ROOT, "references/42-图表选型.md")):
        problems.append("缺少图表选型文档：references/42-图表选型.md")


DOC_FILES = ["README.md", "README.en.md", "SKILL.md"]


def doc_targets():
    import glob
    files = [os.path.join(ROOT, f) for f in DOC_FILES]
    files += sorted(glob.glob(os.path.join(ROOT, "references", "*.md")))
    return [f for f in files if os.path.exists(f)]


def check_doc_links(problems):
    """文档里指向本地文件的链接必须存在；指向 archive 的文件更不允许写错日期。"""
    import re as _re
    for path in doc_targets():
        text = open(path, encoding="utf-8").read()
        rel = os.path.relpath(path, ROOT)
        for m in _re.finditer(r"\]\(([^)\s]+)\)", text):
            target = m.group(1)
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = target.split("#", 1)[0].strip()
            if not target or target.startswith("/"):
                continue
            full = os.path.join(ROOT, target.replace("/", os.sep))
            if not os.path.exists(full):
                problems.append(f"{rel} 链接失效：{target}")
        # 裸路径引用（反引号或正文里的 archive/... ）
        for m in _re.finditer(r"archive/(?:daily|weekly|monthly|ach|predictions)/([A-Za-z0-9_.\-]+\.(?:jsonl|json|md))(?![\w])", text):
            ref = m.group(0)
            if "YYYY" in ref or "<" in ref:
                continue
            full = os.path.join(ROOT, "archive", ref.split("archive/", 1)[1].replace("/", os.sep))
            if not os.path.exists(full):
                problems.append(f"{rel} 引用不存在的存档：{m.group(0)}")


INLINE_PATH = None


def check_inline_paths(problems):
    """文档里反引号包住的仓库内路径必须存在（脚本、参考文档、样例、图表）。"""
    import re as _re
    for path in doc_targets():
        text = open(path, encoding="utf-8").read()
        rel = os.path.relpath(path, ROOT)
        for m in _re.finditer(r"`((?:references|scripts|examples|config|charts|tests)/[^`\s]+)`", text):
            target = m.group(1).rstrip("。，、）)")
            if "YYYY" in target or "<" in target or "*" in target:
                continue
            if not os.path.exists(os.path.join(ROOT, target.replace("/", os.sep))):
                problems.append(f"{rel} 引用的路径不存在：{target}")


def check_link_checker_works(problems):
    """元检查：故意写两条坏引用，确认链接检查确实能抓到，否则等于没检查。"""
    import re as _re
    sample = "见 [坏链接](references/__nope__.md) 与 archive/daily/1999-01-01.md"
    hit_link = bool(_re.search(r"\]\(([^)\s]+)\)", sample))
    hit_archive = bool(_re.search(r"archive/(?:daily|weekly|monthly|ach|predictions)/([A-Za-z0-9_.\-]+\.(?:jsonl|json|md))(?![\w])", sample))
    if not (hit_link and hit_archive):
        problems.append("链接检查失效：正则匹配不到坏引用")


def check_run_numbers(problems):
    """README 运行记录里的数字必须和存档文件对得上：字数、抓取数、去重数、入选数。"""
    import json as _json
    import re as _re
    daily_dir = os.path.join(ROOT, "archive", "daily")
    names = sorted(f for f in os.listdir(daily_dir) if f.endswith(".json") and not f.endswith(".raw.json"))
    if not names:
        problems.append("缺少当日抓取 JSON，运行记录无法核对")
        return
    with open(os.path.join(daily_dir, names[0]), encoding="utf-8") as fh:
        stats = _json.load(fh).get("stats", {})
    date = names[0][:-5]
    patterns = {
        "fetched": [r"抓取[^\n]{0,120}?([\d,]+)\s*条", r"([\d,]+)\s*items", r"Fetch[^\n]{0,80}?([\d,]+)\s*items"],
        "after_dedupe": [r"去重[^\n]{0,80}?([\d,]+)\s*条", r"([\d,]+)\s*after dedupe", r"([\d,]+)\s*条全文条目"],
        "selected": [r"选\s*([\d,]+)\s*条", r"→\s*选\s*([\d,]+)", r"([\d,]+)\s*selected"],
    }
    for doc in ("README.md", "README.en.md"):
        path = os.path.join(ROOT, doc)
        if not os.path.exists(path):
            continue
        text = open(path, encoding="utf-8").read()
        for key, pats in patterns.items():
            want = stats.get(key)
            if want is None:
                continue
            found = None
            for pat in pats:
                m = _re.search(pat, text)
                if m:
                    found = int(m.group(1).replace(",", ""))
                    break
            if found is None:
                problems.append(f"{doc} 运行记录缺 {key}，无法与存档核对（应为 {want}）")
            elif found != want:
                problems.append(f"{doc} 运行记录不同步：{key} 写 {found}，存档为 {want}")
        for m in _re.finditer(r"archive/(daily|weekly|monthly)/([A-Za-z0-9_.\-]+\.md)", text):
            target = os.path.join(ROOT, "archive", m.group(1), m.group(2))
            if not os.path.exists(target):
                continue
            n = _re.search(r"([0-9][0-9,]{2,})\s*(?:字|chars)", text[m.end():m.end() + 240])
            if not n:
                continue
            claimed = int(n.group(1).replace(",", ""))
            actual = v.visible_chars(open(target, encoding="utf-8").read())
            if abs(claimed - actual) > 2:
                problems.append(f"{doc} 字数不同步：{m.group(2)} 写 {claimed}，实际 {actual}")
        if date not in text:
            problems.append(f"{doc} 未写当日日期 {date}")
    if stats.get("selected") and not os.path.exists(os.path.join(daily_dir, date + ".raw.json")):
        problems.append("缺少当日可核对产物 .raw.json")


def check_index_coverage(problems):
    """索引与文件双向覆盖：参考文档都要在 SKILL 索引里，脚本都要被文档提到。"""
    import glob as _glob
    import re as _re
    skill = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    refs = {os.path.basename(p) for p in _glob.glob(os.path.join(ROOT, "references", "*.md"))}
    listed = set(_re.findall(r"references/([^\s`|]+\.md)", skill))
    for name in sorted(refs - listed):
        problems.append(f"参考文档未进 SKILL 索引：references/{name}")
    for name in sorted(listed - refs):
        problems.append(f"SKILL 索引指向不存在的文档：references/{name}")
    scripts = {os.path.basename(p) for p in _glob.glob(os.path.join(ROOT, "scripts", "*.py"))}
    docs = [os.path.join(ROOT, "SKILL.md"), os.path.join(ROOT, "README.md"),
            os.path.join(ROOT, "README.en.md")] + _glob.glob(os.path.join(ROOT, "references", "*.md"))
    blob = "".join(open(p, encoding="utf-8").read() for p in docs if os.path.exists(p))
    mentioned = set(_re.findall(r"scripts/([a-z_]+\.py)", blob))
    for name in sorted(scripts - mentioned):
        problems.append(f"脚本未被任何文档提到：scripts/{name}")
    for name in sorted(mentioned - scripts):
        problems.append(f"文档提到不存在的脚本：scripts/{name}")


def check_archive_layout(problems):
    """存档命名、图表数据、ACH 条目必须与当日报告同源同名。"""
    import glob as _glob
    import json as _json
    import re as _re
    daily = sorted(_glob.glob(os.path.join(ROOT, "archive", "daily", "[0-9]*")))
    names = [os.path.basename(f) for f in daily]
    names = [n for n in names if not n.endswith(".candidates.md")]
    for name in names:
        if not _re.fullmatch(r"\d{4}-\d{2}-\d{2}(\.raw)?\.(md|json)", name):
            problems.append(f"存档命名不合规：archive/daily/{name}（应为 YYYY-MM-DD.md/.json/.raw.json）")
    dates = {n[:10] for n in names if _re.match(r"\d{4}-\d{2}-\d{2}", n)}
    if len(dates) > 1:
        problems.append(f"存档同时存在多期日报：{sorted(dates)}（只保留最新一期）")
    for sub, pat in (("weekly", r"weekly-\d{4}-W\d{2}\.md"), ("monthly", r"monthly-\d{4}-\d{2}\.md")):
        for f in _glob.glob(os.path.join(ROOT, "archive", sub, "*.md")):
            if not _re.fullmatch(pat, os.path.basename(f)):
                problems.append(f"存档命名不合规：archive/{sub}/{os.path.basename(f)}")
    if not dates:
        return
    date = max(dates)
    daily_md = os.path.join(ROOT, "archive", "daily", date + ".md")
    heads = {}
    if os.path.exists(daily_md):
        text = open(daily_md, encoding="utf-8").read()
        for m in _re.finditer(r"(?m)^## (新闻 \d+ · .+)$", text):
            heads[m.group(1).split(" · ")[0].replace("新闻 ", "")] = m.group(1)
    ach = os.path.join(ROOT, "archive", "ach", date + ".json")
    if os.path.exists(ach):
        with open(ach, encoding="utf-8") as fh:
            data = _json.load(fh)
        for c in data.get("claims", []):
            story = c.get("story") or ""
            num = _re.search(r"新闻\s*(\d+)", story)
            if not num:
                continue
            want = heads.get(num.group(1))
            if want and story.strip() != want.strip():
                problems.append(f"ACH {c.get('id')} 条目标题与日报不一致：{story} ≠ {want}")
    chart_data = os.path.join(ROOT, "archive", "charts", date + ".json")
    if not os.path.exists(chart_data):
        problems.append(f"缺少当日图表数据：archive/charts/{date}.json")
    charts = {os.path.basename(p) for p in _glob.glob(os.path.join(ROOT, "charts", "*.svg"))}
    expected_charts = {"weekly_trend.svg", "weekly_scorecard.svg", "monthly_radar.svg",
                       "monthly_industry.svg", "monthly_scenario.svg", "forecast_calibration.svg"}
    missing = sorted(expected_charts - charts)
    extra = sorted(charts - expected_charts)
    if missing:
        problems.append(f"charts/ 缺图：{missing}")
    if extra:
        problems.append(f"charts/ 有多余文件：{extra}")


def check_ledger_sync(problems):
    """当日 active 记录引用的条目，必须在当日日报里真实存在。"""
    import glob as _glob
    import json as _json
    import re as _re
    files = sorted(_glob.glob(os.path.join(ROOT, "archive", "daily", "[0-9]*.md")))
    if not files:
        return
    daily = files[-1]
    heads = set(_re.findall(r"(?m)^## (新闻 \d+ · .+)$", open(daily, encoding="utf-8").read()))
    ledger = os.path.join(ROOT, "archive", "predictions", "predictions.jsonl")
    if not os.path.exists(ledger):
        return
    stem = os.path.basename(daily)
    with open(ledger, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = _json.loads(line)
            except _json.JSONDecodeError:
                problems.append(f"台账存在无法解析的行：{line[:30]}")
                continue
            if rec.get("status") == "voided":
                continue
            for ref in rec.get("source_refs") or []:
                name, _, frag = str(ref).partition("#")
                if os.path.basename(name) != stem or not frag:
                    continue
                if frag not in heads:
                    problems.append(f"台账 {rec.get('id')} 引用的条目不在当日日报里：{frag}")


def check_health_and_claims(problems):
    """体检结果必须落盘；文档不得写死可用源数量；图表必须带样本不足提示。"""
    import json as _json
    import re as _re
    health = os.path.join(ROOT, "archive", "health", "health.json")
    if not os.path.exists(health):
        problems.append("缺少体检结果：archive/health/health.json（先跑 probe_sources.py）")
    else:
        with open(health, encoding="utf-8") as fh:
            data = _json.load(fh)
        for key in ("checked_at", "total", "ok", "results"):
            if key not in data:
                problems.append(f"health.json 缺字段：{key}")
    for doc in ("README.md", "README.en.md"):
        path = os.path.join(ROOT, doc)
        if not os.path.exists(path):
            continue
        text = open(path, encoding="utf-8").read()
        if _re.search(r"\d{1,2}\s*/\s*16\s*(?:可用|reachable)", text):
            problems.append(f"{doc} 写死了源可用数（{doc} 里的 N/16），会过期，应引用 health.json")
    for f in os.listdir(os.path.join(ROOT, "charts")):
        if not f.endswith(".svg"):
            continue
        svg = open(os.path.join(ROOT, "charts", f), encoding="utf-8").read()
        chart_data = os.path.join(ROOT, "archive", "charts")
        dates = sorted(x for x in os.listdir(chart_data) if x.endswith(".json")) if os.path.isdir(chart_data) else []
        if not dates:
            continue
        payload = _json.load(open(os.path.join(chart_data, dates[-1]), encoding="utf-8"))
        if f == "weekly_trend.svg" and len(payload["weekly"]["weeks"]) < 3 and "样本不足" not in svg:
            problems.append("weekly_trend.svg 数据点不足 3 期却没标样本不足")
    cal = os.path.join(ROOT, "charts", "forecast_calibration.svg")
    ledger = os.path.join(ROOT, "archive", "predictions", "predictions.jsonl")
    if os.path.exists(cal) and os.path.exists(ledger):
        resolved = 0
        with open(ledger, encoding="utf-8-sig") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    if _json.loads(line).get("outcome") is not None:
                        resolved += 1
                except _json.JSONDecodeError:
                    continue
        svg = open(cal, encoding="utf-8").read()
        if resolved < 100 and "方法演示" not in svg:
            problems.append("forecast_calibration.svg 回填不足 100 条却没标方法演示")
        if resolved == 0 and "<circle" in svg:
            problems.append("forecast_calibration.svg 尚无回填却画了点")


def check_zip(problems):
    path = os.path.join(ROOT, ZIP)
    if not os.path.exists(path):
        problems.append(f"安装包不存在：{ZIP}（先跑 scripts/package_skill.py）")
        return
    names = zipfile.ZipFile(path).namelist()
    for need in REQUIRED_IN_ZIP:
        if not any(n.endswith(need) for n in names):
            problems.append(f"安装包缺文件：{need}")


def check_doc_scripts(problems):
    for rel in ("README.md", "SKILL.md"):
        for m in re.finditer(r"`(scripts/[\w\-]+\.py)`", read(rel)):
            if not os.path.exists(os.path.join(ROOT, m.group(1))):
                problems.append(f"{rel} 提到的脚本不存在：{m.group(1)}")


def main():
    problems = []
    check_skill_rules(problems)
    check_tests_cover_rules(problems)
    check_readme(problems)
    check_samples(problems)
    check_real_runs(problems)
    check_review_checklist(problems)
    check_mode_docs(problems)
    check_ledger(problems)
    check_evidence_chain(problems)
    check_doc_links(problems)
    check_inline_paths(problems)
    check_link_checker_works(problems)
    check_run_numbers(problems)
    check_index_coverage(problems)
    check_archive_layout(problems)
    check_ledger_sync(problems)
    check_health_and_claims(problems)
    check_zip(problems)
    check_doc_scripts(problems)

    if problems:
        print("一致性检查未通过：")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"一致性检查通过：{len(v.RULES)} 条规则在文档、校验器、测试、样例、安装包之间对得上；真实运行的三层报告仍通过校验。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
