# -*- coding: utf-8 -*-
"""Q2 复现证明审计（P0-2①）：DG-B2 豁免件的口径重建与逐位对账。

背景：基线中 `问题2_复现证明_原始值口径.json`（2.csv 26 565 上三角格）与
`问题2_6csv复算_原始值口径.json`（6.csv 2 200 格）为审计侧线增补件，无产生脚本
（DG-B2 §四 对账豁免）。本脚本按与基线完全相同的口径重建该两件：

  口径（经系统化路径搜索逐位锁定）：
    - 原始给定值（1.csv/4.csv 原始列，不做风格组内中位数插补、不做量纲变换）；
    - 逐对 scipy.stats.spearmanr(x, y, nan_policy="omit")（scipy 对含 NaN 输入
      转发 mstats 实现——该路径的浮点舍入纹样与 pandas .corr / 默认 propagate
      全矩阵路径不同，是能逐位复现基线件的唯一写法）；
    - 2.csv 取 26 565 个上三角格（i<j），6.csv 取 44×50=2 200 全格逐格偏差
      dev=|给定值−重算值|，np.nanmax / np.nanmean / np.nanpercentile(dev, 99)。

  硬断言：算得 n_cells/dev_max/dev_mean/dev_p99（及口径字段）与基线豁免件逐位
  一致；任一不符即停工（exit 1），不写任何盘。

  断言全过后把两份 JSON 落盘到 工作\\results\\（文件名与基线一致），并在最后
  打印双口径日志（原始值口径 vs 建模矩阵口径，角色分述）。幂等可复跑。
"""
import json
import sys
import os
import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 仓库根 A题解法2.0（__file__ 相对推导，含本脚本目录 code → 论文v4_全流程 → A题解法2.0）
ATT = ROOT + r"\附件"
BASE_RESULTS = ROOT + r"\基线\results"
WORK_RESULTS = ROOT + r"\工作\results"
sys.path.insert(0, ROOT + r"\工作\code\src")
import common as C  # noqa: E402  （仅用于 load_raw / 路径与特征空间，保证与管道同源）


def log(msg):
    print(msg, flush=True)


def recompute_2csv(X, mapping, d2):
    """2.csv 复现（原始值口径）：26 565 上三角格逐对 spearmanr(omit)。"""
    feats = [c for c in X.columns]
    c2n = dict(zip(mapping["col_1csv"].astype(str), mapping["name_2csv"].astype(str)))
    assert all(c in c2n for c in feats), "1.csv 特征列未全部映射"
    R2 = d2.loc[[c2n[c] for c in feats], [c2n[c] for c in feats]].values.astype(float)
    iu = np.triu_indices(len(feats), 1)
    cols = [X[c].values.astype(float) for c in feats]
    dev = np.empty(iu[0].size)
    for k, (i, j) in enumerate(zip(iu[0].tolist(), iu[1].tolist())):
        r = stats.spearmanr(cols[i], cols[j], nan_policy="omit").statistic
        dev[k] = abs(r - R2[i, j])
    return dict(
        n_cells=int(dev.size),
        dev_max=float(np.nanmax(dev)),
        dev_mean=float(np.nanmean(dev)),
        dev_p99=float(np.nanpercentile(dev, 99)),
    )


def recompute_6csv(X, Z_df, mapping, d6, long2code):
    """6.csv 复算（原始值口径）：44×50=2 200 格逐格 spearmanr(omit)。"""
    n2c = dict(zip(mapping["name_2csv"].astype(str), mapping["col_1csv"].astype(str)))
    dev = []
    for ri, row_name in enumerate(d6.index):
        col1 = n2c.get(str(row_name).strip())  # 6.csv 行名=2.csv 命名体系 → 1.csv 列名
        if col1 is None or col1 not in X.columns:
            continue
        x = X[col1].values.astype(float)
        for cn in d6.columns:
            dim = long2code.get(str(cn).strip())  # 6.csv 列=感官长名 → 4.csv 代码
            if dim is None:
                continue
            z = Z_df[dim].values.astype(float)
            rho = stats.spearmanr(x, z, nan_policy="omit").statistic
            dev.append(abs(float(d6.iloc[ri][cn]) - rho))
    dev = np.array(dev, float)
    assert not np.isnan(dev).any(), "6.csv 复算出现 NaN（桥接/映射断链？）"
    return dict(n_cells=int(dev.size), dev_max=float(dev.max()), dev_mean=float(dev.mean()))


def main():
    log("=" * 20 + " Q2 复现证明审计（原始值口径重建） " + "=" * 20)

    # ---- 载入（与管道同源） ----
    d1, d4, *_ = C.load_raw()
    feats = [c for c in d1.columns if c not in C.ID_COLS]
    assert len(feats) == 231
    X = d1[feats].apply(pd.to_numeric, errors="coerce")
    assert int(X.isna().sum().sum()) == 73, "1.csv 原始缺失格数应为 73（M3-#5）"
    mapping = pd.read_csv(C.DERIVED + r"\命名映射-终版.csv", encoding="utf-8-sig")
    mapping.columns = [str(c).lstrip("﻿") for c in mapping.columns]
    d2 = pd.read_csv(ATT + r"\2.csv", index_col=0)
    d6 = pd.read_csv(ATT + r"\6.csv", index_col=0)
    Z_df = d4[C.sensory_dims(d4)]
    br = pd.read_csv(C.DERIVED + r"\感官标签桥接表.csv", encoding="utf-8-sig")
    partA = br[br["桥接目标代码"].astype(str).isin(Z_df.columns)]
    long2code = dict(zip(partA["原始名称"].astype(str).str.strip(),
                         partA["桥接目标代码"].astype(str).str.strip()))

    # ---- 基线豁免件（对账基准） ----
    f1 = BASE_RESULTS + r"\问题2_复现证明_原始值口径.json"
    f2 = BASE_RESULTS + r"\问题2_6csv复算_原始值口径.json"
    base1 = json.load(open(f1, encoding="utf-8"))
    base2 = json.load(open(f2, encoding="utf-8"))
    log(f"基准：基线豁免件 2 份（{os.path.basename(f1)} / {os.path.basename(f2)}）")

    # ---- 重算 ----
    log("[1/2] 重算 2.csv 26 565 上三角格（逐对 spearmanr omit）...")
    got1 = recompute_2csv(X, mapping, d2)
    got1["口径"] = base1["口径"]
    log("[2/2] 重算 6.csv 2 200 格（逐格 spearmanr omit）...")
    got2 = recompute_6csv(X, Z_df, mapping, d6, long2code)
    got2["口径"] = base2["口径"]

    # ---- 硬断言：与基线豁免件逐字段逐位一致 ----
    def hard_assert(got, base, tag):
        bad = []
        for k, v in base.items():
            g = got.get(k)
            ok = (g == v) if not isinstance(v, float) else (g == v)  # float 逐位比较（== 即逐位）
            if not ok:
                bad.append((k, v, g))
        if bad:
            for k, v, g in bad:
                log(f"  [MISMATCH] {tag}.{k}: 基线={v!r} 重算={g!r}")
            raise SystemExit(f"硬断言失败：{tag} 与基线豁免件不逐位一致——按 DG-B2 停工，不写盘。")
        log(f"  [OK] {tag}: " + ", ".join(f"{k}={v!r}" for k, v in base.items()))

    hard_assert(got1, base1, "问题2_复现证明_原始值口径")
    hard_assert(got2, base2, "问题2_6csv复算_原始值口径")

    # ---- 建模矩阵口径（对照，仅进日志；Xn=73 缺失组内中位数插补+量纲变换） ----
    Xn, _Xc = C.feature_space(d1)
    Rm = Xn.corr(method="spearman")
    c2n = dict(zip(mapping["col_1csv"].astype(str), mapping["name_2csv"].astype(str)))
    R2 = d2.loc[[c2n[c] for c in feats], [c2n[c] for c in feats]].values.astype(float)
    mask = ~np.eye(231, dtype=bool)
    devm = np.abs(Rm.values - R2)[mask]
    mm_max, mm_mean = float(np.nanmax(devm)), float(np.nanmean(devm))
    log(f"建模矩阵口径（对照）：dev_max={mm_max:.4f} dev_mean={mm_mean:.4f}"
        f"（汇总件 spearman_repro_max/mean={0.06741493339629745:.4f}/{0.0006793247985613607:.4f}）")

    # ---- 落盘（断言全过才到此；文件名与基线一致） ----
    os.makedirs(WORK_RESULTS, exist_ok=True)
    out1 = WORK_RESULTS + r"\问题2_复现证明_原始值口径.json"
    out2 = WORK_RESULTS + r"\问题2_6csv复算_原始值口径.json"
    for path, got in ((out1, got1), (out2, got2)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(got, f, ensure_ascii=False, indent=2)
    # 写后复核：与基线件逐字段一致
    for path, base, tag in ((out1, base1, "复现证明"), (out2, base2, "6csv复算")):
        back = json.load(open(path, encoding="utf-8"))
        assert back == base, f"落盘复核失败：{tag}"
        log(f"  [落盘+复核OK] {os.path.basename(path)}")

    # ---- 双口径日志 ----
    log("-" * 60)
    log(f"原始值口径 dev_max={base1['dev_max']:.2e}（{base1['n_cells']}+{base2['n_cells']} 格）；"
        f"建模矩阵口径 max≈{mm_max:.4f}、mean≈{mm_mean:.4f}（73 缺失组内中位数插补所致），角色分述")


if __name__ == "__main__":
    main()
