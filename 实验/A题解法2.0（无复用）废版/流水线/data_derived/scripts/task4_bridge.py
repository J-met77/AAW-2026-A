# -*- coding: utf-8 -*-
"""阶段1-5 感官标签桥接表：感官标签桥接表.csv（94 行全通）

- 5.csv 50 个长名（Trained panel 维长名）经 8.xlsx "Sensory names"
  CleanName_PanelFeedback 桥接至 4.csv 维度代码（R_name，50 个全通）；
  注意 SN 表内含 OOXML 转义回车（"_x000D_"），须反转义后做空白归一匹配
  （如 5.csv "Overall appreciation\\r\\n(Trained panel)"）；
- 6.csv 44 个化合物行名经 命名映射-终版.csv（name_2csv→col_1csv，空白/
  大小写归一匹配）桥接至 1.csv 化合物列（44 个全通）——供 6.csv 逐格参照
  与化学侧对齐使用；
- 输出列：原始名称 / 桥接目标代码（契约钉死）+ 来源表 / 目标类型。
"""
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code" / "src"))
import common  # noqa: E402


def norm_label(s: str) -> str:
    """标签归一：OOXML 转义回车反转义 → 空白折叠 → 去首尾 → 小写。"""
    s = str(s).replace("_x000D_", " ").replace("\r", " ").replace("\n", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def main() -> int:
    d1, _d4, d5, d6, _d7 = common.load_raw()
    sn = pd.read_excel(common.ATT / "8.xlsx", sheet_name="Sensory names")
    mp = pd.read_csv(common.MAP_FINAL_CSV, encoding="utf-8-sig")
    dims4 = common.sensory_dims()

    # ---- 5.csv 长名 → 4.csv 维代码 ----
    tp = sn[sn["dataset"] == "Trained panel"]
    sn_map = {}
    for _, r in tp.iterrows():
        sn_map[norm_label(r["CleanName_PanelFeedback"])] = str(r["R_name"])
    rows5, miss5 = [], []
    for nm in d5.index:
        code = sn_map.get(norm_label(nm))
        if code is None:
            miss5.append(str(nm))
        else:
            rows5.append({"原始名称": str(nm), "桥接目标代码": code,
                          "来源表": "5.csv", "目标类型": "4csv维代码"})
    print(f"[task4] 5.csv 长名桥接 {len(rows5)}/50；缺失 {miss5}")

    # ---- 6.csv 化合物名 → 1.csv 化合物列 ----
    mp_map = {}
    for _, r in mp.iterrows():
        mp_map[norm_label(r["name_2csv"])] = str(r["col_1csv"])
    rows6, miss6 = [], []
    for nm in d6.index:
        code = mp_map.get(norm_label(nm))
        if code is None:
            miss6.append(str(nm))
        else:
            rows6.append({"原始名称": str(nm), "桥接目标代码": code,
                          "来源表": "6.csv", "目标类型": "1csv化合物列"})
    print(f"[task4] 6.csv 化合物名桥接 {len(rows6)}/44；缺失 {miss6}")

    if miss5 or miss6:
        print(f"[task4][失败] 桥接未全通：5.csv 缺 {miss5}；6.csv 缺 {miss6}")
        return 1

    br = pd.DataFrame(rows5 + rows6)
    assert len(br) == 94, f"桥接表 {len(br)} 行 ≠ 94"
    # 目标代码合法性
    bad5 = set(br.loc[br["来源表"] == "5.csv", "桥接目标代码"]) - set(dims4)
    bad6 = set(br.loc[br["来源表"] == "6.csv", "桥接目标代码"]) - set(d1.columns)
    if bad5 or bad6:
        print(f"[task4][失败] 目标代码越界: 5csv→{bad5} 6csv→{bad6}")
        return 1

    common.DERIVED.mkdir(parents=True, exist_ok=True)
    br.to_csv(common.BRIDGE_CSV, index=False, encoding="utf-8-sig")
    print(f"[task4] 写出 {common.BRIDGE_CSV}（{len(br)} 行 = 50+44，94/94 全通，utf-8-sig）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
