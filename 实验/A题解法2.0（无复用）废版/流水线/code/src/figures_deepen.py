# -*- coding: utf-8 -*-
"""figures_deepen.py — 深化图五张（fig13–fig17）。

fig13 V3 结构对比散点（D2，y=x 参考线 + Spearman 标注）
fig14 断链 OAV 证据（D4 三维超阈占比条形 + 背景中位参考线）
fig15 等级分布分锚型（D6）+ OAV_ref 敏感性逐维差异率（D1，紫=类 OAV blend 维）
fig16 表面效度热图（D5：5 风格 × 8 维注记）
fig17 逐维区间信息量（S2：验收线 2.0 级，绿色=达标维）

数据源：results\\figures_data 契约 CSV（S2/D1/D2/D4/D5/D6/F4，列名照契约 §3）；
fig14 背景中位取自 问题1_验证族.json 的 D4_断链证据（缺席时回退 D4 行中位并注明）。

用法：python src/figures_deepen.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
import common  # noqa: E402
from figures_render import (DEFAULT_OUT, OKABE, read_csv_s, resolve_col,  # noqa: E402
                            save_dual, setup_style)


def _load_v1json(results: Path) -> dict:
    p = Path(results) / "问题1_验证族.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def fig13(figdata: Path, out_dir: Path) -> list[Path]:
    """fig13 V3 结构对比散点：rho_rebuild vs rho_official，y=x 线 + Spearman/n 标注。"""
    d2 = read_csv_s(figdata / "D2_V3结构对比.csv")
    a = resolve_col(d2, ["rho_rebuild"], "D2 重建")
    b = resolve_col(d2, ["rho_official"], "D2 官方")
    x = d2[a].to_numpy(dtype=float)
    y = d2[b].to_numpy(dtype=float)
    rho, _ = spearmanr(x, y)

    fig, ax = plt.subplots(figsize=(3.6, 3.5), constrained_layout=True)
    lo = float(np.nanmin([x.min(), y.min()])) - 0.05
    hi = float(np.nanmax([x.max(), y.max()])) + 0.05
    ax.plot([lo, hi], [lo, hi], color="#888888", lw=0.8, ls="--", label="y = x")
    ax.scatter(x, y, s=7, color=OKABE["蓝"], alpha=0.55, edgecolors="none")
    ax.annotate(
        f"Spearman ρ = {rho:.3f}\nn 对 = {len(d2)}",
        xy=(0.03, 0.97), xycoords="axes fraction", va="top", fontsize=7.5,
    )
    ax.set_xlabel("重建等级维度间相关 ρ（本文）")
    ax.set_ylabel("官方 5.csv 维度间相关")
    ax.set_title("V3 结构对比：重建 vs 官方（上三角对）", fontsize=8.5)
    ax.legend(loc="lower right", fontsize=7)
    return save_dual(fig, out_dir, "fig13_V3结构对比散点")


def fig14(figdata: Path, out_dir: Path, results: Path | None = None) -> list[Path]:
    """fig14 断链三维超阈占比条形 + 全部阈值化合物背景中位参考线。"""
    d4 = read_csv_s(figdata / "D4_断链OAV证据.csv")
    c_dim = resolve_col(d4, ["dim"], "D4 维度")
    c_pct = resolve_col(d4, ["pct_oav_gt1"], "D4 超阈占比")
    per_dim = d4.groupby(c_dim, sort=False)[c_pct].mean()

    bg = None
    v1 = _load_v1json(results) if results else {}
    d4e = v1.get("D4_断链证据", {}) if isinstance(v1, dict) else {}
    for key in ("背景_全部阈值化合物_pct_oav_gt1_中位", "背景中位", "background_median"):
        if key in d4e:
            bg = float(d4e[key])
            break
    bg_src = "验证族 D4_断链证据"
    if bg is None:  # 回退：D4 行中位（报告中注明回退口径）
        bg = float(d4[c_pct].median())
        bg_src = "D4 行中位（回退）"

    fig, ax = plt.subplots(figsize=(3.8, 3.0), constrained_layout=True)
    ax.bar(range(len(per_dim)), per_dim.values, color=OKABE["朱红"], width=0.55)
    ax.axhline(bg, color=OKABE["蓝"], ls="--", lw=1.0)
    ax.annotate(f"全部阈值化合物背景中位 = {bg:.3f}（{bg_src}）",
                xy=(0.02, bg), xycoords=("axes fraction", "data"),
                xytext=(0, 3), textcoords="offset points", fontsize=6.8, color=OKABE["蓝"])
    ax.set_xticks(range(len(per_dim)))
    ax.set_xticklabels(per_dim.index, fontsize=7.5)
    ax.set_ylabel("OAV>1 样本占比")
    ax.set_ylim(0, max(0.5, float(per_dim.max()) * 1.25, bg * 1.25))
    ax.set_title("断链三维普遍亚阈（阈值跨越≠特征识别）", fontsize=8.5)
    return save_dual(fig, out_dir, "fig14_断链OAV证据")


def fig15(figdata: Path, out_dir: Path) -> list[Path]:
    """fig15 双面板：D6 等级分布分锚 + D1 OAV_ref 敏感性逐维差异率（紫=类 OAV blend 维）。"""
    d6 = read_csv_s(figdata / "D6_等级分布分锚.csv")
    d1 = read_csv_s(figdata / "D1_OAVref敏感性.csv")
    c_lv = resolve_col(d6, ["level", "等级"], "D6 等级")
    c_ch = resolve_col(d6, ["chem_anchor"], "D6 化学锚")
    c_sa = resolve_col(d6, ["stat_anchor"], "D6 统计锚")
    c_dim = resolve_col(d1, ["dim"], "D1 维度")
    c_dr = resolve_col(d1, ["diff_rate"], "D1 差异率")

    blend = set()
    f4p = figdata / "F4_锚定分级表.csv"
    if f4p.exists():
        f4 = read_csv_s(f4p)
        k_dim = resolve_col(f4, ["dim"], "F4 维度")
        k_kind = resolve_col(f4, ["kind"], "F4 锚型")
        blend = set(f4.loc[f4[k_kind].astype(str).str.contains("OAV|类", case=False), k_dim])

    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.9), constrained_layout=True)
    ax = axes[0]
    x = d6[c_lv].to_numpy(dtype=float)
    ax.bar(x - 0.2, d6[c_ch], width=0.4, color=OKABE["蓝"], label="化学锚维")
    ax.bar(x + 0.2, d6[c_sa], width=0.4, color=OKABE["橙"], label="统计锚维")
    ax.set_xticks(x)
    ax.set_xticklabels([str(int(v)) for v in x])
    ax.set_xlabel("等级（0–6）")
    ax.set_ylabel("维-样本计数")
    ax.set_title("(a) 等级分布分锚型", fontsize=8.5)
    ax.legend(fontsize=7)

    ax = axes[1]
    dims = d1[c_dim].astype(str)
    colors = [OKABE["粉"] if d in blend else OKABE["蓝"] for d in dims]
    ax.bar(range(len(d1)), d1[c_dr], color=colors, width=0.75)
    mean_dr = float(pd.to_numeric(d1[c_dr], errors="coerce").mean())
    ax.axhline(mean_dr, color="#666666", ls=":", lw=0.8)
    ax.annotate(f"均值 {mean_dr:.3f}", xy=(0.99, mean_dr), xycoords=("axes fraction", "data"),
                xytext=(0, 3), textcoords="offset points", ha="right", fontsize=6.8, color="#666666")
    ax.set_xlabel("化学锚维（50）")
    ax.set_ylabel("等级差异率（ref=10 vs 100）")
    ax.set_title("(b) OAV_ref 敏感性逐维差异率", fontsize=8.5)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=OKABE["粉"], label="类 OAV blend 维"),
                       Patch(color=OKABE["蓝"], label="语义直锚维")],
              fontsize=6.5, loc="upper right")
    ax.set_xticks([])
    return save_dual(fig, out_dir, "fig15_等级分布与OAVref敏感性")


def fig16(figdata: Path, out_dir: Path) -> list[Path]:
    """fig16 表面效度热图（D5：5 风格 × 8 维，注记中位等级）。"""
    d5 = read_csv_s(figdata / "D5_表面效度热图.csv")
    style_col = d5.columns[0]
    dims = [c for c in d5.columns if c != style_col]
    mat = d5[dims].to_numpy(dtype=float)

    fig, ax = plt.subplots(figsize=(4.6, 2.8), constrained_layout=True)
    im = ax.imshow(mat, cmap="RdYlBu_r", vmin=0, vmax=6, aspect="auto")
    ax.set_xticks(range(len(dims)))
    ax.set_xticklabels(dims, rotation=45, ha="right", fontsize=7)
    ax.set_yticks(range(len(d5)))
    ax.set_yticklabels(d5[style_col], fontsize=7)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = mat[i, j]
            ax.annotate(f"{v:.2f}" if np.isfinite(v) else "—", xy=(j, i),
                        ha="center", va="center", fontsize=6.5,
                        color="white" if (v > 4.5 or v < 1.2) else "black")
    cb = fig.colorbar(im, ax=ax, shrink=0.9)
    cb.set_label("关键维中位等级（0–6）", fontsize=7)
    ax.set_title("风格表面效度：命名风格在惯例维度上更突出", fontsize=8.5)
    return save_dual(fig, out_dir, "fig16_表面效度热图")


def fig17(figdata: Path, out_dir: Path) -> list[Path]:
    """fig17 逐维区间信息量（S2）：验收线 2.0 级，绿色=达标维。"""
    s2 = read_csv_s(figdata / "S2_区间信息量.csv")
    c_dim = resolve_col(s2, ["dim"], "S2 维度")
    c_w = resolve_col(s2, ["median_width"], "S2 中位宽")
    c_p = resolve_col(s2, ["p_le2"], "S2 p_le2")
    w = s2[c_w].to_numpy(dtype=float)
    ok = w <= 2.0
    share = float(ok.mean())

    fig, ax = plt.subplots(figsize=(6.1, 2.7), constrained_layout=True)
    xs = np.arange(len(s2))
    ax.bar(xs[ok], w[ok], color=OKABE["绿"], width=0.75, label=f"达标（≤2.0 级，{ok.sum()} 维）")
    ax.bar(xs[~ok], w[~ok], color=OKABE["橙"], width=0.75, label=f"超线（{(~ok).sum()} 维）")
    ax.axhline(2.0, color=OKABE["朱红"], ls="--", lw=1.0)
    ax.annotate("验收线 2.0 级（预注册）", xy=(0.99, 2.0), xycoords=("axes fraction", "data"),
                xytext=(0, 3), textcoords="offset points", ha="right", fontsize=6.8,
                color=OKABE["朱红"])
    ax.set_xlabel("感官维（50）")
    ax.set_ylabel("bootstrap 区间中位宽（级）")
    ax.set_title(f"逐维区间信息量：中位宽 ≤2 级的维占比 {ok.sum()}/{len(s2)}"
                 f"（p_le2 均值 {pd.to_numeric(s2[c_p]).mean():.2f}）", fontsize=8.5)
    ax.legend(fontsize=7)
    ax.set_xticks([])
    return save_dual(fig, out_dir, "fig17_逐维区间信息量")


def main(figdata_dir=None, results_dir=None, out_dir=None) -> list[Path]:
    setup_style()
    figdata = Path(figdata_dir) if figdata_dir else common.FIGDATA
    results = Path(results_dir) if results_dir else common.RESULTS
    out = Path(out_dir) if out_dir else DEFAULT_OUT
    paths: list[Path] = []
    print("[figures_deepen] fig13 V3结构对比散点 ...")
    paths += fig13(figdata, out)
    print("[figures_deepen] fig14 断链OAV证据 ...")
    paths += fig14(figdata, out, results)
    print("[figures_deepen] fig15 等级分布与OAVref敏感性 ...")
    paths += fig15(figdata, out)
    print("[figures_deepen] fig16 表面效度热图 ...")
    paths += fig16(figdata, out)
    print("[figures_deepen] fig17 逐维区间信息量 ...")
    paths += fig17(figdata, out)
    print(f"[figures_deepen] 完成 {len(paths)} 个文件 → {out}")
    return paths


if __name__ == "__main__":
    main()
