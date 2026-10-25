# -*- coding: utf-8 -*-
"""任务#3 收尾：产出 命名映射-终版.csv（231 条）+ fuzzy 次优候选差距（排他性证据）。"""
import numpy as np
import pandas as pd

ATT = r"C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
OUT = r"C:\Users\21732\Desktop\mathorcup正赛\A题\流水线\data_derived"

d1 = pd.read_csv(ATT + r"\1.csv")
d2 = pd.read_csv(ATT + r"\2.csv", index_col=0)
m = pd.read_csv(r"C:\Users\21732\Desktop\mathorcup正赛\A题\命名映射-2csv到1csv-初版.csv")
dev = pd.read_csv(OUT + r"\映射复核_逐行偏差.csv")

NUM1 = [c for c in d1.columns if c not in ("beer", "beer_id", "tasting_category_fine")]
d1n = d1.sort_values("beer").reset_index(drop=True)[NUM1]
cols_mapped = m.set_index("name_2csv").loc[d2.index, "col_1csv"].values

# fuzzy 条目：全列扫描 top-2（映射列 vs 次优列的偏差差距）
fuzzy_names = m.loc[m["match_type"] == "fuzzy_待复核", "name_2csv"].tolist()
runner = {}
for name in fuzzy_names:
    target = d2.loc[name].values
    scored = []
    for cand in NUM1:
        r = d1n[cols_mapped].corrwith(d1n[cand], method="spearman").values
        scored.append((np.abs(r - target).max(), cand))
    scored.sort()
    runner[name] = (scored[0][1], scored[0][0], scored[1][1], scored[1][0])

rows = []
for _, r0 in m.iterrows():
    name, col, mt = r0["name_2csv"], r0["col_1csv"], r0["match_type"]
    d_ = dev.loc[dev["name_2csv"] == name].iloc[0]
    if mt == "fuzzy_待复核":
        best_col, best_dev, second_col, second_dev = runner[name]
        assert best_col == col
        conclusion = "确认（全列扫描 argmin=映射列，排他）"
        note = (
            f"重算行max|Δρ|={d_['max_abs_dev']:.2e}；231列全扫描最优=本列"
            f"(dev={best_dev:.2e})，次优列={second_col}(dev={second_dev:.3f})，差距≈{second_dev:.0f}倍"
        )
        mt_final = "fuzzy→已确认"
    else:
        conclusion = "确认（重算偏差≈0）"
        note = f"重算行max|Δρ|={d_['max_abs_dev']:.2e}；对角自相关偏差={d_['diag_dev']:.2e}"
        mt_final = mt
    rows.append(
        dict(
            name_2csv=name,
            col_1csv=col,
            match_type=mt,
            match_type_终版=mt_final,
            复核结论=conclusion,
            证据=note,
            复核方法="1.csv给定值重算Spearman vs 2.csv行（250样本）",
        )
    )
final = pd.DataFrame(rows)
assert len(final) == 231
final.to_csv(OUT + r"\命名映射-终版.csv", index=False, encoding="utf-8-sig")
print("终版 231 条已写出")
print(final["match_type_终版"].value_counts().to_string())
print()
print("fuzzy 排他性证据（最优 vs 次优）：")
for name in fuzzy_names:
    b = runner[name]
    print(f"  {name:34s} -> {b[0]:36s} dev={b[1]:.1e} | 次优 {b[2]:36s} dev={b[3]:.3f}")
