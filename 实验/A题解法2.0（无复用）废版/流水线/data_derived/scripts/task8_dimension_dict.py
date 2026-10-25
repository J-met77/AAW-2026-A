# -*- coding: utf-8 -*-
"""阶段1-1 量纲字典构建：校准集对账 + 全 234 列量纲落类 → 量纲字典-正式版.csv

方法（规格 §1.3 / §二-1）：
1. 标识符/派生汇总按固定清单落类；
2. 共享列（1.csv × 8.xlsx Calibrated chemical dataset，按 beer 对齐、列名归一化
   匹配，70 列）：逐列检验 y=10^x（log10 类）或 y=x（raw 类），以剔除删失行
   （校准集 y=0=低于检出限、1.csv 检出限哨兵行）后的中位相对误差判定，
   含 LOD 行偏差与离群行落档；
3. 非共享列：含检出限哨兵（-1.81781854≈log10(0.0152)）或负值 → log10浓度；
   无哨兵且无负值 → 原始浓度（浓度量级原值）；
4. 共享 log10 中规格 §1.3-2 点名的理化 6 列 → 理化log10。

预期落类计数（规格 §1.3）：log10浓度 173 + 原始浓度 48 + 理化log10 6 +
派生汇总 4 + 标识符 3 = 234。计数不符即非零退出（DG-B 精神）。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code" / "src"))
import common  # noqa: E402

OUT_CSV = common.DICT_CSV
EXPECT = {"log10浓度": 173, "原始浓度": 48, "理化log10": 6, "派生汇总": 4, "标识符": 3}


def norm_col(c: str) -> str:
    """列名归一化：小写并剔除单位分隔符（Calibrated 列名带单位如 acetic_acid.g.L.）。"""
    s = str(c).lower()
    for ch in " .-()[]/":
        s = s.replace(ch, "")
    return s


def main() -> int:
    d1 = common.load_raw()[0]
    cal = pd.read_excel(common.ATT / "8.xlsx", sheet_name="Calibrated chemical dataset")
    print(f"[task8] 1.csv {d1.shape}；Calibrated {cal.shape}")

    # ---- 共享列匹配（归一化列名，排除标识符）----
    id_norm = {norm_col(c) for c in common.ID_COLS}
    n1 = {}
    for c in d1.columns:
        n1.setdefault(norm_col(c), []).append(c)
    shared = {}  # 1.csv 列 -> 校准集列
    for c in cal.columns:
        k = norm_col(c)
        if k in id_norm or k not in n1:
            continue
        cand = n1[k]
        if len(cand) == 1:
            shared[cand[0]] = c
        else:
            print(f"[task8][警告] 归一化列名冲突（跳过对账）: {cand}")
    print(f"[task8] 共享特征列（对账对象）: {len(shared)}")

    # ---- 共享列逐列对账 ----
    align = d1[["beer"]].merge(cal[["beer"]], on="beer", how="inner")
    assert len(align) == 250, f"beer 对齐失败：{len(align)}"
    rec = {}
    for c1, cc in shared.items():
        x = pd.to_numeric(d1[c1], errors="coerce")
        y = pd.to_numeric(cal[cc], errors="coerce")
        df = pd.DataFrame({"beer": d1["beer"].to_numpy(), "x": x.to_numpy(), "y": y.to_numpy()}).dropna()
        censored = (df["y"] == 0) | (np.abs(df["x"] - common.LOD_SENTINEL) < 1e-6)
        use = df[~censored]
        if len(use) < 10:  # 删失占比过高的列放宽为仅剔 y=0
            use = df[df["y"] != 0]
        denom = np.maximum(np.abs(use["y"].to_numpy()), 1e-12)
        with np.errstate(over="ignore"):  # raw 列计算落选假设 10^x 时 x 可达 1e4 → inf，无害
            rel_log = float(np.median(np.abs(use["y"].to_numpy() - 10.0 ** use["x"].to_numpy()) / denom))
            rel_raw = float(np.median(np.abs(use["y"].to_numpy() - use["x"].to_numpy()) / denom))
        cls = "log10" if rel_log < rel_raw else "raw"
        # 离群行落档（判类口径下相对偏差最大者）
        if cls == "log10":
            dev = np.abs(use["y"].to_numpy() - 10.0 ** use["x"].to_numpy()) / denom
        else:
            dev = np.abs(use["y"].to_numpy() - use["x"].to_numpy()) / denom
        i_out = int(np.argmax(dev))
        rec[c1] = dict(
            cal_col=cc,
            n_used=int(len(use)),
            rel_log=rel_log,
            rel_raw=rel_raw,
            cls=cls,
            n_lod=int((df["y"] == 0).sum()),
            outlier_beer=int(use["beer"].iloc[i_out]),
            outlier_dev=float(dev[i_out]),
        )

    # ---- 全 234 列落类 ----
    feats = [c for c in d1.columns if c not in common.ID_COLS]
    rows = []
    for i, c in enumerate(d1.columns):
        v = pd.to_numeric(d1[c], errors="coerce")
        if c in common.ID_COLS:
            cls, basis = "标识符", "固定（ID_COLS，规格 §1.3-7 禁入特征矩阵）"
        elif c in common.DERIVED_SUM:
            cls, basis = "派生汇总", "固定（DERIVED_SUM 汇总列）"
        elif c in shared:
            r = rec[c]
            if r["cls"] == "log10":
                if c in common.PHYSIOCHEM_LOG10:
                    cls = "理化log10"
                    basis = "校准对账 y=10^x + 规格 §1.3-2 理化点名"
                else:
                    cls = "log10浓度"
                    basis = "校准对账 y=10^x"
            else:
                cls, basis = "原始浓度", "校准对账 y=x"
        else:
            vv = v.dropna().to_numpy()
            n_sent = int((np.abs(vv - common.LOD_SENTINEL) < 1e-6).sum())
            other_neg = int(((vv < 0) & (np.abs(vv - common.LOD_SENTINEL) > 1e-6)).sum())
            if n_sent == 0 and other_neg == 0:
                cls, basis = "原始浓度", "非共享：无检出限哨兵且无负值（浓度量级原值）"
            else:
                cls, basis = "log10浓度", f"非共享：检出限哨兵 {n_sent} 行（log10(LOD) 删失指纹）"
        r = rec.get(c)
        rows.append(
            {
                "列名": c,
                "序号": i,
                "量纲类别": cls,
                "判定依据": basis,
                "校准集列名": r["cal_col"] if r else "",
                "对账n": r["n_used"] if r else "",
                "对账相对偏差log10": r["rel_log"] if r else "",
                "对账相对偏差raw": r["rel_raw"] if r else "",
                "LOD行数_校准集0": r["n_lod"] if r else "",
                "哨兵行数": int((np.abs(v.dropna().to_numpy() - common.LOD_SENTINEL) < 1e-6).sum())
                if c not in shared and c not in common.ID_COLS
                else (int((np.abs(d1[c].dropna().to_numpy() - common.LOD_SENTINEL) < 1e-6).sum()) if r else ""),
                "离群行beer": r["outlier_beer"] if r else "",
                "离群行相对偏差": r["outlier_dev"] if r else "",
                "备注": "",
            }
        )
    dd = pd.DataFrame(rows)

    # ---- 计数红线自检 ----
    counts = dd["量纲类别"].value_counts().to_dict()
    print(f"[task8] 落类计数: {counts}")
    bad = {k: (counts.get(k, 0), v) for k, v in EXPECT.items() if counts.get(k, 0) != v}
    if bad or len(dd) != 234:
        print(f"[task8][失败] 计数与规格 §1.3 不符: 期望 {EXPECT}，实际 {counts}；短列 {bad}")
        return 1

    # 校准对账质量自检：判类口径下胜出误差必须显著小于落选误差
    for c1, r in rec.items():
        win = r["rel_log"] if r["cls"] == "log10" else r["rel_raw"]
        lose = r["rel_raw"] if r["cls"] == "log10" else r["rel_log"]
        if win > 1e-6 and win > lose * 0.5:
            print(f"[task8][警告] 对账边际偏窄: {c1} win={win:.3g} lose={lose:.3g}")

    common.DERIVED.mkdir(parents=True, exist_ok=True)
    dd.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    n_shared_log10 = sum(1 for c in shared if rec[c]["cls"] == "log10")
    n_shared_raw = len(shared) - n_shared_log10
    print(
        f"[task8] 共享 70 列对账: {n_shared_log10} log10（含理化 6）+ {n_shared_raw} raw"
        f"；非共享: log10浓度 {counts.get('log10浓度', 0) - (n_shared_log10 - 6)} + "
        f"原始浓度 {counts.get('原始浓度', 0) - n_shared_raw}"
    )
    print(f"[task8] 写出 {OUT_CSV}（{len(dd)} 行，utf-8-sig）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
