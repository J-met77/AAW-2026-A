# -*- coding: utf-8 -*-
"""复算#10（同池Jaccard重算）。

动机：A报去共线后 ENet–GBM Jaccard=0.308（代表池47）vs B报0.238（代表池119），
     同为231全池时双方分别为0.158/0.172。为分离"方法规格"与"候选池大小"两因素，
     在同一数据、同一方法规格下分别于两个代表池重算 ENet–GBM Top-3 Jaccard：
       ①A规格×A池47（对账落盘0.308）  ②A规格×B池119
       ③B规格×B池119（对账落盘0.238）  ④B规格×A池47
     池随各自交付包的 F2_网络节点.csv 代表标记；X随池所属方（A池配A的X_norm、
     B池配B的Xn——两空间口径几乎一致，见报告备注）。
     方法规格逐字取自双方 q2_pipeline：A=GBR(500,lr0.05,depth3,rs=21042)；
     B=GBR(100,depth3,lr默认0.1,rs=62042+j)；ENet双方同配置
     Pipeline(StandardScaler→MultiTaskElasticNet(0.5,0.5,5000))。

运行：python r04_jaccard_samepool.py   （输出 r04_output.txt）
"""
import os, sys, time
import importlib.util

T0 = time.time()
ATT = r"C:\Users\21732\Desktop\论文辩论评委\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
A_RES = r"C:\Users\21732\Desktop\论文辩论评委\第二届\蓝队专用\交付包\results"
B_RES = r"C:\Users\21732\Desktop\论文辩论评委\第二届\红队专用\交付包\results"
BDER = r"C:\Users\21732\Desktop\论文辩论评委\第二届\红队专用\交付包\data_derived"
SB = r"C:\Users\21732\Desktop\论文辩论评委\第二届\仲裁\复算\sbA"
os.environ["MATHORCUP_SB_ROOT"] = SB
sys.path.insert(0, r"C:\Users\21732\Desktop\论文辩论评委\第二届\蓝队专用\交付包\code\src")

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import MultiTaskElasticNet
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

import common as CA
CA.RESULTS = A_RES
d1A, d4, *_ = CA.load_raw()
XnA, _ = CA.feature_space(d1A)

spec = importlib.util.spec_from_file_location(
    "b_common2", r"C:\Users\21732\Desktop\论文辩论评委\第二届\红队专用\交付包\code\src\common.py")
CB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CB)
CB.ATT, CB.DERIVED, CB.RESULTS = ATT, BDER, B_RES
XnB, _ = CB.feature_space()

Z = d4[CA.sensory_dims(d4)]                      # 250×50（双方同源4.csv）
poolA = pd.read_csv(A_RES + r"\figures_data\F2_网络节点.csv", encoding="utf-8-sig")
poolB = pd.read_csv(B_RES + r"\figures_data\F2_网络节点.csv", encoding="utf-8-sig")
A47 = sorted(poolA.loc[poolA["is_representative"], "node"].tolist())
B119 = sorted(poolB.loc[poolB["is_rep"], "node"].tolist())
print(f"[r04] A代表池 {len(A47)} 列；B代表池 {len(B119)} 列")

def jac_EN_GB(X, z, gbm_spec):
    feats = list(X.columns)
    enet = Pipeline([("scaler", StandardScaler()),
                     ("model", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))]).fit(X, z)
    coefs = np.abs(enet.named_steps["model"].coef_)
    vals = []
    for j, dim in enumerate(z.columns):
        gbm = GradientBoostingRegressor(
            n_estimators=gbm_spec["n"], learning_rate=gbm_spec["lr"],
            max_depth=3, random_state=gbm_spec["rs"](j)).fit(X, z[dim])
        ta = set(sorted(feats, key=lambda f: (-coefs[j][feats.index(f)], f))[:3])   # A平局规则
        gi = gbm.feature_importances_
        tb = set(np.array(feats)[np.argsort(-np.abs(gi), kind="stable")[:3]])       # B规则
        vals.append(len(ta & tb) / len(ta | tb))
    return float(np.mean(vals))

A_SPEC = dict(n=500, lr=0.05, rs=lambda j: 21042)                 # seed_of(21,0)
B_SPEC = dict(n=100, lr=0.1, rs=lambda j: 62042 + j)              # seed_of(2,60000+j)

XA47 = XnA[A47]
XB119 = XnB[B119]
res = {}
res["①A规格×A池47"] = jac_EN_GB(XA47, Z, A_SPEC)
res["②A规格×B池119"] = jac_EN_GB(XB119, Z, A_SPEC)
res["③B规格×B池119"] = jac_EN_GB(XB119, Z, B_SPEC)
res["④B规格×A池47"] = jac_EN_GB(XA47, Z, B_SPEC)
print("\n[#10] ENet–GBM Top-3 Jaccard（50维平均）：")
for k, v in res.items():
    print(f"  {k}: {v:.4f}")
print("\n  对账：A落盘去共线后ENet_GBM=0.308；B落盘去共线后EN~MDI=0.238")
print(f"[r04] 用时 {time.time()-T0:.1f}s")
