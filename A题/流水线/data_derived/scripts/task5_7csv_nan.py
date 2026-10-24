# -*- coding: utf-8 -*-
"""任务#5：7.csv 750 NaN 定位与机制判定（附带 1.csv 73 NaN 联动定位，供 M6 政策完整性）。"""
import numpy as np
import pandas as pd

ATT = r"C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
OUT = r"C:\Users\21732\Desktop\mathorcup正赛\A题\流水线\data_derived"

d7 = pd.read_csv(ATT + r"\7.csv")
nan_cols = d7.columns[d7.isna().any()].tolist()
print("=== 7.csv NaN 定位 ===")
print("总 NaN:", int(d7.isna().sum().sum()), "| NaN 列:", nan_cols)
for c in nan_cols:
    print(f"  {c}: {d7[c].isna().sum()}/250 全空 -> 观测率 {d7[c].notna().mean():.1%}")

# 风格 × 缺失交叉
cross = d7.assign(n_missing=d7[nan_cols].isna().sum(axis=1)).groupby("tasting_category_fine")["n_missing"].agg(["count", "mean", "min", "max"])
print("\n按风格缺失分布（每行应缺 3）：")
print(cross.to_string())

# 同名描述符其他模态
for c in nan_cols:
    attr = c.split("_", 1)[1]
    for p in ("aroma", "taste", "palate"):
        cc = f"{p}_{attr}"
        if cc in d7.columns:
            print(f"  {cc:24s} 观测 {d7[cc].notna().sum()}/250")

# 模态计数
desc = [c for c in d7.columns if "_" in c and c not in ("beer", "beer_id")]
mods = {}
for c in desc:
    mods.setdefault(c.split("_")[0], 0)
    mods[c.split("_")[0]] += 1
print("\n模态前缀计数:", mods)
n_obs = {p: sum(d7[f"{p}_{a}"].notna().sum() for a in [c.split('_',1)[1] for c in desc if c.startswith(p)]) for p in mods}
print("palate 模态总观测单元格 vs aroma/taste:")
for p in ("aroma", "taste", "palate"):
    cols = [c for c in desc if c.startswith(p)]
    tot = d7[cols].notna().sum().sum()
    print(f"  {p}: {len(cols)} 列, 观测单元格 {tot}/{len(cols)*250}")

# --- 1.csv 73 NaN 联动定位 ---
d1 = pd.read_csv(ATT + r"\1.csv")
nn = d1.isna().sum()
nn = nn[nn > 0]
print("\n=== 1.csv NaN 定位（73 个）===")
print(nn.to_string())
# 与 LOD 的关系：看这些列是否有 log 对应列
print("\n这些列的取值范围：")
for c in nn.index:
    s = d1[c]
    print(f"  {c}: min={s.min():.4f} max={s.max():.4f} NaN={s.isna().sum()}")

# 7.csv 值域速览（描述符评分口径）
desc_cols = [c for c in d7.columns if c not in ("beer", "beer_id", "tasting_category_fine")]
obs = d7[desc_cols].stack()
print("\n7.csv 描述符取值：min=%.3f max=%.3f 唯一值数=%d" % (obs.min(), obs.max(), obs.nunique()))
print("唯一值样本:", sorted(obs.unique())[:12], "...")

# 缺失机制补充检验：3 个全空列无任何单元格观测，Little MCAR 检验不适用（整列缺失），如实记录
d7.to_pickle(OUT + r"\scripts\_d7_tmp.pkl")
