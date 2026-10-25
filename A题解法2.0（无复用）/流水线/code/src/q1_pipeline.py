# -*- coding: utf-8 -*-
"""q1_pipeline.py —— 问题 1 主管线 + Q1/Q3 公共算法库（MOD-02）。

层 0 化学重建 → 层 1 统计锚 MLE → 层 1' 化学锚（语义直锚+类OAV+ζ 反解+断链回退）
→ 层 2 融合与 bootstrap 区间 → 验证族 V1–V6 → 落盘内部件与 figures_data 三契约件。
本模块同时是算法库：q1_deepen 与 q3_pipeline 以 import 复用（函数签名即内部契约）。
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd
from scipy import optimize, stats

import common

# ===========================================================================
# 层 1 统计锚（规格 §3.3，R04/R05/R06）
# ===========================================================================
def z_atom_estimate(z: np.ndarray) -> float:
    """[min(z),Q40(z)] 等宽 24 bin，计数最大 bin 中点；平局取 z 较小侧 bin（R05）。"""
    z = np.asarray(z, dtype=float)
    lo = float(np.min(z))
    hi = float(np.percentile(z, 40))
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
        return lo  # 域宽度 0 的防御式：单点峰
    counts, edges = np.histogram(z, bins=24, range=(lo, hi))
    k = int(np.argmax(counts))  # argmax 首现=最小 z 侧 → 平局规则
    return float(0.5 * (edges[k] + edges[k + 1]))


def _mix_density(s: np.ndarray, sigma: float, alpha: float, beta: float,
                 eps0: float) -> np.ndarray:
    """f(s̃)=ε₀·N(s̃;0,0.35²)+(1−ε₀)·Beta(s̃/6;α,β)/6（R04）。"""
    s = np.clip(s, 0.0, 6.0)  # s̃∉[0,6] 按 clip 后位置取密度、不重归一
    norm_part = eps0 * stats.norm.pdf(s, 0.0, 0.35)
    beta_part = np.zeros_like(s)
    mask = (s > 0.0) & (s < 6.0)
    if np.any(mask):
        beta_part[mask] = (1.0 - eps0) * stats.beta.pdf(
            s[mask] / 6.0, alpha, beta) / 6.0
    # s==0 或 s==6 处 Beta 密度按端点极限取（α,β bounds 内有限；α=β=2 时端点为 0）
    return norm_part + beta_part


def _neg_logL(free: np.ndarray, z: np.ndarray, z_atom: float) -> float:
    sigma, alpha, beta, eps0 = free
    mu = -sigma * z_atom                       # 约束 μ=−σ·z_atom
    s_lin = mu + sigma * z                     # 未截断线性值
    dens = _mix_density(s_lin, sigma, alpha, beta, eps0)
    # 雅可比：s̃=μ+σz ⇒ ds̃/dz=σ ⇒ z 尺度密度 g(z)=f(s̃)·σ。
    # 【偏离登记】R04 字面 "f(s̃)/σ" 方向相反：实测按 /σ 必然坍缩到 σ=下界 0.05
    # （全质量贴原子 f(0)≈ε₀·1.14、除以小 σ 似然 654 vs 真参数 −530，统计锚层整体失效），
    # 与 R06 退化条款/D6"简版已证无障碍"矛盾；按变量替换正确方向 f·σ 实现。
    lik = dens * sigma
    lik = np.maximum(lik, 1e-300)
    return -float(np.sum(np.log(lik)))


_BOUNDS = [(0.05, 10.0), (0.5, 50.0), (0.5, 50.0), (1e-3, 0.6)]
_BOUNDS_ARR = np.array(_BOUNDS, dtype=float)


def stat_anchor_mle(z: np.ndarray, starts: tuple = (0.5, 1.0, 2.0)) -> dict:
    """混合密度 MLE（多起点 L-BFGS-B 取 logL 最大）+ R06 退化闭式回退。

    正确 logL = Σ log f(s̃) + n·log σ（s̃=μ+σz ⇒ ds̃/dz=σ）。
    【补裁-06 终裁】D1-R04 字面 "f(s̃)/σ" 为勘误（D9 解析+数值双证：/σ 必致 σ→
    下界 0.05 的普适坍缩）；本实现按 ×σ（雅可比正确方向）维持。
    -> {sigma,mu,alpha,beta,eps0,degenerate,z_atom}
    """
    z = np.asarray(z, dtype=float)
    z_atom = z_atom_estimate(z)
    best = None
    for s0 in starts:
        init = np.array([s0, 2.0, 2.0, 0.2])   # 副初值 α=β=2、ε₀=0.2 固定（R04）
        res = optimize.minimize(_neg_logL, init, args=(z, z_atom),
                                method="L-BFGS-B", bounds=_BOUNDS)
        cand = (float(res.fun), s0, res.x)
        if best is None or cand[0] < best[0] - 1e-12:   # logL 并列取起点序前者
            best = cand
    _, _, xf = best
    sigma, alpha, beta, eps0 = (float(v) for v in xf)
    mu = -sigma * z_atom
    degenerate = False
    if float(np.median(mu + sigma * z)) > 4.5:          # R06：clip 前线性值中位
        degenerate = True
        sigma = 6.0 / (float(np.max(z)) - float(np.min(z)))
        mu = -sigma * z_atom                             # μ 以新 σ 重解
    return {"sigma": sigma, "mu": mu, "alpha": alpha, "beta": beta,
            "eps0": eps0, "degenerate": degenerate, "z_atom": z_atom}


def stat_anchor_apply(z: np.ndarray, params: dict) -> np.ndarray:
    """ŝ=clip(μ+σz, 0, 6)。"""
    return np.clip(params["mu"] + params["sigma"] * np.asarray(z, dtype=float), 0.0, 6.0)


# ===========================================================================
# 层 1' 化学锚：ζ 反解（规格 §3.4，R09 + D6-P1 预检）
# ===========================================================================
ZETA_PRECHECK = np.log(10.0) / 6.0   # ≈0.3838（域必要条件，cheap-first）
OAV_REF_DEFAULT = 10.0


def solve_zeta(z: np.ndarray, ln_oav: np.ndarray,
               oav_ref: float = OAV_REF_DEFAULT) -> dict:
    """OLS lnOAV~z（含截距）→ ζ_ℓ=(ln o_ℓ−β₀)/β₁；排序后校验（有限/跨度>0/域±3）。

    预检：|β₁|≥ln10/6 才继续（D6-P1）。失效 → {"ok": False, "reason": ...}。
    """
    z = np.asarray(z, dtype=float)
    ln_oav = np.asarray(ln_oav, dtype=float)
    X = np.column_stack([np.ones_like(z), z])
    coef, *_ = np.linalg.lstsq(X, ln_oav, rcond=None)
    beta0, beta1 = float(coef[0]), float(coef[1])
    if not np.isfinite(beta1) or abs(beta1) < ZETA_PRECHECK:
        return {"ok": False, "reason": f"预检|β1|={abs(beta1):.4f}<ln10/6≈{ZETA_PRECHECK:.4f}",
                "beta0": beta0, "beta1": beta1}
    ell = np.arange(1, 7)
    o_l = np.power(oav_ref, (ell - 1) / 5.0)      # OAV=1 锚 1 级下界、OAV_ref 锚 6 级
    zeta = (np.log(o_l) - beta0) / beta1
    zeta_sorted = np.sort(zeta)
    if not np.all(np.isfinite(zeta_sorted)):
        return {"ok": False, "reason": "切点非有限（平凡退化）", "beta0": beta0, "beta1": beta1}
    if zeta_sorted[-1] - zeta_sorted[0] <= 0:
        return {"ok": False, "reason": "切点跨度≤0（切点相等）", "beta0": beta0, "beta1": beta1}
    if np.max(np.abs(zeta_sorted)) > 3.0:
        return {"ok": False, "reason": f"域±3校验失败（max|ζ|={np.max(np.abs(zeta_sorted)):.3f}）",
                "beta0": beta0, "beta1": beta1}
    return {"ok": True, "beta0": beta0, "beta1": beta1, "zeta": zeta}


# ===========================================================================
# 层 1' 化学锚（规格 §3.4，R07/R08/R09/Z03/D6-P1）
# ===========================================================================
# 12 维语义直锚固定映射（R08/F2，禁 argmax；Z03：alcohol 官方 1.757 v/v 直锚）
DIRECT_ANCHOR: dict[str, str] = {
    "bitternes": "bitterness",
    "X4vg": "X4VG",
    "lactic": "lactic_acid.mg.L.",
    "acetic": "acetic_acid.g.L.",
    "alcohol": "ethanol..v.v.",
    "coriander": "linalool",
    "metallic": "iron",
    "orange": "limonene",            # R-200 文献档2-b
    "clove": "limonene",             # 备选 eugenol-40（文献档2-b）
    "dms": "DMS",
    "diacetyl": "X2.3.butanedione",
    "t2n": "X.E..2.nonenal",         # 文献档2-a 0.05 μg/L；预期断链仍先算 ρ
}
# 直锚备选链（首选列无阈值时顺次回退）
_DIRECT_BACKUP = {"clove": ["limonene", "eugenol"]}
# 余 8 维（R08/F2：不入类 OAV 候选、直接统计锚）
STAT_DIMS_8 = ["acidity", "aftertaste", "barnyard", "body",
               "co2", "overall", "sweetness", "stale_hops"]
# blend 30 维类映射（R08 固定：esters→Yeast、hops→Hops、malt→Malt）


def _build_blend_map(dims=None) -> dict[str, str]:
    if dims is None:
        dims = common.sensory_dims()
    bm = {}
    for d in dims:
        if d in DIRECT_ANCHOR or d in STAT_DIMS_8:
            continue
        if "_esters" in d:
            bm[d] = "Yeast"
        elif "_hops" in d:
            bm[d] = "Hops"
        elif "_malt" in d:
            bm[d] = "Malt"
        else:
            raise RuntimeError(f"[停机·R08] 50 维闭合失败：未归类 blend 维 {d}")
    return bm


BLEND_MAP: dict[str, str] = _build_blend_map()
ORIGIN_PATH = os.path.join(common.DERIVED, "中间档", "origin映射_S1到1csv.csv")


def _class_oav_members(origin_path: str | None = None) -> dict[str, list[str]]:
    """类 OAV 成员=该 origin 主类（R08 类=Origin_main）231 列中有官方阈值者。"""
    org = pd.read_csv(origin_path or ORIGIN_PATH, encoding="utf-8-sig")
    thr_fields = set(common.load_thresholds())
    org = org[org["compound_1csv"].isin(thr_fields)]
    members: dict[str, list[str]] = {}
    for _, r in org.iterrows():
        members.setdefault(str(r["origin_main"]), []).append(str(r["compound_1csv"]))
    for k in ("Yeast", "Hops", "Malt"):
        if k not in members or not members[k]:
            raise RuntimeError(f"[停机·MOD-02§三] origin 类 {k} 无官方阈值成员（补档缺失？）")
    return members


def anchor_rho(z: np.ndarray, oav: pd.Series) -> float:
    """R07：ρ=Spearman(z_dim, 锚量 OAV)（lnOAV 单调等价；ζ 回归用 lnOAV）。"""
    r = stats.spearmanr(np.asarray(z, dtype=float), np.asarray(oav, dtype=float))
    rho = float(r.statistic)
    return rho if np.isfinite(rho) else float("nan")


def resolve_anchor_oav(dim: str, Xc: pd.DataFrame, thr: dict, lit: dict
                       ) -> tuple[pd.Series, str]:
    """直锚维的锚化合物 OAV（官方档1→文献档2；备选链回退）。"""
    cands = _DIRECT_BACKUP.get(dim, [DIRECT_ANCHOR[dim]])
    last_err = None
    for col in cands:
        if col in thr or col in lit:
            return common.oav_series(Xc, col, thr, lit)
        last_err = col
    raise KeyError(f"[停机·q1 前置] 直锚维 {dim} 候选 {cands} 均无阈值（最后尝试 {last_err}）")


def class_oav(cls: str, Xc: pd.DataFrame, thr: dict, lit: dict,
              members: dict[str, list[str]] | None = None) -> tuple[pd.Series, str]:
    """类 OAV=该类内有官方阈值成员的 OAV 取 max 聚合（R08）。"""
    if members is None:
        members = _class_oav_members()
    cols = [c for c in members.get(cls, []) if c in Xc.columns]
    if not cols:
        raise RuntimeError(f"[停机·R08] 类 {cls} 无可算 OAV 成员")
    oavs = []
    labels = []
    for c in cols:
        o, lab = common.oav_series(Xc, c, thr, lit)
        oavs.append(o.to_numpy())
        labels.append(lab)
    return pd.Series(np.max(np.vstack(oavs), axis=0), index=Xc.index,
                     name=cls), f"类OAV-max({cls},{len(cols)}成员)"


# 置信标注值域（R15 逐字）
NOTE_TIER1 = "一级锚"
NOTE_TIER2 = "二级锚"
NOTE_STAT = "统计锚"
NOTE_BROKEN = "断链-统计锚"
APPENDIX_NOTE = "附录维：纯化学锚定降置信"

CHEMICAL_ANCHOR_TYPES = {"语义直锚-一级", "语义直锚-二级", "类OAV-一级", "类OAV-二级"}


def anchoring_tiers(Xc: pd.DataFrame | None = None, z: pd.DataFrame | None = None,
                    thr: dict | None = None, lit: dict | None = None,
                    oav_ref: float = OAV_REF_DEFAULT) -> pd.DataFrame:
    """逐维 50 行锚定决策表（R07/R08 分级 + D6-P1 预检 + R09 校验链 + 断链回退）。

    列：维度, 锚型, 锚定对象, ρ, 置信标注, ζ校验, 最终路径
    """
    if Xc is None or z is None:
        d1, d4, *_ = common.load_raw()
        if Xc is None:
            Xc = common.feature_space(d1)[1]
        if z is None:
            z = d4[common.sensory_dims()]
    if thr is None:
        thr = common.load_thresholds()
    if lit is None:
        lit = common.load_lit_thresholds()[0]
    members = _class_oav_members()
    rows = []
    for dim in z.columns:
        zv = z[dim].to_numpy(dtype=float)
        if dim in DIRECT_ANCHOR or dim in BLEND_MAP:
            oav = anchor_oav_series(dim, Xc, thr, lit, members)
            dec = _decide_dim(dim, zv, oav.to_numpy(dtype=float), oav_ref)
        else:
            dec = _decide_dim(dim, zv, np.array([]), oav_ref)
        dec["维度"] = dim
        rows.append(dec)
    cols = ["维度", "锚型", "锚定对象", "ρ", "置信标注", "ζ校验", "最终路径"]
    return pd.DataFrame(rows)[cols]


def _decide_dim(dim: str, zv: np.ndarray, oav: np.ndarray, oav_ref: float) -> dict:
    """单维锚定决策：R07 ρ 分档 + D6-P1 预检 + R09 校验链（tiers/bootstrap 共用）。

    -> {锚型, 锚定对象, ρ, 置信标注, zeta(None 或 6 切点), ζ校验, 最终路径}
    """
    if dim in DIRECT_ANCHOR:
        base, anchor_obj = "语义直锚", DIRECT_ANCHOR[dim]
    elif dim in BLEND_MAP:
        base, anchor_obj = "类OAV", BLEND_MAP[dim]
    else:
        return {"锚型": "统计锚", "锚定对象": None, "ρ": float("nan"),
                "置信标注": NOTE_STAT, "zeta": None, "ζ校验": "不适用",
                "最终路径": "统计锚"}
    rho = anchor_rho(zv, oav)
    if not np.isfinite(rho) or rho < 0.10:
        anchor_type = "断链" if base == "语义直锚" else "类OAV回退"
        return {"锚型": anchor_type, "锚定对象": anchor_obj, "ρ": rho,
                "置信标注": NOTE_BROKEN if base == "语义直锚" else NOTE_STAT,
                "zeta": None, "ζ校验": "不适用(ρ<0.10)", "最终路径": "统计锚"}
    grade = "一级" if rho >= 0.30 else "二级"
    zres = solve_zeta(zv, np.log(np.asarray(oav, dtype=float)), oav_ref=oav_ref)
    if zres["ok"]:
        return {"锚型": f"{base}-{grade}", "锚定对象": anchor_obj, "ρ": rho,
                "置信标注": NOTE_TIER1 if grade == "一级" else NOTE_TIER2,
                "zeta": np.asarray(zres["zeta"], dtype=float), "ζ校验": "ok",
                "最终路径": "化学锚"}
    suffix = "断链" if base == "语义直锚" else "类OAV回退"
    return {"锚型": f"{base}-{grade}(ζ失效→{suffix})", "锚定对象": anchor_obj,
            "ρ": rho, "置信标注": NOTE_STAT, "zeta": None,
            "ζ校验": zres["reason"], "最终路径": "统计锚"}


def anchor_oav_series(dim: str, Xc: pd.DataFrame, thr: dict, lit: dict,
                      members: dict[str, list[str]] | None = None) -> pd.Series:
    """维度的锚量 OAV（直锚化合物 / blend 类 OAV-max；统计 8 维无，调用方防）。"""
    if members is None:
        members = _class_oav_members()
    if dim in DIRECT_ANCHOR:
        oav, _ = resolve_anchor_oav(dim, Xc, thr, lit)
        return oav
    if dim in BLEND_MAP:
        oav, _ = class_oav(BLEND_MAP[dim], Xc, thr, lit, members)
        return oav
    raise KeyError(f"[停机·q1 前置] 维度 {dim} 无锚量（统计 8 维不适用）")



def export_f4(tiers: pd.DataFrame, out_path: str | None = None) -> pd.DataFrame:
    """F4_锚定分级表（figures_data 契约件；附加 ζ 披露列，MOD-02 §八）。"""
    out = out_path or os.path.join(common.FIGDATA, "F4_锚定分级表.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tiers.to_csv(out, index=False, encoding="utf-8-sig")
    return tiers


# ===========================================================================
# 附录维（规格 §3.7 层②）
# ===========================================================================
def appendix_dims(X_conc: pd.DataFrame, thr: dict, lit: dict,
                  oav_ref: float = OAV_REF_DEFAULT) -> pd.DataFrame:
    """A/F_acetaldehyde：ŝ=clip(1+5·log10(OAV)/log10(OAV_ref),0,6)；
    区间=OAV_ref∈{10,100} 两档非抽样区间（降置信）。"""
    oav, _ = common.oav_series(X_conc, "acetaldehyde", thr, lit)
    lo_ref, hi_ref = min(oav_ref, 100.0), max(oav_ref, 100.0)
    s_lo = np.clip(1 + 5 * np.log10(oav.to_numpy()) / np.log10(lo_ref), 0, 6)
    s_hi = np.clip(1 + 5 * np.log10(oav.to_numpy()) / np.log10(hi_ref), 0, 6)
    s_main = s_lo if oav_ref == lo_ref else s_hi
    ci_lo = to_grade(np.minimum(s_lo, s_hi))
    ci_hi = to_grade(np.maximum(s_lo, s_hi))
    out = {}
    for pre in ("A", "F"):
        out[f"{pre}_acetaldehyde_等级"] = to_grade(s_main)
        out[f"{pre}_acetaldehyde_s_hat"] = s_main
        out[f"{pre}_acetaldehyde_ci_lo"] = ci_lo
        out[f"{pre}_acetaldehyde_ci_hi"] = ci_hi
        out[f"{pre}_acetaldehyde_note"] = APPENDIX_NOTE
    return pd.DataFrame(out, index=X_conc.index)



# ===========================================================================
# 层 2 融合与取整（规格 §3.5，R10/R11）
# ===========================================================================
def zeta_cutpoints(ln_oav: np.ndarray, z: np.ndarray,
                   oav_ref: float = OAV_REF_DEFAULT) -> np.ndarray:
    """切点公式直算（不跑校验门，D1 敏感性换 ref 用）：ζ_ℓ=(ln o_ℓ−β₀)/β₁，ℓ=1..6。"""
    z = np.asarray(z, dtype=float)
    X = np.column_stack([np.ones_like(z), z])
    coef, *_ = np.linalg.lstsq(X, np.asarray(ln_oav, dtype=float), rcond=None)
    beta0, beta1 = float(coef[0]), float(coef[1])
    ell = np.arange(1, 7)
    o_l = np.power(oav_ref, (ell - 1) / 5.0)
    return (np.log(o_l) - beta0) / beta1


def fuse_chemical(z: np.ndarray, zeta: np.ndarray) -> np.ndarray:
    """分段线性 g：结点 (ζ_ℓ, ℓ−0.5) ℓ=1..6；域外按首/末段斜率外推再 clip[0,6]（R10）。

    结点按 ζ 排序（保持 (ζ_ℓ,ℓ−0.5) 配对），方向由数据决定（β₁<0 时递减）。
    """
    z = np.asarray(z, dtype=float)
    pairs = sorted(zip(np.asarray(zeta, dtype=float),
                       [0.5, 1.5, 2.5, 3.5, 4.5, 5.5]))
    xs = np.array([p[0] for p in pairs])
    ys = np.array([p[1] for p in pairs])
    out = np.interp(z, xs, ys)                     # 内部插值；np.interp 域外钳位
    slope_first = (ys[1] - ys[0]) / (xs[1] - xs[0])
    slope_last = (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
    left = z < xs[0]
    right = z > xs[-1]
    out[left] = ys[0] + slope_first * (z[left] - xs[0])
    out[right] = ys[-1] + slope_last * (z[right] - xs[-1])
    return np.clip(out, 0.0, 6.0)


def to_grade(s_hat: np.ndarray) -> np.ndarray:
    """等级=round(ŝ)（numpy 默认 banker's；ℓ−0.5 边界归偶，R11）。"""
    return np.round(np.asarray(s_hat, dtype=float)).astype(np.int64)


# ===========================================================================
# 层 0 化学重建（规格 §3.2，R02；7.csv 路径消融 R03）
# ===========================================================================
PLS_CANDIDATES = (3, 5, 8, 10, 15, 25)
S3_PATH = os.path.join(common.DERIVED, "中间档", "S3基线_GradientBoost.csv")


def _make_candidate(name: str):
    from sklearn.cross_decomposition import PLSRegression
    from sklearn.linear_model import MultiTaskElasticNet, Ridge
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    if name == "Ridge":
        return Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=100))])
    if name == "ENet":
        return Pipeline([("sc", StandardScaler()),
                         ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5,
                                                   max_iter=5000))])
    k = int(name.split("(")[1].rstrip(")"))
    return Pipeline([("sc", StandardScaler()), ("m", PLSRegression(n_components=k))])


def _fold_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, np.ndarray, float]:
    """逐折：R²=50 维算术均值（R02）；另回逐维 R² 与逐维 Spearman 均值（仅报告）。"""
    from sklearn.metrics import r2_score
    r2_dims = r2_score(y_true, y_pred, multioutput="raw_values")
    rhos = [stats.spearmanr(y_true[:, j], y_pred[:, j]).statistic
            for j in range(y_true.shape[1])]
    return float(np.mean(r2_dims)), r2_dims, float(np.nanmean(rhos))


def layer0_cv(X: pd.DataFrame, z: pd.DataFrame) -> dict:
    """三候选共享 RepeatedKFold(10×5, seed_of(1))，CV 均值 R² 择优（R02）。

    -> {"cv_table": DataFrame(候选×[R2_mean,ρ_mean]), "cv_per_dim": 维度×三族代表,
        "best": 名称, "model": 全数据重训最优模型}
    """
    from sklearn.model_selection import RepeatedKFold

    names = [f"PLS({k})" for k in PLS_CANDIDATES] + ["Ridge", "ENet"]
    rkf = RepeatedKFold(n_splits=10, n_repeats=5, random_state=common.seed_of(1))
    folds = list(rkf.split(X))
    Xa = X.to_numpy(dtype=float)
    za = z.to_numpy(dtype=float)
    r2_acc = {n: [] for n in names}
    rho_acc = {n: [] for n in names}
    per_dim_acc = {n: np.zeros(za.shape[1]) for n in names}
    for tr, te in folds:
        for n in names:
            m = _make_candidate(n)
            m.fit(Xa[tr], za[tr])
            pred = m.predict(Xa[te])
            if not np.isfinite(pred).all():
                raise RuntimeError(f"[停机·MOD-02§七] 层 0 候选 {n} 训练发散（NaN/inf）")
            r2m, r2_dims, rho = _fold_metrics(za[te], pred)
            r2_acc[n].append(r2m)
            rho_acc[n].append(rho)
            per_dim_acc[n] += r2_dims
    cv_table = pd.DataFrame(
        {"R2_mean": [float(np.mean(r2_acc[n])) for n in names],
         "ρ_mean": [float(np.mean(rho_acc[n])) for n in names]},
        index=names)
    n_folds = len(folds)
    # PLS 族内择优代表（R02）：代表族的逐维 R² 进 S1
    pls_rows = [n for n in names if n.startswith("PLS")]
    pls_best = max(pls_rows, key=lambda n: (np.mean(r2_acc[n]), -names.index(n)))
    cv_per_dim = pd.DataFrame(
        {"PLS": per_dim_acc[pls_best] / n_folds,
         "Ridge": per_dim_acc["Ridge"] / n_folds,
         "ENet": per_dim_acc["ENet"] / n_folds}, index=list(z.columns))
    best = max(names, key=lambda n: (np.mean(r2_acc[n]), -names.index(n)))
    model = _make_candidate(best)
    model.fit(Xa, za)
    if not np.isfinite(model.predict(Xa)).all():
        raise RuntimeError(f"[停机·MOD-02§七] 层 0 主模型 {best} 全数据重训发散")
    model._q1_z_cols = list(z.columns)
    return {"cv_table": cv_table, "cv_per_dim": cv_per_dim, "best": best,
            "model": model, "pls_best": pls_best}


def layer0_predict(model, X) -> pd.DataFrame:
    """ẑ（250×50，列=4.csv 维序）。"""
    pred = model.predict(X.to_numpy(dtype=float))
    return pd.DataFrame(pred, columns=getattr(model, "_q1_z_cols", None))


def baseline_vs_s3(cv_per_dim: pd.DataFrame, s3_path: str | None = None,
                   out_path: str | None = None,
                   main_model: str = "ENet") -> pd.DataFrame:
    """逐维 50 行：本模型逐维 CV R² vs S3 GradientBoost 基线（F5 锁定）；导 S1。"""
    s3 = pd.read_csv(s3_path or S3_PATH, encoding="utf-8-sig")
    s3 = s3[~s3["dim_4csv"].astype(str).str.startswith("#")]
    s3 = s3[s3["gb_r2"].notna()].set_index("dim_4csv")["gb_r2"]
    dims = list(cv_per_dim.index)
    missing = [d for d in dims if d not in s3.index]
    if missing:
        raise RuntimeError(f"[停机·MOD-02§三] S3 基线未覆盖维度: {missing}")
    tab = pd.DataFrame({
        "维度": dims,
        "ENet_R2": cv_per_dim.loc[dims, "ENet"].to_numpy(),
        "PLS_R2": cv_per_dim.loc[dims, "PLS"].to_numpy(),
        "Ridge_R2": cv_per_dim.loc[dims, "Ridge"].to_numpy(),
        "S3_GB_R2": s3.loc[dims].to_numpy(dtype=float),
        "主模型": main_model,
    })
    out = out_path or os.path.join(common.FIGDATA, "S1_层0逐维性能对S3.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tab.to_csv(out, index=False, encoding="utf-8-sig")
    return tab


def _normal_scores(mat: np.ndarray) -> np.ndarray:
    """u=(r−0.5)/n → Φ⁻¹（R21；平均秩，ties 同分）。"""
    from scipy.stats import norm, rankdata
    out = np.empty_like(mat, dtype=float)
    n = mat.shape[0]
    for j in range(mat.shape[1]):
        r = rankdata(mat[:, j], method="average")
        u = np.clip((r - 0.5) / n, 0.5 / n, 1 - 0.5 / n)
        out[:, j] = norm.ppf(u)
    return out


def path_ablation_7csv(d1: pd.DataFrame, d7: pd.DataFrame,
                       z: pd.DataFrame | None = None,
                       dd: pd.DataFrame | None = None) -> dict:
    """R03：7.csv 183 可用描述符 → 正态得分 → 两段 PLS(10) → 端到端样本内 R²。

    段1 正态得分(183)→X̂_norm(231)；段2 X̂_norm→ẑ(50)；两段监督样本均 n=250 全量、无留出。
    -> {"逐维R2": Series, "均值R2": float}
    """
    from sklearn.cross_decomposition import PLSRegression

    if z is None:
        z = common.load_raw()[1][common.sensory_dims()]
    desc_cols = [c for c in d7.columns if c not in common.ID_COLS]
    nan_all = [c for c in desc_cols if d7[c].isna().all()]
    usable = [c for c in desc_cols if c not in nan_all]
    if len(usable) != 183 and z.shape[1] == 50:
        raise RuntimeError(f"[停机·R03] 7.csv 可用描述符列 {len(usable)} ≠ 183")
    X_norm, _ = common.feature_space(d1 if dd is not None else None, dd)
    ns = _normal_scores(d7[usable].to_numpy(dtype=float))
    seg1 = PLSRegression(n_components=10)
    seg1.fit(ns, X_norm.to_numpy(dtype=float))          # 段1：n=250 全量监督
    X_hat = seg1.predict(ns)
    seg2 = PLSRegression(n_components=10)
    seg2.fit(X_norm.to_numpy(dtype=float),
             z.to_numpy(dtype=float))                    # 段2：n=250 全量监督
    z_hat = seg2.predict(X_hat)
    from sklearn.metrics import r2_score
    r2_dims = r2_score(z.to_numpy(dtype=float), z_hat, multioutput="raw_values")
    return {"逐维R2": pd.Series(r2_dims, index=list(z.columns), name="R2"),
            "均值R2": float(np.mean(r2_dims)),
            "n_usable": len(usable),
            "说明": "两段均 PLS(10)；监督样本 n=250 全量、无留出（R03 如实标注）"}



# ===========================================================================
# bootstrap 区间（规格 §3.5，R12）
# ===========================================================================
def bootstrap_intervals(X: pd.DataFrame, z: pd.DataFrame, B: int = 1000, *,
                        Xc: pd.DataFrame | None = None,
                        thr: dict | None = None, lit: dict | None = None,
                        tiers: pd.DataFrame | None = None,
                        best_arch: str = "ENet",
                        oav_ref: float = OAV_REF_DEFAULT,
                        verbose: bool = True) -> dict:
    """B 副本全链条重算（R12）：行重采样→层 0 重训→锚定分级/断链/z_atom 依副本重判
    →化学切点全重算→统计锚快拟合（单起点 σ=1，副初值同 R04）；单 rng seed_of(11,0)
    贯穿、维序=4.csv 列序。副本内校验失效的化学锚维按统计锚路径出等级并计数披露。

    -> {"ci_lo","ci_hi": DataFrame(250×50), "fallback_rate": dict, "grade_reps": ndarray}
    """
    if Xc is None:
        Xc = common.feature_space()[1]
    if thr is None:
        thr = common.load_thresholds()
    if lit is None:
        lit = common.load_lit_thresholds()[0]
    members = _class_oav_members()
    n = len(X)
    dims = list(z.columns)                              # 维序=4.csv 列序（R12）
    rng = np.random.default_rng(common.seed_of(11, 0))  # 单 rng 贯穿
    grade_reps = np.zeros((B, n, len(dims)), dtype=np.int64)
    full_chem = set()
    if tiers is not None:
        full_chem = set(tiers.loc[tiers["最终路径"] == "化学锚", "维度"])
    fallback_chem = {d: 0 for d in full_chem}           # 全量化学维的副本回退次数
    zeta_fail = {}                                      # 副本内 ρ 过门但 ζ 失效（披露）
    Xa = X.to_numpy(dtype=float)
    for b in range(B):
        idx = rng.integers(0, n, n)
        Xb, zb, Xcb = X.iloc[idx], z.iloc[idx], Xc.iloc[idx]
        model_b = _make_candidate(best_arch)
        model_b.fit(Xb.to_numpy(dtype=float), zb.to_numpy(dtype=float))
        zh_b = model_b.predict(Xa)                      # 评估在全 250 原始行
        for j, dim in enumerate(dims):
            zv = zb[dim].to_numpy(dtype=float)
            s_hat = None
            if dim in DIRECT_ANCHOR or dim in BLEND_MAP:
                oav = anchor_oav_series(dim, Xcb, thr, lit, members)
                dec = _decide_dim(dim, zv, oav.to_numpy(dtype=float), oav_ref)
                if dec["最终路径"] == "化学锚":
                    s_hat = fuse_chemical(zh_b[:, j], dec["zeta"])
                else:
                    if np.isfinite(dec["ρ"]) and dec["ρ"] >= 0.10:
                        zeta_fail[dim] = zeta_fail.get(dim, 0) + 1
                    if dim in full_chem:
                        fallback_chem[dim] += 1
            if s_hat is None:                           # 统计锚路径（含回退）
                params = stat_anchor_mle(zv, starts=(1.0,))
                s_hat = stat_anchor_apply(zh_b[:, j], params)
            grade_reps[b, :, j] = to_grade(s_hat)
        if verbose and ((b + 1) % 200 == 0 or b == B - 1):
            print(f"[bootstrap] 副本 {b + 1}/{B} 完成")
    ci_lo = pd.DataFrame(np.round(np.quantile(grade_reps, 0.025, axis=0)).astype(np.int64),
                         index=X.index, columns=dims)
    ci_hi = pd.DataFrame(np.round(np.quantile(grade_reps, 0.975, axis=0)).astype(np.int64),
                         index=X.index, columns=dims)
    fallback_rate = {
        "全量化学锚维副本回退率": {d: fallback_chem[d] / B for d in fallback_chem},
        "副本内ρ过门ζ失效次数": dict(sorted(zeta_fail.items())),
    }
    return {"ci_lo": ci_lo, "ci_hi": ci_hi, "fallback_rate": fallback_rate,
            "grade_reps": grade_reps}


# ===========================================================================
# 验证族（规格 §3.6，R13）
# ===========================================================================
V5_STYLES = ["Tripel", "Kriek", "Lambic", "Pils/Lager", "Blond"]
V5_DIMS = ["bitternes", "alcohol", "lactic", "acetic",
           "coriander", "orange", "X4vg", "stale_hops"]   # R13.6 名单
BRIDGE_PATH = os.path.join(common.DERIVED, "感官标签桥接表.csv")


def _bridge_5csv_dims() -> list[tuple[str, str]]:
    """(5.csv 长名, 4.csv 维码) 桥接对（来源表=5.csv，50 行全桥接）。"""
    b = pd.read_csv(BRIDGE_PATH, encoding="utf-8-sig")
    b5 = b[b["来源表"] == "5.csv"]
    return [(str(r["原始名称"]), str(r["桥接目标代码"])) for _, r in b5.iterrows()]


def v3_structure(grades: pd.DataFrame) -> dict:
    """V3=重建等级维度间相关 vs 5.csv（桥接对齐，上三角 Spearman）。

    【偏离登记】桥接表实测 50/50 全桥接（M3 报告），对数=1225=C(50,2)；
    规格参考 903=C(43,2) 的"43 可桥接维"与落档桥接表不符（M4 误记），
    按真实桥接口径实现，对数如实入 JSON。
    """
    pairs = _bridge_5csv_dims()
    dims = [d for _, d in pairs if d in grades.columns]
    names = [n for n, d in pairs if d in grades.columns]
    if len(dims) < 2:
        raise RuntimeError("[停机·MOD-02§七] 桥接对齐维度不足 2（桥接表漂移）")
    d5 = common.load_raw()[2]
    corr_ours = grades[dims].corr(method="spearman").to_numpy()
    corr_5 = d5.loc[names, names].to_numpy(dtype=float)
    iu = np.triu_indices(len(dims), k=1)
    a, b = corr_ours[iu], corr_5[iu]
    # 常数等级列的相关为 NaN → 成对删除（自然工程默认，剔除对数如实披露）
    m = np.isfinite(a) & np.isfinite(b)
    rho = float(stats.spearmanr(a[m], b[m]).statistic)
    const_dims = [d for d in dims if grades[d].nunique() <= 1]
    return {"V3": rho, "n_dims": len(dims), "n_pairs": int(m.sum()),
            "n_pairs_total": int(iu[0].size), "dropped_pairs": int(iu[0].size - m.sum()),
            "constant_dims": const_dims,
            "dim_a": [dims[i] for i, k in zip(iu[0], m) if k],
            "dim_b": [dims[i] for i, k in zip(iu[1], m) if k],
            "rho_ours": a[m], "rho_5csv": b[m]}


def validation_family(z: pd.DataFrame, zhat: pd.DataFrame, grades: pd.DataFrame,
                      tiers: pd.DataFrame, stat_params: dict[str, dict],
                      chem_zeta: dict[str, np.ndarray], oav_by_dim: dict[str, pd.Series],
                      boot: dict, oav_ref: float = OAV_REF_DEFAULT) -> dict:
    """V1/V1b/V2/V2b/V2c/V3/V5/V6 + 锚定分级分布 + 副本内回退发生率 + 各参考锚点值。"""
    from sklearn.metrics import cohen_kappa_score

    dims = list(grades.columns)
    chem_dims = [d for d in dims if d in chem_zeta]
    # --- V1：化学机制等级 vs 同输入统计兜底等级（维×酒池化二次加权 κ） ---
    if chem_dims:
        a_all, b_all = [], []
        for d in chem_dims:
            s_chem = fuse_chemical(zhat[d].to_numpy(dtype=float), chem_zeta[d])
            s_stat = stat_anchor_apply(zhat[d].to_numpy(dtype=float), stat_params[d])
            a_all.append(to_grade(s_chem))
            b_all.append(to_grade(s_stat))
        v1 = float(cohen_kappa_score(np.concatenate(a_all), np.concatenate(b_all),
                                     weights="quadratic"))
    else:
        v1 = None
    # --- V1b：化学锚维锚定 ρ 行 bootstrap 200 次 95% CI（rng=seed_of(12,0) 单 rng） ---
    rng = np.random.default_rng(common.seed_of(12, 0))
    v1b = {}
    for d in chem_dims:
        zv = z[d].to_numpy(dtype=float)
        ov = oav_by_dim[d].to_numpy(dtype=float)
        rhos = np.empty(200)
        for r in range(200):
            idx = rng.integers(0, len(zv), len(zv))
            rhos[r] = anchor_rho(zv[idx], ov[idx])
        v1b[d] = [float(np.quantile(rhos, 0.025)), float(np.quantile(rhos, 0.975))]
    # --- V2/V2b/V2c：副本等级 vs 点估计 ---
    point = grades.to_numpy(dtype=np.int64)
    reps = boot["grade_reps"]
    diff = reps != point[None, :, :]
    v2 = float(diff.mean())
    big = np.abs(reps.astype(int) - point[None, :, :].astype(int)) >= 2
    v2b = float(big.mean())
    v2c = int(np.abs(reps.astype(int) - point[None, :, :].astype(int)).max())
    # --- V3 ---
    v3o = v3_structure(grades)
    # --- V5：5 风格×8 关键维中位等级（round 同 R11） ---
    d1 = common.load_raw()[0]
    style_of = d1["tasting_category_fine"].to_numpy()
    v5 = {}
    for st in V5_STYLES:
        m = style_of == st
        if not m.any():
            raise RuntimeError(f"[停机·MOD-02§三] V5 风格 {st} 不在 1.csv（拼写漂移）")
        v5[st] = {d: int(np.round(float(np.median(grades.loc[m, d]))))
                  for d in V5_DIMS}
    # --- V6：区间信息量（预注册线：中位宽 ≤2 级） ---
    width = (boot["ci_hi"] - boot["ci_lo"]).to_numpy(dtype=float)
    per_dim_median = np.median(width, axis=0)
    v6 = {"全局中位宽": float(np.median(width)),
          "逐维中位宽": {d: float(per_dim_median[i]) for i, d in enumerate(dims)},
          "预注册线": 2.0}
    tiers_dist = tiers["锚型"].value_counts().to_dict()
    conf_dist = tiers["置信标注"].value_counts().to_dict()
    return {
        "V1": v1, "V1b": {"逐维95CI": v1b, "bootstrap次数": 200}, "V2": v2,
        "V2b": v2b, "V2c": v2c,
        "V3": v3o["V3"],
        "V3_口径": {"桥接维数": v3o["n_dims"], "对数": v3o["n_pairs"],
                  "说明": "桥接表 50/50 全桥接；规格参考 903 对系 '43 可桥接维' 与落档桥接表不符（偏离登记）"},
        "V5": v5, "V6": v6,
        "锚定分级分布": {"按锚型": tiers_dist, "按置信标注": conf_dist,
                       "化学锚维数": len(chem_dims), "统计锚维数": len(dims) - len(chem_dims)},
        "副本内回退发生率": boot["fallback_rate"],
        "各参考锚点值": {},   # run() 填充
        "_v3_pairs": v3o,    # 供 D2 导出（run 内 pop，不落 JSON）
    }


# ===========================================================================
# 主入口与落盘
# ===========================================================================
def export_s2(boot: dict, tiers: pd.DataFrame, out_path: str | None = None) -> pd.DataFrame:
    """S2_区间信息量：维度, 中位区间宽, 预注册线(2.0), 置信标注。"""
    dims = list(boot["ci_lo"].columns)
    width = boot["ci_hi"] - boot["ci_lo"]
    tab = pd.DataFrame({
        "维度": dims,
        "中位区间宽": [float(np.median(width[d])) for d in dims],
        "预注册线(2.0)": 2.0,
        "置信标注": tiers.set_index("维度").loc[dims, "置信标注"].to_numpy(),
    })
    out = out_path or os.path.join(common.FIGDATA, "S2_区间信息量.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tab.to_csv(out, index=False, encoding="utf-8-sig")
    return tab


def write_internal_three_col(d1_beer: pd.Series, grades: pd.DataFrame, s_hat: pd.DataFrame,
                             ci_lo: pd.DataFrame, ci_hi: pd.DataFrame,
                             appendix: pd.DataFrame,
                             out_path: str | None = None) -> pd.DataFrame:
    """问题1_内部_三列组.csv：beer + 50×{等级,s_hat,ci_lo,ci_hi} + 附录 2×5 = 250×211。"""
    parts = [pd.DataFrame({"beer": d1_beer.to_numpy()})]
    for d in grades.columns:
        parts.append(pd.DataFrame({
            f"{d}_等级": grades[d].to_numpy(dtype=np.int64),
            f"{d}_s_hat": s_hat[d].to_numpy(dtype=float),
            f"{d}_ci_lo": ci_lo[d].to_numpy(dtype=np.int64),
            f"{d}_ci_hi": ci_hi[d].to_numpy(dtype=np.int64),
        }))
    parts.append(appendix.reset_index(drop=True))
    out = pd.concat(parts, axis=1)
    if out.shape[1] != 211:
        raise RuntimeError(f"[停机·MOD-02§四] 内部件列数 {out.shape[1]} ≠ 211")
    path = out_path or os.path.join(common.RESULTS, "问题1_内部_三列组.csv")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out.to_csv(path, index=False, encoding="utf-8-sig")
    return out


def run(smoke: bool = False) -> dict:
    """Q1 主交付轨全链条（层0→三锚标定→融合→bootstrap→验证族→落盘+停机条款）。"""
    B = 20 if smoke else 1000
    print(f"[q1_pipeline] run(smoke={smoke}) B={B}")
    d1, d4, *_ = common.load_raw()
    dims = common.sensory_dims()
    Xn, Xc = common.feature_space()
    z = d4[dims].reset_index(drop=True)
    thr = common.load_thresholds()
    lit, oav_ref = common.load_lit_thresholds()
    # 层 0
    print("[q1_pipeline] 层 0 CV（三候选共享 RepeatedKFold 10×5, seed_of(1)）…")
    cv = layer0_cv(Xn, z)
    zh = layer0_predict(cv["model"], Xn)
    print(f"[q1_pipeline] 层 0 主模型={cv['best']} "
          f"R2_mean={cv['cv_table'].loc[cv['best'], 'R2_mean']:.4f}")
    s1 = baseline_vs_s3(cv["cv_per_dim"], main_model=cv["best"])
    # 7.csv 路径消融（R03：183 列、两段 PLS(10)、n=250 全量标注；参考值仅报告）
    d7 = common.load_raw()[4]
    ablation = path_ablation_7csv(d1, d7)
    print(f"[q1_pipeline] 7.csv 路径消融：可用列 {ablation['n_usable']}，"
          f"端到端样本内均值 R²={ablation['均值R2']:.4f}（n=250 全量、无留出，如实标注）")
    # 锚定决策（全量主口径）→ 逐维标定
    members = _class_oav_members()
    tiers = anchoring_tiers(Xc, z, thr, lit, oav_ref)
    export_f4(tiers)
    decisions, stat_params, chem_zeta, oav_by_dim = {}, {}, {}, {}
    for dim in dims:
        zv = z[dim].to_numpy(dtype=float)
        if dim in DIRECT_ANCHOR or dim in BLEND_MAP:
            oav = anchor_oav_series(dim, Xc, thr, lit, members)
            oav_by_dim[dim] = oav
            dec = _decide_dim(dim, zv, oav.to_numpy(dtype=float), oav_ref)
        else:
            dec = _decide_dim(dim, zv, np.array([]), oav_ref)
        decisions[dim] = dec
        # 统计锚参数对全部 50 维拟合（化学锚维供 V1"同输入统计兜底"与 D3 直通轨复用）
        stat_params[dim] = stat_anchor_mle(zv)
        if dec["最终路径"] == "化学锚":
            chem_zeta[dim] = dec["zeta"]
    # 主轨 ŝ 与等级（重建轨：层0 ẑ → 三锚标定）
    s_hat = pd.DataFrame(index=z.index)
    for dim in dims:
        if dim in chem_zeta:
            s_hat[dim] = fuse_chemical(zh[dim].to_numpy(dtype=float), chem_zeta[dim])
        else:
            s_hat[dim] = stat_anchor_apply(zh[dim].to_numpy(dtype=float), stat_params[dim])
    grades = pd.DataFrame(to_grade(s_hat.to_numpy(dtype=float)),
                          index=z.index, columns=dims)
    # 硬不变量：等级分布七计数之和=12500（=250×50 格，计数本身为整数级锚点如实上报）
    grade_counts = np.bincount(grades.to_numpy().ravel(), minlength=7)
    if int(grade_counts.sum()) != 12500 or len(grade_counts) != 7:
        raise RuntimeError(f"[停机·MOD-02§七] 等级分布七计数 {grade_counts.tolist()} "
                           f"之和 ≠ 12500（硬不变量）")
    # 附录维
    appendix = appendix_dims(Xc, thr, lit, oav_ref)
    # bootstrap
    print(f"[q1_pipeline] bootstrap B={B}（单 rng seed_of(11,0) 贯穿）…")
    boot = bootstrap_intervals(Xn, z, B=B, Xc=Xc, thr=thr, lit=lit,
                               tiers=tiers, best_arch=cv["best"])
    # 验证族
    vf = validation_family(z, zh, grades, tiers, stat_params, chem_zeta,
                           oav_by_dim, boot, oav_ref)
    vf["等级分布七计数"] = {str(g): int(c) for g, c in enumerate(grade_counts)}
    vf["各参考锚点值"] = {
        "ENet_CV_R2": float(cv["cv_table"].loc["ENet", "R2_mean"]),
        "PLS_CV_R2_族代表": float(cv["cv_table"].loc[cv["pls_best"], "R2_mean"]),
        "Ridge_CV_R2": float(cv["cv_table"].loc["Ridge", "R2_mean"]),
        "主模型": cv["best"],
        "S3_GB_均值": float(s1["S3_GB_R2"].mean()),
        "层0_邻域": {"ENet_CV_R2_区间": [0.10, 0.25]},
        "路径消融_7csv": {"可用列数": int(ablation["n_usable"]),
                          "端到端样本内均值R2": float(ablation["均值R2"]),
                          "逐维R2": {k: float(v) for k, v in
                                     ablation["逐维R2"].items()},
                          "口径": "两段均 PLS(10)；监督样本 n=250 全量、无留出（R03）"},
    }
    v3_pairs = vf.pop("_v3_pairs")
    # 落盘
    write_internal_three_col(d1["beer"], grades, s_hat, boot["ci_lo"], boot["ci_hi"],
                             appendix)
    export_s2(boot, tiers)
    with open(os.path.join(common.RESULTS, "问题1_验证族.json"), "w",
              encoding="utf-8") as f:
        json.dump(vf, f, ensure_ascii=False, indent=2)
    # --- 停机条款（MOD-02 §七；比例类锚点超邻域=停机，不得改数凑锚） ---
    enet_r2 = vf["各参考锚点值"]["ENet_CV_R2"]
    if not (0.10 <= enet_r2 <= 0.25):
        raise RuntimeError(f"[停机·MOD-02§七] ENet CV R²={enet_r2:.4f} 出邻域 [0.10,0.25]")
    if vf["V3"] < 0.75:
        raise RuntimeError(f"[停机·MOD-02§七] V3={vf['V3']:.4f} < 0.75"
                           f"（{v3_pairs['n_pairs']} 对口径）")
    if not smoke:                      # B 依赖项在 smoke 降配下仅披露不停机（偏离登记）
        if vf["V2"] > 0.5:
            raise RuntimeError(f"[停机·MOD-02§七] V2 翻转率={vf['V2']:.4f} > 0.5")
        if vf["V6"]["全局中位宽"] > 2.5:
            raise RuntimeError(f"[停机·MOD-02§七] 区间中位宽={vf['V6']['全局中位宽']:.2f} > 2.5")
    else:
        print(f"[smoke 披露] V2={vf['V2']:.4f}（B=20 降配，不作停机判据） "
              f"中位宽={vf['V6']['全局中位宽']:.2f}")
    print(f"[q1_pipeline] 完成：化学锚 {len(chem_zeta)}/50 维，V3={vf['V3']:.4f}，"
          f"V2={vf['V2']:.4f}，V1b 维数={len(vf['V1b']['逐维95CI'])}，"
          f"中位宽={vf['V6']['全局中位宽']:.2f}")
    return {"cv": cv, "tiers": tiers, "grades": grades, "s_hat": s_hat,
            "boot": boot, "vf": vf, "appendix": appendix,
            "chem_zeta": chem_zeta, "stat_params": stat_params,
            "decisions": decisions, "v3_pairs": v3_pairs, "zhat": zh, "z": z,
            "oav_by_dim": oav_by_dim}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="问题1 主管线（MOD-02）")
    ap.add_argument("--smoke", action="store_true",
                    help="自测模式：B=20、B 依赖停机条款降为披露")
    args = ap.parse_args()
    run(smoke=args.smoke)
