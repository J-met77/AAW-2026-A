# -*- coding: utf-8 -*-
"""逆向：找出基线 MDI 对照 (overlap=1, rho=0.434, common=31) 的构造方式。"""
import re
import sys
from collections import Counter
from pathlib import Path as _Path

import pandas as pd
from scipy import stats

sys.path.insert(0, str(_Path(__file__).resolve().parent))     # 本目录 src（__file__ 相对推导）
import common as C

ours_t3 = pd.read_csv(C.RESULTS + r"\问题2_Top3清单.csv", encoding="utf-8-sig")
st = pd.read_csv(C.RESULTS + r"\问题2_稳定性表.csv", encoding="utf-8-sig")

norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())

ours_sets = {
    "top3清单并集": list(ours_t3[["top1", "top2", "top3"]].values.ravel()),
    "稳定性表并集": list(st["compound"]),
}

mdi_raw = pd.read_excel(C.ATT + r"\8.xlsx", sheet_name="GBM importance MDI", header=None)
print("MDI 形状:", mdi_raw.shape, "| 首行:", mdi_raw.iloc[0].tolist())

mdi_variants = {
    "col0重要度_col1名字_desc": mdi_raw.sort_values(0, ascending=False)[1].astype(str).tolist(),
    "col1重要度_col0名字_desc": mdi_raw.sort_values(1, ascending=False)[0].astype(str).tolist(),
}

for oname, ours in ours_sets.items():
    freq = Counter(ours)
    our_rank = [c for c, _ in freq.most_common()]
    for mname, mrank in mdi_variants.items():
        common = [c for c in our_rank if c in set(mrank)]
        ov = len(set(mrank[:20]) & set(our_rank[:20]))
        rho = None
        if len(common) > 2:
            rk = {c: i for i, c in enumerate(mrank)}
            rho = round(float(stats.spearmanr([rk[c] for c in common], list(range(len(common)))).statistic), 4)
        print(f"{oname:12s} × {mname:28s} | common={len(common):3d} ov={ov:2d} rho={rho}")
        # 归一化名再试
        mnorm = [norm(c) for c in mrank]
        cnorm = [c for c in our_rank if norm(c) in set(mnorm)]
        ov2 = len({norm(c) for c in mrank[:20]} & {norm(c) for c in our_rank[:20]})
        if cnorm:
            rkn = {norm(c): i for i, c in enumerate(mrank)}
            rho2 = round(float(stats.spearmanr([rkn[norm(c)] for c in cnorm], list(range(len(cnorm)))).statistic), 4)
        else:
            rho2 = None
        print(f"{'':12s}   (归一化名) common={len(cnorm):3d} ov={ov2:2d} rho={rho2}")
