# -*- coding: utf-8 -*-
"""figures_data 补充导出（L10 契约中不属于三问管线主体的纯数据整理件）。
F1 量纲混布全景 + 检出限指纹（图1 数据契约）。"""
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import common as C

os.makedirs(C.FIGDATA, exist_ok=True)


def main():
    d1, *_ = C.load_raw()
    dd = C.load_dict()
    feats = [c for c in d1.columns if c not in C.ID_COLS]
    rows = []
    for c in feats:
        v = pd.to_numeric(d1[c], errors="coerce")
        cat = dd.set_index("列名").loc[c, "量纲类别"]
        rows.append(dict(col=c, category=cat, n_missing=int(v.isna().sum()),
                         vmin=float(v.min()), vmax=float(v.max()),
                         lod_fingerprint=bool(-1.95 <= v.min() <= -1.70)))
    F1 = pd.DataFrame(rows)
    F1.to_csv(C.FIGDATA + r"\F1a_量纲全景.csv", index=False, encoding="utf-8-sig")
    # F1b: 校准集对账证据（37 log10 + 33 raw）
    cal = pd.read_excel(C.ATT + r"\8.xlsx", sheet_name="Calibrated chemical dataset")
    a = d1.sort_values("beer").reset_index(drop=True)
    b = cal.sort_values("beer").reset_index(drop=True)
    rec = []
    for c in [x for x in b.columns if x not in C.ID_COLS and x in feats]:
        x, y = pd.to_numeric(a[c], "coerce"), pd.to_numeric(b[c], "coerce")
        ok = x.notna() & y.notna()
        dl = float((10 ** x[ok] - y[ok]).abs().median())
        dr = float((x[ok] - y[ok]).abs().median())
        rec.append(dict(col=c, median_dev_log10=dl, median_dev_raw=dr,
                        verdict=("log10" if dl <= 0.05 else "raw")))
    pd.DataFrame(rec).to_csv(C.FIGDATA + r"\F1b_校准对账.csv", index=False, encoding="utf-8-sig")
    print("figures_export done:", F1["category"].value_counts().to_dict())


if __name__ == "__main__":
    main()
