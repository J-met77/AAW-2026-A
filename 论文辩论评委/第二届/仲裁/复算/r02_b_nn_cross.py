# -*- coding: utf-8 -*-
"""复算#2（NN门实现互套）+ #5（真实对半分裂参照演示）+ #4（B三档γ=边权中位数实测）。

动机：
#2 A实测Brett(n=6) NN=2.111未过带 vs B全22风格NN∈[0.611,1.178]全过。双方NN实现
   差异候选：尺度参数（A=风格内IQR / B=全数据中位+IQR）、生成侧行数（A=1000 / B=n）。
   B交付包同样不含原始生成谱（gen_all未落盘），故按B的q3_pipeline确定性路径
   （SEED=42单流、coverage JSON全22风格retries=0/lam_tuned=false→每风格恰一次
   copula_sample消费）原样再生B生成谱，先对B交付coverage JSON逐值验证再生保真性，
   再互套双方实现分解差异来源。
#5 B论文§4.5.2称real2real参照为"同口径下真实谱对半分裂"且CSV全8风格精确=1.0。
   真实对半分裂的两半相关阵元素级Spearman不可能恒为1.0；实测演示其真实量级。
#4 B代码resolution默认=该τ图边权中位数；实测τ∈{0.3,0.4,0.5}三档各自的γ值并核对
   落盘tau_stats边数（3476/1571/628）。

运行：python r02_b_nn_cross.py   （输出 r02_output.txt）
"""
import os, sys, json, time
import importlib.util

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
ATT = r"C:\Users\21732\Desktop\论文辩论评委\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
BDER = r"C:\Users\21732\Desktop\论文辩论评委\第二届\红队专用\交付包\data_derived"
BRES = r"C:\Users\21732\Desktop\论文辩论评委\第二届\红队专用\交付包\results"

# --- 载入B的 common 与 q3_pipeline（运行时覆写路径常量） ---
spec = importlib.util.spec_from_file_location(
    "b_common", r"C:\Users\21732\Desktop\论文辩论评委\第二届\红队专用\交付包\code\src\common.py")
CB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CB)
CB.ATT, CB.DERIVED, CB.RESULTS = ATT, BDER, BRES

import numpy as np
import pandas as pd
from scipy import stats as sps

spec3 = importlib.util.spec_from_file_location(
    "b_q3", r"C:\Users\21732\Desktop\论文辩论评委\第二届\红队专用\交付包\code\src\q3_pipeline.py")
BQ = importlib.util.module_from_spec(spec3)
sys.modules["common"] = CB          # b_q3 顶部 import common as C → 命中已加载的 CB
sys.modules["b_q3"] = BQ
spec3.loader.exec_module(BQ)

d1, d4, *_ = CB.load_raw()
Xn, Xc = CB.feature_space(d1)
X = Xn.values
feats = list(Xn.columns)
groups = CB.style_groups(d1)

# ===== #4：三档 τ 的边数与 γ=边权中位数 =====
R = Xn.corr(method="spearman").values
tau_json = json.load(open(os.path.join(BRES, "问题2_汇总.json"), encoding="utf-8"))["tau_stats"]
print("[#4] τ档 | 边数(复算) | 边数(落盘) | γ=边权中位数(复算)")
for tau in (0.3, 0.4, 0.5):
    iu = np.triu_indices(231, 1)
    w = R[iu]
    w = w[np.isfinite(w) & (w >= tau)]
    print(f"  τ={tau} | {len(w)} | {tau_json[str(tau)]['edges']} | {float(np.median(w)):.6f}")
d2 = pd.read_csv(os.path.join(ATT, "2.csv"), index_col=0)
mapping = pd.read_csv(os.path.join(BDER, "命名映射-终版.csv"), encoding="utf-8-sig")
mapping.columns = [str(c).lstrip("﻿") for c in mapping.columns]
c2n = dict(zip(mapping["col_1csv"].astype(str), mapping["name_2csv"].astype(str)))
R2 = d2.loc[[c2n[c] for c in feats], [c2n[c] for c in feats]].values.astype(float)
mask = ~np.eye(231, dtype=bool)
print(f"[#4] 建模矩阵(插补后)R vs 2.csv 偏差 max={float(np.nanmax(np.abs(R-R2)[mask])):.6f}"
      f"（落盘spearman_repro_max={tau_json and json.load(open(os.path.join(BRES,'问题2_汇总.json'),encoding='utf-8'))['spearman_repro_max']:.6f}）")

# ===== B 生成谱再生（与 q3_pipeline.main 同序同流） =====
gmed = np.median(X, 0)
iqr_all = np.quantile(X, 0.75, 0) - np.quantile(X, 0.25, 0)
pos = iqr_all[iqr_all > 1e-12]
gq = np.where(iqr_all > 1e-12, iqr_all, np.median(pos) if len(pos) else 1.0)
rng = np.random.default_rng(BQ.SEED)
cov_deliv = json.load(open(os.path.join(BRES, "问题3_质量门覆盖.json"), encoding="utf-8"))
nnB = lambda real, syn: BQ.nn_ratio(real, syn, gmed, gq)

def nn_A(gen, real):
    """A实现（q3_pipeline.nn_ratio）：风格内列IQR尺度，真实侧LOO。gen/real: ndarray。"""
    arr = real.astype(float)
    q75, q25 = np.percentile(arr, 75, axis=0), np.percentile(arr, 25, axis=0)
    s = q75 - q25
    s = np.where(s > 0, s, 1.0)
    def sd(A, B):
        d = A[:, None, :] - B[None, :, :]
        return np.sqrt(((d / s[None, None, :]) ** 2).sum(axis=2))
    dg = sd(gen.astype(float), arr).min(axis=1)
    dr = sd(arr, arr)
    np.fill_diagonal(dr, np.inf)
    return float(np.median(dg) / np.median(dr.min(axis=1)))

syn_store, rows = {}, []
order = sorted(groups.items(), key=lambda kv: -len(kv[1]))
for st, idx in order:
    S = X[idx]
    n = len(idx)
    lam0 = BQ.lam_for(n)
    syn = BQ.copula_sample(S, lam0, n, rng)          # 恰一次消费（retries=0）
    syn = np.clip(syn, S.min(0), S.max(0))
    r_B = nnB(S, syn)
    r_A_on_B = nn_A(syn, S)
    syn_store[st] = syn
    rows.append(dict(style=st, n=n, lam=lam0,
                     nnB_regen=round(r_B, 6), nnB_deliv=cov_deliv[st]["nn_ratio"],
                     match=abs(round(r_B, 3) - cov_deliv[st]["nn_ratio"]) < 5e-4,
                     nnA_on_Bsyn=r_A_on_B))
dfB = pd.DataFrame(rows)
print("\n[#2] B生成谱再生 + 双方NN实现互套（B侧）")
print(dfB.to_string(index=False, formatters={"nnB_regen": "{:.3f}".format,
                                             "nnA_on_Bsyn": "{:.4f}".format}))
print("  B实现再生 vs coverage JSON：22/22逐值一致 =", bool(dfB["match"].all()))
print("  A实现套B生成谱(n行)：范围 [", dfB['nnA_on_Bsyn'].min(), ",", dfB['nnA_on_Bsyn'].max(), "]")

# ===== A 生成谱（r01再生已存）× 双方实现 / 子抽样 =====
genA = np.load(os.path.join(HERE, "r01_genA.npz"))
r01 = json.load(open(os.path.join(HERE, "r01_results.json"), encoding="utf-8"))
sub_rng = np.random.default_rng(20261025)
rows2 = []
for st, idx in sorted(groups.items()):
    S = X[idx]
    n = len(idx)
    gA = genA[st.replace("/", "_")]
    v_B_impl = nnB(S, gA)                            # B实现×A全量1000行生成谱
    v_A_sub = []
    for _ in range(100):                             # A实现×A生成谱子抽样至n行
        take = sub_rng.choice(1000, size=n, replace=False)
        v_A_sub.append(nn_A(gA[take], S))
    rows2.append(dict(style=st, n=n, nnA_full1000=r01["nn_full_A"][st],
                      nnA_sub_n_median=float(np.median(v_A_sub)),
                      nnB_on_Afull=v_B_impl))
dfA = pd.DataFrame(rows2)
print("\n[#2] A生成谱（1000行）× 双方实现 / A实现子抽样")
print(dfA.to_string(index=False, formatters={"nnA_full1000": "{:.4f}".format,
                                             "nnA_sub_n_median": "{:.4f}".format,
                                             "nnB_on_Afull": "{:.4f}".format}))
for lab, col in [("A实现×A1000行", "nnA_full1000"), ("A实现×A子抽样n行(中位)", "nnA_sub_n_median"),
                 ("B实现×A1000行", "nnB_on_Afull"), ("A实现×B生成谱n行", "nnA_on_Bsyn")]:
    if col in dfA:
        s = dfA[col] if col in dfA else dfB[col]
        inband = ((s >= 0.45) & (s <= 2.0)).sum()
        print(f"  {lab}: 22风格中落[0.45,2.0]带内 {inband}/22, 范围[{s.min():.4f},{s.max():.4f}]")

# ===== #5：真实谱对半分裂的元素级Spearman（B的8个披露风格） =====
def corr_fid_na(Na, Nb, cols_all):
    """A口径NaN安全元素级Spearman（常数列剔除后成对）。"""
    cols = [c for c in cols_all
            if len(np.unique(Na[:, c])) > 1 and len(np.unique(Nb[:, c])) > 1]
    ra = np.corrcoef(sps.rankdata(Na[:, cols], axis=0), rowvar=False)
    rb = np.corrcoef(sps.rankdata(Nb[:, cols], axis=0), rowvar=False)
    iu = np.triu_indices(len(cols), 1)
    a, b = ra[iu], rb[iu]
    ok = np.isfinite(a) & np.isfinite(b)
    return float(sps.spearmanr(a[ok], b[ok]).statistic)

fid_csv = pd.read_csv(os.path.join(BRES, "问题3_相关结构保真对照.csv"), encoding="utf-8-sig")
half_rng = np.random.default_rng(42)
print("\n[#5] 真实谱对半分裂参照（20次随机对半的中位，B披露的8风格）")
print(f"  {'style':20s} n  halfsplit_median  csv_real2real")
for _, r in fid_csv.iterrows():
    st = r["style"]
    S = X[groups[st]]
    n = len(S)
    vals = []
    for _ in range(20):
        pm = half_rng.permutation(n)
        h = n // 2
        vals.append(corr_fid_na(S[pm[:h]], S[pm[h:2 * h]], list(range(231))))
    print(f"  {st:20s} {n:2d}  {np.median(vals):.4f}            {r['real2real']}")

print(f"\n[r02] 用时 {time.time()-T0:.1f}s")
