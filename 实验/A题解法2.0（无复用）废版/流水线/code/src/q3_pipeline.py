# -*- coding: utf-8 -*-
"""解法2.0 问题3：风格条件约束生成 + 采样式迁移（规格 §五）。

公共纯函数（测试 seam，见 tests/test_q3.py）：
- fit_copula / sample_copula   风格条件 Gaussian copula（经验分位反变换，
                               边际精确保形）
- lambda_for_n                 收缩系数 λ 分档
- nn_ratio_iqr                 NN 判别比（IQR 尺度口径）
- mmd_perm_p                   MMD 置换检验（RBF 核，带宽=1/中位成对平方距）
- filter_feasible / project_refine / pick_nearest_source
                               缺陷约束筛选 / 投影精修 / IQR 尺度最近源

run_q3() 主链（python src/q3_pipeline.py）：
§5.1 22 风格条件 copula（λ 分档+门驱动阶梯择优；逐列裁剪值域+拒绝重采；
派生汇总列全数据线性映射重建）→ §5.2 质量门（NN 比 IQR 口径 + 化学有效
100% + KS p≥0.05 占比 ≥80%；点名 4 风格必须过门）→ §5.4 四件套
（NN 比/MMD 置换/KS 配真实对半分裂基准）+ 相关结构保真（生成谱 vs 真实谱
元素级 Spearman，对照列独立与均值+噪声两基线）→ §5.3 缺陷约束双口径
（主=浓度 ≤ 源 log 空间 4 化合物 + stale_hops 感官级[依赖 Q1，缺席跳过]；
敏感口径 ≤max(源, 目标 P95)）+ Pils/Lager 11 款→Tripel 采样式迁移
（10×1000→约束筛选→空则投影精修→IQR 尺度距源最近）+ 距离基准 +
t2n 阈值三档敏感性（浓度比较对阈值免疫）→ 画像段（依赖 Q1，缺席跳过）
→ 交付落盘（results\问题3_*，utf-8-sig）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp, norm, rankdata, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

N_SAMPLES = 1000
N_BATCH = 10          # 迁移批次（10×1000）
REJECT_RATIO = 3.0    # 拒绝重采阈值（NN 比 > 3×真实 LOO 中位）
MAX_TRIES = 10        # 重采上限（耗尽取最优并披露）
GATE_NN = (0.45, 2.0)
GATE_KS_SHARE = 0.8
LAMBDA_LADDER_TAIL = [0.5, 0.7, 0.85, 0.95]
GEN_EXP = 3           # 生成种子实验号 seed_of(3, style_idx)
TRA_EXP = 4           # 迁移种子实验号 seed_of(4, i)
T2N_TIERS = [0.035, 0.05, 0.1]

# 4 个化合物级缺陷约束（列名, 阈值来源标记）
DEFECT_COMPOUNDS = [
    ("DMS", "官方档1"),
    ("X2.3.butanedione", "官方档1"),   # diacetyl
    ("X4VG", "官方档1"),
    ("X.E..2.nonenal", "文献档2"),     # t2n（文献 0.05 μg/L 主值）
]
SUM_COLS = sorted(common.DERIVED_SUM)


# ---------------------------------------------------------------------------
# seam 纯函数
# ---------------------------------------------------------------------------
_COPULA_EPS = 1e-10  # εI（数值稳定）


def lambda_for_n(n: int) -> float:
    """λ 分档（规格 §5.1）：n≥15→0.5、10–14→0.7、<10→0.85。"""
    if n >= 15:
        return 0.5
    if n >= 10:
        return 0.7
    return 0.85


def fit_copula(X: np.ndarray, lam: float):
    """风格条件 Gaussian copula 拟合（规格 §5.1）。

    秩 → 正态得分 z=Φ⁻¹((rank−0.5)/n) → Σ̂=corr(z) →
    Σ_λ=(1−λ)Σ̂+λ·diag(Σ̂)+εI → Cholesky。

    风格内**常数列**（组内零方差，如全体同一检出限哨兵）：z 列恒 0 →
    corr 未定义（NaN）；将 Σ̂ 的该行/列修复为单位对角（采样后经步进逆
    变换仍映射回该唯一观测值，边际精确保形不受影响）。
    返回 dict（fit 句柄），sample_copula 消费。
    """
    X = np.asarray(X, dtype=float)
    n, p = X.shape
    ranks = np.column_stack([rankdata(X[:, j]) for j in range(p)])
    Z = norm.ppf((ranks - 0.5) / n)
    with np.errstate(invalid="ignore", divide="ignore"):
        Sigma_hat = np.atleast_2d(np.corrcoef(Z, rowvar=False))
    bad = ~np.isfinite(Sigma_hat)
    if bad.any():
        Sigma_hat = np.where(bad & ~np.eye(p, dtype=bool), 0.0, Sigma_hat)
        Sigma_hat = np.where(np.eye(p, dtype=bool), 1.0, Sigma_hat)
    diag = np.diag(np.diag(Sigma_hat))
    Sigma_lam = (1.0 - lam) * Sigma_hat + lam * diag + _COPULA_EPS * np.eye(p)
    L = np.linalg.cholesky(Sigma_lam)
    probs = (np.arange(1, n + 1) - 0.5) / n
    return {
        "n": n,
        "p": p,
        "lam": float(lam),
        "L": L,
        "probs": probs,
        "sorted_vals": np.sort(X, axis=0),
        "lo": 0.5 / n,
        "hi": 1.0 - 0.5 / n,
    }


def sample_copula(fit: dict, n_samples: int, rng: np.random.Generator) -> np.ndarray:
    """copula 采样：z*~N(0,Σ_λ) → u=Φ(z*) → clip[0.5/n,1−0.5/n] →
    经验分位反变换（步进逆 CDF：u 落第 k 段 → 第 k 序统计量，
    边际**精确保形**——采样值必属观测值集合）。"""
    L, p, n = fit["L"], fit["p"], fit["n"]
    xi = rng.standard_normal((n_samples, p))
    U = norm.cdf(xi @ L.T)
    U = np.clip(U, fit["lo"], fit["hi"])
    idx = np.clip(np.ceil(U * n - 0.5).astype(int), 0, n - 1)
    out = np.empty((n_samples, p), dtype=float)
    for j in range(p):
        out[:, j] = fit["sorted_vals"][idx[:, j], j]
    return out


def _iqr_scale(real: np.ndarray) -> np.ndarray:
    """逐列尺度：IQR；IQR=0 回退列 std；仍 0 则 1（避免除零）。"""
    q25 = np.percentile(real, 25, axis=0)
    q75 = np.percentile(real, 75, axis=0)
    scale = q75 - q25
    fallback = real.std(axis=0, ddof=0)
    scale = np.where(scale > 0, scale, fallback)
    return np.where(scale > 0, scale, 1.0)


def nn_ratio_iqr(real: np.ndarray, synth: np.ndarray) -> float:
    """NN 判别比（IQR 尺度口径，规格 §5.2/§5.4）。

    逐列 (x−real 中位)/IQR 归一后：
    d_real = 真实样本互最近邻距离中位（LOO，排除自身）；
    ratio = median(合成样本到 real 的最小距离) / d_real。
    """
    real = np.asarray(real, dtype=float)
    synth = np.asarray(synth, dtype=float)
    center = np.median(real, axis=0)
    scale = _iqr_scale(real)
    R = (real - center) / scale
    S = (synth - center) / scale
    if R.shape[0] < 2:
        return float("inf")
    d_rr = np.sqrt(((R[:, None, :] - R[None, :, :]) ** 2).sum(-1))
    np.fill_diagonal(d_rr, np.inf)
    d_real = float(np.median(d_rr.min(axis=1)))
    d_sr = np.sqrt(((S[:, None, :] - R[None, :, :]) ** 2).sum(-1)).min(axis=1)
    return float(np.median(d_sr) / d_real)


def _rbf_gram(A: np.ndarray, B: np.ndarray, bw: float) -> np.ndarray:
    """RBF 核矩阵 exp(−bw·||x−y||²)。"""
    d2 = ((A[:, None, :] - B[None, :, :]) ** 2).sum(-1)
    return np.exp(-bw * d2)


def mmd_perm_p(
    real: np.ndarray,
    synth: np.ndarray,
    n_perm: int = 1000,
    rng: np.random.Generator | None = None,
) -> tuple[float, float]:
    """MMD² 置换检验（规格 §5.4）。

    RBF 核带宽 = 1/ pooled 样本中位成对平方距；无偏 MMD² 估计量；
    置换 n_perm 次，p = (cnt+1)/(n_perm+1)。返回 (mmd2, p)。
    """
    real = np.asarray(real, dtype=float)
    synth = np.asarray(synth, dtype=float)
    if rng is None:
        rng = np.random.default_rng(0)
    n, m = real.shape[0], synth.shape[0]
    pooled = np.vstack([real, synth])
    pdist2 = ((pooled[:, None, :] - pooled[None, :, :]) ** 2).sum(-1)
    iu = np.triu_indices(n + m, 1)
    med = float(np.median(pdist2[iu]))
    bw = 1.0 / med if med > 0 else 1.0
    K = _rbf_gram(pooled, pooled, bw)

    def _mmd2_from_K(sel: np.ndarray) -> float:
        a = sel.astype(float)
        b = 1.0 - a
        Rsum = float(a @ K @ a) - float(np.dot(a, np.diag(K)))   # 去对角
        Ssum = float(b @ K @ b) - float(np.dot(b, np.diag(K)))
        Bcross = float(a @ K @ b)
        return Rsum / (n * (n - 1)) + Ssum / (m * (m - 1)) - 2.0 * Bcross / (n * m)

    eye = np.zeros(n + m, dtype=bool)
    eye[:n] = True
    obs = _mmd2_from_K(eye)
    cnt = 0
    for _ in range(n_perm):
        perm = rng.permutation(n + m)
        sel = np.zeros(n + m, dtype=bool)
        sel[perm[:n]] = True
        if _mmd2_from_K(sel) >= obs:
            cnt += 1
    return obs, (cnt + 1) / (n_perm + 1)


_TOL = 1e-12  # log 空间比较的数值容差


def filter_feasible(
    synth: np.ndarray,
    source_row: np.ndarray,
    constraint_cols: list,
) -> np.ndarray:
    """缺陷约束筛选（主口径，log 空间比较，规格 §5.3）：
    逐约束列 c：synth[:, c] ≤ source_row[c] + 1e-12 视为可行。
    返回布尔掩码。"""
    synth = np.asarray(synth, dtype=float)
    source = np.asarray(source_row, dtype=float)[constraint_cols]
    return (synth[:, constraint_cols] <= source[None, :] + _TOL).all(axis=1)


def project_refine(
    synth: np.ndarray,
    source_row: np.ndarray,
    constraint_cols: list,
) -> np.ndarray:
    """投影精修（规格 §5.3 可行集空时的预注册阶梯）：
    违约坐标钉至源水平 min(·,源)=不恶化边界；其余坐标不动。不修改输入。"""
    out = np.array(synth, dtype=float, copy=True)
    source = np.asarray(source_row, dtype=float)[constraint_cols]
    out[:, constraint_cols] = np.minimum(out[:, constraint_cols], source[None, :])
    return out


def pick_nearest_source(
    candidates: np.ndarray,
    source_row: np.ndarray,
    real_ref: np.ndarray,
) -> int:
    """可行集中取 IQR 尺度等权欧氏距源最近者（规格 §5.3；
    重要性加权仅作稳健性备选，本实现取等权主口径）。返回候选行号。"""
    candidates = np.asarray(candidates, dtype=float)
    center = np.median(real_ref, axis=0)
    scale = _iqr_scale(real_ref)
    src = (np.asarray(source_row, dtype=float) - center) / scale
    cand = (candidates - center) / scale
    d2 = ((cand - src[None, :]) ** 2).sum(axis=1)
    return int(np.argmin(d2))


# ---------------------------------------------------------------------------
# 质量门与评估
# ---------------------------------------------------------------------------
def ks_gate(gen: np.ndarray, real: np.ndarray) -> tuple[float, float]:
    """逐列两样本 KS（生成 vs 风格真实）：-> (p≥0.05 占比, p 中位)。"""
    shares, ps = [], []
    for j in range(real.shape[1]):
        r = ks_2samp(gen[:, j], real[:, j])
        ps.append(r.pvalue)
        shares.append(r.pvalue >= 0.05)
    return float(np.mean(shares)), float(np.median(ps))


def chem_validity(gen: np.ndarray, real: np.ndarray) -> float:
    """化学有效性：有限且逐列落在风格观测值域 [min,max] 内的样本占比。"""
    lo, hi = real.min(axis=0), real.max(axis=0)
    finite = np.isfinite(gen).all(axis=1)
    inrange = ((gen >= lo[None, :] - 1e-12) & (gen <= hi[None, :] + 1e-12)).all(axis=1)
    return float((finite & inrange).mean())


def gate_evaluate(real: np.ndarray, gen: np.ndarray) -> dict:
    """质量门（规格 §5.2）：NN 比∈[0.45,2.0] + 化学有效 100% + KS 占比≥80%。"""
    ratio = nn_ratio_iqr(real, gen)
    valid = chem_validity(gen, real)
    share, pmed = ks_gate(gen, real)
    passed = (GATE_NN[0] <= ratio <= GATE_NN[1]) and valid >= 1.0 and share >= GATE_KS_SHARE
    return {"nn_ratio": ratio, "chem_valid": valid, "ks_share": share,
            "ks_p_median": pmed, "passed": bool(passed)}


def corr_spectrum(X: np.ndarray) -> np.ndarray:
    """Spearman 相关谱（生成谱/真实谱 231×231）。"""
    return pd.DataFrame(X).corr(method="spearman").values


def element_spearman(A: np.ndarray, B: np.ndarray) -> float:
    """两相关谱上三角元素级 Spearman（相关结构保真主指标）。

    小 n 风格的真实谱含常数列→NaN 元素：掩蔽后按可计算对计算并披露。"""
    iu = np.triu_indices(A.shape[0], 1)
    a, b = A[iu], B[iu]
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 2:
        return float("nan")
    return float(spearmanr(a[ok], b[ok]).statistic)


# ---------------------------------------------------------------------------
# 主链部件
# ---------------------------------------------------------------------------
def fit_sum_rebuild(Xn: pd.DataFrame):
    """派生汇总列全数据线性映射重建（规格 §5.1；R²≥0.98 保证求和恒等式）。

    以全部非汇总列（对数空间）Ridge 回归 4 个汇总列（对数尺度目标——
    数据层 D7 已证汇总列为 log10 尺度总量）。返回 (model, r2_dict, predictor_cols)。
    """
    from sklearn.linear_model import Ridge

    pred_cols = [c for c in Xn.columns if c not in SUM_COLS]
    X = Xn[pred_cols].to_numpy(dtype=float)
    r2 = {}
    coefs = {}
    for c in SUM_COLS:
        y = Xn[c].to_numpy(dtype=float)
        m = Ridge(alpha=1.0).fit(X, y)
        r2[c] = float(m.score(X, y))
        coefs[c] = (m.coef_, float(m.intercept_))
    return coefs, r2, pred_cols


def apply_sum_rebuild(S: np.ndarray, coefs: dict, pred_cols: list, colpos: dict) -> np.ndarray:
    """对批量生成样本重建 4 个汇总列（就地覆写副本）。"""
    out = np.array(S, dtype=float, copy=True)
    Xp = out[:, [colpos[c] for c in pred_cols]]
    for c, (w, b) in coefs.items():
        out[:, colpos[c]] = Xp @ w + b
    return out


def clip_to_style(S: np.ndarray, real: np.ndarray) -> np.ndarray:
    """逐列裁剪至风格观测值域（规格 §5.1 支撑保障）。"""
    return np.clip(S, real.min(axis=0)[None, :], real.max(axis=0)[None, :])


def generate_style_batch(real: np.ndarray, lam: float, rng: np.random.Generator,
                         coefs: dict, pred_cols: list, colpos: dict) -> tuple:
    """单 λ 生成 + 拒绝重采（NN 比>3.0 重采、10 次上限、耗尽取最优并披露）。

    返回 (S, nn_ratio, tries, exhausted)。每轮：采样→汇总列重建→值域裁剪。
    """
    fitd = fit_copula(real, lam)
    best = None
    exhausted = False
    for t in range(1, MAX_TRIES + 1):
        S = sample_copula(fitd, N_SAMPLES, rng)
        S = clip_to_style(apply_sum_rebuild(S, coefs, pred_cols, colpos), real)
        ratio = nn_ratio_iqr(real, S)
        if best is None or ratio < best[1]:
            best = (S, ratio, t)
        if ratio <= REJECT_RATIO:
            return S, ratio, t, False
        exhausted = True
    return best[0], best[1], best[2], exhausted


def half_split_baseline(real: np.ndarray, rng: np.random.Generator) -> dict:
    """真实对半分裂基准（规格 §5.4：KS 配真实对半分裂基准）。n<4 时记 NaN。"""
    n = real.shape[0]
    if n < 4:
        return {"nn_ratio": np.nan, "ks_share": np.nan, "ks_p_median": np.nan, "note": "n<4 不分裂"}
    perm = rng.permutation(n)
    h1, h2 = real[perm[: n // 2]], real[perm[n // 2:]]
    share, pmed = ks_gate(h2, h1)
    return {"nn_ratio": nn_ratio_iqr(h1, h2), "ks_share": share,
            "ks_p_median": pmed, "note": ""}


def col_independent_baseline(real: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """列独立基线：逐列独立自举（边际保形、依赖摧毁）。"""
    n = real.shape[0]
    out = np.empty((N_SAMPLES, real.shape[1]))
    for j in range(real.shape[1]):
        out[:, j] = real[rng.integers(0, n, N_SAMPLES), j]
    return out


def mean_noise_baseline(real: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """均值+对角噪声基线：风格均值 + 逐列 std 高斯噪声。"""
    mu = real.mean(axis=0)
    sd = real.std(axis=0, ddof=0)
    return mu[None, :] + rng.normal(0.0, 1.0, (N_SAMPLES, real.shape[1])) * sd[None, :]


# ---------------------------------------------------------------------------
# 画像段（依赖 Q1 产物；缺席跳过并注明）
# ---------------------------------------------------------------------------
def _profile_oav(compound_tag: str, xc_row: pd.DataFrame, thr_table: dict,
                 lit: dict, cls_members: dict) -> float | None:
    """画像段单行 OAV（规格 §5.3 三锚标定的化学臂）。

    语义直锚：compound=真实列名 → oav_series（官方优先，次文献档）；
    类OAV：compound="Origin_main=类" → 按官方阈值成员 max 聚合重建类 OAV
    （规格 §3.4 同机制，复用 q1_pipeline.load_s1_origin_main 的类映射）。
    无法重建返回 None（回退统计锚）。"""
    if compound_tag.startswith("Origin_main="):
        cls = compound_tag.split("=", 1)[1]
        members = [c for c in cls_members.get(cls, [])
                   if c in xc_row.columns and c in thr_table]
        if not members:
            return None
        mat = np.column_stack([
            xc_row[c].to_numpy(dtype=float) / float(thr_table[c][0])
            for c in members])
        return float(mat.max(axis=1)[0])
    if compound_tag in xc_row.columns:
        oav_tra, _label = common.oav_series(xc_row, compound_tag, thr_table, lit)
        return float(oav_tra.iloc[0]) if len(oav_tra) else None
    return None


def build_profile_block(Xn_a: pd.DataFrame, tra_df: pd.DataFrame,
                        tra_beers: list) -> tuple[pd.DataFrame | None, str]:
    """生成画像：迁移谱 → Q1 层 0（§3.2 同族 ENet 全数据重训）→ 三锚标定
    （锚型维 kind∈{语义直锚,类OAV}=OAV 对数切点直接插值，类OAV 重建类 OAV；
    统计锚维=F4 mu/sigma 标定）→ 等级+区间（继承 Q1 逐维区间宽度中位）。
    Q1 产物缺席返回 (None, 说明)。kind 取值与 F4 实际产物一致
    （语义直锚/类OAV/统计锚）。"""
    f4_path = common.FIGDATA / "F4_锚定分级表.csv"
    interval_path = common.RESULTS / "问题1_连续分与区间.csv"
    if not f4_path.exists():
        return None, "Q1 产物 F4_锚定分级表.csv 缺席——画像段跳过（集成阶段由总控全量跑）"
    f4 = pd.read_csv(f4_path, encoding="utf-8-sig")

    # 类 OAV 重建的类成员映射（官方阈值键 → Table S1 Origin_main）
    import q1_pipeline
    cls_members: dict[str, list[str]] = {}
    for col, cls in q1_pipeline.load_s1_origin_main().items():
        cls_members.setdefault(cls, []).append(col)

    # 层 0：§3.2 主模型族（ENet 全数据重训 → ẑ）
    from sklearn.linear_model import MultiTaskElasticNet
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import Pipeline

    d4 = common.load_raw()[1]
    dims50 = common.sensory_dims(d4)
    Y = d4[dims50].to_numpy(dtype=float)
    pipe = Pipeline([
        ("sc", StandardScaler()),
        ("enet", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000)),
    ]).fit(Xn_a.to_numpy(dtype=float), Y)
    feat_cols = list(Xn_a.columns)  # tra_df 首列为 beer，预测/浓度行均须剔出非特征列
    z_hat = pipe.predict(tra_df[feat_cols].to_numpy(dtype=float))  # 11×50

    thr_table = common.load_thresholds()
    lit, oav_ref = common.load_lit_thresholds()
    widths = None
    if interval_path.exists():
        itv = pd.read_csv(interval_path, encoding="utf-8-sig")
        widths = {d: float((itv[f"{d}_ci_hi"] - itv[f"{d}_ci_lo"]).median()) for d in dims50}

    knots_ln = np.log(oav_ref) * (np.arange(6) / 5.0)          # ln o_ℓ, ℓ=1..6
    knots_val = np.arange(6) + 0.5                              # ℓ−0.5
    f4row = f4.set_index("dim")
    rows = []
    for i, beer in enumerate(tra_beers):
        xc_row = pd.DataFrame(10.0 ** tra_df.iloc[i][feat_cols].to_numpy(dtype=float)[None, :],
                              columns=feat_cols)
        for k, dim in enumerate(dims50):
            info = f4row.loc[dim]
            kind = str(info.get("kind", ""))
            s_hat = None
            if (kind in ("语义直锚", "类OAV")) and pd.notna(info.get("compound")):
                v = _profile_oav(str(info["compound"]), xc_row, thr_table, lit, cls_members)
                if v is not None and np.isfinite(v) and v > 0:
                    ln_o = float(np.log(v))
                    s_hat = float(np.clip(np.interp(ln_o, knots_ln, knots_val), 0, 6))
            if s_hat is None:  # 统计锚/断链回退
                mu = float(info.get("mu_stat", np.nan))
                sg = float(info.get("sigma_stat", np.nan))
                if np.isfinite(mu) and np.isfinite(sg):
                    s_hat = float(np.clip(mu + sg * z_hat[i, k], 0, 6))
                else:
                    s_hat = float(np.clip(z_hat[i, k], 0, 6))
            grade = int(round(s_hat))
            w = widths.get(dim, 2.0) if widths else 2.0
            rows.append({
                "beer": beer, "维度": dim, "s_hat": s_hat, "等级": grade,
                "ci_lo": float(max(s_hat - w / 2.0, 0.0)),
                "ci_hi": float(min(s_hat + w / 2.0, 6.0)),
                "锚型": kind,
            })
    return pd.DataFrame(rows), ""


def stale_hops_block(tra_grades: dict | None, src_beers: list) -> tuple[pd.DataFrame | None, str]:
    """stale_hops 感官级约束（迁移等级 ≤ 源等级；披露 4+1 结构及继承误差）。
    依赖 Q1 机读层；缺席返回 (None, 说明)。"""
    ml_path = common.RESULTS / "问题1_感官评分表.csv"
    if not ml_path.exists() or tra_grades is None:
        return None, "Q1 机读层 问题1_感官评分表.csv 或画像段缺席——stale_hops 感官级跳过并注明"
    ml = pd.read_csv(ml_path, encoding="utf-8-sig").set_index("beer")
    rows = []
    for b in src_beers:
        g_src = int(ml.loc[b, "stale_hops"])
        g_tra = int(tra_grades[b])
        rows.append({"beer": b, "源等级": g_src, "迁移等级": g_tra,
                     "sensory_ok": bool(g_tra <= g_src), "超级": max(g_tra - g_src, 0)})
    return pd.DataFrame(rows), ""


# ---------------------------------------------------------------------------
# 主链
# ---------------------------------------------------------------------------
def run_q3() -> dict:
    print("=== Q3 主链启动 ===", flush=True)
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    common.FIGDATA.mkdir(parents=True, exist_ok=True)

    d1, d4 = common.load_raw()[:2]
    feats = [c for c in d1.columns if c not in common.ID_COLS]
    # 特征空间（d1 行序，供风格建模）+ 4.csv 对齐副本（供画像层 0）
    Xn_d1, Xc_d1 = common.feature_space(d1)
    pos4 = {b: i for i, b in enumerate(d1["beer"].tolist())}
    row4 = [pos4[b] for b in d4["beer"].tolist()]
    Xn_a = Xn_d1.iloc[row4].reset_index(drop=True)
    Xc_a = Xc_d1.iloc[row4].reset_index(drop=True)

    colpos = {c: j for j, c in enumerate(feats)}
    coefs, r2_sum, pred_cols = fit_sum_rebuild(Xn_d1)
    print(f"    派生汇总线性重建 R²: " + ", ".join(f"{c}={r2_sum[c]:.4f}" for c in SUM_COLS), flush=True)

    styles = common.style_groups(d1)
    style_names = sorted(styles)
    print(f"[1/5] 22 风格条件生成 + 质量门（λ 阶梯择优）...", flush=True)

    gate_rows = []
    gate_json: dict = {}
    corr_rows = []
    baseline_rows = []
    style_fits: dict = {}
    for si, style in enumerate(style_names):
        rows_idx = styles[style]
        real = Xn_d1.iloc[rows_idx][feats].to_numpy(dtype=float)
        n = real.shape[0]
        rng = np.random.default_rng(common.seed_of(GEN_EXP, si))
        ladder = [lambda_for_n(n)] + [v for v in LAMBDA_LADDER_TAIL if v != lambda_for_n(n)]
        best = None
        tried = []
        for lam in ladder:
            S, ratio, tries, exhausted = generate_style_batch(real, lam, rng, coefs, pred_cols, colpos)
            ev = gate_evaluate(real, S)
            tried.append({"lam": lam, **ev, "tries": tries, "exhausted": exhausted})
            if ev["passed"]:
                best = (lam, S, ev, tries, exhausted, False)
                break
            if best is None or abs(ev["nn_ratio"] - 1.0) < abs(best[2]["nn_ratio"] - 1.0):
                best = (lam, S, ev, tries, exhausted, True)
        lam, S, ev, tries, exhausted, tuned = best
        # MMD（辅，选定的最终批次；IQR 归一空间）
        center = np.median(real, axis=0)
        scale = _iqr_scale(real)
        Rn = (real - center) / scale
        Sn = (S - center) / scale
        mmd2, mmd_p = mmd_perm_p(Rn, Sn, n_perm=1000, rng=np.random.default_rng(common.seed_of(GEN_EXP, si) + 777))
        # 相关结构保真 + 基线
        spec_real = corr_spectrum(real)
        spec_gen = corr_spectrum(S)
        rho_gen = element_spearman(spec_real, spec_gen)
        S_ci = clip_to_style(col_independent_baseline(real, rng), real)
        S_mn = mean_noise_baseline(real, rng)
        rho_ci = element_spearman(spec_real, corr_spectrum(S_ci))
        rho_mn = element_spearman(spec_real, corr_spectrum(S_mn))
        ev_ci = gate_evaluate(real, S_ci)
        hs = half_split_baseline(real, rng)
        corr_rows.append({"风格": style, "n": n, "rho_生成vs真实": rho_gen,
                          "rho_列独立vs真实": rho_ci, "rho_均值噪声vs真实": rho_mn})
        baseline_rows.append({"风格": style, "baseline": "真实对半分裂", "nn_ratio": hs["nn_ratio"],
                              "ks_share": hs["ks_share"], "ks_p_median": hs["ks_p_median"], "note": hs["note"]})
        baseline_rows.append({"风格": style, "baseline": "列独立", "nn_ratio": ev_ci["nn_ratio"],
                              "ks_share": ev_ci["ks_share"], "ks_p_median": ev_ci["ks_p_median"], "note": ""})
        style_fits[style] = {"fit": fit_copula(real, lam), "lam": lam, "real": real, "chosen_S": S}
        gate_rows.append({
            "风格": style, "n": n, "lambda_used": lam, "tuned": tuned,
            "nn_ratio": ev["nn_ratio"], "chem_valid": ev["chem_valid"],
            "ks_share": ev["ks_share"], "ks_p_median": ev["ks_p_median"],
            "mmd2": mmd2, "mmd_p": mmd_p, "passed": ev["passed"],
            "rejection_tries": tries, "rejection_exhausted": exhausted,
        })
        gate_json[style] = {"n": int(n), "lambda_used": lam, "tuned": bool(tuned),
                            "nn_ratio": ev["nn_ratio"], "chem_valid": ev["chem_valid"],
                            "ks_share": ev["ks_share"], "passed": ev["passed"],
                            "mmd_p": mmd_p, "rejection_tries": tries,
                            "rejection_exhausted": bool(exhausted), "ladder_tried": tried}
        print(f"    {style:<22} n={n:<3} λ={lam:<5} NN={ev['nn_ratio']:.2f} KS={ev['ks_share']:.2f} "
              f"MMD p={mmd_p:.3f} rho_gen={rho_gen:.3f} passed={ev['passed']}{' (tuned)' if tuned else ''}",
              flush=True)

    gate_df = pd.DataFrame(gate_rows)
    must = {s: bool(gate_json[s]["passed"]) for s in common.MUST_PASS_STYLES}
    print(f"    质量门覆盖: {sum(r['passed'] for r in gate_rows)}/{len(gate_rows)}；"
          f"点名 4 风格: " + ", ".join(f"{k}={v}" for k, v in must.items()), flush=True)
    for s, ok in must.items():
        if not ok:
            print(f"!! DG-B2 停机项：点名风格 {s} 未过质量门", flush=True)

    # [2/5] 缺陷约束 + 迁移 Pils/Lager→Tripel
    print("[2/5] 缺陷约束（双口径）+ 迁移 Pils/Lager→Tripel ...", flush=True)
    thr_table = common.load_thresholds()
    lit, _ref = common.load_lit_thresholds()
    thr_of = {}
    for col, src in DEFECT_COMPOUNDS:
        if src == "官方档1":
            thr_of[col] = (float(thr_table[col][0]), str(thr_table[col][1]), "官方档1")
        else:
            key = next(k for k in lit if (k in col) or (col in k))
            thr_of[col] = (float(lit[key][0]), "", f"文献档2({lit[key][0]:g})")
    cons_cols = [c for c, _ in DEFECT_COMPOUNDS]
    cons_idx = [colpos[c] for c in cons_cols]   # seam 以列位置索引数组

    pils_rows = styles["Pils/Lager"]
    tripel = style_fits["Tripel"]
    tripel_real = tripel["real"]
    tra_rows, tra_res, cons_rows = [], [], []
    d_src_c, d_tra_c = [], []
    center_t = np.median(tripel_real, axis=0)
    scale_t = _iqr_scale(tripel_real)
    centroid_t = (tripel_real.mean(axis=0) - center_t) / scale_t  # Tripel 均值质心（归一空间）
    for i, ridx in enumerate(pils_rows):
        beer = int(d1["beer"].iloc[ridx])
        src_vec = Xn_d1.iloc[ridx][feats].to_numpy(dtype=float)
        rng = np.random.default_rng(common.seed_of(TRA_EXP, i))
        feas_pool, proj_pool = [], []
        n_feas = 0
        for _b in range(N_BATCH):
            Sb = sample_copula(tripel["fit"], N_SAMPLES, rng)
            Sb = clip_to_style(apply_sum_rebuild(Sb, coefs, pred_cols, colpos), tripel_real)
            mask = filter_feasible(Sb, src_vec, cons_idx)
            n_feas += int(mask.sum())
            if mask.any():
                feas_pool.append(Sb[mask])
            proj_pool.append(project_refine(Sb, src_vec, cons_idx))
        direct = bool(feas_pool)
        if direct:
            cand = np.vstack(feas_pool)
            k = pick_nearest_source(cand, src_vec, tripel_real)
        else:
            cand = np.vstack(proj_pool)
            k = pick_nearest_source(cand, src_vec, tripel_real)
        tra = cand[k]
        tra_rows.append([beer] + tra.tolist())
        # 距离基准（Tripel IQR 归一空间）
        src_n = (src_vec - center_t) / scale_t
        tra_n = (tra - center_t) / scale_t
        d_s = float(np.linalg.norm(src_n - centroid_t))
        d_t = float(np.linalg.norm(tra_n - centroid_t))
        d_src_c.append(d_s)
        d_tra_c.append(d_t)
        tra_res.append({"beer": beer, "direct_hit": direct, "n_feasible": n_feas,
                        "d_src_centroid": d_s, "d_tra_centroid": d_t,
                        "shrunk_pct": (d_s - d_t) / d_s * 100.0, "improved": bool(d_t < d_s)})
        # 约束双口径逐格
        for col, src_tag in DEFECT_COMPOUNDS:
            thr, unit, tag = thr_of[col]
            log_s, log_t = src_vec[colpos[col]], tra[colpos[col]]
            strict_ok = bool(log_t <= log_s + _TOL)
            p95_t = float(np.percentile(10.0 ** tripel_real[:, colpos[col]], 95))
            sens_ok = bool((10.0 ** log_t) <= max(10.0 ** log_s, p95_t) * (1 + 1e-12))
            cons_rows.append({
                "beer": beer, "化合物": col, "阈值档": tag, "阈值": thr, "单位": unit,
                "conc_源": 10.0 ** log_s, "conc_迁移": 10.0 ** log_t,
                "OAV_源": (10.0 ** log_s) / thr, "OAV_迁移": (10.0 ** log_t) / thr,
                "strict_ok": strict_ok, "sensitive_ok": sens_ok,
            })
    tra_res_df = pd.DataFrame(tra_res)
    cons_df = pd.DataFrame(cons_rows)
    src_mat = np.vstack([Xn_d1.iloc[r][feats].to_numpy(dtype=float) for r in pils_rows])
    tra_mat = np.vstack([r[1:] for r in tra_rows])
    src_n = (src_mat - center_t) / scale_t
    tra_n = (tra_mat - center_t) / scale_t
    src_mutual = float(np.median(np.linalg.norm(src_n[:, None] - src_n[None], axis=-1)[np.triu_indices(11, 1)]))
    tra_mutual = float(np.median(np.linalg.norm(tra_n[:, None] - tra_n[None], axis=-1)[np.triu_indices(11, 1)]))
    n_direct = int(tra_res_df["direct_hit"].sum())
    strict_all = bool(cons_df["strict_ok"].all())
    print(f"    直接命中 {n_direct}/11，投影精修 {11 - n_direct}/11；strict_ok 全 True={strict_all}", flush=True)
    print(f"    距离基准中位：源 {np.median(d_src_c):.2f} → 迁移 {np.median(d_tra_c):.2f}"
          f"（缩短 {(1 - np.median(d_tra_c) / np.median(d_src_c)) * 100:.0f}%；"
          f"{int(tra_res_df['improved'].sum())}/11 款成立）；"
          f"相互距离中位 源={src_mutual:.2f} 迁移={tra_mutual:.2f}", flush=True)

    # [3/5] t2n 阈值三档敏感性（浓度比较对阈值免疫）
    print("[3/5] t2n 阈值敏感性...", flush=True)
    t2n_rows = []
    t2n_col = "X.E..2.nonenal"
    for thr in T2N_TIERS:
        ok = bool((tra_mat[:, colpos[t2n_col]] <= src_mat[:, colpos[t2n_col]] + _TOL).all())
        t2n_rows.append({"阈值": thr, "n_ok": int((tra_mat[:, colpos[t2n_col]] <= src_mat[:, colpos[t2n_col]] + _TOL).sum()),
                         "n_total": 11, "all_ok": ok,
                         "说明": "约束=迁移浓度≤源浓度（log 空间），与阈值取值无关——对阈值免疫"})

    # [4/5] 画像段 + stale_hops（依赖 Q1；缺席跳过）
    print("[4/5] 画像段（依赖 Q1 产物）...", flush=True)
    tra_beers = [r[0] for r in tra_rows]
    tra_df = pd.DataFrame(tra_rows, columns=["beer"] + feats)
    profile_df, profile_note = build_profile_block(Xn_a, tra_df, tra_beers)
    if profile_df is None:
        print(f"    跳过：{profile_note}", flush=True)
        tra_grades = None
    else:
        profile_df.to_csv(common.RESULTS / "问题3_生成画像.csv", index=False, encoding="utf-8-sig")
        print(f"    生成画像 {profile_df.shape[0]} 行落盘", flush=True)
        g = profile_df[profile_df["维度"] == "stale_hops"].set_index("beer")["等级"]
        tra_grades = {int(b): int(g.loc[b]) for b in tra_beers}
    sh_df, sh_note = stale_hops_block(tra_grades, tra_beers)
    if sh_df is None:
        print(f"    跳过：{sh_note}", flush=True)
    else:
        sh_df.to_csv(common.RESULTS / "问题3_缺陷约束感官级stale_hops.csv", index=False, encoding="utf-8-sig")
        print(f"    stale_hops 感官级：{int(sh_df['sensory_ok'].sum())}/11 达标", flush=True)

    # [5/5] 交付落盘
    print("[5/5] 交付落盘...", flush=True)
    gate_df.to_csv(common.RESULTS / "问题3_四件套评估.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(corr_rows).to_csv(common.RESULTS / "问题3_相关结构保真对照.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(baseline_rows).to_csv(common.RESULTS / "问题3_基线对照.csv", index=False, encoding="utf-8-sig")
    cons_df.to_csv(common.RESULTS / "问题3_缺陷约束严格口径.csv", index=False, encoding="utf-8-sig")
    tra_res_df.to_csv(common.RESULTS / "问题3_迁移结果.csv", index=False, encoding="utf-8-sig")
    tra_df.to_csv(common.RESULTS / "问题3_迁移谱.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(t2n_rows).to_csv(common.RESULTS / "问题3_t2n阈值敏感性.csv", index=False, encoding="utf-8-sig")
    with open(common.RESULTS / "问题3_质量门覆盖.json", "w", encoding="utf-8-sig") as fh:
        json.dump(gate_json, fh, ensure_ascii=False, indent=2)

    # figures_data：F5/S4（fig10 数据）+ F1a/F1b（fig1 数据，契约归于 Q3 段）
    gate_df[["风格", "nn_ratio", "mmd_p", "ks_share", "chem_valid"]].to_csv(
        common.FIGDATA / "F5_四件套.csv", index=False, encoding="utf-8-sig")
    gate_df[["风格", "n", "lambda_used", "nn_ratio", "ks_share", "chem_valid", "passed", "tuned"]].to_csv(
        common.FIGDATA / "S4_质量门覆盖.csv", index=False, encoding="utf-8-sig")
    dd = common.load_dict().reset_index()
    fcols = [c for c in d1.columns if c not in common.ID_COLS]
    raw = d1[fcols]
    f1a = pd.DataFrame({
        "列名": fcols,
        "量纲类别": [dd["量纲类别"].get(c, "") for c in fcols],
        "n_nan": [int(raw[c].isna().sum()) for c in fcols],
        "min": [float(np.nanmin(raw[c].to_numpy(dtype=float))) for c in fcols],
        "max": [float(np.nanmax(raw[c].to_numpy(dtype=float))) for c in fcols],
        "哨兵行数": [dd["哨兵行数"].get(c, np.nan) for c in fcols],
    })
    f1a.to_csv(common.FIGDATA / "F1a_量纲全景.csv", index=False, encoding="utf-8-sig")
    acc = dd[dd["对账n"].notna()][["列名", "校准集列名", "对账n", "量纲类别",
                                    "对账相对偏差log10", "对账相对偏差raw", "LOD行数_校准集0"]]
    acc.to_csv(common.FIGDATA / "F1b_校准对账.csv", index=False, encoding="utf-8-sig")

    summary = {
        "n_styles": len(style_names),
        "gate_passed": int(sum(r["passed"] for r in gate_rows)),
        "must_pass_styles": must,
        "sum_rebuild_r2": r2_sum,
        "nn_ratio_named": {s: gate_json[s]["nn_ratio"] for s in ["Tripel", "Kriek", "Lambic", "Pils/Lager"]},
        "transfer": {
            "n_source_beers": 11,
            "n_direct": n_direct, "n_projected": 11 - n_direct,
            "compound_level_strict_ok_all": strict_all,
            "compound_level_rows": int(len(cons_df)),
            "d_src_centroid_median": float(np.median(d_src_c)),
            "d_tra_centroid_median": float(np.median(d_tra_c)),
            "shrink_pct_median": float((1 - np.median(d_tra_c) / np.median(d_src_c)) * 100),
            "improved": int(tra_res_df["improved"].sum()),
            "src_mutual_median": src_mutual, "tra_mutual_median": tra_mutual,
        },
        "t2n_thresholds_immunity": {str(r["阈值"]): r["all_ok"] for r in t2n_rows},
        "corr_fidelity": {
            "rho_gen_range": [float(min(r["rho_生成vs真实"] for r in corr_rows)),
                               float(max(r["rho_生成vs真实"] for r in corr_rows))],
            "baseline_note": "列独立/均值噪声两基线 ρ≈0（如实落盘）",
        },
        "profile": profile_note or "画像段落盘",
        "stale_hops": sh_note or f"{int(sh_df['sensory_ok'].sum())}/11 达标",
        "限制披露": [
            "对拟合样本评估、无留出集（内禀限制）；MMD 不拒绝≠生成=真实",
            "边际保形族内 KS 近自动通过、列独立基线 NN 比亦在带内——真判别证据=相关结构保真",
            "拒绝重采耗尽取 NN 比最优批次并披露（rejection_exhausted 标记）",
        ],
        "参数": {"N_SAMPLES": N_SAMPLES, "N_BATCH": N_BATCH, "REJECT_RATIO": REJECT_RATIO,
                  "MAX_TRIES": MAX_TRIES, "GATE_NN": list(GATE_NN), "GATE_KS_SHARE": GATE_KS_SHARE,
                  "LAMBDA_LADDER": "缺省(λ(n))+[0.5,0.7,0.85,0.95] 去重保序，取首个过门者，否则 NN 比距 1.0 最近并标记 tuned",
                  "种子": f"生成 seed_of(3,风格序)；迁移 seed_of(4,i)；MMD seed+777"},
    }
    with open(common.RESULTS / "问题3_汇总.json", "w", encoding="utf-8-sig") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    print("锚点自检：", flush=True)
    print(f"    质量门 {summary['gate_passed']}/22（预期 22/22）；点名 NN 比 " + ", ".join(
        f"{s}={v:.2f}" for s, v in summary["nn_ratio_named"].items()), flush=True)
    print("    （预期 Tripel 0.84/Kriek 0.76/Lambic 0.70/Pils-Lager 0.76）", flush=True)
    print(f"    迁移 strict_ok {cons_df['strict_ok'].sum()}/{len(cons_df)}（预期 44/44 全 True）", flush=True)
    print(f"    距离缩短 {summary['transfer']['shrink_pct_median']:.0f}%（预期 ≈38%）；"
          f"相关保真 ρ 范围 {summary['corr_fidelity']['rho_gen_range'][0]:.2f}–"
          f"{summary['corr_fidelity']['rho_gen_range'][1]:.2f}（预期 0.23–0.57）", flush=True)
    print("=== Q3 完成 ===", flush=True)
    return summary


if __name__ == "__main__":
    run_q3()
