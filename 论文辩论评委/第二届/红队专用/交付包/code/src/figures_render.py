# -*- coding: utf-8 -*-
"""L10 图渲染（数据图部分）：从 results\figures_data 与 results\ 产出到 论文\figures\。
规范：Okabe-Ito 语义配色、单栏 80mm/全栏 155mm、≥300dpi、中文雅黑、矢量 PDF+PNG 双出。"""
import os, sys, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(__file__))
import common as C

FIG = C.PIPE + r"\论文\figures"
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({
    "font.family": "Microsoft YaHei", "font.size": 8.5,
    "axes.unicode_minus": False, "figure.dpi": 300,
    "savefig.bbox": "tight", "savefig.dpi": 300,
})
# Okabe-Ito
C_BLUE, C_ORANGE, C_GREEN, C_SKY, C_VERM, C_PURPLE, C_YELLOW = "#0072B2", "#E69F00", "#009E73", "#56B4E9", "#D55E00", "#CC79A7", "#F0E442"
CAT_COLORS = {"log10浓度": C_BLUE, "原始浓度": C_ORANGE, "理化log10": C_SKY, "派生汇总": C_PURPLE, "标识符/风格标签": "#666666"}


def save(fig, name):
    fig.savefig(FIG + rf"\{name}.pdf")
    fig.savefig(FIG + rf"\{name}.png")
    plt.close(fig)
    print("  图已出:", name)


def fig_f1():
    """图1 量纲混布全景 + 检出限指纹：列 min 分布 + 分类计数。"""
    d = pd.read_csv(C.FIGDATA + r"\F1a_量纲全景.csv", encoding="utf-8-sig")
    rec = pd.read_csv(C.FIGDATA + r"\F1b_校准对账.csv", encoding="utf-8-sig")
    fig, axes = plt.subplots(1, 2, figsize=(6.1, 2.4))
    ax = axes[0]
    cnt = d["category"].value_counts()
    cnt = cnt.reindex([c for c in CAT_COLORS if c in cnt.index]).dropna().astype(int)
    ax.barh(range(len(cnt)), cnt.values, color=[CAT_COLORS[c] for c in cnt.index])
    ax.set_yticks(range(len(cnt))); ax.set_yticklabels(cnt.index)
    ax.invert_yaxis(); ax.set_xlabel("列数"); ax.set_title("(a) 231 特征列量纲分类")
    for i, v in enumerate(cnt.values):
        ax.text(v + 1, i, str(v), va="center", fontsize=8)
    ax = axes[1]
    lod = d["lod_fingerprint"].sum()
    bins = np.arange(-2.2, 3.2, 0.2)
    ax.hist(d["vmin"].clip(-2.2, 3.0), bins=bins, color=C_BLUE, alpha=0.8)
    ax.axvline(np.log10(0.015), color=C_VERM, ls="--", lw=1)
    ax.text(np.log10(0.015) + 0.05, ax.get_ylim()[1] * 0.9, f"检出限指纹\n$-1.824=\\log_{{10}}0.015$\n{lod} 列命中",
            fontsize=7.5, color=C_VERM, va="top")
    ax.set_xlabel("列最小值（对数浓度空间）"); ax.set_ylabel("列数"); ax.set_title("(b) 列最小值分布与检出限指纹")
    save(fig, "fig1_量纲全景与检出限指纹")


def fig_s1():
    """图4 层0 逐维 R² 对论文 Table S3 基线。"""
    d = pd.read_csv(C.FIGDATA + r"\S1_层0逐维性能对S3.csv", encoding="utf-8-sig").sort_values("enet_r2")
    fig, ax = plt.subplots(figsize=(6.1, 2.6))
    y = np.arange(len(d))
    ax.scatter(d["paper_GB"], y, s=6, color="#999999", label="论文 GB 基线 (Table S3)", zorder=2)
    ax.scatter(d["enet_r2"], y, s=8, color=C_BLUE, label="本文 ENet（CV）", zorder=3)
    ax.scatter(d["pls_r2"], y, s=8, color=C_ORANGE, marker="^", label="本文 PLS（CV）", zorder=3, alpha=0.8)
    n_win = int((d["enet_r2"] > d["paper_GB"]).sum())
    ax.set_xlabel("逐维 $R^2$（50 维排序）"); ax.set_ylabel("感官维度（排序）")
    ax.legend(loc="lower right", fontsize=7.5, frameon=False)
    ax.set_title(f"层0 重建逐维性能 vs 原始论文基线（ENet 反超 {n_win}/50 维）")
    ax.axvline(0, color="k", lw=0.6)
    save(fig, "fig4_层0性能对S3基线")


def fig_s4_f5():
    """图10 质量门覆盖 + 图11 四件套（NN 比 vs KS 基准）。"""
    cov = json.load(open(C.RESULTS + r"\问题3_质量门覆盖.json", encoding="utf-8"))
    rows = pd.DataFrame(cov).T.sort_values("n", ascending=False)
    e = pd.read_csv(C.RESULTS + r"\问题3_四件套评估.csv", index_col=0, encoding="utf-8-sig")
    e = e.loc[[s for s in rows.index if s in e.index]]
    fig, axes = plt.subplots(1, 2, figsize=(6.1, 2.7))
    ax = axes[0]
    colors = [C_GREEN if p else C_VERM for p in rows["passed"]]
    ax.scatter(rows["n"], rows["nn_ratio"], c=colors, s=22, zorder=3)
    ax.axhspan(0.45, 2.0, color=C_GREEN, alpha=0.10)
    ax.axhline(0.45, color=C_GREEN, ls="--", lw=0.8); ax.axhline(2.0, color=C_GREEN, ls="--", lw=0.8)
    # 版式修复（P1-9/P2-4 图部分，2026-10-24）：抽稀 log 刻度 + 风格名错位标注，消除与刻度/彼此的重叠；
    # 只动版式，不动任何数据与标注文字。
    ann_off = {"Tripel": (-12, 8), "Kriek": (-15, 10), "Lambic": (5, -14), "Pils/Lager": (8, 4)}
    for st in C.MUST_PASS_STYLES:
        if st in rows.index:
            r = rows.loc[st]
            dx, dy = ann_off.get(st, (3, 4))
            ax.annotate(st, (r["n"], r["nn_ratio"]), fontsize=7, xytext=(dx, dy), textcoords="offset points")
    ax.set_xscale("log"); ax.set_xlabel("风格样本量 $n_g$（log）"); ax.set_ylabel("NN 判别比")
    ax.set_xticks([3, 10, 30]); ax.set_xticklabels(["3", "10", "30"]); ax.minorticks_off()
    ax.set_xlim(2.4, 45)
    ax.set_title(f"(a) 质量门覆盖：{int(rows['passed'].sum())}/{len(rows)} 风格过门")
    ax = axes[1]
    ax.scatter(e["ks_real2real_median"], e["ks_median"], c=C_BLUE, s=22, zorder=3)
    lim = [0, max(e["ks_real2real_median"].max(), e["ks_median"].max()) * 1.1]
    ax.plot(lim, lim, "k--", lw=0.8)
    ax.set_xlabel("真实对真实基准（对半分裂 KS 中位）"); ax.set_ylabel("生成 vs 真实（KS 中位）")
    ax.set_title("(b) 聚合 KS 全部低于基准线（边际保形）")
    save(fig, "fig10_质量门与四件套")


def fig_f6():
    """图12 迁移前后缺陷 OAV 对照（严格口径主图，双对数）。"""
    d = pd.read_csv(C.RESULTS + r"\问题3_缺陷约束严格口径.csv", encoding="utf-8-sig")
    fig, ax = plt.subplots(figsize=(3.35, 2.8))
    mk = {"DMS": "o", "diacetyl": "s", "X4VG": "^", "t2n": "D"}
    for comp, g in d.groupby("compound"):
        ax.scatter(g["src_oav"], g["moved_oav"], marker=mk.get(comp, "o"), s=18, label=comp, alpha=0.8)
    lim = [1e-3, max(d["src_oav"].max(), d["moved_oav"].max()) * 2]
    ax.plot(lim, lim, "k--", lw=0.8)
    ax.fill_between(lim, [1e-3, 1e-3], lim, color=C_GREEN, alpha=0.06)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("源配方 OAV（Pils/Lager）"); ax.set_ylabel("迁移配方 OAV（严格口径）")
    ax.legend(fontsize=7, frameon=False, loc="upper left")
    ax.set_title("缺陷不恶化：44/44 达标（线下=不恶化区）")
    save(fig, "fig12_迁移缺陷OAV对照")


def main():
    print("[渲染] 数据图……")
    fig_f1(); fig_s1(); fig_s4_f5(); fig_f6()
    print("[完成] 输出目录:", FIG)


if __name__ == "__main__":
    main()
