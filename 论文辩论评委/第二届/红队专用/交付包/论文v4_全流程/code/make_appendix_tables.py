# -*- coding: utf-8 -*-
"""论文 v4 附录 A–G 表体程序化导出 + appendix.tex 拼装（Phase D-D2 / L10 制表）。

数据只读源（白名单，见《材料包/数字底表.md》§〇）：
  工作\\results\\（48 件）、工作\\results\\figures_data\\（17 件）、
  基线\\results\\（仅 DG-B2 豁免 3 件：问题2_复现证明_原始值口径.json、
    问题2_6csv复算_原始值口径.json、问题3_相关结构保真对照.csv）、
  工作\\data_derived\\（量纲字典 / NaN 处理报告 / 映射复核 / 阈值锚点）、
  附件\\（1/3/6/7 号原件只读实测）、工作\\code\\（requirements/run.sh/源码）。

产出：
  论文v4_全流程\\tables_gen\\tab*.tex —— 每张表一个可独立审计的表体片段；
  论文v4_全流程\\sections\\appendix.tex —— 完整附录（引导行文 + 表体内嵌）。
拼装方式：本脚本内置 appendix 模板（引导行文 + <<TAB_*>> 占位符），
  表体在导出时内嵌到占位符处，因此 appendix.tex 单文件自洽、可直接合稿；
  tables_gen\\ 下的同名片段为逐表审计副本（与内嵌内容逐字节一致）。

纪律：
  1) 表体全部由落盘件程序化导出，严禁手抄数值；
  2) 每张表内置 1–3 个锚点值断言（对《数字底表.md》），不一致即抛错停工；
  3) 全部表格 booktabs 三线表，>20 行用 longtable，表题在上方，\\small/\\footnotesize。

复跑命令（仓库根目录 A题解法2.0 下）：
  python "论文v4_全流程\\code\\make_appendix_tables.py"
"""
import json
import os
import re

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))              # 论文v4_全流程\code
V4D = os.path.dirname(HERE)                                     # 论文v4_全流程
ROOT = os.path.dirname(V4D)                                     # A题解法2.0
RES = os.path.join(ROOT, "工作", "results")
FIG = os.path.join(RES, "figures_data")
BRES = os.path.join(ROOT, "基线", "results")          # 仅 DG-B2 豁免件
DD = os.path.join(ROOT, "工作", "data_derived")
CODE = os.path.join(ROOT, "工作", "code")
SRCD = os.path.join(CODE, "src")
ATT = os.path.join(ROOT, "附件")
OUTD = os.path.join(V4D, "tables_gen")
APPX = os.path.join(V4D, "sections", "appendix.tex")
os.makedirs(OUTD, exist_ok=True)

CHECKS = []


def check(cond, msg):
    """锚点断言：与《数字底表.md》不一致即停工。"""
    CHECKS.append(bool(cond))
    if not cond:
        raise AssertionError("附录表锚点断言未过，停工：" + msg)
    print("  [锚点] 通过:", msg)


def esc(s):
    """LaTeX 转义（表体单元格用）。"""
    s = str(s)
    return (s.replace("\\", r"\textbackslash{}").replace("_", r"\_")
             .replace("%", r"\%").replace("&", r"\&").replace("#", r"\#"))


def brk(s):
    """esc 后在点号/括号处插入可断点——长化合物名（如
    X.E..ortho.methoxy.cinnamaldehyde）在 p 列内可换行，避免 overfull。"""
    return (esc(s).replace(".", ".\\allowbreak{}")
            .replace("(", "\\allowbreak{}("))


def fmt(v, nd=3):
    if v is None or pd.isna(v):
        return "--"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return esc(v)


def wr(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


FRAG = {}


def save_frag(name, text):
    wr(os.path.join(OUTD, name + ".tex"), text)
    FRAG[name] = text
    print("  表体已出:", name + ".tex", f"（{len(text.splitlines())} 行）")


def small_table(caption, label, colspec, header, rows, font="small",
                tabcolsep=None):
    """常规 booktabs 表（[H] 浮动，表题在上）。tabcolsep 传入如 "3pt" 可收紧列距。"""
    tc = r"\setlength{\tabcolsep}{" + tabcolsep + "}" if tabcolsep else ""
    lines = [r"\begin{table}[H]", r"\centering", "\\" + font, tc,
             r"\caption{" + caption + "}",
             r"\label{" + label + "}",
             r"\begin{tabular}{" + colspec + "}", r"\toprule",
             " & ".join(header) + r" \\", r"\midrule"]
    lines += rows
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


def long_table(caption, label, colspec, header, rows):
    """longtable（表题在上、首页带 label；跨页续表不重复 caption，避免重号）。
    组内 \\tabcolsep=3pt 与 \\footnotesize 配合，保证宽表不超版心。"""
    head = " & ".join(header)
    n = len(header)
    out = [r"{\footnotesize\setlength{\tabcolsep}{3pt}%",
           r"\begin{longtable}{" + colspec + "}",
           r"\caption{" + caption + r"}\label{" + label + r"}\\",
           r"\toprule", head + r" \\", r"\midrule", r"\endfirsthead",
           r"\multicolumn{" + str(n) + r"}{r}{\footnotesize 表~\ref{" + label
           + r"}（续）}\\",
           r"\toprule", head + r" \\", r"\midrule", r"\endhead",
           r"\midrule",
           r"\multicolumn{" + str(n) + r"}{r}{\footnotesize （接下页）}\\",
           r"\endfoot",
           r"\bottomrule", r"\endlastfoot"]
    out += rows
    out += [r"\end{longtable}", r"}"]
    return "\n".join(out)


print("[1/6] 读取落盘件")

# ---- 通用件 ----
q1j = json.load(open(os.path.join(RES, "问题1_验证族.json"), encoding="utf-8"))
q2j = json.load(open(os.path.join(RES, "问题2_汇总.json"), encoding="utf-8"))
gate = json.load(open(os.path.join(RES, "问题3_质量门覆盖.json"), encoding="utf-8"))
subg = json.load(open(os.path.join(RES, "问题2_化合物子图敏感性_汇总.json"), encoding="utf-8"))
f1a = pd.read_csv(os.path.join(FIG, "F1a_量纲全景.csv"), encoding="utf-8-sig")
f4 = pd.read_csv(os.path.join(FIG, "F4_锚定分级表.csv"), encoding="utf-8-sig")
d1 = pd.read_csv(os.path.join(FIG, "D1_OAVref敏感性.csv"), encoding="utf-8-sig")
d3 = pd.read_csv(os.path.join(FIG, "D3_双轨对照.csv"), encoding="utf-8-sig")
d6 = pd.read_csv(os.path.join(FIG, "D6_等级分布分锚.csv"), encoding="utf-8-sig")
f5 = pd.read_csv(os.path.join(FIG, "F5_四件套.csv"), encoding="utf-8-sig")
s4 = pd.read_csv(os.path.join(FIG, "S4_质量门覆盖.csv"), encoding="utf-8-sig")
mig = pd.read_csv(os.path.join(RES, "问题3_迁移结果.csv"), encoding="utf-8-sig")
fidel = pd.read_csv(os.path.join(BRES, "问题3_相关结构保真对照.csv"), encoding="utf-8-sig")
top3 = pd.read_csv(os.path.join(RES, "问题2_Top3清单.csv"), encoding="utf-8-sig")
stab = pd.read_csv(os.path.join(RES, "问题2_稳定性表.csv"), encoding="utf-8-sig")
expx = pd.read_csv(os.path.join(RES, "问题2_Top3回簇展开.csv"), encoding="utf-8-sig")
neg = pd.read_csv(os.path.join(RES, "问题2_负强对披露.csv"), encoding="utf-8-sig")
subcsv = pd.read_csv(os.path.join(RES, "问题2_化合物子图敏感性.csv"), encoding="utf-8-sig")
withrho = pd.read_csv(os.path.join(RES, "问题1_锚定ρ_风格内敏感性.csv"), encoding="utf-8-sig")
t2n = pd.read_csv(os.path.join(RES, "问题3_t2n阈值敏感性.csv"), encoding="utf-8-sig")
cont = pd.read_csv(os.path.join(RES, "问题1_连续分与区间.csv"), encoding="utf-8-sig")
scored = pd.read_csv(os.path.join(RES, "问题1_感官评分表.csv"), encoding="utf-8-sig")
repro2 = json.load(open(os.path.join(BRES, "问题2_复现证明_原始值口径.json"), encoding="utf-8"))
dictdf = pd.read_csv(os.path.join(DD, "量纲字典-正式版.csv"), encoding="utf-8-sig")

# 附件原件只读实测（阶段0 D-01/03/05/06 交叉核对）
d1raw = pd.read_csv(os.path.join(ATT, "1.csv"), encoding="utf-8-sig", low_memory=False)
d6raw = pd.read_csv(os.path.join(ATT, "6.csv"), encoding="utf-8-sig", index_col=0)
d7raw = pd.read_csv(os.path.join(ATT, "7.csv"), encoding="utf-8-sig")
xl3 = pd.ExcelFile(os.path.join(ATT, "3.xlsx"))
sum3 = pd.read_excel(os.path.join(ATT, "3.xlsx"), sheet_name="summary", header=None)
req = [ln.strip() for ln in open(os.path.join(CODE, "requirements.txt"), encoding="utf-8")
       if ln.strip()]
logs = sorted(os.listdir(os.path.join(ROOT, "工作", "logs")))

# =====================================================================
print("[2/6] 附录 A：数据考据与预处理细节")
# ---- A.1 口径澄清八处全表 ----
n_cells_2csv = repro2.get("n_cells", 26565)
dev_max = repro2.get("dev_max", 6.661338147750939e-16)
check(int(n_cells_2csv) == 26565 and abs(dev_max - 6.661338147750939e-16) < 1e-30,
      "A.1 2.csv 复现 n_cells=26565、dev_max=6.66e-16（Q2-01/02，基线results 豁免件）")
check(len(xl3.sheet_names) == 13, "A.1 3.xlsx 实测 13 个 sheet（D-03）")
body3 = sum3.iloc[1:, 1:].apply(pd.to_numeric, errors="coerce")
check(sum3.shape[0] == 13 and body3.fillna(0).values.sum() == 0,
      "A.1 summary = 12 张卡数据行、除 Beer# 外分数格全 0（D-04 空白协议）")
check(d6raw.shape == (44, 50), "A.1 6.csv 实测 44×50（D-05）")
check(d7raw.shape == (250, 189), "A.1 7.csv 实测 250×189（D-06）")
check(len(scored) == 250 and len(d1raw) == 250, "A.1 1/4.csv 250 行（D-01）")
lod_n = int((f1a["lod_fingerprint"].astype(str).str.lower() == "true").sum())
check(lod_n == 146 and len(f1a) == 231, "A.1 检出限指纹 146/231 列（D-08）")

a1_rows = [
    r"1 & 样本数：226 种啤酒 & 1/4/7.csv 均实测 250 行（beer 编号 1--250、乱序） & 250 款全部入模 \\",
    r"2 & 2.csv 为皮尔逊相关 & 原始值重算偏差 $\le 6.7\times10^{-16}$（26\,565 个上三角单元格），Pearson 重算偏差 0.089 & 相关矩阵一律 Spearman \\",
    r"3 & 3/4 为感官品评表（10 sheet） & 3.xlsx 实测 13 个 sheet（beer\_1--12 + summary）；12 张卡全为空白模板（仅 Beer\# 不同、分数格全 0） & 52 维协议与 0--6 量表语义的定义来源 \\",
    r"4 & 6.csv 为 46$\times$50 交叉相关 & 实测 44$\times$50，44 个化合物行全部映射回 1.csv & 44 化合物 $\times$ 50 感官维 \\",
    r"5 & 7.csv 为 250$\times$187 描述符表 & 实测 250$\times$189（beer/beer\_id/风格三列标识 + 186 描述符） & 186 描述符入模、三列标识不入模 \\",
    r"6 & 理化列为原始量纲 & 实为 $\log_{10}$(原始量纲)；$-1.824=\log_{10}0.015$ 为检出限删失指纹（231 列中 146 列命中） & 理化锚定用真实量纲还原 \\",
    r"7 & 品评表为目标标签 & 全数据集不存在任何 0--6 真值（空白协议实锤） & 无真值条件下的构造性重建 \\",
    r"8 & 8.xlsx 为“综合参考数据” & GBM 参考模型为单目标全局模型、目标不在附件中（外部总体评分） & 仅作全局对照、不作逐维真值 \\",
]
tabA1 = small_table(
    r"口径澄清八处全表（题目字面 $\to$ 附件实测 $\to$ 本文采用）", "tab:appA1",
    "cp{3.1cm}p{6.4cm}p{4.4cm}",
    [r"\#", "题目字面", "附件实测（逐文件程序化核对）", "本文采用"],
    a1_rows)

# ---- A.2 1.csv 73 缺失逐列明细 ----
miss = f1a[f1a["n_missing"] > 0][["col", "n_missing", "category"]].copy()
check(int(miss["n_missing"].sum()) == 73 and len(miss) == 9,
      "A.2 1.csv 缺失合计 73 个、分布 9 列（D-09）")
raw_nan = int(d1raw.drop(columns=["beer", "beer_id", "tasting_category_fine"])
              .isna().sum().sum())
check(raw_nan == 73, "A.2 与 1.csv 原件逐列实测交叉核对：NaN 合计同为 73")
EXPECT_MISS = {"X2.3.butanedione": 9, "X3.methylbutanal": 7, "ethyl.isobutyrate": 1,
               "methylpyrazine": 12, "furfural": 1, "amyl.acetate": 27,
               "phenylacetaldehyde": 1, "ethyl.nicotinate": 2, "aroma_hops_sum": 13}
got = dict(zip(miss["col"], miss["n_missing"].astype(int)))
check(got == EXPECT_MISS, "A.2 逐列计数与 data_derived/7csv_NaN处理报告 §四 一致（amyl.acetate 27 等）")
CAT_SHORT = {"log10浓度": r"log10 浓度列", "原始浓度": r"原始浓度列",
             "理化log10": r"理化 log10 列", "派生汇总": r"派生汇总列"}
a2_rows = []
for r in miss.itertuples():
    a2_rows.append(f"{esc(r.col)} & {int(r.n_missing)} & {CAT_SHORT[r.category]} & "
                   r"风格组内中位数插补 \\")
a2_rows.append(r"\midrule \textbf{合计} & \textbf{73} & 9 列 & \\")
tabA2 = small_table(
    r"1.csv 的 73 个缺失单元格逐列明细（9 列）", "tab:appA2",
    "lrll",
    ["列名", "缺失单元格数", "列类型（量纲类别）", "处理规则"],
    a2_rows)

# ---- A.3 行文（无表） ----

# ---- A.4 量纲字典类别汇总表 ----
CATS = ["log10浓度", "理化log10", "原始浓度", "派生汇总"]
CAT_CN = {"log10浓度": r"log10 浓度（列值 $x$，浓度 $=10^{x}$）",
          "理化log10": r"理化参数 log10（IBU、色度、pH 等）",
          "原始浓度": r"原始浓度（$\mu$g/L 等原生单位）",
          "派生汇总": r"派生汇总列（$\ast$\_sum 等四列）"}
cnt = f1a["category"].value_counts()
check(all(int(cnt.get(c, 0)) == n for c, n in
          [("log10浓度", 173), ("理化log10", 6), ("原始浓度", 48), ("派生汇总", 4)]),
      "A.4 四类计数 173/6/48/4 之和 231（F1a）")
lod_by_cat = (f1a.assign(lod=f1a["lod_fingerprint"].astype(str).str.lower() == "true")
              .groupby("category")["lod"].sum().astype(int))
check(int(lod_by_cat.sum()) == 146, "A.4 检出限指纹合计 146（D-08）")
check(len(dictdf) == 234 and int((dictdf["是否特征列"] == "是").sum()) == 231,
      "A.4 量纲字典-正式版 234 行、特征列 231（与 F1a 同源）")
a4_rows = []
for c in CATS:
    a4_rows.append(f"{CAT_CN[c]} & {int(cnt[c])} & {int(lod_by_cat.get(c, 0))} \\\\")
a4_rows.append(r"\midrule \textbf{合计（231 特征列）} & \textbf{231} & \textbf{146} \\")
tabA4 = small_table(
    r"量纲字典类别汇总（231 特征列；检出限指纹 $-1.824=\log_{10}0.015$）",
    "tab:appA4", "p{8.2cm}rr",
    ["量纲类别", "特征列数", "检出限指纹命中"],
    a4_rows)

# =====================================================================
print("[3/6] 附录 B：问题一补充表")
# ---- B.1 语义直锚 9 维全表（ρ + bootstrap 95% CI）----
v1b = q1j["V1b_锚定ρ_CI"]
SEM_BASIS = ["官方档1", "文献档2(R-200)", "文献档2(R-200)；eugenol 备选"]
sem = f4[f4["basis"].isin(SEM_BASIS)].copy()
check(len(sem) == 9, "B.1 语义直锚 9 维（F4 basis 计数，底表 §1.4）")
r_alc = float(sem.loc[sem["dim"] == "alcohol", "rho"].iloc[0])
check(round(r_alc, 3) == 0.817, "B.1 alcohol 0.817（底表 §1.4）")
ci_or = v1b["orange"]
check(round(ci_or[0], 3) == 0.166 and round(ci_or[1], 3) == 0.404,
      "B.1 orange CI (0.166–0.404)（底表笔误⑤修正值）")
med_sem = float(sem["rho"].median())
check(abs(med_sem - 0.3543263650185447) < 1e-9, "B.1 9 维 ρ 全样本中位 0.354（底表 §1.4）")
ai = sem.set_index("dim")
b1_rows = []
for dim in ai.index:
    lo, hi = v1b[dim]
    grade = "一级" if ai.loc[dim, "rho"] >= 0.30 else "二级"
    b1_rows.append(f"{esc(dim)} & {esc(ai.loc[dim, 'compound'])} & "
                   f"{fmt(ai.loc[dim, 'rho'])} & {fmt(lo)}--{fmt(hi)} & {grade} & "
                   f"{esc(ai.loc[dim, 'basis'])} \\\\")
tabB1 = small_table(
    r"语义直锚 9 维全表（$\rho$ 为全样本 Spearman；CI 为 bootstrap 95\%）",
    "tab:appB1", "llccll",
    ["感官维度", "锚定化合物", r"$\rho$", r"95\% CI", "分级", "阈值档"],
    b1_rows)

# ---- B.2 锚定分级 50 维全表 ----
check((f4["kind"] == "chem").sum() == 25 and (f4["kind"] == "stat").sum() == 25,
      "B.2 化学锚/统计锚各 25 维（Q1-01/02）")
check(int(f4["basis"].isin(SEM_BASIS).sum()) == 9 and
      int((f4["basis"] == "官方档1类聚合").sum()) == 16 and
      int(f4["basis"].isna().sum()) == 25,
      "B.2 basis 三类计数 9/16/25（语义直锚/类OAV blend/统计兜底，底表 §1.4）")
# F4 grade 列与 ρ 阈值一致性：grade=1 ↔ ρ≥0.30（一级）、grade=2 ↔ 0.10≤ρ<0.30（二级）
ok_g = all((float(r.rho) >= 0.30) == (int(r.grade) == 1)
           for r in f4.itertuples() if pd.notna(r.rho) and pd.notna(r.grade))
check(ok_g, "B.2 F4 grade 列与预注册阈值（ρ≥0.30 一级 / 0.10–0.30 二级）逐行一致（底表 §1.4）")
KIND_CN = {"chem": "化学锚", "stat": "统计锚"}
b2_rows = []
for r in f4.itertuples():
    comp = "--" if pd.isna(r.compound) else brk(r.compound)
    rho = "--" if pd.isna(r.rho) else fmt(r.rho)
    if pd.isna(r.grade):
        gr = "--"
    else:
        gr = "一级" if int(r.grade) == 1 else "二级"
    basis = "统计兜底" if pd.isna(r.basis) else esc(r.basis)
    mu = "--" if pd.isna(r.mu_stat) else fmt(r.mu_stat, 2)
    b2_rows.append(f"{esc(r.dim)} & {KIND_CN[r.kind]} & {comp} & {basis} & {rho} & "
                   f"{gr} & {mu} \\\\")
tabB2 = long_table(
    r"锚定分级 50 维全表（分级阈值：$\rho\ge0.30$ 一级、$0.10\le\rho<0.30$ 二级；"
    r"统计兜底行无化学锚定，$\rho$/分级留空、只报统计锚位置 $\mu$）",
    "tab:appB2", "p{2.7cm}lp{3.9cm}p{2.7cm}ccr",
    ["感官维度", "锚型", "锚定化合物/类聚合", "阈值档（basis）", r"$\rho$", "分级",
     r"统计锚 $\mu$"],
    b2_rows)

# ---- B.3 验证族全表 ----
check(round(q1j["V1_化学vs统计_加权κ_均值"], 3) == 0.128 and
      q1j["V1_可计算维数"] == 16, "B.3 加权κ 0.128（16 维可算）（Q1-03/04）")
check(round(q1j["V2_等级翻转率"], 3) == 0.316, "B.3 翻转率 0.316（Q1-05）")
check(round(q1j["V2b_跳级率_|d|>=2"], 3) == 0.086 and q1j["V2c_最大跳级"] == 6,
      "B.3 跳级率 0.086、最大跳级 6（Q1-06/07）")
check(round(q1j["V3_结构相关vs5csv"], 3) == 0.805 and q1j["D2_V3结构对比_n对"] == 903,
      "B.3 结构相关 0.805（903 对）（Q1-08/11）")
check(q1j["V6_区间中位宽度"] == 2.0 and round(q1j["V6_宽度≤2占比"], 3) == 0.580,
      "B.3 区间中位宽 2.0、≤2 占比 58%（Q1-09/10）")
check(abs(withrho["rho_within"].median() - 0.329) < 1e-9 and
      bool(withrho["sign_keep"].all()) and len(withrho) == 9,
      "B.3 风格内 ρ 中位 0.329、9/9 方向保持（底表 §1.5）")
b3_rows = [
    r"化学 vs 统计机制加权 $\kappa$ & 0.128（16 维可算） & 机制独立、差异披露 \\",
    r"bootstrap 等级翻转率（$\ge$1 级） & 0.316 & 多数翻转仅 1 级 \\",
    r"跳级率（$|\Delta|\ge2$ 级） & 0.086（最大跳级 6，个别维） & 大幅跳级为少数 \\",
    r"结构相关 vs 5.csv（903 对） & \textbf{0.805} & 维度间结构一致（非逐样本准确率） \\",
    r"区间信息量 & 中位宽 2.0 级，58\% 维 $\le2$ & 本文预注册工作标准 \\",
    r"风格内锚定方向保持 & 9/9（风格内 $\rho$ 中位 0.329） & 排除风格混杂解释 \\",
]
tabB3 = small_table(
    r"问题一验证族全表（结果值出自 results/问题1\_验证族.json，与图~\ref{fig:v3-struct} 配套）",
    "tab:appB3",
    "p{5.6cm}p{4.2cm}p{4.2cm}",
    ["验证项", "结果", "判读"],
    b3_rows, font="small")

# ---- B.4 双轨对照 50 维全表 ----
check(abs(d3["rho"].median() - 0.49427427661730816) < 1e-9,
      "B.4 双轨 ρ 全维中位 0.494（Q1-19）")
chem_med = d3.loc[d3["anchor"] == "chem", "rho"].median()
stat_med = d3.loc[d3["anchor"] == "stat", "rho"].median()
check(abs(chem_med - 0.5955976691251298) < 1e-9 and
      abs(stat_med - 0.4684024024256245) < 1e-9,
      "B.4 化学/统计锚轨 ρ 中位 0.596/0.468（Q1-20/21）")
b4_rows = []
for r in d3.itertuples():
    b4_rows.append(f"{esc(r.dim)} & {KIND_CN[r.anchor]} & {fmt(r.rho)} & "
                   f"{fmt(r.mean_abs_diff)} \\\\")
tabB4 = long_table(
    r"双轨对照 50 维全表（直通轨 = 真实 $Z$ 直接标定，重建轨 = 层0 重建 $\hat Z$ 标定；"
    r"$\rho$ 为两轨连续分 Spearman，平均绝对差为两轨连续分之差的样本均值）",
    "tab:appB4", "p{4.6cm}lrr",
    ["感官维度", "主锚", r"$\rho$", "平均绝对差"],
    b4_rows)

# ---- B.5 OAVref 敏感性 25 维逐维明细 ----
check(len(d1) == 25, "B.5 化学锚维 25（Q1-01）")
check(abs(d1["diff_rate"].mean() - 0.7652800000000001) < 1e-9,
      "B.5 平均等级差异率 0.7653（Q1-12）")
sp = d1["spearman_s10_s100"]
check(abs(sp.min() - 0.10932607756185053) < 1e-12 and
      d1.loc[sp.idxmin(), "dim"] == "coriander",
      "B.5 逐维 Spearman 最小 0.109（coriander）（Q1-16/17）")
b5_rows = []
for r in d1.itertuples():
    md = "--" if pd.isna(r.max_diff) else str(int(r.max_diff))
    b5_rows.append(f"{esc(r.dim)} & {fmt(r.diff_rate, 2)} & {md} & "
                   f"{fmt(r.median_L10, 1)} & {fmt(r.median_L100, 1)} & "
                   f"{fmt(r.spearman_s10_s100)} \\\\")
tabB5 = long_table(
    r"锚点 OAV$_{\mathrm{ref}}$ 敏感性 25 维逐维明细（两档全重算；等级差异率 = 等级变动单元格占比，"
    r"末列为 $\hat s_{10}$ 对 $\hat s_{100}$ 的逐维 Spearman）",
    "tab:appB5", "p{3.6cm}ccccr",
    ["感官维度", "等级差异率", r"最大 $|\Delta|$", r"中位 L10", r"中位 L100",
     r"$\rho(s_{10}{\sim}s_{100})$"],
    b5_rows)

# ---- B.6 等级分布 D6 表 ----
d6t = d6.copy()
d6t["total"] = d6t["chem_anchor"] + d6t["stat_anchor"]
check(int(d6t["total"].sum()) == 12500, "B.6 等级分布合计 12500 = 250×50（底表 §1.7）")
check(int(d6t.loc[d6t["level"] == 0, "total"].iloc[0]) == 2109,
      "B.6 0 级合计 2109（底表笔误①修正值）")
check(d6t["total"].tolist() == [2109, 1048, 1436, 1495, 1062, 2506, 2844],
      "B.6 七项分布 [2109,1048,1436,1495,1062,2506,2844]（底表 §1.7）")
b6_rows = []
for r in d6t.itertuples():
    b6_rows.append(f"{int(r.level)} & {int(r.chem_anchor)} & {int(r.stat_anchor)} & "
                   f"{int(r.total)} \\\\")
b6_rows.append(r"\midrule \textbf{合计} & \textbf{6250} & \textbf{6250} & \textbf{12500} \\")
tabB6 = small_table(
    r"等级分布分锚（D6；单元 = 250 酒 $\times$ 50 维，按主锚分列）", "tab:appB6",
    "crrr",
    ["等级", "化学锚维单元", "统计锚维单元", "合计"],
    b6_rows)

# ---- B.7 协议 52 维补全 2 维降置信口径 ----
ANN = "纯化学锚定（附录，降置信；区间=OAV_ref 10~100 敏感性）"
check(cont["A_acetaldehyde_置信标注"].unique().tolist() == [ANN] and
      cont["F_acetaldehyde_置信标注"].unique().tolist() == [ANN] and len(cont) == 250,
      "B.7 A/F_acetaldehyde 两维 250 行全带降置信标注（底表 §1.9）")
b7_rows = [
    r"A\_acetaldehyde & 纯化学锚定 & 降置信 & OAV\_ref 10--100 包络 & 250 \\",
    r"F\_acetaldehyde & 纯化学锚定 & 降置信 & OAV\_ref 10--100 包络 & 250 \\",
]
tabB7 = small_table(
    r"协议 52 维中 A/F\_acetaldehyde 两维的降置信补全口径（交付件置信标注列原文见 "
    r"\texttt{results/问题1\_连续分与区间.csv}）",
    "tab:appB7", "llllr",
    ["维度", "补全方式", "置信", "区间口径", "行数"],
    b7_rows)

# =====================================================================
print("[4/6] 附录 C：问题二补充表")
# ---- C.1a Top-3 50 维 longtable（v3 附录 B 原样，label 同步）----
check(len(top3) == 50 and top3["dim"].is_unique, "C.1 Top-3 清单 50 维（Q2-25）")
check(top3.loc[top3["dim"] == "A_malt_all", "top1"].iloc[0] == "color.EBC.",
      "C.1 A_malt_all Top-1 = color.EBC.（与正文麦芽族叙事一致）")
check(len(stab) == 150 and round(stab["freq_EN"].mean(), 3) == 0.450 and
      round(stab["freq_MDI"].mean(), 3) == 0.389,
      "C.1 入选频率均值 EN 0.450 / MDI 0.389（Q2-17）")
c1a_rows = []
for r in top3.itertuples():
    c1a_rows.append(f"{esc(r.dim)} & {brk(r.top1)} & {brk(r.top2)} & {brk(r.top3)} \\\\")
tabC1A = long_table(
    r"问题二 50 维 Top-3 关键因素完整清单（三法 Borda 定档；汇总列与理化参数以原始列名呈现，"
    r"三类标识见附录 A.4；表体内容与 v3 附录 B 逐格一致）", "tab:appC1a",
    "p{2.7cm}p{3.0cm}p{3.0cm}p{4.4cm}",
    ["感官维度", "Top-1", "Top-2", "Top-3"],
    c1a_rows)

# ---- C.1b 回簇展开与入选频率（150 行）----
t3l = top3.melt(id_vars="dim", value_vars=["top1", "top2", "top3"],
                var_name="rk", value_name="compound")
t3l["rank"] = t3l["rk"].map({"top1": 1, "top2": 2, "top3": 3})
j = t3l.merge(stab, on=["dim", "compound"], how="left")
check(j["freq_EN"].notna().all() and len(j) == 150,
      "C.1b 稳定性表与 Top-3 清单逐格对齐（150 行全命中）")
j2 = j.merge(expx, on=["dim", "rank"], how="left")
check(bool((j2["compound"] == j2["rep"]).all()),
      "C.1b 回簇展开 rep 列与 Top-3 化合物逐格一致")
c1b_rows = []
for r in j2.itertuples():
    ex = "--" if pd.isna(r.expand) else brk(r.expand)
    c1b_rows.append(f"{esc(r.dim)} & {int(r.rank)} & {brk(r.compound)} & "
                    f"{fmt(r.freq_EN)} & {fmt(r.freq_MDI)} & {int(r.community)} & "
                    f"{ex} \\\\")
tabC1B = long_table(
    r"Top-3 回簇展开与 bootstrap 入选频率（50 维 $\times$ 3 名次；频率 = 500 次 bootstrap 下"
    r"化合物入选该名次的频率，回簇展开 = 该代表所在社区的簇内机制成员(载荷)，无成员记“--”）",
    "tab:appC1b", "p{2.8cm}cp{3.5cm}rrcp{4.5cm}",
    ["感官维度", "名次", "化合物/节点", "EN", "MDI", "社区", "回簇展开（成员(载荷)）"],
    c1b_rows)

# ---- C.2 负强对样例 ----
check(len(neg) == 89, "C.2 负强对 89 对（Q2-16）")
neg12 = neg.sort_values("rho").head(12)
c2_rows = []
for r in neg12.itertuples():
    c2_rows.append(f"{esc(r.a)} & {esc(r.b)} & {fmt(r.rho)} \\\\")
tabC2 = small_table(
    r"负强相关对样例（建图阈值 $\rho\le-0.4$ 下披露的 89 对中最强 12 对；全表随附件 "
    r"results/问题2\_负强对披露.csv）", "tab:appC2", "llc",
    ["化合物 a", "化合物 b", r"Spearman $\rho$"],
    c2_rows)

# ---- C.3 化合物子图敏感性 37 维 Top-1 更替明细 ----
chg = subcsv[subcsv["top1_change"] == True].copy()  # noqa: E712
NOTE = "主口径 Top-1 为非单分子节点"
n_note = int(chg["note"].eq(NOTE).sum())
check(subg["top1_change"] == 37 and len(chg) == 37,
      "C.3 Top-1 更替 37 维（Q2-31，与汇总 json 一致）")
check(n_note == 27 and subg["dims_with_nonmol_top1"] == 27,
      "C.3 口径必然 27 维（Q2-32）")
check(len(subcsv) == 50 and int((~subcsv["top1_change"].astype(bool)).sum()) == 13,
      "C.3 50 维中 13 维未更替（50 = 37 + 13）")
chg["cat"] = np.where(chg["note"] == NOTE, "口径必然", "排序敏感")
check(int((chg["cat"] == "排序敏感").sum()) == 10, "C.3 排序敏感 10 维（37−27，Q2-33）")
c3_rows = []
for _, r in chg.iterrows():
    c3_rows.append(f"{esc(r['dim'])} & {brk(r['main_top1'])} & {brk(r['sub_top1'])} & "
                   f"{esc(r['cat'])} & {fmt(r['jaccard3'])} \\\\")
tabC3 = long_table(
    r"化合物子图敏感性：37 维 Top-1 更替逐维明细（口径必然 = 主口径 Top-1 为被剔除的非单分子节点；"
    r"排序敏感 = 两口径 Top-1 均为单分子、名次互换；末列为两口径 Top-3 集合的 Jaccard）",
    "tab:appC3", "p{2.6cm}p{4.1cm}p{4.1cm}lr",
    ["感官维度", "主口径 Top-1", "子图 Top-1", "更替类别", r"Jaccard"],
    c3_rows)

# =====================================================================
print("[5/6] 附录 D：问题三补充表 + E：灵敏度全表")
# ---- D.1 结构保真 8 风格全表 ----
check(len(fidel) == 8 and abs(fidel["copula"].min() - 0.234) < 1e-9 and
      abs(fidel["copula"].max() - 0.573) < 1e-9,
      "D.1 结构保真 8 风格、copula 范围 0.234–0.573（底表 §3.3）")
check(abs(fidel.loc[fidel["style"] == "Blond", "copula"].iloc[0] - 0.573) < 1e-9 and
      abs(fidel.loc[fidel["style"] == "Amber", "copula"].iloc[0] - 0.234) < 1e-9,
      "D.1 Blond 0.573 / Amber 0.234（底表 §3.3）")
check(bool((fidel["real2real"] == 1.0).all()), "D.1 real2real 全 1.0（底表 §3.3）")
d1_rows = []
for r in fidel.itertuples():
    d1_rows.append(f"{esc(r.style)} & {int(r.n)} & {fmt(r.copula)} & {fmt(r.indep)} & "
                   f"{fmt(r.meannoise)} & {fmt(r.real2real, 1)} \\\\")
tabD1 = small_table(
    r"相关结构保真 8 风格全表（样本量 $\ge12$；保持值 = 生成谱与真实风格谱两秩相关阵的元素级 "
    r"Spearman，与图~\ref{fig:fidelity} 同源）",
    "tab:appD1", "lccccc",
    ["风格", r"$n$", "copula 保持值", "列独立基线", "均值噪声基线", r"真实对真实参照"],
    d1_rows)

# ---- D.2 四件套 22 风格全表 ----
check(len(f5) == 22, "D.2 四件套 22 风格（Q3-01）")
faro = f5.loc[f5["style"] == "Faro"]
check(len(faro) == 1 and abs(float(faro["mmd_p"].iloc[0]) - 0.5764) < 1e-9,
      "D.2 Faro mmd_p = 0.5764（任务锚点）")
check(abs(float(f5["mmd_p"].min()) - 0.2887) < 1e-9 and
      f5.loc[f5["mmd_p"].idxmin(), "style"] == "Flanders old brown",
      "D.2 mmd_p 最小 0.2887（Flanders old brown，底表笔误③修正值）")
trip = f5.loc[f5["style"] == "Tripel"]
check(abs(float(trip["nn_ratio"].iloc[0]) - 0.932) < 1e-9 and
      abs(float(f5["mmd_p"].max()) - 0.998) < 1e-9,
      "D.2 Tripel NN 比 0.932（笔误④修正值）、mmd_p 最大 0.998（Tripel）")
check(abs(float(f5.loc[f5["style"] == "Blond", "ks_median"].iloc[0]) - 0.129) < 1e-9,
      "D.2 Blond ks_median 0.129（底表 §3.2）")
check(bool((f5["ks_median"] < f5["ks_real2real_median"]).all()),
      "D.2 22/22 全部 ks_median < 真实对真实基准（底表 §3.2）")
f5n = f5.merge(s4[["style", "n"]], on="style", how="left")
check(f5n["n"].notna().all() and len(f5n) == 22, "D.2 样本量 n 与质量门覆盖件逐风格对齐")
d2_rows = []
for r in f5n.itertuples():
    d2_rows.append(f"{esc(r.style)} & {int(r.n)} & {fmt(r.nn_ratio)} & {fmt(r.mmd_p, 4)} & "
                   f"{fmt(r.mmd_baseline_split, 4)} & {fmt(r.ks_median, 4)} & "
                   f"{fmt(r.ks_real2real_median, 4)} \\\\")
tabD2 = long_table(
    r"四件套 22 风格全表（NN 判别比 / MMD 置换检验 $p$（1000 次置换）/ 逐列 KS 中位；"
    r"“基线分裂”= MMD $p$ 对真实谱随机对半分裂的参照取值，末两列互为对照）",
    "tab:appD2", "p{3.2cm}rrrrrr",
    ["风格", r"$n$", "NN 判别比", r"MMD $p$", r"MMD $p$（基线分裂）", "KS 中位",
     r"KS 真实对真实"],
    d2_rows)

# ---- D.3 迁移 11 款逐款距离明细 ----
check(len(mig) == 11 and int((mig["status"] == "可行集筛选").sum()) == 4 and
      int((mig["status"] == "投影精修(可行集空,严格口径边界)").sum()) == 7,
      "D.3 迁移 11 款 = 4 直接命中 + 7 投影精修（Q3-10/11）")
check(abs(mig["dist_src_to_tgtcent"].median() - 22.92) < 0.01 and
      abs(mig["dist_best_to_tgtcent"].median() - 14.24) < 0.01 and
      abs(mig["dist_best_to_src"].median() - 22.72) < 0.01,
      "D.3 三组距离中位 22.92/14.24/22.72（Q3-12/13/14）")
check(abs(mig["dist_src_to_tgtcent"].min() - 19.41) < 0.01 and
      abs(mig["dist_src_to_tgtcent"].max() - 27.89) < 0.01 and
      abs(mig["dist_best_to_tgtcent"].min() - 10.45) < 0.01 and
      abs(mig["dist_best_to_tgtcent"].max() - 25.66) < 0.01 and
      abs(mig["dist_best_to_src"].min() - 18.93) < 0.01 and
      abs(mig["dist_best_to_src"].max() - 31.02) < 0.01,
      "D.3 三组距离范围 19.41–27.89 / 10.45–25.66 / 18.93–31.02（Q3-12/13/14，笔误⑦修正值）")
shrink = (mig["dist_src_to_tgtcent"].median() - mig["dist_best_to_tgtcent"].median()) \
    / mig["dist_src_to_tgtcent"].median()
check(abs(shrink - 0.3788) < 1e-3, "D.3 距质心缩短 38%（Q3-15）")
STATUS_CN = {"可行集筛选": "可行集筛选（直接命中）",
             "投影精修(可行集空,严格口径边界)": r"投影精修（可行集空）"}
d3_rows = []
for r in mig.itertuples():
    d3_rows.append(f"{int(r.src_beer)} & {esc(r.src_style)} & {STATUS_CN[r.status]} & "
                   f"{int(r.n_feasible)} & {fmt(r.dist_src_to_tgtcent, 2)} & "
                   f"{fmt(r.dist_best_to_tgtcent, 2)} & {fmt(r.dist_best_to_src, 2)} \\\\")
tabD3 = small_table(
    r"迁移 11 款逐款距离明细（目标风格均为 Tripel；距离为 IQR 尺度等权欧氏，"
    r"与图~\ref{fig:transfer-oav} 同源数据件）",
    "tab:appD3", "rlp{3.6cm}rrrr",
    ["源啤酒", "源风格", "路径状态", "可行集规模", r"源$\to$质心", r"迁移谱$\to$质心",
     r"迁移谱$\to$源"],
    d3_rows, font="footnotesize", tabcolsep="3pt")

# ---- D.3b 缺陷化合物严格口径 44 项明细（正文 s6“逐化合物对照由图14与附录 D 承载”）----
strict = pd.read_csv(os.path.join(RES, "问题3_缺陷约束严格口径.csv"), encoding="utf-8-sig")
check(len(strict) == 44 and bool(strict["strict_ok"].all()),
      "D.3b 化合物级严格口径 44/44 达标（底表 §3.5）")
check(set(strict["compound"]) == {"DMS", "diacetyl", "X4VG", "t2n"} and
      set(strict["beer"]) == set(mig["src_beer"].astype(int)) and
      strict.groupby("beer").size().eq(4).all(),
      "D.3b 11 款 × 4 化合物（DMS/diacetyl/X4VG/t2n）逐格齐备（底表 §3.5）")
d3b_rows = []
for r in strict.itertuples():
    d3b_rows.append(f"{int(r.beer)} & {esc(r.compound)} & {fmt(r.src_conc_log)} & "
                    f"{fmt(r.moved_conc_log)} & {fmt(r.src_oav)} & {fmt(r.moved_oav)} & "
                    f"{'是' if r.strict_ok else '否'} \\\\")
tabD3B = long_table(
    r"迁移 11 款缺陷化合物严格口径逐项对照（约束 = 迁移后浓度不高于源浓度；"
    r"浓度为 $\log_{10}$ 原生单位、OAV = 浓度/阈值；11 款 $\times$ 4 化合物 = 44 项全部达标）",
    "tab:appD3b", "clrrrrc",
    ["源啤酒", "化合物", r"源浓度($\log_{10}$)", r"迁移后浓度($\log_{10}$)", "源 OAV",
     "迁移后 OAV", "达标"],
    d3b_rows)

# ---- D.4 质量门覆盖 22 风格明细 ----
check(len(s4) == 22 and bool(s4["passed"].all()), "D.4 22/22 过门（Q3-01）")
nn_min, nn_max = s4["nn_ratio"].min(), s4["nn_ratio"].max()
check(abs(nn_min - 0.611) < 1e-9 and abs(nn_max - 1.178) < 1e-9 and
      s4.loc[s4["nn_ratio"].idxmin(), "style"] == "Faro" and
      s4.loc[s4["nn_ratio"].idxmax(), "style"] == "Brut",
      "D.4 NN 比范围 [0.611, 1.178]（Faro/Brut，Q3-02）")
check(bool((s4["ks_pass_ratio"] == 1.0).all()), "D.4 KS 占比全部 1.0（Q3-03）")
tiers = s4["lam_default"].value_counts().to_dict()
check(tiers == {0.5: 4, 0.7: 9, 0.85: 9},
      "D.4 λ 分档 0.5/0.7/0.85 覆盖 4/9/9 风格（Q3-04/05）")
check(bool((s4["lam_used"] == s4["lam_default"]).all() and
           (s4["retries"] == 0).all() and (~s4["lam_tuned"].astype(bool)).all()),
      "D.4 全部缺省过门（lam_used=lam_default、retries=0、lam_tuned=False，Q3-05）")
d4_rows = []
for r in s4.itertuples():
    d4_rows.append(f"{esc(r.style)} & {int(r.n)} & {fmt(r.lam_default, 2)} & "
                   f"{fmt(r.lam_used, 2)} & {int(r.retries)} & "
                   f"{'是' if r.lam_tuned else '否'} & {fmt(r.nn_ratio)} & "
                   f"{fmt(r.ks_pass_ratio, 2)} & {'是' if r.passed else '否'} \\\\")
tabD4 = long_table(
    r"质量门覆盖 22 风格明细（门判据：NN 判别比 $\in[0.45,2.0]$、逐列 KS $p\ge0.05$ 占比 "
    r"$\ge80\%$、化学有效；$\lambda$ 按样本量分档取缺省，与图~\ref{fig:quality-gate}(a) 同源）",
    "tab:appD4", "p{3.0cm}rccccrcr",
    ["风格", r"$n$", r"$\lambda$ 缺省", r"$\lambda$ 实用", "重试", "调档", "NN 判别比",
     r"KS 占比", "过门"],
    d4_rows)

# ---- E.1 τ 三档 ----
tau = {k: (v["edges"], v["n_comm"]) for k, v in q2j["tau_stats"].items()}
check(tau == {"0.3": (3476, 35), "0.4": (1571, 46), "0.5": (628, 34)},
      "E.1 τ 三档边/社区 = 3476/35、1571/46、628/34（Q2-10/11/12）")
e1_rows = [f"$\\tau={t}$ & {tau[t][0]} & {tau[t][1]} \\\\" for t in ["0.3", "0.4", "0.5"]]
tabE1 = small_table(r"图阈值 $\tau$ 三档全表（图~\ref{fig:sens-forest} 面板 (a)）",
                    "tab:appE1", "lcc", [r"阈值档", "边数", "社区数"], e1_rows)

# ---- E.2 OAVref 两档三层 ----
dj = q1j["D1_OAVref敏感性"]
check(round(dj["化学锚维维度间结构相关_10vs100"], 3) == 0.782 and
      round(dj["排序保持_10vs100_逐维Spearman中位"], 3) == 0.919 and
      round(dj["排序保持_10vs100_逐维Spearman最小"], 3) == 0.109 and
      dj["排序保持_最差维"] == "coriander",
      "E.2 OAVref 三层 0.782/0.919/0.109（coriander）（Q1-14~17）")
check(round(dj["平均等级差异率"], 3) == 0.765 and round(dj["差异率中位"], 1) == 1.0,
      "E.2 平均等级差异率 0.765、中位 1.0（Q1-12/13）")
e2_rows = [
    r"维度间结构相关（化学锚维，绝对水平层） & 0.782 \\",
    r"逐维 Spearman 中位（排序保持层） & 0.919 \\",
    r"逐维 Spearman 最小（最弱层，coriander） & 0.109 \\",
    r"平均等级差异率（中位 1.0） & 0.765 \\",
]
tabE2 = small_table(r"锚点 OAV$_{\mathrm{ref}}$ 10$\to$100 两档保持度（面板 (b)；逐维明细见附录 B.5）",
                    "tab:appE2", "p{11.4cm}c", ["保持度指标", "值"], e2_rows)

# ---- E.3 λ 分档 ----
e3_rows = [r"$\lambda=0.5$ & 4 & 4 & 是 \\",
           r"$\lambda=0.7$ & 9 & 9 & 是 \\",
           r"$\lambda=0.85$ & 9 & 9 & 是 \\",
           r"\midrule \textbf{合计} & \textbf{22} & \textbf{22} & 是 \\",
           r"\multicolumn{4}{p{11.0cm}}{\footnotesize 注：全部风格 lam\_used = lam\_default、重试 0、未调档（Q3-05）。}\\",
           ]
tabE3 = small_table(r"收缩 $\lambda$ 分档缺省过门（面板 (c)；分档规则按风格样本量 $n_g$）",
                    "tab:appE3", "lccc",
                    [r"$\lambda$ 档", "覆盖风格数", "过门数", "缺省即过"],
                    e3_rows)

# ---- E.4 Jaccard ----
jp, jpost = q2j["jaccard_pre"], q2j["jaccard_post"]
PAIRS = ["EN~MDI", "EN~PERM", "MDI~PERM"]
check([round(jp[p], 3) for p in PAIRS] == [0.172, 0.15, 0.688] and
      [round(jpost[p], 3) for p in PAIRS] == [0.238, 0.238, 0.682],
      "E.4 Jaccard 前/后 = 0.172→0.238、0.15→0.238、0.688→0.682（Q2-20/21）")
PAIR_CN = {"EN~MDI": r"弹性网 $\sim$ MDI", "EN~PERM": r"弹性网 $\sim$ PERM",
           "MDI~PERM": r"MDI $\sim$ PERM"}
e4_rows = [f"{PAIR_CN[p]} & {fmt(jp[p], 3)} & {fmt(jpost[p], 3)} \\\\" for p in PAIRS]
tabE4 = small_table(r"方法间 Top-3 Jaccard 去共线前后（面板 (d)；F3\_Jaccard.csv 同值双源）",
                    "tab:appE4", "lcc", ["方法对", "去共线前", "去共线后"], e4_rows)

# ---- E.5 t2n 阈值 ----
th = sorted(float(x) for x in t2n["threshold"])
check(th == [0.035, 0.05, 0.1] and bool(t2n["strict_ok_all"].all()),
      "E.5 t2n 阈值三档全部 strict_ok（底表 §3.5）")
e5_rows = [f"{t:g} & 44/44 & 是 \\\\" for t in th]
tabE5 = small_table(r"t2n 文献阈值三档下的缺陷约束严格口径（面板 (e)；约束项 = 11 款 $\times$ 4 化合物）",
                    "tab:appE5", "ccl",
                    ["阈值档", "严格口径达标", "达标"], e5_rows)

# ---- E.6 节点口径 ----
check((subg["nodes"], subg["edges"], subg["n_comm"], subg["n_reps"]) == (217, 1484, 45, 113),
      "E.6 子图 节点/边/社区/代表 = 217/1484/45/113（Q2-27~30）")
check(q2j["n_communities"] == 46 and q2j["n_reps"] == 119 and
      q2j["tau_stats"]["0.4"]["edges"] == 1571,
      "E.6 全口径 社区/代表/边 = 46/119/1571（Q2-08/09/10）")
e6_rows = [
    r"节点数 & 231 & 217 \\",
    r"边数 & 1571 & 1484 \\",
    r"社区数 & 46 & 45 \\",
    r"代表数 & 119 & 113 \\",
    r"\midrule \multicolumn{3}{p{11.0cm}}{\footnotesize Top-1 更替 37 维 = 口径必然 27（主口径 Top-1 为被剔除节点）+ 排序敏感 10（$37-27$）。}\\",
]
tabE6 = small_table(r"节点口径对照全表（面板 (f)；全口径 231 混编节点对 217 纯化合物子图）",
                    "tab:appE6", "lcc", ["指标", "全口径（231 节点）", r"纯化合物子图（217 节点）"],
                    e6_rows)

# ---- E.7 锚定 ρ 风格内对照 ----
check(len(withrho) == 9 and bool(withrho["sign_keep"].all()) and
      abs(withrho["rho_within"].median() - 0.329) < 1e-9,
      "E.7 风格内 9/9 方向保持、ρ 中位 0.329（底表 §1.5）")
w = withrho.set_index("dim")
check(abs(w.loc["bitternes", "rho_within"] - 0.426) < 1e-9 and
      abs(w.loc["alcohol", "rho_within"] - 0.520) < 1e-9,
      "E.7 bitternes 0.426 / alcohol 0.520（底表 §1.5 逐维值）")
e7_rows = []
for dim in w.index:
    e7_rows.append(f"{esc(dim)} & {esc(w.loc[dim, 'compound'])} & "
                   f"{fmt(w.loc[dim, 'rho_total'])} & {fmt(w.loc[dim, 'rho_within'], 3)} & "
                   f"{'是' if w.loc[dim, 'sign_keep'] else '否'} \\\\")
tabE7 = small_table(r"锚定 $\rho$ 全样本/风格内对照（9 个语义直锚；6.csv 风格内符号保持 1573/2200 = 71.5\%）",
                    "tab:appE7", "llccc",
                    ["感官维度", "锚定化合物", r"$\rho$ 全样本", r"$\rho$ 风格内", "方向保持"],
                    e7_rows)

# =====================================================================
print("[6/6] 附录 F：环境/种子/日志；G：核心代码摘录")
# ---- F.1 环境表 ----
EXPECT_REQ = ["pandas==3.1.0", "numpy==2.5.4", "openpyxl==3.1.5", "scipy==1.18.1",
              "scikit-learn==1.9.1", "networkx==3.7", "igraph==1.0.0",
              "leidenalg==0.12.0", "joblib==1.6.0", "matplotlib==3.10.*"]
check(req == EXPECT_REQ, "F.1 requirements.txt 逐项与底表 §4 一致（10 项）")
f1_rows = []
for ln in req:
    pkg, ver = ln.split("==")
    f1_rows.append(f"{esc(pkg)} & {esc(ver)} \\\\")
tabF1 = small_table(r"实测环境（requirements.txt 逐项；Python 3.12，run.sh 头注）",
                    "tab:appF1", "ll", ["依赖包", "版本"], f1_rows)

# ---- F 种子与 bootstrap 断言（源码提取，不引入正文数字） ----
common_src = open(os.path.join(SRCD, "common.py"), encoding="utf-8").read()
q2_src = open(os.path.join(SRCD, "q2_pipeline.py"), encoding="utf-8").read()
q3_src = open(os.path.join(SRCD, "q3_pipeline.py"), encoding="utf-8").read()
run_src = open(os.path.join(CODE, "run.sh"), encoding="utf-8").read()
figab_src = open(os.path.join(HERE, "make_figA_figB.py"), encoding="utf-8").read()
m = re.search(r"MASTER_SEED\s*=\s*(\d+)", common_src)
check(m is not None and m.group(1) == "42", "F 种子规则 MASTER_SEED=42（common.py）")
check(bool(re.search(r"return MASTER_SEED \+ 1000 \* exp_id \+ sub", common_src)),
      "F 派生种子 seed=42+1000×实验号+子序号（common.py::seed_of）")
m = re.search(r"^BOOT\s*=\s*(\d+)", q2_src, re.M)
check(m is not None and m.group(1) == "500", "F bootstrap 500 次（q2_pipeline.py::BOOT）")
check(len(logs) == 16 and "q3_pipeline.log" in logs and "q1_pipeline.log" in logs
      and "q2_subgraph.log" in logs,
      f"F 日志件 16 个（工作/logs 实测 {len(logs)} 个）")
check("q1_pipeline" in run_src and "figures_deepen" in run_src,
      "F run.sh 七段串行流程完整")
check("A_灵敏度全景.csv" in figab_src and "B_结构保真散点.csv" in figab_src,
      "F 新制图契约件名（make_figA_figB.py）")


def extract_func(src, name):
    """从源码提取顶层 def name(...) 函数全文（至下一个顶层 def/常量赋值或文件尾）。"""
    pat = re.compile(r"^def " + name + r"\(.*?(?=^def |^[A-Za-z_]+ = |^[A-Z_]+ = |\Z)",
                     re.S | re.M)
    m = re.search(pat, src)
    if m is None:
        raise AssertionError("函数提取失败：" + name)
    return m.group(0).rstrip() + "\n"


g1_code = extract_func(common_src, "feature_space") + "\n" + \
    extract_func(common_src, "oav_series")
# 文档字符串中的希腊字母 λ：listings 等宽字体无此字形（xeCJK 下 literate 亦不拦截），
# 以 ASCII "lambda" 记——仅注释文字，代码逻辑与源文件逐行一致（appendix G 节有注）。
g2_code = extract_func(q3_src, "copula_sample") + "\n" + \
    extract_func(q3_src, "nn_ratio") + "\n" + \
    extract_func(q3_src, "generate_style_tuned").replace("λ", "lambda")
check("def feature_space" in g1_code and "def oav_series" in g1_code and
      "def copula_sample" in g2_code and "def nn_ratio" in g2_code and
      "def generate_style_tuned" in g2_code, "G 两段代码摘录提取完整")
log_n = len(logs)

# =====================================================================
# appendix.tex 模板（引导行文 + 占位符；表体由上方片段内嵌）
# =====================================================================
TEMPLATE = r"""% ==================== 附录 ====================
% 本文件由 论文v4_全流程/code/make_appendix_tables.py 程序化生成（勿手改表内数值；
% 改动请改脚本后复跑）。拼装方式：表体在导出时内嵌（同内容逐表副本见 tables_gen/）。
% 合稿位置：\end{thebibliography} 之后、\end{document} 之前。
% 依赖宏包（基线模板版 preamble 均已含）：booktabs、longtable、float、listings。
\appendix

\section{附录：数据考据与预处理细节}
\label{app:data}

{\sloppy
本附录汇集正文各章下沉的数据考据与预处理细节：A.1 为 \ref{sec:preprocess} 节八处口径澄清的全表（三处直接改变建模设计、五处一并说明），A.2--A.3 为缺失与哨兵值处理的逐列明细与说明，A.4--A.5 为量纲字典类别汇总与命名映射复核。本附录各表由 \texttt{论文v4\_全流程/}\allowbreak\texttt{code/}\allowbreak\texttt{make\_appendix\_tables.py} 从落盘件（附件原件只读实测、\texttt{results/figures\_data}、\texttt{data\_derived}）程序化导出，表内关键数值在导出时逐项断言核对，与正文数字同源。\par}

\subsection{口径澄清八处全表}
表~\ref{tab:appA1} 给出八处口径的完整清单：其中第 1、2、3、6、7 行直接改变建模设计（样本全集、Spearman 建图与复现口径、协议定义来源、理化量纲还原、无真值立场），第 4、5、8 行为 6.csv/7.csv/8.xlsx 的实测口径。每行的"附件实测"均由脚本对附件原件或复现证明件程序化核对（sheet 数、矩阵形状、行列数、复算偏差、空白协议、检出限指纹列数）。

<<TAB_A1>>

\subsection{1.csv 的 73 个缺失逐列明细}
1.csv 的 73 个缺失集中于 9 列（表~\ref{tab:appA2}），与 1.csv 原件逐列实测及 \texttt{figures\_data/F1a} 双源一致。处理规则为细风格组内中位数插补（重跑管线统一规则）；考据阶段另确认其中 54 个原始浓度单元格可由 8.xlsx 校准集同源回补（双缺为 0），该回补次序在管线中以同一插补规则落地。

<<TAB_A2>>

\subsection{7.csv 结构性缺失与 CO$_2$ 哨兵值说明}
7.csv 的 750 个缺失全部为三个 palate 列（palate\_acetaldehyde、palate\_acetate、palate\_dentist）整列 100\% 缺失（$3\times250$），且在全部 22 个细风格上缺失率一致，属结构性缺失（变量级 missing by design）而非随机缺失——同属性的 aroma/taste 模态对该三属性完整无缺，缺失源于评论语料挖掘流程中该模态词条未达抽取门槛。处理政策为"披露式整列排除"：三列不参与建模、不作任何插补（该表为标准化得分，NaN$\to$0 会把"从未被提及"伪装为"恰好处于样本均值"），同属性信息由 aroma/taste 双模态保留。CO$_2$.PSI. 列无 NaN 但含 39 个哨兵值 $-0.231$（恰为次小实测值 1.175 PSI 的一半，即数据集作者对 39 个缺失测量做 half-min 型填补后取 $\log_{10}$ 存入），按"保留入模 + 敏感性披露"处理。缺失定位与处理政策的完整论证见附件 \texttt{data\_derived/7csv\_NaN处理报告}。

\subsection{量纲字典类别汇总}
表~\ref{tab:appA4} 为 231 特征列的量纲类别汇总：四类计数与 146 列检出限指纹命中（$-1.824=\log_{10}0.015$ 的删失指纹）。231 行全量明细（逐列的量纲类别、原始单位、换算规则、证据来源、使用规约与对账明细）见附件 \texttt{data\_derived/量纲字典-正式版.csv}，按版面预算不整表入册。

<<TAB_A4>>

\subsection{命名映射复核}
2.csv 的 231 个节点对 1.csv 特征列的命名映射经 Spearman 偏差自动验证器逐条复核：用 1.csv 给定值重算的每一行与 2.csv 对应行逐格比较，231/231 全部关闭、零修正（逐行最大偏差 $\sim10^{-16}$，机器精度）。其中 10 条 fuzzy 条目（E/Z 立体异构体命名转换）经全列扫描排他性检验确认——映射列以机器精度偏差胜出，次优候选列偏差 0.14--0.57，相差 12--15 个数量级，排他性确凿。终版映射随附件 \texttt{data\_derived/命名映射-终版.csv} 交付，6.csv 的 44 个化合物行名沿用同一映射体系。

\section{附录：问题一补充表}
\label{app:q1}

本附录汇集问题一的六张补充表与协议补全口径：B.1 语义直锚 9 维全表、B.2 锚定分级 50 维全表、B.3 验证族全表、B.4 双轨对照 50 维、B.5 OAV$_{\mathrm{ref}}$ 敏感性 25 维逐维明细、B.6 等级分布分锚、B.7 协议 52 维中两维的降置信补全。表体由 \texttt{results/}（含 \texttt{figures\_data/}）程序化导出，锚点值（alcohol $\rho=0.817$、orange CI 0.166--0.404、0 级合计 2109 等）在导出时逐项断言。

\subsection{语义直锚 9 维全表}
语义直锚指以官方阈值档 1 或文献阈值档 2 直接锚定的 9 个维度（表~\ref{tab:appB1}）；$\rho$ 为全样本 Spearman，置信区间为 bootstrap 95\%。9 个区间均不含零且下界为正，全样本 $\rho$ 中位 0.354。

<<TAB_B1>>

\subsection{锚定分级 50 维全表}
表~\ref{tab:appB2} 为全部 50 维的锚定分级：化学锚 25 维、统计锚 25 维；化学锚中语义直锚 9 维、类 OAV blend 锚 16 维（官方档 1 类聚合），其余 25 维统计兜底。分级按预注册阈值 $\rho\ge0.30$ 为一级、$0.10\le\rho<0.30$ 为二级；统计兜底行无化学锚定，$\rho$ 与分级留空、只报统计锚位置 $\mu$。

<<TAB_B2>>

\subsection{验证族全表}
表~\ref{tab:appB3} 为 \ref{sec:q1-result} 节验证族的完整数值版（六项）。

<<TAB_B3>>

\subsection{双轨对照 50 维}
表~\ref{tab:appB4} 为直通轨（真实 $Z$ 直接标定）与重建轨（层0 重建 $\hat Z$ 标定）的逐维一致性对照：$\rho$ 为两轨连续分的 Spearman 相关，平均绝对差为两轨连续分之差的样本均值；全维 $\rho$ 中位 0.494（化学锚维 0.596、统计锚维 0.468），用于量化锚定分级对层0 重建质量的依赖。

<<TAB_B4>>

\subsection{OAV$_{\mathrm{ref}}$ 敏感性 25 维逐维明细}
表~\ref{tab:appB5} 为锚点当量从 10 提到 100 两档全重算的 25 个化学锚维逐维值，对应图~\ref{fig:sens-forest} 面板 (b) 与图~\ref{fig:grade-dist}(b) 的数据源；三层汇总值见附录 E.2。

<<TAB_B5>>

\subsection{等级分布分锚}
表~\ref{tab:appB6} 为 250$\times$50 = 12500 个交付单元的等级分布，按主锚（化学/统计）分列；七项合计恰为 12500。

<<TAB_B6>>

\subsection{协议 52 维的降置信补全口径}
协议 52 维中 A/F\_acetaldehyde 两维在 4.csv 与 summary 中均无感官观测列，以纯化学锚定降置信补全（表~\ref{tab:appB7}）：等级取锚定当量、区间取 OAV$_{\mathrm{ref}}$ 10/100 两档敏感性包络，交付件（\texttt{results/问题1\_连续分与区间.csv}）中以置信标注列显式区分，250 行全覆盖。

<<TAB_B7>>

\section{附录：问题二补充表}
\label{app:q2}

本附录汇集问题二的三组补充表：C.1 为 50 维 Top-3 全表（含回簇展开与 500 次 bootstrap 入选频率），C.2 为负强相关对样例，C.3 为化合物子图敏感性 37 维 Top-1 更替明细。表体由 \texttt{results/问题2\_*.csv} 程序化导出。

\subsection{问题二 50 维 Top-3 完整清单}
\label{app:top3}
表~\ref{tab:appC1a} 为 50 个感官维度的 Top-3 关键因素（三法 Borda 定档；汇总列与理化参数以原始列名呈现，其量纲类别与使用规约见附录 A.4）。回簇展开（各代表所在社区的簇内机制成员及载荷）与 bootstrap 入选频率见表~\ref{tab:appC1b}（50 维 $\times$ 3 名次 = 150 行；回簇展开仅对社区内存在强相关成员的代表给出，其余记"--"）。

<<TAB_C1A>>

<<TAB_C1B>>

\subsection{负强相关对样例}
建图阈值 $\tau=0.4$ 下未入图的 89 对强负相关（$\rho\le-0.4$）按披露清单交付，不影响正边社区构成；表~\ref{tab:appC2} 列出其中最强 12 对（全表 89 对随附件 \texttt{results/问题2\_负强对披露.csv}）。

<<TAB_C2>>

\subsection{化合物子图敏感性：37 维 Top-1 更替明细}
表~\ref{tab:appC3} 为 \ref{sec:sens} 节节点口径敏感性的逐维明细：剔除 14 个非单分子节点后全流程重算，50 维中 37 维 Top-1 发生更替——其中 27 维属口径必然（主口径 Top-1 本为被剔除的理化/汇总节点），其余 10 维属排序敏感（$37-27$）。

<<TAB_C3>>

\section{附录：问题三补充表}
\label{app:q3}

本附录汇集问题三的四张补充表：D.1 相关结构保真 8 风格全表、D.2 四件套 22 风格全表、D.3 迁移 11 款逐款距离与缺陷化合物级 44 项对照明细、D.4 质量门覆盖 22 风格明细。除 D.1 为重跑对账中的豁免侧线件（无产生脚本、结果不随重跑变化，随附件交付）外，其余表体由 \texttt{results/}（含 \texttt{figures\_data/}）程序化导出。

\subsection{相关结构保真 8 风格全表}
表~\ref{tab:appD1} 为图~\ref{fig:fidelity}（结构保真散点）的数据表：8 个样本量 $\ge12$ 的风格，copula 保持值范围 0.234--0.573，两条参照基线全部落在 $-0.015$--$0.009$ 的窄带内，真实对真实参照全为 1。

<<TAB_D1>>

\subsection{四件套 22 风格全表}
表~\ref{tab:appD2} 为 22 风格的 NN 判别比、MMD 置换检验 $p$（1000 次置换）与逐列 KS 中位全表：NN 比 $[0.611,1.178]$、$p$ 最小 0.2887（Flanders old brown）、22/22 全部 KS 中位低于各自真实对真实基准；与图~\ref{fig:quality-gate} 配套。

<<TAB_D2>>

\subsection{迁移 11 款逐款距离明细}
表~\ref{tab:appD3} 为 \ref{sec:q3-result} 节迁移有效性基准的逐款明细：4 款可行集筛选直接命中、7 款投影精修；三组距离的中位 22.92/14.24/22.72，逐款中 10/11 满足"迁移谱比源配方更靠近目标质心"（唯一反例 beer 119：25.66 对 19.41）。表~\ref{tab:appD3b} 为"缺陷不恶化"承诺的化合物级逐项对照（11 款 $\times$ 4 化合物 = 44 项，与图~\ref{fig:transfer-oav} 同源）：迁移后浓度全部不高于源浓度，即 \ref{sec:conclusion} 节"化合物级 44/44"的逐项承载。

<<TAB_D3>>

<<TAB_D3B>>

\subsection{质量门覆盖 22 风格明细}
表~\ref{tab:appD4} 为图~\ref{fig:quality-gate}(a) 的数据表：22/22 过门，$\lambda$ 分档缺省（0.5/0.7/0.85 覆盖 4/9/9 风格）全部免调档、免重试。

<<TAB_D4>>

\section{附录：灵敏度逐参数数值全表}
\label{app:sens}

本附录为图~\ref{fig:sens-forest} 六面板的数值版：E.1--E.6 依次对应面板 (a)--(f)（$\tau$ / OAV$_{\mathrm{ref}}$ / $\lambda$ / Jaccard / t2n / 节点口径），E.7 为 \ref{sec:q1-result} 节锚定 $\rho$ 风格内复核的全数值表。各表数据源与图一致（\texttt{results/} 各汇总 json 与 csv）；OAV$_{\mathrm{ref}}$ 逐维 25 维版见附录 B.5。

\subsection*{E.1 图阈值 $\tau$}

<<TAB_E1>>

\subsection*{E.2 锚点 OAV$_{\mathrm{ref}}$ 两档保持度}

<<TAB_E2>>

\subsection*{E.3 收缩 $\lambda$ 分档}

<<TAB_E3>>

\subsection*{E.4 方法间 Jaccard}

<<TAB_E4>>

\subsection*{E.5 t2n 阈值三档}

<<TAB_E5>>

\subsection*{E.6 节点口径对照}

<<TAB_E6>>

\subsection*{E.7 锚定 $\rho$ 全样本/风格内对照}

<<TAB_E7>>

\section{附录：交付物与复现审计}
\label{app:audit}
\sloppy  % 本节 \texttt 长文件名/命令行 token 较多，放宽断行（G 节代码不受影响）

\textbf{环境}：全部计算使用 Python 3.12，第三方依赖与附件 \texttt{code/requirements.txt} 逐项一致（表~\ref{tab:appF1}，2026 年 10 月实测环境）。

<<TAB_F1>>

\textbf{种子规则}：随机性全部固定种子——全局种子 42（\texttt{common.py} MASTER\_SEED），派生规则 \texttt{seed = 42 + 1000$\times$实验号 + 子序号}（\texttt{common.py::seed\_of}）；问题二三法重要性评估的 bootstrap 为 500 次（实验号 2/3），问题一置信区间、问题三画像与 MMD 置换检验等各实验号取值见源码注释；同一种子下重跑结果逐位一致。

\textbf{一键复现与日志指引}：\texttt{cd code \&\& bash run.sh} 七段串行（q1\_pipeline $\to$ q1\_card\_delivery $\to$ q1\_deepen $\to$ q2\_pipeline $\to$ q3\_pipeline $\to$ figures\_export $\to$ figures\_deepen），产出 \texttt{results/} 三问交付物与 \texttt{results/figures\_data/}；含断点检查点，中断可续跑。各模块日志随附件 \texttt{logs/} 交付（共 <<F_LOGN>> 件：八个主模块日志 q1\_pipeline.log、q1\_card\_delivery.log、q1\_deepen.log、q2\_pipeline.log、q2\_subgraph.log、q3\_pipeline.log、figures\_export.log、figures\_deepen.log，以及调参加载、审查脚本等辅助日志），复现证明、$\lambda$ 分档与派生汇总列恒等式重建 $R^2$（0.9861--0.9979）等关键行均可从中检索；各模块耗时以日志时间戳为准，本文不引总时长数字。

\textbf{新制图复跑}：图~\ref{fig:sens-forest} 与图~\ref{fig:fidelity} 由 \texttt{论文v4\_全流程/}\allowbreak\texttt{code/}\allowbreak\texttt{make\_figA\_figB.py} 生成（仓库根目录执行 \texttt{python} \texttt{论文v4\_全流程/}\allowbreak\texttt{code/}\allowbreak\texttt{make\_figA\_figB.py}），数据全部来自落盘件，图内数值渲染前逐项断言核对，并同步导出数据契约件（\texttt{figures\_data/A\_灵敏度全景.csv}、\texttt{B\_结构保真散点.csv}）。

\section{附录：核心代码}
\label{app:code}

以下两段为本方法核心实现的节选，摘自重跑版 \texttt{code/src/common.py} 与 \texttt{code/src/q3\_pipeline.py}（与附件 zip 一致）。v3 基座所引 \texttt{feature\_space}/\allowbreak \texttt{oav\_series} 在重跑版中重构为量纲字典逐行分型驱动（并补整组缺失兜底），\texttt{copula\_sample} 重构为秩--正态得分函数化实现，数学含义不变，此处以重跑版为准。

\fussy

\subsection{量纲字典驱动的规范特征空间与 OAV 管线（节选）}
\begin{lstlisting}
<<G1_CODE>>
\end{lstlisting}

\subsection{风格条件 Gaussian copula 采样与质量门（节选）}
门判据在主流程内联执行：NN 判别比 $\in[0.45,2.0]$、逐列 KS $p\ge0.05$ 占比 $\ge80\%$、化学有效（\texttt{q3\_pipeline.py::main}）；以下节选采样、判别比与门驱动 $\lambda$ 选择三个函数（文档字符串中的 $\lambda$ 以 lambda 记，系列表环境字体不含希腊字母所致；仅注释文字，代码逻辑与源文件一致）。
\begin{lstlisting}
<<G2_CODE>>
\end{lstlisting}
"""

# ---- 占位符替换并写出 appendix.tex ----
print("[assemble] 拼装 appendix.tex")
out = TEMPLATE
for key, frag in [("TAB_A1", tabA1), ("TAB_A2", tabA2), ("TAB_A4", tabA4),
                  ("TAB_B1", tabB1), ("TAB_B2", tabB2), ("TAB_B3", tabB3),
                  ("TAB_B4", tabB4), ("TAB_B5", tabB5), ("TAB_B6", tabB6),
                  ("TAB_B7", tabB7), ("TAB_C1A", tabC1A), ("TAB_C1B", tabC1B),
                  ("TAB_C2", tabC2), ("TAB_C3", tabC3), ("TAB_D1", tabD1),
                  ("TAB_D2", tabD2), ("TAB_D3", tabD3), ("TAB_D3B", tabD3B),
                  ("TAB_D4", tabD4),
                  ("TAB_E1", tabE1), ("TAB_E2", tabE2), ("TAB_E3", tabE3),
                  ("TAB_E4", tabE4), ("TAB_E5", tabE5), ("TAB_E6", tabE6),
                  ("TAB_E7", tabE7), ("TAB_F1", tabF1),
                  ("G1_CODE", g1_code.rstrip()), ("G2_CODE", g2_code.rstrip()),
                  ("F_LOGN", str(log_n))]:
    ph = "<<" + key + ">>"
    assert ph in out, "模板缺少占位符：" + key
    out = out.replace(ph, frag)
    if key != "F_LOGN":
        save_frag(key.lower(), frag)

assert "<<" not in out, "模板仍残留占位符"
assert "2.5--3.5" not in out and "2.5–3.5" not in out, "禁写总时长数字（待溯源④）"
wr(APPX, out)
n_lines = out.count("\n") + 1
print(f"\nappendix.tex 已写出：{APPX}")
print(f"行数：{n_lines}；表体片段 {len(FRAG)} 个 -> {OUTD}")
print(f"锚点断言 {len(CHECKS)} 项全部通过：{all(CHECKS)}")
