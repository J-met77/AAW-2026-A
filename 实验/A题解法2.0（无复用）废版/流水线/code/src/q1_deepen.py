# -*- coding: utf-8 -*-
"""问题 1 深化实验 D1–D6（规格 §3.6，复用 q1_pipeline 函数保证一致）。

- D1 OAV_ref 敏感性：ref=10 vs 100 全化学锚维逐格等级差异 + 逐维样本排序
  不变性（ŝ 同为 z 单调增函数，Spearman=1.000）+ 维度间结构相关；
- D2 V3 结构对比散点数据（与 V3 对账）；
- D3 直通轨 vs 重建轨逐维对照（共享样本一致性检查，非独立验证）；
- D4 断链 OAV 证据（断链维超阈占比 vs 全部阈值化合物背景中位）；
- D5 表面效度热图数据（5 风格×8 维）；
- D6 等级分布分锚型。
产出：results\\figures_data\\D1..D6 契约 CSV + 合并 D 键入 问题1_验证族.json。
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy import stats

import common
import q1_pipeline as qp

VALIDATION_JSON = common.RESULTS / "问题1_验证族.json"


def _rebuild_state():
    """复用管线函数重建点估计状态（确定性，与 q1_pipeline 完全一致）。"""
    d1, d4, d5, d6, d7 = common.load_raw()
    dims = common.sensory_dims(d4)
    Z = d4[dims].to_numpy(dtype=float)
    Xn, Xc = common.feature_space(d1)
    l0 = qp.layer0_evaluate(Xn, Z, verbose=False)
    anchors = qp.build_anchors(Xc, Z, dims, verbose=False)
    s_hat = qp.calibrate(l0["zhat"], anchors, dims)
    return dict(d1=d1, d4=d4, d5=d5, dims=dims, Z=Z, Xn=Xn, Xc=Xc, l0=l0,
                anchors=anchors, s_hat=s_hat,
                levels=np.round(s_hat).astype(int),
                direct=qp.calibrate(Z, anchors, dims))


def d1_oavref_sensitivity(st: dict, oav_ref_alt: float = qp.OAV_REF_ALT) -> dict:
    """D1：ref=10 vs 100 全化学锚维等级差异 + 排序不变性 + 结构相关。"""
    dims, anchors = st["dims"], st["anchors"]
    zhat = st["l0"]["zhat"]
    rows, chem_dims = [], []
    lv10_all, lv100_all, s10_all, s100_all = [], [], [], []
    min_sort_rho = 1.0
    for j, d in enumerate(dims):
        a = anchors[d]
        if a["mechanism"] != "chem":
            continue
        chem_dims.append(d)
        oav = np.asarray(a["oav"], dtype=float)
        mask = np.isfinite(oav) & (oav > 0)
        z = st["Z"][mask, j]
        ln_oav = np.log(oav[mask])
        k10 = qp.solve_knots(z, ln_oav, qp.OAV_REF_MAIN)
        k100 = qp.solve_knots(z, ln_oav, oav_ref_alt)
        if k10 is None or k100 is None:
            continue
        s10 = qp.piecewise_fuse(zhat[mask, j], k10)
        s100 = qp.piecewise_fuse(zhat[mask, j], k100)
        l10 = np.round(s10).astype(int)
        l100 = np.round(s100).astype(int)
        sr = stats.spearmanr(s10, s100).statistic  # 排序不变性（同为 z 单调增）
        min_sort_rho = min(min_sort_rho, float(sr))
        lv10_all.append(l10)
        lv100_all.append(l100)
        s10_all.append(s10)
        s100_all.append(s100)
        rows.append(dict(dim=d, diff_rate=float((l10 != l100).mean()),
                         max_diff=int(np.abs(l10 - l100).max()),
                         median_L10=float(np.median(l10)),
                         median_L100=float(np.median(l100))))
    df = pd.DataFrame(rows)
    # 化学锚维维度间结构相关（10 vs 100）：剔除全常数等级列（切点单侧截断所致）
    rho_vec = float("nan")
    M10 = np.column_stack(lv10_all)
    M100 = np.column_stack(lv100_all)
    vary = (M10.std(0) > 0) & (M100.std(0) > 0)
    if vary.sum() >= 2:
        r10 = np.asarray(pd.DataFrame(M10[:, vary]).corr(method="spearman"))
        r100 = np.asarray(pd.DataFrame(M100[:, vary]).corr(method="spearman"))
        ii, jj = np.triu_indices(int(vary.sum()), k=1)
        ok = np.isfinite(r10[ii, jj]) & np.isfinite(r100[ii, jj])
        if ok.sum() >= 2:
            rho_vec = float(stats.spearmanr(r10[ii[ok], jj[ok]],
                                            r100[ii[ok], jj[ok]]).statistic)
    n_vary = int(vary.sum())
    return dict(csv=df, chem_dims=chem_dims,
                json=dict(平均等级差异率=float(df["diff_rate"].mean()),
                          化学锚维数=len(chem_dims),
                          结构相关非常数维数=n_vary,
                          化学锚维维度间结构相关_10vs100=rho_vec,
                          排序不变性_最小Spearman=min_sort_rho,
                          排序不变性_披露=("双侧截断产生并列秩时该经验量退化为并列结构对比；"
                                           "机制层面两 ref 的 ŝ 均为 z 单调增函数（构造保证）"),
                          平均最大差异级=float(df["max_diff"].mean())))


def d2_v3_scatter(v3: dict) -> pd.DataFrame:
    """D2：V3 结构对比散点数据（与 V3 对账）。"""
    return pd.DataFrame({"dim_i": v3["dim_i"], "dim_k": v3["dim_k"],
                         "rho_rebuild": v3["v_re"], "rho_official": v3["v_of"]})


def d3_dual_track(st: dict) -> dict:
    """D3：直通轨（真 z 过标定）vs 重建轨（ẑ 过标定）逐维对照。"""
    dims, anchors = st["dims"], st["anchors"]
    rows = []
    for j, d in enumerate(dims):
        s_dir = st["direct"][:, j]
        s_reb = st["s_hat"][:, j]
        rows.append(dict(dim=d,
                         anchor=("chem" if anchors[d]["mechanism"] == "chem" else "stat"),
                         rho=float(stats.spearmanr(s_dir, s_reb).statistic),
                         mean_abs_diff=float(np.mean(np.abs(s_dir - s_reb)))))
    df = pd.DataFrame(rows)
    chem = df[df["anchor"] == "chem"]["rho"]
    stat = df[df["anchor"] == "stat"]["rho"]
    return dict(csv=df, json=dict(rho_中位=float(df["rho"].median()),
                                  rho_化学锚中位=float(chem.median()),
                                  rho_统计锚中位=float(stat.median())))


def d4_broken_evidence(st: dict) -> dict:
    """D4：断链 OAV 证据（断链维超阈占比 vs 全部阈值化合物背景中位）。"""
    dims, anchors, Xc = st["dims"], st["anchors"], st["Xc"]
    thr = common.load_thresholds()
    lit, _ = common.load_lit_thresholds()
    rows = []
    n_broken = 0
    for d in dims:
        a = anchors[d]
        if a["kind"] != "语义直锚":
            continue
        oav = np.asarray(a["oav"], dtype=float)
        broken = a["grade"].startswith("断链")
        n_broken += int(broken)
        if broken:
            rows.append(dict(dim=d, compound=a["compound"], rho=a["rho"],
                             pct_oav_gt1=float((oav > 1).mean()),
                             median_oav=float(np.median(oav)),
                             max_oav=float(np.max(oav))))
    # 背景：全部有阈值化合物（官方档1+文献档2）pct_oav_gt1 中位
    pcts = []
    for col in st["Xc"].columns:
        if col in common.ID_COLS:
            continue
        oav, tag = common.oav_series(Xc, col, thr, lit)
        if tag != "无阈值":
            pcts.append(float((pd.to_numeric(oav) > 1).mean()))
    return dict(csv=pd.DataFrame(rows),
                json=dict(断链维数=int(n_broken),
                          pct_oav_gt1_中位=(float(np.median([r["pct_oav_gt1"] for r in rows]))
                                            if rows else float("nan")),
                          背景_全部阈值化合物_pct_oav_gt1_中位=float(np.median(pcts)),
                          背景化合物数=len(pcts)))


def d5_surface_heatmap(v5: dict) -> pd.DataFrame:
    """D5：表面效度热图数据（行=5 风格，列=8 关键维中位等级）。"""
    mat = v5["matrix"].copy()
    mat.index.name = "style"
    return mat.reset_index()


def d6_level_distribution(levels: np.ndarray, anchors: dict, dims: list[str]) -> pd.DataFrame:
    """D6：等级分布分锚型（0–6 级 × 化学/统计锚计数）。"""
    chem_mask = np.array([anchors[d]["mechanism"] == "chem" for d in dims])
    lv = levels
    rows = []
    for k in range(7):
        rows.append(dict(level=k,
                         chem_anchor=int((lv[:, chem_mask] == k).sum()),
                         stat_anchor=int((lv[:, ~chem_mask] == k).sum())))
    return pd.DataFrame(rows)


def main(verbose=True) -> dict:
    st = _rebuild_state()
    if verbose:
        print("[deepen] 状态重建完成（层 0 + 锚定 + 双轨）")
    d1 = d1_oavref_sensitivity(st)
    d3 = d3_dual_track(st)
    d4 = d4_broken_evidence(st)
    # V3（与 q1_pipeline 同函数同输入，直接复算对账）
    v3 = qp.v3_structure(st["levels"], st["d5"], st["dims"])
    v5 = qp.v5_surface(st["levels"], st["d1"]["beer"], st["d1"]["tasting_category_fine"],
                       st["dims"])
    d6 = d6_level_distribution(st["levels"], st["anchors"], st["dims"])

    figd = common.FIGDATA
    figd.mkdir(parents=True, exist_ok=True)
    d1["csv"].to_csv(figd / "D1_OAVref敏感性.csv", index=False, encoding="utf-8-sig")
    d2 = d2_v3_scatter(v3)
    d2.to_csv(figd / "D2_V3结构对比.csv", index=False, encoding="utf-8-sig")
    d3["csv"].to_csv(figd / "D3_双轨对照.csv", index=False, encoding="utf-8-sig")
    d4["csv"].to_csv(figd / "D4_断链OAV证据.csv", index=False, encoding="utf-8-sig")
    d5_surface_heatmap(v5).to_csv(figd / "D5_表面效度热图.csv", index=False,
                                  encoding="utf-8-sig")
    d6.to_csv(figd / "D6_等级分布分锚.csv", index=False, encoding="utf-8-sig")

    # 合并 D 键入验证族 JSON
    with open(VALIDATION_JSON, encoding="utf-8") as f:
        vj = json.load(f)
    vj["D1_OAVref敏感性"] = d1["json"]
    vj["D2_V3结构对比_n对"] = int(len(d2))
    vj["D3_双轨对照"] = d3["json"]
    vj["D4_断链证据"] = d4["json"]
    with open(VALIDATION_JSON, "w", encoding="utf-8") as f:
        json.dump(vj, f, ensure_ascii=False, indent=1)

    if verbose:
        print(f"[deepen] D1 平均差异率={d1['json']['平均等级差异率']:.4f} "
              f"(预期≈0.765) 结构相关={d1['json']['化学锚维维度间结构相关_10vs100']:.4f} "
              f"(预期≈0.782) 排序不变最小ρ={d1['json']['排序不变性_最小Spearman']:.6f}")
        print(f"[deepen] D2 {len(d2)} 对（规格 903 对）")
        print(f"[deepen] D3 rho 中位={d3['json']['rho_中位']:.4f} "
              f"(预期≈0.494; 化学锚 {d3['json']['rho_化学锚中位']:.4f} vs 预期 0.596 / "
              f"统计锚 {d3['json']['rho_统计锚中位']:.4f} vs 预期 0.468)")
        print(f"[deepen] D4 断链维数={d4['json']['断链维数']} "
              f"超阈占比中位={d4['json']['pct_oav_gt1_中位']:.4f} "
              f"背景中位={d4['json']['背景_全部阈值化合物_pct_oav_gt1_中位']:.4f} "
              f"(背景化合物 {d4['json']['背景化合物数']} 个)")
        print(f"[deepen] D6 合计={int(d6[['chem_anchor', 'stat_anchor']].to_numpy().sum())}")
    return dict(d1=d1, d2=d2, d3=d3, d4=d4, d6=d6)


if __name__ == "__main__":
    main()
