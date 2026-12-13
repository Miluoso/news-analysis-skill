#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""信息源体检：逐个源抓一次，报能不能用、有多少条、最新一条是什么时候的。

    python scripts/probe_sources.py                       # 用 config/sources.yaml
    python scripts/probe_sources.py --config my.yaml --json

用途：网络环境变了（被墙、被 403、RSS 停更）时，先跑一遍，别在报告里猜。
退出码 0 表示至少一半源可用；全挂或全部不可用返回 1。
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fetch_news as fn  # noqa: E402


def probe(src, defaults):
    url = src.get("url")
    ua = defaults.get("user_agent", "news-analysis-skill/0.3")
    timeout = int(defaults.get("timeout", 12))
    row = {"id": src.get("id"), "domain": src.get("domain"), "name": src.get("name"), "url": url}
    data, used, last = None, None, ""
    for cand, kind in [(url, "直连")] + [(u, "镜像") for u in src.get("fallbacks", []) or []]:
        try:
            data, used = fn.fetch(cand, timeout=timeout, ua=ua, retries=0), (kind, cand)
            if src.get("fallbacks") and kind == "镜像":
                row["via"] = cand
            break
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {str(e)[:50]}"
            continue
    if data is None:
        row.update(ok=False, reason=last or "无响应")
        return row
    try:
        items = fn.parse_feed(data)
    except Exception as e:  # noqa: BLE001
        row.update(ok=False, reason=f"解析失败 {type(e).__name__}")
        return row
    dates = [i["published"] for i in items if i.get("published")]
    newest = max(dates) if dates else None
    row.update(ok=bool(items), count=len(items))
    if newest:
        age_hours = (datetime.now(timezone.utc) - newest).total_seconds() / 3600
        row["newest"] = newest.strftime("%Y-%m-%d %H:%M")
        row["age_hours"] = round(age_hours, 1)
        if age_hours > 72:
            row["warn"] = f"最新一条已 {age_hours/24:.0f} 天前，疑似停更"
    elif items:
        row["warn"] = "条目没有发布时间，靠链接日期过滤"
    return row


def main():
    ap = argparse.ArgumentParser(description="信息源体检")
    ap.add_argument("--config", default="config/sources.yaml")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None, help="体检结果落盘路径，默认 archive/health/health.json")
    args = ap.parse_args()

    if not os.path.exists(args.config):
        print(f"找不到配置：{args.config}（先 cp config/sources.example.yaml config/sources.yaml）",
              file=sys.stderr)
        return 2
    cfg = fn.load_config(args.config)
    defaults = cfg.get("defaults", {})
    rows = [probe(s, defaults) for s in cfg.get("sources", [])]

    out_path = args.out or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                       "archive", "health", "health.json")
    ok = sum(1 for r in rows if r["ok"])
    payload = {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": os.path.abspath(args.config),
        "total": len(rows),
        "ok": ok,
        "domains_ok": sorted({r.get("domain") for r in rows if r["ok"] and r.get("domain")}),
        "results": rows,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        ok = sum(1 for r in rows if r["ok"])
        print(f"{'源':16}{'领域':14}{'条目':>6}  {'最新':16}  说明")
        for r in rows:
            flag = "OK  " if r["ok"] else "FAIL"
            print(f"{flag}{str(r.get('name'))[:10]:12}{str(r.get('domain'))[:12]:14}"
                  f"{r.get('count', 0):>6}  {r.get('newest', '—'):16}  "
                  f"{r.get('warn') or r.get('reason', '')}")
        domains = {r.get("domain") for r in rows if r["ok"]}
        print(f"\n可用 {ok}/{len(rows)}，覆盖领域：{'、'.join(sorted(d for d in domains if d))}")
        print(f"已写入 {out_path}（体检时间 {payload['checked_at']}）")
        need = set(cfg.get("selection", {}).get("domains_required", []))
        missing = need - domains
        if missing:
            print(f"缺领域：{'、'.join(sorted(missing))}（日报要写空缺说明，或补源）")
    ok = sum(1 for r in rows if r["ok"])
    return 0 if ok and ok * 2 >= len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
