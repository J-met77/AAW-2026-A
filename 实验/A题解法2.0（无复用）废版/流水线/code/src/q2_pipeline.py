# -*- coding: utf-8 -*-
"""解法2.0 问题2：共表达网络去共线 + 三法重要性 + 双层论证（规格 §四）。

公共纯函数（测试 seam，见 tests/test_q2.py）：
- borda_topk(scores, k)            三法 Borda 计分取 Top-k
- cluster_representatives(...)     簇代表（加权度→总度→字典序破平局）
- consensus_membership(freq, ...)  共簇频率矩阵 0.5 阈值化 → 终划分 Leiden

run_q2() 主链（python src/q2_pipeline.py）：
§4.1 复现证明（1.csv 原始值重算 Spearman vs 2.csv 26 565 格 / 6.csv 2 200 格）
→ §4.2 建图（2.csv 唯一图源、正边 ρ≥τ 主 0.4 敏感 {0.3,0.5}、负强对披露）
  + Leiden CPM 共识聚类（100 次、种子 1001–1100、n_iterations=10、
  CPM resolution=边权中位数；共识 ≥0.5 → 终划分种子 2026）
→ §4.3 簇代表压缩（加权度最大，平局→总度→字典序）
  + 三法重要性（ENet 系数 / GBM MDI / permutation n_repeats=10 全数据；
  SHAP 按预注册砍除，落盘披露）+ bootstrap 500×（ENet+MDI，joblib n_jobs=6
  并行 + pickle 检查点断点续跑）
→ Top-3=Borda、Jaccard 去共线前后两版、回簇展开
→ §4.4 论证层（OAV 三档 + origin 分类 + 6.csv 逐格参照）与 MDI 全局对照
→ §4.5 交付落盘（results\问题2_*，utf-8-sig）。
"""
from __future__ import annotations

import json
import pickle
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

TAU_MAIN = 0.4
TAU_SENS = [0.3, 0.5]
NEG_TAU = 0.4
N_RUNS = 100
SEED_RUNS = list(range(1001, 1101))
SEED_FINAL = 2026
CONSENSUS_THR = 0.5
N_BOOT = 500
BOOT_JOBS = 6
BOOT_REPORT_EVERY = 50
BOOT_EXP = 2  # 种子实验号：seed_of(2, i)
CHECKPOINT = common.RESULTS / "问题2_bootstrap检查点.pkl"

ENET_PARAMS = dict(alpha=0.5, l1_ratio=0.5, max_iter=5000)
GBM_PARAMS = dict(n_estimators=100, max_depth=3)

SHAP_DISCLOSURE = (
    "四法设计、三法实现：SHAP 依预注册砍序砍除（GBM SHAP 为第 4 法，"
    "本实现未纳入 Top-3 计分；8.xlsx GBM SHAP Values 表仅作外部存在性披露），"
    "方法间对照=ENet 系数/GBM MDI/permutation 三法。"
)

METHOD_KEYS = {"ENet": "ENet 系数", "MDI": "GBM MDI", "Perm": "permutation"}


# ---------------------------------------------------------------------------
# seam 纯函数
# ---------------------------------------------------------------------------
def borda_topk(scores: dict, k: int = 3) -> list:
    """三法 Borda 计分（规格 §4.3）。

    scores: {方法名: {特征名: 重要性分}}；每法按 |·| 降序排名（rank 从 1 起，
    同分按特征名字典序稳定破平局），赋 p+1−rank 分；三法平均后取前 k
    （平均同分继续按字典序）。
    """
    methods = list(scores.keys())
    feats = sorted(scores[methods[0]].keys())
    p = len(feats)
    if p == 0:
        return []
    total = {f: 0.0 for f in feats}
    for m in methods:
        order = sorted(feats, key=lambda f: (-abs(scores[m][f]), f))
        for rank, f in enumerate(order, start=1):
            total[f] += (p + 1 - rank)
    ranked = sorted(feats, key=lambda f: (-total[f] / len(methods), f))
    return ranked[: min(k, p)]


def consensus_membership(
    freq: np.ndarray,
    threshold: float = 0.5,
    *,
    resolution: float,
    seed: int = 2026,
    n_iterations: int = 10,
) -> np.ndarray:
    """共簇频率矩阵 0.5 阈值化 → 共识图（边权=频率）→ 终划分 Leiden（规格 §4.2）。

    CPM 目标；resolution 必传 = **原图（2.csv τ 图）边权中位数**（与 100 次
    重跑同口径；勿用 1.0——在 ρ≤1 边权上退化）。resolution < threshold 时
    终划分恰为共识图连通块（稳定核）。返回长度 n 的 membership 数组
    （整数社区标签，按社区最小节点序从 0 连续编号）。
    """
    import igraph as ig
    import leidenalg as la

    freq = np.asarray(freq, dtype=float)
    n = freq.shape[0]
    iu, ju = np.where(np.triu(freq, 1) >= threshold)
    if iu.size == 0:
        return np.arange(n, dtype=int)
    w = freq[iu, ju]
    g = ig.Graph(n=n, edges=list(zip(iu.tolist(), ju.tolist())), directed=False)
    g.es["weight"] = w.tolist()
    part = la.find_partition(
        g,
        la.CPMVertexPartition,
        weights="weight",
        resolution_parameter=float(resolution),
        n_iterations=n_iterations,
        seed=seed,
    )
    mem = np.asarray(part.membership, dtype=int)
    order: dict = {}
    for v in mem.argsort():
        order.setdefault(int(mem[v]), len(order))
    return np.array([order[int(m)] for m in mem], dtype=int)


def cluster_representatives(
    membership: np.ndarray,
    weighted_degree: dict,
    degree: dict,
    names: dict,
) -> list:
    """簇代表 = 簇内加权度中心性最大（平局→总度→字典序）（规格 §4.3）。

    membership: 长度 n 的社区标签；weighted_degree/degree/names: {节点号: 值}。
    返回代表节点号列表（按社区标签升序）。
    """
    membership = np.asarray(membership)
    reps = []
    for lab in sorted(set(membership.tolist())):
        members = [int(i) for i in np.where(membership == lab)[0]]
        best = sorted(
            members,
            key=lambda i: (-float(weighted_degree[i]), -int(degree[i]), str(names[i])),
        )[0]
        reps.append(best)
    return reps


# ---------------------------------------------------------------------------
# 数据装载与对齐
# ---------------------------------------------------------------------------
def aligned_matrices():
    """-> (d1, d4, Xn_a, Xc_a, Z, feats)：Xn/Xc/Z 行序一律对齐 4.csv beer 序。"""
    d1, d4 = common.load_raw()[:2]
    Xn, Xc = common.feature_space(d1)
    pos = {b: i for i, b in enumerate(d1["beer"].tolist())}
    missing = [b for b in d4["beer"] if b not in pos]
    if missing:
        raise RuntimeError(f"4.csv beer 在 1.csv 缺失：{missing[:5]}")
    row_idx = [pos[b] for b in d4["beer"].tolist()]
    Xn_a = Xn.iloc[row_idx].reset_index(drop=True)
    Xc_a = Xc.iloc[row_idx].reset_index(drop=True)
    dims = common.sensory_dims(d4)
    Z = d4[dims].reset_index(drop=True)
    feats = [c for c in d1.columns if c not in common.ID_COLS]
    return d1, d4, Xn_a, Xc_a, Z, feats


def load_name_map() -> dict:
    """命名映射-终版：2.csv 节点名 → 1.csv 列名。"""
    m = pd.read_csv(common.MAP_FINAL_CSV, encoding="utf-8-sig")
    return dict(zip(m["name_2csv"], m["col_1csv"]))


def load_bridge() -> tuple[dict, dict]:
    """桥接表（按"来源表"列取用，避免同名异义行混淆）：
    -> (b6: 6.csv 化行长名 → 1.csv 列名, b5: 5.csv 感官长名 → 4.csv 维代码)。"""
    b = pd.read_csv(common.BRIDGE_CSV, encoding="utf-8-sig")
    b6 = dict(zip(b[b["来源表"] == "6.csv"]["原始名称"], b[b["来源表"] == "6.csv"]["桥接目标代码"]))
    b5 = dict(zip(b[b["来源表"] == "5.csv"]["原始名称"], b[b["来源表"] == "5.csv"]["桥接目标代码"]))
    return b6, b5


def node_category(names: list, map2col: dict) -> dict:
    """节点三分标识（规格 §4.2）：化合物 / 理化参数 / Σ汇总列。"""
    dd = common.load_dict()
    cls = dd["量纲类别"].to_dict()
    out = {}
    for nm in names:
        col = map2col.get(nm)
        k = cls.get(col)
        if k == "理化log10":
            out[nm] = "理化参数"
        elif k == "派生汇总":
            out[nm] = "Σ汇总列"
        else:
            out[nm] = "化合物"
    return out


# ---------------------------------------------------------------------------
# §4.1 复现证明（原始值口径）
# ---------------------------------------------------------------------------
def reproduction_proof(d1: pd.DataFrame, d4: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """1.csv **原始值**重算 Spearman：vs 2.csv 上三角 26 565 格、vs 6.csv 2 200 格。

    口径：原始值（不做缺失插补——插补值会污染秩），pairwise-complete
    （含 NaN 列逐对剔除，与阶段1 验证器一致，复现至 1e-16 量级）。
    返回 (summary_dict, 对照长表 2 200 行)。
    """
    d2 = pd.read_csv(common.ATT / "2.csv", index_col=0)
    d6 = pd.read_csv(common.ATT / "6.csv", index_col=0)
    map2col = load_name_map()
    b6, b5 = load_bridge()

    # --- vs 2.csv（1.csv 行序内部一致，无需跨表对齐）---
    cols_2csv = [map2col[nm] for nm in d2.index]
    raw231 = d1[cols_2csv].astype(float)
    R = raw231.corr(method="spearman")
    M2 = d2.values.astype(float)
    dev2 = np.abs(R.values - M2)
    iu = np.triu_indices(d2.shape[0], 1)
    max_dev2 = float(dev2[iu].max())
    mean_dev2 = float(dev2[iu].mean())

    # --- vs 6.csv（按 beer 键对齐 1.csv 化学列与 4.csv 感官 z）---
    chem_cols = [b6[nm] for nm in d6.index]
    dim_cols = [b5[nm] for nm in d6.columns]
    pos = {b: i for i, b in enumerate(d1["beer"].tolist())}
    row_idx = [pos[b] for b in d4["beer"].tolist()]
    chem_al = d1[chem_cols].astype(float).iloc[row_idx].reset_index(drop=True)
    Z = d4[dim_cols].reset_index(drop=True)
    joint = pd.concat([chem_al, Z], axis=1)
    C = joint.corr(method="spearman")
    R6 = C.iloc[: len(chem_cols), len(chem_cols):].values
    dev6 = np.abs(R6 - d6.values.astype(float))
    max_dev6 = float(dev6.max())
    mean_dev6 = float(dev6.mean())

    thr = 6.7e-16
    summary = {
        "口径": "1.csv 原始值 pairwise-complete Spearman（不做缺失插补；NaN 列逐对剔除）",
        "n_cells_2csv": int(iu[0].size),
        "max_abs_dev_2csv": max_dev2,
        "mean_abs_dev_2csv": mean_dev2,
        "n_cells_6csv": int(dev6.size),
        "max_abs_dev_6csv": max_dev6,
        "mean_abs_dev_6csv": mean_dev6,
        "threshold": thr,
        "pass": bool(max_dev2 <= thr and max_dev6 <= thr),
    }
    long_rows = []
    for a, nm in enumerate(d6.index):
        for c, dim_long in enumerate(d6.columns):
            long_rows.append({
                "化合物_6csv": nm,
                "维度长名": dim_long,
                "维度代码": dim_cols[c],
                "rho_6csv": float(d6.values[a, c]),
                "rho_复算": float(R6[a, c]),
                "绝对偏差": float(dev6[a, c]),
            })
    return summary, pd.DataFrame(long_rows)


# ---------------------------------------------------------------------------
# §4.2 建图与共识聚类
# ---------------------------------------------------------------------------
def build_tau_graph(M: np.ndarray, tau: float):
    """正边 ρ≥τ；负强对 ρ≤−τ 披露不入图。-> (iu, ju, w, neg_df)。"""
    iu, ju = np.where(np.triu(M, 1) >= tau)
    w = M[iu, ju]
    ni, nj = np.where(np.triu(M, 1) <= -tau)
    neg = pd.DataFrame({
        "节点i": [None] * len(ni), "节点j": [None] * len(nj), "rho": M[ni, nj],
    })
    return iu, ju, w, ni, nj, neg


def consensus_co_freq(iu, ju, w, res, n, seeds) -> np.ndarray:
    """100 次 Leiden CPM（种子 1001–1100、n_iterations=10、resolution=边权中位数）
    → 共簇频率矩阵。"""
    import igraph as ig
    import leidenalg as la

    g = ig.Graph(n=n, edges=list(zip(iu.tolist(), ju.tolist())), directed=False)
    g.es["weight"] = w.tolist()
    P = np.zeros((n, n))
    for sd in seeds:
        part = la.find_partition(
            g, la.CPMVertexPartition, weights="weight",
            resolution_parameter=res, n_iterations=10, seed=sd,
        )
        lab = np.asarray(part.membership)
        P += (lab[:, None] == lab[None, :])
    P /= float(len(seeds))
    return P


def clustering_block(M: np.ndarray, node_names: list) -> dict:
    """主 τ=0.4 共识聚类 + τ∈{0.3,0.5} 敏感性。返回图/社区/代表全套中间量。"""
    out = {}
    for tau in [TAU_MAIN] + TAU_SENS:
        iu, ju, w, ni, nj, _ = build_tau_graph(M, tau)
        res = float(np.median(w))
        P = consensus_co_freq(iu, ju, w, res, M.shape[0], SEED_RUNS)
        mem = consensus_membership(
            P, CONSENSUS_THR, resolution=res, seed=SEED_FINAL, n_iterations=10,
        )
        # 代表量（在 τ=0.4 图上定义）
        wdeg = np.zeros(M.shape[0])
        deg = np.zeros(M.shape[0], dtype=int)
        np.add.at(wdeg, iu, w)
        np.add.at(wdeg, ju, w)
        np.add.at(deg, iu, 1)
        np.add.at(deg, ju, 1)
        out[tau] = {
            "iu": iu, "ju": ju, "w": w, "res": res, "P": P, "membership": mem,
            "n_edges": int(iu.size), "wdeg": wdeg, "deg": deg,
            "n_communities": int(mem.max()) + 1,
            "neg_pairs": (ni, nj, M[ni, nj]),
        }
    main = out[TAU_MAIN]
    names = {i: node_names[i] for i in range(M.shape[0])}
    reps = cluster_representatives(
        main["membership"],
        {i: float(main["wdeg"][i]) for i in range(M.shape[0])},
        {i: int(main["deg"][i]) for i in range(M.shape[0])},
        names,
    )
    main["reps"] = reps
    main["names"] = names
    return out


# ---------------------------------------------------------------------------
# §4.3 三法重要性
# ---------------------------------------------------------------------------
def enet_importance(X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """MultiTaskElasticNet（Q1 层 0 同族，标准化后拟合）|coef| 矩阵 p×50。"""
    from sklearn.linear_model import MultiTaskElasticNet
    from sklearn.preprocessing import StandardScaler

    Xs = StandardScaler().fit_transform(X)
    model = MultiTaskElasticNet(**ENET_PARAMS)
    model.fit(Xs, Y)
    return np.abs(model.coef_.T)  # (p, 50)


def _gbm(seed: int):
    from sklearn.ensemble import GradientBoostingRegressor

    return GradientBoostingRegressor(random_state=seed, **GBM_PARAMS)


def gbm_mdi_importance(X: np.ndarray, Y: np.ndarray, seed_base: int) -> np.ndarray:
    """逐维 GBM（MDI）feature_importances_ 矩阵 p×50。"""
    out = np.zeros((X.shape[1], Y.shape[1]))
    for k in range(Y.shape[1]):
        m = _gbm(seed_base + k)
        m.fit(X, Y[:, k])
        out[:, k] = m.feature_importances_
    return out


def perm_importance_matrix(X: np.ndarray, Y: np.ndarray, seed_base: int, n_repeats: int = 10) -> np.ndarray:
    """逐维 permutation importance（n_repeats=10，全数据版——对拟合样本评估，
    无留出集，内禀限制披露）。返回 p×50（importances_mean）。"""
    from sklearn.inspection import permutation_importance

    out = np.zeros((X.shape[1], Y.shape[1]))
    for k in range(Y.shape[1]):
        m = _gbm(seed_base + k)
        m.fit(X, Y[:, k])
        r = permutation_importance(
            m, X, Y[:, k], n_repeats=n_repeats, random_state=seed_base + 1000 + k,
        )
        out[:, k] = r.importances_mean
    return out


def top3_by_columns(imp: np.ndarray, feats: list, k: int = 3) -> dict:
    """逐维 |·| 降序 Top-k 特征名（同分按列序稳定）。"""
    order = np.argsort(-np.abs(imp), axis=0, kind="stable")
    return {j: [feats[order[t, j]] for t in range(min(k, len(feats)))] for j in range(imp.shape[1])}


def _bootstrap_iter(idx: np.ndarray, X: np.ndarray, Y: np.ndarray, feats: list, seed: int) -> dict:
    """单次 bootstrap：行重采样 → ENet|coef| + 逐维 GBM MDI → 逐维 Top-3。"""
    from sklearn.preprocessing import StandardScaler

    Xb, Yb = X[idx], Y[idx]
    Xbs = StandardScaler().fit_transform(Xb)
    from sklearn.linear_model import MultiTaskElasticNet

    en = MultiTaskElasticNet(**ENET_PARAMS).fit(Xbs, Yb)
    en_imp = np.abs(en.coef_.T)
    mdi_imp = np.zeros_like(en_imp)
    for k in range(Y.shape[1]):
        m = _gbm(seed + k)
        m.fit(Xb, Yb[:, k])
        mdi_imp[:, k] = m.feature_importances_
    return {
        "enet": top3_by_columns(en_imp, feats),
        "mdi": top3_by_columns(mdi_imp, feats),
    }


def run_bootstrap(X: np.ndarray, Y: np.ndarray, feats: list) -> list:
    """bootstrap 500×（ENet+MDI），joblib n_jobs=6 并行 + pickle 检查点续跑，
    每 50 次打印进度并落盘检查点。返回长度 500 的结果列表。"""
    from joblib import Parallel, delayed

    n = X.shape[0]
    master = np.random.default_rng(common.seed_of(BOOT_EXP, 0))
    idxs = [np.asarray(master.integers(0, n, n)) for _ in range(N_BOOT)]

    results: list = []
    start = 0
    if CHECKPOINT.exists():
        with open(CHECKPOINT, "rb") as fh:
            ck = pickle.load(fh)
        results = ck["results"]
        start = ck["next"]
        print(f"[bootstrap] 检查点续跑：已完成 {start}/{N_BOOT}", flush=True)

    if start >= N_BOOT:
        print("[bootstrap] 500/500 已完成（检查点齐全），跳过", flush=True)
        return results

    for blk_start in range(start, N_BOOT, BOOT_JOBS):
        blk = range(blk_start, min(blk_start + BOOT_JOBS, N_BOOT))
        part = Parallel(n_jobs=BOOT_JOBS)(
            delayed(_bootstrap_iter)(idxs[i], X, Y, feats, common.seed_of(BOOT_EXP, i))
            for i in blk
        )
        results.extend(part)
        done = len(results)
        if done % BOOT_REPORT_EVERY < BOOT_JOBS or done == N_BOOT:
            with open(CHECKPOINT, "wb") as fh:
                pickle.dump({"next": done, "results": results}, fh)
            print(f"[bootstrap] {done}/{N_BOOT}（检查点已落盘）", flush=True)
    return results


def bootstrap_frequencies(results: list, reps: list, dims: list) -> tuple[dict, dict]:
    """入选频率：freq[dim][方法][特征] = ∈Top-3 频率（ENet/MDI）。
    另返回 full-data Top-1 的入选频率（Top-1 稳定性）。"""
    cnt: dict = {}
    for r in results:
        for meth in ("enet", "mdi"):
            for j, dim in enumerate(dims):
                for f in r[meth][j]:
                    cnt.setdefault(dim, {}).setdefault(meth, {}).setdefault(f, 0)
                    cnt[dim][meth][f] += 1
    n = len(results)
    freq = {d: {m: {f: c / n for f, c in cnt[d][m].items()} for m in cnt[d]} for d in cnt}
    return freq, n


# ---------------------------------------------------------------------------
# §4.4 论证层
# ---------------------------------------------------------------------------
_ORIGIN_FIVE = {"Hops", "Yeast", "Spices", "Malt", "Wild flora"}


def _norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


def load_origin_table() -> dict:
    """zenodo Table S1 origin 分类 → {norm(化合物): (五分类主类, 原始字符串)}。

    五分类=Hops/Yeast/Spices/Malt/Wild flora + Others；
    Wild flora 吸收 Bacteria/Wood（野生菌群/木桶菌群），Spicy 归入 Spices；
    Aging/Additive/Internal standard solution/空 → Others；主类取首个列出项。
    """
    s1 = pd.read_excel(common.ZEN / "supplemental.xlsx", sheet_name="Supplementary Table S1")
    s1.columns = [str(c).replace("\xa0", " ").strip() for c in s1.columns]

    def map_part(p: str) -> str:
        p = p.strip()
        if p in ("Hops", "Yeast", "Malt"):
            return p
        if p in ("Spices", "Spicy"):
            return "Spices"
        if p in ("Bacteria", "Wood"):
            return "Wild flora"
        return "Others"

    out = {}
    for _, r in s1.iterrows():
        raw = str(r.get("Origin", "")).replace("\xa0", " ").strip()
        parts = [p for p in raw.split(",") if p.strip()]
        main = map_part(parts[0]) if parts else "Others"
        key = _norm_key(r["Compound"])
        out[key] = (main, raw if raw else "(S1 空白)")
    return out


def argumentation_rows(
    dims: list, expand_df: pd.DataFrame, Xn_a: pd.DataFrame, Xc_a: pd.DataFrame,
    Z: pd.DataFrame, rho6: pd.DataFrame,
) -> pd.DataFrame:
    """逐维 Top-3（展开成员）论证：OAV 三档 + origin 五分类 + 6.csv 逐格参照。"""
    thr_table = common.load_thresholds()
    lit, _ref = common.load_lit_thresholds()
    origin = load_origin_table()
    colpos = {c: j for j, c in enumerate(Xn_a.columns)}
    rows = []
    for _, r in expand_df.iterrows():
        member = r["展开成员"]
        key = _norm_key(member)
        omain, oraw = origin.get(key, ("Others", "(非 S1 化合物条目：理化/汇总/异名)"))
        oav, label = common.oav_series(Xc_a, member, thr_table, lit)
        # 6.csv 逐格参照（44 化合物格内直接取用；格外以同数据自算 Spearman 补，非独立验证）
        rho, src = np.nan, "同数据自算"
        if member in rho6.index and r["维度"] in rho6.columns:
            rho = float(rho6.loc[member, r["维度"]])
            src = "6.csv"
        rows.append({
            "维度": r["维度"],
            "rank": r["rank"],
            "展开成员": member,
            "origin_主类": omain,
            "origin_原始": oraw,
            "oav_档位": label,
            "oav_中位": float(np.nanmedian(oav)) if np.isfinite(oav).any() else np.nan,
            "rho_参照": rho,
            "参照来源": src,
        })
    return pd.DataFrame(rows)


def load_external_mdi() -> pd.DataFrame:
    """8.xlsx GBM importance MDI（列 0=特征名经归一匹配 1.csv 列，Unnamed: 0=重要性）。"""
    gi = pd.read_excel(common.ATT / "8.xlsx", sheet_name="GBM importance MDI")
    names = gi[0].astype(str).map(_norm_key)
    vals = pd.to_numeric(gi["Unnamed: 0"], errors="coerce")
    return pd.DataFrame({"key": names, "importance": vals})


# ---------------------------------------------------------------------------
# 主链
# ---------------------------------------------------------------------------
def run_q2() -> dict:
    print("=== Q2 主链启动 ===", flush=True)
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    common.FIGDATA.mkdir(parents=True, exist_ok=True)

    d1, d4, Xn_a, Xc_a, Z, feats = aligned_matrices()
    dims = list(Z.columns)
    node_names = list(pd.read_csv(common.ATT / "2.csv", index_col=0).index)

    # §4.1 复现证明（原始值口径，不经 feature_space 插补）
    print("[1/7] 复现证明（vs 2.csv / 6.csv）...", flush=True)
    repro, repro_long = reproduction_proof(d1, d4)
    print(
        f"    2csv: n={repro['n_cells_2csv']} max_dev={repro['max_abs_dev_2csv']:.3e} | "
        f"6csv: n={repro['n_cells_6csv']} max_dev={repro['max_abs_dev_6csv']:.3e} | "
        f"pass={repro['pass']}",
        flush=True,
    )

    # §4.2 建图 + 共识聚类（主 τ + 敏感性）
    print("[2/7] 建图与共识聚类（τ=0.4 主 + 0.3/0.5 敏感，各 100 次 Leiden）...", flush=True)
    d2 = pd.read_csv(common.ATT / "2.csv", index_col=0)
    M = d2.values.astype(float)
    clusters = clustering_block(M, node_names)
    main = clusters[TAU_MAIN]
    mem = main["membership"]
    reps_idx = main["reps"]
    reps = [node_names[i] for i in reps_idx]          # 2.csv 节点名（网络语义）
    rep_set = set(reps)
    n_comm = main["n_communities"]
    print(
        f"    τ 敏感性社区数: " + ", ".join(
            f"{t}:{clusters[t]['n_communities']}" for t in sorted(clusters)
        ) + f"；代表集={len(reps)}（压缩 {1 - len(reps) / M.shape[0]:.1%}）",
        flush=True,
    )

    # 节点类别 + 社区归属表（节点名与 1.csv 列名经命名映射 1:1 关联）
    map2col = load_name_map()
    cat = node_category(node_names, map2col)
    col_of_node = {nm: map2col[nm] for nm in node_names}
    node_of_col = {map2col[nm]: nm for nm in node_names}
    node_tbl = pd.DataFrame({
        "节点": node_names,
        "列名": [map2col[n] for n in node_names],
        "类别": [cat[n] for n in node_names],
        "加权度": [float(main["wdeg"][i]) for i in range(len(node_names))],
        "总度": [int(main["deg"][i]) for i in range(len(node_names))],
        "社区": [int(mem[i]) for i in range(len(node_names))],
        "是否代表": [n in rep_set for n in node_names],
    })
    reps_cols = [map2col[nm] for nm in reps]          # 1.csv 列名（特征语义，全产物统一标识）

    # §4.3 三法重要性（全 231 = 去共线前；代表集 = 去共线后）
    print("[3/7] 三法重要性（ENet/GBM MDI/permutation，全 231 + 代表集）...", flush=True)
    X_full = Xn_a[feats].to_numpy(dtype=float)
    X_rep = Xn_a[reps_cols].to_numpy(dtype=float)
    Y = Z.to_numpy(dtype=float)
    seed_imp = common.seed_of(2, 900)
    imp_full = {
        "ENet": enet_importance(X_full, Y),
        "MDI": gbm_mdi_importance(X_full, Y, seed_imp),
        "Perm": perm_importance_matrix(X_full, Y, seed_imp, n_repeats=10),
    }
    imp_rep = {
        "ENet": enet_importance(X_rep, Y),
        "MDI": gbm_mdi_importance(X_rep, Y, seed_imp),
        "Perm": perm_importance_matrix(X_rep, Y, seed_imp, n_repeats=10),
    }

    # Jaccard（去共线前后；逐维方法对 Top-3 集合的 Jaccard 均值）
    jac = {"去共线前": {}, "去共线后": {}}
    jac_dim_rows = []
    for ver, imp, pool in (("去共线前", imp_full, feats), ("去共线后", imp_rep, reps_cols)):
        top3s = {m: top3_by_columns(imp[m], pool) for m in imp}
        for pair in (("ENet", "MDI"), ("ENet", "Perm"), ("MDI", "Perm")):
            per_dim = []
            for j in range(len(dims)):
                a = set(top3s[pair[0]][j])
                b = set(top3s[pair[1]][j])
                jac_v = len(a & b) / len(a | b) if a | b else np.nan
                per_dim.append(jac_v)
                jac_dim_rows.append({"维度": dims[j], "version": ver, "pair": f"{pair[0]}~{pair[1]}", "jaccard": jac_v})
            jac[ver][f"{pair[0]}~{pair[1]}"] = float(np.nanmean(per_dim))
        jac[ver]["mean"] = float(np.nanmean(list(jac[ver].values())))

    # Borda Top-3（代表集，三法）
    print("[4/7] Top-3 Borda + bootstrap 入选频率...", flush=True)
    top3_rep: dict = {}
    for j, dim in enumerate(dims):
        scores = {m: {f: float(imp_rep[m][i, j]) for i, f in enumerate(reps_cols)} for m in imp_rep}
        top3_rep[dim] = borda_topk(scores, k=3)

    boot_results = run_bootstrap(X_rep, Y, reps_cols)
    freq, n_boot = bootstrap_frequencies(boot_results, reps, dims)

    # 稳定性表（长格式）+ Top-1 频率
    stab_rows = []
    top1_freq = {"ENet": [], "MDI": []}
    for j, dim in enumerate(dims):
        for meth, key in (("ENet", "enet"), ("MDI", "mdi")):
            full_order = np.argsort(-np.abs(imp_rep[meth][:, j]), kind="stable")
            top1 = reps_cols[full_order[0]]
            f_top1 = freq.get(dim, {}).get(key, {}).get(top1, 0.0)
            f_top3 = float(np.mean([freq.get(dim, {}).get(key, {}).get(f, 0.0) for f in top3_rep[dim]]))
            top1_freq[meth].append(f_top1)
            stab_rows.append({
                "维度": dim, "方法": METHOD_KEYS[meth], "top1_特征": top1,
                "top1_入选频率": f_top1, "top3_平均入选频率": f_top3,
            })

    top3_rows = []
    for dim in dims:
        f_col = []
        for f in top3_rep[dim]:
            fe = freq.get(dim, {}).get("enet", {}).get(f, 0.0)
            fm = freq.get(dim, {}).get("mdi", {}).get(f, 0.0)
            f_col.append((fe + fm) / 2.0)
        top3_rows.append({
            "维度": dim, "top1": top3_rep[dim][0], "top2": top3_rep[dim][1],
            "top3": top3_rep[dim][2],
            "top1_频率": f_col[0], "top2_频率": f_col[1], "top3_频率": f_col[2],
        })

    # 回簇展开：代表 → 簇内与该维度秩相关最高的机制成员（6.csv 优先，格内 44 化合物；
    # 其余同数据自算，非独立验证并披露）
    print("[5/7] 回簇展开 + 论证层...", flush=True)
    d6 = pd.read_csv(common.ATT / "6.csv", index_col=0)
    b6, b5 = load_bridge()
    rho6 = pd.DataFrame(index=[b6[nm] for nm in d6.index], columns=[b5[nm] for nm in d6.columns],
                        data=d6.values)
    expand_rows = []
    for dim in dims:
        j = dims.index(dim)
        z = Z[dim].to_numpy(dtype=float)
        for rank, rep_col in enumerate(top3_rep[dim], start=1):
            node_i = node_names.index(node_of_col[rep_col])
            cluster_id = int(mem[node_i])
            members = [i for i in range(len(node_names)) if int(mem[i]) == cluster_id]
            best_f, best_r, best_src = None, -np.inf, ""
            for i in members:
                col = map2col.get(node_names[i])
                if col in rho6.index and dim in rho6.columns:
                    r_val = float(rho6.loc[col, dim])
                    src = "6.csv"
                else:
                    r_val = float(pd.Series(Xn_a[col].to_numpy()).corr(pd.Series(z), method="spearman")) if col else -np.inf
                    src = "自算"
                if r_val > best_r:
                    best_r, best_f, best_src = r_val, col, src
            expand_rows.append({
                "维度": dim, "rank": rank, "代表": rep_col, "簇": cluster_id,
                "展开成员": best_f, "展开秩相关": best_r, "秩相关来源": best_src,
                "是否等于代表": best_f == rep_col,
            })
    expand_df = pd.DataFrame(expand_rows)

    # 论证层
    arg_df = argumentation_rows(dims, expand_df, Xn_a, Xc_a, Z, rho6)

    # MDI 全局对照（官方 GBM 仅全局对照；目标不同质声明）
    ext = load_external_mdi()
    ext_map = dict(zip(ext["key"], ext["importance"]))
    ext_vec = np.array([ext_map.get(_norm_key(f), np.nan) for f in feats])
    from scipy.stats import spearmanr

    glob = {}
    for meth in ("ENet", "MDI"):
        ours = np.abs(imp_full[meth]).mean(axis=1) if meth == "ENet" else imp_full[meth].mean(axis=1)
        ok = np.isfinite(ext_vec)
        rho_g = float(spearmanr(ours[ok], ext_vec[ok]).statistic)
        top20_ours = set(np.array(feats)[np.argsort(-ours, kind="stable")[:20]])
        top20_ext = set(np.array(feats)[ok][np.argsort(-ext_vec[ok], kind="stable")[:20]])
        glob[meth] = {
            "top20_重叠": len(top20_ours & top20_ext),
            "秩相关": rho_g,
        }

    # §4.5 交付落盘
    print("[6/7] 交付落盘...", flush=True)
    neg_i, neg_j, neg_v = main["neg_pairs"]
    neg_df = pd.DataFrame({"节点i": [node_names[i] for i in neg_i],
                           "节点j": [node_names[j] for j in neg_j],
                           "rho": neg_v}).sort_values("rho")
    jac_tbl = pd.DataFrame([
        {"version": ver, "EN_MD": jac[ver]["ENet~MDI"], "EN_PI": jac[ver]["ENet~Perm"],
         "MD_PI": jac[ver]["MDI~Perm"], "mean": jac[ver]["mean"]}
        for ver in ("去共线前", "去共线后")
    ])

    summary = {
        "tau_main": TAU_MAIN,
        "tau_sensitivity": [TAU_SENS[0], TAU_MAIN, TAU_SENS[1]],
        "n_communities_by_tau": {str(t): clusters[t]["n_communities"] for t in sorted(clusters)},
        "n_nodes": int(M.shape[0]),
        "n_edges_main": int(main["n_edges"]),
        "negative_strong_pairs": int(len(neg_i)),
        "cpm_resolution_median_edge_weight": float(main["res"]),
        "n_runs": N_RUNS,
        "consensus_threshold": CONSENSUS_THR,
        "final_seed": SEED_FINAL,
        "n_communities": int(n_comm),
        "n_representatives": len(reps),
        "compression_pct": float(round((1 - len(reps) / M.shape[0]) * 100, 1)),
        "jaccard_pre": jac["去共线前"],
        "jaccard_post": jac["去共线后"],
        "top1_freq_enet_mean": float(np.mean(top1_freq["ENet"])),
        "top1_freq_mdi_mean": float(np.mean(top1_freq["MDI"])),
        "bootstrap": {"n": n_boot, "methods": ["ENet", "GBM_MDI"], "n_jobs": BOOT_JOBS,
                      "checkpoint": str(CHECKPOINT)},
        "reproduction": repro,
        "mdi_global_vs_official": {
            **{f"{m}_top20_重叠": glob[m]["top20_重叠"] for m in glob},
            **{f"{m}_秩相关": glob[m]["秩相关"] for m in glob},
            "声明": "官方 GBM=外部总体偏好评分模型，目标不在附件、与逐感官维目标不同质，仅作全局排名对照，严禁逐维度冒用",
        },
        "shap": SHAP_DISCLOSURE,
        "方法参数": {"ENet": ENET_PARAMS, "GBM": GBM_PARAMS,
                     "permutation": "n_repeats=10 全数据版（对拟合样本评估，无留出集，内禀限制）",
                     "种子": f"重要性 seed_of(2,900)；bootstrap seed_of(2,i)；聚类 1001–1100/终划分 {SEED_FINAL}"},
    }

    repro_long.to_csv(common.RESULTS / "问题2_6csv复算对照.csv", index=False, encoding="utf-8-sig")
    with open(common.RESULTS / "问题2_复现证明_原始值口径.json", "w", encoding="utf-8-sig") as fh:
        json.dump(repro, fh, ensure_ascii=False, indent=2)
    neg_df.to_csv(common.RESULTS / "问题2_负强对披露.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(top3_rows).to_csv(common.RESULTS / "问题2_Top3清单.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(stab_rows).to_csv(common.RESULTS / "问题2_稳定性表.csv", index=False, encoding="utf-8-sig")
    jac_tbl.to_csv(common.RESULTS / "问题2_方法间Jaccard.csv", index=False, encoding="utf-8-sig")
    expand_df.to_csv(common.RESULTS / "问题2_Top3回簇展开.csv", index=False, encoding="utf-8-sig")
    arg_df.to_csv(common.RESULTS / "问题2_论证层_维度Top3与origin.csv", index=False, encoding="utf-8-sig")
    node_tbl.to_csv(common.FIGDATA / "F2_网络节点.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame({
        "源": [node_names[i] for i in main["iu"]],
        "目标": [node_names[j] for j in main["ju"]],
        "权重": main["w"],
    }).to_csv(common.FIGDATA / "F2_网络边.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(jac_dim_rows).to_csv(common.FIGDATA / "F3_Jaccard.csv", index=False, encoding="utf-8-sig")
    freq_rows = []
    for dim in dims:
        for meth, key in (("ENet", "enet"), ("MDI", "mdi")):
            for f in top3_rep[dim]:
                freq_rows.append({"维度": dim, "方法": METHOD_KEYS[meth], "成员": f,
                                  "频率": freq.get(dim, {}).get(key, {}).get(f, 0.0)})
    pd.DataFrame(freq_rows).to_csv(common.FIGDATA / "F3_稳定性频率.csv", index=False, encoding="utf-8-sig")
    with open(common.RESULTS / "问题2_汇总.json", "w", encoding="utf-8-sig") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    print("[7/7] 锚点自检：", flush=True)
    print(f"    复现偏差 2csv={repro['max_abs_dev_2csv']:.3e}（≤6.7e-16）6csv={repro['max_abs_dev_6csv']:.3e}", flush=True)
    print(f"    社区数={n_comm}（预期 46；τ 扫描 {summary['n_communities_by_tau']}，预期 35/46/34）", flush=True)
    print(f"    代表集={len(reps)}（预期 119，邻域 100–140）", flush=True)
    print(f"    Jaccard 去共线前 EN~MDI={jac['去共线前']['ENet~MDI']:.3f}（≈0.172）"
          f"→ 后={jac['去共线后']['ENet~MDI']:.3f}（≈0.238）", flush=True)
    print(f"    Top-1 频率均值 ENet={summary['top1_freq_enet_mean']:.3f}（≈0.45）"
          f"MDI={summary['top1_freq_mdi_mean']:.3f}（≈0.39）", flush=True)
    print(f"    MDI 全局对照：top20 重叠 ENet={glob['ENet']['top20_重叠']}/GBM={glob['MDI']['top20_重叠']}，"
          f"秩相关 ENet={glob['ENet']['秩相关']:.3f}/GBM={glob['MDI']['秩相关']:.3f}（≈0.434）", flush=True)
    print("=== Q2 完成 ===", flush=True)
    return summary


if __name__ == "__main__":
    run_q2()
