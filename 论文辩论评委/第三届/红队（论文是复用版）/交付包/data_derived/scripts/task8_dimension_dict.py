# -*- coding: utf-8 -*-
"""任务#8：量纲字典正式回写。

证据层级：
  A) 校准集对账（最强）：1.csv 列 x 与 Calibrated 列 y（250 行按 beer 对齐），
     若 max|10^x − y| ≈ 0 → log10(原始量纲)；若 max|x − y| ≈ 0 → raw 一致。
  B) 检出限指纹：min(x) == −1.824（=log10(0.015)）或以 −1.8x 级负值为左端点 → log10 浓度列。
  C) 结构启发式：含负值/范围跨数量级呈 log 形 → log10；min≥0 且量级呈原始浓度 → 原始浓度。
分类：log10浓度 / 原始浓度 / 理化log10 / 派生汇总 / 标识符。
"""
import numpy as np
import pandas as pd

ATT = r"C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
OUT = r"C:\Users\21732\Desktop\mathorcup正赛\A题\流水线\data_derived"

d1 = pd.read_csv(ATT + r"\1.csv")
cal = pd.read_excel(ATT + r"\8.xlsx", sheet_name="Calibrated chemical dataset")
a = d1.sort_values("beer").reset_index(drop=True)
b = cal.sort_values("beer").reset_index(drop=True)
assert (a["beer"].values == b["beer"].values).all()

ID_COLS = ["beer", "beer_id", "tasting_category_fine"]
FEATS = [c for c in d1.columns if c not in ID_COLS]
assert len(FEATS) == 231

# --- A) 校准集对账 ---
cal_num = [c for c in b.columns if c not in ID_COLS]
shared = [c for c in cal_num if c in FEATS]
print(f"Calibrated 数值列 {len(cal_num)}，与 1.csv 特征列共享 {len(shared)}")
recon = {}
for c in shared:
    x, y = a[c], b[c]
    ok = x.notna() & y.notna()
    n = int(ok.sum())
    d_log = float((10 ** x[ok] - y[ok]).abs().max()) if n else np.nan
    d_raw = float((x[ok] - y[ok]).abs().max()) if n else np.nan
    if n == 0:
        recon[c] = ("无共同观测", np.nan, np.nan, 0)
    elif d_log < 0.06 and d_log <= d_raw:
        recon[c] = ("log10", d_log, d_raw, n)
    elif d_raw < 0.06:
        recon[c] = ("raw", d_log, d_raw, n)
    else:
        recon[c] = ("不一致", d_log, d_raw, n)
rec = pd.Series({c: recon[c][0] for c in shared})
print(rec.value_counts().to_string())
odd = rec[rec == "不一致"]
print("\n不一致/待检列：")
for c in odd.index:
    print("  %s: d_log=%.4f d_raw=%.4f n=%d" % (c, recon[c][1], recon[c][2], recon[c][3]))
print("\nlog10 判定但偏差>0.001（微出入落档）：")
for c in shared:
    if recon[c][0] == "log10" and recon[c][1] > 0.001:
        print("  %s: d_log=%.4f d_raw=%.4f n=%d" % (c, recon[c][1], recon[c][2], recon[c][3]))
print("\nraw 判定但偏差>0.02：")
for c in shared:
    if recon[c][0] == "raw" and recon[c][2] > 0.02:
        print("  %s: d_raw=%.4f n=%d" % (c, recon[c][2], recon[c][3]))
print("\n无共同观测列：", [c for c in shared if recon[c][0] == "无共同观测"])
print("Calibrated 独有列（不在1.csv）：", [c for c in cal_num if c not in FEATS])
np.save(OUT + r"\scripts\_recon.npy", recon, allow_pickle=True)
rec.to_csv(OUT + r"\scripts\_recon_series.csv", encoding="utf-8-sig")
