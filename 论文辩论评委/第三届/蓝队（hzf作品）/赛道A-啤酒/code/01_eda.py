#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
01_eda.py · 赛道A 啤酒风味数据集 探索性分析（D0 首发）
产出（论文第 2 章"数据分析与预处理"素材）：
  tables/eda_01_缺失率Top20.csv      化合物缺失情况
  tables/eda_02_风格分布.csv         tasting_category_fine 计数
  tables/eda_03_log底数核查.csv      负值列 vs 校准浓度 反推 log10/ln（题目点名的自证任务）
  tables/eda_04_缺陷阈值.csv         8.xlsx 关键缺陷化合物阈值（Q3 约束依据）
  figures/fig01_缺失率Top20.png
  figures/fig02_风格分布.png
  figures/fig03_交叉相关热力图.png    6.csv 化学×感官 44×50
  figures/fig04_感官标准化分布.png   4.csv A_*/F_* 取值分布（0-6 反变换的依据）
运行：/usr/bin/python3 01_eda.py
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---- 路径与全局样式 ----
HERE = Path(__file__).resolve().parent          # .../2026初赛/赛道A-啤酒/code
REPO = HERE.parents[0]                          # .../2026初赛/赛道A-啤酒
DATA = HERE.parents[1] / "题目" / "初赛赛题" / "赛道A" / "附件"
FIG = REPO / "output" / "figures"
TAB = REPO / "output" / "tables"
FIG.mkdir(parents=True, exist_ok=True)
TAB.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "STHeiti"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 150

def norm(s: str) -> str:
    """列名归一：小写、去非字母数字、去常见单位后缀，用于跨表字段匹配。"""
    t = re.sub(r"[^a-z0-9]", "", str(s).lower())
    for suf in ("gl", "mgl", "mgl", "vvg", "psi", "ebc", "ibu"):
        if t.endswith(suf) and len(t) > len(suf) + 2:
            t = t[: -len(suf)]
    return t

# ---- 读取 ----
df1 = pd.read_csv(DATA / "1.csv")            # 化合物丰度（250×234，含 id/风格列）
df4 = pd.read_csv(DATA / "4.csv")            # 感官标准化结果（250×53）
df6 = pd.read_csv(DATA / "6.csv")            # 化学×感官交叉相关（44×51）
thr = pd.read_excel(DATA / "8.xlsx", sheet_name="Sensory thresholds")
cal = pd.read_excel(DATA / "8.xlsx", sheet_name="Calibrated chemical dataset")

num1 = df1.select_dtypes(include=[np.number])
meta1 = [c for c in ("beer", "beer_id", "tasting_category_fine") if c in df1.columns]
comp1 = [c for c in num1.columns if c not in meta1]

# ---- 1. 缺失率 ----
miss = (num1[comp1].isna().mean() * 100).sort_values(ascending=False)
miss.round(2).to_csv(TAB / "eda_01_缺失率Top20.csv", encoding="utf-8-sig")

fig, ax = plt.subplots(figsize=(7, 4))
top = miss.head(20)[::-1]
ax.barh(top.index, top.values, color="#4C72B0")
ax.set_xlabel("缺失率 (%)")
ax.set_title("化合物缺失率 Top-20（其余 214 列缺失率≈0）")
fig.tight_layout()
fig.savefig(FIG / "fig01_缺失率Top20.png")
plt.close(fig)

# ---- 2. 风格分布 ----
style = df1["tasting_category_fine"].value_counts()
style.rename_axis("风格").rename("样本数").to_csv(TAB / "eda_02_风格分布.csv", encoding="utf-8-sig")

fig, ax = plt.subplots(figsize=(7, 4))
style.plot.bar(ax=ax, color="#55A868")
ax.set_ylabel("样本数")
ax.set_title(f"风格标签分布（{df1['tasting_category_fine'].nunique()} 类，N={len(df1)}）")
fig.tight_layout()
fig.savefig(FIG / "fig02_风格分布.png")
plt.close(fig)

# ---- 3. log 底数核查（负值列 × 8.xlsx 校准浓度）----
cal_num = cal.select_dtypes(include=[np.number])
cal_map = {}
for c in cal_num.columns:
    cal_map.setdefault(norm(c), c)

rows = []
for c in comp1:
    col = num1[c]
    if col.min() >= 0 or col.isna().all():
        continue
    cc = cal_map.get(norm(c))
    if cc is None:
        rows.append({"化合物": c, "匹配": 0})
        continue
    m = pd.concat([col, cal[cc]], axis=1, keys=["x", "y"]).dropna()
    m = m[m["y"] > 0]
    if len(m) < 30:
        rows.append({"化合物": c, "匹配": len(m)})
        continue
    x, y = m["x"].values, m["y"].values
    r2 = {}
    for base, tag in ((10, "log10"), (np.e, "ln")):
        yhat = base ** x
        ss_res = np.sum((y - yhat) ** 2)
        ss_tot = np.sum((y - y.mean()) ** 2)
        r2[tag] = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
    best = max(r2, key=lambda k: (r2[k] if not np.isnan(r2[k]) else -9))
    rows.append({"化合物": c, "匹配": len(m), "R2_log10": round(r2["log10"], 4),
                 "R2_ln": round(r2["ln"], 4), "判定": best if max(r2.values()) > 0.9 else " inconclusive"})
logchk = pd.DataFrame(rows)
logchk.to_csv(TAB / "eda_03_log底数核查.csv", index=False, encoding="utf-8-sig")
ok = logchk[logchk["判定"].isin(["log10", "ln"])] if "判定" in logchk else pd.DataFrame()
verdict = "无匹配对，需人工对齐字段名" if ok.empty else (
    f"{len(ok)} 列可判定；{(ok['判定']=='log10').sum()} 列支持 log10、{(ok['判定']=='ln').sum()} 列支持 ln")
print(f"[log 底数] 负值列 {len(logchk)}，{verdict}")

# ---- 4. 缺陷化合物阈值表（Q3 约束）----
keys = ("DMS", "diacetyl", "butanedione", "4VG", "vinylguaiacol", "nonenal", "stale", "hops")
mask = thr.apply(lambda r: r.astype(str).str.contains("|".join(keys), case=False, na=False).any(), axis=1)
defect = thr[mask]
defect_cols = [c for c in ["chemical_name", "field_name_R", "unit", "off_flavors",
                           "threshold_mean", "threshold_median"] if c in thr.columns]
defect[defect_cols].to_csv(TAB / "eda_04_缺陷阈值.csv", index=False, encoding="utf-8-sig")
print(f"[缺陷阈值] 命中 {len(defect)} 行 → eda_04_缺陷阈值.csv")

# ---- 5. 交叉相关热力图（6.csv）----
mat = df6.set_index(df6.columns[0])
mat = mat.apply(pd.to_numeric, errors="coerce")
fig, ax = plt.subplots(figsize=(11, 7))
im = ax.imshow(mat.values, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
ax.set_xticks(range(mat.shape[1]))
ax.set_xticklabels(mat.columns, rotation=90, fontsize=6)
ax.set_yticks(range(mat.shape[0]))
ax.set_yticklabels(mat.index, fontsize=6)
ax.set_title(f"化学/理化指标 × 感官属性 交叉相关（{mat.shape[0]}×{mat.shape[1]}，官方 6.csv）")
fig.colorbar(im, ax=ax, shrink=0.8, label="Spearman ρ")
fig.tight_layout()
fig.savefig(FIG / "fig03_交叉相关热力图.png")
plt.close(fig)

# ---- 6. 感官标准化分布（4.csv）----
a_cols = [c for c in df4.columns if c.startswith("A_")]
f_cols = [c for c in df4.columns if c.startswith("F_")]
fig, ax = plt.subplots(figsize=(7, 4))
ax.hist(df4[a_cols].values.ravel(), bins=60, alpha=0.6, label=f"Aroma {len(a_cols)} 维")
ax.hist(df4[f_cols].values.ravel(), bins=60, alpha=0.6, label=f"Flavour {len(f_cols)} 维")
ax.set_xlabel("标准化评分（4.csv，非原始 0-6）")
ax.set_ylabel("频数")
ax.set_title("感官评分标准化分布（Q1 反变换回 0-6 的依据）")
ax.legend()
fig.tight_layout()
fig.savefig(FIG / "fig04_感官标准化分布.png")
plt.close(fig)

# ---- 控制台小结 ----
print(f"[形状] 1.csv {df1.shape} | 4.csv {df4.shape} | 6.csv {mat.shape} | 风格 {df1['tasting_category_fine'].nunique()} 类")
print(f"[缺失] 均值 {num1[comp1].isna().mean().mean()*100:.2f}% | 最重 {miss.index[0]} {miss.iloc[0]:.1f}%")
print(f"[负值列] {(num1[comp1].min() < 0).sum()} / {len(comp1)}")
print("产出：figures 4 张 + tables 4 份")
