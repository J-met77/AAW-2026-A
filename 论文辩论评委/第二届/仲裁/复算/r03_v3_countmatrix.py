# -*- coding: utf-8 -*-
"""复算#3（V3剔近恒定维）+ #8（逐维×逐级计数矩阵）+ #11数据核证（B交付等级恒定维）。

动机：
#3 A的V3=0.8251按50维全桥接、成对删除144对（3常数维传播）实现；B主张剔除
   近恒定维后才有可比口径。从A交付机读层（results/问题1_感官评分表.csv 250×51）
   重算：①逐值复现A的V3与144对剔除；②披露被删144对涉及维度与判据；
   ③按显式判据（主级占比阈值0.90/0.95/0.99及A表6五退化维名单）剔维后重算V3。
#8 从A交付机读层统计50维×7级（0–6）完整计数矩阵，核对论文总量行
   （3524/7102/940/286/148/17/483）与alcohol L3=114/L4=110、bitterness L3=134。
#11 核证B交付机读层的恒定维名单是否与B论文脚注（7维）及§4.3.3（4维）一致。

运行：python r03_v3_countmatrix.py   （输出 r03_output.txt）
"""
import json
import numpy as np
import pandas as pd
from scipy import stats as sps

HERE = r"C:\Users\21732\Desktop\论文辩论评委\第二届\仲裁\复算"
A_RES = r"C:\Users\21732\Desktop\论文辩论评委\第二届\蓝队专用\交付包\results"
A_DER = r"C:\Users\21732\Desktop\论文辩论评委\第二届\蓝队专用\交付包\data_derived"
B_RES = r"C:\Users\21732\Desktop\论文辩论评委\第二届\红队专用\交付包\results"
ATT = r"C:\Users\21732\Desktop\论文辩论评委\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"

grades = pd.read_csv(A_RES + r"\问题1_感官评分表.csv", encoding="utf-8-sig")
grades = grades.set_index("beer")
dims_all = list(grades.columns)
print("[r03] A机读层 shape:", grades.shape)

# ===== #8 计数矩阵 =====
counts = pd.DataFrame(0, index=dims_all, columns=[f"L{k}" for k in range(7)])
for d in dims_all:
    vc = grades[d].value_counts()
    for k, v in vc.items():
        counts.loc[d, f"L{int(k)}"] = int(v)
tot = counts.sum(axis=0)
print("\n[#8] 逐级总量（论文行: 3524/7102/940/286/148/17/483，和12500）:")
print("  复算:", "/".join(str(int(tot[f'L{k}'])) for k in range(7)), " 和=", int(tot.sum()))
for d in ["alcohol", "bitternes"]:
    print(f"  {d}: " + " ".join(f"L{k}={int(counts.loc[d, f'L{k}'])}" for k in range(7)))
mask34 = counts[["L3", "L4"]][counts[["L3", "L4"]] > 100].dropna(how="all")
print("  3/4级计数>100的格：")
for d, row in mask34.iterrows():
    print(f"    {d}: L3={int(counts.loc[d,'L3'])} L4={int(counts.loc[d,'L4'])}")
counts.to_csv(HERE + r"\r03_计数矩阵_A.csv", encoding="utf-8-sig")

# 主级占比（近恒定判据）
dom = (counts.max(axis=1) / 250.0).sort_values(ascending=False)
print("\n[#3] 主级占比≥0.90的维：")
for d, s in dom[dom >= 0.90].items():
    top_grade = counts.loc[d].idxmax()
    print(f"    {d}: {s:.4f}（主级{top_grade}，{int(counts.loc[d].max())}/250）")

# ===== #3 V3 复算 =====
b = pd.read_csv(A_DER + r"\感官标签桥接表.csv", encoding="utf-8-sig")
b5 = b[b["来源表"] == "5.csv"]
pairs = [(str(r["原始名称"]), str(r["桥接目标代码"])) for _, r in b5.iterrows()]
names = [n for n, d in pairs if d in grades.columns]
dims = [d for n, d in pairs if d in grades.columns]
d5 = pd.read_csv(ATT + r"\5.csv", encoding="utf-8", index_col=0)
corr_ours = grades[dims].corr(method="spearman").to_numpy()
corr_5 = d5.loc[names, names].to_numpy(dtype=float)
iu = np.triu_indices(len(dims), k=1)

def v3_on(keep_dims):
    idx = [dims.index(d) for d in keep_dims]
    co = grades[keep_dims].corr(method="spearman").to_numpy()
    c5 = corr_5[np.ix_(idx, idx)]
    iu2 = np.triu_indices(len(keep_dims), 1)
    a, bb = co[iu2], c5[iu2]
    m = np.isfinite(a) & np.isfinite(bb)
    rho = float(sps.spearmanr(a[m], bb[m]).statistic)
    return rho, int(m.sum()), int(iu2[0].size - m.sum())

a, bb = corr_ours[iu], corr_5[iu]
m = np.isfinite(a) & np.isfinite(bb)
v3_A, n_keep, n_drop = v3_on(dims)
const_dims = [d for d in dims if grades[d].nunique() <= 1]
print(f"\n[#3] A口径复现：V3={v3_A:.16f}（落盘0.8251239838058709），保留对={n_keep}，剔除对={n_drop}")
print(f"    A交付等级常数维：{const_dims}")
dropped_dims = sorted({dims[i] for i, k in zip(iu[0], ~m) if k} | {dims[j] for j, k in zip(iu[1], ~m) if k})
print(f"    144对被删涉及维度：{dropped_dims}（判据：spearman对常数列为NaN→成对剔除，q1_pipeline.py L658-659）")

near90 = [d for d in dims if dom[d] >= 0.90]
near95 = [d for d in dims if dom[d] >= 0.95]
table6 = ["orange", "clove", "dms", "coriander", "A_hops_citrus"]
for lab, drop in [("主级占比≥0.90剔除→" + str(near90), near90),
                  ("主级占比≥0.95剔除→" + str(near95), near95),
                  ("A表6五退化维剔除→" + str(table6), table6),
                  ("A表6五退化维∪B脚注7维中A同名的(orange/clove/dms已在表6; A_malt_bread/A_esters_flower/diacetyl/X4vg)"
                   if False else "常数3维剔除(=A口径本身)", const_dims)]:
    keep = [d for d in dims if d not in drop]
    v, kp, dp = v3_on(keep)
    print(f"    {lab}: V3={v:.6f} 对数={kp} 维数={len(keep)}")

# ===== #11 数据核证：B交付等级恒定维 =====
gB = pd.read_csv(B_RES + r"\问题1_感官评分表.csv", encoding="utf-8-sig").set_index("beer")
constB = [d for d in gB.columns if gB[d].nunique() <= 1]
print(f"\n[#11] B交付机读层等级常数维（{len(constB)}个）: {constB}")
foot7 = ["A_malt_bread", "A_esters_flower", "X4vg", "diacetyl", "metallic", "orange", "clove"]
print("    B论文脚注7维名单:", foot7, " 与实测一致 =", sorted(constB) == sorted(foot7))
four = ["X4vg", "metallic", "orange", "clove"]
print("    B§4.3.3的4维在其中 =", all(d in constB for d in four),
      "；A侧orange/clove在A交付中恒0 =", bool((grades['orange'] == 0).all()), bool((grades['clove'] == 0).all()),
      "；A侧dms恒1 =", bool((grades['dms'] == 1).all()))
