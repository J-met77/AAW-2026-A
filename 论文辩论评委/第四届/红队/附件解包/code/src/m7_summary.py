# -*- coding: utf-8 -*-
"""M7 汇总器：吃三问产出，产出验证族总表 V1_validation（L10 契约件）+ 质量门结论 + 区间验收。"""
import json, os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import common as C

OUT = C.RESULTS


def main():
    v = {}
    # Q1
    if os.path.exists(OUT + r"\问题1_验证族.json"):
        v["Q1"] = json.load(open(OUT + r"\问题1_验证族.json", encoding="utf-8"))
        w = v["Q1"].get("V6_区间中位宽度")
        v["Q1_区间验收"] = "通过(中位宽度≤2)" if w is not None and w <= 2 else "触发降级阶梯"
    # Q2
    if os.path.exists(OUT + r"\问题2_汇总.json"):
        v["Q2"] = json.load(open(OUT + r"\问题2_汇总.json", encoding="utf-8"))
        # 判定口径修复（P0-2②，2026-10-24）：spearman_repro_max 为 z 分建模矩阵口径
        # （含 73 缺失组内中位数插补，max=0.0674 属口径性差异而非复现失败）；
        # 复现证明按原始值口径审计件判定（问题2_复现证明_原始值口径.json，dev_max≈6.7e-16）。
        raw_j = OUT + r"\问题2_复现证明_原始值口径.json"
        if os.path.exists(raw_j):
            repro_max = float(json.load(open(raw_j, encoding="utf-8"))["dev_max"])
        else:  # 兜底：审计件缺失时退回旧口径
            repro_max = float(v["Q2"]["spearman_repro_max"])
        v["Q2_复现证明"] = "Spearman 重算偏差≈0" if repro_max < 0.01 else "复现偏差异常"
    # Q3
    if os.path.exists(OUT + r"\问题3_质量门覆盖.json"):
        cov = json.load(open(OUT + r"\问题3_质量门覆盖.json", encoding="utf-8"))
        passed = [s for s, c in cov.items() if c.get("passed")]
        failed = [s for s, c in cov.items() if not c.get("passed")]
        must = [s for s in C.MUST_PASS_STYLES if s not in passed]
        v["Q3"] = dict(passed_styles=passed, failed_styles=failed, must_pass_missing=must,
                       coverage=f"{len(passed)}/{len(cov)}")
    # 区间信息量（Q3 画像）
    p3 = OUT + r"\问题3_生成画像.csv"
    if os.path.exists(p3):
        prof = pd.read_csv(p3, encoding="utf-8-sig")
        width = (prof["ci_hi"] - prof["ci_lo"]).dropna()
        if len(width):
            v["Q3_画像区间中位宽度"] = float(width.median())
    with open(OUT + r"\V1_validation.json", "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=2, default=float)
    print(json.dumps(v, ensure_ascii=False, indent=1, default=str)[:2000])


if __name__ == "__main__":
    main()
