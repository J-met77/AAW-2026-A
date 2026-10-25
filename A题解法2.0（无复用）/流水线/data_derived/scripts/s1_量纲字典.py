# -*- coding: utf-8 -*-
r"""
s1_量纲字典.py —— 任务1：1.csv 全 234 列量纲字典（规格 §二.1 / §1.3-3）

方法：
  A. 共享列对账：8.xlsx 'Calibrated chemical dataset'（250×73，70 个数据列）与 1.csv
     按列名精确对齐（已实测 70 列全部同名共享、行序按 beer 一致）。
     逐列双候选对账：
       log10 候选 = |10^x − c| / c ；raw 候选 = |x − c| / c （c=校准浓度）
       校准集 c==0 的行 = 低于检出限（规格 §1.3-4），在偏差统计中排除并计数披露；
       x 为 NaN 的行同样排除。
     各取中位相对偏差，较小者胜出；胜出候选中相对偏差>5% 的行计为离群行并落档。
  B. 非共享列（231−70=161）按值域/语义分派：
       esters_sum/aroma_hops_sum/acids_sum/sulfur_sum → 派生汇总（点名）；
       含负值列 → log10 浓度（负值只能来自对数空间；原始浓度非负）；
       全正值非点名列 → 原始浓度（若按 log10 解读，隐含浓度 10^3.4–10^8.7 μg/L
       超出啤酒挥发性物质合理上限，作为原始浓度(3.4–8.7 μg/L)则合理；
       证据随列落档）。
  C. 语义覆盖：共享列中胜出 log10 的 6 个理化列（pH/bitterness/ethanol../color.EBC./
     CO2.PSI./glycerol）划归 理化log10（规格 §1.3-2：理化列=log10(真实量纲)）；
     beer/beer_id/tasting_category_fine → 标识符（禁入特征矩阵，规格 §1.3-7）。
  D. 自检：五类计数 vs 预期 log10浓度173 + 原始浓度48 + 理化log10 6 + 派生汇总4
     + 标识符3 = 234（规格 §1.3-3），偏差如实打印。

红线：无行删除、无异常值删除；−1.824=log10(0.015) 为检出限删失指纹，非错误值。

产物：
  流水线\data_derived\量纲字典-正式版.csv          （列名,量纲类别；234 行）
  流水线\data_derived\中间档\量纲对账明细.csv       （70 共享列逐列双候选证据）
  流水线\data_derived\中间档\非共享列分派证据.csv   （161 列逐列分派依据）
  流水线\data_derived\中间档\量纲全景_逐列minmax负值占比.csv（fig1 底数）
  流水线\data_derived\中间档\检出限指纹_分布.csv    （log10 列 min 分布）
"""
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]          # 沙箱根 A题解法2.0（无复用）
ATT = ROOT / "附件"
DERIVED = ROOT / "流水线" / "data_derived"
MID = DERIVED / "中间档"

ID_COLS = ["beer", "beer_id", "tasting_category_fine"]
DERIVED_SUM = ["esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"]
# 规格 §1.3-2 理化六列（log10(真实量纲)）
PHYSICO = ["pH", "bitterness", "ethanol..v.v.", "color.EBC.", "CO2.PSI.", "glycerol"]
# 规格 §1.3-3 点名警示：实测为 raw、勿 10^x
MUST_BE_RAW = ["ethyl.butyrate", "ethyl.isobutyrate", "hexyl.acetate"]
LOD_LOG = np.log10(0.015)                            # -1.8239087409...
EXPECTED = {"log10浓度": 173, "原始浓度": 48, "理化log10": 6, "派生汇总": 4, "标识符": 3}
REL_OUTLIER = 0.05                                   # 离群行判据：胜出候选相对偏差>5%


def read_csv_probe(path: Path) -> pd.DataFrame:
    """编码试探：utf-8 → gbk → latin1，返回首个成功读取的 DataFrame（附件实测全为 utf-8）。"""
    last = None
    for enc in ("utf-8", "gbk", "latin1"):
        try:
            return pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError as e:               # 仅编码错误才降级
            last = e
    raise RuntimeError(f"无法读取 {path}: {last}")


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    MID.mkdir(parents=True, exist_ok=True)

    d1 = read_csv_probe(ATT / "1.csv")
    cal = pd.read_excel(ATT / "8.xlsx", sheet_name="Calibrated chemical dataset")
    print(f"[s1] 1.csv {d1.shape}；Calibrated {cal.shape}")

    # 行对齐验证（beer 列逐行一致才允许按行对账）
    assert (d1["beer"].values == cal["beer"].values).all(), "1.csv 与 Calibrated 行序不一致"
    assert (d1["tasting_category_fine"].values == cal["tasting_category_fine"].values).all()

    cal_cols = [c for c in cal.columns if c not in ID_COLS]
    shared = [c for c in cal_cols if c in set(d1.columns)]
    cal_only = [c for c in cal_cols if c not in set(d1.columns)]
    print(f"[s1] 共享列 {len(shared)}（Calibrated 独有 {len(cal_only)}）")

    # ---------------- A. 共享列双候选对账 ----------------
    recon_rows = []
    winner = {}
    for c in shared:
        x = d1[c].astype(float).to_numpy()
        v = cal[c].astype(float).to_numpy()
        m = ~np.isnan(x) & ~np.isnan(v)
        n_lod_zero = int((m & (v == 0)).sum())       # 校准集 0 = 低于检出限 → 排除并披露
        m &= v > 0
        n_nan_x = int(np.isnan(x).sum())
        if m.sum() == 0:
            raise RuntimeError(f"列 {c} 无有效对账行")
        xs, vs = x[m], v[m]
        with np.errstate(over="ignore", invalid="ignore"):
            cand_log = np.where(xs < 30.0, np.abs(10.0 ** xs - vs) / vs, np.inf)
        cand_raw = np.abs(xs - vs) / vs
        med_log, med_raw = float(np.median(cand_log)), float(np.median(cand_raw))
        win = "log10" if med_log < med_raw else "raw"
        win_dev = cand_log if win == "log10" else cand_raw
        n_out = int((win_dev > REL_OUTLIER).sum())
        win_med, lose_med = (med_log, med_raw) if win == "log10" else (med_raw, med_log)
        ratio = float(np.inf) if win_med == 0 else lose_med / win_med
        winner[c] = win
        recon_rows.append({
            "列名": c,
            "log10候选中位相对偏差": med_log,
            "raw候选中位相对偏差": med_raw,
            "胜出候选": win,
            "偏差优势比(败者/胜者)": ratio,
            "有效对账行数": int(m.sum()),
            "LOD零值排除行数": n_lod_zero,
            "1csvNaN排除行数": n_nan_x,
            "胜出候选离群行数(>5%)": n_out,
            "备注": "",
        })
    recon = pd.DataFrame(recon_rows)

    # 规格警示交叉核对
    for c in MUST_BE_RAW:
        assert winner[c] == "raw", f"规格 §1.3-3 点名 raw 列 {c} 实测为 {winner[c]}，须上报"
    recon.loc[recon["列名"].isin(MUST_BE_RAW), "备注"] = "规格点名raw(勿10^x)，实测一致"

    # ---------------- B. 量纲类别分派 ----------------
    cat = {}
    for c in d1.columns:                              # 保持 1.csv 列序
        if c in ID_COLS:
            cat[c] = "标识符"
        elif c in DERIVED_SUM:
            cat[c] = "派生汇总"
        elif c in winner:
            cat[c] = "理化log10" if c in PHYSICO else ("log10浓度" if winner[c] == "log10" else "原始浓度")
    nons = [c for c in d1.columns if c not in ID_COLS and c not in winner and c not in DERIVED_SUM]
    nons_evi = []
    for c in nons:
        v = d1[c].astype(float).dropna().to_numpy()
        assert len(v) > 0
        n_neg = int((v < 0).sum())
        if n_neg > 0:
            r = "含负值：负值仅可能出现在对数空间（原始浓度非负）→ log10浓度"
            cat[c] = "log10浓度"
        else:
            r = (f"全正值[min={v.min():.3f},max={v.max():.3f}]；若按log10解读隐含浓度"
                 f"10^{v.min():.1f}–10^{v.max():.1f} μg/L 超出啤酒挥发物合理上限，"
                 f"按原始浓度({v.min():.1f}–{v.max():.1f} μg/L)解读合理 → 原始浓度")
            cat[c] = "原始浓度"
        nons_evi.append({"列名": c, "负值行数": n_neg, "min": float(v.min()), "max": float(v.max()),
                         "分派": cat[c], "分派依据": r})

    n_shared_log10 = sum(1 for c in shared if winner[c] == "log10")
    n_shared_raw = len(shared) - n_shared_log10
    print(f"[s1] 共享 {len(shared)} 列对账：log10 {n_shared_log10} + raw {n_shared_raw}"
          f"（规格预期 37+33）")

    # ---------------- C. 产出量纲字典 ----------------
    dd = pd.DataFrame({"列名": list(d1.columns), "量纲类别": [cat[c] for c in d1.columns]})
    assert len(dd) == 234 and dd["量纲类别"].notna().all()
    dd.to_csv(DERIVED / "量纲字典-正式版.csv", index=False, encoding="utf-8-sig")
    recon.to_csv(MID / "量纲对账明细.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(nons_evi).to_csv(MID / "非共享列分派证据.csv", index=False, encoding="utf-8-sig")

    # ---------------- D. 自检：五类计数 vs 预期 ----------------
    got = dd["量纲类别"].value_counts().to_dict()
    print("[s1] 五类计数 实测 vs 预期：")
    for k, exp in EXPECTED.items():
        g = got.get(k, 0)
        flag = "OK" if g == exp else "偏离"
        print(f"    {k}: {g} vs {exp}  {flag}")
    total_ok = all(got.get(k, 0) == exp for k, exp in EXPECTED.items())
    print(f"[s1] 五类合计 {dd['量纲类别'].count()} / 234；与规格预期逐类一致: {total_ok}")

    # ---------------- E. fig1 底数：量纲全景 + 检出限指纹 ----------------
    pan_rows = []
    for c in d1.columns:
        if c in ID_COLS:
            continue
        v = d1[c].astype(float)
        sv = v.dropna()
        pan_rows.append({
            "列名": c, "量纲类别": cat[c],
            "min": float(sv.min()), "max": float(sv.max()),
            "负值占比": float((sv < 0).mean()),
            "NaN数": int(v.isna().sum()),
        })
    pan = pd.DataFrame(pan_rows)
    log_like = pan[pan["量纲类别"].isin(["log10浓度", "理化log10"])]

    # 检出限指纹：log 空间列 min 的众数（名义检出限 0.015 μg/L → log10≈-1.824；
    # 实测指纹以众数为准，不硬编码名义值）
    min_counts = log_like["min"].round(6).value_counts()
    modal_min, modal_n = float(min_counts.index[0]), int(min_counts.iloc[0])
    pan["min为检出限指纹"] = pan["min"].round(6).eq(round(modal_min, 6)) & pan["量纲类别"].isin(
        ["log10浓度", "理化log10"])
    pan.to_csv(MID / "量纲全景_逐列minmax负值占比.csv", index=False, encoding="utf-8-sig")

    n_neg_cols = int((pan["负值占比"] > 0).sum())
    raw_like = pan[pan["量纲类别"] == "原始浓度"]
    n_raw_tinyfloor = int((raw_like["min"] < 1e-3).sum())
    print(f"[s1] 检出限指纹（左删失）：log空间 {len(log_like)} 列中 {modal_n} 列共享同一 min="
          f"{modal_min:.6f}（=log10({10**modal_min:.5f} μg/L)≈名义检出限 0.015 μg/L，"
          f"log10(0.015)={LOD_LOG:.6f}；按实测指纹 -{abs(modal_min):.4f} 记录）；"
          f"红线：该值为删非错，禁删禁改")
    print(f"[s1] 原始浓度侧 {n_raw_tinyfloor}/{len(raw_like)} 列 min<1e-3（极小圆整占位值，"
          f"同为左删失表现，如实披露）")
    print(f"[s1] 含负值数值列 {n_neg_cols} / {len(pan)}（负值=log空间正常现象，红线：禁删）")
    fp_rows = [{
        "指标": "log空间min众数(实测检出限指纹)", "min值": modal_min,
        "隐含浓度(μg/L)": 10 ** modal_min, "共享列数": modal_n,
        "名义检出限log10(0.015)": LOD_LOG, "偏差(名义-实测)": LOD_LOG - modal_min,
    }, {
        "指标": "log空间min次众数", "min值": float(min_counts.index[1]) if len(min_counts) > 1 else np.nan,
        "隐含浓度(μg/L)": 10 ** float(min_counts.index[1]) if len(min_counts) > 1 else np.nan,
        "共享列数": int(min_counts.iloc[1]) if len(min_counts) > 1 else 0,
        "名义检出限log10(0.015)": LOD_LOG, "偏差(名义-实测)": np.nan,
    }]
    pd.DataFrame(fp_rows).to_csv(MID / "检出限指纹_分布.csv", index=False, encoding="utf-8-sig")
    (min_counts.rename_axis("log10列min值").reset_index(name="列数")
     .to_csv(MID / "检出限指纹_min值全分布.csv", index=False, encoding="utf-8-sig"))

    # 附：1.csv 原始缺失（原始附件空值，非派生）统计——插补政策见规格 §1.4
    miss = d1.isna().sum()
    miss = miss[miss > 0]
    print(f"[s1] 1.csv 原始附件空值：{int(miss.sum())} 个，分布 {miss.to_dict()}")

    print(f"[s1] 完成：{DERIVED / '量纲字典-正式版.csv'}（234 行）")


if __name__ == "__main__":
    warnings.filterwarnings("ignore", category=DeprecationWarning)
    main()
