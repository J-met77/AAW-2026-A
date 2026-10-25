# -*- coding: utf-8 -*-
"""阶段1-3 命名映射全量 Spearman 偏差复核（错配自动揪出）

方法（规格 §二-2 / §1.1-3）：
- 初版映射 231 条（name_2csv → col_1csv）逐行验证：以 1.csv 原始值重算
  col_1csv 的 Spearman 向量（对全 231 特征列、pairwise-complete 删失口径，
  与 2.csv 构造口径一致，实测偏差 ≤6.7e-16），与 2.csv[name_2csv] 行逐格
  比对，行内最大绝对偏差 ~0 判对；
- fuzzy 条目（match_type 含 fuzzy）另做全 231 列扫描：argmin 必须唯一命中
  映射列（排他性证据）；
- 输出 验证明细（中间档），交 task3_finalize.py 落终版。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code" / "src"))
import common  # noqa: E402

DETAIL_CSV = common.DERIVED / "命名映射-验证明细.csv"
DEV_TOL = 1e-9          # 行级通过阈值（实测 ~4e-16）
EXCL_TOL = 1e-3         # argmin 排他阈值：次优偏差须 > 1e-3


def spearman_matrix(d1: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    """231×231 pairwise-complete Spearman 矩阵。

    无 NaN 列之间用全局秩 + corrcoef（与逐对 spearmanr 恒等）；
    含 NaN 列（8 个 raw 列）逐对 spearmanr(nan_policy='omit')。
    """
    n = len(feats)
    A = d1[feats].astype(float)
    complete = [c for c in feats if not A[c].isna().any()]
    incomplete = [c for c in feats if c not in set(complete)]
    S = pd.DataFrame(np.eye(n), index=feats, columns=feats)
    if complete:
        R = np.apply_along_axis(rankdata, 0, A[complete].to_numpy())
        C = np.corrcoef(R, rowvar=False)
        S.loc[complete, complete] = C
    for c in incomplete:
        for c2 in feats:
            if c2 == c:
                continue
            r = spearmanr(A[c], A[c2], nan_policy="omit").statistic
            S.loc[c, c2] = r
            S.loc[c2, c] = r
    return S


def main() -> int:
    d1 = common.load_raw()[0]
    d2 = pd.read_csv(common.ATT / "2.csv", index_col=0)
    init = pd.read_csv(common.PIPE.parent / "输入" / "命名映射-2csv到1csv-初版.csv")
    print(f"[task3v] 初版映射 {len(init)} 条（match_type: {init.match_type.value_counts().to_dict()}）")

    m = dict(zip(init["name_2csv"], init["col_1csv"]))
    if set(d2.index) != set(m.keys()):
        print("[task3v][失败] 2.csv 节点与映射 name_2csv 不一致")
        return 1

    feats = [c for c in d1.columns if c not in common.ID_COLS]
    assert len(feats) == 231
    if set(init["col_1csv"]) != set(feats):
        print("[task3v][失败] 映射 col_1csv 与 1.csv 特征列不一致")
        return 1

    print("[task3v] 计算 231×231 pairwise-complete Spearman 矩阵 …")
    S = spearman_matrix(d1, feats)

    # 2.csv 行/列 → 1.csv 列 的对齐序
    nodes = list(d2.index)
    cols_aligned = [m[nd] for nd in nodes]
    D2 = d2.to_numpy(dtype=float)

    rows = []
    for _, r in init.iterrows():
        nm, col, mt = str(r["name_2csv"]), str(r["col_1csv"]), str(r["match_type"])
        dev_vec = np.abs(S.loc[col, cols_aligned].to_numpy() - D2[list(d2.index).index(nm), :])
        dev_max = float(dev_vec.max())
        passed = dev_max < DEV_TOL

        argmin_col, best_dev, second_dev, exclusive = "", np.nan, np.nan, False
        need_scan = (not passed) or ("fuzzy" in mt)
        if need_scan:
            devs = {}
            for c in feats:
                devs[c] = float(np.abs(S.loc[c, cols_aligned].to_numpy() - D2[list(d2.index).index(nm), :]).max())
            order = sorted(devs.items(), key=lambda kv: kv[1])
            argmin_col, best_dev = order[0]
            second_dev = order[1][1] if len(order) > 1 else np.inf
            exclusive = (argmin_col == col) and (second_dev > EXCL_TOL) and (best_dev < DEV_TOL)

        rows.append({
            "name_2csv": nm,
            "col_1csv": col,
            "match_type": mt,
            "spearman最大偏差": dev_max,
            "验证通过": bool(passed),
            "做了全列扫描": bool(need_scan),
            "argmin列": argmin_col,
            "argmin最优偏差": best_dev,
            "argmin次优偏差": second_dev,
            "argmin排他": bool(exclusive) if need_scan else "",
        })

    det = pd.DataFrame(rows)
    n_fail = int((~det["验证通过"]).sum())
    fz = det[det["match_type"].str.contains("fuzzy")]
    fz_bad = fz[~fz["argmin排他"].astype(bool)] if len(fz) else fz
    print(f"[task3v] 行级验证: {len(det) - n_fail}/{len(det)} 通过（阈值 {DEV_TOL:g}）；"
          f"最大偏差 {det['spearman最大偏差'].max():.3g}")
    if len(fz):
        print(f"[task3v] fuzzy {len(fz)} 条 argmin 排他: {int(fz['argmin排他'].astype(bool).sum())}/{len(fz)}"
              f"（次优偏差中位 {fz['argmin次优偏差'].median():.3g}）")
    if n_fail:
        print(f"[task3v][失败] 未通过行: {det.loc[~det['验证通过'], ['name_2csv','col_1csv','spearman最大偏差']].to_string(index=False)}")
    if len(fz_bad):
        print(f"[task3v][失败] fuzzy 非排他: {fz_bad[['name_2csv','col_1csv','argmin列']].to_string(index=False)}")

    common.DERIVED.mkdir(parents=True, exist_ok=True)
    det.to_csv(DETAIL_CSV, index=False, encoding="utf-8-sig")
    print(f"[task3v] 写出 {DETAIL_CSV}（{len(det)} 行）")
    return 0 if (n_fail == 0 and len(fz_bad) == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
