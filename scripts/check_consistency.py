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
