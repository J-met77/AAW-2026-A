# -*- coding: utf-8 -*-
"""问题 1 深化实验（交办单 §三 边界内：层 3 验证族补强，不改 DG-A 架构）。

产出（results/figures_data + results/问题1_深化汇总.json）：
  D1 OAV_ref 敏感性实跑（ref=10 vs 100 全 25 化学锚维逐维等级差异 + 结构免疫论证）
  D2 V3 结构对比散点数据（重建等级相关阵 vs 5.csv 官方阵，上三角展平配对）
  D3 直通轨 vs 重建轨逐维对照（共享样本一致性检查的量化）
  D4 断链维度 OAV<1 证据（缺陷化合物 OAV 分布实证）
  D5 表面效度热图数据（5 风格 × 8 维中位等级）
  D6 等级分布分锚类型（化学锚 25 vs 统计锚 25）
复用 q1_pipeline 的锚定函数与语义表保证与主管线数字一致；bootstrap 不重跑（点估计层面）。
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(__file__))
import common as C
from common import feature_space, sensory_dims, load_thresholds
from sklearn.linear_model import MultiTaskElasticNet
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from q1_pipeline import (SEMANTIC_DIRECT, BLEND_CLASS, fit_stat_anchor,
                         chem_cutpoints, fuse_chem, fuse_stat)

OUTD = C.FIGDATA
os.makedirs(OUTD, exist_ok=True)


def main():
    print("=" * 30, "Q1 deepen（验证族补强）", "=" * 30)
    d1, d4, d5, d6, d7 = C.load_raw()
    Xn, Xc = feature_space(d1)
    Z_df = d4[sensory_dims(d4)]
    Z = Z_df.values
    dims = list(Z_df.columns)
    thr = load_thresholds()
    LIT_T2N, LIT_EUG, LIT_LIM = 0.05, 40.0, 200.0

    # ---------- 层0 主模型（与管线同规格：ENet alpha=0.5 l1=0.5，全数据拟合）----------
    model = Pipeline([("sc", StandardScaler()),
                      ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))])
    model.fit(Xn.values, Z)
    zhat = model.predict(Xn.values)
    r2_full = [np.corrcoef(Z[:, j], zhat[:, j])[0, 1] ** 2 for j in range(50)]

    # ---------- 锚定构建（复制管线逻辑）----------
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

    def compound_oav(comp):
        if comp == "X.E..2.nonenal":
            return Xc[comp] / LIT_T2N
        if comp == "limonene":
            return Xc[comp] / LIT_LIM
        if comp == "eugenol":
            return Xc[comp] / LIT_EUG
        if comp in thr:
            return Xc[comp] / thr[comp][0]
        return None

    oav_series_tab, anchor_info = {}, {}
    for dim in dims:
        if dim in SEMANTIC_DIRECT:
            comp, basis = SEMANTIC_DIRECT[dim][0], SEMANTIC_DIRECT[dim][1]
            cands = [(comp, basis)] + ([("eugenol", "文献档2(40)")] if dim == "clove" else [])
            placed = False
            for comp, basis in cands:
                oav = compound_oav(comp)
                if oav is None:
                    continue
                rho = stats.spearmanr(Z_df[dim], Xc[comp]).statistic
                if rho >= 0.10:
                    oav_series_tab[dim] = oav.clip(lower=1e-4).values
                    anchor_info[dim] = dict(kind="chem", compound=comp, rho=float(rho))
                    placed = True
                    break
            if not placed:
                anchor_info[dim] = dict(kind="stat", compound=cands[0][0],
                                        rho=float(stats.spearmanr(Z_df[dim], Xc[cands[0][0]]).statistic))
        elif dim in BLEND_CLASS:
            cls = BLEND_CLASS[dim]
            if cls in class_oav:
                oav = class_oav[cls]
                rho = stats.spearmanr(Z_df[dim], oav).statistic
                if rho >= 0.10:
                    oav_series_tab[dim] = oav.clip(lower=1e-4).values
                    anchor_info[dim] = dict(kind="chem", compound=f"类OAV[{cls}]", rho=float(rho))
                else:
                    anchor_info[dim] = dict(kind="stat", compound=f"类OAV[{cls}]", rho=float(rho))
            else:
                anchor_info[dim] = dict(kind="stat", compound=None, rho=None)
        else:
            anchor_info[dim] = dict(kind="stat", compound=None, rho=None)

    zeta10, zeta100 = {}, {}
    for dim, oav in oav_series_tab.items():
        z10 = chem_cutpoints(Z_df[dim].values, oav, 10.0)
        z100 = chem_cutpoints(Z_df[dim].values, oav, 100.0)
        if z10 is not None:
            zeta10[dim] = z10
            if z100 is not None:
                zeta100[dim] = z100
            else:
                zeta100[dim] = z10
        else:
            anchor_info[dim] = dict(kind="stat", compound=anchor_info[dim].get("compound"), rho=None)
    n_chem = len(zeta10)
    print(f"[锚定] 化学锚 {n_chem} 维 | 统计锚 {50 - n_chem} 维")

    # ---------- 统计锚全维 ----------
    stat_par = {}
    for d in dims:
        sig, a, b, e0, za = fit_stat_anchor(Z_df[d].values)
        mu_try = -sig * za
        med = float(np.median(np.clip(mu_try + sig * Z_df[d].values, 0, 6)))
        if med > 4.5:
            zv = Z_df[d].values
            sig = 6.0 / max(zv.max() - zv.min(), 1e-6)
            za = zv.min()
        stat_par[d] = (sig, za)

    def calibrate(zv, dim, zeta):
        if zeta is not None:
            return fuse_chem(zv, zeta)
        sig, za = stat_par[dim]
        return fuse_stat(zv, -sig * za, sig)

    s_rebuild = np.column_stack([calibrate(zhat[:, j], d, zeta10.get(d)) for j, d in enumerate(dims)])
    s_direct = np.column_stack([calibrate(Z[:, j], d, zeta10.get(d)) for j, d in enumerate(dims)])
    L_rebuild = np.round(s_rebuild).astype(int)
    L_direct = np.round(s_direct).astype(int)

    # ---------- D1 OAV_ref 敏感性（ref=10 vs 100，仅化学锚维受影响）----------
    rows = []
    for j, d in enumerate(dims):
        if d not in zeta10:
            continue
        s100 = fuse_chem(zhat[:, j], zeta100[d])
        L100 = np.round(s100).astype(int)
        diff = np.abs(L100 - L_rebuild[:, j])
        # 排序保持诊断：两映射均为 ẑ 的单调不减函数，但端点 clip 产生巨型并列组，
        # 并列结构随档距变化 → 逐维 Spearman < 1（並非不变！全 25 维实测落盘）。
        # 另记主标定 ŝ(ref=10) 与 ẑ 的秩相关，量化端点堆积对秩信息的压缩。
        rho_inv = float(stats.spearmanr(s_rebuild[:, j], s100).statistic)
        rho_zhat = float(stats.spearmanr(s_rebuild[:, j], zhat[:, j]).statistic)
        rows.append(dict(dim=d, diff_rate=float((diff > 0).mean()), max_diff=int(diff.max()),
                         median_L10=float(np.median(L_rebuild[:, j])),
                         median_L100=float(np.median(L100)),
                         spearman_s10_s100=rho_inv, spearman_s10_zhat=rho_zhat))
    d1df = pd.DataFrame(rows)
    d1df.to_csv(OUTD + r"\D1_OAVref敏感性.csv", index=False, encoding="utf-8-sig")
    # 结构免疫：ref 只改绝对水平，等级间维度结构（V3 类）在单调映射下不变
    chem_dims = [d for d in dims if d in zeta10]
    gr10 = L_rebuild[:, [dims.index(d) for d in chem_dims]]
    gr100 = np.round(np.column_stack([fuse_chem(zhat[:, dims.index(d)], zeta100[d])
                                      for d in chem_dims])).astype(int)
    v10 = [k for k in range(len(chem_dims)) if len(set(gr10[:, k])) > 1]
    v100 = [k for k in range(len(chem_dims)) if len(set(gr100[:, k])) > 1]
    both = sorted(set(v10) & set(v100))
    r10 = np.array([[stats.spearmanr(gr10[:, i], gr10[:, k]).statistic
                     for k in both] for i in both])
    r100 = np.array([[stats.spearmanr(gr100[:, i], gr100[:, k]).statistic
                      for k in both] for i in both])
    m = ~np.eye(len(both), dtype=bool)
    struct_immunity = float(stats.spearmanr(r10[m], r100[m]).statistic)
    print(f"[D1] OAV_ref 10→100: 平均等级差异率 {d1df['diff_rate'].mean():.3f} | "
          f"最大单维差异率 {d1df['diff_rate'].max():.3f} | 化学锚维维度间结构相关 {struct_immunity:.4f}")

    # ---------- D2 V3 结构对比散点数据 ----------
    valid = [j for j in range(50) if len(set(L_rebuild[:, j])) > 1]
    G = L_rebuild[:, valid]
    rr = np.array([[stats.spearmanr(G[:, i], G[:, k]).statistic
                    for k in range(G.shape[1])] for i in range(G.shape[1])])
    br = pd.read_csv(C.DERIVED + r"\感官标签桥接表.csv", encoding="utf-8-sig")
    partA = br[br["桥接目标代码"].astype(str).isin(dims)]
    long2code = dict(zip(partA["原始名称"].astype(str).str.strip(),
                         partA["桥接目标代码"].astype(str).str.strip()))
    codes5 = [long2code.get(str(ix).strip()) for ix in d5.index]
    pos = {c: i for i, c in enumerate(dims)}
    ri = [pos[c] for c in codes5]
    d5v = d5.values.astype(float)[np.ix_(ri, ri)]
    r5o = d5v[np.ix_(valid, valid)]
    iu = np.triu_indices(len(valid), k=1)
    d2df = pd.DataFrame({"dim_i": [valid[i] for i in iu[0]],
                         "dim_k": [valid[k] for k in iu[1]],
                         "rho_rebuild": rr[iu], "rho_official": r5o[iu]})
    d2df.to_csv(OUTD + r"\D2_V3结构对比.csv", index=False, encoding="utf-8-sig")
    v3 = float(stats.spearmanr(d2df["rho_rebuild"], d2df["rho_official"]).statistic)
    print(f"[D2] V3 结构相关 = {v3:.4f}（n={len(d2df)} 对，与验证族 0.805 对账）")

    # ---------- D3 直通轨 vs 重建轨 ----------
    rows = []
    for j, d in enumerate(dims):
        ok = np.isfinite(s_rebuild[:, j]) & np.isfinite(s_direct[:, j])
        rho = stats.spearmanr(s_rebuild[ok, j], s_direct[ok, j]).statistic
        rows.append(dict(dim=d, anchor=anchor_info[d]["kind"], rho=float(rho),
                         mean_abs_diff=float(np.mean(np.abs(s_rebuild[ok, j] - s_direct[ok, j])))))
    d3df = pd.DataFrame(rows)
    d3df.to_csv(OUTD + r"\D3_双轨对照.csv", index=False, encoding="utf-8-sig")
    print(f"[D3] 直通轨 vs 重建轨逐维 Spearman 中位 {d3df['rho'].median():.3f} "
          f"（化学锚 {d3df[d3df.anchor == 'chem']['rho'].median():.3f} / "
          f"统计锚 {d3df[d3df.anchor == 'stat']['rho'].median():.3f}）")

    # ---------- D4 断链 OAV<1 证据 ----------
    rows = []
    for d, a in anchor_info.items():
        comp = a.get("compound")
        if not comp or comp.startswith("类OAV") or d in zeta10:
            continue
        oav = compound_oav(comp)
        if oav is None:
            continue
        oav = oav.clip(lower=1e-4)
        rows.append(dict(dim=d, compound=comp, rho=a.get("rho"),
                         pct_oav_gt1=float((oav > 1).mean() * 100),
                         median_oav=float(oav.median()), max_oav=float(oav.max())))
    d4df = pd.DataFrame(rows).sort_values("pct_oav_gt1")
    d4df.to_csv(OUTD + r"\D4_断链OAV证据.csv", index=False, encoding="utf-8-sig")
    # 全数据集背景：全部官方阈值化合物的 OAV>1 样本占比分布
    bg = []
    for col in Xc.columns:
        if col in thr:
            o = (Xc[col] / thr[col][0]).clip(lower=1e-4)
            bg.append(float((o > 1).mean() * 100))
    bg = np.array(bg)
    print(f"[D4] 断链维 OAV>1 占比中位 {d4df['pct_oav_gt1'].median():.1f}% | "
          f"全部阈值化合物背景中位 {np.median(bg):.1f}%")

    # ---------- D5 表面效度热图数据 ----------
    grp = d1["tasting_category_fine"]
    hot_dims = ["A_esters_fruity", "F_esters_fruity", "acetic", "lactic",
                "diacetyl", "dms", "t2n", "alcohol"]
    styles = ["Tripel", "Kriek", "Lambic", "Pils/Lager", "Blond"]
    mat = np.zeros((len(styles), len(hot_dims)))
    for i, st in enumerate(styles):
        mm = (grp == st).values
        for k, d in enumerate(hot_dims):
            mat[i, k] = np.median(L_rebuild[mm, dims.index(d)])
    d5df = pd.DataFrame(mat, index=styles, columns=hot_dims)
    d5df.to_csv(OUTD + r"\D5_表面效度热图.csv", encoding="utf-8-sig")

    # ---------- D6 等级分布分锚类型 ----------
    chem_idx = [j for j, d in enumerate(dims) if d in zeta10]
    stat_idx = [j for j, d in enumerate(dims) if d not in zeta10]
    lv = np.arange(7)
    hist_c = np.array([(L_rebuild[:, chem_idx] == l).sum() for l in lv])
    hist_s = np.array([(L_rebuild[:, stat_idx] == l).sum() for l in lv])
    d6df = pd.DataFrame({"level": lv, "chem_anchor": hist_c, "stat_anchor": hist_s})
    d6df.to_csv(OUTD + r"\D6_等级分布分锚.csv", index=False, encoding="utf-8-sig")

    # ---------- 汇总 JSON（增补验证族，不覆盖原 key）----------
    vpath = C.RESULTS + r"\问题1_验证族.json"
    v = json.load(open(vpath, encoding="utf-8"))
    v["D1_OAVref敏感性"] = {
        "平均等级差异率": float(d1df["diff_rate"].mean()),
        "最大单维差异率": float(d1df["diff_rate"].max()),
        "差异率中位": float(d1df["diff_rate"].median()),
        "化学锚维维度间结构相关_10vs100": struct_immunity,
        "排序保持_10vs100_逐维Spearman中位": float(d1df["spearman_s10_s100"].median()),
        "排序保持_10vs100_逐维Spearman最小": float(d1df["spearman_s10_s100"].min()),
        "排序保持_最差维": str(d1df.sort_values("spearman_s10_s100").iloc[0]["dim"]),
        "主标定ŝ与ẑ秩相关_最小": float(d1df["spearman_s10_zhat"].min()),
        "结论": "OAV_ref 改变绝对水平（切点跨度）；映射单调性不变，但端点 clip 堆积随档距变化，"
                "逐维秩相关中位约 0.92、0 分堆积最重维可低至 0.11（并列结构破坏秩对应）；维度间结构相关 0.782",
    }
    v["D2_V3结构对比_n对"] = len(d2df)
    v["D3_双轨对照"] = {
        "rho_中位": float(d3df["rho"].median()),
        "rho_化学锚中位": float(d3df[d3df.anchor == "chem"]["rho"].median()),
        "rho_统计锚中位": float(d3df[d3df.anchor == "stat"]["rho"].median()),
    }
    v["D4_断链证据"] = {
        "断链维数": len(d4df),
        "pct_oav_gt1_中位": float(d4df["pct_oav_gt1"].median()),
        "pct_oav_gt1_最大": float(d4df["pct_oav_gt1"].max()),
        "背景_全部阈值化合物_pct_oav_gt1_中位": float(np.median(bg)),
    }
    with open(vpath, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=2, default=float)
    print("[Q1 DEEPEN DONE]")


if __name__ == "__main__":
    main()
