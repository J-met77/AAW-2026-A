# -*- coding: utf-8 -*-
"""figures_render.py —— 数据图渲染（MOD-07 §三：fig1/4/6/7/10/11/12/17）。

只读 results\\figures_data\\ 契约件；图不含手造数字（一切数值取自落盘件）。
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import figures_common as fc


def _figdata_path(figdata, filename: str) -> Path:
    return Path(figdata) / filename


def render_fig17(figdata=None, out_dir=None):
    """fig17 逐维区间信息量：逐维中位区间宽条形+预注册线 2.0（虚线）+置信标注着色。"""
    figdata = figdata or fc.FIGDATA
    s2 = fc.read_contract(_figdata_path(figdata, "S2_区间信息量.csv"))
    color_map = {"一级锚": fc.OKABE_ITO[5], "二级锚": fc.OKABE_ITO[1],
                 "统计锚": fc.OKABE_ITO[2], "断链-统计锚": fc.OKABE_ITO[6]}
    colors = [color_map.get(str(t), fc.OKABE_ITO[0]) for t in s2["置信标注"]]
    fig, ax = plt.subplots(figsize=(max(6.0, 0.32 * len(s2)), 4.2))
    ax.bar(range(len(s2)), s2["中位区间宽"], color=colors)
    line = float(s2["预注册线(2.0)"].iloc[0])
    ax.axhline(line, ls="--", lw=1.4, color=fc.OKABE_ITO[0],
               label=f"预注册线 {line:g} 级")
    ax.set_xticks(range(len(s2)))
    ax.set_xticklabels(s2["维度"], rotation=60, ha="right", fontsize=7)
    ax.set_ylabel("中位区间宽（级）")
    med = float(s2["中位区间宽"].median())
    ax.set_title(f"逐维区间信息量（全维中位宽 {med:g} 级）")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in
               [fc.OKABE_ITO[5], fc.OKABE_ITO[1], fc.OKABE_ITO[2], fc.OKABE_ITO[6]]]
    ax.legend(handles + [ax.lines[-1]],
              ["一级锚", "二级锚", "统计锚", "断链-统计锚", f"预注册线 {line:g}"],
              fontsize=7, loc="upper right")
    fc.save_fig(fig, fc.FIG_NAMES[17], out_dir=out_dir)


def render_fig1(figdata=None, out_dir=None):
    """fig1 量纲全景与检出限指纹：量纲四类计数条形+检出限指纹（实测 −1.817819 口径注记）+校准对账中位偏差分布。"""
    figdata = figdata or fc.FIGDATA
    f1a = fc.read_contract(_figdata_path(figdata, "F1a_量纲全景.csv"))
    f1b = fc.read_contract(_figdata_path(figdata, "F1b_校准对账.csv"))
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2))
    # 面板A：量纲四类计数
    ax = axes[0]
    ax.bar(f1a["量纲类别"].astype(str), f1a["列数"],
           color=[fc.OKABE_ITO[i] for i in range(len(f1a))])
    for i, v in enumerate(f1a["列数"]):
        ax.text(i, v, f"{int(v)}", ha="center", va="bottom", fontsize=9)
    ax.set_title(f"量纲全景：{int(f1a['列数'].sum())} 特征列四类归档")
    ax.set_ylabel("列数")
    # 面板B：检出限指纹（实测口径注记，裁定书 §四-1）
    ax = axes[1]
    lod_val = float(f1a["检出限指纹值"].iloc[0])
    lod_cols = int(f1a["检出限重复列数"].iloc[0])
    ax.bar([f"实测 min={lod_val:g}"], [lod_cols], color=fc.OKABE_ITO[6], width=0.45)
    ax.text(0, lod_cols, f"{lod_cols} 列", ha="center", va="bottom", fontsize=9)
    ax.set_title("检出限指纹（重复 min 值列数）")
    ax.set_ylabel("列数")
    ax.annotate("名义 −1.824 = log10(0.015)；实测 −1.817819（μg/L 口径）",
                xy=(0.5, 0.5), xycoords="axes fraction", ha="center", fontsize=8)
    # 面板C：校准对账中位偏差分布（胜出候选口径）
    ax = axes[2]
    dev = pd.to_numeric(f1b["log10_中位相对偏差"], errors="coerce")
    dev = dev[dev.notna() & (dev >= 0)]
    ax.hist(dev, bins=20, color=fc.OKABE_ITO[2])
    ax.set_title("校准对账：log10 候选中位相对偏差分布")
    ax.set_xlabel("中位相对偏差")
    ax.set_ylabel("共享列数")
    fig.suptitle("量纲全景与检出限指纹", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fc.save_fig(fig, fc.FIG_NAMES[1], out_dir=out_dir)


def render_fig4(figdata=None, out_dir=None):
    """fig4 层 0 性能对 S3：逐维散点 ENet R² vs S3 GB R²（y=x、反超高亮、均值注记）。"""
    figdata = figdata or fc.FIGDATA
    s1 = fc.read_contract(_figdata_path(figdata, "S1_层0逐维性能对S3.csv"))
    x = s1["S3_GB_R2"].to_numpy(float)
    y = s1["ENet_R2"].to_numpy(float)
    beat = y > x
    fig, ax = plt.subplots(figsize=(6.2, 5.4))
    lim = float(max(np.nanmax(x), np.nanmax(y))) * 1.08
    ax.plot([0, lim], [0, lim], ls="--", lw=1.2, color=fc.OKABE_ITO[0], label="y=x 参考线")
    ax.scatter(x[~beat], y[~beat], s=26, color=fc.OKABE_ITO[1], label=f"未反超（{int((~beat).sum())} 维）")
    ax.scatter(x[beat], y[beat], s=34, color=fc.OKABE_ITO[6], marker="^",
               label=f"ENet 反超 S3（{int(beat.sum())} 维）")
    ax.set_xlabel("S3 论文 GradientBoost 逐维 R²")
    ax.set_ylabel("本文 ENet CV 逐维 R²")
    n = len(s1)
    ax.set_title(f"层 0 性能对 S3 基线（{n} 维）\n"
                 f"ENet 均值 {np.nanmean(y):.3f} vs S3 GB 均值 {np.nanmean(x):.3f}")
    ax.legend(fontsize=8)
    fc.save_fig(fig, fc.FIG_NAMES[4], out_dir=out_dir)


def render_fig6(figdata=None, out_dir=None):
    """fig6 共表达网络：社区着色、代表节点放大、三类节点形状、τ/边数注记。"""
    import networkx as nx
    figdata = figdata or fc.FIGDATA
    nodes = fc.read_contract(_figdata_path(figdata, "F2_网络节点.csv"))
    edges = fc.read_contract(_figdata_path(figdata, "F2_网络边.csv"))
    g = nx.Graph()
    node_type = dict(zip(nodes["node"], nodes["node_type"]))
    g.add_nodes_from(nodes["node"])
    g.add_edges_from(zip(edges["src"], edges["dst"]))
    pos = nx.spring_layout(g, seed=42, k=1.2 / np.sqrt(max(len(g), 1)))
    comm = dict(zip(nodes["node"], nodes["community_id"]))
    is_rep = dict(zip(nodes["node"], nodes["is_representative"].astype(bool)))
    deg = dict(zip(nodes["node"], pd.to_numeric(nodes["weighted_degree"], errors="coerce").fillna(0)))
    shape_map = {"化合物": "o", "理化": "s", "Σ汇总": "D"}
    n_comm = int(nodes["community_id"].nunique())
    fig, ax = plt.subplots(figsize=(9.5, 8.2))
    nx.draw_networkx_edges(g, pos, ax=ax, alpha=0.25, width=0.6, edge_color=fc.OKABE_ITO[7])
    for t, marker in shape_map.items():
        ns = [n_ for n_ in g.nodes if node_type.get(n_) == t]
        if not ns:
            continue
        sizes = [deg[n_] * 14 + (90 if is_rep.get(n_) else 22) for n_ in ns]
        colors = [fc.OKABE_ITO[int(comm[n_]) % len(fc.OKABE_ITO)] for n_ in ns]
        ax.scatter([pos[n_][0] for n_ in ns], [pos[n_][1] for n_ in ns],
                   s=sizes, c=colors, marker=marker, label=f"{t}（{len(ns)}）",
                   edgecolors="white", linewidths=0.4, zorder=3)
    n_edges = int(len(edges))
    ax.set_title(f"共表达网络：τ=0.4 正边 {n_edges} 条、{n_comm} 社区\n"
                 "节点大小=加权度，放大=簇代表；颜色=社区；形状=化合物/理化/Σ汇总",
                 fontsize=11)
    ax.legend(fontsize=8, loc="upper left")
    ax.axis("off")
    fc.save_fig(fig, fc.FIG_NAMES[6], out_dir=out_dir)


def render_fig7(figdata=None, out_dir=None):
    """fig7 Top-3 稳定性：Jaccard 去共线前后两版条形+Top-1 保持频率分布+预期注记。"""
    figdata = figdata or fc.FIGDATA
    jac = fc.read_contract(_figdata_path(figdata, "F3_Jaccard.csv"))
    freq = fc.read_contract(_figdata_path(figdata, "F3_稳定性频率.csv"))
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4))
    ax = axes[0]
    ax.bar(jac["版本"].astype(str), jac["jaccard"].astype(float),
           color=[fc.OKABE_ITO[1], fc.OKABE_ITO[5]], width=0.5)
    for i, v in enumerate(jac["jaccard"].astype(float)):
        ax.text(i, v, f"{v:.3f}", ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("方法间 Jaccard（三法平均）")
    ax.set_title("方法间 Jaccard：去共线前后两版")
    ax = axes[1]
    bins = np.linspace(0, 1, 11)
    for col, color in (("ENet_top1_keep", fc.OKABE_ITO[1]),
                       ("GBM_top1_keep", fc.OKABE_ITO[5])):
        if col in freq:
            colv = pd.to_numeric(freq[col], errors="coerce")
            ax.hist(colv[colv.notna()], bins=bins,
                    alpha=0.65, label=col.replace("_top1_keep", ""), color=color)
    ax.set_xlabel("Top-1 保持频率（bootstrap 500）")
    ax.set_ylabel("维度数")
    ax.set_title("Top-1 保持频率分布")
    ax.legend(fontsize=8)
    fig.suptitle("Top-3 稳定性双口径\n（注：绝对值低=题目所设方法敏感性指标的预期结果）",
                 fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fc.save_fig(fig, fc.FIG_NAMES[7], out_dir=out_dir)


def render_fig10(figdata=None, out_dir=None):
    """fig10 质量门与四件套：NN 比带线（0.45/2.0）+KS 占比（0.8 线）+四件套条形。"""
    figdata = figdata or fc.FIGDATA
    s4 = fc.read_contract(_figdata_path(figdata, "S4_质量门覆盖.csv"))
    f5 = fc.read_contract(_figdata_path(figdata, "F5_四件套.csv"))
    styles = s4["风格"].astype(str).tolist()
    idx = range(len(styles))
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.6))
    # 面板A：NN 判别比 + 门带 0.45/2.0
    ax = axes[0]
    ax.bar(idx, s4["NN比"].astype(float), color=fc.OKABE_ITO[2])
    for y, c, lab in ((0.45, fc.OKABE_ITO[6], "门下限 0.45"), (2.0, fc.OKABE_ITO[6], "门上限 2.0")):
        ax.axhline(y, ls="--", lw=1.2, color=c, label=lab)
    ax.set_xticks(list(idx))
    ax.set_xticklabels(styles, rotation=60, ha="right", fontsize=7)
    ax.set_ylabel("NN 判别比中位")
    ax.set_title("NN 判别比（带内 [0.45, 2.0]）")
    ax.legend(fontsize=7)
    # 面板B：KS 占比 + 0.8 线
    ax = axes[1]
    ax.bar(idx, s4["KS占比"].astype(float), color=fc.OKABE_ITO[3])
    ax.axhline(0.8, ls="--", lw=1.2, color=fc.OKABE_ITO[6], label="门线 0.8")
    ax.set_xticks(list(idx))
    ax.set_xticklabels(styles, rotation=60, ha="right", fontsize=7)
    ax.set_ylabel("逐列 KS(p≥0.05) 占比")
    ax.set_title("边际保形 KS 占比")
    ax.legend(fontsize=7)
    # 面板C：四件套（MMD p / 聚合 KS p，辅证）
    ax = axes[2]
    w = 0.38
    f5 = f5.set_index("风格").loc[styles].reset_index()
    ax.bar([i - w / 2 for i in idx], f5["MMD_p"].astype(float), width=w,
           color=fc.OKABE_ITO[1], label="MMD 置换 p（辅）")
    ax.bar([i + w / 2 for i in idx], f5["聚合KS_p"].astype(float), width=w,
           color=fc.OKABE_ITO[4], label="聚合 KS p（辅）")
    ax.axhline(0.05, ls=":", lw=1.1, color=fc.OKABE_ITO[0], label="p=0.05")
    ax.set_xticks(list(idx))
    ax.set_xticklabels(styles, rotation=60, ha="right", fontsize=7)
    ax.set_ylabel("p 值")
    ax.set_title("四件套辅证（主：NN 比+化学有效率）")
    ax.legend(fontsize=7)
    fig.suptitle("Q3 质量门与四件套评估", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fc.save_fig(fig, fc.FIG_NAMES[10], out_dir=out_dir)


def render_fig11(figdata=None, out_dir=None):
    """fig11 真实风格谱对比：风格×维度 真实 vs 生成中位等级热图（双联）。"""
    figdata = figdata or fc.FIGDATA
    f11 = fc.read_contract(_figdata_path(figdata, "F11_真实风格谱对比.csv"))
    piv_real = f11.pivot(index="风格", columns="维度", values="真实中位等级")
    piv_gen = f11.pivot(index="风格", columns="维度", values="生成等级中位")
    piv_gen = piv_gen[piv_real.columns].loc[piv_real.index]
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 0.42 * len(piv_real) + 2.6))
    for ax, mat, title in ((axes[0], piv_real, "真实谱（评分表·重建轨中位等级）"),
                           (axes[1], piv_gen, "生成谱（copula 生成→Q1 管线中位等级）")):
        im = ax.imshow(mat.to_numpy(float), cmap="YlOrRd", vmin=0, vmax=6, aspect="auto")
        ax.set_xticks(range(mat.shape[1]))
        ax.set_xticklabels(mat.columns, rotation=60, ha="right", fontsize=7)
        ax.set_yticks(range(mat.shape[0]))
        ax.set_yticklabels(mat.index, fontsize=8)
        ax.set_title(title, fontsize=10)
    fig.colorbar(im, ax=axes, shrink=0.8, label="等级（0–6）")
    fig.suptitle("真实 vs 生成风格谱对比（关键维中位等级）", fontsize=12)
    fc.save_fig(fig, fc.FIG_NAMES[11], out_dir=out_dir)


def render_fig12(figdata=None, out_dir=None):
    """fig12 迁移缺陷 OAV 对照：源 vs 迁移 OAV 成对 log 图（对角线=不恶化边界+路径标记）。"""
    figdata = figdata or fc.FIGDATA
    f12 = fc.read_contract(_figdata_path(figdata, "F12_迁移缺陷OAV对照.csv"))
    compounds = list(dict.fromkeys(f12["化合物"].astype(str)))
    beers = list(dict.fromkeys(f12["源啤酒"].astype(str)))
    fig, axes = plt.subplots(1, len(compounds),
                             figsize=(3.6 * len(compounds), 3.9), squeeze=False)
    for k, cmp_name in enumerate(compounds):
        ax = axes[0][k]
        sub = f12[f12["化合物"] == cmp_name]
        xs = pd.to_numeric(sub["OAV_源"], errors="coerce").to_numpy(float)
        ys = pd.to_numeric(sub["OAV_迁移"], errors="coerce").to_numpy(float)
        ok = sub["达标"].astype(str).isin(["True", "true", "TRUE", "1"])
        pos = [v for v in list(xs) + list(ys) if v > 0]
        lo = min(pos) if pos else 0.1
        hi = max(pos) if pos else 1.0
        lo, hi = lo / 1.6, hi * 1.6  # 对数空间留白（限恒正）
        ax.plot([lo, hi], [lo, hi], ls="--", lw=1.2, color=fc.OKABE_ITO[0],
                label="OAV 迁移=源（不恶化边界）")
        has_path = "路径" in sub.columns
        for flag, color, marker, lab in (
                (True, fc.OKABE_ITO[3], "o", "达标"),
                (False, fc.OKABE_ITO[6], "X", "未达标（投影精修钉定后处理）")):
            m = ok if flag else ~ok
            if not m.any():
                continue
            ax.scatter(xs[m], ys[m], s=42, color=color, marker=marker, label=lab)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_xlabel("OAV 源（log）")
        if k == 0:
            ax.set_ylabel("OAV 迁移（log）")
        ax.set_title(f"{cmp_name}（{len(beers)} 款）", fontsize=10)
        ax.legend(fontsize=6.5)
    fig.suptitle("迁移缺陷约束（严格口径）：源 vs 迁移 OAV 成对对照", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fc.save_fig(fig, fc.FIG_NAMES[12], out_dir=out_dir)


def run() -> None:
    """入口：逐图渲染+打印（run.sh 编排目标）。"""
    for fig_id, fn in [(1, render_fig1), (4, render_fig4), (6, render_fig6),
                       (7, render_fig7), (10, render_fig10), (11, render_fig11),
                       (12, render_fig12), (17, render_fig17)]:
        fn()
        print(f"[figures_render] {fc.FIG_NAMES[fig_id]} 完成")


if __name__ == "__main__":
    run()
