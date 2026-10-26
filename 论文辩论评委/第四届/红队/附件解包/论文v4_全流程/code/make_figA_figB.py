# -*- coding: utf-8 -*-
"""
论文 v4 新制图 A/B（R4 表格转图，C3 期间 L10 产出）。
  图 A  figA_灵敏度森林图  —— 替代表 tab:sens，落位 §5.2（大纲 §3.1 图15）
  图 B  figB_结构保真散点 —— 替代表 tab:fidel，落位 §4.5.2（大纲 §3.1 图13）
数据全部来自落盘件（只读：工作\\results），
图内每个数字在渲染前与《材料包/数字底表.md》逐数断言核对，不一致即抛错停工。
图 B 数据源为 工作\\results\\问题3_相关结构保真对照.csv（v2，9 列 × 8 风格，
由 论文v4_全流程\\code\\make_fidelity_table.py 确定性再生；旧 v1 存档于 基线\\results）。
视觉规范（rcParams/字体/配色/dpi）与 工作\\code\\src\\figures_deepen.py（fig13–17）完全一致。

复跑命令（在仓库根目录 A题解法2.0 下）：
  python "论文v4_全流程\\code\\make_figA_figB.py"
产出：
  论文v4_全流程\\figures\\figA_灵敏度森林图.pdf / .png
  论文v4_全流程\\figures\\figB_结构保真散点.pdf / .png
  论文v4_全流程\\figures_data\\A_灵敏度全景.csv
  论文v4_全流程\\figures_data\\B_结构保真散点.csv
"""
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 仓库根 A题解法2.0
RES = os.path.join(ROOT, "工作", "results")
FIGDATA = os.path.join(RES, "figures_data")
OUT = os.path.join(ROOT, "论文v4_全流程", "figures")
CDATA = os.path.join(ROOT, "论文v4_全流程", "figures_data")
os.makedirs(OUT, exist_ok=True)
os.makedirs(CDATA, exist_ok=True)

# ---- 视觉规范：自 figures_deepen.py 原样抄录（fig13–17 同一套） ----
plt.rcParams.update({
    "font.family": "Microsoft YaHei", "font.size": 8.5,
    "axes.unicode_minus": False, "figure.dpi": 300,
    "savefig.bbox": "tight", "savefig.dpi": 300,
})
C_BLUE, C_ORANGE, C_GREEN, C_SKY, C_VERM, C_PURPLE = (
    "#0072B2", "#E69F00", "#009E73", "#56B4E9", "#D55E00", "#CC79A7")


def fmt3(v):
    """0.172->'0.172'，0.15->'0.15'（显示与底表写法一致）。"""
    return f"{v:.3f}".rstrip("0").rstrip(".")


def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".pdf"))
    fig.savefig(os.path.join(OUT, name + ".png"))
    plt.close(fig)
    print("  图已出:", name + ".pdf / .png")


def check(cond, msg):
    if not cond:
        raise AssertionError("数字自检未过，停工：" + msg)
    print("  自检通过:", msg)


# =====================================================================
# 数据读取（只读落盘件）
# =====================================================================
print("[1/4] 读取落盘件并逐数自检（对《数字底表.md》）")

q2 = json.load(open(os.path.join(RES, "问题2_汇总.json"), encoding="utf-8"))
q1 = json.load(open(os.path.join(RES, "问题1_验证族.json"), encoding="utf-8"))
gate = json.load(open(os.path.join(RES, "问题3_质量门覆盖.json"), encoding="utf-8"))
subg = json.load(open(os.path.join(RES, "问题2_化合物子图敏感性_汇总.json"), encoding="utf-8"))
d1 = pd.read_csv(os.path.join(FIGDATA, "D1_OAVref敏感性.csv"), encoding="utf-8-sig")
f3 = pd.read_csv(os.path.join(FIGDATA, "F3_Jaccard.csv"), encoding="utf-8-sig")
f2n = pd.read_csv(os.path.join(FIGDATA, "F2_网络节点.csv"), encoding="utf-8-sig")
f2e = pd.read_csv(os.path.join(FIGDATA, "F2_网络边.csv"), encoding="utf-8-sig")
t2n = pd.read_csv(os.path.join(RES, "问题3_t2n阈值敏感性.csv"), encoding="utf-8-sig")
fidel = pd.read_csv(os.path.join(RES, "问题3_相关结构保真对照.csv"), encoding="utf-8-sig")

# ---- (a) τ 三档：底表 Q2-10/11/12 ----
tau = {k: (v["edges"], v["n_comm"]) for k, v in q2["tau_stats"].items()}
check(tau == {"0.3": (3476, 35), "0.4": (1571, 46), "0.5": (628, 34)},
      "tau_stats 三档 边/社区 = 3476/35, 1571/46, 628/34（Q2-10/11/12）")

# ---- (b) OAV_ref 10→100：底表 Q1-12~17（问题1_验证族.json D1 键）----
d1j = q1["D1_OAVref敏感性"]
rho_struct = d1j["化学锚维维度间结构相关_10vs100"]      # Q1-14
sp_med = d1j["排序保持_10vs100_逐维Spearman中位"]        # Q1-15
sp_min = d1j["排序保持_10vs100_逐维Spearman最小"]        # Q1-16
worst = d1j["排序保持_最差维"]                           # Q1-17
check(round(rho_struct, 3) == 0.782, "化学锚维维度间结构相关 10vs100 = 0.782（Q1-14）")
check(round(sp_med, 3) == 0.919, "逐维 Spearman 中位 = 0.919（Q1-15）")
check(round(sp_min, 3) == 0.109 and worst == "coriander", "逐维 Spearman 最小 = 0.109，最差维 coriander（Q1-16/17）")
# 与 D1_OAVref敏感性.csv 逐维列交叉核对（中位/最小应与 json 一致）
sp_col = d1["spearman_s10_s100"].dropna()
check(abs(sp_col.median() - sp_med) < 1e-9, "D1 CSV spearman_s10_s100 中位与 json 一致（0.919）")
check(abs(sp_col.min() - sp_min) < 1e-12 and
      d1.loc[d1["spearman_s10_s100"].idxmin(), "dim"] == worst,
      "D1 CSV spearman_s10_s100 最小=0.109 且对应 coriander（Q1-16/17）")

# ---- (c) λ 缺省分档：底表 Q3-01/04/05（问题3_质量门覆盖.json 派生计数）----
check(len(gate) == 22 and all(v["passed"] for v in gate.values()),
      "质量门 22 风格全部过门 = 22/22（Q3-01）")
check(all(v["lam_used"] == v["lam_default"] and v["retries"] == 0 and not v["lam_tuned"]
          for v in gate.values()),
      "λ 缺省=实用（lam_used=lam_default）、重试 0、未调档（Q3-05）")
lam_tiers = {0.5: 0, 0.7: 0, 0.85: 0}
for v in gate.values():
    lam_tiers[v["lam_default"]] += 1
check(lam_tiers == {0.5: 4, 0.7: 9, 0.85: 9},
      "λ 分档风格数 0.5→4 / 0.7→9 / 0.85→9（按 json lam_default 计数〔派生〕）")

# ---- (d) Jaccard 去共线前后：底表 Q2-20/21（汇总 json，F3_Jaccard.csv 同值）----
jp, jpost = q2["jaccard_pre"], q2["jaccard_post"]
pairs = ["EN~MDI", "EN~PERM", "MDI~PERM"]
check([round(jp[p], 3) for p in pairs] == [0.172, 0.15, 0.688],
      "jaccard_pre = 0.172 / 0.15 / 0.688（Q2-20）")
check([round(jpost[p], 3) for p in pairs] == [0.238, 0.238, 0.682],
      "jaccard_post = 0.238 / 0.238 / 0.682（Q2-21）")
f3r = f3.set_index("version")
check(all(abs(round(f3r.loc["去共线前", p], 3) - round(jp[p], 3)) < 1e-9 and
          abs(round(f3r.loc["去共线后", p], 3) - round(jpost[p], 3)) < 1e-9 for p in pairs),
      "F3_Jaccard.csv 与汇总 json 双源一致（Q2-20/21）")

# ---- (e) t2n 阈值三档：底表 §3.5（问题3_t2n阈值敏感性.csv）----
th = sorted(float(x) for x in t2n["threshold"])
check(th == [0.035, 0.05, 0.1] and all(bool(x) for x in t2n["strict_ok_all"]),
      "t2n 阈值三档 0.035/0.05/0.1 全部 strict_ok=True（底表 §3.5）")
N_CONSTRAINT = 44   # 严格口径约束项 44/44 = 11 款 × 4 化合物（底表 §3.5，Q3 交付）

# ---- (f) 节点口径：底表 Q2-08/09/10/14 与 Q2-27~33 ----
n_full = len(f2n)                        # Q2-14 231（F2_网络节点.csv 行数〔派生〕）
e_full = q2["tau_stats"]["0.4"]["edges"]  # Q2-10 1571
c_full = q2["n_communities"]             # Q2-08 46
r_full = q2["n_reps"]                    # Q2-09 119
check((n_full, e_full, c_full, r_full) == (231, 1571, 46, 119),
      "全口径 节点/边/社区/代表 = 231/1571/46/119（Q2-08/09/10/14；边数与 F2_网络边.csv 行数双源核对）")
check(len(f2e) == 1571, "F2_网络边.csv 数据行 1571（1572 行含表头，Q2-10 双源）")
check((subg["nodes"], subg["edges"], subg["n_comm"], subg["n_reps"]) == (217, 1484, 45, 113),
      "纯化合物子图 节点/边/社区/代表 = 217/1484/45/113（Q2-27~30）")
check(subg["top1_change"] == 37 and subg["dims_with_nonmol_top1"] == 27,
      "Top-1 更替 37 维、其中口径必然 27 维（Q2-31/32；排序敏感 10=37−27〔Q2-33 派生〕）")

# ---- 图 B：底表 §3.3（工作results/问题3_相关结构保真对照.csv v2，make_fidelity_table.py 再生）----
EXPECT_B = {   # (n, copula, indep, meannoise, real_halfsplit)
    "Blond":        (31, 0.523,  0.004, -0.003, 0.365),
    "Tripel":       (28, 0.523, -0.002, -0.009, 0.291),
    "Strong ale":   (18, 0.413,  0.001, -0.001, 0.180),
    "Hoppy":        (17, 0.474,  0.007,  0.008, 0.234),
    "Stout/Porter": (13, 0.275, -0.002, -0.004, 0.195),
    "Amber":        (12, 0.300,  0.003,  0.006, 0.141),
    "Brown":        (12, 0.230,  0.001, -0.004, 0.125),
    "Wheat":        (12, 0.239, -0.004,  0.003, 0.133),
}
check(len(fidel) == 8 and set(fidel["style"]) == set(EXPECT_B), "结构保真对照 8 风格齐（底表 §3.3 v2）")
for _, row in fidel.iterrows():
    n, cop, ind, mn, hs = EXPECT_B[row["style"]]
    check(int(row["n"]) == n and round(row["copula"], 3) == cop and
          round(row["indep"], 3) == ind and round(row["meannoise"], 3) == mn and
          round(row["real_halfsplit"], 3) == hs,
          f"  {row['style']}: n={n}, copula={cop}, indep={ind}, meannoise={mn}, halfsplit={hs}（底表 §3.3 v2 逐格）")
check((fidel["real_self"] == 1.0).all(), "real_self 全 1.0（自比恒等参照，底表 §3.3 v2，图内不绘、契约备注）")
check(all(c > h for c, h in zip(fidel["copula"], fidel["real_halfsplit"])),
      "8/8 风格 copula > 各自 real_halfsplit（底表 §3.3 v2 优越性断言）")
band_lo = round(min(fidel["indep"].min(), fidel["meannoise"].min()), 3)
band_hi = round(max(fidel["indep"].max(), fidel["meannoise"].max()), 3)
check((band_lo, band_hi) == (-0.009, 0.008), "基线参照带 = indep/meannoise 全值域 [-0.009, 0.008]（底表 §3.3 v2 两基线范围）")
check((round(fidel["real_halfsplit"].min(), 3), round(fidel["real_halfsplit"].max(), 3)) == (0.125, 0.365),
      "对半分裂参照区间 = [0.125, 0.365]（底表 §3.3 v2）")

# =====================================================================
# 契约件（图内每个数字逐行：面板/参数/取值/落盘出处文件）
# =====================================================================
print("[2/4] 写数据契约件")
SRC_TAU = "工作\\results\\问题2_汇总.json（tau_stats）"
SRC_D1J = "工作\\results\\问题1_验证族.json（D1_OAVref敏感性 键）"
SRC_D1C = "工作\\results\\figures_data\\D1_OAVref敏感性.csv（spearman_s10_s100 列〔派生〕交叉核）"
SRC_GATE = "工作\\results\\问题3_质量门覆盖.json（lam_default/passed〔派生计数〕）"
SRC_JAC = "工作\\results\\问题2_汇总.json（jaccard_pre/post）；工作\\results\\figures_data\\F3_Jaccard.csv 同值"
SRC_T2N = "工作\\results\\问题3_t2n阈值敏感性.csv（strict_ok_all 列）"
SRC_SUB = "工作\\results\\问题2_化合物子图敏感性_汇总.json"
SRC_FULL = "工作\\results\\问题2_汇总.json（n_communities/n_reps/tau_stats[0.4].edges）+ figures_data\\F2_网络节点.csv 行数〔派生〕"
SRC_FIDEL = "工作\\results\\问题3_相关结构保真对照.csv（v2，由 论文v4_全流程\\code\\make_fidelity_table.py 再生）"

rowsA = [
    ("(a)", "τ=0.3 社区数", "35", SRC_TAU),
    ("(a)", "τ=0.3 边数", "3476", SRC_TAU),
    ("(a)", "τ=0.4 社区数（主值）", "46", SRC_TAU),
    ("(a)", "τ=0.4 边数", "1571", SRC_TAU),
    ("(a)", "τ=0.5 社区数", "34", SRC_TAU),
    ("(a)", "τ=0.5 边数", "628", SRC_TAU),
    ("(b)", "OAV_ref 10→100 化学锚维维度间结构相关", "0.782（0.7824496008530608）", SRC_D1J + "；" + SRC_D1C),
    ("(b)", "OAV_ref 10→100 逐维 Spearman 中位（排序保持）", "0.919（0.9187781045619801）", SRC_D1J + "；" + SRC_D1C),
    ("(b)", "OAV_ref 10→100 逐维 Spearman 最小（最差维 coriander）", "0.109（0.10932607756185053）", SRC_D1J + "；" + SRC_D1C),
    ("(c)", "λ=0.5 档风格数（全过门 4/4）", "4〔派生计数〕", SRC_GATE),
    ("(c)", "λ=0.7 档风格数（全过门 9/9）", "9〔派生计数〕", SRC_GATE),
    ("(c)", "λ=0.85 档风格数（全过门 9/9）", "9〔派生计数〕", SRC_GATE),
    ("(c)", "过门合计（缺省=实用、重试 0、未调档）", "22/22", SRC_GATE),
    ("(d)", "EN~MDI Top-3 Jaccard 去共线前→后", "0.172→0.238", SRC_JAC),
    ("(d)", "EN~PERM Top-3 Jaccard 去共线前→后", "0.15→0.238", SRC_JAC),
    ("(d)", "MDI~PERM Top-3 Jaccard 去共线前→后", "0.688→0.682", SRC_JAC),
    ("(e)", "t2n 阈值 0.035 严格口径达标", "44/44（strict_ok_all=True）", SRC_T2N + "；44=11 款×4 化合物见数字底表 §3.5"),
    ("(e)", "t2n 阈值 0.05 严格口径达标", "44/44（strict_ok_all=True）", SRC_T2N),
    ("(e)", "t2n 阈值 0.1 严格口径达标", "44/44（strict_ok_all=True）", SRC_T2N),
    ("(f)", "节点数 全口径→纯化合物子图", "231→217", SRC_FULL + "；" + SRC_SUB + "（nodes）"),
    ("(f)", "边数 全口径→纯化合物子图", "1571→1484", SRC_FULL + "；" + SRC_SUB + "（edges；F2_网络边.csv 双源）"),
    ("(f)", "社区数 全口径→纯化合物子图", "46→45", SRC_FULL + "；" + SRC_SUB + "（n_comm）"),
    ("(f)", "代表数 全口径→纯化合物子图", "119→113", SRC_FULL + "；" + SRC_SUB + "（n_reps）"),
    ("(f)", "Top-1 更替维数 = 口径必然 + 排序敏感", "37 = 27 + 10（10=37−27〔派生〕）", SRC_SUB + "（top1_change / dims_with_nonmol_top1）"),
]
rowsB = [("全图", f"{r['style']}：样本量 n（x 轴标注）", str(int(r["n"])), SRC_FIDEL) for _, r in fidel.iterrows()]
rowsB += [("全图", f"{r['style']}：copula 生成谱保持值", f"{r['copula']:.3f}", SRC_FIDEL) for _, r in fidel.iterrows()]
rowsB += [("全图", f"{r['style']}：真实谱对半分裂参照（20 次中位）", f"{r['real_halfsplit']:.3f}", SRC_FIDEL) for _, r in fidel.iterrows()]
rowsB += [("全图", f"{r['style']}：列独立基线（λ=1）保持值", f"{r['indep']:.3f}", SRC_FIDEL) for _, r in fidel.iterrows()]
rowsB += [("全图", f"{r['style']}：均值噪声基线保持值", f"{r['meannoise']:.3f}", SRC_FIDEL) for _, r in fidel.iterrows()]
rowsB += [
    ("全图", "基线参照带下界（indep/meannoise 最小）", "-0.009", SRC_FIDEL + "（全值域〔派生〕）"),
    ("全图", "基线参照带上界（indep/meannoise 最大）", "0.008", SRC_FIDEL + "（全值域〔派生〕）"),
    ("全图", "对半分裂参照区间下/上界（8 风格 min/max）", "0.125 / 0.365", SRC_FIDEL + "（全值域〔派生〕）"),
    ("全图", "real_self 自比恒等参照（8 风格恒 1.0，图内不绘）", "1.0", SRC_FIDEL),
]
# 排序备注（不入 CSV 行）：图 B 风格按 copula 保持值降序排列（展示序，数值不改）
fidel_sorted = fidel.sort_values("copula", ascending=False).reset_index(drop=True)

for path, rows in [(os.path.join(CDATA, "A_灵敏度全景.csv"), rowsA),
                   (os.path.join(CDATA, "B_结构保真散点.csv"), rowsB)]:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["面板", "参数", "取值", "落盘出处文件"])
        w.writerows(rows)
    print("  契约件已出:", os.path.basename(path), f"（{len(rows)} 行）")

# =====================================================================
# 图 A：灵敏度全景（3×2 面板，替代表 tab:sens → 大纲 图15，§5.2 大图 0.95）
# =====================================================================
print("[3/4] 渲染图 A")
fig, axes = plt.subplots(3, 2, figsize=(6.9, 6.6), constrained_layout=True)
(ax_a, ax_b), (ax_c, ax_d), (ax_e, ax_f) = axes

# (a) τ 三档：社区数柱 + 边数标注（Q2-10/11/12）
taus = ["0.3", "0.4", "0.5"]
ncomm = [tau[t][1] for t in taus]
edges = [tau[t][0] for t in taus]
ax_a.bar(range(3), ncomm, width=0.55,
         color=[C_SKY, C_BLUE, C_SKY])
for i, (nc, e) in enumerate(zip(ncomm, edges)):
    ax_a.text(i, nc + 1.4, f"{nc}（边 {e}）", ha="center", fontsize=7.2)
ax_a.set_ylim(0, 57)
ax_a.set_xticks(range(3))
ax_a.set_xticklabels([f"τ={t}" for t in taus])
ax_a.set_ylabel("社区数")
ax_a.set_title("(a) 共表达网络阈值 τ（深色 = 主值 0.4）")

# (b) OAV_ref 10→100 两档三项指标（Q1-14/15/16/17）
items_b = ["维度间结构相关\n（化学锚维）", "逐维 Spearman 中位\n（排序保持）", "逐维 Spearman 最小\n（coriander）"]
vals_b = [rho_struct, sp_med, sp_min]
ax_b.barh(range(3), vals_b, height=0.55, color=[C_BLUE, C_GREEN, C_VERM])
for i, v in enumerate(vals_b):
    ax_b.text(v + 0.02, i, fmt3(v), va="center", fontsize=7.5)
ax_b.set_yticks(range(3))
ax_b.set_yticklabels(items_b, fontsize=6.8)
ax_b.invert_yaxis()
ax_b.set_xlim(0, 1.14)
ax_b.set_xlabel("OAV$_{ref}$ 10→100 保持度（0–1）")
ax_b.set_title("(b) OAV$_{ref}$ 两档敏感性")

# (c) λ 缺省分档过门（Q3-01/04/05）
tiers = ["0.5", "0.7", "0.85"]
counts = [lam_tiers[float(t)] for t in tiers]
ax_c.bar(range(3), counts, width=0.55, color=C_BLUE)
for i, c in enumerate(counts):
    ax_c.text(i, c + 0.35, f"{c}/{c} 过门", ha="center", fontsize=7.5)
ax_c.set_ylim(0, 14)
ax_c.set_xticks(range(3))
ax_c.set_xticklabels([f"λ={t}" for t in tiers])
ax_c.set_ylabel("风格数")
ax_c.set_title("(c) λ 缺省分档过门（合计 22/22）")

# (d) Jaccard 去共线前后三对（Q2-20/21）
x = np.arange(3)
w = 0.36
pre_v = [jp[p] for p in pairs]
post_v = [jpost[p] for p in pairs]
ax_d.bar(x - w / 2, pre_v, w, color=C_ORANGE, label="去共线前")
ax_d.bar(x + w / 2, post_v, w, color=C_BLUE, label="去共线后")
for i, (pv, qv) in enumerate(zip(pre_v, post_v)):
    ax_d.text(i - w / 2, pv + 0.015, fmt3(pv), ha="center", fontsize=6.8)
    ax_d.text(i + w / 2, qv + 0.015, fmt3(qv), ha="center", fontsize=6.8)
ax_d.set_xticks(x)
ax_d.set_xticklabels(pairs)
ax_d.set_ylim(0, 0.85)
ax_d.set_xlabel("方法对")
ax_d.set_ylabel("Top-3 Jaccard")
ax_d.set_title("(d) 方法间 Jaccard（去共线 前→后）")
ax_d.legend(loc="upper left", fontsize=6.8, frameon=False)

# (e) t2n 阈值三档：严格口径对阈值免疫（底表 §3.5）
ax_e.bar(range(3), [N_CONSTRAINT] * 3, width=0.5, color=C_GREEN)
for i in range(3):
    ax_e.text(i, N_CONSTRAINT + 1.0, "44/44", ha="center", fontsize=7.5)
ax_e.set_ylim(0, 52)
ax_e.set_xticks(range(3))
ax_e.set_xticklabels([fmt3(t) if "." in str(t) else str(t) for t in th])
ax_e.set_xlabel("t2n 阈值三档")
ax_e.set_ylabel("严格口径达标项数")
ax_e.set_title("(e) t2n 阈值敏感性（浓度比较对阈值免疫）")

# (f) 节点口径：全口径 vs 纯化合物子图 哑铃（log 刻度）（Q2-08/09/10/14、Q2-27~33）
mets = ["节点", "边", "社区", "代表"]
full_v = [n_full, e_full, c_full, r_full]
sub_v = [subg["nodes"], subg["edges"], subg["n_comm"], subg["n_reps"]]
yf = [3, 2, 1, 0]
for yi, fv, sv in zip(yf, full_v, sub_v):
    ax_f.plot([sv, fv], [yi, yi], color="#BBBBBB", lw=1.4, zorder=1)
ax_f.scatter(full_v, yf, marker="o", s=28, color=C_BLUE, zorder=3)
ax_f.scatter(sub_v, yf, marker="D", s=22, color=C_ORANGE, zorder=3)
for yi, fv, sv in zip(yf, full_v, sub_v):
    ax_f.text(fv * 1.16, yi, f"{fv}→{sv}", va="center", fontsize=7)
ax_f.set_xscale("log")
ax_f.set_xlim(30, 6000)
ax_f.set_xticks([50, 100, 200, 500, 1000, 2000, 5000])
ax_f.set_xticklabels(["50", "100", "200", "500", "1000", "2000", "5000"], fontsize=6.5)
ax_f.minorticks_off()
ax_f.set_yticks(yf)
ax_f.set_yticklabels(mets)
ax_f.set_ylim(-0.55, 4.35)   # 顶部留白给图例，避免压住"节点"行
ax_f.set_xlabel("计数（log 刻度）")
ax_f.set_title("(f) 节点口径敏感性（Top-1 更替 37 = 27 + 10）")
ax_f.legend(handles=[Line2D([0], [0], marker="o", ls="", color=C_BLUE, label="全口径（231 节点网络）"),
                     Line2D([0], [0], marker="D", ls="", color=C_ORANGE, label="纯化合物子图（217 节点）")],
            loc="upper left", fontsize=6.8, frameon=False)

fig.suptitle("关键参数敏感性全景（τ / OAV$_{ref}$ / λ / Jaccard / t2n / 节点口径）", fontsize=9.5)
save(fig, "figA_灵敏度森林图")

# =====================================================================
# 图 B：结构保真散点+带（替代表 tab:fidel → 大纲 图13，§4.5.2 中图 0.75）
# =====================================================================
print("[4/4] 渲染图 B")
fig, ax = plt.subplots(figsize=(5.2, 3.0))
xb = np.arange(len(fidel_sorted))

ax.axhspan(band_lo, band_hi, color="#CCCCCC", alpha=0.35, zorder=0,
           label=f"基线参照带（{band_lo}–{band_hi} ≈ 0）")
ax.axhline(0, color="#888888", ls="--", lw=0.8, zorder=1)
ax.scatter(xb, fidel_sorted["real_halfsplit"], marker="D", s=24, color=C_ORANGE, zorder=3,
           label="真实谱对半分裂参照")
ax.scatter(xb, fidel_sorted["copula"], s=30, color=C_BLUE, zorder=3, label="copula 生成谱")
ax.scatter(xb, fidel_sorted["indep"], marker="^", s=22, color=C_SKY, zorder=3,
           label="列独立基线（λ=1）")
ax.scatter(xb, fidel_sorted["meannoise"], marker="s", s=20, color=C_GREEN, zorder=3,
           label="均值噪声基线")
for xi, v in zip(xb, fidel_sorted["copula"]):
    ax.text(xi, v + 0.02, f"{v:.3f}", ha="center", fontsize=6.6, color=C_BLUE)

ax.set_xticks(xb)
ax.set_xticklabels([f"{s} ({n})" for s, n in zip(fidel_sorted["style"], fidel_sorted["n"])],
                   rotation=30, ha="right", fontsize=6.8, rotation_mode="anchor")
ax.set_ylim(-0.09, 0.68)
ax.set_ylabel("对真实风格谱的相关结构保持（Spearman）")
ax.set_title("生成谱相关结构保真三层对照：copula 0.230–0.523 高于对半分裂参照（0.125–0.365）与基线带（≈0）")
ax.legend(loc="upper right", fontsize=6.8, frameon=False)
save(fig, "figB_结构保真散点")

print("全部完成：四图件 + 两契约件已写入 论文v4_全流程\\ 下。")
