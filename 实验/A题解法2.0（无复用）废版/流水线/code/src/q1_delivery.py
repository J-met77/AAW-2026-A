# -*- coding: utf-8 -*-
"""问题 1 三层交付之层①②：内部三列组切两层（规格 §3.7，P06 校验对象）。

层① 机读层 问题1_感官评分表.csv：250 行×51 列 = beer + 50 维 0–6 整数宽表
（与 summary/4.csv 同构、无附加列、4.csv 规范命名）。
层② 区间层 问题1_连续分与区间.csv：beer + 50 维（{dim}_s/{dim}_ci_lo/
{dim}_ci_hi）+ 附录 A/F_acetaldehyde（等级+ŝ+区间+逐维置信标注）。

输入：q1_pipeline.py 产出的 results\\问题1_内部_三列组.csv（52 维，附录维另含
{dim}_note 文本列）。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import common

INTERNAL_CSV = common.RESULTS / "问题1_内部_三列组.csv"
MACHINE_CSV = common.RESULTS / "问题1_感官评分表.csv"
INTERVAL_CSV = common.RESULTS / "问题1_连续分与区间.csv"

# 附录维逐维置信标注（区间=OAV_ref∈{10,100} 两档，非抽样区间，降置信）
APPENDIX_NOTE = ("附录维：纯化学锚定（acetaldehyde 官方阈值 50 mg/L，"
                 "OAV_ref=10 主锚；区间=OAV_ref∈{10,100} 两档，非抽样区间，降置信）")


def split_internal(df: pd.DataFrame, dims_50: list[str] | None = None
                   ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """内部三列组 → (机读层, 区间层)。

    附录维=含 {dim}_note 列的维度（A/F_acetaldehyde）；不入机读层，
    以（等级, s, ci_lo, ci_hi, 置信）入区间层。
    """
    if dims_50 is None:
        dims_50 = common.sensory_dims()
    appendix = [c[: -len("_note")] for c in df.columns if c.endswith("_note")]

    machine = pd.DataFrame({"beer": df["beer"].to_numpy()})
    for d in dims_50:
        machine[d] = df[f"{d}_等级"].to_numpy().astype(int)

    interval = pd.DataFrame({"beer": df["beer"].to_numpy()})
    for d in dims_50:
        interval[f"{d}_s"] = df[f"{d}_s_hat"].to_numpy()
        interval[f"{d}_ci_lo"] = df[f"{d}_ci_lo"].to_numpy().astype(int)
        interval[f"{d}_ci_hi"] = df[f"{d}_ci_hi"].to_numpy().astype(int)
    for d in appendix:
        interval[f"{d}_等级"] = df[f"{d}_等级"].to_numpy().astype(int)
        interval[f"{d}_s"] = df[f"{d}_s_hat"].to_numpy()
        interval[f"{d}_ci_lo"] = df[f"{d}_ci_lo"].to_numpy().astype(int)
        interval[f"{d}_ci_hi"] = df[f"{d}_ci_hi"].to_numpy().astype(int)
        if f"{d}_note" in df.columns:
            interval[f"{d}_置信标注"] = df[f"{d}_note"].to_numpy()
        else:
            interval[f"{d}_置信标注"] = APPENDIX_NOTE
    return machine, interval


def build(internal_csv: Path = INTERNAL_CSV,
          machine_csv: Path = MACHINE_CSV,
          interval_csv: Path = INTERVAL_CSV, verbose: bool = True) -> None:
    """主入口：内部三列组 → 机读层 + 区间层（utf-8-sig）。"""
    internal = pd.read_csv(internal_csv, encoding="utf-8-sig")
    machine, interval = split_internal(internal)
    machine_csv.parent.mkdir(parents=True, exist_ok=True)
    machine.to_csv(machine_csv, index=False, encoding="utf-8-sig")
    interval.to_csv(interval_csv, index=False, encoding="utf-8-sig")
    if verbose:
        print(f"[delivery] 机读层 {machine.shape} → {machine_csv.name}")
        print(f"[delivery] 区间层 {interval.shape} → {interval_csv.name}")


if __name__ == "__main__":
    build()
