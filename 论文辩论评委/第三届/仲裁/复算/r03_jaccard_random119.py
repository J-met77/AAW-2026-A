# -*- coding: utf-8 -*-
"""#10 复算补：217 池随机 119 列子集的 EN~MDI Jaccard（纯池容量效应对照）。

动机：争议#10——B 的 0.172→0.238（+38%）归因于"去共线"还是池容量收缩的机械效应。
从 hzf 217 单分子池随机抽 119 列（不做任何共线聚类/代表选择），按 B 规格
（全数据 ENet + GBM MDI，种子复刻 q2_pipeline.full_data_importance）计算逐维 Top-3
Jaccard 对 50 维平均；5 个随机子集。若随机子集已达 ~0.21–0.25，则 +38% 主要为池容量
机械效应而非去共线特异贡献。
（本脚本为仲裁执行记录；实际运行以同规格内联命令完成，输出见 r03_output.txt。）
"""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd

PKG = Path(r"C:\Users\21732\Desktop\论文辩论评委\第三届\红队（论文是复用版）\交付包")
HZF = Path(r"C:\Users\21732\Desktop\论文辩论评委\第三届\蓝队（hzf作品）\赛道A-啤酒")
sys.path.insert(0, str(PKG / "code" / "src"))
import common as C
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import MultiTaskElasticNet

Xn, _ = C.feature_space()
X = Xn.values
feats = list(Xn.columns)
d4 = pd.read_csv(C.ATT + r"\4.csv")
Z = d4[C.sensory_dims(d4)].values
fm = pd.read_csv(HZF / "output" / "research_v2" / "q2" / "feature_mapping.csv")
hzf217 = fm[fm.feature_type == "individual_compound"].feature.tolist()


def topk(imp, fs, k=3):
    idx = np.argsort(-np.abs(imp))[:k]
    return tuple(fs[i] for i in idx)


def en_mdi_jac(pool):
    idx = [feats.index(f) for f in pool]
    Xs = X[:, idx]
    en = Pipeline([("sc", StandardScaler()),
                   ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))]).fit(Xs, Z)
    te = [set(topk(r, pool)) for r in en.named_steps["m"].coef_]
    tm = []
    for j in range(Z.shape[1]):
        gbm = GradientBoostingRegressor(n_estimators=100, max_depth=3,
                                        random_state=C.seed_of(3, 60000 + j)).fit(Xs, Z[:, j])
        tm.append(set(topk(gbm.feature_importances_, pool)))
    return float(np.mean([len(a & b) / len(a | b) for a, b in zip(te, tm)]))


if __name__ == "__main__":
    rng = np.random.default_rng(20261025)
    vals = []
    for s in range(5):
        sub = rng.choice(sorted(hzf217), size=119, replace=False).tolist()
        v = en_mdi_jac(sub)
        vals.append(round(v, 3))
        print("random119 subset", s, "EN~MDI Jaccard:", round(v, 3), flush=True)
    print("random119 mean:", round(float(np.mean(vals)), 3),
          "vs decorrelated119=0.238 vs full217=0.174")
