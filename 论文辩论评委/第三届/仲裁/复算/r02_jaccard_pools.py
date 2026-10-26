# -*- coding: utf-8 -*-
"""#10 复算：同方法（B 规格）跨池 Jaccard —— 池效应分离。

动机：争议#10（预授权"同池分析"）——B 报 EN~MDI Top-3 Jaccard 0.238@119 代表池，
hzf 报两主方法 0.098@217 单分子池，跨池对表是否成立。以 B 自身全数据三法规格
（q2_pipeline.full_data_importance：ENet + GBM MDI + PERM，种子逐字复刻）在三个
候选池上重算：231 全特征 / 119 B 代表 / 217 hzf 单分子。先复现 B 落盘两版值
（0.172/0.15/0.688 与 0.238/0.238/0.682）作为保真验证，再读 217 池结果。
"""
import sys, time
from pathlib import Path
import numpy as np
import pandas as pd

T0 = time.time()
PKG = Path(r"C:\Users\21732\Desktop\论文辩论评委\第三届\红队（论文是复用版）\交付包")
HZF = Path(r"C:\Users\21732\Desktop\论文辩论评委\第三届\蓝队（hzf作品）\赛道A-啤酒")
sys.path.insert(0, str(PKG / "code" / "src"))
import common as C
import q2_pipeline as Q2
from sklearn.inspection import permutation_importance
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import MultiTaskElasticNet

Xn, _ = C.feature_space()
X = Xn.values
feats = list(Xn.columns)
d4 = pd.read_csv(C.ATT + r"\4.csv")
Z = d4[C.sensory_dims(d4)].values

# 池定义
f2 = pd.read_csv(PKG / "results" / "figures_data" / "F2_网络节点.csv", encoding="utf-8-sig")
reps_119 = [n for n, r in zip(f2["node"], f2["is_rep"]) if str(r) == "True"]
fm = pd.read_csv(HZF / "output" / "research_v2" / "q2" / "feature_mapping.csv")
hzf_217 = fm[fm["feature_type"] == "individual_compound"]["feature"].tolist()  # 231 列中筛 217 单分子
assert set(reps_119) <= set(feats) and set(hzf_217) <= set(feats), "pool not subset of feats"
print(f"pools: all={len(feats)}, reps119={len(reps_119)}, hzf217={len(hzf_217)}")

def full_importance(Xs, fs, exp_id):
    en = Pipeline([("sc", StandardScaler()),
                   ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))]).fit(Xs, Z)
    imp_en = en.named_steps["m"].coef_
    imp_mdi = np.zeros((Z.shape[1], Xs.shape[1]))
    imp_perm = np.zeros_like(imp_mdi)
    for j in range(Z.shape[1]):
        gbm = GradientBoostingRegressor(n_estimators=100, max_depth=3,
                                        random_state=C.seed_of(exp_id, 60000 + j)).fit(Xs, Z[:, j])
        imp_mdi[j] = gbm.feature_importances_
        r = permutation_importance(gbm, Xs, Z[:, j], n_repeats=10,
                                   random_state=C.seed_of(exp_id, 70000 + j), n_jobs=1)
        imp_perm[j] = r.importances_mean
    return imp_en, imp_mdi, imp_perm

def topk(imp, fs, k=3):
    idx = np.argsort(-np.abs(imp))[:k]
    return tuple(fs[i] for i in idx)

def jac(imps, fs):
    s = [set(topk(imps[j], fs)) for j in range(imps.shape[0])]
    return s

def cross_j(A, B):
    return float(np.mean([len(a & b) / len(a | b) for a, b in zip(A, B)]))

rows = []
for tag, pool, exp_id in [("all231", feats, 3), ("reps119", reps_119, 2), ("hzf217", hzf_217, 3)]:
    idx = [feats.index(f) for f in pool]
    Xs = X[:, idx]
    ie, im, ip = full_importance(Xs, pool, exp_id)
    te, tm, tp = jac(ie, pool), jac(im, pool), jac(ip, pool)
    r = dict(pool=tag, n=len(pool),
             EN_MDI=round(cross_j(te, tm), 3), EN_PERM=round(cross_j(te, tp), 3),
             MDI_PERM=round(cross_j(tm, tp), 3))
    rows.append(r)
    print(r, f"{time.time()-T0:.0f}s")

df = pd.DataFrame(rows)
out = Path(r"C:\Users\21732\Desktop\论文辩论评委\第三届\仲裁\复算\r02_同池Jaccard.csv")
df.to_csv(out, index=False, encoding="utf-8-sig")
print("written:", out, f"total {time.time()-T0:.1f}s")
