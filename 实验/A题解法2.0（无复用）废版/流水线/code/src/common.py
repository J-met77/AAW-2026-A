# -*- coding: utf-8 -*-
"""解法2.0 公共接口层（接口契约 §2）。

路径常量、种子规则、量纲特征空间、OAV、风格分组、感官维、协议卡护栏。
所有下游模块（q1/q2/q3/figures/m7/p_first_round）一律经本模块取数与定种子。

沙箱落位：本文件位于 <沙箱根>\\流水线\\code\\src\\common.py，
路径常量由 __file__ 向上推导，等价于契约 §2 的绝对路径字面量。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# 路径常量（<SB>=沙箱根；src -> code -> 流水线 -> 沙箱根）
# ---------------------------------------------------------------------------
SB = Path(__file__).resolve().parents[3]
ATT = SB / "输入" / "附件"          # 原始附件 8 件 + 数据说明
PIPE = SB / "流水线"
DERIVED = PIPE / "data_derived"
RESULTS = PIPE / "results"
FIGDATA = RESULTS / "figures_data"
ZEN = SB / "输入" / "zenodo"        # zenodo supplemental.xlsx

MASTER_SEED = 42
ID_COLS = ["beer", "beer_id", "tasting_category_fine"]
DERIVED_SUM = {"esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"}
MUST_PASS_STYLES = ["Tripel", "Kriek", "Lambic", "Pils/Lager"]

# summary(3.xlsx)↔4.csv 命名变体（主表一律 4.csv 规范名；规格 §1.5）
SUMMARY_VS_4CSV_VARIANTS = {
    "A_ester_fruity": "A_esters_fruity",
    "F_ester_fruity": "F_esters_fruity",
    "4vg": "X4vg",
}

# 量纲字典产物与列名（阶段1 写方 = task8_finalize_dict.py）
DICT_CSV = DERIVED / "量纲字典-正式版.csv"
MAP_FINAL_CSV = DERIVED / "命名映射-终版.csv"
BRIDGE_CSV = DERIVED / "感官标签桥接表.csv"
LIT_CSV = DERIVED / "文献阈值表.csv"
OAVREF_CSV = DERIVED / "OAV_ref锚点表.csv"
NAN_REPORT_MD = DERIVED / "7csv_NaN处理报告.md"

# 检出限哨兵指纹（规格 §1.3-4：−1.824=log10(0.015) 家族；实测众数 −1.81781854≈log10(0.0152)）
LOD_SENTINEL = -1.81781854

# 理化 log10 六列（规格 §1.3-2 点名：pH/bitterness/ethanol/color.EBC./CO2.PSI./glycerol 系）
PHYSIOCHEM_LOG10 = {
    "pH",
    "bitterness",
    "ethanol..v.v.",
    "color.EBC.",
    "CO2.PSI.",
    "glycerol",
}


def seed_of(exp_id: int, sub: int = 0) -> int:
    """派生种子：seed = 42 + 1000×实验号 + 子序号（规格 §1.5）。"""
    return MASTER_SEED + 1000 * int(exp_id) + int(sub)


def rng_of(exp_id: int, sub: int = 0) -> np.random.Generator:
    """统一随机源：np.random.default_rng(seed_of(exp_id, sub))。"""
    return np.random.default_rng(seed_of(exp_id, sub))


# ---------------------------------------------------------------------------
# 原始数据装载
# ---------------------------------------------------------------------------
def load_raw():
    """-> (d1, d4, d5, d6, d7)：1.csv/4.csv 原样；5.csv/6.csv index_col=0；7.csv 原样。"""
    d1 = pd.read_csv(ATT / "1.csv")
    d4 = pd.read_csv(ATT / "4.csv")
    d5 = pd.read_csv(ATT / "5.csv", index_col=0)
    d6 = pd.read_csv(ATT / "6.csv", index_col=0)
    d7 = pd.read_csv(ATT / "7.csv")
    return d1, d4, d5, d6, d7


def load_dict() -> pd.DataFrame:
    """量纲字典-正式版.csv；索引列"列名"，含"量纲类别"列。

    类别 ∈ {log10浓度, 原始浓度, 理化log10, 派生汇总, 标识符}（阶段1 产物）。
    """
    dd = pd.read_csv(DICT_CSV, encoding="utf-8-sig", index_col="列名")
    return dd


def load_thresholds() -> dict:
    """8.xlsx "Sensory thresholds"：{field_name_R: (threshold_mean, unit)}，仅 43 行有值行。"""
    st = pd.read_excel(ATT / "8.xlsx", sheet_name="Sensory thresholds")
    val = st[st["threshold_mean"].notna()]
    out = {}
    for _, r in val.iterrows():
        key = str(r["field_name_R"])
        unit = r.get("unit")
        out[key] = (float(r["threshold_mean"]), "" if pd.isna(unit) else str(unit))
    return out


def load_lit_thresholds() -> tuple[dict, float]:
    """-> (lit, 10.0)：lit 键=文献阈值表 compound 字段（匹配用子串包含），
    值=(threshold_value, sensory_dimension)；敏感性界行不入匹配字典。"""
    lit_df = pd.read_csv(LIT_CSV, encoding="utf-8-sig")
    lit = {}
    for _, r in lit_df.iterrows():
        remark = str(r.get("备注", ""))
        if "敏感性" in remark:      # 敏感性下/上界仅入表披露，不入 OAV 匹配
            continue
        v = r.get("threshold_value")
        if pd.isna(v):
            continue                # 无单点阈值行（M4-S8 回退类）
        lit[str(r["compound"])] = (float(v), str(r["sensory_dimension"]))
    return lit, 10.0


# ---------------------------------------------------------------------------
# 特征空间
# ---------------------------------------------------------------------------
def feature_space(d1=None, dd=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """规范特征空间 -> (Xn 250×231 对数空间, Xc 250×231 原生浓度)。

    - log10浓度/理化log10 列：Xn=原值（检出限哨兵原样保留=删失），Xc=10**x；
    - 原始浓度列：Xc=原值，Xn=log10(c+eps)，eps=该列最小正值之半；
    - 派生汇总列：**按对数列分支处理**（Xn=原值、Xc=10**x）。偏离契约字面
      分组（契约把派生汇总与原始浓度同支）的数据实证：esters_sum/acids_sum/
      sulfur_sum 含负值（8/46/3 个，原始浓度求和不可能为负）、值域 [-1.20,1.47]
      =log10 尺度总量（0.06~30 mg/L 量级）、与 acetic_acid.g.L.（log10 列）
      ρ=0.938；且 Q3 规格"派生汇总以全数据线性映射重建 R²≥0.98"仅在 log
      尺度目标上成立。详见 D7 报告偏离清单；
    - 缺失（1.csv 共 73 个，位于原始浓度/派生汇总列）：先风格组内中位数、
      后全列中位数兜底；不删行、不删异常值（规格 §1.4 红线）；
    - 标识符（ID_COLS）排除。
    """
    if d1 is None:
        d1 = load_raw()[0]
    if dd is None:
        dd = load_dict()
    feats = [c for c in d1.columns if c not in ID_COLS]
    cls_map = dd["量纲类别"].to_dict()

    native = d1[feats].astype(float).copy()
    if native.isna().any().any():
        grp_med = native.groupby(d1["tasting_category_fine"].to_numpy()).transform("median")
        native = native.fillna(grp_med)
        native = native.fillna(native.median())

    Xn = pd.DataFrame(index=d1.index, columns=feats, dtype=float)
    Xc = pd.DataFrame(index=d1.index, columns=feats, dtype=float)
    for c in feats:
        k = cls_map.get(c)
        v = native[c].to_numpy()
        if k in ("log10浓度", "理化log10", "派生汇总"):
            Xn[c] = v
            Xc[c] = np.power(10.0, v)
        else:  # 原始浓度
            Xc[c] = v
            pos = v[v > 0]
            eps = (pos.min() / 2.0) if pos.size else 1.0
            Xn[c] = np.log10(v + eps)
    return Xn, Xc


def oav_series(Xc, col, thr_table, lit) -> tuple[pd.Series, str]:
    """OAV=浓度/阈值。官方档1 优先，其次文献档2（子串包含匹配），否则无阈值。

    文献键匹配方向：键⊂列名 或 列名⊂键；多键命中时 取 R-对映体（规格 §1.5：
    1.csv 未拆分对映体取 R 型并披露）→ 更长键（更特异）→ 字典序。
    """
    conc = pd.to_numeric(Xc[col], errors="coerce")
    if col in thr_table:
        thr, _unit = thr_table[col]
        if thr is not None and float(thr) > 0:
            return conc / float(thr), "官方档1"
    if lit:
        cands = [k for k in lit if (k in col) or (col in k)]
        if cands:
            key = sorted(
                cands,
                key=lambda k: (k != col, ("R-" not in k and "(R" not in k), -len(k), k),
            )[0]
            thr, _dim = lit[key]
            return conc / float(thr), f"文献档2({float(thr):g})"
    return pd.Series(np.nan, index=Xc.index, name=col), "无阈值"


# ---------------------------------------------------------------------------
# 风格分组 / 感官维 / 协议卡护栏
# ---------------------------------------------------------------------------
def style_groups(d1=None) -> dict:
    """{风格名: [行号列表]}，按 tasting_category_fine 分组（行号=位置索引）。"""
    if d1 is None:
        d1 = load_raw()[0]
    out = {}
    for key, idx in d1.groupby("tasting_category_fine", sort=True).indices.items():
        out[str(key)] = [int(i) for i in np.sort(np.asarray(idx))]
    return out


_SENSORY_DIMS: list | None = None


def sensory_dims(d4=None) -> list:
    """50 感官维列名（模块级缓存；d4 缺省时自行 load_raw）。"""
    global _SENSORY_DIMS
    if _SENSORY_DIMS is None:
        if d4 is None:
            d4 = load_raw()[1]
        _SENSORY_DIMS = [c for c in d4.columns if c not in ID_COLS]
    return _SENSORY_DIMS


_PCARD: dict | None = None


def protocol_card_dims() -> dict:
    """读 附件\\3.xlsx summary 表头（变体归一）：

    {"summary_dims": 50 规范名, "card_only": ["A_acetaldehyde","F_acetaldehyde"],
     "card_dims": 52}
    """
    global _PCARD
    if _PCARD is None:
        head = pd.read_excel(ATT / "3.xlsx", sheet_name="summary", header=None, nrows=1)
        labels = [str(x).strip() for x in head.iloc[0].tolist()]
        summary_dims = []
        for nm in labels:
            if nm in ("Beer", "comments", ""):
                continue
            summary_dims.append(SUMMARY_VS_4CSV_VARIANTS.get(nm, nm))
        if len(summary_dims) != 50:
            raise RuntimeError(f"3.xlsx summary 维数异常：{len(summary_dims)}（应为 50）")
        card_only = ["A_acetaldehyde", "F_acetaldehyde"]
        _PCARD = {
            "summary_dims": summary_dims,
            "card_only": card_only,
            "card_dims": len(summary_dims) + len(card_only),
        }
    return _PCARD
