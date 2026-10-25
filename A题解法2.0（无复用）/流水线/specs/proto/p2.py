# -*- coding: utf-8 -*-
"""
D6 原型 P2（一次性，不进生产）：copula 小样本可行性（Q3 §5.1）
问题：真实风格组（Tripel n=28 / Kriek n=10 / Christmas n=9 / Faro n=3，p=231）按规格链
  秩→正态得分→收缩 Σ_λ=(1−λ)Σ̂+λ·diag(Σ̂)+εI（λ 按 n 分档 0.5/0.7/0.85）
  →Cholesky→采样→Φ→clip[0.5/n,1−0.5/n]→经验分位反变换
  采样 200 条，检验：Cholesky 正定稳定性、逐列 KS p 值分布、NN 判别比、耗时/风格、支撑保障。
种子：np.random.default_rng(42+1000*2+sub)，λ 扫描 sub*10+k。
"""
import time
import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats
from scipy.special import ndtri, ndtr
from scipy.stats import rankdata, ks_2samp

ROOT = Path(__file__).resolve().parents[3]
EXP = 2
N_GEN = 200

d1 = pd.read_csv(ROOT / "附件" / "1.csv")
dic = pd.read_csv(ROOT / "流水线" / "data_derived" / "量纲字典-正式版.csv")
dim_class = dict(zip(dic["列名"], dic["量纲类别"]))
FEATS = [c for c in d1.columns if c not in ("beer", "beer_id", "tasting_category_fine")]
assert len(FEATS) == 231

# ---- 特征空间（§3.1 简版）：log10 列原值；raw/汇总列 log10(c+ε)，ε=列最小正值之半 ----
Xdf = d1[FEATS].astype(float).copy()
for c in FEATS:
    if dim_class[c] in ("原始浓度", "派生汇总"):
        v = Xdf[c].values
        pos = v[np.isfinite(v) & (v > 0)]
        eps = (pos.min() / 2) if len(pos) else 1e-6
        Xdf[c] = np.log10(v + eps) if len(pos) else v
# 缺失=风格组内中位数（兜底全列中位数）
for c in FEATS:
    med = d1.groupby("tasting_category_fine")[c].transform("median")
    Xdf[c] = Xdf[c].fillna(med)
X = Xdf.fillna(Xdf.median()).values
assert np.isfinite(X).all()

Xz = (X - X.mean(0)) / X.std(0)  # 全局标准化（NN 距离用）
styles = d1["tasting_category_fine"].values


def copula_chain(Xs, lam, rng, n=N_GEN):
    """规格链完整实现，返回 (G, 诊断)"""
    n_, p = Xs.shape
    t0 = time.perf_counter()
    U = np.column_stack([rankdata(Xs[:, j]) / (n_ + 1) for j in range(p)])
    Zs = ndtri(U)
    n_const = int(np.sum(Xs.std(0) == 0))  # 组内常数列（秩并列→正态得分全 0）
    with np.errstate(divide="ignore", invalid="ignore"):
        S = np.corrcoef(Zs, rowvar=False)
    S = np.nan_to_num(S, nan=0.0)  # 常数列相关未定义→置 0（独立），对角补 1
    np.fill_diagonal(S, 1.0)
    eig_raw = float(np.linalg.eigvalsh(S).min())
    Sl = (1 - lam) * S + lam * np.diag(np.diag(S)) + 1e-8 * np.eye(p)
    eig_shr = float(np.linalg.eigvalsh(Sl).min())
    L = np.linalg.cholesky(Sl)  # 失败会抛 LinAlgError
    Y = ndtri(rng.random((n, p))) @ L.T
    Uu = np.clip(ndtr(Y), 0.5 / n_, 1 - 0.5 / n_)
    clip_frac = float(np.mean((Uu <= 0.5 / n_ + 1e-12) | (Uu >= 1 - 0.5 / n_ - 1e-12)))
    G = np.column_stack([np.quantile(Xs[:, j], Uu[:, j]) for j in range(p)])
    t_chain = (time.perf_counter() - t0) * 1000
    # 支撑保障：经验分位反变换结构性落在观测值域内，逐列数值验证
    in_range = int(np.sum([(G[:, j] >= Xs[:, j].min() - 1e-12).all() and
                           (G[:, j] <= Xs[:, j].max() + 1e-12).all() for j in range(p)]))
    return G, dict(eig_raw=eig_raw, eig_shr=eig_shr, clip_frac=clip_frac, n_const=n_const,
                   in_range_cols=in_range, t_chain_ms=t_chain, p=p)


def ks_stats(G, Xs):
    ps = np.array([ks_2samp(G[:, j], Xs[:, j]).pvalue for j in range(G.shape[1])])
    return dict(ks_min=float(ps.min()), ks_med=float(np.median(ps)),
                ks_pass=float(np.mean(ps >= 0.05)))


def nn_ratio(G, Xs, Xs_all_std):
    """NN 判别比 = median(生成→最近真实) / median(真实 LOO 最近邻)，全局面板标准化空间"""
    from scipy.spatial.distance import cdist
    gg = (G - X.mean(0)) / X.std(0)  # 与 Xz 同变换（列均值/std 取全数据）
    d_loo = cdist(Xs_all_std, Xs_all_std)
    np.fill_diagonal(d_loo, np.inf)
    r = float(np.median(d_loo.min(1)))
    d_gr = cdist(gg, Xs_all_std).min(1)
    ratio = float(np.median(d_gr) / r)
    over3 = float(np.mean(d_gr > 3 * r))  # 拒绝重采样预算代理（>3×LOO 中位）
    return dict(nn_ratio=ratio, resample_frac=over3, loo_med=r)


LAM_SWEEP = [0.3, 0.5, 0.7, 0.85, 0.95]
STYLE_SUB = [("Tripel", 28, 1), ("Kriek", 10, 2), ("Christmas", 9, 3), ("Faro", 3, 4)]

print("=" * 100)
print(f"P2 copula 小样本可行性（Q3 §5.1）  p=231, 生成 {N_GEN} 条/风格")
print("=" * 100)
for name, n_exp, sub in STYLE_SUB:
    idx = np.where(styles == name)[0]
    n = len(idx)
    assert n == n_exp, (name, n)
    lam = 0.5 if n >= 15 else (0.7 if n >= 10 else 0.85)
    rng = np.random.default_rng(42 + 1000 * EXP + sub)
    G, diag = copula_chain(X[idx], lam, rng)
    ks = ks_stats(G, X[idx])
    nn = nn_ratio(G, X[idx], Xz[idx])
    print(f"\n【{name}】n={n} → λ={lam}")
    print(f"  Cholesky: 成功  Σ̂ 最小特征值={diag['eig_raw']:.3e} → 收缩后={diag['eig_shr']:.4f} (正定, 下界≈λ={lam})"
          + (f"  [组内常数列 {diag['n_const']} 个→相关置0]" if diag["n_const"] else ""))
    print(f"  KS: p_min={ks['ks_min']:.4g}  p_median={ks['ks_med']:.3f}  逐列 p≥0.05 占比={ks['ks_pass']:.1%}")
    print(f"  NN 判别比={nn['nn_ratio']:.3f} (门带[0.45,2.0])  LOO中位={nn['loo_med']:.2f}  超3×LOO比例={nn['resample_frac']:.1%}")
    print(f"  支撑: 逐列在观测值域内 {diag['in_range_cols']}/231 列  clip 触发率={diag['clip_frac']:.1%}")
    print(f"  耗时: 规格链(含采样200) {diag['t_chain_ms']:.0f} ms")
    # λ 扫描（附录 {0.3..0.95}）
    line = []
    for k, lk in enumerate(LAM_SWEEP):
        rngk = np.random.default_rng(42 + 1000 * EXP + sub * 10 + k)
        Gk, _ = copula_chain(X[idx], lk, rngk)
        ksk = ks_stats(Gk, X[idx])
        nnk = nn_ratio(Gk, X[idx], Xz[idx])
        line.append(f"λ={lk}: KS过{ksk['ks_pass']:.0%}/NN {nnk['nn_ratio']:.2f}/重采{nnk['resample_frac']:.0%}")
    print("  λ扫描: " + " | ".join(line))
