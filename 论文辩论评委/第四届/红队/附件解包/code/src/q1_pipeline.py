# -*- coding: utf-8 -*-
"""问题 1 管线 v2：三锚定标定 + 双轨重建（M4 spec §5 / M5 spec §1）。
v2 修正：① 特征 Pipeline(StandardScaler, model) 防 PLS/EN 量纲失衡；
② 语义锚定表（DG-A §一）——点名维度用同名化合物，断链(<0.10)回退统计锚并披露，
   blend 维度用 origin 类 OAV（S9 max 聚合），理化维度用官方阈值（IBU 5/ethanol 1.757），
   co2/barnyard/sweetness 等无阈值维度统计锚；
③ bootstrap 逐次重拟合标定层（化学切点全重算；统计锚自点估计单起点快速重拟合）。
"""
import json, os, sys
import numpy as np
import pandas as pd
from scipy import optimize, stats

sys.path.insert(0, os.path.dirname(__file__))
import common as C
from sklearn.cross_decomposition import PLSRegression
from sklearn.linear_model import Ridge, MultiTaskElasticNet
from sklearn.model_selection import RepeatedKFold
from sklearn.metrics import r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import cohen_kappa_score

OUT = C.RESULTS
os.makedirs(C.FIGDATA, exist_ok=True)

# ---- 语义锚定表（DG-A §一 + 实测相关分级 S7）----
SEMANTIC_DIRECT = {
    "X4vg": ("X4VG", "官方档1"),
    "diacetyl": ("X2.3.butanedione", "官方档1"),
    "dms": ("DMS", "官方档1"),
    "t2n": ("X.E..2.nonenal", "文献档2(t2n)"),
    "lactic": ("lactic_acid.mg.L.", "官方档1"),
    "acetic": ("acetic_acid.g.L.", "官方档1"),
    "bitternes": ("bitterness", "官方档1"),
    "alcohol": ("ethanol..v.v.", "官方档1"),
    "orange": ("limonene", "文献档2(R-200)"),
    "clove": ("limonene", "文献档2(R-200)；eugenol 备选"),
    "coriander": ("linalool", "官方档1"),
    "metallic": ("iron", "官方档1"),
}
CLOVE_FALLBACK = {"eugenol": 40.0}  # clove 若 limonene 断链则试 eugenol
# blend 维度 → origin 类（Table S1 Origin 首类）
BLEND_CLASS = {}
for pre, cls in [("A_malt", "Malt"), ("F_malt", "Malt"), ("A_hops", "Hops"),
                 ("F_hops", "Hops"), ("A_esters", "Yeast"), ("F_esters", "Yeast")]:
    for d in ["all", "grain", "bread", "cara", "burn", "citrus", "tropical", "noble",
              "woody", "ethac", "isoaa", "flower", "fruity"]:
        BLEND_CLASS[f"{pre}_{d}"] = cls
# 无锚维度（统计锚兜底）：sweetness acidity barnyard aftertaste body overall co2 stale_hops


def cv_multioutput(X, Z, models, n_splits=10, n_repeats=5, exp_id=1):
    rkf = RepeatedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=C.seed_of(exp_id))
    res = {k: {"r2": [], "rho": []} for k in models}
    for tr, te in rkf.split(X):
        for name, mk in models.items():
            m = mk(); m.fit(X[tr], Z[tr])
            P = m.predict(X[te])
            res[name]["r2"].append([r2_score(Z[te][:, j], P[:, j]) for j in range(Z.shape[1])])
            res[name]["rho"].append([stats.spearmanr(Z[te][:, j], P[:, j]).statistic for j in range(Z.shape[1])])
    out = {}
    for name in models:
        m = models[name](); m.fit(X, Z)
        out[name] = {"r2_dim": np.nanmean(res[name]["r2"], 0),
                     "rho_dim": np.nanmean(res[name]["rho"], 0), "model": m}
    return out


def mk_pls(nc):
    return lambda: Pipeline([("sc", StandardScaler()), ("m", PLSRegression(n_components=nc))])


def mk_ridge():
    return lambda: Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=100.0))])


def mk_enet():
    return lambda: Pipeline([("sc", StandardScaler()), ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))])


def fit_stat_anchor(z, init=None):
    """0 膨胀(软原子)+Beta 正部约束 MLE；μ=-σ·z_atom。
    z_atom=左侧密集簇中心（左半区直方图峰 bin 中心）——0 分"Not present"簇的落点，
    不是最小谷（v2.1 教训：谷检测把 μ 锚到极左导致缺陷维全体虚高）。"""
    zs = np.sort(z)
    hist, edges = np.histogram(zs, bins=24)
    cut_zone = int(np.searchsorted(edges, np.quantile(z, 0.40)))
    k = int(np.argmax(hist[: max(cut_zone, 2)])) if cut_zone >= 2 else int(np.argmax(hist))
    z_atom = (edges[k] + edges[k + 1]) / 2

    def nll(p):
        sig, a, b, e0 = np.exp(p)
        mu = -sig * z_atom
        zz = np.clip((z - mu) / sig, 1e-6, 1 - 1e-6)
        atom_w = np.exp(-0.5 * ((z - z_atom) / 0.35) ** 2)
        ll = np.log((1 - e0) * stats.beta.pdf(zz, a, b) + e0 * atom_w + 1e-300)
        return -np.sum(ll)

    bounds = [(np.log(0.05), np.log(10)), (np.log(0.5), np.log(50)),
              (np.log(0.5), np.log(50)), (np.log(1e-3), np.log(0.6))]
    if init is not None:
        p0 = np.log(np.clip(init, [0.05, 0.5, 0.5, 1e-3], [10, 50, 50, 0.6]))
        r = optimize.minimize(nll, p0, method="L-BFGS-B", bounds=bounds)
        return (*np.exp(r.x), z_atom)
    best = None
    for s0 in (0.5, 1.0, 2.0):
        r = optimize.minimize(nll, np.log([s0, 2.0, 5.0, 0.25]), method="L-BFGS-B", bounds=bounds)
        if best is None or r.fun < best.fun:
            best = r
    sig, a, b, e0 = np.exp(best.x)
    return sig, a, b, e0, z_atom


def chem_cutpoints(z_dim, oav_vals, oav_ref=10.0):
    ln_oav = np.log(np.asarray(oav_vals, float))
    ok = np.isfinite(ln_oav)
    A = np.vstack([z_dim[ok], np.ones(ok.sum())]).T
    slope, icept = np.linalg.lstsq(A, ln_oav[ok], rcond=None)[0]
    if abs(slope) < 1e-8:
        return None
    zeta = (np.log(oav_ref ** (np.arange(6) / 5.0)) - icept) / slope
    zeta = np.sort(zeta)
    if not (np.all(np.isfinite(zeta)) and zeta[0] < zeta[-1] and zeta[0] < 3 and zeta[-1] > -3):
        return None
    return zeta


def fuse_chem(z_hat, zeta):
    return np.clip(np.interp(np.asarray(z_hat), zeta, np.arange(6) + 0.5, left=0.0, right=6.0), 0, 6)


def fuse_stat(z_hat, mu, sig):
    return np.clip(mu + sig * np.asarray(z_hat), 0, 6)


def _norm(s):
    return " ".join(str(s).lower().split())


def main():
    print("=" * 30, "Q1 pipeline v2", "=" * 30)
    d1, d4, d5, d6, d7 = C.load_raw()
    Xn, Xc = C.feature_space(d1)
    Z_df = d4[C.sensory_dims(d4)]
    Z = Z_df.values
    X = Xn.values
    thr = C.load_thresholds()
    lit, oav_ref = C.load_lit_thresholds()
    LIT_T2N, LIT_EUG, LIT_LIM = 0.05, 40.0, 200.0

    # ---------- 层0 ----------
    best_nc, nc_hist = None, {}
    for nc in (3, 5, 8, 10, 15, 25):
        r = cv_multioutput(X, Z, {"pls": mk_pls(nc)}, n_splits=5, n_repeats=2)
        nc_hist[nc] = float(np.nanmean(r["pls"]["r2_dim"]))
        print(f"  PLS nc={nc}: {nc_hist[nc]:.4f}")
    best_nc = max(nc_hist, key=nc_hist.get)
    res = cv_multioutput(X, Z, {"pls": mk_pls(best_nc), "ridge": mk_ridge(), "enet": mk_enet()})
    # 层0 主模型按 DG-A「CV 报 R²/Spearman」择优（DG-B1-004：S2 的 PLS 缺省让位于 CV 事实）
    main_name = max(res, key=lambda k: np.nanmean(res[k]["r2_dim"]))
    zhat = res[main_name]["model"].predict(X)
    print(f"[层0] 主模型（CV 择优）= {main_name}")
    # 7.csv 三段桥消融
    keep = [c for c in d7.columns if c not in C.ID_COLS and d7[c].notna().sum() == 250]
    D7 = d7[keep].apply(pd.to_numeric, errors="coerce").clip(-8, 8).values
    from scipy.stats import norm
    R7 = np.argsort(np.argsort(D7, 0), 0) + 1
    Z7 = norm.ppf(R7 / (len(D7) + 1))
    from sklearn.preprocessing import StandardScaler as SC
    X1 = SC().fit_transform(X)
    m1 = PLSRegression(n_components=10, scale=False).fit(X1, Z7)
    T1 = m1.transform(X1)
    m2 = PLSRegression(n_components=min(10, T1.shape[1]), scale=False).fit(SC().fit_transform(T1), Z)
    zhat_bridge = m2.predict(SC().fit_transform(T1))
    r2_bridge = [r2_score(Z[:, j], zhat_bridge[:, j]) for j in range(50)]

    s3 = pd.read_excel(C.ZEN + r"\supplemental.xlsx", sheet_name="Supplementary Table S3")
    s3.columns = [str(c).strip() for c in s3.columns]
    sn = pd.read_excel(C.ATT + r"\8.xlsx", sheet_name="Sensory names")
    sn.columns = [str(c).strip() for c in sn.columns]
    cols4 = set(Z_df.columns)
    nm = {_norm(r): str(g).strip() for r, g in zip(sn["CleanName_PanelFeedback"], sn["R_name"])
          if pd.notna(r) and pd.notna(g) and str(g).strip() in cols4}
    s3["dim"] = s3["aspect"].map(_norm).map(nm)
    gbm_col = [c for c in s3.columns if "Gradient" in c][0]
    perf = pd.DataFrame({"dim": Z_df.columns,
                         "pls_r2": res["pls"]["r2_dim"], "pls_rho": res["pls"]["rho_dim"],
                         "ridge_r2": res["ridge"]["r2_dim"], "enet_r2": res["enet"]["r2_dim"],
                         "bridge_r2_insample": r2_bridge})
    perf = perf.merge(s3[["dim", gbm_col]].rename(columns={gbm_col: "paper_GB"}), on="dim", how="left")
    n_match = perf["paper_GB"].notna().sum()
    perf.to_csv(C.FIGDATA + r"\S1_层0逐维性能对S3.csv", index=False, encoding="utf-8-sig")
    print(f"[层0] PLS mean R2={perf['pls_r2'].mean():.3f} | Ridge={perf['ridge_r2'].mean():.3f} | "
          f"ENet={perf['enet_r2'].mean():.3f} | 论文GB基线(n={n_match})={perf['paper_GB'].mean():.3f}")

    # ---------- 锚定构建 ----------
    # 类 OAV：origin 类成员（有官方阈值）的 OAV 取 max（S9）。
    # 桥接链：field_name_R →(阈值表 chemical_name)→ S1.Compound → Origin_main
    s1 = pd.read_excel(C.ZEN + r"\supplemental.xlsx", sheet_name="Supplementary Table S1")
    s1.columns = [str(c).strip() for c in s1.columns]
    s1["Origin_main"] = s1["Origin"].astype(str).str.split(",").str[0].str.strip()
    disp2origin = {str(k).strip().lower(): v for k, v in zip(s1["Compound"], s1["Origin_main"])}
    th_all = pd.read_excel(C.ATT + r"\8.xlsx", sheet_name="Sensory thresholds")
    col2origin = {str(r.field_name_R).strip(): disp2origin.get(str(r.chemical_name).strip().lower())
                  for r in th_all.itertuples()}
    class_oav = {}
    for col in Xc.columns:
        if col in thr:
            o = Xc[col] / thr[col][0]
            cls = col2origin.get(col)
            if cls:
                class_oav.setdefault(cls, []).append(o.clip(lower=1e-4))
    class_oav = {k: pd.concat(v, axis=1).max(axis=1) for k, v in class_oav.items()}
    print(f"  类 OAV 类别: {[(k, len([c for c, cl in col2origin.items() if cl == k and c in thr])) for k in class_oav]}")

    anchor_info = {}   # dim -> dict
    oav_series_tab = {}
    for dim in Z_df.columns:
        if dim in SEMANTIC_DIRECT:
            comp, basis = SEMANTIC_DIRECT[dim]
            cands = [(comp, basis)]
            if dim == "clove":
                cands.append(("eugenol", "文献档2(40)"))
            placed = False
            for comp, basis in cands:
                if comp == "X.E..2.nonenal":
                    oav = Xc[comp] / LIT_T2N
                elif comp == "limonene":
                    oav = Xc[comp] / LIT_LIM
                elif comp == "eugenol":
                    oav = Xc[comp] / LIT_EUG
                elif comp in thr:
                    oav = Xc[comp] / thr[comp][0]
                else:
                    continue
                rho = stats.spearmanr(Z_df[dim], Xc[comp]).statistic
                if rho >= 0.10:  # 化学锚必须正相关：负相关=方向不符=断链（v4 修正）
                    oav_series_tab[dim] = oav.clip(lower=1e-4).values
                    anchor_info[dim] = dict(kind="chem", compound=comp, basis=basis, rho=rho,
                                            grade=1 if abs(rho) >= 0.30 else 2)
                    placed = True
                    break
            if not placed:
                rho0 = stats.spearmanr(Z_df[dim], Xc[cands[0][0]]).statistic
                anchor_info[dim] = dict(kind="stat", reason=f"断链(ρ={rho0:.2f} 非正驱动, DG-A 断链清单)",
                                        compound=cands[0][0], rho=rho0)
        elif dim in BLEND_CLASS:
            cls = BLEND_CLASS[dim]
            if cls in class_oav:
                oav = class_oav[cls]
                rho = stats.spearmanr(Z_df[dim], oav).statistic
                if rho < 0.10:
                    anchor_info[dim] = dict(kind="stat", reason=f"{cls} 类OAV 非正驱动(ρ={rho:.2f})")
                else:
                    oav_series_tab[dim] = oav.clip(lower=1e-4).values
                    anchor_info[dim] = dict(kind="chem", compound=f"类OAV[{cls}]", basis="官方档1类聚合", rho=rho,
                                            grade=1 if rho >= 0.30 else 2)
            else:
                anchor_info[dim] = dict(kind="stat", reason=f"{cls} 类无阈值成员")
        else:
            anchor_info[dim] = dict(kind="stat", reason="无语义化合物锚（统计锚兜底）")
    kinds = [v["kind"] for v in anchor_info.values()]
    print(f"[锚定] 化学 {kinds.count('chem')} 维 | 统计 {kinds.count('stat')} 维")
    print("  断链/统计回退维度:", [d for d, v in anchor_info.items() if v["kind"] == "stat"])

    # 切点（全数据）
    zeta_tab = {}
    for dim, oav in oav_series_tab.items():
        zeta = chem_cutpoints(Z_df[dim].values, oav, oav_ref)
        if zeta is not None:
            zeta_tab[dim] = zeta
        else:
            anchor_info[dim] = dict(kind="stat", reason="切点回归失效回退")

    # ---------- 层1 统计锚（全维，兜底+验证）----------
    stat_par = {}
    anchor_variant = {}
    for d in Z_df.columns:
        sig, a, b, e0, za = fit_stat_anchor(Z_df[d].values)
        # 健全性回退：MLE 产生退化高分（中位等级>4.5）→ 边界反解法（阶段0.5 §二，S5 敏感性变体转正）
        mu_try = -sig * za
        med_grade = float(np.median(np.clip(mu_try + sig * Z_df[d].values, 0, 6)))
        if med_grade > 4.5:
            zv = Z_df[d].values
            sig = 6.0 / max(zv.max() - zv.min(), 1e-6)
            za = zv.min()
            a = b = e0 = None
            anchor_variant[d] = "边界反解法(S5 变体,MLE 退化回退)"
        else:
            anchor_variant[d] = "0膨胀Beta-MLE"
        stat_par[d] = (sig, a, b, e0, za)
    mus = {d: -stat_par[d][0] * stat_par[d][4] for d in Z_df.columns}

    # ---------- 层2 融合 + bootstrap（层0 与标定层逐次重拟合，ENet 多任务单拟合≈0.02s）----------
    print("[层2] 融合 + bootstrap B=1000（层0+标定层逐次重拟合）...")
    B = 1000
    n = len(Z)
    rng = np.random.default_rng(C.seed_of(11))
    grades = np.zeros((n, 50), int); s_hat = np.zeros((n, 50))
    boot_grades = np.zeros((B, n, 50), np.int8)
    main_model = res[main_name]["model"]
    dims = list(Z_df.columns)
    for b in range(B):
        idx = rng.integers(0, n, n)
        from sklearn.base import clone
        if b == 0:
            zb = zhat  # 点估计版（全数据模型+全数据标定）
        else:
            mb = clone(main_model).fit(X[idx], Z[idx])
            zb = mb.predict(X)
        for j, dim in enumerate(dims):
            zo = Z[idx, j] if b > 0 else Z[:, j]
            if dim in zeta_tab:
                oav = oav_series_tab[dim]
                if b == 0:
                    zeta_b = zeta_tab[dim]
                else:
                    zeta_b = chem_cutpoints(zo, oav[idx], oav_ref)
                    if zeta_b is None:
                        zeta_b = zeta_tab[dim]
                sb = fuse_chem(zb[:, j], zeta_b)
            else:
                if b == 0:
                    sig_b, a_b, be_b, e0_b, za_b = stat_par[dim]
                elif stat_par[dim][1] is None:  # 边界反解法维度：重采样后闭式重解
                    sig_b = 6.0 / max(zo.max() - zo.min(), 1e-6)
                    za_b = zo.min()
                else:
                    sig0, a0, b0_, e00 = stat_par[dim][:4]
                    sig_b, a_b, be_b, e0_b, za_b = fit_stat_anchor(zo, init=(sig0, a0, b0_, e00))
                sb = fuse_stat(zb[:, j], -sig_b * za_b, sig_b)
            if b == 0:
                s_hat[:, j] = sb
                grades[:, j] = np.round(sb).astype(int)
            boot_grades[b, :, j] = np.round(sb).astype(int)
        if (b + 1) % 200 == 0:
            print(f"  boot {b+1}/{B}")
    lo_q = np.percentile(boot_grades, 2.5, axis=0).astype(int)
    hi_q = np.percentile(boot_grades, 97.5, axis=0).astype(int)

    cols = {}
    for j, dim in enumerate(Z_df.columns):
        cols[f"{dim}_等级"] = grades[:, j]
        cols[f"{dim}_s_hat"] = np.round(s_hat[:, j], 4)
        cols[f"{dim}_ci_lo"] = lo_q[:, j]
        cols[f"{dim}_ci_hi"] = hi_q[:, j]
    out = pd.DataFrame({"beer": d4["beer"].values, **cols})
    out.to_csv(OUT + r"\问题1_内部_三列组.csv", index=False, encoding="utf-8-sig")
    print(f"[交付] 内部三列组 {out.shape} | 区间中位宽度={np.median(hi_q - lo_q):.1f}")

    # ---------- 附录 A/F_acetaldehyde（S30 纯化学锚定）----------
    acd = (Xc["acetaldehyde"] / thr["acetaldehyde"][0]).clip(lower=1e-4)
    for d in ("A_acetaldehyde", "F_acetaldehyde"):
        if d in Z_df.columns:
            continue
        s_a = np.clip(1 + 5 * np.log10(acd) / np.log10(oav_ref), 0, 6)
        out[f"{d}_等级"] = np.round(s_a).astype(int)
        out[f"{d}_s_hat"] = np.round(s_a, 4)
        out[f"{d}_note"] = "纯化学锚定（附录，降置信；区间=OAV_ref 10~100 敏感性）"
        oav100 = np.clip(1 + 5 * np.log10(acd) / np.log10(100.0), 0, 6)
        out[f"{d}_ci_lo"] = np.minimum(np.round(s_a), np.round(oav100)).astype(int)
        out[f"{d}_ci_hi"] = np.maximum(np.round(s_a), np.round(oav100)).astype(int)
    out.to_csv(OUT + r"\问题1_内部_三列组.csv", index=False, encoding="utf-8-sig")
    # 两层化交付（交办单 改法1，2026-10-24）：主交付整数宽表 + 配套 ŝ/区间 + 附录降置信维
    import q1_delivery
    q1_delivery.split_delivery()

    # ---------- 层3 验证族 ----------
    print("[层3] 验证族...")
    v = {"n_chem_anchor": int(sum(1 for x in anchor_info.values() if x["kind"] == "chem")),
         "n_stat_anchor": int(sum(1 for x in anchor_info.values() if x["kind"] == "stat"))}
    kaps = []
    for dim in zeta_tab:
        j = Z_df.columns.get_loc(dim)
        g_chem = grades[:, j]
        g_stat = np.round(fuse_stat(zhat[:, j], mus[dim], stat_par[dim][0])).astype(int)
        if len(set(g_chem)) > 1 and len(set(g_stat)) > 1:
            kaps.append(cohen_kappa_score(g_chem, g_stat, weights="quadratic"))
    v["V1_化学vs统计_加权κ_均值"] = float(np.mean(kaps)) if kaps else None
    v["V1_可计算维数"] = len(kaps)
    v["V2_等级翻转率"] = float((boot_grades != grades[None]).mean())
    # V2b 跳级率（|Δ等级|≥2 占比——"大幅跳级"的操作化定义）与最大跳级
    v["V2b_跳级率_|d|>=2"] = float((np.abs(boot_grades.astype(int) - grades[None]) >= 2).mean())
    v["V2c_最大跳级"] = int(np.abs(boot_grades.astype(int) - grades[None]).max())
    # V1b 锚定 ρ 的 bootstrap 95% CI（化学锚维度，200 次）
    rho_ci = {}
    rng_ci = np.random.default_rng(C.seed_of(12))
    for dim, a in anchor_info.items():
        if a.get("kind") != "chem":
            continue
        comp = str(a["compound"])
        if comp.startswith("类OAV"):
            continue
        rhos = []
        zv, xv = Z_df[dim].values, Xc[comp].values
        for _ in range(200):
            idx = rng_ci.integers(0, len(zv), len(zv))
            r = stats.spearmanr(zv[idx], xv[idx]).statistic
            if np.isfinite(r):
                rhos.append(r)
        if rhos:
            rho_ci[dim] = [float(np.percentile(rhos, 2.5)), float(np.percentile(rhos, 97.5))]
    v["V1b_锚定ρ_CI"] = rho_ci
    # V3 结构相关 vs 5.csv（50×50，经桥接表重排对齐 4.csv 列序）
    valid = [j for j in range(50) if len(set(grades[:, j])) > 1]
    G = grades[:, valid]
    r5 = np.array([[stats.spearmanr(G[:, i], G[:, k]).statistic for k in range(G.shape[1])] for i in range(G.shape[1])])
    try:
        br = pd.read_csv(C.DERIVED + r"\感官标签桥接表.csv", encoding="utf-8-sig")
        partA = br[br["桥接目标代码"].astype(str).isin(Z_df.columns)]
        long2code = dict(zip(partA["原始名称"].astype(str).str.strip(),
                             partA["桥接目标代码"].astype(str).str.strip()))
        codes5 = [long2code.get(str(ix).strip(), None) for ix in d5.index]
        assert all(c is not None for c in codes5) and len(set(codes5)) == 50, "5.csv 索引桥接不全"
        pos = {c: i for i, c in enumerate(Z_df.columns)}
        ri = [pos[c] for c in codes5]  # 5.csv 行序 → Z_df 列序（对称阵行列同序）
        d5v = d5.values.astype(float)[np.ix_(ri, ri)]
        idx_set = set(valid)
        r5o = d5v[np.ix_(valid, valid)]
        m = ~np.eye(len(valid), dtype=bool)
        v["V3_结构相关vs5csv"] = float(stats.spearmanr(r5[m], r5o[m]).statistic)
    except Exception as e:
        v["V3_结构相关vs5csv"] = None
        v["V3_异常"] = str(e)
    # V4 类 OAV 相关 vs 6.csv：逐单元格复算在 q2 输出（这里报维度级）
    v["V4_状态"] = "逐单元格复算见 问题2_6csv复算对照.csv（第二复现证明）"
    # V5 表面效度
    grp = d4["tasting_category_fine"]
    sv = {}
    for st in ["Tripel", "Lambic", "Kriek", "Pils/Lager", "Blond"]:
        mm = (grp == st).values
        sv[st] = {dim: float(np.median(grades[mm, Z_df.columns.get_loc(dim)]))
                  for dim in ["A_esters_fruity", "F_esters_fruity", "acetic", "lactic", "diacetyl", "dms", "t2n"]}
    v["V5_表面效度"] = sv
    width = hi_q - lo_q
    v["V6_区间中位宽度"] = float(np.median(width))
    v["V6_宽度≤2占比"] = float((width <= 2).mean())
    with open(OUT + r"\问题1_验证族.json", "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=2, default=float)
    pd.DataFrame([dict(dim=d, **anchor_info[d],
                       mu_stat=mus[d], sigma_stat=stat_par[d][0], eps0=stat_par[d][3])
                  for d in Z_df.columns]).to_csv(
        C.FIGDATA + r"\F4_锚定分级表.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame({"dim": Z_df.columns, "median_width": np.median(width, 0),
                  "p_le2": (width <= 2).mean(0)}).to_csv(
        C.FIGDATA + r"\S2_区间信息量.csv", index=False, encoding="utf-8-sig")
    print("[Q1 DONE]", json.dumps({k: str(v[k]) for k in
        ["n_chem_anchor", "n_stat_anchor", "V1_化学vs统计_加权κ_均值", "V2_等级翻转率",
         "V6_区间中位宽度", "V6_宽度≤2占比"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
