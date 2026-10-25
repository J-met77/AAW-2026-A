# -*- coding: utf-8 -*-
"""公共件：路径 / 种子 / 数据加载 / 量纲转换 / 风格分组 / OAV 管线。
种子规则（M4-S27）：全局 42；派生 seed=42+1000*实验号+子序号。
"""
import numpy as np
import pandas as pd

ATT = r"C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
PIPE = r"C:\Users\21732\Desktop\mathorcup正赛\A题\流水线"
DERIVED = PIPE + r"\data_derived"
RESULTS = PIPE + r"\results"
FIGDATA = RESULTS + r"\figures_data"
ZEN = r"C:\Users\21732\Desktop\mathorcup正赛\A题\zenodo"

MASTER_SEED = 42
ID_COLS = ["beer", "beer_id", "tasting_category_fine"]
DERIVED_SUM = {"esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"}
# 点名 4 风格（DG-B2 项：任一未过质量门须停机上报）
MUST_PASS_STYLES = ["Tripel", "Kriek", "Lambic", "Pils/Lager"]


def seed_of(exp_id: int, sub: int = 0) -> int:
    return MASTER_SEED + 1000 * exp_id + sub


def load_raw():
    d1 = pd.read_csv(ATT + r"\1.csv", low_memory=False)
    d4 = pd.read_csv(ATT + r"\4.csv")
    d5 = pd.read_csv(ATT + r"\5.csv", index_col=0)
    d6 = pd.read_csv(ATT + r"\6.csv", index_col=0)
    d7 = pd.read_csv(ATT + r"\7.csv", low_memory=False)
    return d1, d4, d5, d6, d7


def load_dict():
    """量纲字典-正式版（M3-#8 定案）。"""
    return pd.read_csv(DERIVED + r"\量纲字典-正式版.csv", encoding="utf-8-sig")


def load_thresholds():
    """官方阈值（档1）：field_name_R -> (value, unit)。"""
    th = pd.read_excel(ATT + r"\8.xlsx", sheet_name="Sensory thresholds")
    th = th[pd.to_numeric(th["threshold_mean"], errors="coerce").notna()]
    return {r.field_name_R: (float(r.threshold_mean), str(r.unit)) for r in th.itertuples()}


def load_lit_thresholds():
    """文献阈值（档2）+ OAV_ref。返回 (lit, oav_ref)：lit[field_R or compound] = (value, note)"""
    lit = pd.read_csv(DERIVED + r"\文献阈值表.csv", encoding="utf-8-sig")
    m = {}
    for r in lit.itertuples():
        col = getattr(r, "compound", "")
        val = getattr(r, "threshold_value", None)
        if isinstance(val, (int, float)) and not pd.isna(val) and "未定位" not in str(val):
            m[str(col)] = (float(val), str(getattr(r, "sensory_dimension", "")))
    return m, 10.0  # OAV_ref 主锚 10（敏感性 [10,100]）


def feature_space(d1=None, dd=None):
    """规范特征空间（M4-S1）：log10浓度列 c=10^x 后即已在 log10 空间（保持 x）；
    原始浓度列 log10(c+eps)；理化log10 列保持 x；派生汇总 log10(c+eps)。
    返回 (X_norm DataFrame 250x231, X_conc 浓度原生单位 DataFrame)。
    浓度原生单位 = 阈值表单位（OAV 直接相除）。"""
    if d1 is None:
        d1, *_ = load_raw()
    if dd is None:
        dd = load_dict()
    feats = [c for c in d1.columns if c not in ID_COLS]
    assert len(feats) == 231
    X = d1[feats].apply(pd.to_numeric, errors="coerce")
    # 风格组内中位数插补（7.csv 政策同源；1.csv NaN 共 73 个，见 M3-#5 报告）
    grp = d1["tasting_category_fine"]
    X = X.groupby(grp).transform(lambda s: s.fillna(s.median()))
    X = X.apply(lambda s: s.fillna(s.median()))  # 兜底：整组缺失
    dd_i = dd.set_index("列名")
    Xn = pd.DataFrame(index=X.index)
    Xc = pd.DataFrame(index=X.index)
    for c in feats:
        cat = dd_i.loc[c, "量纲类别"]
        v = X[c]
        if cat in ("log10浓度", "理化log10"):
            Xn[c] = v            # 已在 log10 空间
            Xc[c] = 10.0 ** v    # 原生单位浓度
        elif cat in ("原始浓度", "派生汇总"):
            eps = v[v > 0].min() / 2 if (v > 0).any() else 1e-9
            Xc[c] = v
            Xn[c] = np.log10(v.clip(lower=0) + eps)
        else:
            Xn[c], Xc[c] = v, v
    return Xn, Xc


def oav_series(Xc: pd.DataFrame, col: str, thr_table: dict, lit: dict):
    """OAV = 浓度(原生单位) / 阈值(同单位)。官方档1 优先，缺则文献档2（逐值标注）。"""
    if col in thr_table:
        return Xc[col] / thr_table[col][0], "官方档1"
    key = [k for k in lit if col in k or k.split(" ")[0] in col]
    if key:
        return Xc[col] / lit[key[0]][0], f"文献档2({key[0]})"
    return None, "无阈值"


def style_groups(d1=None):
    if d1 is None:
        d1, *_ = load_raw()
    return {s: idx.tolist() for s, idx in d1.groupby("tasting_category_fine").groups.items()}


SENS_DIMS = None  # 延迟填（q1 里 set）


def sensory_dims(d4=None):
    global SENS_DIMS
    if SENS_DIMS is None:
        if d4 is None:
            _, d4, *_ = load_raw()
        SENS_DIMS = [c for c in d4.columns if c not in ID_COLS]
    return SENS_DIMS


# 3.xlsx 协议卡护栏（交办单 改法3，2026-10-24 复验清点）：
#   卡片右块 AG 列 27 个数值格中 2 个非维度格：AG62 杂散格、AG94 Comments 评语格；
#   summary 表 = Beer + 50 感官维 + 1 comments 列（52 列），comments 不进任何输出。
#   summary↔4.csv 命名变体 2 处：A_/F_ester_fruity（summary 笔误）→ A_/F_esters_fruity；4vg → X4vg。
SUMMARY_VS_4CSV_VARIANTS = {
    "A_ester_fruity": "A_esters_fruity",
    "F_ester_fruity": "F_esters_fruity",
    "4vg": "X4vg",
}
NONDIM_SCORE_CELLS = {"AG62": "杂散格", "AG94": "Comments 评语格"}


def protocol_card_dims():
    """3.xlsx 协议 52 维定义（重复解析的唯一入口，含护栏）。

    返回 dict：{"card_dims": 52 维（4.csv 规范命名）, "summary_cols": 51 去掉 comments,
               "card_only": 卡有而 4.csv/summary 均无的 2 维}。
    护栏：① summary 的 comments 列不进任何输出；② 维度名经变体表归一到 4.csv 规范名；
    ③ 重扫卡片分数格时跳过 AG62/AG94（见 NONDIM_SCORE_CELLS）。
    """
    s = pd.read_excel(ATT + r"\3.xlsx", sheet_name="summary", nrows=1)
    dims = [SUMMARY_VS_4CSV_VARIANTS.get(c, c) for c in s.columns
            if c not in ("Beer", "comments")]
    card_only = ["A_acetaldehyde", "F_acetaldehyde"]   # 卡有、数据作者未汇总（交办单 §一-1/2）
    return {"summary_dims": dims,                       # 50 维（summary 自身口径）
            "card_only": card_only,
            "card_dims": dims + card_only}              # 52 维协议全集
