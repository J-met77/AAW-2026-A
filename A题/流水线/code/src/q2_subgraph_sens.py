# -*- coding: utf-8 -*-
"""问题二纯化合物子图敏感性（评审 3.1 补强）：
217 单分子节点（排除 4 计算汇总+4 混合池+6 物化测量量）上重建图+共识+全数据三法，
与主口径（231 全量）逐维 Top-3 对比。协议与主口径一致（τ=0.4 正边、CPM 共识 100 次、
Borda 定档）；bootstrap 不重复（轻量敏感性，披露）。"""
import json, os, sys, time
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(__file__))
import common as C
import q2_pipeline as Q2
import igraph as ig
import leidenalg
from joblib import Parallel, delayed
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import MultiTaskElasticNet
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.inspection import permutation_importance

NON_MOL = ['esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum',
           'GFS', 'unfermentables', 'betaglucan.mg.L.', 'protein.g.L.',
           'kcalperc', 'color.EBC.', 'bitterness', 'pH', 'CO2.PSI.', 'iron']


def main():
    print("[子图] 217 单分子节点敏感性 ...")
    d1, d4, *_ = C.load_raw()
    Xn, _ = C.feature_space(d1)
    Z_df = d4[C.sensory_dims(d4)]
    Z = Z_df.values
    feats = list(Xn.columns)
    mol = [c for c in feats if c not in NON_MOL]
    assert len(mol) == 217
    Xm = Xn[mol].values
    R = np.corrcoef(stats.rankdata(Xm, axis=0), rowvar=False)  # 秩相关矩阵（Spearman 同构）

    g, neg = Q2.build_graph(R, mol, 0.4)
    print(f"  子图: 节点 {g.vcount()} 边 {g.ecount()} 负强对 {len(neg)}")
    part, co = Q2.consensus_leiden(g)
    comms = [c for c in part if len(c) >= 2]
    reps = Q2.representatives(part, R, mol)
    print(f"  Leiden 社区(≥2)={len(comms)} 代表数={len(reps)}")

    reps_mask = np.zeros(217, bool); reps_mask[reps] = True
    sel = np.where(reps_mask)[0]
    Xs, fs = Xm[:, sel], [mol[i] for i in sel]

    def one(j):
        gbm = GradientBoostingRegressor(n_estimators=100, max_depth=3,
                                        random_state=C.seed_of(9, 100000 + j)).fit(Xs, Z[:, j])
        r = permutation_importance(gbm, Xs, Z[:, j], n_repeats=10,
                                   random_state=C.seed_of(9, 200000 + j), n_jobs=1)
        return j, gbm.feature_importances_, r.importances_mean

    en = Pipeline([("sc", StandardScaler()),
                   ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))]).fit(Xs, Z)
    imp_en = en.named_steps["m"].coef_
    imp_mdi = np.zeros((50, Xs.shape[1]))
    imp_perm = np.zeros_like(imp_mdi)
    for j, mdi, perm in Parallel(n_jobs=6, verbose=0)(delayed(one)(j) for j in range(50)):
        imp_mdi[j], imp_perm[j] = mdi, perm
    top3_sub, _ = Q2.borda_top3([imp_en, imp_mdi, imp_perm], fs)

    # 与主口径对比
    t3_main = pd.read_csv(C.RESULTS + r"\问题2_Top3清单.csv", encoding="utf-8-sig")
    rows = []
    for j in range(50):
        a = set(t3_main.iloc[j][["top1", "top2", "top3"]])
        b = set(top3_sub[j])
        u = a | b
        jac = len(a & b) / len(u) if u else 1.0
        rows.append(dict(dim=Z_df.columns[j],
                         main_top1=t3_main.iloc[j]["top1"], sub_top1=top3_sub[j][0],
                         top1_change=bool(t3_main.iloc[j]["top1"] != top3_sub[j][0]),
                         sub_top2=top3_sub[j][1], sub_top3=top3_sub[j][2],
                         jaccard3=round(jac, 3),
                         note=("主口径 Top-1 为非单分子节点" if t3_main.iloc[j]["top1"] in NON_MOL else "")))
    df = pd.DataFrame(rows)
    df.to_csv(C.RESULTS + r"\问题2_化合物子图敏感性.csv", index=False, encoding="utf-8-sig")
    n_chg = int(df["top1_change"].sum())
    med_jac = float(df["jaccard3"].median())
    affected = df[df["note"] != ""][["dim", "main_top1", "sub_top1"]]
    summary = dict(nodes=217, edges=g.ecount(), n_comm=len(comms), n_reps=len(reps),
                   top1_change=n_chg, top3_jaccard_median=round(med_jac, 3),
                   dims_with_nonmol_top1=len(affected))
    json.dump(summary, open(C.RESULTS + r"\问题2_化合物子图敏感性_汇总.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False))
    print(affected.to_string(index=False))


if __name__ == "__main__":
    main()
