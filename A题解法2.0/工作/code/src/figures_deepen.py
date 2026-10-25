# -*- coding: utf-8 -*-
"""问题 1 深化图渲染（q1_deepen 产出 → 论文\figures\fig13~fig17）。沿用 L10 视觉规范。"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import common as C

FIG = C.PIPE + r"\论文\figures"
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({
    "font.family": "Microsoft YaHei", "font.size": 8.5,
    "axes.unicode_minus": False, "figure.dpi": 300,
    "savefig.bbox": "tight", "savefig.dpi": 300,
})
C_BLUE, C_ORANGE, C_GREEN, C_SKY, C_VERM, C_PURPLE = "#0072B2", "#E69F00", "#009E73", "#56B4E9", "#D55E00", "#CC79A7"


def save(fig, name):
    fig.savefig(FIG + rf"\{name}.pdf")
    fig.savefig(FIG + rf"\{name}.png")
    plt.close(fig)
    print("  图已出:", name)


def fig13_v3():
    """图13 V3 结构对比：重建等级维度相关 vs 5.csv 官方（903 对）。"""
    d = pd.read_csv(C.FIGDATA + r"\D2_V3结构对比.csv", encoding="utf-8-sig")
    fig, ax = plt.subplots(figsize=(3.1, 3.0))
    ax.scatter(d["rho_official"], d["rho_rebuild"], s=5, alpha=0.35, color=C_BLUE, edgecolors="none")
    lim = [-0.75, 1.0]
    ax.plot(lim, lim, color="#999999", lw=0.8, ls="--", label="y = x")
    r = d["rho_official"].corr(d["rho_rebuild"], method="spearman")
    ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("官方感官相关矩阵（5.csv）元素 ρ")
    ax.set_ylabel("重建等级维度相关矩阵元素 ρ")
    ax.set_title(f"维度间相关结构对比（Spearman = {r:.3f}）")
    ax.legend(loc="upper left", fontsize=7.5, frameon=False)
    ax.set_aspect("equal")
    save(fig, "fig13_V3结构对比")


def fig14_broken():
    """图14 断链维度 OAV 证据：3 个断链维超阈占比 vs 全数据集背景。"""
    d = pd.read_csv(C.FIGDATA + r"\D4_断链OAV证据.csv", encoding="utf-8-sig")
    bg_median = 6.8  # 全部官方阈值化合物 OAV>1 占比中位（q1_deepen 实测）
    fig, ax = plt.subplots(figsize=(3.1, 2.3))
    names = {"t2n": "t2n（纸板味）", "diacetyl": "双乙酰", "dms": "DMS"}
    dd = d.set_index("dim").loc[["t2n", "diacetyl", "dms"]]
    ax.barh(range(len(dd)), dd["pct_oav_gt1"], color=C_VERM, alpha=0.85, height=0.55)
    for i, (pct, med) in enumerate(zip(dd["pct_oav_gt1"], dd["median_oav"])):
        ax.text(pct + 1.5, i, f"{pct:.0f}%（OAV 中位 {med:.2f}）", va="center", fontsize=7.5)
    ax.axvline(bg_median, color=C_BLUE, ls="--", lw=1)
    ax.text(bg_median + 1, 2.42, f"全部阈值化合物背景中位 {bg_median}%", fontsize=7.2, color=C_BLUE)
    ax.set_yticks(range(len(dd))); ax.set_yticklabels([names[x] for x in dd.index])
    ax.invert_yaxis()
    ax.set_xlabel("OAV > 1（超香味阈值）的啤酒占比 %")
    ax.set_xlim(0, 100)
    ax.set_title("断链维度驱动化合物超阈占比：仅 t2n 普遍低于阈值")
    save(fig, "fig14_断链OAV证据")


def fig15_dist_sens():
    """图15 (a) 等级分布分锚型 (b) OAV_ref 敏感性逐维差异率。"""
    d6 = pd.read_csv(C.FIGDATA + r"\D6_等级分布分锚.csv", encoding="utf-8-sig")
    d1 = pd.read_csv(C.FIGDATA + r"\D1_OAVref敏感性.csv", encoding="utf-8-sig")
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 4.3), constrained_layout=True,
                             gridspec_kw={"width_ratios": [1, 1.5]})
    ax = axes[0]
    x = np.arange(7)
    w = 0.38
    pc = d6["chem_anchor"] / d6["chem_anchor"].sum() * 100
    ps = d6["stat_anchor"] / d6["stat_anchor"].sum() * 100
    ax.bar(x - w / 2, pc, w, color=C_BLUE, label="化学锚 25 维")
    ax.bar(x + w / 2, ps, w, color=C_ORANGE, label="统计锚 25 维")
    ax.set_xticks(x); ax.set_xlabel("等级"); ax.set_ylabel("占比 %")
    ax.set_title("(a) 等级分布（按锚类型）")
    ax.legend(fontsize=7, frameon=False)
    ax = axes[1]
    blend = d1["dim"].str.startswith(("A_malt", "F_malt", "A_hops", "F_hops", "A_esters", "F_esters"))
    d1s = d1.sort_values("diff_rate")
    colors = [C_PURPLE if b else C_GREEN for b in blend[d1s.index]]
    ax.barh(range(len(d1s)), d1s["diff_rate"] * 100, color=colors, height=0.7)
    ax.set_yticks(range(len(d1s)))
    ax.set_yticklabels(d1s["dim"], fontsize=8.0)  # 版式修复（组1 P2"图7(b) 维度名过小"）：6.0→8.0 并加高画幅防叠压
    ax.set_xlabel("OAV$_{ref}$ 10→100 等级变动比例 %")
    ax.set_title("(b) OAV$_{ref}$ 敏感性（紫=类 OAV blend 维）")
    ax.set_xlim(0, 112)
    save(fig, "fig15_等级分布与敏感性")


def fig16_surface():
    """图16 表面效度热图：5 风格 × 8 维中位等级。"""
    d = pd.read_csv(C.FIGDATA + r"\D5_表面效度热图.csv", index_col=0, encoding="utf-8-sig")
    col_cn = {"A_esters_fruity": "果香(A)", "F_esters_fruity": "果香(F)",
              "acetic": "醋酸", "lactic": "乳酸", "diacetyl": "双乙酰",
              "dms": "DMS", "t2n": "t2n†", "alcohol": "酒感"}
    row_cn = {"Tripel": "Tripel", "Kriek": "Kriek（樱桃）", "Lambic": "Lambic（老布鲁塞尔）",
              "Pils/Lager": "Pils/Lager", "Blond": "Blond"}
    fig, ax = plt.subplots(figsize=(4.6, 2.3))
    im = ax.imshow(d.values, cmap="YlGnBu", vmin=0, vmax=6, aspect="auto")
    ax.set_xticks(range(d.shape[1])); ax.set_xticklabels([col_cn[c] for c in d.columns], fontsize=7)
    ax.set_yticks(range(d.shape[0])); ax.set_yticklabels([row_cn[i] for i in d.index], fontsize=7.5)
    for i in range(d.shape[0]):
        for j in range(d.shape[1]):
            v = d.values[i, j]
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7.5,
                    color="white" if v >= 4 else "black")
    cb = fig.colorbar(im, ax=ax, ticks=range(7), fraction=0.035)
    cb.set_label("中位等级", fontsize=7.5)
    ax.set_title("重建等级的风格表面效度（Kriek 果香 6 / Lambic 醋酸 3 / Pils 酯类最低）")
    save(fig, "fig16_表面效度热图")


def fig17_interval():
    """图17 逐维区间信息量：中位宽度排序 + 预注册线。"""
    d = pd.read_csv(C.FIGDATA + r"\S2_区间信息量.csv", encoding="utf-8-sig").sort_values("median_width")
    fig, ax = plt.subplots(figsize=(6.1, 2.2))
    colors = [C_GREEN if w <= 2 else C_ORANGE for w in d["median_width"]]
    ax.bar(range(len(d)), d["median_width"], color=colors, width=0.8)
    ax.axhline(2.0, color=C_VERM, ls="--", lw=1.1)
    ax.text(len(d) - 1, 2.12, "预注册验收线 = 全维中位 = 2.0 级", ha="right", fontsize=7.5, color=C_VERM)
    ax.set_xticks(range(0, len(d), 5))
    ax.set_xlabel("感官维度（按区间宽度排序，50 维）")
    ax.set_ylabel("bootstrap 区间中位宽度（级）")
    ax.set_title(f"逐维区间信息量（绿色 = 中位宽度 ≤ 2 级，占 {int((d['median_width'] <= 2).sum())}/50 维）")
    save(fig, "fig17_区间信息量")


if __name__ == "__main__":
    fig13_v3()
    fig14_broken()
    fig15_dist_sens()
    fig16_surface()
    fig17_interval()
