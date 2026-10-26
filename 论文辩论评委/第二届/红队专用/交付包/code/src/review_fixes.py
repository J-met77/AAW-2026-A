# -*- coding: utf-8 -*-
"""评审补强独立脚本：stale_hops 感官级约束（4+1 结构闭环）+ 风格内相关敏感性 + 回簇展开。"""
import json, os, sys
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(__file__))
import common as C
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import MultiTaskElasticNet

R = C.RESULTS
out = {}


def stale_hops():
    """D3 的 1/5 感官级约束：迁移谱经 Q1 层0 预测 stale_hops 等级 ≤ 源啤酒等级（问题1 表）。"""
    tm = pd.read_csv(R + r"\问题3_迁移谱.csv", encoding="utf-8-sig")
    d1, d4, *_ = C.load_raw()
    Xn, _ = C.feature_space(d1)
    Z_df = d4[C.sensory_dims(d4)]
    feats = list(Xn.columns)
    m = Pipeline([("sc", StandardScaler()),
                  ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))]).fit(Xn.values, Z_df.values)
    f4 = pd.read_csv(C.FIGDATA + r"\F4_锚定分级表.csv", encoding="utf-8-sig").set_index("dim")
    j = list(Z_df.columns).index("stale_hops")
    mu, sg = float(f4.loc["stale_hops", "mu_stat"]), float(f4.loc["stale_hops", "sigma_stat"])
    g1 = pd.read_csv(R + r"\问题1_内部_三列组.csv", encoding="utf-8-sig").set_index("beer")  # 两层化后 _等级 列在内部三列组文件
    rows = []
    for _, r in tm.iterrows():
        zh = m.predict(r[feats].values.astype(float).reshape(1, -1))[0, j]
        pred_s = float(np.clip(mu + sg * zh, 0, 6))
        pred_grade = int(np.round(pred_s))
        src_grade = int(g1.loc[int(r.src_beer), "stale_hops_等级"])
        rows.append(dict(beer=int(r["src_beer"]), status=r["status"],
                         src_grade=src_grade, pred_grade=pred_grade, pred_s=round(pred_s, 2),
                         sensory_ok=bool(pred_grade <= src_grade)))
    df = pd.DataFrame(rows)
    df.to_csv(R + r"\问题3_缺陷约束感官级stale_hops.csv", index=False, encoding="utf-8-sig")
    out["stale_hops"] = dict(n=len(df), ok=int(df["sensory_ok"].sum()),
                             violation_detail=df[~df["sensory_ok"]].to_dict("records"))
    print("stale_hops 感官级:", out["stale_hops"]["ok"], "/", out["stale_hops"]["n"])


def style_adjusted():
    """风格内（去风格均值）相关：语义直锚 ρ 与 6.csv 2200 格的方向保持率。"""
    d1, d4, *_ = C.load_raw()
    Xn, Xc = C.feature_space(d1)
    Z_df = d4[C.sensory_dims(d4)]
    grp = d1["tasting_category_fine"]
    f4 = pd.read_csv(C.FIGDATA + r"\F4_锚定分级表.csv", encoding="utf-8-sig")
    sem = f4[(f4["kind"] == "chem") & (~f4["compound"].astype(str).str.startswith("类OAV"))]
    adj = []
    for r in sem.itertuples():
        if r.compound not in Xc.columns:
            continue
        z = Z_df[r.dim].values
        x = Xc[str(r.compound)].values
        zd = z - pd.Series(z).groupby(grp).transform("mean").values
        xd = x - pd.Series(x).groupby(grp).transform("mean").values
        rho_adj = stats.spearmanr(zd, xd).statistic
        adj.append(dict(dim=r.dim, compound=r.compound, rho_total=float(r.rho),
                        rho_within=round(float(rho_adj), 3),
                        sign_keep=bool(np.sign(rho_adj) == np.sign(float(r.rho)))))
    pd.DataFrame(adj).to_csv(R + r"\问题1_锚定ρ_风格内敏感性.csv", index=False, encoding="utf-8-sig")
    out["anchor_within"] = dict(n=len(adj), sign_keep=sum(a["sign_keep"] for a in adj),
                                med_within=round(float(np.nanmedian([a["rho_within"] for a in adj])), 3))
    print("锚定风格内:", out["anchor_within"])
    # 6.csv 方向保持率
    d6 = pd.read_csv(C.ATT + r"\6.csv", index_col=0)
    mp = pd.read_csv(C.DERIVED + r"\命名映射-终版.csv", encoding="utf-8-sig")
    mp.columns = [str(c).lstrip("﻿") for c in mp.columns]
    n2c = dict(zip(mp["name_2csv"].astype(str).str.strip(), mp["col_1csv"].astype(str).str.strip()))
    br = pd.read_csv(C.DERIVED + r"\感官标签桥接表.csv", encoding="utf-8-sig")
    partA = br[br["桥接目标代码"].astype(str).isin(Z_df.columns)]
    l2c = dict(zip(partA["原始名称"].astype(str).str.strip(), partA["桥接目标代码"].astype(str).str.strip()))
    keep = 0
    tot = 0
    for ri, row in enumerate(d6.index):
        col1 = n2c.get(str(row).strip())
        if col1 is None or col1 not in Xn.columns:
            continue
        x = Xn[col1].values
        xd = x - pd.Series(x).groupby(grp).transform("mean").values
        for ci, cn in enumerate(d6.columns):
            dim = l2c.get(str(cn).strip())
            if dim is None:
                continue
            z = Z_df[dim].values
            zd = z - pd.Series(z).groupby(grp).transform("mean").values
            r_adj = stats.spearmanr(zd, xd).statistic
            if np.isfinite(r_adj):
                tot += 1
                keep += bool(np.sign(r_adj) == np.sign(float(d6.iloc[ri, ci])))
    out["sixcsv_within_signkeep"] = dict(tot=tot, keep=keep, rate=round(keep / tot, 3) if tot else None)
    print("6.csv 风格内方向保持:", out["sixcsv_within_signkeep"])


def cluster_expand():
    """回簇展开：各维 Top-3 代表的簇内机制成员（簇内与该维 spearman 最高的 2 名）。"""
    d1, d4, *_ = C.load_raw()
    Xn, _ = C.feature_space(d1)
    Z_df = d4[C.sensory_dims(d4)]
    nodes = pd.read_csv(C.FIGDATA + r"\F2_网络节点.csv", encoding="utf-8-sig")
    t3 = pd.read_csv(R + r"\问题2_Top3清单.csv", encoding="utf-8-sig")
    comm = dict(zip(nodes["node"], nodes["community"]))
    rows = []
    for r in t3.itertuples():
        for rank, rep in enumerate([r.top1, r.top2, r.top3], 1):
            cm = comm.get(rep, -1)
            members = [n for n, c in comm.items() if c == cm and n != rep]
            if len(members) < 2 or cm < 0:
                rows.append(dict(dim=r.dim, rank=rank, rep=rep, community=cm, expand=""))
                continue
            rhos = {mb: stats.spearmanr(Xn[mb].values, Z_df[r.dim].values).statistic for mb in members}
            top2 = sorted(rhos, key=lambda k: -abs(rhos[k]))[:2]
            rows.append(dict(dim=r.dim, rank=rank, rep=rep, community=cm,
                             expand="; ".join(f"{m}({rhos[m]:+.2f})" for m in top2)))
    pd.DataFrame(rows).to_csv(R + r"\问题2_Top3回簇展开.csv", index=False, encoding="utf-8-sig")
    print("回簇展开:", len(rows), "行")


if __name__ == "__main__":
    stale_hops()
    style_adjusted()
    cluster_expand()
    json.dump(out, open(R + r"\评审补强汇总.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
    print(json.dumps(out, ensure_ascii=False)[:800])
