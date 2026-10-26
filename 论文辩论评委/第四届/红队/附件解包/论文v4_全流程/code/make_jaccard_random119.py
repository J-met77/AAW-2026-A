# -*- coding: utf-8 -*-
"""make_jaccard_random119.py —— 217 池随机 119 列子集 EN~MDI Top-3 Jaccard 对照（正式版）

== 217 纯化合物池（本方口径派生） ==
231 特征剔除 14 个非单分子节点 = 4 派生汇总列（esters_sum / aroma_hops_sum /
acids_sum / sulfur_sum）+ 4 混合池指标（GFS / unfermentables / betaglucan.mg.L. /
protein.g.L.）+ 6 物化测量（kcalperc / color.EBC. / bitterness / pH / CO2.PSI. /
iron）→ 217（231−4−4−6）。
派生依据（权威来源）：工作/code/src/q2_subgraph_sens.py 的 NON_MOL 剔除逻辑
（其 main 内 `mol = [c for c in feats if c not in NON_MOL]; assert len(mol)==217`）；
落盘佐证：工作/results/问题2_化合物子图敏感性_汇总.json（nodes=217）与
问题2_化合物子图敏感性.csv（该脚本产物）。最终名单冻结为下方 POOL217 常量，
运行时以同逻辑重派生并断言与常量逐元素相等（防漂移）。

== 计算规格（复刻 q2_pipeline.full_data_importance） ==
ENet = Pipeline(StandardScaler, MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5,
       max_iter=5000)).fit(X_pool, Z)        # Z = 4.csv 50 感官列
MDI  = 逐维 GradientBoostingRegressor(n_estimators=100, max_depth=3,
       random_state=seed_of(3, 60000+j))     # = 63042+j
Top-3 = |coef_|（ENet）/ feature_importances_（MDI）各自前 3（np.argsort(-|imp|)[:3]）；
Jaccard = 50 维 |交|/|并| 均值。
子集抽取：rng.choice(sorted(pool), size=119, replace=False)（不做任何共线聚类/代表选择）。

== 种子（R2 种子纪律） ==
- 正式模式（默认）：rng = np.random.default_rng(seed_of(17)) = 17042，5 个随机 119 列
  子集 + full217 全池基线。种子表补行：实验号 17 = Jaccard 随机子集（42+1000×17）。
- --portcheck（实现自证校验，**不写盘**）：rng = np.random.default_rng(20261025)
  = 预研自证种子（本脚本早期开发期固定）。本方 POOL217 + 该种子跑 5 子集，与
  预研存档件 J_随机子集对照.csv（jaccard_pool_control.py 产，同池同种同规格）的
  rand119_0..4 对账（文件存在则硬断言逐值一致：跨脚本确定性交叉验证）。
  正式产出永不使用该种子。

== 正式断言（任一不过 → 不写盘、退出码非 0，停工上报） ==
B1 5 子集值均 ∈ [0.10, 0.35]；
B2 |mean(5) − 0.238| ≤ 0.06（0.238 = 去共线 119 代表池 EN~MDI，出处
   工作/results/问题2_方法间Jaccard.csv「去共线后」行 EN~MDI 列）；
B3 幂等：完整计算连跑两遍逐值一致（ENet/GBM random_state 固定 → 确定性）；
B4 full217 与 Day-1 件锚点一致（J_随机子集对照.csv 的 full217 行；文件缺失则跳过）。

== 落盘 ==
工作/results/figures_data/J_random119对照.csv
列：subset, jaccard, kind, note
行：subset_0..subset_4（正式种子 seed_of(17)=17042 随机子集）／full217（本脚本
同规格实测全池基线）／decorrelated119（=0.238 带入，note 注明出处=问题2_方法间
Jaccard.csv 去共线后 EN~MDI）／mean_of_5（5 子集均值）。

== 与预研存档件的关系 ==
论文v4_全流程/code/jaccard_pool_control.py → J_随机子集对照.csv 为预研临时件
（自证种子 20261025 + 本方池）；本脚本为正式种子 17042 版正式件
J_random119对照.csv，论文引用一律以本正式件为准。
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[2]          # -> A题解法2.0
sys.path.insert(0, str(R / "工作" / "code" / "src"))
import common as C                                # noqa: E402
from sklearn.ensemble import GradientBoostingRegressor    # noqa: E402
from sklearn.linear_model import MultiTaskElasticNet      # noqa: E402
from sklearn.pipeline import Pipeline                     # noqa: E402
from sklearn.preprocessing import StandardScaler          # noqa: E402

SEED_FORMAL = C.seed_of(17)                          # 17042（正式；种子表实验号 17）
SEED_PORT = 20261025                                 # 预研自证种子（仅 --portcheck）
ANCHOR_DECORR = 0.238                                # 去共线 119 代表池（带入，出处见 B2）
OUT_CSV = C.FIGDATA + r"\J_random119对照.csv"
DAY1_CSV = C.FIGDATA + r"\J_随机子集对照.csv"        # jaccard_pool_control.py 产（预研存档）

# 14 个非单分子节点（= q2_subgraph_sens.NON_MOL，派生依据见 docstring）
NON_MOL = ['esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum',
           'GFS', 'unfermentables', 'betaglucan.mg.L.', 'protein.g.L.',
           'kcalperc', 'color.EBC.', 'bitterness', 'pH', 'CO2.PSI.', 'iron']

# 冻结的 217 纯化合物名单（2026-10-25 自 工作/code/src/q2_subgraph_sens.py 口径派生：
# 231 特征剔除 NON_MOL 14 列；佐证 问题2_化合物子图敏感性_汇总.json nodes=217）
POOL217 = ['CS2', 'DES', 'DMS', 'E.caryophyllene', 'E.cinnamaldehyde',
           'E.methyl.isoeugenol', 'E.nerolidol', 'E.ocimenone', 'H2S', 'MeSH',
           'SO2.mg.L.', 'X.E..2.nonenal', 'X.E..alpha.ionone',
           'X.E..beta.damascenone', 'X.E..beta.farnesene', 'X.E..beta.ionone',
           'X.E..beta.ocimene', 'X.E..dihydro.apofarnesal',
           'X.E..ortho.methoxy.cinnamaldehyde', 'X.E.E..2.4.decadienal',
           'X.Z..beta.farnesene', 'X.Z..dihydro.apofarnesal',
           'X1.10.di.epi.cubenol', 'X1.2.dihydro.8.hydroxy..2E..linalool',
           'X1.alpha.terpineol', 'X1.octen.3.ol', 'X1.propanol',
           'X13.epi.manool.oxide', 'X14.hydroxy.9.epi..E..caryophyllene',
           'X14.hydroxy.alpha.humulene', 'X2.3.butanedione',
           'X2.3.dihydro.farnesol', 'X2.6.dimethyl.pyrazine', 'X2.acetylfuran',
           'X2.acetylpyrrole', 'X2.butyloctanoate', 'X2.ethyl.1.hexanol',
           'X2.ethyl.3.methylpyrazine', 'X2.ethylhexylsalicylate',
           'X2.furanmethanol', 'X2.methyl.1.butanol', 'X2.methyl.benzofuran',
           'X2.methylbutyl.octanoate', 'X2.methyltetrahydrofuran.3.one',
           'X2.pentyl.furan', 'X2.phenyl.ethyl.butyrate', 'X2.undecanol',
           'X2.undecanone', 'X2E.6E.methyl.farnesoate', 'X2E.6Z.farnesal',
           'X2Z.6E.farnesal', 'X2Z.6E.farnesol', 'X2Z.6Z.farnesol',
           'X3.furanmethanol', 'X3.methyl.2.butenal', 'X3.methyl.2.hexanol',
           'X3.methylbutanal', 'X3.methylthio.propanol', 'X3Z.hexenol',
           'X4.8.alpha.epoxy.caryophyllane', 'X4.ethyl.guaiacol',
           'X4.ethyl.phenol', 'X4.methoxysalicylaldehyde',
           'X4.methyl.1.pentanol', 'X4VG', 'X5.methylfurfural',
           'X6.methyl.5.hepten.2.one', 'X9.epi..E..caryophyllene',
           'Z.Z.geranyl.linalool', 'Z.nerolidol', 'acetaldehyde',
           'acetic_acid.g.L.', 'alloaromadendrene.epoxide', 'alpha.calacorene',
           'alpha.eudesmol', 'alpha.humulene', 'alpha.muurolol',
           'alpha.phellandrene', 'alpha.terpinyl.isobutanoate', 'ambroxide',
           'ammonia.mg.L.', 'amyl.acetate', 'benzaldehyde', 'benzyl.alcohol',
           'benzyl.benzoate', 'beta.cyclohomocitral', 'beta.humulene',
           'beta.phellandrene', 'butyl.acetate', 'butylated.hydroxytoluene',
           'cadalene', 'camphor', 'car.3.en.2.one',
           'caryophylla.4.12..8.13..dien.5.alpha.ol', 'caryophyllene.acetate',
           'caryophyllene.alcohol', 'caryophyllene.oxide', 'cis.beta.terpineol',
           'cis.dihydro.beta.terpineol', 'cis.linalool.oxide', 'citronellol',
           'cumin.aldehyde', 'dehydroxy.cis.linalool.oxide',
           'delta.terpinyl.acetate', 'diethyl.succinate',
           'dihydroisocaryophyllene.epoxide', 'dimethoxy..E..citral',
           'dodecanal', 'ethanol..v.v.', 'ethyl..9..decenoate',
           'ethyl..E..cinnamate', 'ethyl..E..linalool', 'ethyl.5.methylhexanoate',
           'ethyl.benzoate', 'ethyl.butyrate', 'ethyl.furoate',
           'ethyl.hex..2E..enoate', 'ethyl.hex..3E..enoate',
           'ethyl.hexadecanoate', 'ethyl.hydrocinnamate', 'ethyl.isobutyrate',
           'ethyl.lactate', 'ethyl.nicotinate', 'ethyl.octadecanoate',
           'ethyl.pentadecanoate', 'ethyl.pentanoate', 'ethyl.phenylacetate',
           'ethyl.tetradecanoate', 'ethyl.tiglate', 'ethyl_2.methyl_butyrate',
           'ethyl_acetate', 'ethyl_decanoate', 'ethyl_hexanoate',
           'ethyl_isovalerate', 'ethyl_octanoate', 'ethyl_propionate',
           'eucalyptol', 'eugenol', 'foeniculin', 'furfural', 'gamma.eudesmol',
           'gamma.nonalactone', 'geosmin', 'geraniol', 'germacrene.D',
           'glycerol', 'heptyl.acetate', 'hexyl.acetate', 'humulene.epoxide.II',
           'hydroxy.methyl.furfural', 'isoamyl.lactate', 'isoamyl_alcohol',
           'isoborneol', 'isobutanol', 'isobutyl.hexanoate', 'isobutyl_acetate',
           'isomaltol', 'isopentyl.butanoate', 'isopentyl.formate',
           'isopentyl.hexanoate', 'isopentyl_acetate',
           'isopropyl.hexadecanoate', 'isopropyl.laurate',
           'isopropyl.tetradecanoate', 'lactic_acid.mg.L.', 'limonene',
           'linalool', 'linalool.isovalerate', 'manool', 'manool.oxide',
           'meta.cymenene', 'methyl.geranate', 'methyl.hexadecanoate',
           'methyl.para.anisate', 'methylpyrazine', 'n.decanol', 'n.dodecanol',
           'n.heptanol', 'n.hexanol', 'n.nonanal', 'n.nonanol', 'n.octanol',
           'n.pentanol', 'n.tetradecanol', 'neo.allo.ocimene', 'nerol',
           'nerol.oxide', 'neryl.formate', 'neryl.isobutanoate',
           'neryl.isovalerate', 'neryl.propanoate', 'nonan.2.ol',
           'octyl_acetate', 'ortho.cresol', 'pentyl.octanoate',
           'perillyl.acetate', 'phenethyl_acetate', 'phenethyl_alcohol',
           'phenylacetaldehyde', 'prenyl.isobutyrate', 'propyl.acetate',
           'propylene.glycol', 'selin.11.en.4.alpha.ol', 'spathulenol',
           'styrene', 'tau.cadinol', 'tau.muurolol', 'terpinen.4.ol',
           'terpinen.4.ol.acetate', 'terpinolene',
           'trans.dihydro.alpha.terpinyl.acetate',
           'trans.dihydro.beta.terpineol', 'valencene', 'vanillin',
           'vinyl.caprylate', 'x.methyl.1.octanol', 'y.methyl.1.octanol']
assert len(POOL217) == 217 and POOL217 == sorted(POOL217)


def topk(imp, fs, k=3):
    idx = np.argsort(-np.abs(imp))[:k]
    return tuple(fs[i] for i in idx)


def en_mdi_jac(X, Z, feats, pool):
    """EN~MDI Top-3 Jaccard（50 维均值）——规格复刻 full_data_importance。"""
    idx = [feats.index(f) for f in pool]
    Xs = X[:, idx]
    en = Pipeline([("sc", StandardScaler()),
                   ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))]).fit(Xs, Z)
    te = [set(topk(r, pool)) for r in en.named_steps["m"].coef_]
    tm = []
    for j in range(Z.shape[1]):
        gbm = GradientBoostingRegressor(
            n_estimators=100, max_depth=3,
            random_state=C.seed_of(3, 60000 + j)).fit(Xs, Z[:, j])
        tm.append(set(topk(gbm.feature_importances_, pool)))
    return float(np.mean([len(a & b) / len(a | b) for a, b in zip(te, tm)]))


def load_context():
    import warnings
    try:
        from pandas.errors import PerformanceWarning
        warnings.filterwarnings("ignore", category=PerformanceWarning)
    except Exception:
        pass
    d1, d4, *_ = C.load_raw()
    Xn, _ = C.feature_space(d1)
    feats = list(Xn.columns)
    Z = d4[C.sensory_dims(d4)].values
    derived = sorted(c for c in feats if c not in NON_MOL)
    assert derived == POOL217, "POOL217 常量与运行时派生池不一致（口径漂移，停工上报）"
    return Xn.values, Z, feats


def five_subsets(X, Z, feats, pool, seed):
    """rng.choice(sorted(pool), 119, replace=False) × 5 → round3 值表。"""
    rng = np.random.default_rng(seed)
    vals = []
    for s in range(5):
        sub = rng.choice(sorted(pool), size=119, replace=False).tolist()
        v = en_mdi_jac(X, Z, feats, sub)
        vals.append(round(v, 3))
    return vals


def portcheck():
    """实现自证校验（预研自证种子 20261025；不写盘）。

    本方 POOL217 + 自证种子跑 5 子集，与预研存档件 J_随机子集对照.csv 对账
    （存在则硬断言逐值一致：跨脚本确定性交叉验证）。
    """
    t0 = time.time()
    X, Z, feats = load_context()
    print(f"[pool] 本方 POOL217 冻结名单与运行时派生一致（217 列）；"
          f"种子：正式 seed_of(17)={SEED_FORMAL}，自证={SEED_PORT}（预研期固定）")

    print("[portcheck] 本方 POOL217 + 自证种子 → 5 子集（跨脚本交叉验证）...")
    vals_ours = five_subsets(X, Z, feats, POOL217, SEED_PORT)
    print(f"  本方池自证种子值 {vals_ours}")
    if Path(DAY1_CSV).exists():
        d1 = pd.read_csv(DAY1_CSV, encoding="utf-8-sig").set_index("row")
        day1_vals = [float(d1.loc[f"rand119_{s}", "jaccard"]) for s in range(5)]
        if vals_ours == day1_vals:
            print(f"  [PASS] 与预研存档件 J_随机子集对照.csv rand119_0..4 {day1_vals} 逐值一致"
                  "（跨脚本确定性交叉验证）")
        else:
            print(f"[!! portcheck 未过] 与预研存档件 {day1_vals} 不一致（同池同种同规格应逐值相等，停工上报）")
            return 1
    else:
        print("  （预研存档件不存在，跳过对账）")
    print(f"[portcheck PASS]；未写盘（{time.time()-t0:.0f}s）")
    return 0


def formal():
    """正式模式：seed_of(17)=17042，5 子集 + full217；断言 B1–B4 → 写盘。"""
    t0 = time.time()
    X, Z, feats = load_context()

    def compute():
        vals = five_subsets(X, Z, feats, POOL217, SEED_FORMAL)
        full217 = round(en_mdi_jac(X, Z, feats, POOL217), 3)
        return vals, full217

    print(f"[formal] 正式种子 seed_of(17)={SEED_FORMAL}；第一遍计算（5 子集 + full217）...")
    vals1, full1 = compute()
    print(f"  5 子集={vals1}  full217={full1}（{time.time()-t0:.0f}s）")
    print("[formal] 第二遍计算（幂等 B3）...")
    vals2, full2 = compute()
    if (vals1, full1) != (vals2, full2):
        print(f"[!! B3 未过] 两遍不一致: {vals1, full1} vs {vals2, full2}（确定性破坏，停工上报）")
        return 1
    print(f"  [PASS] B3 幂等（两遍逐值一致，{time.time()-t0:.0f}s）")

    bad = []
    for v in vals1:                                   # B1
        if not (0.10 <= v <= 0.35):
            bad.append(f"B1: 子集值 {v} 出 [0.10,0.35]")
    mean5 = round(float(np.mean(vals1)), 3)           # B2
    if abs(mean5 - ANCHOR_DECORR) > 0.06:
        bad.append(f"B2: |mean−{ANCHOR_DECORR}|={abs(mean5 - ANCHOR_DECORR):.3f} > 0.06")
    if Path(DAY1_CSV).exists():                      # B4（锚点=Day-1 件 full217）
        d1 = pd.read_csv(DAY1_CSV, encoding="utf-8-sig").set_index("row")
        day1_full = float(d1.loc["full217", "jaccard"])
        if full1 != day1_full:
            bad.append(f"B4: full217={full1} != Day-1 锚点 {day1_full}")
    if bad:
        print("[!!] " + "; ".join(bad) + "（断言未过：不写盘，停工上报）")
        return 1
    print(f"  [PASS] B1 子集∈[0.10,0.35]；B2 mean={mean5}（|mean−0.238|="
          f"{abs(mean5-ANCHOR_DECORR):.3f}≤0.06）"
          + (f"；B4 full217={full1}=Day-1 锚点" if Path(DAY1_CSV).exists() else ""))

    rows = [dict(subset=f"subset_{s}", jaccard=v, kind="random119",
                 note=f"217池随机119列子集（rng=default_rng(seed_of(17)={SEED_FORMAL}),"
                      " EN~MDI Top-3 Jaccard 50维均值") for s, v in enumerate(vals1)]
    rows.append(dict(subset="full217", jaccard=full1, kind="anchor_computed",
                     note="217 全池同规格实测基线（本脚本）"))
    rows.append(dict(subset="decorrelated119", jaccard=ANCHOR_DECORR, kind="anchor_from_file",
                     note="0.238 出处=工作/results/问题2_方法间Jaccard.csv 去共线后 EN~MDI"))
    rows.append(dict(subset="mean_of_5", jaccard=mean5, kind="mean_of_5",
                     note="subset_0..4 均值（正式种子）"))
    df = pd.DataFrame(rows)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    back = pd.read_csv(OUT_CSV, encoding="utf-8-sig")
    assert back.astype(str).equals(df.astype(str)), "写盘往返不一致"
    print(f"[written] {OUT_CSV}（{time.time()-t0:.0f}s）")
    print(df.to_string(index=False))
    print(f"[summary] random119 5 值={vals1} mean={mean5} | full217={full1} | "
          f"decorrelated119={ANCHOR_DECORR}（出处=问题2_方法间Jaccard.csv）")
    print(f"[summary] 池容量收缩贡献（mean−full217）≈ {mean5-full1:+.3f}；"
          f"去共线特异增量（0.238−mean）≈ {ANCHOR_DECORR-mean5:+.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(portcheck() if "--portcheck" in sys.argv else formal())
