# -*- coding: utf-8 -*-
"""阶段1-2 量纲字典终检 + 内联常量两表落盘

1. 终检 量纲字典-正式版.csv：234 行全覆盖、类别计数与规格 §1.3 一致、
   共享 70 列对账证据在位、类别取值合法；
2. 按规格 §1.5 内联常量逐字重建 文献阈值表.csv 与 OAV_ref锚点表.csv
   （schema：compound,sensory_dimension,threshold_value,unit,source_citation,
   DOI_or_link,类别,备注；不联网、不外推——仅转写规格内联值）。
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code" / "src"))
import common  # noqa: E402

EXPECT = {"log10浓度": 173, "原始浓度": 48, "理化log10": 6, "派生汇总": 4, "标识符": 3}
ALLOWED = set(EXPECT)

# ---------------------------------------------------------------------------
# 规格 §1.5 内联常量（逐字转写；行序=规格表序）
# ---------------------------------------------------------------------------
LIT_ROWS = [
    # compound, sensory_dimension, threshold_value, unit, source_citation, DOI_or_link, 类别, 备注
    ("X.E..2.nonenal (t2n)", "stale_hops", 0.05, "μg/L",
     "Santos 2003, J Chromatogr A 985:395-402",
     "10.1016/s0021-9673(02)01396-1", "档2-a", "主值"),
    ("X.E..2.nonenal (t2n)", "stale_hops", 0.035, "μg/L",
     "Liégeois 2002, J Agric Food Chem 50:7634-7638",
     "J Agric Food Chem 50:7634-7638", "档2-a", "敏感性下界（规格未给 DOI，转写文献定位符）"),
    ("X.E..2.nonenal (t2n)", "stale_hops", 0.1, "μg/L",
     "区间惯用上限",
     "区间惯用上限", "档2-a", "敏感性上界"),
    ("eugenol", "clove", 40, "μg/L",
     "MDPI Foods 2025, 14(24):4287 综述转引",
     "MDPI Foods 2025, 14(24):4287", "档2-b", "综述转引；二手性质披露"),
    ("limonene (R-(+))", "orange", 200, "μg/L",
     "Chigo-Hernandez 2023, Foods PMC10297329",
     "PMC10297329", "档2-b", "主值"),
    ("limonene (S-(-))", "orange", 500, "μg/L",
     "Chigo-Hernandez 2023, Foods PMC10297329",
     "PMC10297329", "档2-b", "1.csv 未拆分对映体取 R 型并披露"),
    ("IBU（理化参考）", "bitterness", 5, "IBU",
     "酿造学通识（二手）",
     "", "M4-S8", "感知下界 4–7（取 5 佐证）"),
    ("pH / CO2 / ethanol", "acidity/carbonation/alcohol", None, "—",
     "浓度响应/交互型文献存在",
     "", "M4-S8", "无单点阈值；按 M4-S8 回退统计锚"),
]

OAVREF_ROWS = [
    # 名称, 值, 角色, 依据, 备注
    ("OAV_ref", 10.0, "主锚（化学锚 6 级上界；o_ℓ=OAV_ref^((ℓ−1)/5), ℓ=1..6）",
     "文献惯例 OAV≥10=风味主导 + 本文工作约定", "双重性质披露"),
    ("OAV_ref_alt", 100.0, "敏感性替代锚（D1：ref=10 vs 100 全化学锚维逐格等级差异）",
     "敏感性区间 [10,100] 上端", "用于 D1 OAVref 敏感性实验"),
]


def finalize_dict() -> bool:
    dd = pd.read_csv(common.DICT_CSV, encoding="utf-8-sig")
    d1 = common.load_raw()[0]
    ok = True
    if len(dd) != 234:
        print(f"[task8f][失败] 字典 {len(dd)} 行 ≠ 234")
        ok = False
    if set(dd["列名"]) != set(d1.columns) or dd["列名"].nunique() != 234:
        print("[task8f][失败] 字典列覆盖与 1.csv 不一致或存在重复")
        ok = False
    counts = dd["量纲类别"].value_counts().to_dict()
    for k, v in EXPECT.items():
        if counts.get(k, 0) != v:
            print(f"[task8f][失败] 类别 {k} 计数 {counts.get(k, 0)} ≠ {v}")
            ok = False
    if not set(dd["量纲类别"]) <= ALLOWED:
        print(f"[task8f][失败] 非法类别: {set(dd['量纲类别']) - ALLOWED}")
        ok = False
    n_evid = dd["校准集列名"].notna().sum() if "校准集列名" in dd.columns else 0
    if n_evid < 70:
        print(f"[task8f][失败] 共享列对账证据仅 {n_evid} 行（应≥70）")
        ok = False
    # 理化 6 列红线
    phys = set(dd.loc[dd["量纲类别"] == "理化log10", "列名"])
    if phys != common.PHYSIOCHEM_LOG10:
        print(f"[task8f][失败] 理化log10 六列不符: {phys}")
        ok = False
    print(f"[task8f] 字典终检 {'通过' if ok else '失败'}：234 行，计数 {counts}，对账证据 {n_evid} 行")
    return ok


def write_lit_tables() -> None:
    lit = pd.DataFrame(
        LIT_ROWS,
        columns=["compound", "sensory_dimension", "threshold_value", "unit",
                 "source_citation", "DOI_or_link", "类别", "备注"],
    )
    lit.to_csv(common.LIT_CSV, index=False, encoding="utf-8-sig")
    ref = pd.DataFrame(OAVREF_ROWS, columns=["名称", "值", "角色", "依据", "备注"])
    ref.to_csv(common.OAVREF_CSV, index=False, encoding="utf-8-sig")
    print(f"[task8f] 写出 {common.LIT_CSV}（{len(lit)} 行）与 {common.OAVREF_CSV}（{len(ref)} 行）")


def main() -> int:
    ok = finalize_dict()
    write_lit_tables()
    if not ok:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
