# -*- coding: utf-8 -*-
"""问题 3 管线：D6 正式原型（M4 spec §7 / M5 spec §3）。
22 风格全跑（λ 分档自适应+长尾收缩重试）→ 质量门（NN 比 [0.45,2.0]+化学有效+KS 列占比）→
四件套评估 → 缺陷约束双口径 → 迁移主实验（Pils/Lager→Tripel）→ 画像（复用 Q1 层0+标定）。
"""
import json, os, sys
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(__file__))
import common as C

OUT = C.RESULTS
os.makedirs(C.FIGDATA, exist_ok=True)
SEED = 42
N_TRANSFER_SAMPLES = 1000

# 缺陷约束 4 化合物（D3）：列名/阈值/单位口径（浓度管线与 Q1 同源）
DEFECTS = {
    "DMS": ("DMS", 17.25, "官方"),
    "diacetyl": ("X2.3.butanedione", 0.29925, "官方(mg/L)"),
    "X4VG": ("X4VG", 0.206, "官方(mg/L)"),
    "t2n": ("X.E..2.nonenal", 0.05, "文献(μg/L,Santos2003)"),
}


def lam_for(n):
    if n >= 15:
        return 0.5
    if n >= 10:
        return 0.7
    return 0.85


_STYLE_TABLE: list = []


def _style_ord(st: str) -> int:
    """风格名→稳定序号（P0 修复：替代内建 hash——其跨进程加盐，破坏可复现性）。"""
    if not _STYLE_TABLE:
        _STYLE_TABLE.extend(sorted(pd.read_csv(C.ATT + r"\1.csv", low_memory=False)
                                   ["tasting_category_fine"].astype(str).unique()))
    return _STYLE_TABLE.index(st)


def norm_scores(S):
    """秩→正态得分（列独立）。"""
    n = S.shape[0]
    R = np.argsort(np.argsort(S, axis=0), axis=0) + 1
    return stats.norm.ppf(R / (n + 1))


def copula_sample(S, lam, size, rng):
    """经验边际 Gaussian copula：正态得分→收缩相关→采样→经验分位反变换。返回新样本。"""
    n, p = S.shape
    Z = norm_scores(S)
    Cz = np.cov(Z, rowvar=False)
    Czs = (1 - lam) * Cz + lam * np.diag(np.diag(Cz))
    Czs += np.eye(p) * 1e-8
    L = np.linalg.cholesky(Czs)
    Zs = rng.standard_normal((size, p)) @ L.T
    U = np.clip(stats.norm.cdf(Zs), 0.5 / n, 1 - 0.5 / n)
    out = np.empty_like(U)
    for k in range(p):
        out[:, k] = np.quantile(S[:, k], U[:, k])
    return out


def nn_ratio(real, synth, gmed, gq):
    """NN 判别比（IQR 尺度，同 D6 原型口径）。"""
    R = (real - gmed) / gq
    Sy = (synth - gmed) / gq

    def dmin(A, B):
        D = np.sqrt(((A[:, None, :] - B[None, :, :]) ** 2).sum(-1))
        return D.min(1)
    dd = np.sqrt(((R[:, None] - R[None]) ** 2).sum(-1)) + np.eye(len(R)) * 1e9
    d_real = np.median(dd.min(1))
    return float(np.median(dmin(Sy, R)) / d_real)


def ks_pass_ratio(real, synth):
    ps = [stats.ks_2samp(real[:, k], synth[:, k]).pvalue for k in range(real.shape[1])]
    return float(np.mean([p >= 0.05 for p in ps])), ps


def mmd_perm(x, y, rng, n_perm=1000):
    """RBF-MMD 置换检验（中位启发式带宽）。"""
    def mmd(a, b, g):
        K = lambda u, v: np.exp(-g * ((u[:, None] - v[None]) ** 2).sum(-1))
        kxx, kyy, kxy = K(a, a), K(b, b), K(a, b)
        n, m = len(a), len(b)
        return kxx.sum() - np.trace(kxx) + kyy.sum() - np.trace(kyy) - 2 * kxy.sum(), K(a, b)

    z = np.vstack([x, y])
    g = 1.0 / np.median(((z[:, None] - z[None]) ** 2).sum(-1)[np.triu_indices(len(z), 1)])
    obs = mmd(x, y, g)[0]
    cnt = 0
    for _ in range(n_perm):
        p = rng.permutation(len(z))
        a, b = z[p[:len(x)]], z[p[len(x):]]
        if mmd(a, b, g)[0] >= obs:
            cnt += 1
    return (cnt + 1) / (n_perm + 1)


def generate_style(S, lam, size, rng, gmed, gq):
    """clip 至风格值域 + 拒绝重采（D2：NN 比>3× 真实中位距离 → 重采，10 次上限）。
    验收判据=NN 比 ≤ 3.0（真实 LOO 中位距离为基准的比值口径）。"""
    lo, hi = S.min(0), S.max(0)
    for att in range(10):
        syn = copula_sample(S, lam, size, rng)
        syn = np.clip(syn, lo, hi)
        r = nn_ratio(S, syn, gmed, gq)
        if r <= 3.0:
            return syn, r, att
    return syn, r, att + 1  # 耗尽：末次+未达标标记


def generate_style_tuned(S, lam_default, size, rng, gmed, gq):
    """门驱动 λ 选择：先按分档缺省；若门未过（NN 比出 [0.45,2.0] 带），在 λ 阶梯内择优。
    返回 (syn, r, lam_used, retries, tuned:bool)。"""
    lam_list = [lam_default] + [l for l in [0.5, 0.7, 0.85, 0.95] if l != lam_default]
    best = None
    for lam in lam_list:
        syn, r, att = generate_style(S, lam, size, rng, gmed, gq)
        ok = 0.45 <= r <= 2.0
        if ok:
            return syn, r, lam, att, (lam != lam_default)
        if best is None or abs(r - 1.0) < abs(best[1] - 1.0):
            best = (syn, r, lam, att)
    syn, r, lam, att = best
    return syn, r, lam, att, True


def main():
    print("=" * 30, "Q3 pipeline", "=" * 30)
    d1, d4, *_ = C.load_raw()
    Xn, Xc = C.feature_space(d1)
    X = Xn.values
    feats = list(Xn.columns)
    thr = C.load_thresholds()
    groups = C.style_groups(d1)
    gmed = np.median(X, 0)
    iqr = np.quantile(X, 0.75, 0) - np.quantile(X, 0.25, 0)
    pos = iqr[iqr > 1e-12]
    gq = np.where(iqr > 1e-12, iqr, np.median(pos) if len(pos) else 1.0)  # 零 IQR 列（<25% 检出）用中位 IQR 代尺度
    rng = np.random.default_rng(SEED)

    # ---- 生成 + 质量门 ----
    print("[生成] 22 风格 copula（λ 分档）...")
    rows, coverage = [], {}
    for st, idx in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        S = X[idx]
        n = len(idx)
        lam0 = lam_for(n)
        syn, r_nn, lam, n_retry, tuned = generate_style_tuned(S, lam0, n, rng, gmed, gq)
        chem_valid = float(np.isfinite(syn).all())
        ks_ratio, _ = ks_pass_ratio(S, syn)
        passed = (0.45 <= r_nn <= 2.0) and chem_valid == 1.0 and ks_ratio >= 0.80
        # 长尾未过：层级收缩重试（先验混合 w=0.5）
        if not passed and n < 10:
            Sprior = np.vstack([S, X])
            syn2, r_nn2, lam2, n_retry2, tuned2 = generate_style_tuned(Sprior, 0.95, n, rng, gmed, gq)
            ks_ratio2, _ = ks_pass_ratio(S, syn2)
            passed2 = (0.45 <= r_nn2 <= 2.0) and ks_ratio2 >= 0.80
            if passed2 or abs(r_nn2 - 1.0) < abs(r_nn - 1.0):
                syn, r_nn, lam, n_retry, ks_ratio = syn2, r_nn2, lam2, n_retry2, ks_ratio2
                tuned = True
                passed = passed2
        coverage[st] = dict(n=n, lam_default=lam0, lam_used=lam, nn_ratio=round(r_nn, 3),
                            retries=n_retry, lam_tuned=bool(tuned),
                            ks_pass_ratio=round(ks_ratio, 3), passed=bool(passed))
        print(f"  {st:18s} n={n:2d} λ={lam}{'(调)' if tuned else ''} NN={r_nn:.2f} KS%={ks_ratio:.2f} {'过门' if passed else '未过'}")
        rows.append(pd.DataFrame(syn, columns=feats).assign(style=st, section="GEN"))
    gen_all = pd.concat(rows, ignore_index=True)
    # 汇总列恒等式重建：4 个派生汇总列(_sum)独立采样会破坏与成员列的求和关系——
    # 用全数据线性映射从其余 230 列重建（全数据 R² 落档披露）
    from sklearn.linear_model import LinearRegression
    sum_cols = [c for c in feats if c in C.DERIVED_SUM]
    sum_rebuild_r2 = {}
    for sc in sum_cols:
        members = [c for c in feats if c != sc]
        midx = [feats.index(c) for c in members]
        Xmem, ysum = X[:, midx], X[:, feats.index(sc)]
        lr = LinearRegression().fit(Xmem, ysum)
        sum_rebuild_r2[sc] = round(float(lr.score(Xmem, ysum)), 4)
        gen_all.loc[gen_all["section"] == "GEN", sc] = lr.predict(
            gen_all.loc[gen_all["section"] == "GEN", members].values)
    print(f"[恒等式] 汇总列线性重建 R²: {sum_rebuild_r2}")
    must_fail = [s for s in C.MUST_PASS_STYLES if not coverage.get(s, {}).get("passed")]
    if must_fail:
        print(f"[!!DG-B2] 点名风格未过质量门: {must_fail}（上报用户，不自动处理）")
    # 基线对照（评审补强）：λ=1.0 独立列基线 与 风格均值+对角噪声基线 的质量门表现
    print("[基线] λ=1.0（列独立）与 风格均值+噪声 对照 ...")
    baselines = {}
    rng_b = np.random.default_rng(C.seed_of(15))
    for st in sorted(groups, key=lambda s: -len(groups[s]))[:8]:
        S = X[groups[st]]
        n = len(S)
        b1 = np.clip(copula_sample(S, 1.0, n, rng_b), S.min(0), S.max(0))  # 列独立
        noise = np.sqrt(np.diag(np.cov(S, rowvar=False)).clip(min=1e-18))   # 均值+对角噪声
        b2 = np.clip(S.mean(0)[None, :] + rng_b.standard_normal((n, X.shape[1])) * noise[None, :],
                     S.min(0), S.max(0))
        baselines[st] = dict(
            indep_nn=round(nn_ratio(S, b1, gmed, gq), 2), indep_ks=round(ks_pass_ratio(S, b1)[0], 2),
            meannoise_nn=round(nn_ratio(S, b2, gmed, gq), 2), meannoise_ks=round(ks_pass_ratio(S, b2)[0], 2))
    pd.DataFrame(baselines).T.to_csv(OUT + r"\问题3_基线对照.csv", encoding="utf-8-sig")
    print("  基线:", json.dumps(baselines, ensure_ascii=False))
    # 四件套：MMD 置换 + 聚合 KS（真实对真实基准）
    print("[评估] 四件套 ...")
    evals = {}
    for st, idx in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        if not coverage[st]["passed"]:
            continue
        S = X[idx]
        syn = gen_all[(gen_all["style"] == st)][feats].values
        p_mmd = mmd_perm(S[: len(S) // 2], S[len(S) // 2:], rng)  # 基准校准项
        p_mmd_s = mmd_perm(S, syn, rng)
        # P0 修复（D9 评审 2026-10-24）：原 hash(st) 跨进程加盐不可复现，改风格名稳定序号派生
        rng2 = np.random.default_rng(SEED + _style_ord(st) % 1000)
        ks_base = []
        for _ in range(100):
            h = len(S) // 2
            pp = rng2.permutation(len(S))
            a, b = S[pp[:h]], S[pp[h:2 * h]]
            ks_base.append(np.median([stats.ks_2samp(a[:, k], b[:, k]).statistic for k in range(S.shape[1])]))
        ks_synth = np.median([stats.ks_2samp(S[:, k], syn[:, k]).statistic for k in range(S.shape[1])])
        evals[st] = dict(nn_ratio=coverage[st]["nn_ratio"], mmd_p=round(p_mmd_s, 4),
                         mmd_baseline_split=round(p_mmd, 4),
                         ks_median=round(float(ks_synth), 4),
                         ks_real2real_median=round(float(np.median(ks_base)), 4))
    pd.DataFrame(evals).T.to_csv(OUT + r"\问题3_四件套评估.csv", encoding="utf-8-sig")
    json.dump(coverage, open(OUT + r"\问题3_质量门覆盖.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    # ---- 缺陷 OAV（真实基线 + 生成谱检查）----
    def defect_oav(df_vals):
        out = {}
        for name, (col, t, src) in DEFECTS.items():
            out[name] = df_vals[:, feats.index(col)] if col in feats else None
        return out

    # ---- 迁移：Pils/Lager → Tripel ----
    print("[迁移] Pils/Lager 11 款 → Tripel ...")
    src_idx = groups.get("Pils/Lager", [])
    tgt_S = X[groups["Tripel"]]
    transfer_rows, defect_rows, transfer_mats = [], [], []
    # Q1 依赖：读取已产出的层0 模型预测与标定（若 Q1 未跑，先跳过画像段）
    for rank_metric in ["euclid"]:
        for si in src_idx:
            src = X[si]
            feas = []
            for _ in range(10):  # 10×1000 批次直至可行集非空（S24）
                cand = copula_sample(tgt_S, 0.5, N_TRANSFER_SAMPLES, rng)
                cand = np.clip(cand, tgt_S.min(0), tgt_S.max(0))
                ok = np.ones(len(cand), bool)
                for name, (col, t, src2) in DEFECTS.items():
                    k = feats.index(col)
                    ok &= cand[:, k] <= src[k]  # log 空间 ≤ 源 ⇔ 浓度 ≤ 源 ⇔ OAV ≤ 源（严格口径）
                feas.append(cand[ok])
                if len(feas[-1]):
                    break
            n_feas_true = sum(len(f) for f in feas)
            if n_feas_true:
                pool = np.vstack([f for f in feas if len(f)])
                status = "可行集筛选"
            else:
                # S24 投影精修：违约缺陷坐标钉至源水平（box 投影=「不恶化」边界），披露
                pool = cand.copy()
                for name, (col, t, _) in DEFECTS.items():
                    k = feats.index(col)
                    pool[:, k] = np.minimum(pool[:, k], src[k])
                status = "投影精修(可行集空,严格口径边界)"
            d = np.sqrt((((pool - src) / gq) ** 2).sum(1))
            best = pool[int(np.argmin(d))]
            # 迁移距离基准：源/迁移谱 到 Tripel 质心 与 相互距离（IQR 尺度）
            tgt_cent = tgt_S.mean(0)
            transfer_rows.append(dict(
                src_beer=int(d1["beer"].iloc[si]), src_style="Pils/Lager", tgt_style="Tripel",
                status=status, dist_src_to_best=float(d.min()), n_feasible=n_feas_true,
                dist_src_to_tgtcent=float(np.sqrt((((src - tgt_cent) / gq) ** 2).sum())),
                dist_best_to_tgtcent=float(np.sqrt((((best - tgt_cent) / gq) ** 2).sum())),
                dist_best_to_src=float(np.sqrt((((best - src) / gq) ** 2).sum()))))
            transfer_mats.append(best)
            for name, (col, t, src3) in DEFECTS.items():
                k = feats.index(col)
                defect_rows.append(dict(beer=int(d1["beer"].iloc[si]), compound=name,
                                        src_conc_log=float(src[k]), moved_conc_log=float(best[k]),
                                        src_oav=float(10 ** src[k] / t) if col not in thr else float(10 ** src[k] / thr[col][0]),
                                        moved_oav=float(10 ** best[k] / t),
                                        strict_ok=bool(best[k] <= src[k])))
    tr = pd.DataFrame(transfer_rows)
    tr.to_csv(OUT + r"\问题3_迁移结果.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(defect_rows).to_csv(OUT + r"\问题3_缺陷约束严格口径.csv", index=False, encoding="utf-8-sig")
    # 迁移谱落盘（stale_hops 感官级约束与距离复核用）
    pd.DataFrame(np.array(transfer_mats), columns=feats).assign(
        src_beer=tr["src_beer"].values, status=tr["status"].values).to_csv(
        OUT + r"\问题3_迁移谱.csv", index=False, encoding="utf-8-sig")
    # t2n 阈值敏感性（0.035/0.05/0.1 三档下的严格约束达标重计——OAV 比值对阈值成反比，可行集重估）
    k_t2n = feats.index("X.E..2.nonenal")
    t2n_sens = []
    tmats = np.array(transfer_mats)
    for thr_t2n in [0.035, 0.05, 0.1]:
        ok_all = True
        detail = []
        for r_i, si in enumerate(src_idx):
            ok = tmats[r_i, k_t2n] <= X[si, k_t2n]  # 约束与阈值无关（浓度≤源），阈值只影响"超阈流行率"叙事
            detail.append(bool(ok))
            ok_all &= ok
        t2n_sens.append(dict(threshold=thr_t2n, strict_ok_all=ok_all,
                             note="严格口径为浓度比较、对阈值免疫；阈值档位仅改变超阈流行率叙事"))
    pd.DataFrame(t2n_sens).to_csv(OUT + r"\问题3_t2n阈值敏感性.csv", index=False, encoding="utf-8-sig")

    # ---- 画像（生成谱→Q1 层0→标定；需 Q1 产出）----
    prof_path = OUT + r"\问题1_感官评分表.csv"
    q1_ok = os.path.exists(prof_path)
    if q1_ok:
        print("[画像] 复用 Q1 层0（重新拟合 ENet 主模型于全样本）...")
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import MultiTaskElasticNet
        Z_df = d4[C.sensory_dims(d4)]
        m = Pipeline([("sc", StandardScaler()),
                      ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))]).fit(X, Z_df.values)
        f4 = pd.read_csv(C.FIGDATA + r"\F4_锚定分级表.csv", encoding="utf-8-sig")
        f4i = f4.set_index("dim")
        import q1_pipeline as Q1
        # 化学锚维度：全数据标定切点（与 Q1 同源）复建
        zeta_q3 = {}
        thr_thr = thr
        LIT = {"X.E..2.nonenal": 0.05, "limonene": 200.0, "eugenol": 40.0}
        for dim in Z_df.columns:
            if dim not in f4i.index or f4i.loc[dim, "kind"] != "chem":
                continue
            comp = str(f4i.loc[dim, "compound"])
            if comp.startswith("类OAV"):
                cls = comp[5:-1]
                s1_ = pd.read_excel(C.ZEN + r"\supplemental.xlsx", sheet_name="Supplementary Table S1")
                s1_.columns = [str(c).strip() for c in s1_.columns]
                s1_["Origin_main"] = s1_["Origin"].astype(str).str.split(",").str[0].str.strip()
                th_all = pd.read_excel(C.ATT + r"\8.xlsx", sheet_name="Sensory thresholds")
                disp2o = {str(k).strip().lower(): v for k, v in zip(s1_["Compound"], s1_["Origin_main"])}
                col2o = {str(r.field_name_R).strip(): disp2o.get(str(r.chemical_name).strip().lower())
                         for r in th_all.itertuples()}
                members = [c_ for c_ in Xc.columns if c_ in thr_thr and col2o.get(c_) == cls]
                if members:
                    oav = pd.concat([ (Xc[c_] / thr_thr[c_][0]).clip(lower=1e-4) for c_ in members], axis=1).max(axis=1).values
            elif comp in LIT:
                oav = (Xc[comp] / LIT[comp]).clip(lower=1e-4).values
            elif comp in thr_thr:
                oav = (Xc[comp] / thr_thr[comp][0]).clip(lower=1e-4).values
            else:
                continue
            zt = Q1.chem_cutpoints(Z_df[dim].values, oav, 10.0)
            if zt is not None:
                zeta_q3[dim] = zt
        prof_rows = []
        B = 200
        rng_p = np.random.default_rng(C.seed_of(13))
        from sklearn.base import clone as sk_clone
        n_full = len(X)
        Z_full = Z_df.values
        anchor_dims_idx = [j for j, d_ in enumerate(Z_df.columns)
                           if d_ in zeta_q3 or (d_ in f4i.index and pd.notna(f4i.loc[d_, "mu_stat"]))]
        for st in [s for s in coverage if coverage[s]["passed"]]:
            # D5 一级降级：加生成次数（4n≥40）→ 画像区间=生成谱预测分布区间（非参数不确定性，披露）
            S_st = X[groups[st]]
            rng_big = np.random.default_rng(C.seed_of(14, _style_ord(st) % 900))
            syn, _, _ = generate_style(S_st, coverage[st]["lam_used"], max(4 * len(S_st), 40), rng_big, gmed, gq)
            zh0 = m.predict(syn)
            for j in anchor_dims_idx:
                d_ = Z_df.columns[j]
                if d_ in zeta_q3:
                    g_ = np.round(Q1.fuse_chem(zh0[:, j], zeta_q3[d_])).astype(int)
                    s_vals = Q1.fuse_chem(zh0[:, j], zeta_q3[d_])
                else:
                    mu, sg = float(f4i.loc[d_, "mu_stat"]), float(f4i.loc[d_, "sigma_stat"])
                    g_ = np.round(Q1.fuse_stat(zh0[:, j], mu, sg)).astype(int)
                    s_vals = Q1.fuse_stat(zh0[:, j], mu, sg)
                prof_rows.append(dict(style=st, dim=d_, grade=int(np.round(np.median(s_vals))),
                                      s_hat=round(float(np.mean(s_vals)), 3),
                                      ci_lo=int(np.percentile(g_, 2.5)),
                                      ci_hi=int(np.percentile(g_, 97.5))))
        prof = pd.DataFrame(prof_rows)
        prof.to_csv(OUT + r"\问题3_生成画像.csv", index=False, encoding="utf-8-sig")
        width = (prof["ci_hi"] - prof["ci_lo"]).dropna()
        print(f"[画像] 区间中位宽度={width.median() if len(width) else 'NA'}")
    json.dump(dict(coverage_summary={k: v["passed"] for k, v in coverage.items()},
                   must_fail=must_fail),
              open(OUT + r"\问题3_汇总.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    # figures_data
    pd.DataFrame(coverage).T.reset_index(names="style").to_csv(
        C.FIGDATA + r"\S4_质量门覆盖.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(evals).T.reset_index(names="style").to_csv(
        C.FIGDATA + r"\F5_四件套.csv", index=False, encoding="utf-8-sig")
    print("[Q3 DONE] must_fail =", must_fail)


if __name__ == "__main__":
    main()
