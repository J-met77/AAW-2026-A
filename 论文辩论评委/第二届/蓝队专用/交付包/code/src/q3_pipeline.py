# -*- coding: utf-8 -*-
"""q3_pipeline.py · 问题 3 主管线（MOD-06；票据 T19–T22）。

风格条件 Gaussian copula 生成链（22 风格×1000 样本）→ 质量门（点名 4 风格必过）→
四件套评估 → 相关结构保真对照 → 缺陷约束双口径迁移（Pils/Lager 11 款→Tripel）→
生成画像（1100 行）→ 九件+两补充件交付；t2n 阈值敏感性。

依赖：common（B1 包，唯一公共依赖）与 q1_pipeline（画像链/感官级约束，B1 算法库）。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

# --- common 依赖（契约 §2；B1 落位前 seed_of 以契约字面 fallback，D7 报告登记） ---
try:  # pragma: no cover - 分支取决于 B1 是否在位
    from common import seed_of
except ImportError:  # 契约 §2 逐字：seed_of(exp_id,sub)=42+1000*exp_id+sub
    def seed_of(exp_id: int, sub: int = 0) -> int:
        return 42 + 1000 * exp_id + sub

MUST_PASS_STYLES = ["Tripel", "Kriek", "Lambic", "Pils/Lager"]  # 契约 §2 常量（common 同款）
DERIVED_SUM = ["esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"]


def _transfer_predicates(conc_vec, conc_cols, src_conc, src_grade, predict) -> dict:
    """迁移约束谓词工厂（D9#11：run() 内联闭包提取为命名助手）。

    - oav_ok/sense_ok：行级 4 化合物浓度≤源 + stale_hops 预测等级≤源；
    - feasible：向量版（池级批量预测，供 transfer_one feasible_fn）；
    - sense_after：投影精修钉定后的 stale_hops 复检。
    """
    def _row_conc_ok(row):
        return all(float(conc_vec(row.to_frame().T, c)[0]) <= src_conc[c] + 1e-12
                   for c in conc_cols)

    def _grade(row):
        return int(predict(row.to_frame().T)["grades"]["stale_hops"].iloc[0])

    def feasible(pool):
        ok = np.ones(len(pool), dtype=bool)
        for c in conc_cols:
            ok &= conc_vec(pool, c) <= src_conc[c] + 1e-12
        ok &= predict(pool)["grades"]["stale_hops"].to_numpy(dtype=int) <= src_grade
        return ok.tolist()

    return {"oav_ok": _row_conc_ok,
            "sense_ok": lambda row: _grade(row) <= src_grade,
            "sense_after": lambda row: _grade(row) <= src_grade,
            "feasible": feasible}


def _fixed_sampler_factory(model, seed):
    """定种子采样器工厂（t2n 敏感性用：每档重置同种子→隔离阈值效应免采样噪声）。"""
    def factory():
        rng = np.random.default_rng(seed)
        return lambda k: draw_copula(model, k, rng)
    return factory


def run(smoke: bool = False) -> None:
    """问题 3 全链条：22 风格生成（逐风格打印名+λ+门结果）→四件套/保真/基线→
    迁移（Pils/Lager 11 款→Tripel）→画像→九件+两补充件+F5/S4 落盘。

    smoke=True：每风格生成 100 样本、MMD 置换 100、聚合 KS 50 次、迁移扩展 3 轮。
    """
    import json
    import os

    import common

    d1, d4, *_ = common.load_raw()
    dims = common.sensory_dims()
    Xn, Xc = common.feature_space()
    z = d4[dims]
    groups = common.style_groups()
    style_order = sorted(groups)  # 风格排序序号（0 基，裁定书 §六）
    dd = common.load_dict()
    col_types = dict(zip(dd["列名"], dd["量纲类别"]))
    n_gen = 100 if smoke else 1000
    mmd_perms = 100 if smoke else 1000
    agg_splits = 50 if smoke else 200
    # ---- R24 派生列映射（补裁-01：R² 报告+披露线）----
    members = load_derived_members(
        os.path.join(common.DERIVED, "中间档", "派生列成员清单.csv"))
    fit = fit_derived_map(Xn, members)
    print("[q3] 派生列 R24 无截距 OLS R2：",
          {k: round(v, 4) for k, v in fit["r2"].items()})
    if fit["below_line"]:
        print(f"[q3 披露·补裁-01] 未达 0.98 线：{fit['below_line']}"
              f"（归因 LOD 删失占位，成员集维持语义归类不变，生成样本仍按该映射统一重写）")
    # ---- 22 风格生成+质量门+四件套+保真+基线 ----
    gates, four, fidelity_rows, baseline_rows = {}, {}, [], []
    gen_by_style = {}
    exhausted_total = {}
    for si, style in enumerate(style_order):
        real = Xn.iloc[groups[style]]
        rng = np.random.default_rng(seed_of(31, si))
        model = fit_copula(real)
        sampler = (lambda k, _m=model, _r=rng: draw_copula(_m, k, _r))
        gen, exhausted = rejection_resample(sampler(n_gen), real, rng, sampler)
        gen = rebuild_derived(gen, fit)
        exhausted_total[style] = exhausted
        gates[style] = quality_gate(style, gen, real, col_types,
                                    derived_fit=fit)
        four[style] = four_eval(style, gen, real, col_types, derived_fit=fit,
                                mmd_perms=mmd_perms, agg_splits=agg_splits)
        fidelity_rows.append((style, "生成vs真实", corr_fidelity(gen, real)))
        rng_b = np.random.default_rng(seed_of(31, si))
        base = baselines(style, real, n_gen, rng_b)
        iqr_b = column_iqr(real)
        for label, bdf in base.items():
            fidelity_rows.append((style, f"{label}基线", corr_fidelity(bdf, real)))
            baseline_rows.append((style, label, nn_ratio(bdf, real, iqr_b),
                                  ks_share(bdf, real)))
        gen_by_style[style] = gen
        g = gates[style]
        print(f"[q3] {style}: n={g['n']} lam={g['λ']} "
              f"门={'过' if g['通过'] else '未过'} NN={g['NN比']:.3f} "
              f"KS={g['KS占比']:.0%} 化学={g['化学有效率']:.0%} 耗尽={exhausted}")
    gen_fid = [f for _, c, f in fidelity_rows if c == "生成vs真实"]
    if gen_fid and max(gen_fid) < 0.1:
        raise RuntimeError("[停机上报·MOD-06 §七] 相关结构保真全风格 <0.1，区分力失效")
    n_pass = sum(1 for g in gates.values() if g["通过"])
    print(f"[q3] 质量门覆盖 {n_pass}/{len(gates)}（区分力边界披露见汇总）")
    # ---- 迁移（R26/R27）：Pils/Lager 11 款→Tripel ----
    predict = make_q1_adapter()
    internal_path = os.path.join(common.RESULTS, "问题1_内部_三列组.csv")
    internal = pd.read_csv(internal_path, encoding="utf-8-sig")
    src_grade_map = {str(b): int(g)
                     for b, g in zip(internal["beer"], internal["stale_hops_等级"])}
    thr_tab = common.load_thresholds()
    lit = common.load_lit_thresholds()[0]
    defect = [("DMS", "DMS"), ("X2.3.butanedione", "diacetyl"),
              ("X4VG", "4VG"), ("X.E..2.nonenal", "t2n")]
    thr_of = {"DMS": thr_tab["DMS"][0],
              "X2.3.butanedione": thr_tab["X2.3.butanedione"][0],
              "X4VG": thr_tab["X4VG"][0],
              "X.E..2.nonenal": t2n_main_threshold(lit)}
    eps_of = {}
    for col, _ in defect:
        if col_types.get(col) in ("原始浓度", "派生汇总"):
            eps_of[col] = float(np.median(10.0 ** Xn[col].to_numpy(dtype=float)
                                          - Xc[col].to_numpy(dtype=float)))
    conc_cols = [c for c, _ in defect]

    def conc_vec(df, col):
        return 10.0 ** df[col].to_numpy(dtype=float) - eps_of.get(col, 0.0)

    tripel_real = Xn.iloc[groups["Tripel"]]
    tripel_model = fit_copula(tripel_real)
    t_iqr = column_iqr(tripel_real)
    t_centroid = tripel_real.mean(axis=0).to_numpy(dtype=float)
    tripel_p95_conc = {c: float(np.percentile(conc_vec(tripel_real, c), 95))
                       for c in conc_cols}
    src_positions = groups.get("Pils/Lager", [])
    transfer_rows, defect_rows, sense_rows, spectra_rows, t2n_rows = [], [], [], [], []
    n_direct = 0
    for idx, pos in enumerate(src_positions):
        beer = str(d1.iloc[pos]["beer"])
        source_row = Xn.iloc[pos]
        src_grade = int(src_grade_map[beer])
        src_conc = {c: float(conc_vec(source_row.to_frame().T, c)[0])
                    for c in conc_cols}
        rng = np.random.default_rng(seed_of(32, idx))
        sampler = (lambda k, _r=rng: draw_copula(tripel_model, k, _r))
        preds = _transfer_predicates(conc_vec, conc_cols, src_conc, src_grade,
                                     predict)
        res = transfer_one(
            source_row, sampler(n_gen), preds["oav_ok"], preds["sense_ok"],
            iqr=t_iqr, centroid=t_centroid, pin_cols=conc_cols,
            derived_rebuild=lambda df: rebuild_derived(df, fit),
            sense_check_after=preds["sense_after"], extend_sampler=sampler,
            max_extend=3 if smoke else 10, feasible_fn=preds["feasible"])
        n_direct += int(res["方式"] == "直接命中")
        spec = res["迁移谱"]
        transfer_rows.append([beer, "Tripel", res["方式"], res["距源距离"],
                              res["距Tripel质心_迁移"], res["距Tripel质心_源"],
                              res["缩短比"], res["有效基准成立"]])
        mig_pred = int(predict(spec.to_frame().T)["grades"]["stale_hops"].iloc[0])
        sense_rows.append([beer, src_grade, mig_pred, res["感官级达标"],
                           max(0, mig_pred - src_grade),
                           max(0, mig_pred - src_grade) <= 1])
        posthoc = res["方式"] == "投影精修"
        for c, label in defect:
            oav_src = src_conc[c] / thr_of[c]
            oav_mig = float(conc_vec(spec.to_frame().T, c)[0]) / thr_of[c]
            defect_rows.append([beer, label, oav_src, oav_mig,
                                oav_mig <= oav_src + 1e-12,
                                bool(posthoc and oav_mig <= oav_src + 1e-12)])
        spectra_rows.append({"beer": beer, **{c: float(spec[c]) for c in Xn.columns}})
        # t2n 敏感性（档2-a 三档；相对约束 OAV<=OAV_源 对阈值不变——如实报不敏感）
        t2n_rows.extend(t2n_sensitivity_rows(
            [(beer, source_row)],
            _fixed_sampler_factory(tripel_model, seed_of(32, idx)),
            lambda t: preds["oav_ok"], preds["sense_ok"], t_iqr,
            t_centroid, conc_cols, lambda df: rebuild_derived(df, fit),
            preds["sense_after"],
            lambda sp, t, _sc=src_conc: sum(
                int(float(conc_vec(sp.to_frame().T, c)[0]) <= _sc[c] + 1e-12)
                for c in conc_cols),
            pool_size=n_gen, max_extend=3 if smoke else 10).to_dict("records"))
        print(f"[q3 迁移] {idx + 1}/{len(src_positions)} {beer}: {res['方式']} "
              f"缩短比={res['缩短比']:.3f} "
              f"感官级={'达标' if res['感官级达标'] else '超差披露'}")
    # ---- 画像（R22）----
    prof = profile(gen_by_style, predict)
    # ---- λ 附录扫描 ----
    lam_scan = {}
    for lam in (0.3, 0.5, 0.7, 0.85, 0.95):
        nn_list = []
        for si, style in enumerate(style_order):
            real = Xn.iloc[groups[style]]
            rng = np.random.default_rng(seed_of(31, si))
            g = draw_copula(fit_copula(real, lam=lam), n_gen, rng)
            nn_list.append(nn_ratio(g, real, column_iqr(real)))
        lam_scan[lam] = float(np.median(nn_list))
    print("[q3] λ 附录扫描 NN 比中位：",
          {k: round(v, 3) for k, v in lam_scan.items()})
    # ---- 敏感口径并列（OAV^迁移<=max(OAV^源, Tripel P95)）----
    label2col = {lb: c for c, lb in defect}
    sens_ok = 0
    for r in defect_rows:
        col = label2col[r[1]]
        bound = max(r[2], tripel_p95_conc[col] / thr_of[col])
        sens_ok += int(r[3] <= bound + 1e-12)
    ctx = {
        "gates": gates, "four": four,
        "passed": {st: gates[st]["通过"] for st in gates},
        "fidelity": fidelity_rows, "baseline_rows": baseline_rows,
        "transfer_rows": transfer_rows, "defect_rows": defect_rows,
        "profile_rows": prof.to_dict("records") if len(prof) else [],
        "t2n_rows": t2n_rows,
        "spectra": pd.DataFrame(spectra_rows, columns=["beer"] + list(Xn.columns)),
        "sense_rows": sense_rows,
        "derived_r2": {k: float(v) for k, v in fit["r2"].items()},
        "derived_below_line": list(fit["below_line"]),
    }
    produce_q3_outputs(ctx, common.RESULTS)
    # 汇总增补（敏感口径并列/λ 扫描/耗尽率/直接命中计数）
    with open(os.path.join(common.RESULTS, "问题3_汇总.json"), encoding="utf-8") as fh:
        summary = json.load(fh)
    summary["敏感口径并列"] = f"{sens_ok}/{len(defect_rows)}"
    summary["λ附录扫描_NN中位"] = {str(k): v for k, v in lam_scan.items()}
    summary["重采耗尽率"] = {st: exhausted_total[st] / n_gen
                       for st in exhausted_total}
    summary["直接命中款数"] = f"{n_direct}/{len(src_positions)}"
    with open(os.path.join(common.RESULTS, "问题3_汇总.json"), "w",
              encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    print(f"[q3] 完成：门 {n_pass}/{len(gates)}、迁移直接命中 {n_direct}/"
          f"{len(src_positions)}、画像 {len(prof)} 行、九件+两补充件+F5/S4 落盘")


# ===================== T19 · copula 生成核心（R21/R23/R24，D6-P2） =====================

def normal_scores(x_style: pd.DataFrame) -> pd.DataFrame:
    """秩→u=(r−0.5)/n→Φ⁻¹（R21；端点与 clip[0.5/n,1−0.5/n] 自洽）。

    常数列：全部并列平均秩→u=0.5→z=0（std=0，由 shrink_corr 常数列防护接管）。
    """
    ranks = x_style.rank(method="average")
    n = len(x_style)
    u = (ranks - 0.5) / n
    return pd.DataFrame(norm.ppf(u.to_numpy(dtype=float)),
                        index=x_style.index, columns=x_style.columns)


def lam_tier(n: int) -> float:
    """收缩 λ 分档（规格 §5.1）：n≥15→0.5；10–14→0.7；<10→0.85。"""
    if n >= 15:
        return 0.5
    if n >= 10:
        return 0.7
    return 0.85


def chol_with_escalation(matrix: np.ndarray):
    """Cholesky 带 ε 升级路径（R21）：ε=1e-6 →失败→ 1e-4（披露）→再失败→停机上报。

    返回 (L, epsilon_used, escalated)。注意收缩后 Σ_λ 特征值下界=λ+ε>0，
    理论上不触发升级；路径为防御性预注册（近奇异浮点边界）。
    """
    p = matrix.shape[0]
    for eps, escalated in ((1e-6, False), (1e-4, True)):
        try:
            L = np.linalg.cholesky(matrix + eps * np.eye(p))
            return L, eps, escalated
        except np.linalg.LinAlgError:
            continue
    raise RuntimeError("[停机上报·R21] Cholesky 于 ε=1e-4 仍失败：相关矩阵非正定")


def shrink_corr(Z: pd.DataFrame, lam: float):
    """Σ_λ=(1−λ)Σ̂+λ·diag(Σ̂)+εI（D6-P2）+组内常数列防护。

    常数列（std=0）：与任何列的相关置 0、对角 1；生成=观测常值（实测 Faro 13/Kriek 2 列）。
    返回 (L, info)；info={sigma, epsilon, epsilon_escalated, const_cols}。
    """
    arr = Z.to_numpy(dtype=float)
    cols = list(Z.columns)
    std = arr.std(axis=0, ddof=1)
    const_cols = [c for c, s in zip(cols, std) if s == 0.0]
    sigma = np.corrcoef(arr, rowvar=False)
    sigma = np.nan_to_num(sigma, nan=0.0)
    for j, c in enumerate(cols):
        if c in const_cols:
            sigma[j, :] = 0.0
            sigma[:, j] = 0.0
            sigma[j, j] = 1.0
    sigma_lam = (1.0 - lam) * sigma + lam * np.diag(np.diag(sigma))
    L, eps, escalated = chol_with_escalation(sigma_lam)
    info = {"sigma": sigma_lam, "epsilon": eps,
            "epsilon_escalated": escalated, "const_cols": const_cols}
    return L, info


def _empirical_inverse(u_col: np.ndarray, obs_col: np.ndarray) -> np.ndarray:
    """经验分位反变换：np.interp 于 (arange(n)+0.5)/n 概率点（实现自由度，端点闭合）。"""
    srt = np.sort(obs_col)
    n = len(srt)
    probs = (np.arange(n) + 0.5) / n
    return np.interp(u_col, probs, srt)


def copula_draw(real: pd.DataFrame, n_gen: int, rng, lam: float | None = None) -> pd.DataFrame:
    """风格条件 Gaussian copula 采样（规格 §5.1 链条）：

    秩→正态得分→Σ_λ→Cholesky 采样→Φ→clip[0.5/n,1−0.5/n]→经验分位反变换
    →逐列裁剪至风格观测值域。常数列自动生成=观测常值。
    """
    n, p = real.shape
    lam = lam_tier(n) if lam is None else lam
    Z = normal_scores(real)
    L, _info = shrink_corr(Z, lam)
    Zs = rng.standard_normal((n_gen, p)) @ L.T
    U = np.clip(norm.cdf(Zs), 0.5 / n, 1 - 0.5 / n)
    arr = real.to_numpy(dtype=float)
    out = np.empty_like(U)
    for j in range(p):
        out[:, j] = np.clip(_empirical_inverse(U[:, j], arr[:, j]),
                            arr[:, j].min(), arr[:, j].max())
    return pd.DataFrame(out, columns=real.columns)


def column_iqr(real: pd.DataFrame) -> np.ndarray:
    """该风格列 IQR（等权欧氏尺度；IQR=0 列尺度记 1，常数列距离贡献恒 0）。"""
    arr = real.to_numpy(dtype=float)
    q75 = np.percentile(arr, 75, axis=0)
    q25 = np.percentile(arr, 25, axis=0)
    iqr = q75 - q25
    iqr = np.where(iqr > 0, iqr, 1.0)
    return iqr


def _scaled_dist(A: np.ndarray, B: np.ndarray, iqr: np.ndarray) -> np.ndarray:
    diff = A[:, None, :] - B[None, :, :]
    return np.sqrt(((diff / iqr[None, None, :]) ** 2).sum(axis=2))


def nn_ratio(gen: pd.DataFrame, real: pd.DataFrame, iqr: np.ndarray) -> float:
    """Schilling 1-NN 判别比（R23 标准形）：

    median_gen(d(x̂,最近真实)) / median_real(LOO 最近邻距离)，IQR 等权欧氏。
    """
    g = gen.to_numpy(dtype=float)
    r = real.to_numpy(dtype=float)
    d_gen = _scaled_dist(g, r, iqr).min(axis=1)
    d_real = _scaled_dist(r, r, iqr)
    np.fill_diagonal(d_real, np.inf)
    loo = d_real.min(axis=1)
    return float(np.median(d_gen) / np.median(loo))


def row_nn_distances(gen: pd.DataFrame, real: pd.DataFrame,
                     iqr: np.ndarray) -> np.ndarray:
    """逐生成行到最近真实行的 IQR 尺度距离（拒绝重采判据用）。"""
    return _scaled_dist(gen.to_numpy(dtype=float), real.to_numpy(dtype=float),
                        iqr).min(axis=1)


def loo_median(real: pd.DataFrame, iqr: np.ndarray) -> float:
    d = _scaled_dist(real.to_numpy(dtype=float), real.to_numpy(dtype=float), iqr)
    np.fill_diagonal(d, np.inf)
    return float(np.median(d.min(axis=1)))


def rejection_resample(gen: pd.DataFrame, real: pd.DataFrame, rng,
                       sampler, max_attempts: int = 10):
    """R23 拒绝重采：NN 距离>3×真实 LOO 中位的行整行重采，≤10 次；第 10 次仍超=保留
    +"耗尽"标记（返回耗尽计数，耗尽率随交付件披露）。rng 为接口保留（采样器闭包已绑定
    copula rng；D7 报告登记）。返回 (gen, exhausted_count)。
    """
    iqr = column_iqr(real)
    thr = 3.0 * loo_median(real, iqr)
    out = gen.copy()
    exhausted = 0
    for i in range(len(out)):
        d = row_nn_distances(out.iloc[[i]], real, iqr)[0]
        if d <= thr:
            continue
        replaced = False
        for _ in range(max_attempts):
            cand = sampler(1)
            d_new = row_nn_distances(cand, real, iqr)[0]
            out.iloc[i] = cand.iloc[0]
            if d_new <= thr:
                replaced = True
                break
        if not replaced:
            exhausted += 1
    return out, exhausted


# ===================== T20 · 质量门与四件套评估（R23/R25/R28） =====================

DISCRIMINATION_NOTE = (
    "质量门区分力边界如实披露：经验边际精确保形使逐列 KS 近自动通过；列独立基线的 "
    "NN 比亦落在 [0.45,2.0] 带内。真判别证据=相关结构保真对照（231×231 元素级 "
    "Spearman，规格 §5.2）。另有内禀限制：对拟合样本评估、无留出集；MMD 不拒绝不等于"
    "生成=真实。"
)


def chemical_validity(gen: pd.DataFrame, real: pd.DataFrame,
                      col_types: dict, derived_cols=None, derived_fit=None) -> float:
    """化学有效性（R25 四谓词，逐生成样本行、100% 全过）：

    ①231 列无 NaN/Inf；②原始浓度列>0（X_norm 空间=10^x 有限正）/log 列有限；
    ③各生成列∈该风格观测值域（227 非派生列；4 派生列由④接管——OLS 统一重写可
    合理越出风格观测值域，非化学无效，D7 报告登记）；④4 派生列满足 R24 映射式
    （derived_fit 提供时逐行复核重写值与映射重算恒等）。
    返回全过行占比。
    """
    g = gen.to_numpy(dtype=float)
    r = real.to_numpy(dtype=float)
    cols = list(gen.columns)
    dcols = derived_cols if derived_cols is not None else DERIVED_SUM
    ok = np.ones(len(gen), dtype=bool)
    ok &= np.isfinite(g).all(axis=1)  # ①
    for j, c in enumerate(cols):  # ②
        t = col_types.get(c, "log10浓度")
        if t in ("原始浓度", "派生汇总"):
            ok &= np.isfinite(g[:, j]) & (10.0 ** g[:, j] > 0)
    lo, hi = np.nanmin(r, axis=0), np.nanmax(r, axis=0)
    for j, c in enumerate(cols):  # ③（非派生列）
        if c not in dcols:
            ok &= (g[:, j] >= lo[j] - 1e-12) & (g[:, j] <= hi[j] + 1e-12)
    for c in dcols:  # ④
        if c in cols:
            j = cols.index(c)
            ok &= np.isfinite(g[:, j])
            if derived_fit is not None and c in derived_fit["coef"]:
                beta = derived_fit["coef"][c]
                mapped = gen[list(beta.index)].to_numpy(dtype=float) \
                    @ beta.to_numpy(dtype=float)
                ok &= np.abs(g[:, j] - mapped) <= 1e-8
    return float(ok.mean())


def ks_share(gen: pd.DataFrame, real: pd.DataFrame) -> float:
    """逐列 KS(p≥0.05) 占比。"""
    from scipy.stats import ks_2samp
    good = 0
    for c in real.columns:
        if real[c].std() == 0:
            good += 1  # 常数列保形恒真（KS 统计量 0）
            continue
        good += int(ks_2samp(gen[c], real[c]).pvalue >= 0.05)
    return good / len(real.columns)


def quality_gate(style: str, gen: pd.DataFrame, real: pd.DataFrame,
                 col_types: dict, derived_cols=None, derived_fit=None,
                 must_pass=None) -> dict:
    """质量门（规格 §5.2 预注册）：NN 比中位∈[0.45,2.0]+化学有效性 100%+
    逐列 KS(p≥0.05) 占比≥80%；MUST_PASS_STYLES 任一未过=停机上报。"""
    must = must_pass if must_pass is not None else MUST_PASS_STYLES
    iqr = column_iqr(real)
    nn = nn_ratio(gen, real, iqr)
    share = ks_share(gen, real)
    chem = chemical_validity(gen, real, col_types, derived_cols, derived_fit)
    passed = (0.45 <= nn <= 2.0) and (share >= 0.8) and (chem == 1.0)
    named = style in must
    if named and not passed:
        raise RuntimeError(
            f"[停机上报·规格§5.2] 点名必过风格 {style} 未过质量门："
            f"NN比={nn:.3f} KS占比={share:.2%} 化学有效率={chem:.2%}")
    return {"n": len(real), "λ": lam_tier(len(real)), "NN比": float(nn),
            "KS占比": float(share), "化学有效率": chem, "通过": bool(passed),
            "点名必过": bool(named)}


def _mmd2_from_kernel(K: np.ndarray, mask: np.ndarray, n1: int, n2: int) -> float:
    """无偏 MMD²（核矩阵二次型充分统计，置换仅需三次 matvec）。"""
    comp = 1.0 - mask
    sxx = float(mask @ K @ mask) - n1
    syy = float(comp @ K @ comp) - n2
    sxy = float(mask @ K @ comp)
    return sxx / (n1 * (n1 - 1)) + syy / (n2 * (n2 - 1)) - 2.0 * sxy / (n1 * n2)


def mmd_permutation_p(gen: pd.DataFrame, real: pd.DataFrame, rng,
                      n_perm: int = 1000) -> float:
    """MMD 置换检验（R28）：RBF 核中位启发带宽、n_perm 次置换、seed_of(33,0)。"""
    X = gen.to_numpy(dtype=float)
    Y = real.to_numpy(dtype=float)
    P = np.vstack([X, Y])
    d2 = ((P[:, None, :] - P[None, :, :]) ** 2).sum(axis=2)
    sigma2 = float(np.median(d2[d2 > 0]))  # 中位启发带宽（平方距离中位数）
    K = np.exp(-d2 / (2.0 * sigma2))
    n1, n2 = len(X), len(Y)
    mask = np.zeros(n1 + n2)
    mask[:n1] = 1.0
    obs = _mmd2_from_kernel(K, mask, n1, n2)
    cnt = 0
    for _ in range(n_perm):
        perm = rng.permutation(n1 + n2)
        m = np.zeros(n1 + n2)
        m[perm[:n1]] = 1.0
        if _mmd2_from_kernel(K, m, n1, n2) >= obs:
            cnt += 1
    return (1 + cnt) / (1 + n_perm)


def aggregated_ks_p(gen: pd.DataFrame, real: pd.DataFrame, rng,
                    n_splits: int = 200) -> float:
    """聚合 KS（R28）：Fisher 组合 −2Σln p 配真实对半分裂零分布。"""
    from scipy.stats import ks_2samp
    eps = 1e-300

    def _fisher(ps):
        return float(-2.0 * np.log(np.clip(ps, eps, 1.0)).sum())

    ps = np.array([1.0 if real[c].std() == 0 else
                   ks_2samp(gen[c], real[c]).pvalue for c in real.columns])
    stat = _fisher(ps)
    n = len(real)
    exceed = 0
    for _ in range(n_splits):
        idx = rng.permutation(n)
        a, b = real.iloc[idx[: n // 2]], real.iloc[idx[n // 2:]]
        ps0 = np.array([1.0 if a[c].std() == 0 and b[c].std() == 0 else
                        ks_2samp(a[c], b[c]).pvalue for c in real.columns])
        if _fisher(ps0) >= stat:
            exceed += 1
    return (1 + exceed) / (1 + n_splits)


def four_eval(style: str, gen: pd.DataFrame, real: pd.DataFrame,
              col_types: dict, derived_cols=None, derived_fit=None,
              mmd_perms: int = 1000, agg_splits: int = 200) -> dict:
    """四件套（规格 §5.4）：NN 比（主）+化学有效率（主）+MMD 置换 p（辅）+聚合 KS p
    （辅）。MMD rng=seed_of(33,0)；聚合 KS 零分布 rng=seed_of(23,0)。"""
    iqr = column_iqr(real)
    nn = nn_ratio(gen, real, iqr)
    chem = chemical_validity(gen, real, col_types, derived_cols, derived_fit)
    share = ks_share(gen, real)
    mmd_p = mmd_permutation_p(gen, real, np.random.default_rng(seed_of(33, 0)),
                              n_perm=mmd_perms)
    agg_p = aggregated_ks_p(gen, real, np.random.default_rng(seed_of(23, 0)),
                            n_splits=agg_splits)
    return {"NN比": float(nn), "化学有效率": chem, "KS_p05占比": float(share),
            "MMD_p": float(mmd_p), "聚合KS_p": float(agg_p)}


def corr_fidelity(gen: pd.DataFrame, real: pd.DataFrame) -> float:
    """相关结构保真：生成谱 vs 真实谱秩相关矩阵元素级 Spearman（上三角）。

    M8 F-1 修复（NaN 安全口径）：先剔除该风格组内常数列（LOD 全组恒 −1.818 等，
    spearmanr 与常数列成对相关=NaN 会向元素级对照传播）——真实与生成谱取同一
    剔除列集后成对计算。常数判别用 nunique（精确唯一值计数）而非 std：实测存在
    组内精确恒值列的 pandas std 因 E[x²]−E[x]² 消零尘埃返回 ~1e-16≠0 穿透 std>0
    过滤。残余非有限对按"成对计算"口径剔除（无残余时与原口径逐值一致；剔除列集
    为空的风格除外，其本就无对照意义）。本函数不消费任何 rng（确定性，不影响生成
    链随机流次序）。
    """
    from scipy.stats import spearmanr as _sp
    cols = [c for c in real.columns
            if real[c].nunique() > 1 and gen[c].nunique() > 1]
    rg = _sp(gen[cols]).statistic
    rr = _sp(real[cols]).statistic
    iu = np.triu_indices(len(cols), k=1)
    a, b = rg[iu], rr[iu]
    ok = np.isfinite(a) & np.isfinite(b)   # 残余无效对逐对剔除（防御）
    return float(_sp(a[ok], b[ok]).statistic)


def baselines(style: str, real: pd.DataFrame, n_gen: int, rng) -> dict:
    """两基线（R28）：列独立=风格内逐列独立重抽（保边际破相关，n_gen 行，报告登记
    "置换→重抽"实现细节）；均值噪声=列均值+N(0,风格 std)。"""
    ci, mn = {}, {}
    for c in real.columns:
        col = real[c].to_numpy(dtype=float)
        ci[c] = rng.choice(col, size=n_gen, replace=True)
        mn[c] = col.mean() + rng.normal(0.0, col.std(ddof=1) if col.std() > 0
                                        else 1.0, size=n_gen)
    return {"列独立": pd.DataFrame(ci), "均值噪声": pd.DataFrame(mn)}


# ===================== T21 · 派生列重建与迁移双口径（R24/R26/R27） =====================

def fit_derived_map(X: pd.DataFrame, members: dict) -> dict:
    """R24 派生列重建拟合：语义成员无截距 OLS、全数据拟合。

    补裁-01：R²≥0.98 降格为报告+披露线（未达标列入 below_line，归因 LOD 删失，
    不停机）；生成样本派生列仍按该映射统一重写（内部一致性保持）。
    members={派生列: [成员列]}；R²=居中 TSS 口径（sklearn r2_score 同式）。
    """
    coef, r2 = {}, {}
    for dcol, mem in members.items():
        M = X[mem].to_numpy(dtype=float)
        y = X[dcol].to_numpy(dtype=float)
        beta, *_ = np.linalg.lstsq(M, y, rcond=None)
        pred = M @ beta
        ss_res = float(((y - pred) ** 2).sum())
        ss_tot = float(((y - y.mean()) ** 2).sum())
        coef[dcol] = pd.Series(beta, index=mem)
        r2[dcol] = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
    below = [d for d, v in r2.items() if v < 0.98]
    return {"coef": coef, "r2": r2, "members": members, "below_line": below}


def rebuild_derived(gen: pd.DataFrame, fit: dict) -> pd.DataFrame:
    """生成样本 4 派生汇总列按 R24 统一映射重写。"""
    out = gen.copy()
    for dcol, beta in fit["coef"].items():
        M = out[list(beta.index)].to_numpy(dtype=float)
        out[dcol] = M @ beta.to_numpy(dtype=float)
    return out


def _iqr_euclid(vec: np.ndarray, other: np.ndarray, iqr: np.ndarray) -> float:
    return float(np.sqrt((((np.asarray(vec, dtype=float)
                            - np.asarray(other, dtype=float)) / iqr) ** 2).sum()))


def transfer_one(source: pd.Series, pool: pd.DataFrame, oav_ok, sense_ok,
                 iqr: np.ndarray, centroid: np.ndarray, pin_cols: list,
                 derived_rebuild=None, sense_check_after=None,
                 extend_sampler=None, max_extend: int = 10,
                 feasible_fn=None) -> dict:
    """单款迁移核心（R26/R27，纯函数；真实链路由 run() 组装 oav/sense 谓词）。

    主口径：可行（4 化合物级 OAV≤源+感官级 stale_hops≤源）集内取距源最近
    （IQR 尺度等权欧氏）；空集阶梯：追加采样至 max_extend 轮仍空→投影精修
    （距源最近样本为基底，pin_cols 钉至源 OAV 等值=X_norm 源值逐字、其余列不动、
    派生列按 R24 重算、stale_hops 复检，仍超→披露入 8/11 口径）。
    """
    src = source.to_numpy(dtype=float)

    def _feasible_indices(df):
        if feasible_fn is not None:
            return [i for i, ok in enumerate(feasible_fn(df)) if ok]
        return [i for i in range(len(df))
                if oav_ok(df.iloc[i]) and sense_ok(df.iloc[i])]

    feasible_idx = _feasible_indices(pool)
    mode = "直接命中"
    base = None
    if feasible_idx:
        best = min(feasible_idx,
                   key=lambda i: _iqr_euclid(pool.iloc[i].to_numpy(dtype=float),
                                             src, iqr))
        chosen = pool.iloc[best].copy()
        sense_pass = True
    else:
        all_pool = pool
        for _ in range(max_extend):
            if extend_sampler is None:
                break
            extra = extend_sampler(len(pool))
            all_pool = pd.concat([all_pool, extra], ignore_index=True)
            feas = _feasible_indices(all_pool)
            if feas:
                best = min(feas,
                           key=lambda i: _iqr_euclid(
                               all_pool.iloc[i].to_numpy(dtype=float), src, iqr))
                chosen = all_pool.iloc[best].copy()
                sense_pass = True  # 可行集命中（含感官级约束）→ 保持成立
                break
        else:
            chosen = None
        if chosen is None:
            mode = "投影精修"
            best = min(range(len(all_pool)),
                       key=lambda i: _iqr_euclid(
                           all_pool.iloc[i].to_numpy(dtype=float), src, iqr))
            base = all_pool.iloc[best].copy()
            chosen = base.copy()
            for c in pin_cols:
                chosen[c] = source[c]
            if derived_rebuild is not None:
                chosen = derived_rebuild(chosen.to_frame().T).iloc[0]
            sense_pass = (True if sense_check_after is None
                          else bool(sense_check_after(chosen)))
    vec = chosen.to_numpy(dtype=float)
    d_src = _iqr_euclid(vec, src, iqr)
    d_cen_mig = _iqr_euclid(vec, centroid, iqr)
    d_cen_src = _iqr_euclid(src, centroid, iqr)
    return {
        "方式": mode, "迁移谱": chosen, "距源距离": d_src,
        "距Tripel质心_迁移": d_cen_mig, "距Tripel质心_源": d_cen_src,
        "缩短比": 1.0 - d_cen_mig / d_cen_src if d_cen_src > 0 else float("nan"),
        "有效基准成立": bool(d_cen_mig < d_cen_src),
        "感官级达标": bool(sense_pass),
        "披露入8/11口径": bool(not sense_pass),
    }


# ===================== T22 · 画像链/Q3 集成（R22/Z02） =====================

def fit_copula(real: pd.DataFrame, lam: float | None = None) -> dict:
    """拟合计步（normal_scores+shrink_corr 一次，采样可反复）。"""
    n = len(real)
    lam = lam_tier(n) if lam is None else lam
    Z = normal_scores(real)
    L, info = shrink_corr(Z, lam)
    return {"L": L, "arr": real.to_numpy(dtype=float), "cols": list(real.columns),
            "n": n, "lam": lam, "info": info}


def draw_copula(model: dict, n_gen: int, rng) -> pd.DataFrame:
    """copula 采样步（Cholesky→Φ→clip→经验分位反变换→值域裁剪；常数列=常值）。"""
    L, arr, n, p = model["L"], model["arr"], model["n"], len(model["cols"])
    Zs = rng.standard_normal((n_gen, p)) @ L.T
    U = np.clip(norm.cdf(Zs), 0.5 / n, 1 - 0.5 / n)
    out = np.empty_like(U)
    for j in range(p):
        out[:, j] = np.clip(_empirical_inverse(U[:, j], arr[:, j]),
                            arr[:, j].min(), arr[:, j].max())
    return pd.DataFrame(out, columns=model["cols"])


def profile(gen_by_style: dict, predict) -> pd.DataFrame:
    """R22 生成画像：每风格每维经 Q1 管线（predict=复用 q1_pipeline 的层0+三锚链）
    →等级中位数+ŝ中位数+等级 [P2.5,P97.5]（取整同 R11=banker's）→长表 1100 行。"""
    rows = []
    for style, gen in gen_by_style.items():
        pred = predict(gen)
        for dim in pred["grades"].columns:
            grades = pred["grades"][dim].to_numpy(dtype=float)
            s = pred["s_hat"][dim].to_numpy(dtype=float)
            lo, hi = np.percentile(grades, [2.5, 97.5])
            rows.append({
                "风格": style, "维度": dim,
                "等级中位": int(np.round(np.median(grades))),
                "ŝ中位": float(np.median(s)),
                "lo": int(np.round(lo)), "hi": int(np.round(hi)),
            })
    return pd.DataFrame(rows, columns=["风格", "维度", "等级中位", "ŝ中位", "lo", "hi"])


def t2n_sensitivity_rows(sources, sampler_factory, oav_ok_factory, sense_ok, iqr,
                         centroid, pin_cols, derived_rebuild, sense_check_after,
                         compound_eval, main_threshold: float = 0.05,
                         thresholds=(0.035, 0.05, 0.1), pool_size: int = 200,
                         max_extend: int = 3) -> pd.DataFrame:
    """t2n 阈值敏感性（档2-a 三档）：逐档重跑约束筛选；达标数=compound_eval(迁移谱,
    阈值) 返回的达标化合物计数（真实链路=4 化合物 OAV≤源 逐个判定）；迁移谱变化=
    该档迁移谱与主档（0.05）的 IQR 尺度欧氏距离（度量自选、列名不变，MOD-06 §八）。"""
    rows = []
    for beer, source in sources:
        main_res = None
        results = {}
        for thr in thresholds:
            samp = sampler_factory()  # 每档同种子重置：隔离阈值效应（免采样噪声）
            res = transfer_one(source, samp(pool_size), oav_ok_factory(thr),
                               sense_ok, iqr=iqr, centroid=centroid,
                               pin_cols=pin_cols, derived_rebuild=derived_rebuild,
                               sense_check_after=sense_check_after,
                               extend_sampler=samp, max_extend=max_extend)
            results[thr] = res
            if abs(thr - main_threshold) < 1e-12:
                main_res = res
        for thr, res in results.items():
            spec = res["迁移谱"]
            main_spec = (main_res["迁移谱"] if main_res is not None else spec)
            change = _iqr_euclid(spec.to_numpy(dtype=float),
                                 main_spec.to_numpy(dtype=float), iqr)
            rows.append({"源啤酒": beer, "t2n阈值": thr,
                         "达标数": int(compound_eval(spec, thr)),
                         "迁移谱变化": float(change)})
    return pd.DataFrame(rows, columns=["源啤酒", "t2n阈值", "达标数", "迁移谱变化"])


def produce_q3_outputs(ctx: dict, out_dir) -> None:
    """九件+两补充件+F5/S4 落盘（schema 列名逐字=MOD-06 §四；Z02）。"""
    import json

    out_dir = Path(out_dir)
    fd = out_dir / "figures_data"
    fd.mkdir(parents=True, exist_ok=True)

    def _csv(df, name):
        df.to_csv(out_dir / name, encoding="utf-8-sig", index=False)

    _csv(pd.DataFrame(ctx["transfer_rows"],
                      columns=["源啤酒", "目标风格", "直接命中/投影精修", "距源距离",
                               "距Tripel质心_迁移", "距Tripel质心_源", "缩短比",
                               "有效基准成立"]), "问题3_迁移结果.csv")
    _csv(pd.DataFrame(ctx["defect_rows"],
                      columns=["源啤酒", "化合物(DMS/diacetyl/4VG/t2n)", "OAV_源",
                               "OAV_迁移", "达标", "后处理满足"]),
         "问题3_缺陷约束严格口径.csv")
    _csv(pd.DataFrame(ctx["profile_rows"],
                      columns=["风格", "维度", "等级中位", "ŝ中位", "lo", "hi"]),
         "问题3_生成画像.csv")
    with open(out_dir / "问题3_质量门覆盖.json", "w", encoding="utf-8") as fh:
        json.dump(ctx["gates"], fh, ensure_ascii=False, indent=2)
    four_cols = ["风格", "NN比", "化学有效率", "KS_p05占比", "MMD_p", "聚合KS_p"]
    four_df = pd.DataFrame([{"风格": st, **vals} for st, vals in ctx["four"].items()],
                           columns=four_cols)
    _csv(four_df, "问题3_四件套评估.csv")
    _csv(pd.DataFrame(ctx["fidelity"], columns=["风格", "对照", "元素级Spearman"]),
         "问题3_相关结构保真对照.csv")
    _csv(pd.DataFrame(ctx["baseline_rows"], columns=["风格", "基线", "NN比", "KS占比"]),
         "问题3_基线对照.csv")
    _csv(pd.DataFrame(ctx["t2n_rows"],
                      columns=["源啤酒", "t2n阈值", "达标数", "迁移谱变化"]),
         "问题3_t2n阈值敏感性.csv")
    # 补充件（Z02：存在性检查，不入九件对表）
    _csv(ctx["spectra"], "问题3_迁移谱.csv")
    _csv(pd.DataFrame(ctx["sense_rows"],
                      columns=["源啤酒", "源等级", "迁移预测等级", "达标", "超差级数",
                               "继承误差内"]), "问题3_缺陷约束感官级stale_hops.csv")
    # figures_data 契约件
    f5 = four_df.copy()
    f5["通过"] = [bool(ctx["passed"][st]) for st in f5["风格"]]
    f5.to_csv(fd / "F5_四件套.csv", encoding="utf-8-sig", index=False)
    s4_rows = [{"风格": st, **g} for st, g in ctx["gates"].items()]
    pd.DataFrame(s4_rows, columns=["风格", "n", "λ", "NN比", "KS占比",
                                   "化学有效率", "通过", "点名必过"]).to_csv(
        fd / "S4_质量门覆盖.csv", encoding="utf-8-sig", index=False)
    # 汇总
    n_styles = len(ctx["gates"])
    n_pass = sum(1 for g in ctx["gates"].values() if g["通过"])
    n_defect_ok = sum(1 for r in ctx["defect_rows"] if r[4])
    n_sense_ok = sum(1 for r in ctx["sense_rows"] if r[3])
    gen_fid_styles = {st for st, comp, val in ctx["fidelity"]
                      if comp == "生成vs真实" and val is not None
                      and np.isfinite(float(val))}
    summary = {
        "门覆盖": f"{n_pass}/{n_styles}",
        "迁移化合物级": f"{n_defect_ok}/{len(ctx['defect_rows'])}",
        "感官级": f"{n_sense_ok}/{len(ctx['sense_rows'])}",
        # M8 F-1：NaN 安全口径后的保真覆盖（键名逐字，D 包 m7 契约）
        "corr_fidelity_coverage": {"覆盖风格数": len(gen_fid_styles),
                                   "总风格数": n_styles},
        "四件套摘要": {
            "NN比中位": float(np.median([v["NN比"] for v in ctx["four"].values()])),
            "MMD_p中位": float(np.median([v["MMD_p"] for v in ctx["four"].values()])),
            "聚合KS_p中位": float(np.median([v["聚合KS_p"]
                                        for v in ctx["four"].values()])),
        },
        "区分力边界披露": DISCRIMINATION_NOTE,
        "内禀限制披露": "对拟合样本评估、无留出集；MMD 不拒绝不等于生成=真实。",
        # D9#7：R24 R² 唯一落盘出处（四值+空间口径+与 D5 考据基准对账说明）
        "派生列R²披露": {
            "R2": ctx.get("derived_r2", {}),
            "计算空间": ("X_norm（log10 空间，与生成链同空间；250 行全数据、"
                      "语义成员清单无截距 OLS，居中 TSS 口径 R²）"),
            "D5基准对账说明": ("补裁-01 所引 D5 实测（esters 0.9781/aroma_hops 0.9824/"
                        "acids 0.8157/sulfur 0.8773）经 D9 于 X_norm 与 X_conc 两空间"
                        "独立复算均不可复现（其拟合配置未留痕、不可追溯）；论文引用以"
                        "本键 X_norm 口径四值为唯一落盘出处，未达 0.98 线列归因 LOD "
                        "删失占位（补裁-01 披露线，不停机）"),
            "未达0.98线列": ctx.get("derived_below_line", []),
        },
        # D9 复查项：R25 谓词③豁免与 t2n 相对约束的论文披露口径
        "R25谓词③豁免披露": (
            "化学有效性谓词③（∈风格观测值域）适用于 227 非派生生成列；4 派生汇总列"
            "由谓词④（与 R24 映射恒等复核）接管——OLS 统一重写可合理越出风格观测"
            "派生值域，非化学无效（R24 统一重写与 R25③ 的结构性冲突之消解，D9 认可）。"),
        "t2n敏感性口径": (
            "主口径约束为相对判据 OAV^迁移≤OAV^源，同一阈值同除不变——t2n 三档"
            "(0.035/0.05/0.1)仅缩放 OAV 数值、不改变约束与迁移谱（同种子隔离采样噪声"
            "后谱变化=0、达标数恒定），如实呈现'不敏感'结论；投影精修钉定在浓度空间"
            "取源等值，对阈值亦不变。"),
    }
    with open(out_dir / "问题3_汇总.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)


# ===================== Q1 管线复用适配器（MOD-00 §一 函数级复用） =====================

_Q1_ADAPTER_CACHE = {}


def make_q1_adapter():
    """复用 q1_pipeline 函数（层0 全数据重训+三锚标定链）→ predict(X_gen) 闭包。

    与 q1_pipeline.run 主轨逐函数同源（layer0_cv/layer0_predict/_decide_dim/
    stat_anchor_mle/fuse_chemical/stat_anchor_apply/to_grade），口径一致；
    模块级缓存（层0 CV 10×5 只付一次）。
    """
    if "predict" in _Q1_ADAPTER_CACHE:
        return _Q1_ADAPTER_CACHE["predict"]
    import common
    import q1_pipeline as q1
    d1, d4, *_ = common.load_raw()
    dims = list(common.sensory_dims())
    Xn, Xc = common.feature_space()
    z = d4[dims].reset_index(drop=True)
    thr = common.load_thresholds()
    lit, oav_ref = common.load_lit_thresholds()
    print("[q3→q1] 层 0 CV（三候选 RepeatedKFold 10×5）复用拟合…")
    cv = q1.layer0_cv(Xn, z)
    members = q1._class_oav_members()
    stat_params, chem_zeta = {}, {}
    for dim in dims:
        zv = z[dim].to_numpy(dtype=float)
        if dim in q1.DIRECT_ANCHOR or dim in q1.BLEND_MAP:
            oav = q1.anchor_oav_series(dim, Xc, thr, lit, members)
            dec = q1._decide_dim(dim, zv, oav.to_numpy(dtype=float), oav_ref)
        else:
            dec = q1._decide_dim(dim, zv, np.array([]), oav_ref)
        stat_params[dim] = q1.stat_anchor_mle(zv)
        if dec["最终路径"] == "化学锚":
            chem_zeta[dim] = dec["zeta"]

    def predict(X_gen: pd.DataFrame) -> dict:
        zh = q1.layer0_predict(cv["model"], X_gen)
        s_hat = pd.DataFrame(index=X_gen.index)
        for dim in dims:
            if dim in chem_zeta:
                s_hat[dim] = q1.fuse_chemical(zh[dim].to_numpy(dtype=float),
                                              chem_zeta[dim])
            else:
                s_hat[dim] = q1.stat_anchor_apply(zh[dim].to_numpy(dtype=float),
                                                  stat_params[dim])
        grades = pd.DataFrame(q1.to_grade(s_hat.to_numpy(dtype=float)),
                              index=X_gen.index, columns=dims)
        return {"s_hat": s_hat, "grades": grades}

    _Q1_ADAPTER_CACHE["predict"] = predict
    return predict


def load_derived_members(derived_path) -> dict:
    """派生列成员清单.csv → {派生列: [成员列]}（归属组含交叉成员；非成员/汇总行剔除）。"""
    df = pd.read_csv(derived_path, encoding="utf-8-sig")
    members = {d: [] for d in DERIVED_SUM}
    for _, r in df.iterrows():
        col = r.get("列名1csv")
        grp = str(r.get("归属组", ""))
        if not isinstance(col, str) or col.startswith("#"):
            continue
        for g in grp.split(";"):
            g = g.strip()
            if g in members and col not in members[g] and col not in DERIVED_SUM:
                members[g].append(col)
    return members


def t2n_main_threshold(lit: dict) -> float:
    """文献档 2-a t2n 主值 0.05 μg/L（Liégeois 区间敏感性 0.035/0.1）。"""
    for comp, (val, note) in lit.items():
        if "nonenal" in str(comp) and ("主值" in str(note) or "t2n" in str(comp)):
            return float(val)
    raise RuntimeError("[停机·MOD-06 §三] 文献阈值表缺 t2n 主值（档2-a）")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="问题 3 主管线（MOD-06）")
    ap.add_argument("--smoke", action="store_true",
                    help="冒烟：每风格生成 100 样本、MMD 100 置换、迁移扩展 3 轮")
    args = ap.parse_args()
    run(smoke=args.smoke)
