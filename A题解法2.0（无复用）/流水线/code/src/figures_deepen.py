# -*- coding: utf-8 -*-
"""figures_deepen.py —— 深化图渲染收口（MOD-07 §三：fig13–16 + 15 图清单/命名断言）。

只读 results\\figures_data\\ 契约件；深化四图数据装配 + verify_figures 收口复核。
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import figures_common as fc

FIG_IDS_ALL = list(fc.FIG_IDS)  # fig{0,1,3,4,6,7,8,10,11,12,13,14,15,16,17}


def _p(figdata, name):
    return (Path(figdata) if figdata else fc.FIGDATA) / name


def render_fig13(figdata=None, out_dir=None):
    """fig13 V3 结构对比散点：成对删 NaN 后 1081 对（补裁-03）rho_本文 vs rho_5csv+拟合线+V3 值注记（V3=对内 Spearman，数据导出）。"""
    d2 = fc.read_contract(_p(figdata, "D2_V3结构对比.csv"))
    x = d2["rho_本文"].to_numpy(float)
    y = d2["rho_5csv"].to_numpy(float)
    v3 = float(pd.Series(x).corr(pd.Series(y), method="spearman"))
    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    ax.scatter(x, y, s=10, alpha=0.5, color=fc.OKABE_ITO[2], edgecolors="none")
    k, b = np.polyfit(x, y, 1)
    xs = np.linspace(np.nanmin(x), np.nanmax(x), 50)
    ax.plot(xs, k * xs + b, lw=1.6, color=fc.OKABE_ITO[6], label=f"线性拟合 y={k:.3f}x+{b:.3f}")
    ax.set_xlabel("本文重建等级维度间 Spearman ρ")
    ax.set_ylabel("5.csv 感官相关矩阵 ρ")
    n_dims = len(set(d2["dim_a"].astype(str)) | set(d2["dim_b"].astype(str)))
    ax.set_title(f"V3 结构对比（{n_dims} 维入对、成对删 NaN 后 {len(d2)} 对上三角）\nV3 = {v3:.3f}（维度间结构一致性）")
    ax.legend(fontsize=8)
    fc.save_fig(fig, fc.FIG_NAMES[13], out_dir=out_dir)


def render_fig14(figdata=None, out_dir=None):
    """fig14 断链 OAV 证据：断链维超阈占比 vs 背景化合物分布（箱线+中位线）。"""
    d4 = fc.read_contract(_p(figdata, "D4_断链OAV证据.csv"))
    broken = d4[d4["类型"] == "断链维"]
    bg = d4[d4["类型"] == "背景化合物"]["超阈占比"].astype(float)
    bg_med = float(bg.median()) if len(bg) else float("nan")
    fig, ax = plt.subplots(figsize=(7.6, 4.6))
    ax.boxplot([bg.to_numpy()], positions=[0], widths=0.4, patch_artist=True,
               boxprops=dict(facecolor=fc.OKABE_ITO[2], alpha=0.6))
    xs = np.full(len(broken), 0.0) + np.random.default_rng(42).uniform(-0.13, 0.13, len(broken))
    broken_names = "、".join(str(x) for x in broken["对象"])
    ax.scatter(xs, broken["超阈占比"].astype(float), s=70, color=fc.OKABE_ITO[6],
               zorder=3, label=f"断链维（{broken_names}）")
    ax.axhline(bg_med, ls="--", lw=1.3, color=fc.OKABE_ITO[0],
               label=f"背景中位 {bg_med:.2f}（{len(bg)} 个阈值化合物）")
    ax.set_xticks([0])
    ax.set_xticklabels(["有官方阈值化合物背景（超阈占比 OAV>1）"])
    ax.set_ylabel("超阈占比")
    ax.set_title("断链维 OAV 证据：普遍超阈→阈值跨越，非特征识别失败")
    ax.legend(fontsize=8)
    fc.save_fig(fig, fc.FIG_NAMES[14], out_dir=out_dir)


def render_fig15(figdata=None, out_dir=None):
    """fig15 等级分布与 OAV_ref 敏感性：分锚型堆叠等级分布+D1 差异率/结构相关子图。"""
    d6 = fc.read_contract(_p(figdata, "D6_等级分布分锚.csv"))
    d1 = fc.read_contract(_p(figdata, "D1_OAVref敏感性.csv"))
    tiers = d6[d6["锚型"] != "总计"]
    grade_cols = [c for c in d6.columns if str(c).startswith("等级")]
    d1_dims = d1[~d1["维度"].astype(str).str.startswith("__")]
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.8),
                             gridspec_kw={"width_ratios": [1.15, 1]})
    ax = axes[0]
    bottom = np.zeros(len(tiers))
    for gi, col in enumerate(grade_cols):
        vals = tiers[col].astype(float).to_numpy()
        ax.bar(tiers["锚型"].astype(str), vals, bottom=bottom,
               color=fc.OKABE_ITO[gi % len(fc.OKABE_ITO)], label=str(col), width=0.55)
        bottom += vals
    for i, tot in enumerate(bottom):
        ax.text(i, tot, f"{int(tot)}", ha="center", va="bottom", fontsize=8)
    total_cells = int(bottom.sum())
    ax.set_ylabel(f"计数（{total_cells} 格）")
    ax.set_title(f"等级分布分锚型（七计数，总和 {total_cells}）")
    ax.legend(fontsize=7, ncol=4)
    ax = axes[1]
    dims = d1_dims["维度"].astype(str)
    rates = d1_dims["逐格等级差异率(10vs100)"].astype(float)
    ax.bar(dims, rates, color=fc.OKABE_ITO[1], width=0.55)
    mean_row = d1[d1["维度"] == "__均值__"]
    struct_row = d1[d1["维度"] == "__维度间结构相关__"]
    mean_v = float(mean_row["逐格等级差异率(10vs100)"].iloc[0]) if len(mean_row) else float("nan")
    struct_v = float(struct_row["ŝ排序Spearman"].iloc[0]) if len(struct_row) else float("nan")
    ax.axhline(mean_v, ls="--", lw=1.2, color=fc.OKABE_ITO[6],
               label=f"化学锚维均值 {mean_v:.3f}")
    ax.set_ylabel("逐格等级差异率（ref=10 vs 100，分母 250）")
    ax.set_title(f"OAV_ref 敏感性（ŝ 排序零逆序对·ref 10→100 严格保序；结构相关 {struct_v:.3f}）")
    ax.set_ylim(0, 1)
    ax.legend(fontsize=8)
    fig.suptitle("等级分布与 OAV_ref 敏感性", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fc.save_fig(fig, fc.FIG_NAMES[15], out_dir=out_dir)


def render_fig16(figdata=None, out_dir=None):
    """fig16 表面效度热图：5 风格×8 关键维中位等级热图。"""
    d5 = fc.read_contract(_p(figdata, "D5_表面效度热图.csv"))
    mat = d5.pivot(index="风格", columns="维度", values="中位等级")
    fig, ax = plt.subplots(figsize=(0.9 * mat.shape[1] + 2.2, 0.55 * mat.shape[0] + 2.0))
    im = ax.imshow(mat.to_numpy(float), cmap="YlOrRd", vmin=0, vmax=6, aspect="auto")
    ax.set_xticks(range(mat.shape[1]))
    ax.set_xticklabels(mat.columns, rotation=45, ha="right", fontsize=9)
    ax.set_yticks(range(mat.shape[0]))
    ax.set_yticklabels(mat.index, fontsize=9)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax.text(j, i, f"{int(mat.iloc[i, j])}", ha="center", va="center", fontsize=8)
    fig.colorbar(im, ax=ax, shrink=0.85, label="中位等级（0–6）")
    ax.set_title("风格表面效度：关键维中位等级")
    fc.save_fig(fig, fc.FIG_NAMES[16], out_dir=out_dir)


def verify_figures(out_dir=None) -> dict:
    """15 图清单收口断言：fig{0,1,3,4,6,7,8,10,11,12,13,14,15,16,17} × {pdf,png} 全在位且非空。

    缺任一 → FileNotFoundError（停机上报；G4 门前置）。
    """
    out = Path(out_dir) if out_dir else fc.FIG_DIR
    missing = []
    present = []
    for fig_id in FIG_IDS_ALL:
        name = fc.FIG_NAMES[fig_id]
        for ext in ("pdf", "png"):
            p = out / f"{name}.{ext}"
            if p.exists() and p.stat().st_size > 0:
                present.append(f"{name}.{ext}")
            else:
                missing.append(f"{name}.{ext}")
    if missing:
        raise FileNotFoundError(
            f"[figures_deepen] 15 图清单不全（缺 {len(missing)} 件）: {missing}")
    return {"present": present, "missing": missing}


def run() -> None:
    """入口：深化四图渲染+15 图收口复核。"""
    for fn in (render_fig13, render_fig14, render_fig15, render_fig16):
        fn()
    rep = verify_figures()
    print(f"[figures_deepen] fig13–16 完成；15 图收口：{len(rep['present'])} 件在位")


if __name__ == "__main__":
    run()
