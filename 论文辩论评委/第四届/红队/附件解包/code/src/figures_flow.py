# -*- coding: utf-8 -*-
"""三张自绘流程图（图0 全局总纲 / 图3 三锚定标定路线 / 图8 生成机制）。"""
import os, sys
from pathlib import Path as _Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

FIG = str(_Path(__file__).resolve().parents[3] / "基线" / "论文" / "figures")  # __file__ 相对推导
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.family": "Microsoft YaHei", "font.size": 8, "figure.dpi": 300,
                     "savefig.bbox": "tight", "savefig.dpi": 300})
BLUE, ORANGE, GREEN, VERM, SKY, GREY = "#0072B2", "#E69F00", "#009E73", "#D55E00", "#56B4E9", "#666666"


def box(ax, x, y, w, h, text, fc, ec=None, fs=8, tc="black", style="round,pad=0.02", lw=1.0):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style,
                                fc=fc, ec=ec or fc, lw=lw, mutation_scale=1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc)


def arrow(ax, x1, y1, x2, y2, color=GREY, lw=1.2, style="-|>", ls="-"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style,
                                 mutation_scale=10, color=color, lw=lw, linestyle=ls))


def fig0():
    fig, ax = plt.subplots(figsize=(6.1, 2.9))
    ax.set_xlim(0, 10); ax.set_ylim(0, 5); ax.axis("off")
    box(ax, 0.2, 3.4, 2.6, 1.2, "数据核查与口径校准\n8 处澄清·量纲字典\n映射 231/231·Spearman 实锤", SKY, fs=7.5)
    box(ax, 3.6, 3.7, 2.7, 0.9, "问题 1\n三锚定标定+双轨重建", BLUE, tc="white")
    box(ax, 3.6, 2.4, 2.7, 0.9, "问题 2\n图去共线+三法重要性", ORANGE)
    box(ax, 3.6, 1.1, 2.7, 0.9, "问题 3\ncopula 约束生成迁移", VERM, tc="white")
    box(ax, 7.2, 3.7, 2.6, 0.9, "交付：250×50 三列组\nV3=0.805", GREEN, fs=7.5)
    box(ax, 7.2, 2.4, 2.6, 0.9, "交付：Top-3+Jaccard\n两版消融", GREEN, fs=7.5)
    box(ax, 7.2, 1.1, 2.6, 0.9, "交付：22 风格生成\n迁移 44/44 达标", GREEN, fs=7.5)
    for y in (4.15, 2.85, 1.55):
        arrow(ax, 2.8, 4.0, 3.6, y, color=GREY)
        arrow(ax, 6.3, y, 7.2, y, color=GREY)
    ax.set_title("全文技术路线：一条数据考据主线贯穿三问", fontsize=9)
    fig.savefig(FIG + r"\fig0_全局技术路线图.pdf"); fig.savefig(FIG + r"\fig0_全局技术路线图.png")
    plt.close(fig)


def fig3():
    fig, ax = plt.subplots(figsize=(6.1, 3.4))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")
    # 输入列
    box(ax, 0.1, 4.6, 1.9, 1.0, "1.csv\n231 维化合物", SKY, fs=7.5)
    box(ax, 0.1, 3.2, 1.9, 1.0, "4.csv\n50 维 z 观测", SKY, fs=7.5)
    box(ax, 0.1, 1.8, 1.9, 1.0, "3.xlsx 协议\n52 维·0–6 语义", SKY, fs=7.5)
    # 主干五层
    ys = [5.0, 4.0, 3.0, 2.0, 1.0]
    labels = ["层0 重建：ENet/PLS/Ridge（CV 择优）", "层1 统计锚：0 膨胀 Beta·边界反解",
              "层1' 化学锚：OAV 切点（三档口径）", "层2 融合等级化 + bootstrap 区间",
              "层3 验证族：κ·翻转率·5/6.csv·效度"]
    cols = [ORANGE, BLUE, VERM, ORANGE, GREEN]
    for y, t, c in zip(ys, labels, cols):
        box(ax, 2.6, y - 0.42, 4.1, 0.84, t, c, tc="white", fs=7.5)
    # 输出
    box(ax, 7.4, 2.6, 2.4, 1.6, "交付 250×50\n等级+ŝ+区间\n(附录 +2 维)", GREEN, fs=8)
    # 三锚侧标
    box(ax, 2.6, 5.6, 4.1, 0.34, "语义锚：0=不存在 · 6=主导", GREY, fs=6.5, tc="white")
    # 箭头
    for y0, y1 in [(4.6, 5.0), (3.2, 4.42), (1.8, 3.42)]:
        arrow(ax, 2.0, y0, 2.6, y1)
    for i in range(4):
        arrow(ax, 4.65, ys[i] - 0.42, 4.65, ys[i + 1] + 0.42)
    arrow(ax, 6.7, 2.0, 7.4, 3.0)
    arrow(ax, 4.65, 5.6, 4.65, 5.42, color=GREY, ls=":")
    ax.text(4.65, 0.35, "关键数字：ENet CV R²=0.167（23/50 维反超论文基线）· 结构相关 V3=0.805 · 区间中位宽度 2.0",
            ha="center", fontsize=6.8, color=GREY)
    ax.set_title("三锚定标定与双轨重建（问题 1）", fontsize=9)
    fig.savefig(FIG + r"\fig3_三锚定标定路线图.pdf"); fig.savefig(FIG + r"\fig3_三锚定标定路线图.png")
    plt.close(fig)


def fig8():
    fig, ax = plt.subplots(figsize=(6.1, 3.0))
    ax.set_xlim(0, 10); ax.set_ylim(0, 5.4); ax.axis("off")
    top = [("风格样本\n(n=3~31)", SKY), ("秩→正态得分", ORANGE), ("收缩相关\nλ=0.5/0.7/0.85", ORANGE),
           ("copula 采样\n+clip+拒绝重采", ORANGE)]
    for i, (t, c) in enumerate(top):
        box(ax, 0.2 + i * 1.75, 3.9, 1.6, 1.0, t, c, fs=7, tc="white" if c != SKY else "black")
        if i:
            arrow(ax, 0.2 + i * 1.75 - 0.15, 4.4, 0.2 + i * 1.75, 4.4)
    mid = [("质量门\nNN∈[0.45,2.0]\nKS+化学有效", GREEN), ("双口径缺陷约束\n严格 OAV≤源\n(投影精修兜底)", VERM),
           ("迁移：采样 1000\n→最近选择", ORANGE)]
    for i, (t, c) in enumerate(mid):
        box(ax, 1.2 + i * 2.0, 2.0, 1.85, 1.2, t, c, fs=7, tc="white")
    for i in range(2):
        arrow(ax, 1.2 + i * 2.0 + 1.87, 2.6, 1.2 + (i + 1) * 2.0 - 0.02, 2.6)
    arrow(ax, 6.9, 3.9, 2.3, 3.2)
    box(ax, 7.3, 2.0, 2.5, 1.2, "画像：经 Q1 层0\n→三锚标定\n(预测区间)", BLUE, tc="white", fs=7)
    arrow(ax, 7.07, 2.6, 7.28, 2.6)
    box(ax, 1.2, 0.35, 8.6, 1.0, "结果：22/22 风格过质量门（点名 4 风格全过）· 缺陷约束 44/44 达标\nMMD 置换 p≥0.29 · KS 优于真实对真实基准",
        GREEN, fs=7.2)
    ax.set_title("风格条件约束生成与迁移机制（问题 3）", fontsize=9)
    fig.savefig(FIG + r"\fig8_生成机制示意图.pdf"); fig.savefig(FIG + r"\fig8_生成机制示意图.png")
    plt.close(fig)


if __name__ == "__main__":
    fig0(); fig3(); fig8()
    print("三张流程图已出 →", FIG)
