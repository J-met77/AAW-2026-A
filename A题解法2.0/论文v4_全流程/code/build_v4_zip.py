# -*- coding: utf-8 -*-
"""v4 提交包打包脚本：只读各源目录，产出 提交包/A000000_v4附件.zip"""
import os
import zipfile
from pathlib import Path

ROOT = Path(r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0")
OUT = ROOT / "提交包" / "A000000_v4附件.zip"

EXCLUDE_DIRS = {"__pycache__"}
EXCLUDE_EXT = {".pyc", ".pyo"}

def add_tree(zf: zipfile.ZipFile, src: Path, arc: str):
    n = 0
    for p in sorted(src.rglob("*")):
        if any(part in EXCLUDE_DIRS for part in p.parts):
            continue
        if p.suffix in EXCLUDE_EXT:
            continue
        if p.is_file():
            zf.write(p, f"{arc}/{p.relative_to(src).as_posix()}")
            n += 1
    return n

def add_file(zf, src: Path, arc: str):
    zf.write(src, arc)
    return 1

def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    counts = {}
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        counts["code"] = add_tree(zf, ROOT / "工作" / "code", "code")
        counts["results"] = add_tree(zf, ROOT / "工作" / "results", "results")
        counts["logs"] = add_tree(zf, ROOT / "工作" / "logs", "logs")
        counts["data_derived"] = add_tree(zf, ROOT / "工作" / "data_derived", "data_derived")
        v4c = ROOT / "论文v4_全流程" / "code"
        counts["v4_code"] = sum(add_file(zf, v4c / f, f"论文v4_全流程/code/{f}")
                                for f in ("make_figA_figB.py", "make_appendix_tables.py", "q2_repro_audit.py"))
        v4f = ROOT / "论文v4_全流程" / "figures_data"
        counts["v4_figures_data"] = sum(add_file(zf, v4f / f, f"论文v4_全流程/figures_data/{f}")
                                        for f in ("A_灵敏度全景.csv", "B_结构保真散点.csv"))
        counts["README"] = add_file(zf, ROOT / "提交包" / "README.md", "README.md")
    # 校验：关键件在包内
    with zipfile.ZipFile(OUT) as zf:
        names = set(zf.namelist())
        musts = [
            "code/run.sh", "code/requirements.txt", "code/src/common.py", "code/src/q3_pipeline.py",
            "results/问题1_感官评分表_卡片版.xlsx",
            "results/问题2_复现证明_原始值口径.json",
            "results/问题2_6csv复算_原始值口径.json",
            "results/问题3_相关结构保真对照.csv",
            "logs/q2_final.log",
            "论文v4_全流程/code/make_figA_figB.py",
            "论文v4_全流程/figures_data/A_灵敏度全景.csv",
            "README.md",
        ]
        missing = [m for m in musts if m not in names]
        xlsx = [n for n in names if n.endswith("卡片版.xlsx")]
    print("分包计数:", counts, "| 总件数:", len(names))
    print("卡片版 xlsx 在包:", xlsx)
    print("缺失关键件:", missing if missing else "无")
    print("zip 大小 MB:", round(OUT.stat().st_size / 1048576, 2))

if __name__ == "__main__":
    main()
