#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""台账校验：字段完整性、时间顺序、是否事后改预测。

    python scripts/validate_ledger.py
    python scripts/validate_ledger.py --ledger archive/predictions/predictions.jsonl --json

检查项（对应 references/14 的红线）：
    L1 每行可解析为 JSON，字段齐全
    L2 made_at < resolve_by
    L3 outcome 只能是 null / 0 / 1；为 null 时 resolved_at 必须为 null
    L4 已回填时 resolved_at ≥ resolve_by（不得提前判定）
    L5 p 在 0–1，p_band 与 p 的区间中点一致（容差 0.001）
    L6 id 唯一
    L7 已回填须有 outcome_src
"""

import argparse
import json
import os
import sys

DEFAULT_LEDGER = "archive/predictions/predictions.jsonl"
REQUIRED = ["id", "made_at", "text", "event_def", "p", "p_band", "basis", "horizon",
            "resolve_by", "outcome", "resolved_at", "outcome_src", "source_refs", "baseline"]


ALLOWED_STATUS = {"active", "voided"}


def check_line(i, rec):
    issues = []
    missing = [f for f in REQUIRED if f not in rec]
    if missing:
        issues.append(f"L1 行{i} 缺字段：{'、'.join(missing)}")
        return issues
    if not (rec["made_at"] < rec["resolve_by"]):
        issues.append(f"L2 行{i} made_at ≥ resolve_by（{rec['id']}）")
    if rec["outcome"] not in (None, 0, 1):
        issues.append(f"L3 行{i} outcome 非法：{rec['outcome']}")
    if rec["outcome"] is None and rec["resolved_at"]:
        issues.append(f"L3 行{i} 未判定却写了 resolved_at（{rec['id']}）")
    if rec["outcome"] is not None:
        if not rec["resolved_at"]:
            issues.append(f"L4 行{i} 已判定但缺 resolved_at")
        elif rec["resolved_at"] < rec["resolve_by"]:
            issues.append(f"L4 行{i} 提前判定：resolved_at < resolve_by（{rec['id']}）")
        if not rec["outcome_src"]:
            issues.append(f"L7 行{i} 缺 outcome_src")
    p = rec["p"]
    if not isinstance(p, (int, float)) or not 0 <= p <= 1:
        issues.append(f"L5 行{i} p 不在 0–1：{p}")
    else:
        try:
            low, high = [float(x) for x in str(rec["p_band"]).replace("%", "").split("–")]
            if abs((low + high) / 200 - p) > 0.001:
                issues.append(f"L5 行{i} p={p} 与区间 {rec['p_band']} 中点不一致")
        except ValueError:
            issues.append(f"L5 行{i} p_band 无法解析：{rec['p_band']}")
    status = rec.get("status", "active")
    if status not in ALLOWED_STATUS:
        issues.append(f"L8 行{i} status 取值非法：{status}")
    if status == "voided":
        if not rec.get("void_reason"):
            issues.append(f"L8 行{i} voided 记录缺 void_reason")
        if rec.get("outcome") is not None:
            issues.append(f"L8 行{i} voided 记录不应有 outcome")
    elif rec.get("void_reason"):
        issues.append(f"L8 行{i} 非 voided 记录不应带 void_reason")
    return issues


def rotated_refs(ledger_path):
    """统计 source_refs 指向已被轮换移出的报告：属历史保留，不算失败。"""
    base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(ledger_path))))
    missing = []
    if not os.path.exists(ledger_path):
        return missing
    with open(ledger_path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("status") == "voided":
                continue
            for ref in rec.get("source_refs") or []:
                name = str(ref).split("#", 1)[0]
                if not name.endswith(".md"):
                    continue
                hit = os.path.join(base, "archive", "daily", os.path.basename(name))
                if not os.path.exists(hit):
                    missing.append((rec.get("id"), name))
    return missing


def validate(path):
    issues, seen = [], set()
    if not os.path.exists(path):
        return [f"台账不存在：{path}"]
    with open(path, encoding="utf-8-sig") as fh:
        for i, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as e:
                issues.append(f"L1 行{i} JSON 解析失败：{e.msg}")
                continue
            issues.extend(check_line(i, rec))
            rid = rec.get("id")
            if rid in seen:
                issues.append(f"L6 行{i} id 重复：{rid}")
            seen.add(rid)
    return issues


def main():
    ap = argparse.ArgumentParser(description="台账校验")
    ap.add_argument("--ledger", default=DEFAULT_LEDGER)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    issues = validate(args.ledger)
    if args.json:
        print(json.dumps({"ledger": args.ledger, "issues": issues}, ensure_ascii=False, indent=2))
    elif issues:
        print(f"{args.ledger} 未通过：")
        for x in issues:
            print("  " + x)
    else:
        print(f"{args.ledger} 通过：字段、时间顺序、区间一致性均合规")
        rotated = rotated_refs(args.ledger)
        if rotated:
            ids = sorted({r[0] for r in rotated})
            print(f"历史保留：{len(ids)} 条记录引用的报告已按轮换规则移出仓库（{', '.join(ids[:6])}"
                  f"{'…' if len(ids) > 6 else ''}），回填以 id 为准")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
