# -*- coding: utf-8 -*-
"""figures_flow.py —— 机制示意图组（MOD-07 §三：fig0 技术路线 / fig3 三锚定路线 / fig8 生成与迁移）。

纯示意、无数据依赖（不读 figures_data）；matplotlib patches 手绘（MOD-07 §九 授权）。
"""
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

import figures_common as fc


def _box(ax, x, y, w, h, text, color, fontsize=8.5, text_color="black"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012",
                                fc=color, ec="#333333", lw=0.8, alpha=0.92))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fontsize, color=text_color, linespacing=1.25)
    return (x, y, w, h)


def _arrow(ax, p1, p2, style="-|>", color="#444444", lw=1.1, ls="-"):
    ax.add_patch(FancyArrowPatch((p1[0] + p1[2], p1[1] + p1[3] / 2),
                                 (p2[0], p2[1] + p2[3] / 2),
                                 arrowstyle=style, mutation_scale=11,
                                 color=color, lw=lw, linestyle=ls,
                                 shrinkA=1, shrinkB=1))


def render_fig0(out_dir=None):
    """fig0 技术路线泳道：白名单→考据六件→Q1 三锚定三层交付→Q2 网络三法→Q3 生成迁移→校验门→论文。"""
    fig, ax = plt.subplots(figsize=(15.5, 9.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    lanes = [
        ("阶段0 · 输入", 8.3, fc.OKABE_ITO[7]),
        ("阶段1 · 数据考据", 6.55, fc.OKABE_ITO[3]),
        ("阶段2 · 三问主线", 4.05, fc.OKABE_ITO[2]),
        ("阶段3/4 · 图表与校验门", 1.3, fc.OKABE_ITO[1]),
    ]
    for name, y, color in lanes:
        ax.add_patch(FancyBboxPatch((0.15, y - 0.28), 1.55, 1.35,
                                    boxstyle="round,pad=0.02", fc="#f2f2f2",
                                    ec=color, lw=1.6))
        ax.text(0.92, y + 0.4, name, ha="center", va="center",
                fontsize=9, rotation=90, color=color)
    a = _box(ax, 2.1, 8.25, 2.5, 1.0, "输入白名单（§1.1）\n附件 9 件 · zenodo · 映射初版", fc.OKABE_ITO[7])
    b = _box(ax, 5.3, 8.25, 2.6, 1.0, "规格 §1.5 内联常量\n文献阈值表 · OAV_ref=10", fc.OKABE_ITO[7])
    c = _box(ax, 2.1, 6.5, 5.8, 1.0,
             "考据六件：量纲字典 234 列 · 命名映射终版 231 · 桥接表 94 · NaN 报告 · 文献阈值表 · OAV_ref 表",
             fc.OKABE_ITO[3])
    q1 = _box(ax, 1.95, 4.0, 2.1, 1.9,
              "问题 1\n三锚定标定\n层0 重建×三候选\n统计锚/化学锚/附录维\n三层交付（卡片版主交付）",
              fc.OKABE_ITO[2])
    q2 = _box(ax, 4.35, 4.0, 2.1, 1.9,
              "问题 2\n共表达网络\nLeiden CPM 共识\n三法重要性 Borda\nTop-3+回簇展开",
              fc.OKABE_ITO[2])
    q3 = _box(ax, 6.75, 4.0, 2.1, 1.9,
              "问题 3\n风格条件 copula 生成\n质量门 22 风格\n缺陷约束迁移\n生成画像",
              fc.OKABE_ITO[2])
    f = _box(ax, 2.1, 1.25, 2.9, 1.0, "figures_data 17 契约件\n15 图（300dpi 双出）", fc.OKABE_ITO[1])
    m7 = _box(ax, 5.4, 1.25, 1.5, 1.0, "m7 数字底表\n（每数字带出处）", fc.OKABE_ITO[1])
    gate = _box(ax, 7.15, 1.25, 2.2, 1.0,
                "校验门 P04/P06/P06b/P11\n全 PASS 方进论文", fc.OKABE_ITO[6], text_color="white")
    paper = _box(ax, 2.1, 0.0, 7.25, 0.75, "论文 v4（官方六章节；一切数字引自 results 落盘）",
                 fc.OKABE_ITO[0], text_color="white")
    _arrow(ax, a, c)
    _arrow(ax, b, c)
    _arrow(ax, c, q1)
    _arrow(ax, c, q2)
    _arrow(ax, c, q3)
    _arrow(ax, q1, q2)
    _arrow(ax, q2, q3)
    _arrow(ax, q1, f)
    _arrow(ax, q2, f)
    _arrow(ax, q3, f)
    _arrow(ax, f, m7)
    _arrow(ax, m7, gate)
    _arrow(ax, gate, paper)
    ax.text(5.0, 9.75, "全局技术路线：三问×三阶段×关键产物（泳道式）",
            ha="center", fontsize=13)
    fc.save_fig(fig, fc.FIG_NAMES[0], out_dir=out_dir)


def render_fig3(out_dir=None):
    """fig3 三锚定标定路线：统计锚/化学锚/附录维三路汇入融合与 bootstrap。"""
    fig, ax = plt.subplots(figsize=(13.5, 8.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    z = _box(ax, 0.2, 8.4, 4.2, 0.9, "4.csv 感官 z 值（250×50，无序数真值）", fc.OKABE_ITO[7])
    s1 = _box(ax, 0.2, 6.3, 2.9, 1.5,
              "统计锚（层 1，全维兜底）\nz_atom 24-bin 峰中心\n0 膨胀+Beta 混合 MLE\nμ=−σ·z_atom 约束",
              fc.OKABE_ITO[2])
    s2 = _box(ax, 3.5, 6.3, 3.1, 1.5,
              "化学锚（层 1'，绝对语义切点）\n语义直锚 12 维+blend 30 维类OAV\nζ 反解（|β1|≥0.384 预检）\n断链/失效→统计锚回退并披露",
              fc.OKABE_ITO[3])
    s3 = _box(ax, 6.9, 6.3, 2.9, 1.5,
              "附录维（A/F_acetaldehyde）\nŝ=clip(1+5·log10(OAV)\n/log10(OAV_ref),0,6)\n非抽样区间·降置信标注",
              fc.OKABE_ITO[4])
    layer0 = _box(ax, 0.2, 4.7, 9.6, 0.9,
                  "层 0 化学重建轨：StandardScaler→{PLS, Ridge, ENet} 三候选 RepeatedKFold(10×5) 择优 → z_hat（重建 z 预测）",
                  fc.OKABE_ITO[7])
    fuse = _box(ax, 3.1, 3.0, 3.6, 1.1,
                "层 2 融合：化学锚=分段线性 g（结点 (ζ_l, l−0.5)）\n统计锚=ŝ 直接等级化；等级=round(ŝ)",
                fc.OKABE_ITO[1])
    boot = _box(ax, 3.1, 1.5, 3.6, 1.0,
                "bootstrap B=1000（seed_of(11)）\n全链条重算→[2.5%,97.5%] 分位取整",
                fc.OKABE_ITO[5])
    out = _box(ax, 2.6, 0.1, 4.6, 0.8,
               "三层交付：卡片版 xlsx（251 sheet）+机读 CSV+区间 CSV", fc.OKABE_ITO[0],
               text_color="white")
    _arrow(ax, z, s1)
    _arrow(ax, z, s2)
    _arrow(ax, z, s3)
    _arrow(ax, layer0, fuse)
    _arrow(ax, s1, fuse)
    _arrow(ax, s2, fuse)
    _arrow(ax, s3, fuse)
    _arrow(ax, fuse, boot)
    _arrow(ax, boot, out)
    ax.text(5.0, 9.75, "三锚定标定路线：三路汇入融合与 bootstrap", ha="center", fontsize=13)
    fc.save_fig(fig, fc.FIG_NAMES[3], out_dir=out_dir)


def render_fig8(out_dir=None):
    """fig8 生成与迁移机制：copula 公式链+迁移约束筛选/投影精修阶梯。"""
    fig, ax = plt.subplots(figsize=(15.0, 8.8))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.text(5.0, 9.7, "生成与迁移机制：风格条件 Gaussian copula 公式链 + 迁移约束阶梯",
            ha="center", fontsize=13)
    # 左半：公式链
    ax.text(2.6, 9.0, "生成链（风格条件 copula）", ha="center", fontsize=11,
            color=fc.OKABE_ITO[5])
    chain = [
        "风格组观测\n（秩 r；Σ 上标^为估计量记号）",
        "正态得分\nu=(r−0.5)/n → Φ^-1(u)",
        "收缩相关\nΣ_λ=(1−λ)Σ+λ·diag+εI\nλ 按 n 分档",
        "Cholesky 采样\nz=L·ε，rng=seed_of(31,风格序)",
        "Φ→均匀分\nclip[0.5/n, 1−0.5/n]",
        "经验分位反变换\n（经验边际精确保形）",
        "支撑保障\n列裁剪至观测值域\n拒绝重采（NN 比>3×LOO 中位）",
    ]
    y = 7.9
    boxes = []
    for i, t in enumerate(chain):
        color = fc.OKABE_ITO[i % len(fc.OKABE_ITO)]
        if i == 0:
            color = fc.OKABE_ITO[7]
        b = _box(ax, 0.6, y, 4.0, 0.92, t, color, fontsize=8)
        boxes.append(b)
        if i:
            ax.add_patch(FancyArrowPatch((2.6, boxes[i - 1][1]),
                                         (2.6, y + 0.92),
                                         arrowstyle="-|>", mutation_scale=11,
                                         color="#444444", lw=1.1))
        y -= 1.12
    # 右半：迁移阶梯
    ax.text(7.35, 9.0, "迁移约束阶梯（Pils/Lager 11 款 → Tripel）", ha="center",
            fontsize=11, color=fc.OKABE_ITO[6])
    ladder = [
        ("目标风格采样 1000（rng=seed_of(32,款序)）", fc.OKABE_ITO[2]),
        ("主口径约束筛选：OAV^迁移≤OAV^源\n（DMS/diacetyl/4VG 官方 + t2n 文献 0.05）\n+ 感官级 stale_hops 预测等级≤源", fc.OKABE_ITO[3]),
        ("可行集非空 → 取距源最近（IQR 尺度等权欧氏）\n（预期 4 款直接命中）", fc.OKABE_ITO[1]),
        ("可行集空 → 追加采样至 10×1000", fc.OKABE_ITO[4]),
        ("投影精修：4 化合物浓度列钉至源 OAV 等值\n派生列按 R24 统一重算 + stale_hops 复检\n（预期 7 款；化合物级 44/44 为后处理约束满足）", fc.OKABE_ITO[6]),
        ("敏感口径 ≤max(源, 目标风格 P95) 并列呈现", fc.OKABE_ITO[5]),
    ]
    y = 7.9
    prev = None
    for t, color in ladder:
        b = _box(ax, 5.15, y, 4.5, 1.02, t, color, fontsize=8)
        if prev is not None:
            ax.add_patch(FancyArrowPatch((7.4, prev), (7.4, y + 1.02),
                                         arrowstyle="-|>", mutation_scale=11,
                                         color="#444444", lw=1.1))
        prev = y
        y -= 1.22
    fc.save_fig(fig, fc.FIG_NAMES[8], out_dir=out_dir)


def run() -> None:
    """入口：三张示意图渲染+打印。"""
    for fig_id, fn in [(0, render_fig0), (3, render_fig3), (8, render_fig8)]:
        fn()
        print(f"[figures_flow] {fc.FIG_NAMES[fig_id]} 完成")


if __name__ == "__main__":
    run()
