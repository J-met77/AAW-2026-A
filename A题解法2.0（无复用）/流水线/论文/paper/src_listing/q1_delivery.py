# -*- coding: utf-8 -*-
"""q1_delivery · Q1 层①机读 CSV 与层②区间 CSV（MOD-03；票据 T11）。

职责：把 q1_pipeline 内部件 results\\问题1_内部_三列组.csv（MOD-02 §四 211 列 schema）
转成交付件：
  层① results\\问题1_感官评分表.csv   250×51 = beer + 50 维等级（int64 0–6）；
  层② results\\问题1_连续分与区间.csv 250×161 = beer + 50×{dim}_s/_ci_lo/_ci_hi
        + 附录 A/F_acetaldehyde 各 5 列（_等级/_s/_ci_lo/_ci_hi/_note）。
三层一致出自内部件（主交付轨=重建轨，R13-1）；本层不重算任何统计量。

R15 置信标注值域：主表维四值枚举由 B1 的 F4 锚定分级表承载（层② 无主表标注列，
161 列逐字见 MOD-03 §二公式）；附录维 _note 固定串"附录维：纯化学锚定降置信"。

停机（MOD-03 §七）：输入 schema 不符（211 列/250 行/等级越界/区间倒序/标注串错）
即抛 RuntimeError（run.sh 层转非零退出）。

路径常量优先取 common（契约 §2）；B1 并行未落位期间以本地等价回退（D7 报告
偏离登记 B2-DEV-01）。幂等覆写，可独立重跑。
"""
from __future__ import annotations

import os

import pandas as pd

try:  # 契约路径（common 落位后启用）
    from common import RESULTS
except ImportError:  # B2 与 B1 并行期回退：与契约 §2 常量逐值一致
    _SRC = os.path.dirname(os.path.abspath(__file__))
    PIPE = os.path.dirname(os.path.dirname(_SRC))
    RESULTS = os.path.join(PIPE, "results")

N_BEERS = 250
APPENDIX_DIMS = ["A_acetaldehyde", "F_acetaldehyde"]
APPENDIX_NOTE = "附录维：纯化学锚定降置信"  # R15 固定串
INTERNAL_NAME = "问题1_内部_三列组.csv"
MACHINE_NAME = "问题1_感官评分表.csv"
INTERVAL_NAME = "问题1_连续分与区间.csv"


def _validate_internal(internal: pd.DataFrame) -> list:
    """211 列结构逐字校验 + 值域校验；返回 50 维名（内部件列序）。

    结构=beer + 50×{dim}_等级/_s_hat/_ci_lo/_ci_hi + 2×{A,F}_acetaldehyde×
    (_等级/_s_hat/_ci_lo/_ci_hi/_note)。任一不符抛 RuntimeError（停机上报）。
    """
    cols = list(internal.columns)
    if len(cols) != 211 or cols[0] != "beer":
        raise RuntimeError(
            f"[q1_delivery] 内部件 schema 不符：期望 211 列且首列 beer，"
            f"实得 {len(cols)} 列、首列 {cols[0]!r}（MOD-02 §四 / MOD-03 §七）"
        )
    rest = cols[1:]
    dims = []
    for k in range(50):
        grp = rest[4 * k : 4 * k + 4]
        name = grp[0][: -len("_等级")]
        if grp != [f"{name}_等级", f"{name}_s_hat", f"{name}_ci_lo", f"{name}_ci_hi"]:
            raise RuntimeError(
                f"[q1_delivery] 第 {k + 1} 组四列组不符：{grp}（期望 维度_等级/_s_hat/_ci_lo/_ci_hi）"
            )
        dims.append(name)
    if len(set(dims)) != 50:
        raise RuntimeError("[q1_delivery] 内部件 50 维名存在重复")
    tail = rest[200:]
    for k, pfx in enumerate(APPENDIX_DIMS):
        want = [f"{pfx}_{s}" for s in ("等级", "s_hat", "ci_lo", "ci_hi", "note")]
        if tail[5 * k : 5 * k + 5] != want:
            raise RuntimeError(f"[q1_delivery] 附录维 {pfx} 五列组不符：{tail[5 * k : 5 * k + 5]}")
    # 值域：等级/ci 整数 0–6、ci_lo≤ci_hi（附录 note 值域由层②校验）
    for d in dims + APPENDIX_DIMS:
        _check_grade_col(internal, f"{d}_等级")
        lo = _check_grade_col(internal, f"{d}_ci_lo")
        hi = _check_grade_col(internal, f"{d}_ci_hi")
        if (lo > hi).any():
            bad = int((lo > hi).sum())
            raise RuntimeError(f"[q1_delivery] {d} 区间倒序 ci_lo>ci_hi 共 {bad} 行（§七）")
    return dims


def _check_grade_col(df: pd.DataFrame, col: str) -> pd.Series:
    """整数 0–6 校验（等级与区间端点同口径，R11 整数）；返回 int64 视图。"""
    s = df[col]
    try:
        ints = s.astype("int64")
    except (TypeError, ValueError):
        raise RuntimeError(f"[q1_delivery] 列 {col} 非整数（{s.dtype}），等级/区间端点须 int（R11）")
    if not (ints == s).all():
        raise RuntimeError(f"[q1_delivery] 列 {col} 含非整数值（R11）")
    if ((ints < 0) | (ints > 6)).any():
        n = int(((ints < 0) | (ints > 6)).sum())
        raise RuntimeError(f"[q1_delivery] 列 {col} 越界 [0,6] 共 {n} 行（§七）")
    return ints


def deliver_machine(internal: pd.DataFrame) -> pd.DataFrame:
    """层① 机读宽表：beer(str) + 50 维等级 int64，行序=内部件行序（=4.csv 行序）。"""
    dims = _validate_internal(internal)
    out = pd.DataFrame({"beer": internal["beer"].astype(str)})
    for d in dims:
        out[d] = internal[f"{d}_等级"].astype("int64")
    return out


def deliver_interval(internal: pd.DataFrame, appendix: pd.DataFrame) -> pd.DataFrame:
    """层② 区间宽表：beer + 50×_s/_ci_lo/_ci_hi + 附录 2×5 列（_note=R15 固定串）。

    appendix=附录维五列组框（可传 None 则自内部件截取）；_note 逐行校验 R15 固定串。
    """
    dims = _validate_internal(internal)
    if appendix is None:
        appendix = internal[
            [f"{d}_{s}" for d in APPENDIX_DIMS for s in ("等级", "s_hat", "ci_lo", "ci_hi", "note")]
        ]
    out = pd.DataFrame({"beer": internal["beer"].astype(str)})
    for d in dims:
        out[f"{d}_s"] = internal[f"{d}_s_hat"].astype("float64")
        out[f"{d}_ci_lo"] = internal[f"{d}_ci_lo"].astype("int64")
        out[f"{d}_ci_hi"] = internal[f"{d}_ci_hi"].astype("int64")
    for d in APPENDIX_DIMS:
        grades = _check_grade_col(appendix, f"{d}_等级")
        notes = appendix[f"{d}_note"].astype(str)
        if not (notes == APPENDIX_NOTE).all():
            bad = notes[notes != APPENDIX_NOTE].unique()[:3]
            raise RuntimeError(
                f"[q1_delivery] {d}_note 非 R15 固定串：{list(bad)!r}"
                f"（期望 {APPENDIX_NOTE!r}，R15/MOD-03 §七）"
            )
        out[f"{d}_等级"] = grades.astype("int64")
        out[f"{d}_s"] = appendix[f"{d}_s_hat"].astype("float64")
        out[f"{d}_ci_lo"] = _check_grade_col(appendix, f"{d}_ci_lo").astype("int64")
        out[f"{d}_ci_hi"] = _check_grade_col(appendix, f"{d}_ci_hi").astype("int64")
        out[f"{d}_note"] = notes
        if (out[f"{d}_ci_lo"] > out[f"{d}_ci_hi"]).any():
            raise RuntimeError(f"[q1_delivery] 附录维 {d} 区间倒序（§七）")
    return out


def run(internal_csv: str | None = None, out_dir: str | None = None,
        expect_rows: int | None = N_BEERS) -> None:
    """主入口（run.sh 依赖）：读内部件→双层校验→落盘两件 CSV（幂等覆写）。

    internal_csv/out_dir 缺省走 results 真实路径（250 行硬校验）；参数化供
    fixture 冒烟（expect_rows=None 放宽行数，列 schema 校验不放宽）。
    """
    src = internal_csv or os.path.join(RESULTS, INTERNAL_NAME)
    dst = out_dir or RESULTS
    if not os.path.exists(src):
        raise RuntimeError(f"[q1_delivery] 内部件缺失：{src}（先跑 q1_pipeline，MOD-00 §一依赖序）")
    internal = pd.read_csv(src, encoding="utf-8-sig")
    if expect_rows is not None and len(internal) != expect_rows:
        raise RuntimeError(
            f"[q1_delivery] 内部件行数 {len(internal)}≠{expect_rows}（§七 250 行停机）"
        )
    machine = deliver_machine(internal)
    appendix = internal[
        [f"{d}_{s}" for d in APPENDIX_DIMS for s in ("等级", "s_hat", "ci_lo", "ci_hi", "note")]
    ]
    interval = deliver_interval(internal, appendix)
    os.makedirs(dst, exist_ok=True)
    machine.to_csv(os.path.join(dst, MACHINE_NAME), index=False, encoding="utf-8-sig")
    interval.to_csv(os.path.join(dst, INTERVAL_NAME), index=False, encoding="utf-8-sig")
    print(f"[q1_delivery] 层① {machine.shape[0]}×{machine.shape[1]} -> {MACHINE_NAME}")
    print(f"[q1_delivery] 层② {interval.shape[0]}×{interval.shape[1]} -> {INTERVAL_NAME}")


if __name__ == "__main__":
    run()
