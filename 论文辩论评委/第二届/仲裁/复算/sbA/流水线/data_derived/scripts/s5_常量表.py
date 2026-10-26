# -*- coding: utf-8 -*-
r"""
s5_常量表.py —— 任务5：常量表两件 + 官方阈值抽取（规格 §二.5 / §1.5 内联常量逐字重建）

1. 文献阈值表.csv（schema: compound,sensory_dimension,threshold_value,unit,
   source_citation,DOI_or_link,类别,备注）——内容逐字取自规格 §1.5 文献阈值表：
   t2n 主值 0.05 + 敏感性 0.035/0.1 两行、eugenol 40、limonene R-200 主值 + S-500、
   IBU 4–7 取 5、pH/CO2/ethanol 无单点阈值回退行（按维度拆三行，schema 单维字段）。
2. OAV_ref锚点表.csv —— OAV_ref=10 主锚、敏感性区间 [10,100]、双重性质披露
   （文献惯例 OAV≥10=风味主导 + 本文工作约定）。
3. 中间档\官方阈值表_8xlsx.csv —— 从 8.xlsx 'Sensory thresholds'（261 行中 43 行
   threshold_mean 有值）抽取 field_name_R,threshold_mean,unit，供 common.py
   load_thresholds 使用；并与规格 §1.5 例举值对账（偏差如实打印）。

产物：
  流水线\data_derived\文献阈值表.csv
  流水线\data_derived\OAV_ref锚点表.csv
  流水线\data_derived\中间档\官方阈值表_8xlsx.csv
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
ATT = ROOT / "附件"
DERIVED = ROOT / "流水线" / "data_derived"
MID = DERIVED / "中间档"

# ---------------- 规格 §1.5 文献阈值表（逐字） ----------------
LIT_ROWS = [
    # compound, sensory_dimension, threshold_value, unit, source_citation, DOI_or_link, 类别, 备注
    ("X.E..2.nonenal (t2n)", "stale_hops", 0.05, "μg/L",
     "Santos 2003, J Chromatogr A 985:395-402", "10.1016/s0021-9673(02)01396-1", "档2-a", "主值"),
    ("X.E..2.nonenal (t2n)", "stale_hops", 0.035, "μg/L",
     "Liégeois 2002, J Agric Food Chem 50:7634-7638", "-", "档2-a", "敏感性下界"),
    ("X.E..2.nonenal (t2n)", "stale_hops", 0.1, "μg/L",
     "区间惯用上限", "-", "档2-a", "敏感性上界"),
    ("eugenol", "clove", 40, "μg/L",
     "MDPI Foods 2025, 14(24):4287 综述转引", "-", "档2-b", "二手性质披露"),
    ("limonene (R-(+))", "orange", 200, "μg/L",
     "Chigo-Hernandez 2023, Foods PMC10297329", "PMC10297329", "档2-b", "主值"),
    ("limonene (S-(-))", "orange", 500, "μg/L",
     "Chigo-Hernandez 2023, Foods PMC10297329", "PMC10297329", "档2-b",
     "1.csv 未拆分对映体取 R 型并披露"),
    ("IBU（理化参考）", "bitterness", 5, "IBU",
     "酿造学通识（二手）", "-", "M4-S8", "感知下界 4–7 取 5 佐证"),
    ("pH", "acidity", "无单点阈值", "-",
     "浓度响应/交互型文献存在，按 M4-S8 回退统计锚", "-", "M4-S8", "回退行"),
    ("CO2", "carbonation", "无单点阈值", "-",
     "浓度响应/交互型文献存在，按 M4-S8 回退统计锚", "-", "M4-S8", "回退行"),
    ("ethanol", "alcohol", "无单点阈值", "-",
     "浓度响应/交互型文献存在，按 M4-S8 回退统计锚", "-", "M4-S8", "回退行"),
]

# 规格 §1.5 官方阈值例举（用于对账，以 8.xlsx 实测为准）
SPEC_OFFICIAL = {
    "DMS": (17.25, "ug/L"), "X2.3.butanedione": (0.299, "mg/L"), "X4VG": (0.206, "mg/L"),
    "lactic_acid.mg.L.": (416.7, "mg/L"), "acetic_acid.g.L.": (0.14, "g/L"),
    "linalool": (0.027, "μg/L"), "iron": (0.1, "mg/L"), "ethanol..v.v.": (1.757, "%vol"),
    "bitterness": (5, "IBU"), "acetaldehyde": (50, "mg/L"),
}


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    MID.mkdir(parents=True, exist_ok=True)

    # 1. 文献阈值表
    lit = pd.DataFrame(LIT_ROWS, columns=[
        "compound", "sensory_dimension", "threshold_value", "unit",
        "source_citation", "DOI_or_link", "类别", "备注"])
    lit.to_csv(DERIVED / "文献阈值表.csv", index=False, encoding="utf-8-sig")
    print(f"[s5] 文献阈值表 {lit.shape}（t2n 3 行 + eugenol/limonene 3 行 + IBU 1 行 + 回退 3 行）")

    # 2. OAV_ref 锚点表
    oav = pd.DataFrame([
        {"参数": "OAV_ref 主锚", "取值": 10,
         "性质": "文献惯例 + 工作约定（双重性质）",
         "依据与披露": "文献惯例 OAV≥10=风味主导；本文以 10 为切点主锚属工作约定；双重性质在此披露"},
        {"参数": "敏感性区间下界", "取值": 10, "性质": "工作约定",
         "依据与披露": "D1 OAV_ref 敏感性实验下档（与主锚同值，区间为闭区间 [10,100]）"},
        {"参数": "敏感性区间上界", "取值": 100, "性质": "工作约定",
         "依据与披露": "D1 OAV_ref 敏感性实验上档"},
        {"参数": "切点分档规则", "取值": "o_ℓ = OAV_ref^((ℓ−1)/5), ℓ=1..6", "性质": "工作约定（Fechner 对数等比分档）",
         "依据与披露": "OAV=1 锚 1 级下界、OAV_ref 锚 6 级；规格 §3.4 切点公式备查"},
    ])
    oav.to_csv(DERIVED / "OAV_ref锚点表.csv", index=False, encoding="utf-8-sig")
    print(f"[s5] OAV_ref锚点表 {oav.shape}（主锚 10、敏感性 [10,100]、双重性质披露在位）")

    # 3. 官方阈值抽取（档 1）
    st = pd.read_excel(ATT / "8.xlsx", sheet_name="Sensory thresholds")
    off = st[st["threshold_mean"].notna()][["field_name_R", "threshold_mean", "unit"]].copy()
    off["threshold_mean"] = off["threshold_mean"].astype(float).round(6)
    off.to_csv(MID / "官方阈值表_8xlsx.csv", index=False, encoding="utf-8-sig")
    print(f"[s5] 官方阈值表 {off.shape}（Sensory thresholds 261 行中 threshold_mean 有值 43 行）")

    # 与规格 §1.5 例举对账
    lut = dict(zip(off["field_name_R"], zip(off["threshold_mean"], off["unit"].astype(str))))
    print("[s5] 官方阈值 vs 规格 §1.5 例举对账：")
    n_ok = 0
    for k, (v_spec, u_spec) in SPEC_OFFICIAL.items():
        if k not in lut:
            print(f"    {k}: 规格例举 {v_spec} {u_spec} | 8.xlsx 无该 field_name_R（偏差如实披露）")
            continue
        v_x, u_x = lut[k]
        val_ok = abs(v_x - v_spec) / (abs(v_spec) if v_spec else 1) < 0.01
        unit_note = "" if u_x.strip().lower() == u_spec.strip().lower() else f"（单位差异：8.xlsx={u_x}）"
        n_ok += val_ok
        print(f"    {k}: 8.xlsx={v_x} {u_x} vs 规格={v_spec} {u_spec} "
              f"{'数值一致' if val_ok else '数值偏差>1%'}{unit_note}")
    print(f"[s5] 对账小结：{n_ok}/{len(SPEC_OFFICIAL)} 数值一致（linalool 单位以 8.xlsx mg/L 为准——"
          f"规格 §1.5 亦规定官方档一律取 8.xlsx threshold_mean）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
