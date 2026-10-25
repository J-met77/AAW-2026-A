# -*- coding: utf-8 -*-
"""问题 1 管线：三锚定标定 + 双轨重建 + 三层交付内部件（规格 §三）。

层 0 重建模型（§3.2）→ 层 1 统计锚（§3.3）→ 层 1' 化学锚（§3.4）→
层 2 融合与 bootstrap 区间（§3.5）→ 层 3 验证族（§3.6）。

交付：results\\问题1_内部_三列组.csv（等级+ŝ+区间全量，含附录维与 _note）。
机读层/区间层由 q1_delivery.py 切分；卡片版由 q1_card_delivery.py 生成；
深化实验 D1–D6 见 q1_deepen.py（复用本模块函数保证一致）。

种子规则：全局 42，seed_of(exp_id, sub)；随机一律 np.random.default_rng。
"""
from __future__ import annotations

import json
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy import stats

import common

# ---------------------------------------------------------------------------
# 常量（规格 §3.3 / §3.4 / §3.5）
# ---------------------------------------------------------------------------
STAT_ATOM_SD = 0.35          # 0 膨胀软原子宽（ŝ 空间）
STAT_BOUNDS = [(0.05, 10.0), (0.5, 50.0), (0.5, 50.0), (1e-3, 0.6)]  # σ,α,β,ε₀
STAT_STARTS = (0.5, 1.0, 2.0)          # 多起点 σ
STAT_QUICK_START = 1.0                 # bootstrap 单起点快拟合
STAT_START_ALPHA, STAT_START_BETA, STAT_START_EPS0 = 2.0, 2.0, 0.3
KNOT_DOMAIN = 3.0                      # 切点域 ±3
ZATOM_QUANTILE, ZATOM_BINS = 0.40, 24  # 左半区 ≤40% 分位、24-bin
FALLBACK_MEDIAN_LEVEL = 4.5            # 退化回退阈值
BOOTSTRAP_EXP, BOOTSTRAP_SUB = 11, 0   # 层 2 bootstrap rng = default_rng(seed_of(11))
V1B_EXP, V1B_SUB = 1, 11               # V1b 锚定 ρ bootstrap（200 次）
V1B_BOOTSTRAP = 200
OAV_REF_MAIN, OAV_REF_ALT = 10.0, 100.0

APPENDIX_DIMS = ["A_acetaldehyde", "F_acetaldehyde"]

# 语义直锚表（12 维，规格 §3.4）：dim → (1.csv 化合物列, 阈值档)
SEMANTIC_DIRECT = {
    "bitternes": ("bitterness", "official"),
    "X4vg": ("X4VG", "official"),
    "lactic": ("lactic_acid.mg.L.", "official"),
    "acetic": ("acetic_acid.g.L.", "official"),
    "alcohol": ("ethanol..v.v.", "official"),
    "coriander": ("linalool", "official"),
    "metallic": ("iron", "official"),
    "orange": ("limonene", "lit"),
    "clove": ("eugenol", "lit"),
    "dms": ("DMS", "official"),
    "diacetyl": ("X2.3.butanedione", "official"),
    "t2n": ("X.E..2.nonenal", "lit"),
}

# blend 维（30 维）：A/F × malt/hops/esters 家族 → Table S1 Origin_main 类
BLEND_CLASS_OF = {}
for _side in ("A", "F"):
    for _fam, _cls in (("malt", "Malt"), ("hops", "Hops"), ("esters", "Yeast")):
        BLEND_CLASS_OF[f"{_side}_{_fam}_all"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_grain"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_bread"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_cara"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_burn"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_citrus"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_tropical"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_noble"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_woody"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_ethac"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_isoaa"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_flower"] = _cls
        BLEND_CLASS_OF[f"{_side}_{_fam}_fruity"] = _cls

# 语义直锚阈值旁证（F4 表 basis 用）
LIT_BASIS = {"orange": "文献 limonene(R) 200 μg/L", "clove": "文献 eugenol 40 μg/L",
             "t2n": "文献 t2n 0.05 μg/L"}


# ---------------------------------------------------------------------------
# 纯函数：切点反解 / 融合分段线性 / 附录维 / z_atom / 统计锚 / kappa
# ---------------------------------------------------------------------------
def oav_cutpoints(oav_ref: float = OAV_REF_MAIN) -> np.ndarray:
    """o_ℓ = OAV_ref^((ℓ−1)/5)，ℓ=1..6（Fechner 对数等比分档）。"""
    return np.power(float(oav_ref), (np.arange(6) / 5.0))


def solve_knots(z, ln_oav, oav_ref: float = OAV_REF_MAIN,
                domain: float = KNOT_DOMAIN):
    """逐维 z→lnOAV 线性回归反解切点 ζ_ℓ=(ln o_ℓ−β₀)/β₁。

    校验（规格 §3.4）：有限、跨度>0、域 ±domain 内、斜率>0；
    任一不满足 → None（调用方回退统计锚）。
    """
    z = np.asarray(z, dtype=float)
    ln_oav = np.asarray(ln_oav, dtype=float)
    ok = np.isfinite(z) & np.isfinite(ln_oav)
    if ok.sum() < 3:
        return None
    zz, yy = z[ok], ln_oav[ok]
    if np.ptp(zz) <= 0:
        return None
    beta1, beta0 = np.polyfit(zz, yy, 1)
    if not np.isfinite(beta1) or not np.isfinite(beta0) or beta1 <= 0:
        return None
    ln_o = (np.arange(6) / 5.0) * np.log(float(oav_ref))
    knots = (ln_o - beta0) / beta1
    if not np.all(np.isfinite(knots)):
        return None
    knots = np.sort(knots)
    if not (knots[-1] - knots[0]) > 0:
        return None
    if np.any(knots < -domain) or np.any(knots > domain):
        return None
    return knots


def piecewise_fuse(z, knots) -> np.ndarray:
    """分段线性 g：结点 (ζ_ℓ, ℓ−0.5)，两端平延，clip[0,6]。"""
    knots = np.asarray(knots, dtype=float)
    levels = np.arange(6, dtype=float) + 0.5
    order = np.argsort(knots)
    s = np.interp(z, knots[order], levels[order])
    return np.clip(s, 0.0, 6.0)


def appendix_s(oav: float, oav_ref: float = OAV_REF_MAIN) -> float:
    """附录维（A/F_acetaldehyde）纯化学锚定：clip(1+5·log10(OAV)/log10(OAV_ref),0,6)。"""
    oav = float(oav)
    if not np.isfinite(oav) or oav <= 0:
        return 0.0
    return float(np.clip(1.0 + 5.0 * np.log10(oav) / np.log10(float(oav_ref)), 0.0, 6.0))


def z_atom_of(z, quantile: float = ZATOM_QUANTILE, bins: int = ZATOM_BINS) -> float:
    """左半区（≤quantile 分位）bins-bin 直方图峰中心（"Not present" 簇落点）。"""
    z = np.asarray(z, dtype=float)
    z = z[np.isfinite(z)]
    left = z[z <= np.quantile(z, quantile)]
    if left.size == 0:
        return float(np.min(z))
    lo, hi = float(left.min()), float(left.max())
    if not hi > lo:                       # 退化：左半区同值
        return lo
    counts, edges = np.histogram(left, bins=bins, range=(lo, hi))
    peak = int(np.argmax(counts))
    return float((edges[peak] + edges[peak + 1]) / 2.0)


def stat_anchor_nll(theta, z: np.ndarray, z_atom: float) -> float:
    """0 膨胀软原子 + Beta 正部混合的负对数似然。

    θ=(σ,α,β,ε₀)；约束 μ=−σ·z_atom ⇒ ŝ=σ(z−z_atom)。
    构造判定（D7 报告偏离清单披露）：混合模型刻在 **z 分布**上——软原子为
    z 空间固定宽 0.35 的正态核 N(z_atom, 0.35²)（"Not present" 簇形态）；
    正部 u=ŝ/6=σ(z−z_atom)/6 ~ Beta(α,β)（ŝ∈(0,6) 外密度 0，σ 决定正部
    在 0–6 尺度的展开）。初版把原子宽放进 ŝ 空间会强迫 σ≈0.35/簇宽≈0.6、
    全尺度压扁（等级 88% 落 0/1，不可辩护），已按本构造修正。
    """
    sigma, alpha, beta, eps0 = theta
    d = z - z_atom
    f_atom = stats.norm.pdf(d / STAT_ATOM_SD) / STAT_ATOM_SD
    s = sigma * d
    f_beta = np.zeros_like(s)
    inside = (s > 0) & (s < 6)
    if np.any(inside):
        f_beta[inside] = stats.beta.pdf(s[inside] / 6.0, alpha, beta) * sigma / 6.0
    mix = eps0 * f_atom + (1.0 - eps0) * f_beta
    if np.any(mix <= 0) or not np.all(np.isfinite(mix)):
        return 1e12
    return float(-np.sum(np.log(mix)))


def stat_anchor_boundary(z, z_atom: float) -> tuple[float, float]:
    """边界反解（S5 变体）：σ=6/(z_max−z_min)，μ=−σ·z_atom（规格 §3.3 退化回退）。"""
    z = np.asarray(z, dtype=float)
    span = float(np.max(z) - np.min(z))
    sigma = 6.0 / span if span > 0 else 1.0
    return sigma, -sigma * float(z_atom)


def stat_anchor_fit(z, multi_start=STAT_STARTS, single_start=None) -> dict:
    """统计锚 MLE（L-BFGS-B，多起点；single_start 非 None 时单起点快拟合）。

    退化回退：拟合后中位等级 >4.5 → 边界反解 σ=6/(z_max−z_min)。
    返回 dict(sigma, mu, alpha, beta, eps0, z_atom, fallback, nll)。
    """
    z = np.asarray(z, dtype=float)
    z_atom = z_atom_of(z)
    starts = (single_start,) if single_start is not None else tuple(multi_start)
    best = None
    for s0 in starts:
        x0 = (s0, STAT_START_ALPHA, STAT_START_BETA, STAT_START_EPS0)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = minimize(stat_anchor_nll, x0, args=(z, z_atom), method="L-BFGS-B",
                           bounds=STAT_BOUNDS)
        if np.isfinite(res.fun) and (best is None or res.fun < best.fun):
            best = res
    if best is None:
        sigma, mu = stat_anchor_boundary(z, z_atom)
        return dict(sigma=sigma, mu=mu, alpha=np.nan, beta=np.nan, eps0=np.nan,
                    z_atom=z_atom, fallback=True, nll=np.nan)
    sigma, alpha, beta, eps0 = [float(v) for v in best.x]
    mu = -sigma * z_atom
    fallback = False
    s_hat = np.clip(mu + sigma * z, 0.0, 6.0)
    if float(np.median(s_hat)) > FALLBACK_MEDIAN_LEVEL:
        sigma, mu = stat_anchor_boundary(z, z_atom)
        fallback = True
    return dict(sigma=sigma, mu=mu, alpha=alpha, beta=beta, eps0=eps0,
                z_atom=z_atom, fallback=fallback, nll=float(best.fun))


def stat_anchor_apply(z, params: dict) -> np.ndarray:
    """ŝ = clip(μ+σz, 0, 6)（约束 μ=−σ·z_atom）。"""
    z = np.asarray(z, dtype=float)
    return np.clip(params["mu"] + params["sigma"] * z, 0.0, 6.0)


def weighted_kappa(u, v, k: int = 7) -> float:
    """二次加权 Cohen's κ（等级 0..k−1；规格 §3.6-V1）。"""
    u = np.asarray(u, dtype=int)
    v = np.asarray(v, dtype=int)
    n = u.size
    if n == 0:
        return float("nan")
    o = np.zeros((k, k))
    np.add.at(o, (u, v), 1.0)
    w = np.fromfunction(lambda i, j: (i - j) ** 2, (k, k)) / (k - 1) ** 2
    pu, pv = o.sum(1) / n, o.sum(0) / n
    e = np.outer(pu, pv) * n
    denom = (w * e).sum()
    if denom == 0:
        return float("nan")
    return float(1.0 - (w * o).sum() / denom)


# ---------------------------------------------------------------------------
# 层 0：重建模型族 CV（规格 §3.2）
# ---------------------------------------------------------------------------
PLS_NC_GRID = (3, 5, 8, 10, 15, 25)
RIDGE_ALPHA = 100.0
ENET_ALPHA, ENET_L1, ENET_MAXITER = 0.5, 0.5, 5000
CV_EXP = 1  # 终评 RepeatedKFold(10,5,random_state=seed_of(1))


def _make_model(family: str, nc: int | None = None):
    """Pipeline(StandardScaler → 模型)。family ∈ {pls, ridge, enet}。"""
    from sklearn.cross_decomposition import PLSRegression
    from sklearn.linear_model import MultiTaskElasticNet, Ridge
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    if family == "pls":
        model = PLSRegression(n_components=int(nc))
    elif family == "ridge":
        model = Ridge(alpha=RIDGE_ALPHA)
    elif family == "enet":
        model = MultiTaskElasticNet(alpha=ENET_ALPHA, l1_ratio=ENET_L1,
                                    max_iter=ENET_MAXITER)
    else:
        raise ValueError(family)
    return Pipeline([("scaler", StandardScaler()), ("model", model)])


def _cv_eval(X: np.ndarray, Z: np.ndarray, family: str, nc: int | None,
             n_splits: int, n_repeats: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """逐维 CV：返回 (每维均值 R², 每维均值 Spearman ρ)。"""
    from sklearn.model_selection import RepeatedKFold
    from sklearn.metrics import r2_score
    rkf = RepeatedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=seed)
    r2s, rhos = [], []
    for tr, te in rkf.split(X):
        m = _make_model(family, nc)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m.fit(X[tr], Z[tr])
            pred = m.predict(X[te])
        r2_f, rho_f = [], []
        for j in range(Z.shape[1]):
            yt, yp = Z[te, j], pred[:, j]
            r2_f.append(r2_score(yt, yp) if np.var(yt) > 0 else np.nan)
            sr = stats.spearmanr(yp, yt).statistic
            rho_f.append(sr if np.isfinite(sr) else np.nan)
        r2s.append(r2_f)
        rhos.append(rho_f)
    r2s = np.asarray(r2s)      # (folds, dims)
    rhos = np.asarray(rhos)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return np.nanmean(r2s, axis=0), np.nanmean(rhos, axis=0)


def layer0_evaluate(Xn: pd.DataFrame, Z: np.ndarray, verbose=True) -> dict:
    """层 0：PLS nc 预扫(5×2) → 三族终评(10×5, seed_of(1)) → 择优 + 全数据重训。"""
    X = Xn.to_numpy()
    seed = common.seed_of(CV_EXP)
    prescan = {}
    for nc in PLS_NC_GRID:
        r2, _ = _cv_eval(X, Z, "pls", nc, 5, 2, seed)
        prescan[nc] = float(np.nanmean(r2))
        if verbose:
            print(f"[layer0] PLS 预扫 nc={nc}: CV 均值 R²={prescan[nc]:.4f}")
    best_nc = max(prescan, key=prescan.get)
    final = {}
    for fam, nc in (("pls", best_nc), ("ridge", None), ("enet", None)):
        r2, rho = _cv_eval(X, Z, fam, nc, 10, 5, seed)
        final[fam] = dict(r2=r2, rho=rho, mean_r2=float(np.nanmean(r2)),
                          mean_rho=float(np.nanmean(rho)))
        if verbose:
            print(f"[layer0] 终评 {fam}(nc={nc}): CV 均值 R²={final[fam]['mean_r2']:.4f} "
                  f"ρ={final[fam]['mean_rho']:.4f}")
    chosen = max(final, key=lambda f: final[f]["mean_r2"])
    if verbose:
        print(f"[layer0] 主模型={chosen}（PLS 最优 nc={best_nc}）")
    m = _make_model(chosen, best_nc if chosen == "pls" else None)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m.fit(X, Z)
    zhat = m.predict(X)
    return dict(prescan=prescan, best_nc=best_nc, final=final, chosen=chosen,
                zhat=np.asarray(zhat))


def norm_scores(x: np.ndarray) -> np.ndarray:
    """秩变换正态得分（Blom 分数）。"""
    x = np.asarray(x, dtype=float)
    r = pd.Series(x).rank().to_numpy()
    n = len(x)
    return stats.norm.ppf((r - 0.375) / (n + 0.25))


def bridge_ablation(Xn: pd.DataFrame, Z: np.ndarray, d7: pd.DataFrame,
                    nc: int = 10) -> np.ndarray:
    """7.csv 三段桥消融：186 非缺失描述符 → 秩变换正态得分 → PLS(nc) 两段，
    样本内逐维 R²（描述符桥接化学与感官的间接路径，规格 §3.2）。"""
    from sklearn.cross_decomposition import PLSRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import r2_score
    desc = [c for c in d7.columns if c not in common.ID_COLS
            and not d7[c].isna().all()]
    D = np.column_stack([norm_scores(d7[c].to_numpy()) for c in desc])
    pipe = Pipeline([("scaler", StandardScaler()),
                     ("model", PLSRegression(n_components=nc))])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pipe.fit(D, Z)
    pred = pipe.predict(D)
    out = np.full(Z.shape[1], np.nan)
    for j in range(Z.shape[1]):
        if np.var(Z[:, j]) > 0:
            out[j] = r2_score(Z[:, j], pred[:, j])
    return out


def load_s3_paper_gb(dims: list[str]) -> pd.Series:
    """zenodo Table S3 逐维 GB 基线（GradientBoost 列，经桥接表对齐）。"""
    br = pd.read_csv(common.BRIDGE_CSV, encoding="utf-8-sig")
    b5 = br[br["来源表"] == "5.csv"]
    long2dim = dict(zip(b5["原始名称"], b5["桥接目标代码"]))
    s3 = pd.read_excel(common.ZEN / "supplemental.xlsx",
                       sheet_name="Supplementary Table S3", header=0)
    s3.columns = [str(c).strip() for c in s3.columns]
    aspect_col = s3.columns[0]
    gb = {}
    for _, r in s3.iterrows():
        asp = str(r[aspect_col]).strip()
        if asp in long2dim:
            gb[long2dim[asp]] = float(r["GradientBoost"])
    return pd.Series({d: gb.get(d, np.nan) for d in dims}, name="paper_GB")


# ---------------------------------------------------------------------------
# 层 1'：化学锚（语义直锚 + 类 OAV，规格 §3.4）
# ---------------------------------------------------------------------------
_S1_ALIAS = {  # 官方阈值键 → Table S1 compound 同义名（标准化学别名）
    "CS2": "carbon disulfide", "DES": "diethyl sulfide",
    "DMS": "dimethyl sulfide", "H2S": "hydrogen sulfide",
    "SO2.mg.L.": "sulfur dioxide", "X4VG": "4-vinylguaiacol",
    "acetic_acid.g.L.": "acetic acid", "lactic_acid.mg.L.": "lactic acid",
    "isopentyl_acetate": "isoamyl acetate", "alpha.humulene": "β-humulene",
    "E.caryophyllene": "caryophyllene", "ethanol..v.v.": "ethanol",
}


def _norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


def load_s1_origin_main() -> dict[str, str]:
    """官方阈值键（1.csv 列）→ Table S1 Origin_main（首逗号前类；无 origin → 不入）。"""
    s1 = pd.read_excel(common.ZEN / "supplemental.xlsx",
                       sheet_name="Supplementary Table S1")
    s1.columns = [str(c).replace(chr(160), " ").strip() for c in s1.columns]
    s1 = s1[s1["Compound"].notna()].copy()
    s1["Compound"] = (s1["Compound"].astype(str)
                      .str.replace(chr(160), " ").str.strip())
    s1n = {_norm_name(c): str(o) for c, o in zip(s1["Compound"], s1["Origin"])}
    out = {}
    for key in common.load_thresholds():
        n = _norm_name(key)
        hit = s1n.get(n)
        if hit is None and n.startswith("x"):
            hit = s1n.get(n[1:])
        if hit is None:
            hit = s1n.get(_norm_name(_S1_ALIAS.get(key, "")))
        if hit is not None:
            out[key] = hit.split(",")[0].strip()
    return out


def build_anchors(Xc: pd.DataFrame, Z: np.ndarray, dims: list[str],
                  oav_ref: float = OAV_REF_MAIN, verbose=True) -> dict:
    """逐维锚定标定：mechanism ∈ {chem, stat}；化学锚含切点/统计参数。"""
    thr = common.load_thresholds()
    lit, _ = common.load_lit_thresholds()
    origin = load_s1_origin_main()

    # 类 OAV：类 → 官方阈值成员列
    cls_members: dict[str, list[str]] = {}
    for col, cls in origin.items():
        cls_members.setdefault(cls, []).append(col)
    class_oav: dict[str, pd.Series] = {}
    for cls, cols in cls_members.items():
        mat = np.column_stack([Xc[c].to_numpy() / float(thr[c][0]) for c in cols])
        class_oav[cls] = pd.Series(mat.max(axis=1))

    anchors = {}
    for j, dim in enumerate(dims):
        z = Z[:, j]
        entry = dict(dim=dim, kind=None, compound=None, basis=None, rho=np.nan,
                     grade=None, oav=None, ln_oav=None, knots=None,
                     stat=stat_anchor_fit(z))
        if dim in SEMANTIC_DIRECT:
            col, tag = SEMANTIC_DIRECT[dim]
            oav, _tagname = common.oav_series(Xc, col, thr, lit)
            entry.update(kind="语义直锚", compound=col,
                         basis=(f"官方阈值 {thr[col][0]:g} {thr[col][1]}" if tag == "official"
                                else LIT_BASIS.get(dim, "文献阈值")),
                         oav=oav)
        elif dim in BLEND_CLASS_OF:
            cls = BLEND_CLASS_OF[dim]
            members = cls_members.get(cls, [])
            if members:
                entry.update(kind="类OAV", compound=f"Origin_main={cls}",
                             basis=f"Table S1 {cls} 类 {len(members)} 个官方阈值成员 max 聚合",
                             oav=class_oav[cls])
        if entry["oav"] is not None:
            oav = pd.to_numeric(entry["oav"], errors="coerce").to_numpy()
            rho = stats.spearmanr(oav, z).statistic
            entry["rho"] = float(rho) if np.isfinite(rho) else np.nan
            if np.isfinite(rho) and rho >= 0.30:
                entry["grade"] = "一级锚"
            elif np.isfinite(rho) and rho >= 0.10:
                entry["grade"] = "二级锚"
            else:
                entry["grade"] = "断链→统计兜底"
            if entry["grade"] != "断链→统计兜底":
                mask = np.isfinite(oav) & (oav > 0)
                entry["knots"] = (solve_knots(z[mask], np.log(oav[mask]), oav_ref)
                                  if mask.sum() >= 3 else None)
                if entry["knots"] is None:
                    entry["grade"] = "断链→统计兜底（切点反解失效）"
        entry["mechanism"] = "chem" if (entry["knots"] is not None) else "stat"
        anchors[dim] = entry
        if verbose and entry["mechanism"] == "chem":
            print(f"[anchor] {dim}: {entry['kind']} ρ={entry['rho']:.3f} "
                  f"{entry['grade']} 切点={np.round(entry['knots'], 3)}")
    n_chem = sum(1 for a in anchors.values() if a["mechanism"] == "chem")
    if verbose:
        print(f"[anchor] 化学锚 {n_chem} 维 + 统计锚 {len(dims) - n_chem} 维")
    return anchors


def calibrate(zhat: np.ndarray, anchors: dict, dims: list[str]) -> np.ndarray:
    """层 2 融合（点估计）：化学锚=分段线性 g(ẑ)；统计锚=clip(μ+σẑ,0,6)。"""
    S = np.zeros_like(zhat)
    for j, dim in enumerate(dims):
        a = anchors[dim]
        if a["mechanism"] == "chem":
            S[:, j] = piecewise_fuse(zhat[:, j], a["knots"])
        else:
            S[:, j] = stat_anchor_apply(zhat[:, j], a["stat"])
    return S


# ---------------------------------------------------------------------------
# 层 2：bootstrap 区间（规格 §3.5）
# ---------------------------------------------------------------------------
def bootstrap_interval(Xn: pd.DataFrame, Z: np.ndarray, anchors: dict,
                       dims: list[str], chosen: str, best_nc: int, B: int = 1000,
                       verbose=True) -> dict:
    """行重采样下层 0 与标定层逐次重拟合；返回 ŝ_b / levels_b（B×250×50）。"""
    X = Xn.to_numpy()
    n = X.shape[0]
    rng = np.random.default_rng(common.seed_of(BOOTSTRAP_EXP, BOOTSTRAP_SUB))
    s_boot = np.empty((B, n, len(dims)), dtype=np.float32)
    lv_boot = np.empty((B, n, len(dims)), dtype=np.int16)
    chem_idx = [j for j, d in enumerate(dims) if anchors[d]["mechanism"] == "chem"]
    for b in range(B):
        idx = rng.integers(0, n, n)
        m = _make_model(chosen, best_nc if chosen == "pls" else None)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m.fit(X[idx], Z[idx])
            zh = m.predict(X)
        # 标定层重拟合（化学切点全重算；统计锚单起点快拟合；回退闭式）
        knots_b, stat_b = {}, {}
        for j in chem_idx:
            a = anchors[dims[j]]
            oav = np.asarray(a["oav"], dtype=float)
            mask = np.isfinite(oav[idx]) & (oav[idx] > 0)
            k = (solve_knots(Z[idx, j][mask], np.log(oav[idx][mask]))
                 if mask.sum() >= 3 else None)
            knots_b[j] = k
        for j, d in enumerate(dims):
            if anchors[d]["mechanism"] == "stat" or knots_b.get(j) is None:
                stat_b[j] = stat_anchor_fit(Z[idx, j], single_start=STAT_QUICK_START)
        for j, d in enumerate(dims):
            if anchors[d]["mechanism"] == "chem" and knots_b.get(j) is not None:
                s = piecewise_fuse(zh[:, j], knots_b[j])
            else:
                s = stat_anchor_apply(zh[:, j], stat_b[j])
            s_boot[b, :, j] = s
            lv_boot[b, :, j] = np.round(s).astype(np.int16)
        if verbose and (b + 1) % 200 == 0:
            print(f"[boot] {b + 1}/{B}")
    return dict(s_boot=s_boot, lv_boot=lv_boot)


def appendix_series(Xc: pd.DataFrame, d1: pd.DataFrame) -> pd.DataFrame:
    """附录维 A/F_acetaldehyde：纯化学锚定（官方阈值 50 mg/L，OAV_ref 两档）。"""
    thr = common.load_thresholds()
    lit, _ = common.load_lit_thresholds()
    oav, tagname = common.oav_series(Xc, "acetaldehyde", thr, lit)
    s10 = oav.map(lambda v: appendix_s(v, OAV_REF_MAIN)).to_numpy()
    s100 = oav.map(lambda v: appendix_s(v, OAV_REF_ALT)).to_numpy()
    out = pd.DataFrame({"beer": d1["beer"].to_numpy()})
    for dim in APPENDIX_DIMS:
        lv = np.round(s10).astype(int)
        out[f"{dim}_等级"] = lv
        out[f"{dim}_s_hat"] = s10
        out[f"{dim}_ci_lo"] = np.round(np.minimum(s10, s100)).astype(int)
        out[f"{dim}_ci_hi"] = np.round(np.maximum(s10, s100)).astype(int)
        out[f"{dim}_note"] = ("附录维：纯化学锚定（acetaldehyde 官方阈值 50 mg/L，"
                              f"OAV={tagname}；区间=OAV_ref∈{{10,100}} 两档，"
                              "非抽样区间，降置信）")
    return out


# ---------------------------------------------------------------------------
# 层 3：验证族（规格 §3.6）
# ---------------------------------------------------------------------------
def v3_structure(levels: np.ndarray, d5: pd.DataFrame, dims: list[str]) -> dict:
    """V3：重建等级维度间相关结构 vs 5.csv（经桥接表对齐，上三角 Spearman）。"""
    br = pd.read_csv(common.BRIDGE_CSV, encoding="utf-8-sig")
    b5 = br[br["来源表"] == "5.csv"]
    long2dim = dict(zip(b5["原始名称"], b5["桥接目标代码"]))
    dims_set = set(dims)
    use_longs = [lg for lg in d5.index if long2dim.get(lg) in dims_set]
    use_dims = [long2dim[lg] for lg in use_longs]
    idx = [dims.index(d) for d in use_dims]
    rho_re = np.asarray(pd.DataFrame(levels[:, idx]).corr(method="spearman"))
    rho_of = d5.loc[use_longs, use_longs].to_numpy(dtype=float)
    ii, jj = np.triu_indices(len(use_dims), k=1)
    v_re = rho_re[ii, jj]
    v_of = rho_of[ii, jj]
    ok = np.isfinite(v_re) & np.isfinite(v_of)
    pairs = (ii[ok], jj[ok], use_dims)
    val = stats.spearmanr(v_re[ok], v_of[ok]).statistic
    return dict(value=float(val), n_pairs=int(ok.sum()), n_dims=len(use_dims),
                pairs=pairs, v_re=v_re[ok], v_of=v_of[ok],
                dim_i=[use_dims[i] for i in ii[ok]],
                dim_k=[use_dims[j] for j in jj[ok]])


def v5_surface(levels: np.ndarray, beer: pd.Series, style_of: pd.Series,
               dims: list[str]) -> dict:
    """V5 风格表面效度：5 风格×8 关键维中位等级 + 方向性期望满足率。

    期望（操作化定义，报告披露）：Kriek/Lambic 的 lactic、acetic 高于其余三风格
    中位；Lambic barnyard 不低于其余三风格中位；Tripel alcohol、sweetness 高于
    其余三风格中位；Pils/Lager clove 不高于其余三风格中位。
    """
    styles = ["Tripel", "Kriek", "Lambic", "Pils/Lager", "Blond"]
    key_dims = ["alcohol", "sweetness", "bitternes", "lactic", "acetic",
                "barnyard", "clove", "coriander"]
    L = pd.DataFrame(levels, columns=dims)
    L["style"] = style_of.to_numpy()
    med = pd.DataFrame({s: L[L["style"] == s][key_dims].median() for s in styles}).T
    others = {"Tripel": ["Kriek", "Lambic", "Pils/Lager", "Blond"],
              "Kriek": ["Tripel", "Lambic", "Pils/Lager", "Blond"],
              "Lambic": ["Tripel", "Kriek", "Pils/Lager", "Blond"],
              "Pils/Lager": ["Tripel", "Kriek", "Lambic", "Blond"],
              "Blond": ["Tripel", "Kriek", "Lambic", "Pils/Lager"]}
    expects = [
        ("Lambic", "lactic", "gt"), ("Kriek", "lactic", "gt"),
        ("Lambic", "acetic", "gt"), ("Kriek", "acetic", "gt"),
        ("Lambic", "barnyard", "ge"), ("Tripel", "alcohol", "gt"),
        ("Tripel", "sweetness", "gt"), ("Pils/Lager", "clove", "le"),
    ]
    sat = 0
    for st, dm, op in expects:
        om = float(med.loc[others[st], dm].median())
        v = float(med.loc[st, dm])
        sat += int((v > om) if op == "gt" else (v >= om) if op == "ge" else (v <= om))
    return dict(matrix=med, satisfied=sat, total=len(expects), styles=styles,
                key_dims=key_dims)


def run_pipeline(verbose: bool = True) -> dict:
    """Q1 主入口：层 0 → 锚定 → 层 2 → 内部件 + S1/S2/F4 + 验证族(V)。"""
    d1, d4, d5, d6, d7 = common.load_raw()
    dims = common.sensory_dims(d4)
    Z = d4[dims].to_numpy(dtype=float)
    beer = d4["beer"]
    style_of = d1["tasting_category_fine"]
    Xn, Xc = common.feature_space(d1)

    # 层 0
    l0 = layer0_evaluate(Xn, Z, verbose)
    bridge_r2 = bridge_ablation(Xn, Z, d7)
    paper_gb = load_s3_paper_gb(dims)

    # 层 1 / 1'
    anchors = build_anchors(Xc, Z, dims, verbose=verbose)

    # 层 2 点估计 + bootstrap
    s_hat = calibrate(l0["zhat"], anchors, dims)
    levels = np.round(s_hat).astype(int)
    boot = bootstrap_interval(Xn, Z, anchors, dims, l0["chosen"], l0["best_nc"],
                              B=1000, verbose=verbose)
    lo = np.percentile(boot["s_boot"], 2.5, axis=0)
    hi = np.percentile(boot["s_boot"], 97.5, axis=0)
    ci_lo = np.round(lo).astype(int)
    ci_hi = np.round(hi).astype(int)

    # 内部三列组（50 维 + 附录维）
    internal = pd.DataFrame({"beer": beer.to_numpy()})
    for j, d in enumerate(dims):
        internal[f"{d}_等级"] = levels[:, j]
        internal[f"{d}_s_hat"] = s_hat[:, j]
        internal[f"{d}_ci_lo"] = ci_lo[:, j]
        internal[f"{d}_ci_hi"] = ci_hi[:, j]
    appendix = appendix_series(Xc, d1)
    internal = internal.merge(appendix, on="beer", how="inner")
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    internal_path = common.RESULTS / "问题1_内部_三列组.csv"
    internal.to_csv(internal_path, index=False, encoding="utf-8-sig")
    if verbose:
        print(f"[q1] 内部件 {internal.shape} → {internal_path.name}")

    # figures_data：S1 / S2 / F4
    figd = common.FIGDATA
    figd.mkdir(parents=True, exist_ok=True)
    fin = l0["final"]
    s1 = pd.DataFrame({
        "dim": dims,
        "pls_r2": fin["pls"]["r2"], "pls_rho": fin["pls"]["rho"],
        "ridge_r2": fin["ridge"]["r2"], "enet_r2": fin["enet"]["r2"],
        "bridge_r2_insample": bridge_r2, "paper_GB": paper_gb.to_numpy(),
    })
    s1.to_csv(figd / "S1_层0逐维性能对S3.csv", index=False, encoding="utf-8-sig")
    widths = ci_hi - ci_lo
    s2 = pd.DataFrame({
        "dim": dims, "median_width": np.median(widths, axis=0),
        "p_le2": (widths <= 2).mean(axis=0),
    })
    s2.to_csv(figd / "S2_区间信息量.csv", index=False, encoding="utf-8-sig")
    f4_rows = []
    for d in dims:
        a = anchors[d]
        f4_rows.append(dict(
            dim=d, kind=a["kind"] if a["kind"] else "统计锚", compound=a["compound"],
            basis=a["basis"], rho=a["rho"], grade=a["grade"] or "统计锚（无锚兜底）",
            mu_stat=a["stat"]["mu"], sigma_stat=a["stat"]["sigma"],
            eps0=a["stat"]["eps0"]))
    pd.DataFrame(f4_rows).to_csv(figd / "F4_锚定分级表.csv", index=False,
                                 encoding="utf-8-sig")

    # 层 3 验证族
    lv_point = levels
    flip = (boot["lv_boot"] != lv_point[None, :, :])
    v2 = float(flip.mean())
    absd = np.abs(boot["lv_boot"] - lv_point[None, :, :])
    v2b = float((absd >= 2).mean())
    v2c = int(absd.max())
    # V1 化学 vs 统计机制（二次加权 κ，共享 ẑ 输入）
    kappas = {}
    for j, d in enumerate(dims):
        if anchors[d]["mechanism"] != "chem":
            continue
        lv_chem = np.round(piecewise_fuse(l0["zhat"][:, j], anchors[d]["knots"])).astype(int)
        lv_stat = np.round(stat_anchor_apply(l0["zhat"][:, j], anchors[d]["stat"])).astype(int)
        kappas[d] = weighted_kappa(lv_chem, lv_stat)
    # V1b 锚定 ρ bootstrap 95% CI（200 次）
    rng_v1b = np.random.default_rng(common.seed_of(V1B_EXP, V1B_SUB))
    chem_rows = [(j, np.asarray(anchors[d]["oav"], dtype=float))
                 for j, d in enumerate(dims) if anchors[d]["mechanism"] == "chem"]
    n = len(Z)
    boot_rho = np.empty((V1B_BOOTSTRAP, len(chem_rows)))
    for b in range(V1B_BOOTSTRAP):
        idx = rng_v1b.integers(0, n, n)
        for k, (j, oav) in enumerate(chem_rows):
            boot_rho[b, k] = stats.spearmanr(oav[idx], Z[idx, j]).statistic
    v1b_ci = {dims[j]: [float(np.percentile(boot_rho[:, k], 2.5)),
                        float(np.percentile(boot_rho[:, k], 97.5))]
              for k, (j, _) in enumerate(chem_rows)}
    # V3
    v3 = v3_structure(lv_point, d5, dims)
    # V5
    v5 = v5_surface(lv_point, beer, style_of, dims)
    # V6
    med_w = float(np.median(widths))
    p_le2 = float((widths <= 2).mean())
    n_chem = sum(1 for a in anchors.values() if a["mechanism"] == "chem")

    v_json = {
        "n_chem_anchor": int(n_chem),
        "n_stat_anchor": int(len(dims) - n_chem),
        "V1_化学vs统计_加权κ_均值": float(np.nanmean(list(kappas.values()))),
        "V1_可计算维数": len(kappas),
        "V2_等级翻转率": v2,
        "V2b_跳级率_|d|>=2": v2b,
        "V2c_最大跳级": v2c,
        "V1b_锚定ρ_CI": {"n_boot": V1B_BOOTSTRAP, "逐维": v1b_ci,
                          "均值CI": [float(np.nanmean(boot_rho[:, k]) ) for k in range(len(chem_rows))],
                          "均值CI_95": [float(np.percentile(np.nanmean(boot_rho, axis=1), 2.5)),
                                         float(np.percentile(np.nanmean(boot_rho, axis=1), 97.5))]},
        "V3_结构相关vs5csv": float(v3["value"]),
        "V3_对齐维数_对数": [v3["n_dims"], v3["n_pairs"]],
        "V5_表面效度": {"期望满足": f"{v5['satisfied']}/{v5['total']}",
                         "关键维中位等级矩阵": {st: {dm: float(v5["matrix"].loc[st, dm])
                                                      for dm in v5["key_dims"]}
                                                for st in v5["styles"]}},
        "V6_区间中位宽度": med_w,
        "V6_宽度≤2占比": p_le2,
    }
    with open(common.RESULTS / "问题1_验证族.json", "w", encoding="utf-8") as f:
        json.dump(v_json, f, ensure_ascii=False, indent=1)

    # §3.8 锚点自检（打印，禁止改数凑锚）
    dist = np.bincount(lv_point.ravel(), minlength=7)
    checks = [
        ("ENet CV R²", fin["enet"]["mean_r2"], 0.167, 0.02),
        ("PLS CV R²", fin["pls"]["mean_r2"], 0.113, 0.02),
        ("Ridge CV R²", fin["ridge"]["mean_r2"], -0.017, 0.02),
        ("paper GB 均值", float(np.nanmean(paper_gb)), 0.189, 0.02),
        ("化学锚维数", n_chem, 25, 0),
        ("统计锚维数", len(dims) - n_chem, 25, 0),
        ("V3", v3["value"], 0.805, 0.02),
        ("V2", v2, 0.316, 0.02),
        ("V2b", v2b, 0.086, 0.02),
        ("V1 κ", v_json["V1_化学vs统计_加权κ_均值"], 0.128, 0.02),
        ("区间中位宽", med_w, 2.0, 0.02),
    ]
    print("=== §3.8 锚点自检（实测 vs 预期）===")
    for nm, got, exp, tol in checks:
        flag = "OK" if abs(got - exp) <= tol else "超差"
        print(f"  {nm}: {got:.4f} vs {exp} [{flag}]")
    print(f"  等级分布: {dist.tolist()} vs [2109,1048,1436,1495,1062,2506,2844] "
          f"(和={int(dist.sum())})")
    print(f"  V3 对齐: {v3['n_dims']} 维 / {v3['n_pairs']} 对（规格 903 对）")
    print(f"  V5 期望满足: {v5['satisfied']}/{v5['total']}")

    return dict(internal=internal, anchors=anchors, l0=l0, boot=boot,
                levels=levels, s_hat=s_hat, ci_lo=ci_lo, ci_hi=ci_hi,
                v3=v3, v5=v5, v_json=v_json, dims=dims, dist=dist)


if __name__ == "__main__":
    run_pipeline()

