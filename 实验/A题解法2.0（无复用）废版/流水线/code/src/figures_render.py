# -*- coding: utf-8 -*-
"""figures_render.py — 数据图渲染（fig1/4/6/7/10/11/12，共 7 张）。

渲染规范（接口契约 §4）：Microsoft YaHei、8.5pt、dpi300、Okabe-Ito、
constrained_layout、PDF+PNG 双出至 流水线\\论文\\figures\\。
数据源：results\\figures_data 契约 CSV（列名有契约者照契约；无契约者见 D7 报告声明）。
fig11 由 1.csv 经 common.feature_space 现算（真实数据，非 figures_data）。

用法：python src/figures_render.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
import common  # noqa: E402

# Okabe-Ito（契约 §4）
OKABE = {
    "蓝": "#0072B2", "橙": "#E69F00", "绿": "#009E73", "天蓝": "#56B4E9",
    "朱红": "#D55E00", "粉": "#CC79A7", "黄": "#F0E442",
}

DEFAULT_OUT = common.PIPE / "论文" / "figures"


def setup_style() -> None:
    matplotlib.rcParams.update({
        "font.family": "Microsoft YaHei",
        "font.sans-serif": ["Microsoft YaHei"],
        "font.size": 8.5,
        "axes.unicode_minus": False,
        "savefig.dpi": 300,
    })


def save_dual(fig, out_dir: Path, stem: str, dpi: int = 300) -> list[Path]:
    """PDF+PNG 双出（bbox tight、300dpi）。"""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf = out_dir / f"{stem}.pdf"
    png = out_dir / f"{stem}.png"
    fig.savefig(pdf, bbox_inches="tight")
    fig.savefig(png, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return [pdf, png]


def read_csv_s(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig")


def resolve_col(df: pd.DataFrame, candidates: list, purpose: str) -> str:
    """按候选名解析列（精确→大小写折叠→子串），无则报可诊断错误。"""
    cols = list(df.columns)
    fold = {str(c).strip().lower(): c for c in cols}
    for cand in candidates:
        if cand in cols:
            return cand
        if str(cand).lower() in fold:
            return fold[str(cand).lower()]
    for cand in candidates:
        for c in cols:
            if str(cand).lower() in str(c).lower():
                return c
    raise KeyError(f"[{purpose}] 缺少列，候选 {candidates}；实际列={cols}")


def fig1(figdata: Path, out_dir: Path) -> list[Path]:
    """fig1 量纲全景与检出限指纹（F1a/F1b）。"""
    f1a = read_csv_s(figdata / "F1a_量纲全景.csv")
    f1b = read_csv_s(figdata / "F1b_校准对账.csv")
    cat = resolve_col(f1a, ["量纲类别"], "F1a 类别")
    lod = resolve_col(f1a, ["n_loD", "哨兵行数", "检出限行数"], "F1a 检出限计数")
    order = list(pd.unique(f1a[cat]))

    fig, axes = plt.subplots(1, 3, figsize=(6.3, 2.5), constrained_layout=True)
    ax = axes[0]
    counts = f1a[cat].value_counts().reindex(order).fillna(0)
    ax.bar(range(len(order)), counts.values, color=OKABE["蓝"])
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels(order, rotation=45, ha="right", fontsize=6.5)
    ax.set_ylabel("特征列数")
    ax.set_title("(a) 231 特征量纲全景", fontsize=8.5)

    ax = axes[1]
    cov = f1a.groupby(cat)[lod].apply(lambda s: (s > 0).sum()).reindex(order).fillna(0)
    tot = counts
    ax.bar(range(len(order)), tot.values, color="#BBBBBB", label="全部列")
    ax.bar(range(len(order)), cov.values, color=OKABE["朱红"], label="含检出限删失")
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels(order, rotation=45, ha="right", fontsize=6.5)
    ax.legend(fontsize=6.5)
    ax.set_title("(b) 检出限指纹（-1.818 哨兵）覆盖", fontsize=8.5)

    ax = axes[2]
    logcol = next((c for c in f1b.columns if "偏差log10" in str(c) or c == "rel_err_log10"), None)
    if logcol:  # 宽表口径（阶段1 产物）：两列偏差各一簇
        rawcol = resolve_col(f1b, ["对账相对偏差raw", "rel_err_raw"], "F1b raw 偏差")
        for k, (col, c) in enumerate([(logcol, OKABE["蓝"]), (rawcol, OKABE["橙"])]):
            v = pd.to_numeric(f1b[col], errors="coerce").clip(lower=1e-11)
            ax.scatter([k] * len(v), v, s=8, color=c, alpha=0.75)
    else:  # 长表口径（契约 fixture）：判定+rel_err
        kind = resolve_col(f1b, ["判定", "量纲判定"], "F1b 判定")
        err = resolve_col(f1b, ["rel_err", "相对偏差"], "F1b 偏差")
        for k, (lab, c) in enumerate([("log10", OKABE["蓝"]), ("raw", OKABE["橙"])]):
            sub = f1b[f1b[kind].astype(str).str.contains(lab, case=False)]
            ax.scatter([k] * len(sub), sub[err].clip(lower=1e-11), s=8, color=c, alpha=0.75)
    ax.set_yscale("log")
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["log10 判定列", "raw 判定列"])
    ax.set_ylabel("中位相对误差")
    ax.set_title("(c) 校准集 70 共享列对账", fontsize=8.5)
    return save_dual(fig, out_dir, "fig1_量纲全景与检出限指纹")


def fig4(figdata: Path, out_dir: Path) -> list[Path]:
    """fig4 层0 逐维 R² 对论文 GB 基线散点（S1）。"""
    s1 = read_csv_s(figdata / "S1_层0逐维性能对S3.csv")
    gb = resolve_col(s1, ["paper_GB"], "S1 论文基线")
    enet = resolve_col(s1, ["enet_r2"], "S1 ENet")
    pls = resolve_col(s1, ["pls_r2"], "S1 PLS")

    fig, ax = plt.subplots(figsize=(3.6, 3.4), constrained_layout=True)
    lo = float(np.nanmin([s1[gb].min(), s1[enet].min(), s1[pls].min()])) - 0.03
    hi = float(np.nanmax([s1[gb].max(), s1[enet].max(), s1[pls].max()])) + 0.03
    ax.plot([lo, hi], [lo, hi], color="#888888", lw=0.8, ls="--", label="y = x")
    ax.scatter(s1[gb], s1[pls], s=10, color=OKABE["橙"], alpha=0.8, label="PLS")
    ax.scatter(s1[gb], s1[enet], s=10, color=OKABE["蓝"], alpha=0.8, label="ENet（主模型）")
    n_gain = int((s1[enet] > s1[gb]).sum())
    ax.annotate(
        f"均值：ENet {s1[enet].mean():.3f} vs GB {s1[gb].mean():.3f}\n"
        f"ENet 反超维数 {n_gain}/{len(s1)}",
        xy=(0.03, 0.97), xycoords="axes fraction", va="top", fontsize=7,
    )
    ax.set_xlabel("论文 GB 基线 R²（zenodo Table S3）")
    ax.set_ylabel("本文层 0 R²")
    ax.set_title("层 0 逐维性能对 S3 基线", fontsize=8.5)
    ax.legend(loc="lower right", fontsize=7)
    return save_dual(fig, out_dir, "fig4_层0性能对S3基线")


def fig6(figdata: Path, out_dir: Path) -> list[Path]:
    """fig6 共表达网络（F2 节点+边；社区着色、簇代表方块）。"""
    import networkx as nx

    nd = read_csv_s(figdata / "F2_网络节点.csv")
    ed = read_csv_s(figdata / "F2_网络边.csv")
    n_id = resolve_col(nd, ["node", "节点", "id", "name"], "F2 节点 id")
    n_com = resolve_col(nd, ["community", "社区", "cluster"], "F2 社区")
    n_rep = resolve_col(nd, ["is_rep", "is_representative", "代表"], "F2 代表标志")
    e_src = resolve_col(ed, ["source", "src", "节点1", "源"], "F2 边 source")
    e_dst = resolve_col(ed, ["target", "dst", "节点2", "目标"], "F2 边 target")
    e_w = resolve_col(ed, ["rho", "weight", "权重"], "F2 边权重")

    G = nx.Graph()
    for _, r in nd.iterrows():
        G.add_node(str(r[n_id]))
    for _, r in ed.iterrows():
        G.add_edge(str(r[e_src]), str(r[e_dst]), weight=float(r[e_w]))
    pos = nx.spring_layout(G, seed=42, weight="weight")

    fig, ax = plt.subplots(figsize=(5.2, 4.6), constrained_layout=True)
    comms = sorted(pd.unique(nd[n_com]))
    cmap = plt.get_cmap("tab10")
    for _, r in nd.iterrows():
        nid = str(r[n_id])
        is_rep = bool(r[n_rep]) if not pd.isna(r[n_rep]) else False
        color = cmap(int(r[n_com]) % 10)
        ax.scatter(
            pos[nid][0], pos[nid][1],
            marker="s" if is_rep else "o",
            s=52 if is_rep else 18,
            color=color,
            edgecolors="black" if is_rep else "none",
            linewidths=0.5, zorder=3 if is_rep else 2,
        )
    for _, r in ed.iterrows():
        a, b = str(r[e_src]), str(r[e_dst])
        ax.plot([pos[a][0], pos[b][0]], [pos[a][1], pos[b][1]],
                color="#999999", lw=0.3 + 1.2 * float(r[e_w]), alpha=0.25, zorder=1)
    if len(nd) <= 60:
        for _, r in nd.iterrows():
            if bool(r[n_rep]) if not pd.isna(r[n_rep]) else False:
                nid = str(r[n_id])
                ax.annotate(nid, pos[nid], fontsize=5.5, xytext=(2, 2),
                            textcoords="offset points")
    n_rep_n = int((nd[n_rep].astype(bool)).sum()) if len(nd) else 0
    ax.set_title(
        f"共表达网络（节点 {G.number_of_nodes()}，正边 {G.number_of_edges()}，"
        f"社区 {len(comms)}，簇代表（方块）{n_rep_n}）",
        fontsize=8.5,
    )
    ax.set_axis_off()
    return save_dual(fig, out_dir, "fig6_共表达网络")


def fig7(figdata: Path, out_dir: Path) -> list[Path]:
    """fig7 Top-3 稳定性（F3 频率 + Jaccard 热图）。

    两表兼容两种口径：C 工位实际长表（频率=维度/方法/成员/频率，先按方法聚合；
    Jaccard=维度/version/pair/jaccard，按 (version,pair) 透视 2×3 矩阵）与
    D 工位 fixture 声明的宽表（method,mean_top1_freq / method_pair,pre,post）。
    """
    fr = read_csv_s(figdata / "F3_稳定性频率.csv")
    ja = read_csv_s(figdata / "F3_Jaccard.csv")
    m = resolve_col(fr, ["method", "方法"], "F3 方法")
    f = resolve_col(fr, ["mean_top1_freq", "频率", "top1_freq"], "F3 频率")
    if any(c in fr.columns for c in ("dim", "维度")):  # 逐维长表口径则先按方法聚合
        fr = fr.groupby(m, as_index=False)[f].mean()

    fig, axes = plt.subplots(1, 2, figsize=(6.1, 2.7), constrained_layout=True)
    ax = axes[0]
    ax.bar(fr[m], fr[f], color=[OKABE["蓝"], OKABE["橙"], OKABE["绿"]][: len(fr)])
    ax.axhline(0.5, color=OKABE["朱红"], ls="--", lw=0.8)
    ax.annotate("0.5 参考线", xy=(0.02, 0.51), xycoords="axes fraction", fontsize=6.5, color=OKABE["朱红"])
    ax.set_ylabel("Top-1 入选频率（bootstrap 500）")
    ax.set_title("(a) Top-1 稳定性频率", fontsize=8.5)
    ax.tick_params(axis="x", labelsize=7)

    ax = axes[1]
    pair = resolve_col(ja, ["method_pair", "方法对", "pair"], "F3 方法对")
    ver = next((c for c in ("version", "版本") if c in ja.columns), None)
    val = next((c for c in ("jaccard", "value", "值") if c in ja.columns), None)
    if ver is not None and val is not None:  # 长表口径：透视 行=version(前/后) × 列=方法对
        piv = ja.pivot_table(index=ver, columns=pair, values=val, aggfunc="mean")
        ordered = [v for v in ("去共线前", "去共线后") if v in piv.index]
        piv = piv.reindex(ordered + [i for i in piv.index if i not in ordered])
        mat = piv.to_numpy(dtype=float)
        y_labels, x_labels = [str(i) for i in piv.index], [str(c) for c in piv.columns]
    else:  # 宽表口径：行=方法对，列=前/后
        val_cols = [c for c in ja.columns if c != pair]
        mat = ja[val_cols].to_numpy(dtype=float)
        y_labels, x_labels = ja[pair].astype(str).tolist(), val_cols
    im = ax.imshow(mat, cmap="Blues", vmin=0, vmax=max(0.3, float(np.nanmax(mat))))
    ax.set_xticks(range(mat.shape[1]))
    ax.set_xticklabels(x_labels, fontsize=7)
    ax.set_yticks(range(mat.shape[0]))
    ax.set_yticklabels(y_labels, fontsize=7)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax.annotate(f"{mat[i, j]:.3f}", xy=(j, i), ha="center", va="center",
                        fontsize=6.5, color="white" if mat[i, j] > np.nanmax(mat) * 0.6 else "black")
    ax.set_title("(b) 方法间 Jaccard（去共线前/后）", fontsize=8.5)
    fig.colorbar(im, ax=ax, shrink=0.85)
    return save_dual(fig, out_dir, "fig7_Top3稳定性")


def fig10(figdata: Path, out_dir: Path) -> list[Path]:
    """fig10 质量门覆盖（S4）+ 四件套对基准（F5）。"""
    s4 = read_csv_s(figdata / "S4_质量门覆盖.csv")
    f5 = read_csv_s(figdata / "F5_四件套.csv")
    st = resolve_col(s4, ["style", "风格"], "S4 风格")
    nn = resolve_col(s4, ["nn_ratio", "NN比"], "S4 NN 比")
    ks = resolve_col(s4, ["ks_pass_ratio", "ks_share", "KS占比"], "S4 KS 占比")
    ps = resolve_col(s4, ["passed", "通过"], "S4 通过")
    named = set(common.MUST_PASS_STYLES)

    fig, axes = plt.subplots(2, 2, figsize=(6.3, 4.6), constrained_layout=True)
    x = np.arange(len(s4))

    ax = axes[0, 0]
    colors = [OKABE["绿"] if bool(v) else OKABE["朱红"] for v in s4[ps]]
    ax.bar(x, s4[nn], color=colors)
    ax.axhspan(0.45, 2.0, color=OKABE["绿"], alpha=0.12)
    for i, s in enumerate(s4[st]):
        if str(s) in named:
            ax.annotate("★", xy=(i, s4[nn].iloc[i]), ha="center", va="bottom", fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels(s4[st], rotation=90, fontsize=4.8)
    ax.set_ylabel("NN 判别比中位")
    ax.set_title("(a) 质量门：NN 比（带=达标域，★=点名风格）", fontsize=8)

    ax = axes[0, 1]
    cv = resolve_col(f5, ["chem_validity", "chem_valid", "化学有效性"], "F5 化学有效性")
    ax.bar(x, f5[cv], color=OKABE["蓝"])
    ax.axhline(1.0, color=OKABE["朱红"], ls="--", lw=0.8)
    ax.set_ylim(min(0.9, float(f5[cv].min()) - 0.02), 1.01)
    ax.set_xticks(x)
    ax.set_xticklabels(f5[st] if st in f5.columns else s4[st], rotation=90, fontsize=4.8)
    ax.set_ylabel("化学有效性")
    ax.set_title("(b) 四件套：化学有效性（线=100%）", fontsize=8)

    ax = axes[1, 0]
    ax.bar(x, s4[ks], color=OKABE["天蓝"])
    ax.axhline(0.8, color=OKABE["朱红"], ls="--", lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(s4[st], rotation=90, fontsize=4.8)
    ax.set_ylabel("KS(p≥0.05) 列占比")
    ax.set_title("(c) 四件套：KS 占比（线=0.8 门限）", fontsize=8)

    ax = axes[1, 1]
    mp = resolve_col(f5, ["mmd_p", "MMD p"], "F5 MMD p")
    ax.scatter(x, f5[mp].clip(lower=1e-4), s=12, color=OKABE["粉"])
    ax.axhline(0.05, color=OKABE["朱红"], ls="--", lw=0.8)
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(f5[st] if st in f5.columns else s4[st], rotation=90, fontsize=4.8)
    ax.set_ylabel("MMD 置换 p（辅）")
    ax.set_title("(d) 四件套：MMD p（线=0.05）", fontsize=8)
    return save_dual(fig, out_dir, "fig10_质量门与四件套")


def fig11(out_dir: Path) -> list[Path]:
    """fig11 真实风格谱对比（由 1.csv 经 common 现算，确定性）。"""
    d1 = common.load_raw()[0]
    xn, _xc = common.feature_space(d1)
    styles = d1["tasting_category_fine"].to_numpy()
    pair = ("Tripel", "Pils/Lager")
    feats = list(xn.columns)
    med = {}
    iqr = {}
    for s in pair:
        sub = xn[styles == s]
        med[s] = sub.median(axis=0).to_numpy()
        q1v = sub.quantile(0.25, axis=0).to_numpy()
        q3v = sub.quantile(0.75, axis=0).to_numpy()
        iqr[s] = (q1v, q3v)
    delta = np.abs(med[pair[0]] - med[pair[1]])
    order = np.lexsort((np.array(feats), -delta))[:12]  # 效应量降序、同值按列名
    idx = list(order)

    fig, ax = plt.subplots(figsize=(6.1, 2.8), constrained_layout=True)
    xs = np.arange(len(idx))
    for s, c, mk in [(pair[0], OKABE["蓝"], "o"), (pair[1], OKABE["橙"], "^")]:
        y = med[s][idx]
        lo_b, hi_b = iqr[s][0][idx], iqr[s][1][idx]
        ax.plot(xs, y, marker=mk, ms=3.5, lw=1.0, color=c, label=f"{s} 中位（真实）")
        ax.fill_between(xs, lo_b, hi_b, color=c, alpha=0.15)
    ax.set_xticks(xs)
    ax.set_xticklabels([feats[i] for i in idx], rotation=45, ha="right", fontsize=5.8)
    ax.set_ylabel("log10 浓度（规范空间）")
    ax.set_title("真实风格谱对比：Tripel vs Pils/Lager（Top-12 差异化合物，带=IQR）", fontsize=8.5)
    ax.legend(fontsize=7)
    return save_dual(fig, out_dir, "fig11_真实风格谱对比")


def fig12(results: Path, out_dir: Path) -> list[Path]:
    """fig12 迁移前后缺陷 OAV 对照（问题3_缺陷约束严格口径.csv）。"""
    df = read_csv_s(results / "问题3_缺陷约束严格口径.csv")
    c_beer = resolve_col(df, ["beer"], "缺陷约束 beer")
    c_comp = resolve_col(df, ["compound", "化合物"], "缺陷约束 化合物")
    c_src = resolve_col(df, ["oav_source", "oav_src", "源OAV", "OAV_源"], "缺陷约束 源 OAV")
    c_mig = resolve_col(df, ["oav_migrated", "oav_mig", "迁移OAV", "OAV_迁移"], "缺陷约束 迁移 OAV")
    c_ok = resolve_col(df, ["strict_ok"], "缺陷约束 strict_ok")
    comps = list(pd.unique(df[c_comp]))
    n_ok = int(df[c_ok].astype(bool).sum())
    n_all = len(df)
    floor = 1e-3

    fig, axes = plt.subplots(1, len(comps), figsize=(6.3, 2.6), constrained_layout=True,
                             sharey=False)
    if len(comps) == 1:
        axes = [axes]
    beers = sorted(pd.unique(df[c_beer]))
    xb = np.arange(len(beers))
    for ax, comp in zip(axes, comps):
        sub = df[df[c_comp] == comp].set_index(c_beer)
        src = sub.loc[beers, c_src].to_numpy(dtype=float)
        mig = sub.loc[beers, c_mig].to_numpy(dtype=float)
        ax.bar(xb - 0.2, np.clip(src, floor, None), width=0.4, color=OKABE["蓝"], label="迁移前（源）")
        ax.bar(xb + 0.2, np.clip(mig, floor, None), width=0.4, color=OKABE["橙"], label="迁移后")
        ax.set_yscale("log")
        ax.axhline(1.0, color="#888888", ls=":", lw=0.8)
        ax.set_title(str(comp), fontsize=8)
        ax.set_xticks(xb[:: max(1, len(xb) // 6)])
        ax.tick_params(axis="x", labelsize=5.5)
        ax.set_xlabel("源 beer")
    axes[0].set_ylabel("OAV（对数轴）")
    fig.suptitle(f"迁移前后缺陷 OAV 对照（严格口径 {n_ok}/{n_all} 达标；虚线=OAV 1）",
                 fontsize=8.5)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper right", ncol=2, fontsize=7)
    return save_dual(fig, out_dir, "fig12_迁移缺陷OAV对照")


def main(figdata_dir=None, results_dir=None, out_dir=None) -> list[Path]:
    """渲染 7 张数据图，返回全部落盘路径。"""
    setup_style()
    figdata = Path(figdata_dir) if figdata_dir else common.FIGDATA
    results = Path(results_dir) if results_dir else common.RESULTS
    out = Path(out_dir) if out_dir else DEFAULT_OUT
    paths: list[Path] = []
    print("[figures_render] fig1 量纲全景与检出限指纹 ...")
    paths += fig1(figdata, out)
    print("[figures_render] fig4 层0性能对S3基线 ...")
    paths += fig4(figdata, out)
    print("[figures_render] fig6 共表达网络 ...")
    paths += fig6(figdata, out)
    print("[figures_render] fig7 Top3稳定性 ...")
    paths += fig7(figdata, out)
    print("[figures_render] fig10 质量门与四件套 ...")
    paths += fig10(figdata, out)
    print("[figures_render] fig11 真实风格谱对比（1.csv 现算）...")
    paths += fig11(out)
    print("[figures_render] fig12 迁移缺陷OAV对照 ...")
    paths += fig12(results, out)
    print(f"[figures_render] 完成 {len(paths)} 个文件 → {out}")
    return paths


if __name__ == "__main__":
    main()
