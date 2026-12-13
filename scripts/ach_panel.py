#!/usr/bin/env python3
"""竞争性假设小组（ACH panel）与审稿人（skeptic）。

三个假设位各自独立提出一种解释（互不参考），主流程只做证伪收敛：
谁被证据推翻得最少，谁被暂时保留；证据无法区分时明确写"未收敛"，不硬选。

用法：
  python scripts/ach_panel.py --claims archive/ach/2026-12-12.json
  python scripts/ach_panel.py --claims archive/ach/2026-12-12.json --report archive/daily/2026-12-12.md
  python scripts/ach_panel.py --report archive/daily/2026-12-12.md --skeptic
  python scripts/ach_panel.py --claims FILE --json
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import log_predictions as lp  # noqa: E402
import validate_report as vr  # noqa: E402

MIN_HYPOTHESES = 3
MARGIN_CONVERGED = 2
MARGIN_WEAK = 1


class Finding:
    def __init__(self, level, code, msg, where=""):
        self.level = level
        self.code = code
        self.msg = msg
        self.where = where

    def as_dict(self):
        return {"level": self.level, "code": self.code, "msg": self.msg, "where": self.where}

    def __str__(self):
        loc = f" {self.where}" if self.where else ""
        return f"[{self.level}] {self.code}{loc} {self.msg}"


def load_claims(path):
    with open(path, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    claims = data.get("claims") or []
    if not claims:
        raise ValueError("claims 为空：至少给出 1 条待检验判断")
    return data


def check_structure(data):
    """每个判断必须有三条互斥假设，且每条假设都要有可推翻它的证据。"""
    out = []
    for c in data["claims"]:
        cid = c.get("id", "?")
        hs = c.get("hypotheses") or []
        if len(hs) < MIN_HYPOTHESES:
            out.append(Finding("error", "A1", f"{cid} 只有 {len(hs)} 条假设，至少 {MIN_HYPOTHESES} 条", cid))
        texts = set()
        for h in hs:
            hid = h.get("id", "?")
            t = (h.get("text") or "").strip()
            if not t:
                out.append(Finding("error", "A1", f"{cid}/{hid} 假设为空", cid))
            if t in texts:
                out.append(Finding("error", "A1", f"{cid}/{hid} 与另一条假设文字重复，不构成竞争解释", cid))
            texts.add(t)
            if not h.get("evidence_against"):
                out.append(Finding("error", "A2", f"{cid}/{hid} 没有可推翻证据，属不可证伪", cid))
            if len(h.get("evidence_for") or []) < 1:
                out.append(Finding("warning", "A2", f"{cid}/{hid} 没有支持证据", cid))
        if not c.get("indicators"):
            out.append(Finding("warning", "A3", f"{cid} 没有判别性指标，证据再多样也无法区分假设", cid))
    return out


def score_claim(claim):
    """按不一致证据计数：被推翻得最少的假设暂时保留。"""
    rows = []
    for h in claim["hypotheses"]:
        against = h.get("evidence_against") or []
        weight = sum(float(e.get("weight", 1)) if isinstance(e, dict) else 1.0 for e in against)
        rows.append({
            "id": h.get("id"),
            "text": h.get("text", ""),
            "for": len(h.get("evidence_for") or []),
            "against": len(against),
            "inconsistency": round(weight, 2),
        })
    rows.sort(key=lambda r: (r["inconsistency"], r["against"], -r["for"]))
    best, second = rows[0], (rows[1] if len(rows) > 1 else None)
    margin = None if second is None else round(second["inconsistency"] - best["inconsistency"], 2)
    if margin is None:
        state = "未收敛"
    elif margin >= MARGIN_CONVERGED:
        state = "收敛"
    elif margin >= MARGIN_WEAK:
        state = "弱收敛"
    else:
        state = "未收敛"
    return rows, best, margin, state


def analyze(data):
    findings = check_structure(data)
    verdicts = []
    for c in data["claims"]:
        rows, best, margin, state = score_claim(c)
        if state == "未收敛":
            findings.append(Finding("warning", "A4",
                                    f"{c['id']} 证据无法区分假设（差距 {margin}），保留待补证", c["id"]))
        assert_id = c.get("report_assertion_hypothesis")
        if assert_id and assert_id != best["id"]:
            findings.append(Finding("warning", "A5",
                                    f"{c['id']} 报告隐含 {assert_id}，面板保留 {best['id']}，报告结论强于证据",
                                    c["id"]))
        ind = c.get("indicators") or []
        if state == "收敛" and ind:
            for i in ind:
                if not i.get("watch"):
                    findings.append(Finding("warning", "A3",
                                            f"{c['id']} 指标 {i.get('name')} 没有观察阈值", c["id"]))
        verdicts.append({
            "id": c["id"],
            "claim": c.get("claim", ""),
            "story": c.get("story", ""),
            "state": state,
            "margin": margin,
            "kept": best["id"],
            "kept_text": best["text"],
            "rows": rows,
            "indicators": ind,
            "flip": c.get("flip_condition", ""),
        })
    return findings, verdicts


def render_markdown(data, verdicts, findings, report_path=None):
    lines = ["# 竞争性假设小组结论", ""]
    lines.append(f"数据文件：{data.get('date', '')}，判断数：{len(verdicts)}，"
                 f"每条 {MIN_HYPOTHESES} 条互斥假设。")
    lines.append("")
    for v in verdicts:
        lines.append(f"## {v['id']} · {v['claim']}")
        lines.append("")
        if v["story"]:
            lines.append(f"对应报告条目：{v['story']}")
            lines.append("")
        lines.append("| 假设 | 解释 | 支持证据数 | 反驳证据数 | 不一致权重 |")
        lines.append("|---|---|---|---|---|")
        for r in v["rows"]:
            mark = "**保留**" if r["id"] == v["kept"] else ""
            lines.append(f"| {r['id']} {mark} | {r['text']} | {r['for']} | {r['against']} | {r['inconsistency']} |")
        lines.append("")
        lines.append(f"判定：{v['state']}（与次优假设差距 {v['margin']}）→ 保留 {v['kept']}。")
        if v["flip"]:
            lines.append(f"翻转条件：{v['flip']}")
        if v["indicators"]:
            lines.append("")
            lines.append("| 判别性指标 | 观察阈值 |")
            lines.append("|---|---|")
            for i in v["indicators"]:
                lines.append(f"| {i.get('name', '')} | {i.get('watch', '未给阈值')} |")
        lines.append("")
    if findings:
        lines.append("## 审稿发现")
        lines.append("")
        for f in findings:
            lines.append(f"- {f}")
    return "\n".join(lines) + "\n"


def skeptic(report_path, claims_data=None):
    """审稿人：先跑规则校验，再查三类硬伤（单一信源、无量化的断言、台账对不上）。"""
    findings = []
    with open(report_path, encoding="utf-8-sig") as fh:
        text = fh.read()
    kind = vr.guess_kind(report_path, text) or "daily"
    mode = "deep" if "深度内参" in text[:200] else ("full" if text.count("## 新闻") >= 4 else "lite")
    for issue in vr.validate(text, kind, mode, report_path=report_path):
        findings.append(Finding(issue.level, issue.rule, issue.msg, f"{kind}/{mode}"))

    sections = re.split(r"^## ", text, flags=re.M)[1:]
    for sec in sections:
        title = sec.split("\n", 1)[0].strip()
        if not re.match(r"(新闻|情报)\s*\d", title):
            continue
        body = sec
        if re.search(r"单一媒体报道|单一媒体|未获第二信源", body):
            findings.append(Finding("warning", "S1", f"{title}：结论只有单一信源，需降权或补交叉确认", title))
        facts = re.search(r"事实[：:]([^\n]{0,200})", body)
        if facts and not re.search(r"\d", facts.group(1)):
            findings.append(Finding("warning", "S2", f"{title}：事实段没有量化数据", title))
        probs = re.findall(r"(很可能|可能|大概率|小概率)[（(](\d{1,3})[–\-~](\d{1,3})%[）)]", body)
        if probs:
            cites = re.findall(r"依据[是为][：:]?([^。；\n]{0,40})", body)
            if len(cites) < len(probs):
                findings.append(Finding("warning", "S3",
                                        f"{title}：{len(probs)} 处概率只有 {len(cites)} 条依据", title))

    ledger = os.path.join(os.path.dirname(HERE), "archive", "predictions", "predictions.jsonl")
    if os.path.exists(ledger) and claims_data:
        ids = set()
        with open(ledger, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    ids.add(json.loads(line).get("id"))
        for c in claims_data.get("claims", []):
            if c.get("ledger_id") and c["ledger_id"] not in ids:
                findings.append(Finding("error", "S4",
                                        f"{c['id']} 引用的台账条目 {c['ledger_id']} 不存在", c.get("id")))
    return findings


def main():
    ap = argparse.ArgumentParser(description="ACH 竞争性假设小组与审稿人")
    ap.add_argument("--claims", default=None, help="判断与假设的 JSON")
    ap.add_argument("--report", default=None, help="待审报告")
    ap.add_argument("--skeptic", action="store_true", help="只跑审稿")
    ap.add_argument("--out", default=None, help="把结论写入文件")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not args.claims and not args.report:
        ap.error("至少给 --claims 或 --report")

    findings, verdicts, data = [], [], None
    if args.claims and not args.skeptic:
        data = load_claims(args.claims)
        findings, verdicts = analyze(data)
    text_out = ""
    if verdicts:
        text_out = render_markdown(data, verdicts, findings)
    if args.report:
        sf = skeptic(args.report, data)
        findings.extend(sf)
        text_out += "\n## 报告审稿\n\n" + "\n".join(f"- {f}" for f in sf) + "\n"

    if args.json:
        payload = {"verdicts": verdicts,
                   "findings": [f.as_dict() for f in findings]}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(text_out)
        errs = [f for f in findings if f.level == "error"]
        print(f"汇总：判断 {len(verdicts)} 条，error {len(errs)}，"
              f"warning {len(findings) - len(errs)}")

    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text_out)
    return 1 if any(f.level == "error" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
