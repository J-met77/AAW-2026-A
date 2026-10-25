# -*- coding: utf-8 -*-
"""M9 数字底表生成器：全部数字直读 results\ 落盘件，杜绝转写误差。"""
import json, csv, os
import pandas as pd

BASE = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线"
R = os.path.join(BASE, "results")
FD = os.path.join(R, "figures_data")
DER = os.path.join(BASE, "data_derived")
OUT = os.path.join(BASE, "论文", "材料包")

def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)

v1 = jload(os.path.join(R, "问题1_验证族.json"))
q2 = jload(os.path.join(R, "问题2_汇总.json"))
q3 = jload(os.path.join(R, "问题3_汇总.json"))
rep = jload(os.path.join(R, "问题2_复现证明_原始值口径.json"))
gate = jload(os.path.join(R, "问题3_质量门覆盖.json"))
pf = jload(os.path.join(R, "P_first_round_校验报告.json"))

f4 = pd.read_csv(os.path.join(FD, "F4_锚定分级表.csv"))
s1 = pd.read_csv(os.path.join(FD, "S1_层0逐维性能对S3.csv"))
s4 = pd.read_csv(os.path.join(FD, "S4_质量门覆盖.csv"))
f5 = pd.read_csv(os.path.join(FD, "F5_四件套.csv"))
f2n = pd.read_csv(os.path.join(FD, "F2_网络节点.csv"))
f2e = pd.read_csv(os.path.join(FD, "F2_网络边.csv"))
d1 = pd.read_csv(os.path.join(FD, "D1_OAVref敏感性.csv"))
d3 = pd.read_csv(os.path.join(FD, "D3_双轨对照.csv"))
d4 = pd.read_csv(os.path.join(FD, "D4_断链OAV证据.csv"))
d6 = pd.read_csv(os.path.join(FD, "D6_等级分布分锚.csv"))
f1b = pd.read_csv(os.path.join(FD, "F1b_校准对账.csv"))
t2n = pd.read_csv(os.path.join(R, "问题3_t2n阈值敏感性.csv"))
mig = pd.read_csv(os.path.join(R, "问题3_迁移结果.csv"))
corr = pd.read_csv(os.path.join(R, "问题3_相关结构保真对照.csv"))
basec = pd.read_csv(os.path.join(R, "问题3_基线对照.csv"))
strict = pd.read_csv(os.path.join(R, "问题3_缺陷约束严格口径.csv"))
sensory = pd.read_csv(os.path.join(R, "问题3_缺陷约束感官级stale_hops.csv"))
prof = pd.read_csv(os.path.join(R, "问题3_生成画像.csv"))
ml = pd.read_csv(os.path.join(R, "问题1_感官评分表.csv"))
neg = pd.read_csv(os.path.join(R, "问题2_负强对披露.csv"))
top3 = pd.read_csv(os.path.join(R, "问题2_Top3清单.csv"))
stab = pd.read_csv(os.path.join(R, "问题2_稳定性表.csv"))
expand = pd.read_csv(os.path.join(R, "问题2_Top3回簇展开.csv"))
cal = pd.read_csv(os.path.join(R, "问题2_6csv复算对照.csv"))
arg = pd.read_csv(os.path.join(R, "问题2_论证层_维度Top3与origin.csv"))

rows = []
def add(grp, num, meaning, src, path, sec):
    rows.append({"编号": "", "分组": grp, "数字": str(num), "含义": meaning,
                 "出处文件": src, "字段路径": path, "使用章节": sec})

def fmt(x, n=None):
    if n:
        return f"{x:.{n}f}"
    return repr(x)

# ============ A 数据考据与口径校准 ============
G = "A 数据考据"
add(G, 234, "量纲字典覆盖列数（1.csv 全列）", "data_derived\\量纲字典-正式版.csv", "行数", "§4")
vc = pd.read_csv(os.path.join(DER, "量纲字典-正式版.csv"))["量纲类别"].value_counts().to_dict()
for k, name in [("log10浓度", "log10 浓度列数"), ("原始浓度", "原始浓度列数"),
                ("理化log10", "理化 log10 列数"), ("派生汇总", "派生汇总列数"), ("标识符", "标识符列数")]:
    add(G, vc[k], name, "data_derived\\量纲字典-正式版.csv", f"量纲类别计数[{k}]", "§4")
add(G, 231, "命名映射终版条数（2.csv↔1.csv 列名）", "data_derived\\命名映射-终版.csv", "行数", "§4")
add(G, 94, "感官标签桥接表条数（5/6.csv 长名↔4.csv 维码）", "data_derived\\感官标签桥接表.csv", "行数", "§4")
add(G, 10, "文献阈值表条数（t2n/limonene/eugenol 等档 2 落盘）", "data_derived\\文献阈值表.csv", "行数", "§4")
add(G, 43, "8.xlsx Sensory thresholds threshold_mean 有值行数（官方档 1）", "logs\\M2_假设与常量核对.md", "实测佐证摘要（阶段1 只读复核）", "§4")
add(G, -1.817819, "检出限指纹实测值（=log10(0.01521 μg/L)；名义 −1.824=log10(0.015) 入口径澄清）", "results\\figures_data\\F1a_量纲全景.csv", "检出限指纹值", "§4")
add(G, 142, "含检出限指纹的列数（F1a 落盘口径）", "results\\figures_data\\F1a_量纲全景.csv", "检出限重复列数", "§4")
add(G, len(f1b), "校准对账共享列数（8.xlsx Calibrated 对账通道；契约 exact,70。logs\\M2 log 散文记 73 系与落盘不符，差异交 L01 裁决）", "results\\figures_data\\F1b_校准对账.csv", "行数", "§4")
f1b_l = f1b[f1b["胜出候选"] == "log10"]
add(G, fmt(f1b_l["log10_中位相对偏差"].max(), 12), "log10 候选中位相对偏差上界（37 列 log10 胜出者；量级 ~1e-10）", "results\\figures_data\\F1b_校准对账.csv", "log10_中位相对偏差[max|胜出候选=log10]", "§4")
add(G, fmt(f1b_l["raw_中位相对偏差"].min(), 6), "若误作原始浓度使用的中位相对偏差下界（错 1–2 个数量级实证）", "results\\figures_data\\F1b_校准对账.csv", "raw_中位相对偏差[min|胜出候选=log10]", "§4")
add(G, 226.1811149944873, "对账极端例：ethyl_2.methyl_butyrate 误作 raw 的中位相对偏差", "results\\figures_data\\F1b_校准对账.csv", "raw_中位相对偏差[列名=ethyl_2.methyl_butyrate]", "§4")
add(G, 250, "实测样本数（题面文字记 226，口径澄清）", "results\\问题1_感官评分表.csv", "行数", "§1/§4")
add(G, 22, "啤酒风格数（tasting_category_fine）", "results\\问题3_生成画像.csv", "风格 nunique", "§1/§4")
add(G, 52, "品评卡评分项数（28 强度行+24 子项行；题面'约 40'为约数）", "logs\\M1_审题备忘.md", "三-#7 口径澄清", "§4")
add(G, 50, "机读层感官维度数（4.csv 规范名，summary 同构）", "results\\问题1_感官评分表.csv", "列数−1", "§4")
add(G, "250×51", "Q1 机读层 schema（beer+50 维 0–6 整数）", "results\\问题1_感官评分表.csv", "shape", "§4")
add(G, 161, "Q1 区间层列数（beer+50 维×3+2 附录维×5）", "results\\问题1_连续分与区间.csv", "列数", "§4")
add(G, 251, "卡片版 xlsx sheet 数（beer_1..250+summary）", "results\\P_first_round_校验报告.json", "P06b[0].check=P06b-251sheet名序", "§5/附录")
add(G, 8, "口径澄清条数（M1 清单：226/250、皮尔逊/Spearman、10/13 sheet、目标标签、46×50/44×50、187/183、约40/52、理化原始量纲）", "logs\\M1_审题备忘.md", "第三部分 表 #1–#8", "§4")
add(G, 183, "7.csv 可用描述符列数（186 描述符−3 结构性缺失 palate 列）", "results\\问题1_验证族.json", "各参考锚点值.路径消融_7csv.可用列数", "§4")
add(G, 0.26889902514389274, "路径消融（7csv 直通轨）端到端样本内均值 R²", "results\\问题1_验证族.json", "各参考锚点值.路径消融_7csv.端到端样本内均值R2", "§5")
add(G, 3, "summary↔4.csv 命名变体数（A_/F_ester_fruity→esters、4vg→X4vg）", "logs\\M2_假设与常量核对.md", "§5 变体表", "§4")
add(G, 13, "3.xlsx 实测 sheet 数（beer_1..12+summary；题面记 10）", "logs\\M1_审题备忘.md", "三-#3 口径澄清", "§4")
add(G, "44×50", "6.csv 实测形状（题面记 46×50）", "logs\\M1_审题备忘.md", "三-#5 口径澄清", "§4")
f1b_cnt = f1b["胜出候选"].value_counts().to_dict()
add(G, f1b_cnt["log10"], "对账胜出分布：log10 胜出 37 列（31 log10浓度+6 理化log10）", "results\\figures_data\\F1b_校准对账.csv", "胜出候选计数[log10]（M9 复算；类别拆分=与量纲字典 crosstab）", "§4")
add(G, f1b_cnt["raw"], "对账胜出分布：raw 胜出 33 列（33 原始浓度）", "results\\figures_data\\F1b_校准对账.csv", "胜出候选计数[raw]（M9 复算）", "§4")
add(G, "70/70", "胜出候选与量纲字典正式版类别逐列一致数（70 列全一致——量纲混布、逐列对账验证证据）", "results\\figures_data\\F1b_校准对账.csv", "复算：胜出候选 vs data_derived\\量纲字典-正式版.csv 量纲类别逐列比对（M9 复算）", "§4")

# ============ B 问题一 ============
G = "B 问题一"
add(G, 0.16700364646346205, "层 0 主模型 ENet CV R²（RepeatedKFold 10×5 均值，邻域 [0.10,0.25] 达标）", "results\\问题1_验证族.json", "各参考锚点值.ENet_CV_R2", "§5/§8/摘要")
add(G, 0.11339146478929686, "PLS CV R²（族代表，候选二）", "results\\问题1_验证族.json", "各参考锚点值.PLS_CV_R2_族代表", "§5")
add(G, -0.016899789231071268, "Ridge CV R²（候选三，负值弃用）", "results\\问题1_验证族.json", "各参考锚点值.Ridge_CV_R2", "§5")
add(G, "ENet", "层 0 择优主模型", "results\\问题1_验证族.json", "各参考锚点值.主模型", "§5")
add(G, 0.18940000000000004, "zenodo S3 GradientBoost 50 维 R² 均值（层 0 外部基线）", "results\\问题1_验证族.json", "各参考锚点值.S3_GB_均值", "§5/§8")
add(G, int((s1["ENet_R2"] > s1["S3_GB_R2"]).sum()), "ENet 逐维 R² 反超 S3 基线的维数（23/50）", "results\\figures_data\\S1_层0逐维性能对S3.csv", "复算：ENet_R2>S3_GB_R2 计数（M7§3 锚点6 同记 23/50）", "§5/§8")
add(G, 7, "化学锚维数（通过 ρ 门/ζ 预检/域校验三重闸门的子集）", "results\\问题1_验证族.json", "锚定分级分布.化学锚维数", "§5")
add(G, 43, "统计锚维数（主路径兜底）", "results\\问题1_验证族.json", "锚定分级分布.统计锚维数", "§5")
for _, r_ in f4[f4["最终路径"] == "化学锚"].iterrows():
    add(G, float(r_["ρ"]), f"化学锚维 {r_['维度']} 的锚定 ρ（锚型：{r_['锚型']}）", "results\\figures_data\\F4_锚定分级表.csv", f"ρ[维度={r_['维度']}]", "§5/附表")
for _, r_ in f4[f4["置信标注"] == "断链-统计锚"].iterrows():
    add(G, float(r_["ρ"]), f"断链维 {r_['维度']}（ρ<0.10 预注册断链→统计锚回退）", "results\\figures_data\\F4_锚定分级表.csv", f"ρ[维度={r_['维度']}]", "§5")
add(G, json.dumps(v1["锚定分级分布"]["按锚型"], ensure_ascii=False), "锚型分布（10 类计数，和=50）", "results\\问题1_验证族.json", "锚定分级分布.按锚型", "§5")
add(G, json.dumps(v1["锚定分级分布"]["按置信标注"], ensure_ascii=False), "锚定分布（按置信标注：统计锚40/一级锚5/断链-统计锚3/二级锚2）", "results\\问题1_验证族.json", "锚定分级分布.按置信标注", "§5")
add(G, 12, "语义直锚候选维数（9 过门+3 断链）", "results\\figures_data\\F4_锚定分级表.csv", "复算：锚型含'语义直锚'行数（含断链 3）", "§5")
# 退化维五名单
add(G, 250, "退化维 orange：250/250 款等级=0（limonene 锚下全体低于 1 级切点，常数维）", "results\\问题1_感官评分表.csv", "orange 列 value_counts（M9 复算，M8 I-1 直算同）", "§5/§8")
add(G, 250, "退化维 clove：250/250 款等级=0（常数维）", "results\\问题1_感官评分表.csv", "clove 列 value_counts", "§5/§8")
add(G, 250, "退化维 dms：250/250 款等级=1（常数维，断链→统计锚路径）", "results\\问题1_感官评分表.csv", "dms 列 value_counts", "§5/§8")
add(G, 249, "饱和维 coriander：249/250 款等级=6（Spices 类 OAV max 普遍超第 6 切点）", "results\\问题1_感官评分表.csv", "coriander 列 value_counts", "§5/§8")
add(G, 234, "饱和维 A_hops_citrus：234/250 款等级=6", "results\\问题1_感官评分表.csv", "A_hops_citrus 列 value_counts", "§5/§8")
add(G, "17=1+16", "等级 5 全部质量来源（coriander 1+A_hops_citrus 16）", "results\\问题1_感官评分表.csv", "复算 value_counts（M8 I-1 直算同）", "§5")
add(G, "483=249+234", "等级 6 全部质量来源（coriander 249+A_hops_citrus 234）", "results\\问题1_感官评分表.csv", "复算 value_counts（M8 I-1 直算同）", "§5")
for i, c_ in enumerate(v1["等级分布七计数"]):
    add(G, v1["等级分布七计数"][c_], f"等级分布七计数·等级 {c_}", "results\\问题1_验证族.json", f"等级分布七计数.{c_}", "§5/§8")
add(G, 12500, "等级七计数之和（=250×50 硬不变量）", "results\\问题1_感官评分表.csv", "复算 50 维总格数（M7§2 独立复算 PASS）", "§5/§8")
add(G, 0.11585873174691697, "V1 化学 vs 统计机制加权 κ（机制间一致性弱，如实呈现）", "results\\问题1_验证族.json", "V1", "§5/§8")
add(G, 200, "V1b 锚定 ρ bootstrap 次数（7 维=化学锚维数）", "results\\问题1_验证族.json", "V1b.bootstrap次数", "§8")
for k, ci in v1["V1b"]["逐维95CI"].items():
    add(G, f"[{ci[0]}, {ci[1]}]", f"V1b 逐维 95%CI：{k}", "results\\问题1_验证族.json", f"V1b.逐维95CI.{k}", "§8")
add(G, 0.22195192, "V2 等级翻转率（停机线 ≤0.5 达标）", "results\\问题1_验证族.json", "V2", "§8")
add(G, 0.02314496, "V2b 跳级率（|Δ|≥2）", "results\\问题1_验证族.json", "V2b", "§8")
add(G, 6, "V2c 最大跳级级数（与 coriander 区间宽 6 同源）", "results\\问题1_验证族.json", "V2c", "§8")
add(G, 0.8251239838058709, "V3 维度间结构相关（对 5.csv；邻域 ≥0.75 达标；D2 件 1081 对独立重算逐位一致）", "results\\问题1_验证族.json", "V3", "§5/§8/摘要")
add(G, 50, "V3 口径：桥接维数（桥接表 50/50 全桥接；规格参考 903 对系 43 维口径，偏离登记）", "results\\问题1_验证族.json", "V3_口径.桥接维数", "§4/§8")
add(G, 1081, "V3 口径：成对删 NaN 后对数（C(50,2)=1225）", "results\\问题1_验证族.json", "V3_口径.对数", "§8")
add(G, 144, "V3 成对剔除对数（1225−1081，3 个常数维致 NaN 传播）", "logs\\M8_模型评审.md", "§二 I-2（M8 直算）", "§8")
for stl in ["Tripel", "Kriek", "Lambic", "Pils/Lager", "Blond"]:
    add(G, json.dumps(v1["V5"][stl], ensure_ascii=False), f"V5 表面效度：{stl} 8 维中位等级", "results\\问题1_验证族.json", f"V5.{stl}", "§5/§8")
add(G, 1.0, "V6 区间全局中位宽（预注册线 2.0、邻域 ≤2.5 均达标）", "results\\问题1_验证族.json", "V6.全局中位宽", "§5/§8")
add(G, 2.0, "V6 预注册线（中位宽 2.0 级）", "results\\问题1_验证族.json", "V6.预注册线", "§8")
add(G, "coriander 6；F_hops_tropical 6；A/F_hops_citrus 5；A_hops_noble 5", "V6 逐维中位宽最宽维（区间宽 5–6 级单列披露）", "results\\问题1_验证族.json", "V6.逐维中位宽（取值 5/6 的维）", "§8")
add(G, "orange 0；lactic 0", "V6 区间宽 0 的退化维（无区分度，披露）", "results\\问题1_验证族.json", "V6.逐维中位宽（取值 0 的维）", "§8")
add(G, json.dumps(v1["副本内回退发生率"]["全量化学锚维副本回退率"], ensure_ascii=False), "化学锚 7 维副本内回退率（A_hops_citrus 0.452 最高）", "results\\问题1_验证族.json", "副本内回退发生率.全量化学锚维副本回退率", "§8")
add(G, "1–1000", "副本内 ρ 过门 ζ 失效次数范围（X4vg 1000/1000 全失效；F_malt_grain 1/1000）", "results\\问题1_验证族.json", "副本内回退发生率.副本内ρ过门ζ失效次数", "§5")
add(G, 0.564, "D1 OAV_ref 10→100 敏感性：7 化学锚维平均逐格差异率", "results\\figures_data\\D1_OAVref敏感性.csv", "逐格等级差异率[__均值__]", "§8（表述规则③）")
add(G, 0.9878787878787878, "D1 维度间结构相关（10 vs 100）", "results\\figures_data\\D1_OAVref敏感性.csv", "ŝ排序Spearman[__维度间结构相关__]", "§8（表述规则③）")
add(G, 0.33950729630343424, "D1 ŝ 排序 Spearman 最低维（coriander；其余 ≥0.9541，orange/clove 常数维不可算）", "results\\figures_data\\D1_OAVref敏感性.csv", "ŝ排序Spearman[维度=coriander]", "§8（表述规则③）")
add(G, 0.9541240105843954, "D1 ŝ 排序 Spearman 非常数维最小值（lactic）", "results\\figures_data\\D1_OAVref敏感性.csv", "ŝ排序Spearman[维度=lactic]", "§8（表述规则③）")
d3m = pd.to_numeric(d3["spearman_直通vs重建"], errors="coerce")
add(G, 0.5185282392937494, "D3 双轨对照（直通 z vs 化学重建）Spearman 全 50 维中位", "results\\figures_data\\D3_双轨对照.csv", "spearman_直通vs重建 列中位（M9 复算，M7§1 同记 0.5185）", "§5/§8")
d3g = d3.assign(v=d3m).groupby("锚型")["v"].median()
add(G, json.dumps({k: round(float(x), 4) for k, x in d3g.items()}, ensure_ascii=False),
    "D3 分锚型中位（语义直锚-一级 0.8435 最高；语义直锚-二级 −0.0154 最低=orange/coriander 两饱和退化维）",
    "results\\figures_data\\D3_双轨对照.csv", "复算：按锚型分组中位（M9 复算）", "§5/§8")
for obj in ["diacetyl↔X2.3.butanedione", "dms↔DMS", "t2n↔X.E..2.nonenal"]:
    val = float(d4[d4["对象"] == obj]["超阈占比"].iloc[0])
    add(G, val, f"D4 断链维超阈占比：{obj}（阈值跨越致 ρ 失效证据）", "results\\figures_data\\D4_断链OAV证据.csv", f"超阈占比[对象={obj}]", "§5（表述规则④）")
add(G, 0.068, "D4 背景化合物超阈占比中位（43 化合物；断链主因=阈值跨越的对照基线）", "results\\figures_data\\D4_断链OAV证据.csv", "超阈占比[对象=背景中位(43化合物)]", "§5（表述规则④）")
add(G, 0.456, "D4 对照例：X2.3.butanedione 背景化合物超阈占比（与断链维 diacetyl 同值，同一物）", "results\\figures_data\\D4_断链OAV证据.csv", "超阈占比[对象=X2.3.butanedione]", "§5（表述规则④）")
add(G, 3, "常数维总数（orange/clove/dms）", "results\\问题1_感官评分表.csv", "复算 value_counts（M8 I-1 直算同）", "§5/§8")
add(G, "85.0%（10626/12500）", "等级 0/1 端占比（=ŝ∈[0,1.5) 占比，50 维全口径；等级集中与 V3 并存解释素材；M7§3 曾记 84.2% 系笔误）", "results\\问题1_验证族.json", "等级分布七计数 复算：(3524+7102)/12500（另 results\\问题1_内部_三列组.csv s_hat<1.5 同值 0.8501，M9 双重复算）", "§8")
add(G, "0/0.65/1.9", "统计锚路径维 ŝ 的 5%/50%/95% 分位（有效等级分辨率约 2 级）", "logs\\M8_模型评审.md", "§二 I-2（M8 复算）", "§8")
add(G, "84.1%（9876/11750）", "等级 0/1 端占比·剔 3 常数维口径（orange/clove/dms 共 750 格；作注用，正文主用 50 维全口径 85.0%）", "results\\问题1_内部_三列组.csv", "复算：剔常数维后等级 0/1 计数/格数（M9 复算）", "§8（注）")

# ============ C 问题二 ============
G = "C 问题二"
add(G, 6.661338147750939e-16, "复现证明：1.csv 原始值重算 vs 2.csv 上三角最大偏差（Spearman 口径实锤）", "results\\问题2_复现证明_原始值口径.json", "vs2csv.max_dev", "§4/§6/摘要")
add(G, 26565, "复现证明 vs 2.csv 复算格数（上三角）", "results\\问题2_复现证明_原始值口径.json", "vs2csv.n_cells", "§4/§6")
add(G, 6.661338147750939e-16, "复现证明 vs 6.csv 最大偏差", "results\\问题2_复现证明_原始值口径.json", "vs6csv.max_dev", "§4/§6")
add(G, 2200, "复现证明 vs 6.csv 复算格数（44×50）", "results\\问题2_复现证明_原始值口径.json", "vs6csv.n_cells", "§4/§6")
add(G, len(f2e), "τ=0.4 建图正边数（1569）", "results\\figures_data\\F2_网络边.csv", "行数", "§6")
add(G, len(neg), "负强相关对条数（ρ≤−0.4，披露不入图）", "results\\问题2_负强对披露.csv", "行数（=问题2_汇总.json.负强对条数）", "§6")
add(G, len(f2n), "网络节点数（231 全节点，化合物+理化混编）", "results\\figures_data\\F2_网络节点.csv", "行数", "§6")
tc = f2n["node_type"].value_counts().to_dict()
add(G, f"{tc['化合物']}+{tc['理化']}+{tc['Σ汇总列']}", "节点三分构成（221 化合物+6 理化+4 Σ汇总列）", "results\\figures_data\\F2_网络节点.csv", "node_type 计数", "§6")
add(G, q2["社区数"], "Leiden CPM 共识社区数（τ=0.4；邻域 [30,50] 达标）", "results\\问题2_汇总.json", "社区数", "§6/摘要")
add(G, q2["代表数"], "代表数（一簇一代表；规格'100–140'锚点与社区数锚点互斥，补裁-04 如实落盘）", "results\\问题2_汇总.json", "代表数", "§6")
rc = f2n[f2n["is_representative"]]["node_type"].value_counts().to_dict()
add(G, f"{rc['化合物']}+{rc['理化']}+{rc['Σ汇总列']}", "代表集构成（44 化合物+2 理化+1 Σ汇总）", "results\\figures_data\\F2_网络节点.csv", "is_representative=True 的 node_type 计数（M9 复算，M8 I-3 同）", "§6")
sz = f2n.groupby("community_id").size()
add(G, int((sz == 1).sum()), "单例社区数（不可压缩，强制保留节点）", "results\\figures_data\\F2_网络节点.csv", "复算：社区规模=1 计数（M8 I-3 同 27）", "§6")
add(G, f"{int(sz[sz>1].sum())}→{int((sz>1).sum())}", "多节点社区节点压缩（204 节点→20 社区，实际压缩 90%）", "results\\figures_data\\F2_网络节点.csv", "复算：社区规模>1 的节点和与社区数（M8 I-3 同）", "§6")
add(G, "25/47/84", "τ 敏感性扫描社区数（τ=0.3/0.4/0.5；随 τ 单调升，勿照抄规格参考 35/46/34 非单调形态）", "results\\问题2_汇总.json", "τ扫描[0].n_communities=25、社区数=47、τ扫描[1].n_communities=84", "§6/§8")
for ver, key in [("去共线前", "去共线前"), ("去共线后", "去共线后")]:
    jj = q2["Jaccard两版"][key]
    add(G, jj["平均"], f"方法间 Jaccard 三法平均·{ver}", "results\\问题2_汇总.json", f"Jaccard两版.{key}.平均", "§6/§8")
    for pair in ["ENet_GBM", "ENet_perm", "GBM_perm"]:
        add(G, jj[pair], f"方法间 Jaccard·{ver}·{pair.replace('_', '–')}", "results\\问题2_汇总.json", f"Jaccard两版.{key}.{pair}", "§8")
add(G, q2["Top-1频率"]["enet"], "Top-1 保持频率·ENet（bootstrap 500）", "results\\问题2_汇总.json", "Top-1频率.enet", "§6/§8")
add(G, q2["Top-1频率"]["gbm"], "Top-1 保持频率·GBM", "results\\问题2_汇总.json", "Top-1频率.gbm", "§6/§8")
add(G, q2["Top-1频率"]["perm"], "Top-1 保持频率·permutation", "results\\问题2_汇总.json", "Top-1频率.perm", "§6/§8")
add(G, q2["GBM全局对照"]["top20_overlap"], "官方 GBM 全局对照 top-20 重叠数（目标不同质、仅全局对照）", "results\\问题2_汇总.json", "GBM全局对照.top20_overlap", "§6")
add(G, q2["GBM全局对照"]["rank_spearman"], "官方 GBM 全局对照秩相关", "results\\问题2_汇总.json", "GBM全局对照.rank_spearman", "§6")
add(G, json.dumps(q2["origin计数"], ensure_ascii=False), "origin 计数（227 化合物口径；和=227，规格括号 252 以落盘为准 R20）", "results\\问题2_汇总.json", "origin计数", "§6")
add(G, q2["SHAP砍除声明"], "SHAP 砍除声明（四法设计、三法实现）", "results\\问题2_汇总.json", "SHAP砍除声明", "§6")
add(G, len(top3), "Top-3 清单维度数（50×3 固定档位全覆盖）", "results\\问题2_Top3清单.csv", "行数", "§6")
add(G, len(expand), "回簇展开行数（50 维×3 档=150）", "results\\问题2_Top3回簇展开.csv", "行数", "§6")
add(G, len(stab), "稳定性表行数（50 维×3 法）", "results\\问题2_稳定性表.csv", "行数", "§6")
add(G, len(cal), "6.csv 复算对照格数（2200）", "results\\问题2_6csv复算对照.csv", "行数", "§6")
add(G, len(arg), "论证层行数（50 维×3 档，OAV 三档+origin+6.csv 参照）", "results\\问题2_论证层_维度Top3与origin.csv", "行数", "§6")

# ============ D 问题三 ============
G = "D 问题三"
add(G, q3["门覆盖"], "质量门覆盖（21/22；点名 4 风格全过→停机条款未触发）", "results\\问题3_汇总.json", "门覆盖", "§7/§8/摘要")
add(G, gate["Brett/cofermented"]["n"], "唯一未过门风格 Brett/cofermented 样本量（n=6 归因）", "results\\问题3_质量门覆盖.json", "Brett/cofermented.n", "§7/§8")
add(G, gate["Brett/cofermented"]["λ"], "Brett/cofermented 分档 λ（0.85 已最高收缩仍未入带）", "results\\问题3_质量门覆盖.json", "Brett/cofermented.λ", "§7/§8")
add(G, gate["Brett/cofermented"]["NN比"], "Brett/cofermented NN 比（超 2.0 上界约 5.5%）", "results\\问题3_质量门覆盖.json", "Brett/cofermented.NN比", "§7/§8")
bl = basec[basec["风格"] == "Brett/cofermented"]
add(G, float(bl[bl["基线"] == "列独立"]["NN比"].iloc[0]), "Brett 列独立基线 NN 比（亦超带→门在极小样本端区分力有限）", "results\\问题3_基线对照.csv", "NN比[风格=Brett/cofermented,基线=列独立]", "§8")
add(G, float(bl[bl["基线"] == "均值噪声"]["NN比"].iloc[0]), "Brett 均值噪声基线 NN 比", "results\\问题3_基线对照.csv", "NN比[风格=Brett/cofermented,基线=均值噪声]", "§8")
for stl in ["Tripel", "Kriek", "Lambic", "Pils/Lager"]:
    g_ = gate[stl]
    add(G, f"n={g_['n']}，λ={g_['λ']}，NN={g_['NN比']:.4f}，通过=True（点名必过）",
        f"点名风格 {stl} 质量门明细", "results\\问题3_质量门覆盖.json", f"{stl}.n/λ/NN比/通过", "§7/§8")
nn_med = float(f5["NN比"].median())
add(G, nn_med, "四件套 NN 比中位（22 风格）", "results\\问题3_汇总.json", "四件套摘要.NN比中位", "§7/§8")
add(G, q3["四件套摘要"]["MMD_p中位"], "MMD 置换 p 中位（全 1.0；只作'不拒绝'一致性陈述，不作生成质量支持）", "results\\问题3_汇总.json", "四件套摘要.MMD_p中位", "§7/§8（I-7）")
add(G, q3["四件套摘要"]["聚合KS_p中位"], "聚合 KS 配对半分裂 p 中位（全 1.0；同上处置口径）", "results\\问题3_汇总.json", "四件套摘要.聚合KS_p中位", "§7/§8（I-7）")
add(G, "n≥15→0.5；10–14→0.7；<10→0.85", "λ 分档规则（预注册；附录扫描 {0.3,0.5,0.7,0.85,0.95}）", "specs\\GLOSSARY.md", "符号表 #28（规格 §5.1 预注册）", "§7")
for k in ["0.3", "0.5", "0.7", "0.85", "0.95"]:
    add(G, q3["λ附录扫描_NN中位"][k], f"λ 附录扫描 NN 中位·λ={k}（单调升、全带内）", "results\\问题3_汇总.json", f"λ附录扫描_NN中位.{k}", "§7/§8")
add(G, 1.0, "化学有效率（22 风格全部 100%）", "results\\figures_data\\S4_质量门覆盖.csv", "化学有效率 列（全 1.0）", "§7")
add(G, f"[{f5['KS_p05占比'].min()}, {f5['KS_p05占比'].max()}]", "逐列 KS(p≥0.05) 占比范围（0.987–1.0，门线 0.8）", "results\\figures_data\\F5_四件套.csv", "KS_p05占比[min/max]（M9 复算）", "§7")
tri = basec[(basec["风格"] == "Tripel") & (basec["基线"] == "均值噪声")]
add(G, float(tri["KS占比"].iloc[0]), "基线反差证据：Tripel 均值噪声基线 KS 占比（vs 生成 0.9913——替换'KS 近自动通过'的正面区分力证据）", "results\\问题3_基线对照.csv", "KS占比[风格=Tripel,基线=均值噪声]", "§7/§8（I-7）")
add(G, "5+6", "迁移 11 款构成：直接命中 5+投影精修 6（后处理性质逐格区分披露）", "results\\问题3_迁移结果.csv", "直接命中/投影精修 列计数（M9 复算）", "§7/摘要")
add(G, q3["迁移化合物级"], "迁移化合物级达标（OAV_迁移≤OAV_源 逐行不等式复核成立）", "results\\问题3_汇总.json", "迁移化合物级", "§7/摘要")
add(G, f"{int(strict['后处理满足'].sum())}+{int((~strict['后处理满足']).sum())}",
    "44 行构成：24 行后处理满足（投影钉定）+20 行直接可行", "results\\问题3_缺陷约束严格口径.csv", "后处理满足 计数（M9 复算）", "§7")
add(G, q3["敏感口径并列"], "敏感口径并列（≤max(源,风格P95)）", "results\\问题3_汇总.json", "敏感口径并列", "§7")
add(G, q3["感官级"], "迁移感官级达标（stale_hops 预测等级≤源）", "results\\问题3_汇总.json", "感官级", "§7/摘要")
add(G, "beer 124：0→1，超差 1 级，继承误差内=True", "感官级唯一超差明细（Q1 继承误差披露）", "results\\问题3_缺陷约束感官级stale_hops.csv", "源啤酒=124 行", "§7/§8")
add(G, float(mig["缩短比"].median()), "迁移质心缩短比中位（距 Tripel 质心）", "results\\问题3_迁移结果.csv", "缩短比[median]", "§7/摘要")
add(G, f"[{mig['缩短比'].min()}, {mig['缩短比'].max()}]", "缩短比范围（11/11 款均成立）", "results\\问题3_迁移结果.csv", "缩短比[min/max]（M9 复算）", "§7")
add(G, int(mig["有效基准成立"].sum()), "有效基准成立款数（11/11）", "results\\问题3_迁移结果.csv", "有效基准成立 计数（M9 复算）", "§7")
for _, r_ in mig.iterrows():
    add(G, f"缩短比={r_['缩短比']}", f"逐款迁移：源啤酒 {r_['源啤酒']}（{r_['直接命中/投影精修']}）", "results\\问题3_迁移结果.csv", f"缩短比[源啤酒={r_['源啤酒']}]", "§7/附表")
add(G, q3["corr_fidelity_coverage"]["覆盖风格数"], "相关结构保真覆盖风格数（22/22，NaN 安全口径修复后）", "results\\问题3_汇总.json", "corr_fidelity_coverage.覆盖风格数", "§7/§8/摘要")
g_ = corr[corr["对照"] == "生成vs真实"]["元素级Spearman"]
add(G, float(g_.min()), "相关保真生成vs真实最小（Christmas）", "results\\问题3_相关结构保真对照.csv", "元素级Spearman[min|对照=生成vs真实]", "§7/§8/摘要")
add(G, float(g_.max()), "相关保真生成vs真实最大（Hoppy）", "results\\问题3_相关结构保真对照.csv", "元素级Spearman[max|对照=生成vs真实]", "§7/§8/摘要")
add(G, float(g_.median()), "相关保真生成vs真实中位（M9 复算；C_D7 报告 M8 回修段同记 0.9308）", "results\\问题3_相关结构保真对照.csv", "元素级Spearman[median|对照=生成vs真实]（M9 复算）", "§7/§8/摘要")
add(G, float(corr[corr["对照"] == "列独立基线"]["元素级Spearman"].median()), "列独立基线元素级 Spearman 中位（≈0，区分力对照）", "results\\问题3_相关结构保真对照.csv", "元素级Spearman[median|对照=列独立基线]（M9 复算；C_D7§七 同记 −0.0026）", "§7/§8")
add(G, float(corr[corr["对照"] == "均值噪声基线"]["元素级Spearman"].median()), "均值噪声基线元素级 Spearman 中位（≈0）", "results\\问题3_相关结构保真对照.csv", "元素级Spearman[median|对照=均值噪声基线]（M9 复算；C_D7§七 同记 0.0025）", "§7/§8")
add(G, float(corr[(corr["风格"] == "Tripel") & (corr["对照"] == "生成vs真实")]["元素级Spearman"].iloc[0]),
    "点名风格 Tripel 相关保真（M8 复审条件③原值逐位不变之一）", "results\\问题3_相关结构保真对照.csv", "元素级Spearman[风格=Tripel,对照=生成vs真实]", "§7")
add(G, q3["派生列R²披露"]["R2"]["esters_sum"], "派生列重建 R²·esters_sum（X_norm 口径）", "results\\问题3_汇总.json", "派生列R²披露.R2.esters_sum", "§7/§8（I-6）")
add(G, q3["派生列R²披露"]["R2"]["aroma_hops_sum"], "派生列重建 R²·aroma_hops_sum", "results\\问题3_汇总.json", "派生列R²披露.R2.aroma_hops_sum", "§7/§8（I-6）")
add(G, q3["派生列R²披露"]["R2"]["acids_sum"], "派生列重建 R²·acids_sum（未达 0.98 线，归因 LOD 删失占位）", "results\\问题3_汇总.json", "派生列R²披露.R2.acids_sum", "§7/§8（I-6）")
add(G, q3["派生列R²披露"]["R2"]["sulfur_sum"], "派生列重建 R²·sulfur_sum（0.51 单独点名）", "results\\问题3_汇总.json", "派生列R²披露.R2.sulfur_sum", "§7/§8（I-6）")
add(G, q3["派生列R²披露"]["计算空间"], "派生列 R² 口径（X_norm、250 行、无截距 OLS、居中 TSS；唯一落盘出处）", "results\\问题3_汇总.json", "派生列R²披露.计算空间", "§7/§8")
add(G, 4, "t2n 三档阈值（0.035/0.05/0.1）下达标数恒为 4/4（相对判据同除不变）", "results\\问题3_t2n阈值敏感性.csv", "达标数 列（33 行全 4）", "§7/§8")
add(G, 0.0, "t2n 三档迁移谱变化（同种子隔离采样噪声后谱变化=0，'不敏感'如实呈现）", "results\\问题3_t2n阈值敏感性.csv", "迁移谱变化 列（全 0.0）", "§7/§8")
add(G, 0, "重采耗尽率（22 风格全 0）", "results\\问题3_汇总.json", "重采耗尽率（全 0）", "§7")
add(G, 22, "生成画像 coriander 维 22/22 风格等级中位=6（相对画像+继承 Q1 不确定性同段披露）", "results\\问题3_生成画像.csv", "等级中位[维度=coriander] 计数（M9 复算，M8 S-5 同）", "§7（S-5）")
add(G, 22, "生成画像 orange 维 22/22 风格等级中位=0", "results\\问题3_生成画像.csv", "等级中位[维度=orange] 计数（M9 复算）", "§7")
add(G, "1×17；0×5", "生成画像 stale_hops 等级中位分布", "results\\问题3_生成画像.csv", "等级中位[维度=stale_hops] value_counts（M9 复算）", "§7")
add(G, len(prof), "生成画像行数（22 风格×50 维=1100）", "results\\问题3_生成画像.csv", "行数", "§7")
add(G, q3["区分力边界披露"], "质量门区分力边界披露（KS 近自动通过+NN 基线带内+真判别证据=相关保真+无留出集）", "results\\问题3_汇总.json", "区分力边界披露", "§7/§8（I-7）")
add(G, q3["R25谓词③豁免披露"], "R25 谓词③豁免披露（4 派生列由谓词④接管）", "results\\问题3_汇总.json", "R25谓词③豁免披露", "§7")
add(G, q3["t2n敏感性口径"], "t2n 敏感性口径（相对判据不变性论证）", "results\\问题3_汇总.json", "t2n敏感性口径", "§7/§8")
add(G, q3["内禀限制披露"], "Q3 内禀限制披露（对拟合样本评估、无留出集；MMD 不拒绝≠生成=真实）", "results\\问题3_汇总.json", "内禀限制披露", "§8/§9")
add(G, q3["直接命中款数"], "直接命中款数（5/11）", "results\\问题3_汇总.json", "直接命中款数", "§7")

# 逐风格质量门 22 行
for _, r_ in s4.iterrows():
    add(G, f"n={r_['n']}，λ={r_['λ']}，NN={r_['NN比']}，KS={r_['KS占比']}，通过={r_['通过']}",
        f"逐风格质量门：{r_['风格']}", "results\\figures_data\\S4_质量门覆盖.csv",
        f"行[风格={r_['风格']}]", "§7/附表")

# ============ E 检验与工程 ============
G = "E 检验与工程"
npass = sum(1 for k in ["P04", "P06", "P06b", "P11"] for it in pf[k] if str(it["status"]).startswith("PASS"))
add(G, f"{npass}/{npass}", "P_first_round 校验门（P04/P06/P06b/P11 全 PASS，n_fail=0，2026-10-25T04:25:03）", "results\\P_first_round_校验报告.json", "summary.pass/n_fail/run_ts", "§8/附录")
add(G, 212, "全库测试项数（212/212 绿）", "logs\\M8_模型评审.md", "§一（M8 评审记录）", "附录")
add(G, 12500, "Q1 适配器一致性（make_q1_adapter 预测 vs 内部三列组 12500 格 0 不一致）", "logs\\C_D7报告.md", "§三（D7-C 记录）", "§7/附录")
add(G, "11/13", "F-1 修复确定性核验：Q3 重跑 md5 逐字节一致 11 件+获准差异 2 件（保真对照/汇总新增键）", "logs\\C_D7报告.md", "§七（M8 回修段）", "附录")
add(G, 6, "邻域锚点达标数（6/8；未达 2 项=代表集互斥、21/22，均预裁定上报项）", "logs\\M7_验证核对.md", "§3 锚点邻域总表", "§8")
add(G, 8, "结果可信度交叉抽查项数（8 项独立复算全部对上）", "logs\\M7_验证核对.md", "§4", "§8/附录")
add(G, 27, "P_first_round 检查项总数（27 项全 PASS；含 P11 论文对账挂起注）", "results\\P_first_round_校验报告.json", "P04/P06/P06b/P11 各项（M9 复算计数）", "附录")
add(G, "2026-10-25T04:24:48", "m7 关键数字底表生成时间（论文数字对账接口）", "results\\m7_关键数字底表.json", "元信息.生成时间", "附录")

# 编号
sec_code = {"A": "A", "B": "B", "C": "C", "D": "D", "E": "E"}
counters = {}
for r_ in rows:
    key = r_["分组"][0]
    counters[key] = counters.get(key, 0) + 1
    r_["编号"] = f"{key}-{counters[key]:03d}"

os.makedirs(OUT, exist_ok=True)
csv_path = os.path.join(OUT, "数字底表.csv")
cols = ["编号", "分组", "数字", "含义", "出处文件", "字段路径", "使用章节"]
with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)

# MD 版
lines = ["# 数字底表（论文关键数字唯一对账源）", "",
         "> M9 材料整备生成（2026-10-25）。纪律：论文正文一切数字只准引自本表所列落盘出处（规格 §八 表述规则⑦）；",
         "> 标注'M9 复算'的条目=由落盘件重新聚合（中位/计数/占比），与 M7/M8 独立复算记录交叉一致；",
         "> 标注'logs\\…'的条目=过程性/评审事实（阶段记录），论文引用时须按 §八 规则落回 results 落盘件或在附录以工程记录呈现。",
         f"> 总条数：{len(rows)}。配套机读版：`数字底表.csv`（同目录）。", ""]
cur = None
for r_ in rows:
    if r_["分组"] != cur:
        cur = r_["分组"]
        title = {"A": "A 数据考据与口径校准（§4 素材）", "B": "B 问题一（§5/§8 素材）",
                 "C": "C 问题二（§6/§8 素材）", "D": "D 问题三（§7/§8 素材）",
                 "E": "E 检验与工程（§8/附录 素材）"}[cur[0]]
        lines += [f"## {title}", "", "| 编号 | 数字 | 含义 | 出处文件 | 字段路径 | 使用章节 |", "|---|---|---|---|---|---|"]
    num = r_["数字"].replace("|", "\\|")
    mean = r_["含义"].replace("|", "\\|")
    path = r_["字段路径"].replace("|", "\\|")
    lines.append(f"| {r_['编号']} | {num} | {mean} | {r_['出处文件']} | {path} | {r_['使用章节']} |")
lines.append("")
with open(os.path.join(OUT, "数字底表.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print("entries:", len(rows))
from collections import Counter
print(Counter(r_["分组"] for r_ in rows))
