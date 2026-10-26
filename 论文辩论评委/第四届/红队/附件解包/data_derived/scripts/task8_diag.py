# -*- coding: utf-8 -*-
"""任务#8 诊断：26 个『不一致』列的偏差结构（逐行定位：整体 vs 离群行）。"""
import numpy as np, pandas as pd

ATT = r"C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
d1 = pd.read_csv(ATT + r"\1.csv")
cal = pd.read_excel(ATT + r"\8.xlsx", sheet_name="Calibrated chemical dataset")
a = d1.sort_values("beer").reset_index(drop=True)
b = cal.sort_values("beer").reset_index(drop=True)
ID = ["beer", "beer_id", "tasting_category_fine"]
FEATS = [c for c in d1.columns if c not in ID]
shared = [c for c in b.columns if c not in ID and c in FEATS]

bad = ["DMS","isoamyl_alcohol","isopentyl_acetate","SO2.mg.L.","ammonia.mg.L.","betaglucan.mg.L.",
       "bitterness","unfermentables","X2.3.butanedione","X3.methylbutanal","ethyl.isobutyrate",
       "ethyl.butyrate","X2.methyltetrahydrofuran.3.one","X3Z.hexenol","n.hexanol","benzaldehyde",
       "X2.ethyl.3.methylpyrazine","hexyl.acetate","benzyl.alcohol","linalool","ethyl.nicotinate",
       "citronellol","geraniol","gamma.nonalactone","X.E..beta.damascenone","Z.nerolidol"]

for c in bad:
    x = pd.to_numeric(a[c], errors="coerce"); y = pd.to_numeric(b[c], errors="coerce")
    ok = x.notna() & y.notna()
    dl = (10**x[ok] - y[ok]).abs(); dr = (x[ok] - y[ok]).abs()
    n_big_log = int((dl > 0.06).sum()); n_big_raw = int((dr > 0.06).sum())
    # 排除最大 3 个偏差行后的最大偏差
    dl_sorted = dl.sort_values()
    dl_trim = dl_sorted.iloc[:-3].max() if len(dl_sorted) > 3 else 0
    y0 = int((y[ok] == 0).sum())
    print(f"{c:32s} n={ok.sum():3d} y=0行数={y0:3d} | log: 超0.06行={n_big_log:3d} 中位={dl.median():.4f} 去top3后max={dl_trim:.4f} | raw: 超0.06行={n_big_raw:3d} 中位={dr.median():.4f}")
