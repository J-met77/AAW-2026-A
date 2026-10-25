# -*- coding: utf-8 -*-
"""common.py —— 全流水线唯一公共基座（MOD-01 / 契约 §2）。

路径常量、种子派生、白名单原始数据装载、量纲字典驱动特征空间（R01 口径）、
官方/文献阈值装载与 OAV 序列（三档口径）、风格分组、感官维 roster、协议卡 52 维。
全部只读，无业务写副作用（唯一例外：官方阈值中间档缺失时允许回退直读 8.xlsx
重建缓存并在日志声明，MOD-01 §七）。
"""
from __future__ import annotations

import functools
import os
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# 路径与常量（契约 §2 逐字）
# ---------------------------------------------------------------------------


def _resolve_sb_root() -> str:
    """沙箱根可移植解析（回修 B1：P10 硬编码路径 / P15 配置错误延迟到首次 I/O）。

    优先级（判据=候选根下 附件\\1.csv 存在，模块加载即断言）：
      ① 环境变量 MATHORCUP_SB_ROOT——显式配置即权威：有效则接管；无效立即停机，
        不静默回退（显式指定若被忽略，探针/复跑会拿到错误根而无人察觉）；
      ② __file__ 回溯 Path(__file__).resolve().parents[3]（与 data_derived\\scripts
        s1–s5 同款约定：<沙箱根>\\流水线\\code\\src\\common.py）；
      ③ 原沙箱绝对路径——最后回退（保住既有部署原位行为；迁移机上 ②③ 皆败时
        模块加载即抛错，P15：错误不再延迟到首次读文件）。
    """
    marker = os.path.join("附件", "1.csv")
    env_root = os.environ.get("MATHORCUP_SB_ROOT", "").strip()
    if env_root:
        if os.path.isfile(os.path.join(env_root, marker)):
            return env_root
        raise RuntimeError(
            f"[停机·回修B1(P10/P15)] MATHORCUP_SB_ROOT={env_root!r} 已显式指定，"
            f"但其下缺 {marker}——环境变量为权威配置，不静默回退；"
            f"请修正该变量后重跑（模块加载即停，不再延迟到首次读文件）")
    by_file = str(Path(__file__).resolve().parents[3])
    if os.path.isfile(os.path.join(by_file, marker)):
        return by_file
    legacy = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）"  # ③ 最后回退：原部署位
    if os.path.isfile(os.path.join(legacy, marker)):
        return legacy
    raise RuntimeError(
        "[停机·回修B1(P10/P15)] 沙箱根解析失败（模块加载即停）：候选根均缺 "
        f"{marker}——②__file__回溯={by_file}；③硬编码回退={legacy}。"
        "请设置 MATHORCUP_SB_ROOT=<沙箱根>，或保持 "
        "<沙箱根>\\流水线\\code\\src\\common.py 目录结构（data_derived\\scripts 同款约定）")


_SB: str = _resolve_sb_root()
ATT: str = os.path.join(_SB, "附件")
PIPE: str = os.path.join(_SB, "流水线")
DERIVED: str = os.path.join(PIPE, "data_derived")
RESULTS: str = os.path.join(PIPE, "results")
FIGDATA: str = os.path.join(RESULTS, "figures_data")
ZEN: str = os.path.join(_SB, "zenodo")

MASTER_SEED: int = 42
ID_COLS: list[str] = ["beer", "beer_id", "tasting_category_fine"]
DERIVED_SUM: set[str] = {"esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"}
MUST_PASS_STYLES: list[str] = ["Tripel", "Kriek", "Lambic", "Pils/Lager"]

# 量纲类别枚举（GLOSSARY §3.2）
CLASS_LOG10 = "log10浓度"
CLASS_RAW = "原始浓度"
CLASS_PHYS = "理化log10"
CLASS_SUM = "派生汇总"
CLASS_ID = "标识符"

_DICT_PATH = os.path.join(DERIVED, "量纲字典-正式版.csv")
_THR_PATH = os.path.join(DERIVED, "中间档", "官方阈值表_8xlsx.csv")
_LIT_PATH = os.path.join(DERIVED, "文献阈值表.csv")
_OAVREF_PATH = os.path.join(DERIVED, "OAV_ref锚点表.csv")
_CARD52_PATH = os.path.join(DERIVED, "中间档", "3xlsx_52维映射.csv")

# 附录维（卡片独有，MOD-01 §二）
CARD_ONLY_DIMS = ["A_acetaldehyde", "F_acetaldehyde"]


def seed_of(exp_id: int, sub: int = 0) -> int:
    """种子派生：42 + 1000*exp_id + sub（裁定书 §六；禁 hash() 派生）。"""
    return 42 + 1000 * exp_id + sub


# ---------------------------------------------------------------------------
# 原始数据装载
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _load_raw_cached() -> tuple[pd.DataFrame, ...]:
    d1 = pd.read_csv(os.path.join(ATT, "1.csv"), encoding="utf-8")
    d4 = pd.read_csv(os.path.join(ATT, "4.csv"), encoding="utf-8")
    d5 = pd.read_csv(os.path.join(ATT, "5.csv"), encoding="utf-8", index_col=0)
    d6 = pd.read_csv(os.path.join(ATT, "6.csv"), encoding="utf-8", index_col=0)
    d7 = pd.read_csv(os.path.join(ATT, "7.csv"), encoding="utf-8")
    return d1, d4, d5, d6, d7


def load_raw() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """-> (d1, d4, d5, d6, d7)：1/4/7.csv 原样；5/6.csv index_col=0。进程内缓存。"""
    return _load_raw_cached()


# ---------------------------------------------------------------------------
# 量纲字典 / 阈值装载
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _load_dict_cached(path: str) -> pd.DataFrame:
    dd = pd.read_csv(path, encoding="utf-8-sig")
    if dd.shape[0] != 234 or dd.columns.tolist() != ["列名", "量纲类别"]:
        raise RuntimeError(f"[停机·MOD-01§七] 量纲字典行列数/列名不符: shape={dd.shape} "
                           f"columns={dd.columns.tolist()}（期望 234 行×[列名,量纲类别]）")
    counts = dd["量纲类别"].value_counts().to_dict()
    expect = {CLASS_LOG10: 173, CLASS_RAW: 48, CLASS_PHYS: 6, CLASS_SUM: 4, CLASS_ID: 3}
    if counts != expect:
        raise RuntimeError(f"[停机·MOD-01§七] 量纲字典五类计数不符: {counts} ≠ {expect}（R30/F1）")
    return dd


def load_dict(path: str | None = None) -> pd.DataFrame:
    """-> 量纲字典（234 行，五类计数断言）。"""
    return _load_dict_cached(path or _DICT_PATH)


def _rebuild_thresholds_from_8xlsx() -> pd.DataFrame:
    """唯一允许的 8.xlsx 直读例外：中间档缺失时重建官方阈值缓存（MOD-01 §七）。"""
    df = pd.read_excel(os.path.join(ATT, "8.xlsx"), sheet_name="Sensory thresholds")
    val_col = "threshold_mean"
    if val_col not in df.columns:
        raise RuntimeError("[停机·MOD-01§七] 8.xlsx Sensory thresholds 缺 threshold_mean 列")
    df = df[df[val_col].notna()][["field_name_R", val_col, "unit"]].reset_index(drop=True)
    return df


@functools.lru_cache(maxsize=2)
def _load_thresholds_cached(path: str) -> dict[str, tuple[float, str]]:
    if os.path.exists(path):
        df = pd.read_csv(path, encoding="utf-8-sig")
    else:
        print("[声明·MOD-01§七 唯一直读例外] 官方阈值中间档缺失，回退直读 8.xlsx 重建缓存")
        df = _rebuild_thresholds_from_8xlsx()
        if os.path.normpath(path) == os.path.normpath(_THR_PATH):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            df.to_csv(path, index=False, encoding="utf-8-sig")
    if df.shape[0] != 43 or not {"field_name_R", "threshold_mean", "unit"} <= set(df.columns):
        raise RuntimeError(f"[停机·MOD-01§七] 官方阈值表不符: shape={df.shape}（期望 43 行）")
    thr: dict[str, tuple[float, str]] = {}
    for _, r in df.iterrows():
        v = float(r["threshold_mean"])
        if not (np.isfinite(v) and v > 0):
            raise RuntimeError(f"[停机·MOD-01§七] 阈值非有限正数: {r['field_name_R']}={v}")
        thr[str(r["field_name_R"])] = (v, str(r["unit"]))
    return thr


def load_thresholds(path: str | None = None) -> dict[str, tuple[float, str]]:
    """-> {field_name_R: (threshold_mean, unit)}，8.xlsx Sensory thresholds 43 行有值。"""
    return _load_thresholds_cached(path or _THR_PATH)


@functools.lru_cache(maxsize=1)
def load_lit_thresholds(path: str | None = None) -> tuple[dict[str, tuple[float, str]], float]:
    """-> (lit, oav_ref)。lit 主字典=文献阈值表主值行（t2n 0.05/eugenol 40/limonene 200），
    敏感性行（0.035/0.1/500）与 M4-S8 回退行不入；oav_ref 读锚点表校验、硬编码兜底 10.0。"""
    df = pd.read_csv(path or _LIT_PATH, encoding="utf-8-sig")
    main_rows = df[(df["类别"].isin(["档2-a", "档2-b"]))
                   & (df["备注"].isin(["主值", "二手性质披露"]))]
    lit: dict[str, tuple[float, str]] = {}
    for _, r in main_rows.iterrows():
        comp = str(r["compound"]).split(" (")[0].strip()  # "X.E..2.nonenal (t2n)"→"X.E..2.nonenal"
        lit[comp] = (float(r["threshold_value"]), str(r["备注"]))
    oav_ref = 10.0
    try:
        ref = pd.read_csv(_OAVREF_PATH, encoding="utf-8-sig")
        row = ref[ref["参数"].astype(str).str.contains("主锚", na=False)]
        if len(row) == 1:
            oav_ref = float(str(row.iloc[0]["取值"]).split()[0])
    except Exception:
        pass  # 硬编码兜底 10.0（MOD-01 §二）
    return lit, oav_ref


# ---------------------------------------------------------------------------
# 特征空间（R01：先插补后变换）
# ---------------------------------------------------------------------------
def _impute_group_median(d1: pd.DataFrame, style_col: str) -> pd.DataFrame:
    """1.csv 存储值空间：风格组内中位数插补（兜底全列中位数）。无行删除。"""
    df = d1.copy()
    for col in df.columns:
        if col in ID_COLS:
            continue
        s = df[col]
        if s.isna().any():
            grp = s.groupby(df[style_col]).transform("median")
            s = s.fillna(grp)
            if s.isna().any():          # 兜底：全列中位数
                s = s.fillna(s.median())
        df[col] = s
    return df


def _eps_of(col_vals: pd.Series) -> float:
    """ε = 0.5 × 该列插补后最小正值（0/负不计入亦不剔除，R01）。"""
    pos = col_vals[col_vals > 0]
    if len(pos) == 0:
        return 1e-12  # 防御式：全非正列（真实 231 列不出现）
    return 0.5 * float(pos.min())


def feature_space(d1: pd.DataFrame | None = None,
                  dd: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """-> (X_norm, X_conc)，列=1.csv 231 特征列原序、行=1.csv 原行序、无 NaN。

    R01 逐字：先在存储值空间插补（风格组内中位数、兜底全列中位数）；
    后变换——log10浓度/理化log10：Xn=原值、Xc=10^x；
    原始浓度/派生汇总：Xc=插补后原值、Xn=log10(c+ε)，ε=0.5×插补后最小正值。
    """
    if d1 is None:
        d1 = load_raw()[0]
    if dd is None:
        dd = load_dict()
    cls_map = dict(zip(dd["列名"], dd["量纲类别"]))
    feats = [c for c in d1.columns if c not in ID_COLS]
    missing = [c for c in feats if c not in cls_map]
    if missing:
        raise RuntimeError(f"[停机·MOD-01§七] 量纲字典未覆盖特征列: {missing[:5]}")
    imp = _impute_group_median(d1, "tasting_category_fine")
    Xn = pd.DataFrame(index=d1.index)
    Xc = pd.DataFrame(index=d1.index)
    for col in feats:
        v = imp[col].astype(float)
        cls = cls_map[col]
        if cls in (CLASS_LOG10, CLASS_PHYS):
            Xn[col] = v
            Xc[col] = np.power(10.0, v)
        elif cls in (CLASS_RAW, CLASS_SUM):
            Xc[col] = v
            eps = _eps_of(v)
            arg = v + eps
            # R01 偏离登记：派生汇总列实测含负值（esters/acids/sulfur_sum 共 57 格），
            # "+ε 平移可 log"不成立。默认将 +ε 后非正参数下限截至 ε（与 0 值同点，
            # "低于正值下限"语义）；无行删除、无值删除、不改数。
            Xn[col] = np.log10(np.maximum(arg, eps))
        else:
            raise RuntimeError(f"[停机·MOD-01§七] 特征列被归档为标识符: {col}")
    if Xn.isna().any().any() or Xc.isna().any().any():
        raise RuntimeError("[停机·MOD-01§七] 插补后仍含 NaN（防御式断言）")
    if not np.isfinite(Xc.to_numpy()).all():
        raise RuntimeError("[停机·MOD-01§七] X_conc 含非有限值")
    return Xn, Xc


# ---------------------------------------------------------------------------
# OAV（三档口径：官方档1 优先 → 文献档2 → 调用方防 KeyError）
# ---------------------------------------------------------------------------
_UG_PER = {"ug/L": 1.0, "μg/L": 1.0, "mg/L": 1e3, "g/L": 1e6, "ng/L": 1e-3}
_NATIVE_UNITS = {"IBU", "v/v", "PSI", "EBC", "pH"}  # 理化锚原生量纲（裁定书 §四-2）
_COL_SUFFIX_UNIT = {".g.L.": "g/L", ".mg.L.": "mg/L", ".ug.L.": "ug/L"}


def _col_declared_unit(col: str) -> str | None:
    for suf, u in _COL_SUFFIX_UNIT.items():
        if col.endswith(suf):
            return u
    return None


def oav_series(Xc: pd.DataFrame, col: str, thr_table: dict, lit: dict) -> tuple[pd.Series, str]:
    """-> (OAV=浓度/阈值, 标注串)。

    单位口径（裁定书 §四-2 + D6-P1 "native 单位一致"）：8.xlsx 阈值与 1.csv 列
    同源同单位（DMS/CS2/DES/H2S ug/L、acetaldehyde/ethyl_acetate mg/L、iron mg/L、
    后缀列随列名）——OAV=原生量纲比值；理化锚（IBU/v/v）原生比值。
    仅当列名显式后缀单位与阈值单位不一致时，双侧统一换算 μg/L（g/L×1e6、mg/L×1e3）。
    文献档2 阈值一律 μg/L，1.csv 无后缀化合物列按同源 μg/L 原生比值。
    """
    vals = Xc[col].astype(float).to_numpy()
    anomalies = int(np.sum(~np.isfinite(vals) | (vals <= 0)))
    if col in thr_table:
        thr, unit = thr_table[col]
        col_unit = _col_declared_unit(col)
        if (unit not in _NATIVE_UNITS and col_unit is not None
                and col_unit != unit):
            oav = (vals * _UG_PER[col_unit]) / (thr * _UG_PER.get(unit, 1.0))
        else:
            oav = vals / thr                      # 原生量纲比值（同源同单位）
        label = f"官方档1(8.xlsx,{col}={thr:g}{unit})"
    elif col in lit:
        thr, note = lit[col]
        col_unit = _col_declared_unit(col)
        factor = _UG_PER[col_unit] if col_unit else 1.0
        oav = (vals * factor) / thr               # 文献阈值 μg/L 基准
        label = f"文献档2({col}={thr:g}μg/L,{note})"
    else:
        raise KeyError(f"[停机·q1 前置] 列 {col} 无官方/文献阈值（调用方须先防）")
    if anomalies:
        label += f";异常值标记:{anomalies}个(非有限/非正)"
    return pd.Series(oav, index=Xc.index, name=col), label


# ---------------------------------------------------------------------------
# 风格分组 / 感官维 roster / 协议卡 52 维
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _style_groups_cached() -> dict[str, list[int]]:
    d1 = load_raw()[0]
    sg: dict[str, list[int]] = {}
    for name, grp in d1.groupby("tasting_category_fine", sort=True):
        sg[str(name)] = [int(i) for i in grp.index]
    if len(sg) != 22:
        raise RuntimeError(f"[停机·MOD-01§七] 风格组数 {len(sg)} ≠ 22")
    return sg


def style_groups(d1: pd.DataFrame | None = None) -> dict[str, list[int]]:
    """-> {风格原值: [0 基行号]}，22 键（"Pils/Lager" 斜杠原值）。"""
    if d1 is not None:
        return {str(k): [int(i) for i in g.index]
                for k, g in d1.groupby("tasting_category_fine", sort=True)}
    return _style_groups_cached()


@functools.lru_cache(maxsize=1)
def _sensory_dims_cached() -> tuple[str, ...]:
    d4 = load_raw()[1]
    dims = [c for c in d4.columns if c not in ID_COLS]
    if len(dims) != 50:
        raise RuntimeError(f"[停机·MOD-01§七] 感官维数 {len(dims)} ≠ 50")
    return tuple(dims)


def sensory_dims(d4: pd.DataFrame | None = None) -> list[str]:
    """-> 4.csv 除 ID_COLS 外 50 维列名（原序）。"""
    if d4 is not None:
        dims = [c for c in d4.columns if c not in ID_COLS]
        if len(dims) != 50:
            raise RuntimeError(f"[停机·MOD-01§七] 感官维数 {len(dims)} ≠ 50")
        return dims
    return list(_sensory_dims_cached())


@functools.lru_cache(maxsize=1)
def _protocol_card_dims_cached() -> dict:
    m = pd.read_csv(_CARD52_PATH, encoding="utf-8-sig")
    if m.shape[0] != 52:
        raise RuntimeError(f"[停机·MOD-01§七] 3xlsx_52维映射.csv 行数 {m.shape[0]} ≠ 52")
    card_dims = [str(x) for x in m["归一维度名"]]
    from collections import Counter
    if Counter(card_dims) != Counter(sensory_dims()) + Counter(CARD_ONLY_DIMS):
        raise RuntimeError("[停机·MOD-01§七] card_dims 与 sensory_dims∪card_only 不闭合（映射档损坏）")
    vc = m["行类型"].value_counts().to_dict()
    if vc.get("强度", 0) != 28 or vc.get("子项", 0) != 24:
        raise RuntimeError(f"[停机·MOD-01§七] 52 维行型构成不符: {vc}（期望 强度28+子项24）")
    return {"summary_dims": 50, "card_only": list(CARD_ONLY_DIMS), "card_dims": card_dims}


def protocol_card_dims() -> dict:
    """-> {"summary_dims":50, "card_only":[A,F_acetaldehyde], "card_dims": 52 归一名}。"""
    return _protocol_card_dims_cached()
