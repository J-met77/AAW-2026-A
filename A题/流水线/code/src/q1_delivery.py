# -*- coding: utf-8 -*-
"""问题 1 交付两层化（交办单 改法1，2026-10-24 用户裁定）。

管线内部仍产三列组全量（等级+ŝ+区间，敏感性分析用）；对外交付拆两层：
  主交付  问题1_感官评分表.csv    = beer + 50 维 0–6 整数（与 summary/4.csv 同构的
                                    "填好的品评汇总表"，无任何附加列）
  配套交付 问题1_连续分与区间.csv  = beer + 50 维 ŝ/区间 + 附录 A/F_acetaldehyde
                                    （等级+ŝ+区间+逐维置信标注，纯化学锚定降置信）
内部版   问题1_内部_三列组.csv    = 原三列组全量（非交付物，P06 不校验）
"""
import os
import pandas as pd

import common as C

APPENDIX_DIMS = ["A_acetaldehyde", "F_acetaldehyde"]


def split_delivery(internal_csv: str = None, verbose: bool = True):
    """从内部三列组全量切出两层交付文件。返回 (主交付 df, 配套交付 df)。"""
    src = internal_csv or (C.RESULTS + r"\问题1_内部_三列组.csv")
    d = pd.read_csv(src, encoding="utf-8-sig")
    dims = [c[:-3] for c in d.columns if c.endswith("_等级") and "acetaldehyde" not in c]
    if len(dims) != 50:
        raise ValueError(f"内部文件主表维度 {len(dims)}≠50：{src}")

    # 主交付：与 summary 表同构的宽表（列名=4.csv 规范名，值=0–6 整数，无附加列）
    main = pd.concat([d[["beer"]] for _ in [0]] + [d[[f"{x}_等级"]].rename(columns={f"{x}_等级": x}) for x in dims], axis=1)
    main.to_csv(C.RESULTS + r"\问题1_感官评分表.csv", index=False, encoding="utf-8-sig")

    # 配套交付：50 维 ŝ+区间；附录 2 维（等级+ŝ+区间+逐维置信标注）
    cc = {"beer": d["beer"]}
    for x in dims:
        cc[f"{x}_s"] = d[f"{x}_s_hat"]
        cc[f"{x}_ci_lo"] = d[f"{x}_ci_lo"]
        cc[f"{x}_ci_hi"] = d[f"{x}_ci_hi"]
    for x in APPENDIX_DIMS:
        if f"{x}_等级" not in d.columns:
            continue
        cc[f"{x}_等级"] = d[f"{x}_等级"].astype(int)
        cc[f"{x}_s"] = d[f"{x}_s_hat"]
        cc[f"{x}_ci_lo"] = d[f"{x}_ci_lo"]
        cc[f"{x}_ci_hi"] = d[f"{x}_ci_hi"]
        note = str(d[f"{x}_note"].iloc[0]) if f"{x}_note" in d.columns else "纯化学锚定（附录，降置信）"
        cc[f"{x}_置信标注"] = note
    comp = pd.DataFrame(cc)
    comp.to_csv(C.RESULTS + r"\问题1_连续分与区间.csv", index=False, encoding="utf-8-sig")

    if verbose:
        g = main[dims].values
        print(f"[两层化] 主交付 {main.shape}（值域 [{g.min()},{g.max()}]，整数={bool((g % 1 == 0).all())}）")
        print(f"[两层化] 配套交付 {comp.shape}（附录维 {[c for c in comp.columns if 'acetaldehyde' in c]}）")
    return main, comp


if __name__ == "__main__":
    split_delivery()
