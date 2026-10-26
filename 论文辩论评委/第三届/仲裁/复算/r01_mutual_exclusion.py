# -*- coding: utf-8 -*-
"""#2a 复算：B 保真对照两侧同互斥化。

动机：争议#2a（预授权）——B 交付保真表 copula 列系"拟合内"（copula 以该风格全部 n 行
估参→生成 n 行→与同批 n 行相关阵对比），而 real_halfsplit 参照系互斥对半子样，两侧
不对称。本脚本把生成侧同互斥化：每风格 20 次对半分裂（与交付参照同种子 2026，配对），
生成侧以 A 半训练（λ=交付表 lam_used，同 generate_style_tuned 门控）、生成 |B| 行、
与 B 半相关阵对比。输出：互斥化 copula 值 vs 同分裂对半参照，8 风格是否仍 8/8。

步骤：
1) 以交付包 code/src/{common,q3_pipeline} 装载 B 代码（common.ROOT 指向原工作树，附件
   数据在原位），按 sorted(-n) 顺序对 22 风格重放 generate_style_tuned（rng=42）；
2) A1 指纹：8 风格 NN 比 round3 与交付 问题3_质量门覆盖.json 逐一相等（再生保真性）；
3) 指标实现自证：用 numpy/scipy 版 spmat/elem_spear 复算交付表 copula 列与
   real_halfsplit 列（种子 2026、20 次中位），对交付 CSV 逐风格对账（证明指标层等价）；
4) 互斥化实验：每风格 rng=default_rng(2026) 产 20 个相同 perm；对每分裂
   cop_mut = elem_spear(spmat(B), spmat(gen(A,|B|)))，ref = elem_spear(spmat(A), spmat(B))；
   报告中位对比与逐分裂胜率。
"""
import json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

T0 = time.time()
PKG = Path(r"C:\Users\21732\Desktop\论文辩论评委\第三届\红队（论文是复用版）\交付包")
sys.path.insert(0, str(PKG / "code" / "src"))
import common as C
import q3_pipeline as Q3

# ---- 1) 再生生成谱（22 风格同序消耗 rng=42） ----
Xn, _ = C.feature_space()
X = Xn.values
d1, *_ = C.load_raw()
groups = C.style_groups(d1)
gmed = np.median(X, 0)
iqr = np.quantile(X, 0.75, 0) - np.quantile(X, 0.25, 0)
pos = iqr[iqr > 1e-12]
gq = np.where(iqr > 1e-12, iqr, np.median(pos) if len(pos) else 1.0)
rng = np.random.default_rng(Q3.SEED)
gen = {}
for st, idx in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    S = X[idx]
    n = len(idx)
    syn, r_nn, lam, _att, _tuned = Q3.generate_style_tuned(S, Q3.lam_for(n), n, rng, gmed, gq)
    if n >= 12:
        gen[st] = dict(S=S, n=n, syn=syn, nn=r_nn, lam=lam)

gate = json.loads((PKG / "results" / "问题3_质量门覆盖.json").read_text(encoding="utf-8"))
bad = [f"{st}: {round(g['nn'],3)} vs {gate[st]['nn_ratio']}" for st, g in gen.items()
       if round(g["nn"], 3) != float(gate[st]["nn_ratio"])]
print("[A1 NN指纹]", "PASS 8/8" if not bad else "FAIL: " + ";".join(bad))

# ---- 指标层（numpy/scipy 版） ----
def spmat(M):
    return stats.spearmanr(M, axis=0).statistic

def elem_spear(A, B):
    iu = np.triu_indices(A.shape[0], 1)
    a, b = A[iu], B[iu]
    ok = np.isfinite(a) & np.isfinite(b)
    return stats.spearmanr(a[ok], b[ok]).statistic

# ---- 3) 指标自证：复算交付 copula 与 real_halfsplit ----
deliv = pd.read_csv(PKG / "results" / "问题3_相关结构保真对照.csv", encoding="utf-8-sig")
print("\n[指标自证] style: my_copula vs deliv | my_halfsplit vs deliv")
for r in deliv.itertuples():
    g = gen[r.style]
    cop = elem_spear(spmat(g["S"]), spmat(g["syn"]))
    rr = np.random.default_rng(2026)
    hv = []
    S_rows = g["S"]
    for _ in range(20):
        perm = rr.permutation(g["n"])
        A, B = S_rows[perm[: g["n"] // 2]], S_rows[perm[g["n"] // 2:]]
        hv.append(elem_spear(spmat(A), spmat(B)))
    print(f"  {r.style:14s} {cop:7.3f} vs {r.copula:6.3f} | {np.median(hv):7.3f} vs {r.real_halfsplit:6.3f}")

# ---- 4) 互斥化实验 ----
rng_gen = np.random.default_rng(20261025)  # 生成流独立固定种子
rows = []
print("\n[互斥化] style n | cop_mut(中位) ref(中位) | mut>ref 分裂数/20 | 交付copula 交付ref")
for r in deliv.itertuples():
    g = gen[r.style]
    S, n = g["S"], g["n"]
    rr = np.random.default_rng(2026)  # 与交付参照同种子 → 相同分裂
    cops, refs = [], []
    for _ in range(20):
        perm = rr.permutation(n)
        A, B = S[perm[: n // 2]], S[perm[n // 2:]]
        syn, _nn, _lam, _att, _tu = Q3.generate_style_tuned(
            A, r.lam_used, len(B), rng_gen, gmed, gq)
        cops.append(elem_spear(spmat(B), spmat(syn)))
        refs.append(elem_spear(spmat(A), spmat(B)))
    win = sum(c > f for c, f in zip(cops, refs))
    rows.append(dict(style=r.style, n=n,
                     cop_mutual_med=round(float(np.median(cops)), 3),
                     halfsplit_med=round(float(np.median(refs)), 3),
                     cop_mut_delivered=r.copula, halfsplit_delivered=r.real_halfsplit,
                     wins_of_20=win,
                     med_gt=bool(np.median(cops) > np.median(refs))))
    print(f"  {r.style:14s} n={n:2d} | {np.median(cops):7.3f} vs {np.median(refs):7.3f} "
          f"| {win}/20 | 交付 {r.copula:.3f} vs {r.real_halfsplit:.3f}")

df = pd.DataFrame(rows)
k_med = int(df.med_gt.sum())
k_split = int((df.wins_of_20 > 10).sum())
print(f"\n[结论] 互斥化后 copula(中位) > 同分裂对半参照 的风格数: {k_med}/8（逐分裂多数胜 {k_split}/8）")
print(f"[耗时] {time.time()-T0:.1f}s")
out = Path(r"C:\Users\21732\Desktop\论文辩论评委\第三届\仲裁\复算\r01_互斥化结果.csv")
df.to_csv(out, index=False, encoding="utf-8-sig")
print("written:", out)
