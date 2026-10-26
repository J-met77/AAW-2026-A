# -*- coding: utf-8 -*-
"""任务#8 终版：量纲字典-正式版.csv（234 列全覆盖）+ 阈值表 261/262 差核对。

证据层级：
  A) 校准集对账（70 共享列）：log10（含 LOD 零值行偏差）/ raw（含个别离群行）——逐列中位偏差与离群行数落档；
  B) 检出限指纹（未共享列）：min≈−1.824（=log10 0.015）→ log10 浓度；
  C) 结构启发式（未共享列）：全非负+大动态范围/大绝对值 → 原始浓度；派生汇总名单固定。
分类：log10浓度 / 原始浓度 / 理化log10 / 派生汇总 / 标识符。
"""
import numpy as np, pandas as pd

ATT = r"C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
OUT = r"C:\Users\21732\Desktop\mathorcup正赛\A题\流水线\data_derived"
ZEN = r"C:\Users\21732\Desktop\mathorcup正赛\A题\zenodo"

d1 = pd.read_csv(ATT + r"\1.csv")
cal = pd.read_excel(ATT + r"\8.xlsx", sheet_name="Calibrated chemical dataset")
a = d1.sort_values("beer").reset_index(drop=True)
b = cal.sort_values("beer").reset_index(drop=True)
ID = ["beer", "beer_id", "tasting_category_fine"]
FEATS = [c for c in d1.columns if c not in ID]
assert len(FEATS) == 231
shared = [c for c in b.columns if c not in ID and c in FEATS]

# ---- A) 共享列对账（终判：中位偏差 + 离群行数） ----
PHYS = {"pH", "bitterness", "ethanol..v.v.", "color.EBC.", "glycerol", "CO2.PSI."}
DERIVED = {"esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"}
recon_rows = {}
for c in shared:
    x = pd.to_numeric(a[c], errors="coerce"); y = pd.to_numeric(b[c], errors="coerce")
    ok = x.notna() & y.notna()
    dl = (10**x[ok] - y[ok]).abs(); dr = (x[ok] - y[ok]).abs()
    n_l, n_r = int((dl > 0.06).sum()), int((dr > 0.06).sum())
    ml, mr = float(dl.median()), float(dr.median())
    if ml <= 0.05 and n_r >= 0.9 * ok.sum():
        kind = "log10"
        ev = f"校准对账：10^x 与校准值中位偏差={ml:.4f}（≤0.05，log10 实锤），偏差>0.06 行数={n_l}（含 y=0 检出限行 {int((y[ok]==0).sum())}）"
    elif mr <= 0.001 and n_l >= 0.9 * ok.sum():
        kind = "raw"
        ev = f"校准对账：x 与校准值中位偏差={mr:.4f}，偏差>0.06 行数={n_r}（个别离群，落档）"
    else:
        kind = "混合/待检"
        ev = f"校准对账异常：log中位={ml:.4f}(行{n_l}) raw中位={mr:.4f}(行{n_r})，n={ok.sum()}"
    recon_rows[c] = (kind, ev, int(ok.sum()))

n_log = sum(1 for v in recon_rows.values() if v[0] == "log10")
n_raw = sum(1 for v in recon_rows.values() if v[0] == "raw")
n_mix = sum(1 for v in recon_rows.values() if v[0] == "混合/待检")
print(f"共享 {len(shared)} 列：log10={n_log} raw={n_raw} 混合={n_mix}")
for c, v in recon_rows.items():
    if v[0] == "混合/待检":
        print("  混合列:", c, v[1])

# ---- B/C) 未共享列 ----
unshared = [c for c in FEATS if c not in shared]
def classify_unshared(col):
    v = pd.to_numeric(d1[col], errors="coerce")
    mn, mx = float(v.min()), float(v.max())
    if -1.95 <= mn <= -1.70:  # 检出限指纹 −1.824
        return "log10浓度", f"检出限指纹 min={mn:.3f}(≈−1.824=log10 0.015)"
    if (v < 0).any():
        return "log10浓度", f"含负值 min={mn:.3f}（log 空间特征，无校准对账）"
    if mx >= 50:
        return "原始浓度", f"全非负且 max={mx:.1f}≥50（原始量级，无校准对账）"
    return "原始浓度", f"全非负 max={mx:.2f}（无校准对账，无检出限指纹——按原始浓度处理，M6 入模前 log10(c+ε) 对齐）"

rows = []
for c in d1.columns:
    if c in ID:
        rows.append(dict(列名=c, 是否特征列="否", 量纲类别="标识符/风格标签", 原始单位="—",
                         换算规则="—", 证据来源="结构（元数据列）", 使用规约="禁入特征矩阵；风格标签仅用于分组",
                         对账明细="—"))
        continue
    if c in shared:
        kind, ev, n_ok = recon_rows[c]
        if c in DERIVED:
            cat = "派生汇总"
        elif c in PHYS:
            cat = "理化log10" if kind == "log10" else "理化（raw）"
        else:
            cat = "log10浓度" if kind == "log10" else "原始浓度"
        unit = ("g/L" if c == "acetic_acid.g.L." else "mg/L" if c.endswith(".mg.L.")
                else "% vol" if c == "ethanol..v.v." else "EBC" if c == "color.EBC."
                else "IBU" if c == "bitterness" else "—" if cat == "派生汇总" else "未标注（论文主口径 μg/L，OAV 用时以 8.xlsx 阈值单位匹配）")
        conv = "浓度=10^x" if kind == "log10" else ("—（汇总量，不参与 OAV）" if cat == "派生汇总" else "浓度=x（已是原始量纲）")
        rows.append(dict(列名=c, 是否特征列="是", 量纲类别=cat, 原始单位=unit, 换算规则=conv,
                         证据来源="校准集对账（最强）", 使用规约=f"OAV 浓度源（log 列 10^x 优先）；n对账={n_ok}", 对账明细=ev))
    else:
        cat, ev = classify_unshared(c)
        if c in DERIVED:
            cat, ev = "派生汇总", "列名即证据（_sum 后缀汇总列）"
        conv = "浓度=10^x" if cat == "log10浓度" else ("—（汇总量）" if cat == "派生汇总" else "浓度=x；入模前 log10(c+ε)（M4-S1）")
        rows.append(dict(列名=c, 是否特征列="是", 量纲类别=cat, 原始单位="未标注", 换算规则=conv,
                         证据来源="结构启发式（无校准对账）", 使用规约="附录披露启发式判定依据", 对账明细=ev))
dd = pd.DataFrame(rows)
dd.to_csv(OUT + r"\量纲字典-正式版.csv", index=False, encoding="utf-8-sig")
print("\n量纲字典-正式版.csv 已生成：", dd.shape)
print(dd["量纲类别"].value_counts().to_string())
dd[dd["量纲类别"].isin(["混合/待检"])].to_csv(OUT + r"\量纲字典-待检列.csv", index=False, encoding="utf-8-sig")

# ---- 8.xlsx 阈值表 261/262 行差核对（M2 §二遗留） ----
t8 = pd.read_excel(ATT + r"\8.xlsx", sheet_name="Sensory thresholds")
try:
    tz = pd.read_excel(ZEN + r"\supplemental.xlsx", sheet_name="Sensory thresholds")
    print(f"\n阈值表行数：8.xlsx={len(t8)}  zenodo={len(tz)}")
    k8, kz = set(t8.iloc[:, 0].astype(str)), set(tz.iloc[:, 0].astype(str))
    print("仅 8.xlsx 有：", sorted(k8 - kz)[:10])
    print("仅 zenodo 有：", sorted(kz - k8)[:10])
    common = list(k8 & kz)
    d_cnt = 0
    for k in common:
        r8 = t8[t8.iloc[:, 0].astype(str) == k].iloc[0]
        rz = tz[tz.iloc[:, 0].astype(str) == k].iloc[0]
        for j in range(1, min(len(r8), len(rz))):
            v8, vz = r8.iloc[j], rz.iloc[j]
            if (pd.isna(v8) and pd.isna(vz)) or (v8 == vz):
                continue
            try:
                if abs(float(v8) - float(vz)) < 1e-9:
                    continue
            except (TypeError, ValueError):
                pass
            d_cnt += 1
            if d_cnt <= 8:
                print(f"  值差 {k}[{t8.columns[j]}]: 8.xlsx={v8!r} vs zenodo={vz!r}")
    print("共同行数值差总数：", d_cnt)
except Exception as e:
    print("zenodo supplemental 读取失败：", e)
