# -*- coding: utf-8 -*-
r"""
s2_命名映射终版.py —— 任务2：命名映射终版（规格 §二.2）

流程：
  1. 读沙箱根 命名映射-2csv到1csv-初版.csv（231 条，实测构成 direct 168 + chemrow 49
     + fuzzy_待复核 10 + manual 4；规格 §1.1-3 描述的"确定性164+手工4+fuzzy 59"与实际
     文件构成不同，以实际文件为准并在此披露）。
  2. Spearman 偏差自动验证器全量复核：按初版映射把 1.csv 的 231 特征列排成 2.csv 节点
     序，用 1.csv 原始值重算全 231×231 Spearman（pandas pairwise，含 NaN 列按对删），
     与 2.csv 逐格位置对齐比绝对偏差；逐行落档中位/最大偏差。PASS 阈值 1e-10
     （实测全表最大 6.7e-16，余量充足）。
  3. 全列扫描 argmin（任务要求 fuzzy 条目；本脚本对全部 231 行执行超集扫描）：
     预算 1.csv 全 231 列的 Spearman 矩阵 S，对每个节点 i、每个候选列 c 取
     dev(c) = median_{j≠i} |S[c, M(j)] − 2.csv[i, j]|；argmin 列记为扫描最优，
     与初版映射列比对，并记录与次优列的差距（排他性证据）。
     若某确定性条目验证器报错（max_dev>阈值），强制以全列扫描结果复查改判
     （本次实测 0 条报错，该分支未触发，如实报告）。
  4. 产出 命名映射-终版.csv（接口契约 §3 schema：
     name_2csv,col_1csv,match_type,match_type_终版,复核结论,证据；231 行）；
     中间证据 中间档\映射复核明细.csv。

产物：
  流水线\data_derived\命名映射-终版.csv
  流水线\data_derived\中间档\映射复核明细.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
ATT = ROOT / "附件"
DERIVED = ROOT / "流水线" / "data_derived"
MID = DERIVED / "中间档"

PASS_THR = 1e-10          # 验证器 PASS 阈值（实测最大偏差 6.7e-16）
ID_COLS = {"beer", "beer_id", "tasting_category_fine"}


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    MID.mkdir(parents=True, exist_ok=True)

    mp = pd.read_csv(ROOT / "命名映射-2csv到1csv-初版.csv", encoding="utf-8-sig")
    d1 = pd.read_csv(ATT / "1.csv", encoding="utf-8")
    d2 = pd.read_csv(ATT / "2.csv", encoding="utf-8", index_col=0)
    feats = [c for c in d1.columns if c not in ID_COLS]
    assert len(feats) == 231 and len(mp) == 231

    # ---------- 完整性预检 ----------
    ok_nodes = set(mp["name_2csv"]) == set(d2.index)
    ok_uniq = mp["col_1csv"].is_unique
    ok_cols = mp["col_1csv"].isin(feats).all()
    print(f"[s2] 初版 231 条 | 节点全覆盖 {ok_nodes} | 列唯一 {ok_uniq} | 列均∈1.csv {ok_cols} | "
          f"构成 {mp['match_type'].value_counts().to_dict()}")
    assert ok_nodes and ok_uniq and ok_cols, "初版映射完整性预检未过"
    M = dict(zip(mp["name_2csv"], mp["col_1csv"]))
    nodes = list(d2.index)
    order = [M[n] for n in nodes]

    # ---------- 2. Spearman 偏差自动验证器（全量逐格） ----------
    R = d1[order].corr(method="spearman")             # 1.csv 原始值重算（pairwise 含 NaN 列）
    E = np.abs(R.to_numpy() - d2.to_numpy())          # 位置对齐（索引体系不同，禁 label 对齐）
    med = np.median(E, axis=1)
    mx = E.max(axis=1)
    print(f"[s2] 验证器：全 231×231 逐格偏差 中位={np.median(E):.3e} 最大={E.max():.3e}"
          f"（规格 §1.3-1 口径 ≤6.7e-16；PASS 阈值 {PASS_THR:.0e}）")
    n_fail = int((mx > PASS_THR).sum())
    print(f"[s2] 行级报错（max_dev>{PASS_THR:.0e}）：{n_fail} 条")

    # ---------- 3. 全列扫描 argmin + 排他性（全部 231 行超集扫描） ----------
    S = d1[feats].corr(method="spearman")             # 1.csv 全列 Spearman 矩阵
    sidx = {c: k for k, c in enumerate(feats)}
    j_idx = np.array([sidx[M[n]] for n in nodes])
    d2v = d2.to_numpy()
    scan = {}
    for i in range(len(nodes)):
        cols_j = np.delete(j_idx, i)                  # 参照列：j≠i
        ref = np.delete(d2v[i], i)
        D = np.abs(S.to_numpy()[:, cols_j] - ref[None, :])
        dev = np.median(D, axis=1)                    # 每候选列 c 的中位逐格偏差
        rank = np.argsort(dev)
        best, second = int(rank[0]), int(rank[1])
        scan[nodes[i]] = {
            "argmin列": feats[best], "argmin偏差": float(dev[best]),
            "次优列": feats[second], "次优偏差": float(dev[second]),
            "差距比": float(dev[second] / dev[best]) if dev[best] > 0 else float("inf"),
        }
    agree = sum(1 for n in nodes if scan[n]["argmin列"] == M[n])
    print(f"[s2] 全列扫描：argmin 与初版映射一致 {agree}/231"
          f"；全体差距比(次优/最优) 最小={min(scan[n]['差距比'] for n in nodes):.1f} 倍")

    # ---------- 4. 终版组装 ----------
    rows = []
    for i, r in mp.iterrows():
        node = r["name_2csv"]
        sc = scan[node]
        passed = mx[i] <= PASS_THR
        argmin_ok = sc["argmin列"] == r["col_1csv"]
        if passed and argmin_ok:
            concl = "通过"
            mt_final = ("fuzzy_已确认" if r["match_type"] == "fuzzy_待复核" else r["match_type"])
            ev = (f"逐格偏差 中位={med[i]:.2e} 最大={mx[i]:.2e}（行{i} vs 2.csv 全 230 格）；"
                  f"全列扫描 argmin=映射列且唯一最优（次优 {sc['次优列']} 偏差 {sc['次优偏差']:.2e}，"
                  f"差距 {sc['差距比']:.0f} 倍，排他）")
        elif passed and not argmin_ok:                # 理论分支：行偏差过但扫描另有所指 → 上报不擅改
            concl = "存疑：逐格通过但 argmin≠映射列"
            mt_final = r["match_type"]
            ev = (f"逐格偏差 中位={med[i]:.2e} 最大={mx[i]:.2e}；argmin={sc['argmin列']} "
                  f"(dev={sc['argmin偏差']:.2e}) vs 映射列，次优={sc['次优列']} 需人工裁决")
        else:                                          # 验证器报错 → 扫描改判（本次未触发）
            concl = "改判（验证器报错，按全列扫描 argmin）"
            mt_final = "复查改判"
            ev = (f"逐格偏差 中位={med[i]:.2e} 最大={mx[i]:.2e}（>{PASS_THR:.0e}）；"
                  f"argmin={sc['argmin列']} dev={sc['argmin偏差']:.2e}，"
                  f"次优={sc['次优列']} dev={sc['次优偏差']:.2e}，差距 {sc['差距比']:.0f} 倍")
        rows.append({
            "name_2csv": node, "col_1csv": r["col_1csv"], "match_type": r["match_type"],
            "match_type_终版": mt_final, "复核结论": concl, "证据": ev,
        })
    out = pd.DataFrame(rows)
    detail = mp.merge(
        pd.DataFrame([{"name_2csv": n, "行中位偏差": med[i], "行最大偏差": mx[i],
                       "验证器PASS": mx[i] <= PASS_THR, **scan[n]}
                      for i, n in enumerate(nodes)]), on="name_2csv")
    detail = detail.merge(out[["name_2csv", "match_type_终版", "复核结论"]], on="name_2csv")
    detail.to_csv(MID / "映射复核明细.csv", index=False, encoding="utf-8-sig")

    assert len(out) == 231 and set(out["name_2csv"]) == set(d2.index)
    out.to_csv(DERIVED / "命名映射-终版.csv", index=False, encoding="utf-8-sig")
    print(f"[s2] 终版 231 行 | 复核结论分布 {out['复核结论'].value_counts().to_dict()} | "
          f"match_type_终版分布 {out['match_type_终版'].value_counts().to_dict()}")
    print(f"[s2] 完成：{DERIVED / '命名映射-终版.csv'}；明细：{MID / '映射复核明细.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
