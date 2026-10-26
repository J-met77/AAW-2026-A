# -*- coding: utf-8 -*-
"""任务#3：2.csv→1.csv 命名映射 Spearman 偏差自动验证器（全 231 条复核）

原理：2.csv 单元格 (i,j) = Spearman(1.csv[c_i], 1.csv[c_j])（阶段0.5 已实锤，重算偏差 0.0000）。
若行 i 映射到的 1.csv 列 c_i 正确，则用 1.csv 重算的行 i 与 2.csv 行 i 逐格偏差≈0；
错配化合物会大幅偏离。对 fuzzy 条目另做「全列扫描」：在 1.csv 全部数值列中找与 2.csv
该行最吻合的列（argmin 最大偏差），若 argmin == 映射列，则映射获得排他性证据。

输出：
  data_derived/命名映射-终版.csv           （231 条 + 复核结论 + 证据相关值）
  data_derived/映射复核_逐行偏差.csv        （每行 max/mean abs deviation，含全 231 条）
  data_derived/映射复核_fuzzy全列扫描.csv   （10 条 fuzzy 的全列扫描 top 候选）
"""
import numpy as np
import pandas as pd

ATT = r"C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
OUT = r"C:\Users\21732\Desktop\mathorcup正赛\A题\流水线\data_derived"

d1 = pd.read_csv(ATT + r"\1.csv")
d2 = pd.read_csv(ATT + r"\2.csv", index_col=0)
m = pd.read_csv(r"C:\Users\21732\Desktop\mathorcup正赛\A题\命名映射-2csv到1csv-初版.csv")

NUM1 = [c for c in d1.columns if c not in ("beer", "beer_id", "tasting_category_fine")]
# 1.csv = 234 列：beer + beer_id + tasting_category_fine(str) + 231 特征列（与 2.csv 231 行一一对应）
# 阶段0 报告口径"233 数值列"= 231 特征列 + beer + beer_id（pandas 3.x 下 tasting_category_fine 为 str 不计入）
assert len(NUM1) == 231, len(NUM1)

# 1.csv 行序对齐检查（2.csv 在 250 样本上计算，行序即 beer 序）
d1s = d1.sort_values("beer").reset_index(drop=True)
d1n = d1s[NUM1]

# 231 映射列 Spearman 矩阵（按 2.csv 索引顺序重排）
cols_mapped = m.set_index("name_2csv").loc[d2.index, "col_1csv"]
assert cols_mapped.notna().all()
sub = d1n[cols_mapped.values]
R = sub.corr(method="spearman").values  # 列顺序 = d2.index 顺序
D = np.abs(R - d2.values)

rows = []
for k, name in enumerate(d2.index):
    col = cols_mapped.iloc[k]
    rows.append(
        dict(
            name_2csv=name,
            col_1csv=col,
            match_type=m.loc[m["name_2csv"] == name, "match_type"].iloc[0],
            max_abs_dev=D[k].max(),
            mean_abs_dev=D[k].mean(),
            diag_dev=abs(R[k, k] - d2.values[k, k]),
        )
    )
dev = pd.DataFrame(rows)
dev.to_csv(OUT + r"\映射复核_逐行偏差.csv", index=False, encoding="utf-8-sig")

print("=== 全 231 条复核（对角=自相关应为 1）===")
print("diag_dev: max=%.6f" % dev["diag_dev"].max())
print("mean_abs_dev: median=%.6f max=%.6f" % (dev["mean_abs_dev"].median(), dev["mean_abs_dev"].max()))
print("max_abs_dev: median=%.6f max=%.6f" % (dev["max_abs_dev"].median(), dev["max_abs_dev"].max()))
print("\n偏离去对角纳行（max_abs_dev > 0.005）：")
bad = dev[dev["max_abs_dev"] > 0.005].sort_values("max_abs_dev", ascending=False)
print(bad.to_string() if len(bad) else "（无——231 条全部通过）")

# fuzzy 全列扫描：对每条 fuzzy 行，在 1.csv 全部 233 数值列中找最吻合列
fuzzy_names = m.loc[m["match_type"] == "fuzzy_待复核", "name_2csv"].tolist()
scan_rows = []
for name in fuzzy_names:
    target = d2.loc[name].values  # 该行 231 个 Spearman 值（对 231 映射列）
    mapped_cols = cols_mapped.values
    best_col, best_dev = None, np.inf
    for cand in NUM1:  # 233 列候选
        r = d1n[mapped_cols].corrwith(d1n[cand], method="spearman").values
        dv = np.abs(r - target).max()
        if dv < best_dev:
            best_dev, best_col = dv, cand
    # 映射列自身的偏差，供对照
    own = dev.loc[dev["name_2csv"] == name, "max_abs_dev"].iloc[0]
    scan_rows.append(
        dict(
            name_2csv=name,
            mapped_col=m.loc[m["name_2csv"] == name, "col_1csv"].iloc[0],
            own_max_dev=own,
            best_candidate=best_col,
            best_max_dev=best_dev,
            argmin_is_mapped=(best_col == m.loc[m["name_2csv"] == name, "col_1csv"].iloc[0]),
        )
    )
scan = pd.DataFrame(scan_rows)
scan.to_csv(OUT + r"\映射复核_fuzzy全列扫描.csv", index=False, encoding="utf-8-sig")
print("\n=== fuzzy 10 条全列扫描（233 列候选）===")
print(scan.to_string())
