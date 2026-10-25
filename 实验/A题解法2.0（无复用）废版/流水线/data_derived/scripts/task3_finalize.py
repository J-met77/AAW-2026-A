# -*- coding: utf-8 -*-
"""阶段1-4 命名映射终版落盘：命名映射-终版.csv（231 条）

- 内容与初版逐条一致（验证器只复核、不改写——终版与初版映射字段必须完全
  相同，否则退出非零）；附加验证证据列（spearman最大偏差/验证通过/argmin排他）；
- 若存在未通过验证或 fuzzy 非排他条目：非零退出并点名（DG-B 精神，不上报
  不落"可用"终版）。
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code" / "src"))
import common  # noqa: E402

DETAIL_CSV = common.DERIVED / "命名映射-验证明细.csv"


def main() -> int:
    init = pd.read_csv(common.PIPE.parent / "输入" / "命名映射-2csv到1csv-初版.csv")
    det = pd.read_csv(DETAIL_CSV, encoding="utf-8-sig")
    assert len(det) == 231, f"验证明细 {len(det)} 行 ≠ 231"

    # 终版映射字段与初版逐条一致（只复核不改写）
    key = ["name_2csv", "col_1csv", "match_type"]
    same = init.merge(det[key], on=key, how="outer", indicator=True)
    n_same = int((same["_merge"] == "both").sum())
    if n_same != 231:
        diff = same[same["_merge"] != "both"]
        print(f"[task3f][失败] 终版映射字段与初版不一致 {231 - n_same} 条：\n{diff.head(20)}")
        return 1

    if not det["验证通过"].all():
        bad = det.loc[~det["验证通过"], ["name_2csv", "col_1csv", "spearman最大偏差"]]
        print(f"[task3f][失败] 存在未通过 Spearman 验证的映射：\n{bad.to_string(index=False)}")
        return 1
    fz = det[det["match_type"].str.contains("fuzzy")]
    if len(fz) and not fz["argmin排他"].astype(bool).all():
        bad = fz[~fz["argmin排他"].astype(bool)][["name_2csv", "col_1csv", "argmin列"]]
        print(f"[task3f][失败] 存在 fuzzy 非排他条目：\n{bad.to_string(index=False)}")
        return 1

    out = det.copy()
    out["备注"] = ""
    common.DERIVED.mkdir(parents=True, exist_ok=True)
    out.to_csv(common.MAP_FINAL_CSV, index=False, encoding="utf-8-sig")
    print(f"[task3f] 写出 {common.MAP_FINAL_CSV}（{len(out)} 行，全部验证通过，"
          f"最大偏差 {det['spearman最大偏差'].max():.3g}，utf-8-sig）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
