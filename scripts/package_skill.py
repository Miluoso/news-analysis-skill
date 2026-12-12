#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把仓库打包成可直接安装的 skill 包（zip）。

    python scripts/package_skill.py            # 输出 dist/news-analysis-skill.zip

只收 skill 真正需要的东西：SKILL.md、references/、scripts/、config 模板、examples。
不收 .git、tests、charts、archive —— 那些是仓库的东西，不是运行时要的东西。
"""

import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "dist", "news-analysis-skill.zip")

INCLUDE_FILES = ["SKILL.md", "LICENSE", "config/sources.example.yaml", "config/sources.yaml"]
INCLUDE_DIRS = ["references", "scripts", "examples"]


def version():
    p = os.path.join(ROOT, "SKILL.md")
    txt = open(p, encoding="utf-8").read()
    m = re.search(r"version:\s*([\w.\-]+)", txt)
    return m.group(1) if m else "0.0.0"


def gather():
    files = []
    for f in INCLUDE_FILES:
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            files.append(f)
    for d in INCLUDE_DIRS:
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for dirpath, _, names in os.walk(base):
            if "__pycache__" in dirpath:
                continue
            for n in names:
                if n.endswith((".pyc", ".pyo")):
                    continue
                full = os.path.join(dirpath, n)
                files.append(os.path.relpath(full, ROOT).replace("\\", "/"))
    return sorted(files)


def main():
    ver = version()
    files = gather()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files:
            z.write(os.path.join(ROOT, rel), f"news-analysis-skill/{rel}")
    size = os.path.getsize(OUT)
    print(f"已打包 {OUT}")
    print(f"版本 {ver}，文件 {len(files)} 个，{size / 1024:.1f} KB")
    print("安装：解压后用 Agent 的“安装本地技能”指向解压目录，或直接指向本仓库根目录。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
