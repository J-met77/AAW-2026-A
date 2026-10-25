# -*- coding: utf-8 -*-
"""figures_flow.py — 流程示意图三张（fig0 全局技术路线 / fig3 三锚定标定路线 /
fig8 生成与迁移机制）。纯 matplotlib 矢量绘制（FancyBboxPatch+FancyArrowPatch），
禁止外部画图工具；方法内容照规格 §三/§四/§五，不含任何结果数字。

用法：python src/figures_flow.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
from figures_render import DEFAULT_OUT, OKABE, save_dual, setup_style  # noqa: E402


def _box(ax, x, y, w, h, text, fc="#EDF3FA", ec=None, fs=7.0, lw=0.9, weight="normal"):
    ec = ec or OKABE["蓝"]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6",
                                fc=fc, ec=ec, lw=lw, mutation_scale=1.0))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight=weight, linespacing=1.25)
    return (x + w / 2, y, x + w / 2, y + h)  # cx, bottom, cx, top


def _arrow(ax, p_from, p_to, color="#555555", lw=1.0, rad=0.0, ls="-", arrowstyle="-|>"):
    ax.add_patch(FancyArrowPatch(
        p_from, p_to, arrowstyle=arrowstyle, mutation_scale=9, color=color, lw=lw,
        linestyle=ls, connectionstyle=f"arc3,rad={rad}", shrinkA=1.5, shrinkB=1.5))


def _canvas(figsize):
    fig, ax = plt.subplots(figsize=figsize, constrained_layout=True)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_axis_off()
    return fig, ax


def fig0(out_dir: Path) -> list[Path]:
    """fig0 全局技术路线：输入白名单 → 阶段1 数据考据 → 三问 → 图表汇总 → 校验门 → 论文。"""
    fig, ax = _canvas((6.1, 5.6))
    # 输入白名单
    _, b, _, t = _box(ax, 18, 90, 64, 9,
                      "输入白名单：附件 8 件（1/4/5/6/7csv+3.xlsx 协议+8.xlsx 阈值/GBM）\n"
                      "zenodo 补充材料（S1 origin·S3 基线） + 命名映射初版 + 内联常量", fs=7)
    _arrow(ax, (50, b), (50, 84.5))
    # 阶段1
    _, b, _, t = _box(ax, 18, 74, 64, 10,
                      "阶段 1 数据考据：量纲字典 234 列 · 命名映射终版 231 条 · 感官标签桥接 94 条\n"
                      "7csv NaN 报告 · 文献阈值表 · OAV_ref 锚点表（检出限删失/组内中位数插补）", fs=7)
    _arrow(ax, (50, b), (50, 68.5))
    # 三问
    y3, h3 = 52, 16
    _, b1, _, _ = _box(ax, 2, y3, 30, h3,
                       "Q1 感官评分重建\n层0 化学重建（ENet 主）\n层1 化学锚+统计锚\n层2 融合+bootstrap 区间\n层3 三层交付（卡片/机读/区间）", fs=6.3)
    _, b2, _, _ = _box(ax, 35, y3, 30, h3,
                       "Q2 关键因素识别\n2.csv 共表达网络\n去共线 + Leiden CPM 共识\n三法重要性（ENet/GBM/置换）\nBorda Top-3 + 稳定性", fs=6.3)
    _, b3, _, _ = _box(ax, 68, y3, 30, h3,
                       "Q3 风格条件生成与迁移\nGaussian copula（收缩 Σ）\n质量门（NN/化学/KS）\n缺陷约束 OAV 迁移\n四件套评估 + 画像", fs=6.3)
    _arrow(ax, (50, b), (17, y3 + h3), rad=0.0)
    _arrow(ax, (50, b), (50, y3 + h3))
    _arrow(ax, (50, b), (83, y3 + h3))
    # 图表汇总
    _, b, _, t = _box(ax, 18, 40, 64, 8,
                      "figures_data 契约 CSV → 15 张图渲染（Okabe-Ito/300dpi/PDF+PNG）\n+ m7 验证族汇总 V1_validation.json", fs=7)
    for cx in (17, 50, 83):
        _arrow(ax, (cx, y3), (50 if cx == 50 else (30 if cx == 17 else 70), 48.5))
    _arrow(ax, (50, b), (50, 34.5))
    # 校验门
    _, b, _, t = _box(ax, 18, 24, 64, 10,
                      "P 校验门（p_first_round）：P04 数据红线（代码级）· P06 机读/区间层\n"
                      "P06b 卡片版 251 sheet 逐格 · P11 论文数字对账（全过方可进论文阶段）", fs=7,
                      ec=OKABE["朱红"], fc="#FBF0EA")
    _arrow(ax, (50, b), (50, 18.5))
    _, b, _, t = _box(ax, 24, 8, 52, 10,
                      "论文 v4（官方六章节 · 15 图全入文 · 样卡截图）\n→ 提交包（PDF + 附件 zip 含卡片版 xlsx + 检查单）", fs=7,
                      ec=OKABE["绿"], fc="#EDF7F2")
    ax.set_title("全局技术路线（固定种子全程确定性；Q2 含断点续跑）", fontsize=8.5)
    return save_dual(fig, out_dir, "fig0_全局技术路线")


def fig3(out_dir: Path) -> list[Path]:
    """fig3 三锚定标定路线：层0 → 化学锚（语义/类OAV + 分级 + 切点）/ 统计锚 → 双轨 → 层2 融合 → 层3。"""
    fig, ax = _canvas((6.3, 5.8))
    _, b, _, _ = _box(ax, 30, 91, 40, 7.5,
                      "层 0 化学重建轨：StandardScaler → 候选模型 CV 择优\n（PLS/Ridge/MultiTaskElasticNet）→ 全数据重训 z_hat", fs=6.5)
    # 化学锚
    _, b1, _, _ = _box(ax, 2, 66, 44, 14,
                       "化学锚（绝对语义切点）\n"
                       "语义直锚 12 维：官方阈值/文献阈值一对一\n"
                       "blend 维 30 维：类 OAV（origin 成员，max 聚合）\n"
                       "切点 o_ℓ=OAV_ref^((ℓ-1)/5)，z→lnOAV 回归反解 ζ_ℓ", fs=6.3)
    _, b1b, _, _ = _box(ax, 2, 52, 44, 9.5,
                        "锚定分级：ρ≥0.30 一级 / 0.10–0.29 二级\nρ<0.10 或负 = 断链 → 统计锚兜底 + D4 证据披露", fs=6.3,
                        ec=OKABE["朱红"], fc="#FBF0EA")
    _arrow(ax, (40, b), (24, 80.5))
    _arrow(ax, (24, 66), (24, 62))
    # 统计锚
    _, b2, _, _ = _box(ax, 54, 66, 44, 14,
                       "统计锚（全 50 维兜底）\n"
                       "z_atom：左半区 24-bin 直方图峰中心（0 级簇落点）\n"
                       "0 膨胀软原子（σ=0.35）+ Beta 正部混合 MLE\n"
                       "约束 μ=−σ·z_atom；L-BFGS-B 多起点（0.5/1/2）", fs=6.3)
    _, b2b, _, _ = _box(ax, 54, 52, 44, 9.5,
                        "连续分 ŝ=clip(μ+σz, 0, 6)\n退化回退：MLE 中位等级>4.5 → 边界反解 σ（S5 变体）", fs=6.3,
                        ec=OKABE["朱红"], fc="#FBF0EA")
    _arrow(ax, (60, b), (76, 80.5))
    _arrow(ax, (76, 66), (76, 62))
    _arrow(ax, (24, 52), (24, 47.5))
    _arrow(ax, (76, 52), (76, 47.5))
    # 双轨
    _, bd, _, _ = _box(ax, 30, 39, 40, 8,
                       "双轨对照（D3）：直通轨（7csv 三段桥）vs 重建轨\n共享样本一致性检查——非独立验证，如实定位", fs=6.3,
                        ec=OKABE["粉"], fc="#F8EFF5")
    _arrow(ax, (24, 47.5), (40, 47.0), rad=0.0)
    _arrow(ax, (76, 47.5), (60, 47.0))
    # 层2
    _, b3, _, _ = _box(ax, 18, 24, 64, 10.5,
                       "层 2 融合与区间：化学锚维=分段线性 g（结点 (ζ_ℓ, ℓ-0.5)）· 统计锚维=ŝ 等级化\n"
                       "等级=round(ŝ)；bootstrap B=1000（行重采样，切点/锚全重算）→ [2.5%, 97.5%] 区间", fs=6.5)
    _arrow(ax, (50, 39), (50, 35.0))
    # 层3
    _, b4, _, _ = _box(ax, 18, 8, 64, 11,
                       "层 3 验证族（构造性估计 · 序可比可识别性）\n"
                       "V1 加权 κ · V2/V2b/V2c 翻转与跳级 · V1b 锚定 ρ CI · V3 结构相关 vs 5.csv\n"
                       "V5 风格表面效度 · V6 区间信息量（预注册：中位宽 ≤2 级）· D1–D6 深化", fs=6.5,
                       ec=OKABE["绿"], fc="#EDF7F2")
    _arrow(ax, (50, 24), (50, 19.5))
    ax.set_title("三锚定标定路线（化学锚 + 统计锚 + 双轨对照）", fontsize=8.5)
    return save_dual(fig, out_dir, "fig3_三锚定标定路线")


def fig8(out_dir: Path) -> list[Path]:
    """fig8 生成与迁移机制：copula 生成链 → 质量门 → 采样式迁移 → 画像。"""
    fig, ax = _canvas((6.3, 5.8))
    # 生成链
    _, b, _, _ = _box(ax, 2, 86, 60, 12,
                      "风格条件 Gaussian copula 生成（实证选型，禁 GAN/Diffusion）\n"
                      "秩 → 正态得分 → 收缩相关 Σ_λ=(1-λ)Σ_hat+λ·diag(Σ_hat)+εI → Cholesky 采样\n"
                      "→ Φ → clip[0.5/n, 1-0.5/n] → 经验分位反变换（经验边际精确保形）\n"
                      "λ 分档：n≥15→0.5 · 10–14→0.7 · <10→0.85", fs=6.3)
    _, bs, _, _ = _box(ax, 68, 86, 30, 12,
                       "支撑保障\n逐列裁剪至风格观测值域\n拒绝重采样（NN 比>3×\n真实 LOO 中位，10 次上限）\n派生汇总列线性重建", fs=6.3,
                       ec=OKABE["粉"], fc="#F8EFF5")
    _arrow(ax, (62, 92), (68, 92), arrowstyle="-", lw=0.8)
    # 质量门
    _, b2, _, _ = _box(ax, 12, 68, 76, 12,
                       "质量门（预注册，决定风格覆盖）：NN 判别比中位 ∈[0.45, 2.0]\n"
                       "+ 化学有效性 100% + 逐列 KS(p≥0.05) 占比 ≥80%；点名 4 风格必须过门\n"
                       "真判别证据 = 相关结构保真（生成谱 vs 真实谱元素级 Spearman，对列独立/均值噪声基线）", fs=6.3,
                       ec=OKABE["朱红"], fc="#FBF0EA")
    _arrow(ax, (32, 86), (32, 80.5))
    _arrow(ax, (83, 86), (72, 80.5), rad=-0.15)
    # 迁移
    _, b3, _, _ = _box(ax, 12, 46, 76, 16,
                       "采样式跨风格迁移（Pils/Lager 11 款逐款 → Tripel）\n"
                       "目标风格采样 1000 → 缺陷约束筛选：OAV^迁移 ≤ OAV^源\n"
                       "（4 化合物级：DMS/diacetyl/4VG 官方阈值 + t2n 文献阈值；1 感官级：stale_hops 预测等级 ≤ 源）\n"
                       "可行集取距源最近（IQR 尺度等权欧氏）→ 可行集空：追加 10×1000 → 投影精修钉至源水平", fs=6.3)
    _arrow(ax, (50, 68), (50, 62.5))
    # 画像 + 评估
    _, b4, _, _ = _box(ax, 2, 26, 46, 14,
                       "生成画像：生成谱 → Q1 层 0 重建 → 三锚标定\n→ 等级 + bootstrap 区间\n（继承 Q1 全部不确定性，定位相对画像）", fs=6.3)
    _, b5, _, _ = _box(ax, 52, 26, 46, 14,
                       "四件套评估：NN 判别比（主）+ 化学有效性（主）\n+ MMD 置换 p（辅）+ 聚合 KS（辅）\n"
                       "“对拟合样本评估、无留出集”内禀限制披露", fs=6.3,
                       ec=OKABE["绿"], fc="#EDF7F2")
    _arrow(ax, (35, 46), (25, 40.5))
    _arrow(ax, (65, 46), (75, 40.5))
    _, b6, _, _ = _box(ax, 12, 8, 76, 11,
                       "交付：迁移结果 11 款 · 缺陷约束严格口径 44 行 · 生成画像 · 质量门覆盖\n"
                       "四件套评估 · 相关结构保真对照 · 基线对照 · t2n 阈值敏感性 · 迁移谱", fs=6.5,
                       ec=OKABE["蓝"], fc="#EDF3FA")
    _arrow(ax, (25, 26), (35, 19.5))
    _arrow(ax, (75, 26), (65, 19.5))
    ax.set_title("生成与迁移机制（约束满足性质与泛化性质如实区分披露）", fontsize=8.5)
    return save_dual(fig, out_dir, "fig8_生成与迁移机制")


def main(out_dir=None) -> list[Path]:
    setup_style()
    out = Path(out_dir) if out_dir else DEFAULT_OUT
    paths: list[Path] = []
    print("[figures_flow] fig0 全局技术路线 ...")
    paths += fig0(out)
    print("[figures_flow] fig3 三锚定标定路线 ...")
    paths += fig3(out)
    print("[figures_flow] fig8 生成与迁移机制 ...")
    paths += fig8(out)
    print(f"[figures_flow] 完成 {len(paths)} 个文件 → {out}")
    return paths


if __name__ == "__main__":
    main()
