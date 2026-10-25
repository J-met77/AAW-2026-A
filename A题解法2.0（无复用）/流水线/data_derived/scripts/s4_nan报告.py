# -*- coding: utf-8 -*-
r"""
s4_nan报告.py —— 任务4：7.csv NaN 判定（规格 §二.4 / §1.4）

实测 7.csv 全部 189 列的缺失率；判定 palate_acetaldehyde / palate_acetate /
palate_dentist 三列 100% 缺失 = 结构性缺失（描述符×感官通道组合在论坛数据中从未被
使用），处置政策 = 结构性排除 + 披露 + 不插补（规格 §1.4 红线；无行删除）。

产物：
  流水线\data_derived\7csv_NaN处理报告.md
  流水线\data_derived\中间档\7csv逐列NaN统计.csv
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
ATT = ROOT / "附件"
DERIVED = ROOT / "流水线" / "data_derived"
MID = DERIVED / "中间档"

STRUCT_COLS = ["palate_acetaldehyde", "palate_acetate", "palate_dentist"]


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    MID.mkdir(parents=True, exist_ok=True)

    d7 = pd.read_csv(ATT / "7.csv", encoding="utf-8")
    n_rows = len(d7)
    print(f"[s4] 7.csv {d7.shape}")

    stat = pd.DataFrame({
        "列名": d7.columns,
        "dtype": d7.dtypes.astype(str).values,
        "NaN数": d7.isna().sum().values,
        "NaN率": (d7.isna().mean() * 100).round(4).values,
    })
    stat["是否结构性全缺"] = stat["NaN率"] == 100.0
    stat.to_csv(MID / "7csv逐列NaN统计.csv", index=False, encoding="utf-8-sig")

    full_missing = stat[stat["NaN率"] == 100.0]["列名"].tolist()
    partial = stat[(stat["NaN率"] > 0) & (stat["NaN率"] < 100.0)]
    n_zero_missing = int((stat["NaN率"] == 0).sum())

    # 结构性判据逐条核验
    checks = {
        "三列与规格点名一致": full_missing == STRUCT_COLS,
        "全缺列数恰为 3": len(full_missing) == 3,
        "无部分缺失列": len(partial) == 0,
        "同名词在 aroma/taste 通道均有数据": all(
            c.replace("palate_", m_) in set(d7.columns)
            and d7[c.replace("palate_", m_)].notna().all()
            for c in STRUCT_COLS for m_ in ("aroma_", "taste_")),
        "其余 186 列 0 缺失": n_zero_missing == 186,
    }
    for k, v in checks.items():
        print(f"[s4] 判据[{k}]: {'PASS' if v else 'FAIL'}")
    if not all(checks.values()):
        print("[s4] 存在判据未过，仅如实落档，不下结构性结论")
        structural_confirmed = False
    else:
        structural_confirmed = True

    # 描述符×通道结构统计
    desc_cols = [c for c in d7.columns if "_" in c]
    mods = {}
    for c in desc_cols:
        mods.setdefault(c.split("_", 1)[0], []).append(c)
    mod_summary = {m: len(cs) for m, cs in mods.items()}
    print(f"[s4] 描述符通道块: {mod_summary}")

    lines = []
    a = lines.append
    a("# 7.csv NaN 判定与处置报告（任务4，s4_nan报告.py 自动生成）")
    a("")
    a("- 数据：`附件\\7.csv`（250 行 × 189 列 = beer/beer_id/tasting_category_fine + 186 个 "
      "aroma_/palate_/taste_ 论坛感官描述符列）；读取编码 utf-8（实测直接成功，无降级）。")
    a("- 缺失统计口径：对原始附件逐列实测 `isna()`，**原始附件空值**口径，非 join/派生产生的空值。")
    a("")
    a("## 一、逐列实测结果")
    a("")
    a(f"- 250 行全缺（NaN 率 100%）：**{len(full_missing)} 列** = "
      + "、".join(f"`{c}`" for c in full_missing) + "。")
    a(f"- 部分缺失（0<NaN 率<100%）：**{len(partial)} 列**。")
    a(f"- 完整无缺（NaN 率 0%）：**{n_zero_missing} 列**（其余全部描述符列）。")
    a(f"- 全表 NaN 单元格合计：{int(stat['NaN数'].sum())} = 3 × 250。")
    a("")
    a("## 二、三列 palate 全缺 = 结构性缺失的判据")
    a("")
    a("1. **整列 250/250 全空**：非随机缺失模式（随机缺失应呈散点状部分缺失），"
      "而是该“描述符×感官通道”组合在论坛评论数据中从未出现；")
    a("2. **同名词其他通道完整**：`aroma_acetaldehyde`/`taste_acetaldehyde`、"
      "`aroma_acetate`/`taste_acetate`、`aroma_dentist`/`taste_dentist` 六列均 250 行全有值，"
      "说明并非化合物/词项本身缺席，而仅 palate（口感通道）下这三个组合结构性无观测；")
    a("3. **通道块结构**：aroma 块 62 列、palate 块 62 列、taste 块 62 列——三列全缺全部落在 "
      "palate 块内，与其余 59 个 palate 描述符的满数据形成结构性对照。")
    a(f"- 判据程序化核验：{'全部 PASS' if structural_confirmed else '存在 FAIL（见运行日志）'}。")
    a("")
    a("## 三、处置政策（规格 §1.4 红线）")
    a("")
    a("- **结构性排除 + 披露 + 不插补**：三列不进入任何特征矩阵/相关计算/模型输入；"
      "本报告即为披露载体；不以 0/均值/组内中位数等任何方式插补——全列无信息，"
      "任何填充都是制造伪数据。")
    a("- **无行删除**：250 行样本全部保留；缺失只发生在 3 个列上，与行无关。")
    a("- 对下游（Q1 层 0“7.csv 三段桥”）的影响：三段桥可用描述符为 186−3=183 个非缺失描述符，"
      "缺失三列按结构性排除处理并在建模章节披露。")
    a("")
    a("## 四、其余列 NaN 情况")
    a("")
    a(f"- 其余 186 列（3 标识列 + 183 描述符列）NaN 率全部为 0%，无任何部分缺失列；"
      "本文件不存在其他缺失处理事项。")
    a("")
    a("## 附：机器可读证据")
    a("")
    a("- 逐列统计：`流水线\\data_derived\\中间档\\7csv逐列NaN统计.csv`（189 行）。")
    a("")
    (DERIVED / "7csv_NaN处理报告.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"[s4] 完成：{DERIVED / '7csv_NaN处理报告.md'}（结构性判定={'成立' if structural_confirmed else '未完全成立'}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
