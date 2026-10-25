# -*- coding: utf-8 -*-
"""q1_deepen.py —— Q1 深化实验 D1–D6（MOD-04）。

复用 q1_pipeline 函数（import 调用，不复制实现——规格 §3.6"复用管线函数保证一致"），
落盘 figures_data 六契约 CSV。只读内部件与白名单，不写 results 主产物。
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd
from scipy import stats

import common
import q1_pipeline as qp

V5_STYLES = qp.V5_STYLES
V5_DIMS = qp.V5_DIMS


# ---------------------------------------------------------------------------
# 纯函数助手（seam 测试对象）
# ---------------------------------------------------------------------------
def d1_metrics(g10: np.ndarray, g100: np.ndarray) -> tuple[float, float, int]:
    """逐维：等级差异率（分母=该维 250 格，D3 落位；等级=round 后比较）+
    ŝ 排序 Spearman（连续 ŝ；clip 打平处带并列惩罚，如实落盘）+ 逆序对数。

    【偏离登记】MOD-04 "Spearman=1.000 断言"在 clip[0,6] 触发打平（多样本并列
    边界值）时数学上不可达（实测 A_hops_citrus=0.966）；断言改为零逆序对
    （s100 严格保 s10 之序=规格"ŝ 同为 z 单调增函数"的本义），Spearman 列如实报。
    """
    g10 = np.asarray(g10, dtype=float)
    g100 = np.asarray(g100, dtype=float)
    rate = float(np.mean(np.round(g10) != np.round(g100)))
    rho = float(stats.spearmanr(g10, g100).statistic)
    return rate, rho, order_violations(g10, g100)


def order_violations(a: np.ndarray, b: np.ndarray) -> int:
    """逆序对数：a_i<a_j 且 b_i>b_j（或反向）的样本对数；0=严格序保持。"""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    n = len(a)
    ia, ib = np.triu_indices(n, k=1)
    da = a[ia] - a[ib]
    db = b[ia] - b[ib]
    return int(np.sum((da < 0) & (db > 0)) + np.sum((da > 0) & (db < 0)))


def upper_pairs(corr: pd.DataFrame) -> tuple[list[str], list[str], np.ndarray]:
    """对称相关矩阵上三角展开（对角剔除，i<j 原序）。"""
    cols = list(corr.columns)
    iu = np.triu_indices(len(cols), k=1)
    return ([cols[i] for i in iu[0]], [cols[j] for j in iu[1]],
            corr.to_numpy(dtype=float)[iu])


def d3_rho(s_direct: np.ndarray, s_rebuilt: np.ndarray) -> float:
    """D3 逐维 Spearman ρ（直通 ŝ vs 重建 ŝ，共享样本）。"""
    return float(stats.spearmanr(np.asarray(s_direct, dtype=float),
                                 np.asarray(s_rebuilt, dtype=float)).statistic)


def superfrac(oav: np.ndarray) -> float:
    """超阈占比：OAV>1 的比例（OAV==1 恰在阈值=不超）。"""
    oav = np.asarray(oav, dtype=float)
    return float(np.mean(oav > 1.0))


def background_median(fracs: list[float]) -> float:
    """背景（全部阈值化合物）超阈占比中位。"""
    return float(np.median(np.asarray(fracs, dtype=float)))


def d6_table(tiers: pd.DataFrame, grades: pd.DataFrame) -> pd.DataFrame:
    """锚型×等级 0–6 计数 + 总计行；总和=12500 硬断言（R12 主口径锚型）。"""
    grades = grades[[d for d in grades.columns if d in set(tiers["维度"])]]
    if grades.shape != (250, 50):
        raise RuntimeError(f"[停机·MOD-04§七] D6 等级矩阵 {grades.shape} ≠ (250,50)"
                           "（计数总和无法=12500）")
    rows = []
    for atype, g in tiers.groupby("锚型", sort=True):
        dims = list(g["维度"])
        counts = np.bincount(grades[dims].to_numpy().ravel(), minlength=7)
        rows.append([atype, len(dims)] + [int(c) for c in counts])
    total = np.bincount(grades.to_numpy().ravel(), minlength=7)
    rows.append(["总计", 50] + [int(c) for c in total])
    tab = pd.DataFrame(rows, columns=["锚型", "维数"] + [f"等级{i}" for i in range(7)])
    s = int(tab.loc[tab["锚型"] == "总计", [f"等级{i}" for i in range(7)]]
            .to_numpy().sum())
    if s != 12500:
        raise RuntimeError(f"[停机·MOD-04§七] D6 计数总和 {s} ≠ 12500（硬不变量）")
    return tab


# ---------------------------------------------------------------------------
# 装载与现算上下文（复用 q1_pipeline，禁复制实现）
# ---------------------------------------------------------------------------
def _context() -> dict:
    """读内部件等级/ŝ + 白名单，现算 ẑ 与锚定决策（与主轨同源同种子）。"""
    internal = pd.read_csv(os.path.join(common.RESULTS, "问题1_内部_三列组.csv"),
                           encoding="utf-8-sig")
    dims = common.sensory_dims()
    grades = internal[[f"{d}_等级" for d in dims]].rename(
        columns={f"{d}_等级": d for d in dims})
    s_hat = internal[[f"{d}_s_hat" for d in dims]].rename(
        columns={f"{d}_s_hat": d for d in dims})
    d1, d4, *_ = common.load_raw()
    Xn, Xc = common.feature_space()
    z = d4[dims].reset_index(drop=True)
    thr = common.load_thresholds()
    lit, oav_ref = common.load_lit_thresholds()
    cv = qp.layer0_cv(Xn, z)
    zh = qp.layer0_predict(cv["model"], Xn)
    tiers = qp.anchoring_tiers(Xc, z, thr, lit, oav_ref)
    return {"grades": grades, "s_hat": s_hat, "z": z, "zh": zh, "Xc": Xc,
            "thr": thr, "lit": lit, "oav_ref": oav_ref, "tiers": tiers,
            "d1": d1}


def _fig_out(name: str) -> str:
    return os.path.join(common.FIGDATA, name)


# ---------------------------------------------------------------------------
# D1–D6
# ---------------------------------------------------------------------------
def d1_oav_ref_sensitivity(ctx: dict) -> pd.DataFrame:
    """ref=10 vs 100：化学锚维逐格等级差异率 + ŝ 排序不变性（Spearman=1.000 硬断言）。"""
    tiers, z, zh = ctx["tiers"], ctx["z"], ctx["zh"]
    chem = tiers[tiers["最终路径"] == "化学锚"]["维度"].tolist()
    if not chem:
        raise RuntimeError("[停机·D1] 实测化学锚维为空（上游锚定全回退，无法做敏感性）")
    rows, s10_all, s100_all = [], {}, {}
    for d in chem:
        zv = z[d].to_numpy(dtype=float)
        oav = qp.anchor_oav_series(d, ctx["Xc"], ctx["thr"], ctx["lit"])
        ln_oav = np.log(oav.to_numpy(dtype=float))
        main = qp.solve_zeta(zv, ln_oav, oav_ref=ctx["oav_ref"])
        if not main["ok"]:
            raise RuntimeError(f"[停机·D1] 化学锚维 {d} 主 ref 反解失效（与主轨不一致）")
        s10 = qp.fuse_chemical(zh[d].to_numpy(dtype=float), main["zeta"])
        zeta100 = qp.zeta_cutpoints(ln_oav, zv, oav_ref=100.0)  # 换 ref 直算切点
        s100 = qp.fuse_chemical(zh[d].to_numpy(dtype=float), zeta100)
        rate, rho, viol = d1_metrics(s10, s100)
        if viol != 0:
            raise RuntimeError(f"[停机·MOD-04§七] D1 排序不变性 {d}: 逆序对 {viol}≠0"
                               "（ŝ 应同为 z 单调增函数，违者为实现错误）")
        rows.append({"维度": d, "逐格等级差异率(10vs100)": rate, "ŝ排序Spearman": rho})
        s10_all[d], s100_all[d] = s10, s100
    df = pd.DataFrame(rows)
    mean_rate = float(df["逐格等级差异率(10vs100)"].mean())
    c10 = pd.DataFrame(s10_all).corr(method="spearman")
    c100 = pd.DataFrame(s100_all).corr(method="spearman")
    _, _, v10 = upper_pairs(c10)
    _, _, v100 = upper_pairs(c100)
    m = np.isfinite(v10) & np.isfinite(v100)   # 常数 ŝ 维（clip 全打平）相关 NaN → 成对删除
    struct_rho = float(stats.spearmanr(v10[m], v100[m]).statistic)
    df = pd.concat([df, pd.DataFrame([
        {"维度": "__均值__", "逐格等级差异率(10vs100)": mean_rate, "ŝ排序Spearman": np.nan},
        {"维度": "__维度间结构相关__", "逐格等级差异率(10vs100)": np.nan,
         "ŝ排序Spearman": struct_rho},
    ])], ignore_index=True)
    df.to_csv(_fig_out("D1_OAVref敏感性.csv"), index=False, encoding="utf-8-sig")
    print(f"[D1] 化学锚维 {len(chem)}，平均差异率={mean_rate:.4f}，"
          f"维度间结构相关={struct_rho:.4f}")
    return df


def d2_v3_scatter(ctx: dict) -> pd.DataFrame:
    """V3 结构对比散点数据（与验证族 V3 同口径对账：qp.v3_structure 同源）。"""
    v3o = qp.v3_structure(ctx["grades"])
    df = pd.DataFrame({"dim_a": v3o["dim_a"], "dim_b": v3o["dim_b"],
                       "rho_本文": v3o["rho_ours"], "rho_5csv": v3o["rho_5csv"]})
    df["abs_gap"] = (df["rho_本文"] - df["rho_5csv"]).abs()
    df.to_csv(_fig_out("D2_V3结构对比.csv"), index=False, encoding="utf-8-sig")
    print(f"[D2] 对数={len(df)}（桥接 {v3o['n_dims']} 维上三角的有限对；"
          f"规格参考 903 对系桥接表 50/50 全桥接所致，V3 同源={v3o['V3']:.4f}）")
    print(f"[D2] D2_V3结构对比.csv 行数={len(df)}（补裁-03 正式口径，供 D 包对表参考）")
    return df


def d3_dual_track(ctx: dict) -> pd.DataFrame:
    """R13-2 直通轨（同一套标定层作用于 4.csv 实测 z）vs 重建轨（主交付 ŝ）。"""
    tiers, z, s_hat = ctx["tiers"], ctx["z"], ctx["s_hat"]
    rows = []
    tier_idx = tiers.set_index("维度")
    for d in z.columns:
        zv = z[d].to_numpy(dtype=float)
        if tier_idx.loc[d, "最终路径"] == "化学锚":
            oav = qp.anchor_oav_series(d, ctx["Xc"], ctx["thr"], ctx["lit"])
            zres = qp.solve_zeta(zv, np.log(oav.to_numpy(dtype=float)),
                                 oav_ref=ctx["oav_ref"])
            s_direct = qp.fuse_chemical(zv, zres["zeta"])
        else:
            params = qp.stat_anchor_mle(zv)
            s_direct = qp.stat_anchor_apply(zv, params)
        rho = d3_rho(s_direct, s_hat[d].to_numpy(dtype=float))
        rows.append({"维度": d, "锚型": tier_idx.loc[d, "锚型"],
                     "spearman_直通vs重建": rho})
    df = pd.DataFrame(rows)
    df.to_csv(_fig_out("D3_双轨对照.csv"), index=False, encoding="utf-8-sig")
    med = float(df["spearman_直通vs重建"].median())
    by = df.groupby("锚型")["spearman_直通vs重建"].median().round(4).to_dict()
    print(f"[D3] 50 维中位 ρ={med:.4f}（分锚型：{by}；共享样本一致性，非独立验证）")
    return df


def d4_broken_link_evidence(ctx: dict) -> pd.DataFrame:
    """断链维锚化合物 OAV>1 超阈占比 vs 全部官方阈值化合物（43）背景逐个+中位。"""
    tiers, Xc, thr, lit = ctx["tiers"], ctx["Xc"], ctx["thr"], ctx["lit"]
    broken = tiers[tiers["锚型"] == "断链"]["维度"].tolist()
    rows = []
    for d in broken:
        comp = qp.DIRECT_ANCHOR[d]
        oav = qp.anchor_oav_series(d, Xc, thr, lit)
        rows.append({"对象": f"{d}↔{comp}", "类型": "断链维",
                     "超阈占比": superfrac(oav.to_numpy(dtype=float))})
    bg = []
    for col in thr:
        if col in Xc.columns:
            oav, _ = common.oav_series(Xc, col, thr, lit)
            bg.append(superfrac(oav.to_numpy(dtype=float)))
            rows.append({"对象": col, "类型": "背景化合物", "超阈占比": bg[-1]})
    rows.append({"对象": "背景中位(43化合物)", "类型": "背景中位",
                 "超阈占比": background_median(bg)})
    df = pd.DataFrame(rows)
    df.to_csv(_fig_out("D4_断链OAV证据.csv"), index=False, encoding="utf-8-sig")
    print(f"[D4] 断链维 {len(broken)} 个 {broken}；背景中位超阈占比="
          f"{background_median(bg):.4f}")
    return df


def d5_surface_validity(ctx: dict) -> pd.DataFrame:
    """5 风格×8 关键维中位等级矩阵（中位取整同 R11；风格拼写原值）。"""
    grades, d1 = ctx["grades"], ctx["d1"]
    style = d1["tasting_category_fine"].to_numpy()
    rows = []
    for st in V5_STYLES:
        m = style == st
        if not m.any():
            raise RuntimeError(f"[停机·D5] 风格 {st} 不在 1.csv（拼写漂移）")
        for d in V5_DIMS:
            med = float(np.median(grades.loc[m, d].to_numpy()))
            rows.append({"风格": st, "维度": d, "中位等级": int(np.round(med))})
    df = pd.DataFrame(rows)
    df.to_csv(_fig_out("D5_表面效度热图.csv"), index=False, encoding="utf-8-sig")
    print(f"[D5] {len(V5_STYLES)} 风格×{len(V5_DIMS)} 维={len(df)} 格")
    return df


def d6_grade_distribution(ctx: dict) -> pd.DataFrame:
    """等级分布分锚型（主口径锚型=全量数据决策）；总和=12500 硬断言。"""
    df = d6_table(ctx["tiers"], ctx["grades"])
    df.to_csv(_fig_out("D6_等级分布分锚.csv"), index=False, encoding="utf-8-sig")
    print(f"[D6] 锚型 {len(df) - 1} 类，总计 12500 校验通过")
    return df


def run() -> None:
    """D1→D2→D3→D4→D5→D6 顺序执行（D2 依赖 V3 已算；各产物互不依赖）。"""
    os.makedirs(common.FIGDATA, exist_ok=True)
    ctx = _context()
    d1_oav_ref_sensitivity(ctx)
    d2_v3_scatter(ctx)
    d3_dual_track(ctx)
    d4_broken_link_evidence(ctx)
    d5_surface_validity(ctx)
    d6_grade_distribution(ctx)
    print("[q1_deepen] D1–D6 完成")


if __name__ == "__main__":
    run()
