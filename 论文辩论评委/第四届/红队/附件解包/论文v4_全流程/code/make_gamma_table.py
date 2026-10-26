# -*- coding: utf-8 -*-
"""make_gamma_table.py —— γ（Leiden resolution 边权中位）三档核验表 正式再生脚本
（论文 v5.0 代码件 C1 任务4；由探针 论文v4_全流程/code/_probe_gamma.py 转正——
逻辑与断言逐字不变，原探针保留存档不删）

== 口径（严格对齐 工作/code/src/q2_pipeline.py 与 common.py） ==
  R   = Xn.corr(method="spearman").values                     q2_pipeline.py L188
  Xn  = common.feature_space(d1)[0]                           common.py  L60-91
        （231 列、to_numeric、风格组内中位数插补+全局兜底、量纲字典定 log10 变换）
  边   = {(i,j) : i<j, r=R[i,j] 有限 且 r >= tau}             q2_pipeline.py L31-46 build_graph
  ws  = g.es["weight"]  即全部保留边权（上三角每对恰一条，无重复无镜像）  L52
  γ   = float(np.median(ws))                                   L53

== 落盘件 ==
唯一写盘（断言全过后）：工作/results/figures_data/G_resolution三档.csv
列：tau, edges, gamma_median（6 位小数）；三档 τ=0.3 / 0.4 / 0.5。

== 种子无关说明 ==
γ 为**确定性统计量**：由特征空间数据（Xn，随附件数据唯一确定）与 τ 阈值经全对
枚举唯一决定，计算全程不含任何随机流（无 rng、无采样、无 bootstrap）——故本件
不登记种子表行，其可复现性由数据与口径不变性保证（幂等重跑即逐位一致）。

== 断言（与前身探针逐字一致；任一不过 → 不写盘、退出码非 0） ==
断言1  三档边数 = 3476/1571/628（交办锚点），且与 问题2_汇总.json tau_stats 一致；
断言2  τ=0.4 档 γ 对 F2_网络边.csv（rho 列）现算中位逐位一致（|diff|≤1e-9），
       且 F2 行数=1571、F2 中位 round6 = 0.474787（外部改进方案参考值）；
断言3  三档 γ 对外部参考值 {0.3:0.388216, 0.4:0.474787, 0.5:0.579444} 分档判定
       （|diff|<1e-6 逐位一致；<0.002 数值同档微差；否则不一致 → 停工）。

== 用法 ==
    python 论文v4_全流程/code/make_gamma_table.py        # 断言全过 → 覆写 G_resolution三档.csv
"""
import sys
import json
from pathlib import Path

import numpy as np
import pandas as pd

SRC = str(Path(__file__).resolve().parents[2] / "工作" / "code" / "src")  # __file__ 相对推导
sys.path.insert(0, SRC)
import common as C  # noqa: E402

OUT_CSV = C.FIGDATA + r"\G_resolution三档.csv"
F2_CSV = C.FIGDATA + r"\F2_网络边.csv"
SUMMARY_JSON = C.RESULTS + r"\问题2_汇总.json"

TAUS = [0.3, 0.4, 0.5]
EXPECT_EDGES = {0.3: 3476, 0.4: 1571, 0.5: 628}   # 对 问题2_汇总.json tau_stats
REF_GAMMA = {0.3: 0.388216, 0.4: 0.474787, 0.5: 0.579444}  # 外部改进方案三值


def build_ws(R, names, tau):
    """逐行复刻 q2_pipeline.build_graph（L31-46）的边筛选，返回边权列表 = g.es["weight"]。"""
    n = len(names)
    ws = []
    for i in range(n):
        for j in range(i + 1, n):
            r = R[i, j]
            if not np.isfinite(r):
                continue
            if r >= tau:
                ws.append(float(r))
            # r <= -tau 的负强对不进图，与本核验无关
    return ws


def main():
    # ---- R 构造（复刻 q2_pipeline.py L180-188 的调用链）----
    d1, d4, *_ = C.load_raw()
    Xn, _ = C.feature_space(d1)
    R = Xn.corr(method="spearman").values
    feats = list(Xn.columns)
    assert len(feats) == 231 and R.shape == (231, 231), "特征空间维度异常"

    with open(SUMMARY_JSON, encoding="utf-8") as f:
        tau_stats = json.load(f)["tau_stats"]

    # F2 落盘件锚点（τ=0.4 主图边表）
    f2 = pd.read_csv(F2_CSV)

    fails, rows, verdicts = [], [], {}
    for tau in TAUS:
        ws = build_ws(R, feats, tau)
        edges, gamma = len(ws), float(np.median(ws))
        rows.append(dict(tau=tau, edges=edges, gamma_median=f"{gamma:.6f}"))

        # 断言1：边数 = 3476/1571/628，且与 问题2_汇总.json tau_stats 一致
        exp, js = EXPECT_EDGES[tau], tau_stats[str(tau)]["edges"]
        if edges != exp:
            fails.append(f"τ={tau}: 边数 {edges} != 交办锚点 {exp}")
        if js != exp:
            fails.append(f"τ={tau}: 汇总.json tau_stats 边数 {js} != 交办锚点 {exp}")

        # 断言2：τ=0.4 档 γ 对 F2_网络边.csv 现算中位（6 位小数）逐位一致
        if tau == 0.4:
            med_f2 = float(np.median(f2["rho"].values))
            if len(f2) != exp:
                fails.append(f"F2_网络边.csv 行数 {len(f2)} != {exp}")
            if abs(gamma - med_f2) > 1e-9:
                fails.append(f"τ=0.4: 重算 γ={gamma!r} 与 F2 现算中位 {med_f2!r} 不一致")
            if round(med_f2, 6) != REF_GAMMA[0.4]:
                fails.append(f"τ=0.4: F2 中位 round6={round(med_f2, 6)} != {REF_GAMMA[0.4]}")

        # 断言3：三档 γ 对外部参考值分档判定
        diff = abs(gamma - REF_GAMMA[tau])
        if diff < 1e-6:
            verdicts[tau] = f"逐位一致（diff={diff:.2e}）"
        elif diff < 0.002:
            verdicts[tau] = f"数值同、微差（diff={diff:.2e}，重算精确值 {gamma:.6f}）"
        else:
            verdicts[tau] = f"不一致（diff={diff:.2e}）"
            fails.append(f"τ={tau}: γ 重算 {gamma!r} vs 参考 {REF_GAMMA[tau]}，|diff|>=0.002")

        print(f"τ={tau}: 边数={edges}（锚点 {exp}，汇总.json {js}）  "
              f"γ={gamma!r}  round6={round(gamma, 6):.6f}  → {verdicts[tau]}")

    if fails:
        print("\n[停工上报] 断言未全过，不写盘：")
        for m in fails:
            print("  FAIL:", m)
        sys.exit(1)

    out = pd.DataFrame(rows)
    out.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    print(f"\n[断言全过] 已写盘 → {OUT_CSV}")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
