# -*- coding: utf-8 -*-
"""生成论文 v4 附录三表与正文表的 LaTeX 片段（数据直读落盘 CSV，杜绝手抄错）。
输出: 论文v4/tables/*.tex
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]          # 仓库根 A题解法2.0（__file__ 相对推导）
FIG = ROOT / "基线" / "results" / "figures_data"
RES = ROOT / "基线" / "results"
OUTD = ROOT / "论文v4" / "tables"
OUTD.mkdir(exist_ok=True)


def esc(s: str) -> str:
    return str(s).replace("_", r"\_").replace("%", r"\%").replace("&", r"\&")


def fmt(v, nd=3):
    if pd.isna(v):
        return "--"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def write(name: str, text: str):
    with open(OUTD / name, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("写入", name, len(text), "字符")


# ---- B8 双轨对照 50 维全表 ----
d3 = pd.read_csv(FIG / "D3_双轨对照.csv", encoding="utf-8-sig")
rows = []
for r in d3.itertuples():
    rows.append(f"{esc(r.dim)} & {r.anchor} & {fmt(r.rho)} & {fmt(r.mean_abs_diff)} \\\\")
tex = "\n".join(rows)
write("tab_B8_双轨对照50维.tex", tex)

# ---- B9 OAV_ref 敏感性 25 维明细 ----
d1 = pd.read_csv(FIG / "D1_OAVref敏感性.csv", encoding="utf-8-sig")
rows = []
for r in d1.itertuples():
    rows.append(
        f"{esc(r.dim)} & {fmt(r.diff_rate)} & {int(r.max_diff) if pd.notna(r.max_diff) else '--'} & "
        f"{fmt(r.median_L10, 1)} & {fmt(r.median_L100, 1)} & {fmt(r.spearman_s10_s100)} \\\\"
    )
write("tab_B9_OAVref敏感性25维.tex", "\n".join(rows))

# ---- B1' 锚定分级全表 50 维 ----
f4 = pd.read_csv(FIG / "F4_锚定分级表.csv", encoding="utf-8-sig")
rows = []
for r in f4.itertuples():
    comp = "--" if pd.isna(r.compound) else esc(r.compound)
    rho = "--" if pd.isna(r.rho) else fmt(r.rho)
    grade = "--" if pd.isna(r.grade) else fmt(r.grade, 1)
    mu = fmt(r.mu_stat) if pd.notna(r.mu_stat) else "--"
    basis = esc(r.basis) if pd.notna(r.basis) else "统计兜底"
    rows.append(f"{esc(r.dim)} & {r.kind} & {comp} & {basis} & {rho} & {grade} & {mu} \\\\")
write("tab_B1_锚定分级全表.tex", "\n".join(rows))

# ---- 负强对 89 对样例表（前 12 行，全表随附件） ----
neg = pd.read_csv(RES / "问题2_负强对披露.csv", encoding="utf-8-sig")
rows = []
for r in neg.head(12).itertuples():
    rows.append(f"{esc(r.a)} & {esc(r.b)} & {fmt(r.rho)} \\\\")
write("tab_负强对样例.tex", "\n".join(rows))

# ---- 语义直锚 9 维表（§6 正文用，取代/校准 v3 表6-2） ----
f4c = f4[f4["basis"].isin(["官方档1", "文献档2(R-200)", "文献档2(R-200)；eugenol 备选"])]
rows = []
for r in f4c.itertuples():
    grade = "一级" if r.rho >= 0.30 else "二级"
    rows.append(f"{esc(r.dim)} & {esc(r.compound)} & {fmt(r.rho)} & {grade} & {esc(r.basis)} \\\\")
write("tab_语义直锚9维.tex", "\n".join(rows))
print("全部完成")
