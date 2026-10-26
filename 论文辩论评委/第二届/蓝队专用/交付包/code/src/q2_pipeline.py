# -*- coding: utf-8 -*-
"""q2_pipeline.py · 问题 2 主管线（MOD-05；票据 T14–T18）。

复现证明（Spearman 口径实锤）→ 2.csv 建图（正边+负强对披露）→ Leiden CPM 共识聚类
（Z01 参数包+防退化断言）→ 簇代表压缩 → 三法重要性（119 代表列）→ Borda Top-3+回簇展开
→ bootstrap 500 检查点续跑 → 稳定性双口径+Jaccard 两版 → 论证层 → 九件交付+pkl。

依赖：common（B1 包，唯一公共依赖；本模块一律经 common 读附件/派生档）。
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

# --- common 依赖（契约 §2；B1 落位前 seed_of 以契约字面 fallback，D7 报告登记） ---
try:  # pragma: no cover - 分支取决于 B1 是否在位
    from common import seed_of
except ImportError:  # 契约 §2 逐字：seed_of(exp_id,sub)=42+1000*exp_id+sub
    def seed_of(exp_id: int, sub: int = 0) -> int:
        return 42 + 1000 * exp_id + sub

# 复现证明偏差容差（规格 §4.1：≤6.7e-16，允许 ≤1e-15 浮点容差）
REPL_TOL = 1e-15


def replication_proof(d1, z, d2map=None, d6=None) -> dict:
    """1.csv 原始值重算 Spearman vs 2.csv 上三角、vs 6.csv 逐格，偏差聚合。

    参数均为已对齐到 1.csv 列名/4.csv 维码的矩阵：
    - d1：特征值 DataFrame（行=样本，1.csv 原始值口径）；
    - z：4.csv 感官 z 值 DataFrame（列=4.csv 维码；6.csv 侧复算输入）；
    - d2map：对称 ρ 矩阵 DataFrame（index/columns=d1 特征列名，上三角逐格比对）；
    - d6：化合物×感官维 ρ 矩阵 DataFrame（index=d1 列名子集，columns=4.csv 维码）。
    返回 {vs2csv:{n_cells,max_dev}, vs6csv:{n_cells,max_dev}}（JSON 口径键由
    replication_proof_json_payload 统一补齐；缺侧 max_dev=None）。
    """
    out = {"vs2csv": {"n_cells": 0, "max_dev": None},
           "vs6csv": {"n_cells": 0, "max_dev": None}}
    if d2map is not None:
        cols = list(d2map.columns)
        n_cells = 0
        max_dev = 0.0
        mat = d2map.to_numpy(dtype=float)
        for i in range(len(cols)):
            xi = d1[cols[i]].to_numpy(dtype=float)
            for j in range(i + 1, len(cols)):
                xj = d1[cols[j]].to_numpy(dtype=float)
                rho_ij = spearmanr(xi, xj).statistic
                dev = abs(rho_ij - mat[i, j])
                if dev > max_dev:
                    max_dev = dev
                n_cells += 1
        out["vs2csv"] = {"n_cells": n_cells, "max_dev": float(max_dev)}
    if d6 is not None:
        comps = list(d6.index)
        dims = list(d6.columns)
        n_cells = 0
        max_dev = 0.0
        for c in comps:
            xc = d1[c].to_numpy(dtype=float)
            for d in dims:
                stored = d6.loc[c, d]
                if pd.isna(stored):
                    continue
                rho_cd = spearmanr(xc, z[d].to_numpy(dtype=float)).statistic
                dev = abs(rho_cd - float(stored))
                if dev > max_dev:
                    max_dev = dev
                n_cells += 1
        out["vs6csv"] = {"n_cells": n_cells, "max_dev": float(max_dev)}
    return out


def replication_proof_json_payload(vs2: dict, vs6: dict) -> dict:
    """问题2_复现证明_原始值口径.json 的键逐字载荷（MOD-05 §四 schema）。"""
    return {"vs2csv": vs2, "vs6csv": vs6, "口径": "Spearman 秩相关"}


def dump_json(payload: dict, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def run(smoke: bool = False) -> None:
    """问题 2 全链条（复现证明→建图→共识→代表→三法→Borda→bootstrap→论证层→九件+pkl）。

    smoke=True：Leiden 5 种子（1001–1005）、bootstrap B=20、τ 扫描 5 种子。
    依赖 common（B1 包）：本函数启动即 import，缺失时报错退出（fixture 态测试不受影响）。
    """
    try:
        import common
    except ImportError as exc:  # pragma: no cover - B1 未落位时触发
        raise RuntimeError(
            "[C包依赖] common.py（B1 包）未落位：q2_pipeline.run() 需要 "
            "common.load_raw/load_dict/feature_space/sensory_dims。"
            "请先落位 B1（票据 T01/T02）。") from exc

    d1, d4, _d5, d6, _d7 = common.load_raw()
    dd = common.load_dict()
    X_norm, _X_conc = common.feature_space(d1, dd)
    z = d4[common.sensory_dims(d4)]
    mapping = pd.read_csv(Path(common.DERIVED) / "命名映射-终版.csv", encoding="utf-8-sig")
    n2c = dict(zip(mapping["name_2csv"], mapping["col_1csv"]))
    bridge = pd.read_csv(Path(common.DERIVED) / "感官标签桥接表.csv", encoding="utf-8-sig")
    b6 = dict(zip(bridge[bridge["来源表"] == "6.csv"]["原始名称"],
                  bridge[bridge["来源表"] == "6.csv"]["桥接目标代码"]))  # 化合物行→1.csv 列
    b5 = dict(zip(bridge[bridge["来源表"] == "5.csv"]["原始名称"],
                  bridge[bridge["来源表"] == "5.csv"]["桥接目标代码"]))  # 感官长名→4.csv 维
    # ---- 复现证明（原始值口径）----
    rho2 = pd.read_csv(Path(common.ATT) / "2.csv", encoding="utf-8-sig", index_col=0)
    rho2 = rho2.rename(index=n2c, columns=n2c)
    rho2 = rho2.loc[X_norm.columns, X_norm.columns]  # 与 X_norm 列序对齐（划分/展开一致）
    d6m = pd.read_csv(Path(common.ATT) / "6.csv", encoding="utf-8-sig", index_col=0)
    d6m = d6m.rename(index=b6, columns=b5)
    proof = replication_proof(d1, z, d2map=rho2, d6=d6m)
    if max(proof["vs2csv"]["max_dev"], proof["vs6csv"]["max_dev"]) > REPL_TOL:
        raise RuntimeError("[停机上报·MOD-05 §七] 复现证明偏差 >1e-15（规格 §4.1 口径）")
    payload = replication_proof_json_payload(proof["vs2csv"], proof["vs6csv"])
    print(f"[proof] vs2csv {proof['vs2csv']} vs6csv {proof['vs6csv']}")
    # ---- 建图与共识（Z01）----
    dd_map = dict(zip(dd["列名"], dd["量纲类别"]))
    node_types = {c: ("理化" if dd_map.get(c) == "理化log10"
                      else "Σ汇总列" if dd_map.get(c) == "派生汇总" else "化合物")
                  for c in rho2.index}
    g = build_graph(rho2, tau=0.4, node_types=node_types)
    neg = negative_pairs(rho2, tau=0.4)
    print(f"[graph] 节点 {g.vcount()} 正边 {g.ecount()} 负强对披露 {len(neg)}")
    n_runs = 5 if smoke else 100
    part = leiden_consensus(g, n_runs=n_runs)
    reps = cluster_representatives(g, part)
    n_comm = part["n_communities"]
    print(f"[consensus] 社区数 {n_comm} 代表数 {len(reps)}（邻域参考 30–50 / 100–140，"
          f"出邻域如实报不作失败）")
    # ---- 三法重要性（119 代表列）+ 前版（231 列，仅 Jaccard 与披露）----
    rep_cols = sorted(reps.values())
    X_rep = X_norm[rep_cols]
    print(f"[importance] 前版 231 列 …")
    imp_pre = importance(X_norm, z)
    print(f"[importance] 去共线后 {len(rep_cols)} 代表列 …")
    imp_post = importance(X_rep, z)
    top3_wide = borda_top3(imp_post)
    top3_long = top3_to_long(top3_wide)
    top3_exp = expand_to_cluster(top3_long, part, X_norm, z)
    # ---- bootstrap 500 检查点续跑 ----
    B = 20 if smoke else 500
    ckpt = Path(common.RESULTS) / "问题2_bootstrap检查点.pkl"
    boot = bootstrap500(X_rep, z, B=B, resume=True, ckpt_path=ckpt,
                        checkpoint_every=100, progress_every=200, n_jobs=-1,
                        full_imp=imp_post)  # D9#10：复用 run() 已算全量重要性
    # ---- τ 敏感性（同 Z01 参数包）----
    tau_scan = tau_sensitivity(rho2, node_types, n_runs=n_runs)
    print(f"[tau_scan] {tau_scan}")
    # ---- 论证层素材 ----
    origin_df = pd.read_csv(Path(common.DERIVED) / "中间档" / "origin映射_S1到1csv.csv",
                            encoding="utf-8-sig")
    origin_map = {r["compound_1csv"]: r["origin_main"]
                  for _, r in origin_df.iterrows()
                  if isinstance(r["compound_1csv"], str)
                  and not r["compound_1csv"].startswith("#")
                  and str(r.get("桥接路径")) != "L0_汇总行"
                  and r["origin_main"] != "（汇总行）"
                  and r["compound_1csv"] in set(rho2.index)}  # 227 化合物口径（R20；剔除 4 内标）
    official_thr = pd.read_csv(Path(common.DERIVED) / "中间档" / "官方阈值表_8xlsx.csv",
                               encoding="utf-8-sig")
    lit = pd.read_csv(Path(common.DERIVED) / "文献阈值表.csv", encoding="utf-8-sig")
    lit_names = {c.split(" (")[0] for c in lit["compound"].astype(str)}
    off_names = set(official_thr["field_name_R"])
    tier_map = {}
    for c in rho2.index:
        if node_types[c] != "化合物":
            tier_map[c] = "—"
        elif c in off_names:
            tier_map[c] = "官方"
        elif c in lit_names:
            tier_map[c] = "文献"
        else:
            tier_map[c] = "A.U."
    six_ref = {(c, d): float(d6m.loc[c, d]) for c in d6m.index
               for d in d6m.columns if not pd.isna(d6m.loc[c, d])}
    six_table = sixcsv_table(d1, z, d6m)
    # 官方 GBM 全局对照（8.xlsx GBM importance MDI；common 无该表 API，路径经 ATT）
    gbm_sheet = pd.read_excel(Path(common.ATT) / "8.xlsx", sheet_name="GBM importance MDI")
    official_mdi = pd.Series(gbm_sheet.iloc[:, 0].to_numpy(dtype=float),
                             index=gbm_sheet.iloc[:, 1].astype(str))
    our_global = pd.concat([imp_pre["gbm"][dim] for dim in z.columns],
                           axis=1).mean(axis=1)
    gbm_global = gbm_global_comparison(our_global, official_mdi)
    ctx = {
        "proof": payload, "rho": rho2, "tau": 0.4, "node_types": node_types,
        "partition": part, "reps": reps, "n_communities": n_comm,
        "top3_post": top3_wide, "top3_expanded": top3_exp,
        "imp_post": imp_post, "imp_pre": imp_pre, "boot": boot,
        "origin_map": origin_map, "tier_map": tier_map, "six_ref": six_ref,
        "six_table": six_table, "neg_pairs": neg,
        "tau_scan": tau_scan, "gbm_global": gbm_global,
        "boot_checkpoint": boot.get("checkpoint_state"),
    }
    produce_outputs(ctx, common.RESULTS)
    print(f"[q2] 完成：{len(top3_wide)} 维 Top-3、bootstrap B={B}、九件+pkl+F2/F3 落盘")


# ===================== T15 · 建图与 Leiden CPM 共识（Z01） =====================

def build_graph(rho: pd.DataFrame, tau: float = 0.4, node_types: dict | None = None):
    """2.csv 唯一图源：正边 ρ≥tau（原始 ρ 权重）入图；节点三分标识（化合物/理化/Σ汇总列）。

    rho：对称 ρ 矩阵 DataFrame（index=columns=节点名）；node_types：{节点: 类型}，
    None 时全部记"化合物"（真实链路由 run() 以量纲字典传入）。
    负强对 ρ≤−tau 不入图，由 negative_pairs 单独披露（R16：与主 τ 对称）。
    全部节点（含 τ 阈下无边孤立节点）均入图（真实 2.csv τ=0.4 含 15 孤立节点）。
    """
    import igraph as ig

    names = list(rho.index)
    mat = rho.to_numpy(dtype=float)
    edges, weights = [], []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if mat[i, j] >= tau:
                edges.append((i, j))
                weights.append(float(mat[i, j]))
    g = ig.Graph(n=len(names), directed=False)
    g.vs["name"] = names
    g.add_edges(edges)
    g.es["weight"] = weights
    types = node_types or {}
    g.vs["node_type"] = [types.get(n, "化合物") for n in names]
    return g


def negative_pairs(rho: pd.DataFrame, tau: float = 0.4) -> pd.DataFrame:
    """负强对披露（ρ≤−tau，与主 τ 对称；披露不入图，参考真实档 91 条）。"""
    names = list(rho.index)
    mat = rho.to_numpy(dtype=float)
    rows = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if mat[i, j] <= -tau:
                rows.append({"node_a": names[i], "node_b": names[j],
                             "rho": float(mat[i, j])})
    return pd.DataFrame(rows, columns=["node_a", "node_b", "rho"])


def leiden_consensus(g, n_runs: int = 100, min_communities: int = 10,
                     max_communities: int = 100, max_singleton_ratio: float = 0.5,
                     verbose_every: int = 20) -> dict:
    """Leiden CPM 共识聚类（Z01 参数包逐字）。

    - 100 次重跑种子 1001–1100 字面直传（R16 预注册特例：不套 seed_of，特此注释声明）；
    - 单次 partition_type=CPM、resolution=0.05、n_iterations=-1、weights=原始 ρ；
    - 共识图=共簇频率矩阵 ≥0.5 阈值化取二值边；终划分 Leiden 同参数 seed=1001（二值边无权重）；
    - 防退化断言（预注册）：终划分社区数∈[min,max] 且 singleton 占比<max_singleton_ratio，
      违反即抛 RuntimeError 停机上报（条款 Z01）。界默认 [10,100]/50% 为真实 231 节点图
      预注册标定；玩具图测试可放宽（D7 报告登记）。
    - 不加"共识边数不增"类校验（D6-P3：共识边数天然可增，实测 2349>1569 属正常）。
    """
    import igraph as ig
    import leidenalg

    weights = g.es["weight"] if "weight" in g.es.attributes() else None
    n = g.vcount()
    freq = np.zeros((n, n), dtype=float)
    for r in range(n_runs):
        seed = 1001 + r  # 字面 1001–1100（R16 预注册特例，不套 seed_of）
        part = leidenalg.find_partition(
            g, leidenalg.CPMVertexPartition, weights=weights,
            n_iterations=-1, seed=seed, resolution_parameter=0.05,
        )
        mem = np.asarray(part.membership)
        onehot = np.zeros((n, len(part)))
        onehot[np.arange(n), mem] = 1.0
        freq += onehot @ onehot.T
        if verbose_every and (r + 1) % verbose_every == 0:
            print(f"[leiden] 重跑 {r + 1}/{n_runs} 种子={seed} 社区数={len(part)}")
    freq /= n_runs

    cons_edges = [(i, j) for i in range(n) for j in range(i + 1, n)
                  if freq[i, j] >= 0.5]
    g_cons = ig.Graph(n=n)
    g_cons.vs["name"] = g.vs["name"] if "name" in g.vs.attributes() else [str(i) for i in range(n)]
    g_cons.add_edges(cons_edges)  # 二值边（无权重）
    final = leidenalg.find_partition(
        g_cons, leidenalg.CPMVertexPartition, n_iterations=-1, seed=1001,
        resolution_parameter=0.05,
    )
    membership = list(final.membership)
    n_comm = int(len(final))
    counts = np.bincount(membership, minlength=n_comm)
    singleton_ratio = float((counts == 1).sum() / n) if n else 0.0
    if not (min_communities <= n_comm <= max_communities):
        raise RuntimeError(
            f"[停机上报·Z01] 终划分社区数 {n_comm} 出预注册邻域 "
            f"[{min_communities},{max_communities}]")
    if singleton_ratio >= max_singleton_ratio:
        raise RuntimeError(
            f"[停机上报·Z01] singleton 占比 {singleton_ratio:.2%} ≥ "
            f"{max_singleton_ratio:.0%}，共识划分退化")
    return {"membership": membership, "n_communities": n_comm,
            "consensus_edges": len(cons_edges), "singleton_ratio": singleton_ratio}


def cluster_representatives(g, partition: dict) -> dict:
    """簇代表=簇内加权度中心性最大（簇内边权和口径）；平局→总度→列名字典序。"""
    from collections import defaultdict

    membership = partition["membership"]
    names = g.vs["name"] if "name" in g.vs.attributes() else [str(i) for i in range(g.vcount())]
    clusters = defaultdict(list)
    for idx, c in enumerate(membership):
        clusters[c].append(idx)
    wdeg = defaultdict(float)  # 簇内加权度（|ρ| 边权和；正权图=权和）
    for e in g.es:
        s, t = e.source, e.target
        if membership[s] == membership[t]:
            w = abs(e["weight"]) if "weight" in g.es.attributes() else 1.0
            wdeg[s] += w
            wdeg[t] += w
    reps = {}
    for c, members in clusters.items():
        best = min(
            members,
            key=lambda i: (-wdeg[i], -g.degree(i), names[i]),
        )
        reps[c] = names[best]
    return reps


# ===================== T16 · 三法重要性与 Borda（R17/R18/R19） =====================

def _fit_importances(X: pd.DataFrame, z: pd.DataFrame, n_jobs: int | None = 1) -> dict:
    """共享三法 fitter（D9#11 消重：importance 与 bootstrap 副本同源调用）。

    ENet=Pipeline(StandardScaler→MultiTaskElasticNet(0.5,0.5,5000)) 一次多任务拟合
    逐维|系数|；GBM=逐维 GBR(500,0.05,3) seed_of(21,0)；perm=基于该 GBM、r2、10 次
    seed_of(21,1)。GBM/perm 种子与执行序无关→n_jobs 并行确定性。返回
    {维度: {enet/gbm/perm: Series}}。
    """
    from joblib import Parallel, delayed
    from sklearn.ensemble import GradientBoostingRegressor
    from sklearn.inspection import permutation_importance
    from sklearn.linear_model import MultiTaskElasticNet
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    dims = list(z.columns)
    feats = list(X.columns)
    enet = Pipeline([
        ("scaler", StandardScaler()),
        ("model", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000)),
    ]).fit(X, z)
    coefs = enet.named_steps["model"].coef_  # (n_dims, n_features)

    def _one_dim(k):
        gbm = GradientBoostingRegressor(
            n_estimators=500, learning_rate=0.05, max_depth=3,
            random_state=seed_of(21, 0),
        ).fit(X, z[dims[k]])
        pi = permutation_importance(
            gbm, X, z[dims[k]], scoring="r2", n_repeats=10,
            random_state=seed_of(21, 1),
        )
        return (pd.Series(gbm.feature_importances_, index=feats),
                pd.Series(pi.importances_mean, index=feats))

    results = Parallel(n_jobs=n_jobs)(delayed(_one_dim)(k) for k in range(len(dims)))
    return {dim: {"enet": pd.Series(np.abs(coefs[k]), index=feats),
                  "gbm": results[k][0], "perm": results[k][1]}
            for k, dim in enumerate(dims)}


def importance(X: pd.DataFrame, z: pd.DataFrame, n_jobs: int | None = 1) -> dict:
    """三法重要性（R17 逐字；SHAP 依预注册砍序砍除并如实披露，见 run() 汇总声明）。

    - ENet：完全沿用 §3.2 配置与 StandardScaler 管线（逐维 |系数|）；
    - GBM：逐维 GradientBoostingRegressor(n_estimators=500, learning_rate=0.05,
      max_depth=3, random_state=seed_of(21,0))，MDI=feature_importances_；
    - permutation：基于逐维 GBM、scoring='r2'、n_repeats=10、random_state=seed_of(21,1)。
    返回 {方法: {维度: Series(特征→重要性)}}。
    """
    fitted = _fit_importances(X, z, n_jobs=n_jobs)
    out = {"enet": {}, "gbm": {}, "perm": {}}
    for dim, v in fitted.items():
        for m in out:
            out[m][dim] = v[m]
    return out


def _rank_scores(series: pd.Series) -> pd.Series:
    """单法 |·| 降序排名（同名平局按字典序）赋 p+1−rank 分（R18：p=候选代表数）。"""
    p = len(series)
    order = sorted(series.index, key=lambda f: (-abs(series[f]), f))
    return pd.Series({f: p + 1 - (i + 1) for i, f in enumerate(order)})


def borda_average_scores(en_s: pd.Series, gm_s: pd.Series, pm_s: pd.Series) -> pd.Series:
    """三法 Borda 平均分：每法 p+1−rank（按 |·| 排名），三法算术平均。"""
    return (_rank_scores(en_s) + _rank_scores(gm_s) + _rank_scores(pm_s)) / 3.0


def borda_top3(imp: dict, top_k: int = 3) -> pd.DataFrame:
    """R18：Borda Top-K（主口径 K=3）。平票裁决：三法平均分平→ENet |系数| 排名高者→
    再平→列名字典序。主 Top-3=去共线后（本函数只处理传入版本，前后版本互不污染）。"""
    dims = list(imp["enet"].keys())
    rows = []
    for dim in dims:
        avg = borda_average_scores(imp["enet"][dim], imp["gbm"][dim], imp["perm"][dim])
        enet_rank = _rank_scores(imp["enet"][dim])  # 分高=ENet 排名高
        ordered = sorted(avg.index, key=lambda f: (-avg[f], -enet_rank[f], f))
        row = {"维度": dim}
        for k in range(top_k):
            row[f"rank{k + 1}"] = ordered[k]
        rows.append(row)
    cols = ["维度"] + [f"rank{k + 1}" for k in range(top_k)]
    return pd.DataFrame(rows, columns=cols)


def top3_to_long(top3_wide: pd.DataFrame) -> pd.DataFrame:
    """Borda 宽表（维度,rank1..rankK）→长表（维度,rank,代表）。"""
    rows = []
    for _, r in top3_wide.iterrows():
        for k in range(1, (len(top3_wide.columns) - 1) + 1):
            col = f"rank{k}"
            if col in top3_wide.columns:
                rows.append({"维度": r["维度"], "rank": k, "代表": r[col]})
    return pd.DataFrame(rows, columns=["维度", "rank", "代表"])


def expand_to_cluster(top3: pd.DataFrame, partition: dict, X: pd.DataFrame,
                      z: pd.DataFrame) -> pd.DataFrame:
    """R19 回簇展开：Top-K 代表→簇内与该感官维 |Spearman ρ| 最高的机制成员。

    partition["membership"] 与 X.columns 位置对齐（真实链路=231 列划分，代表与成员同图）。
    """
    membership = partition["membership"]
    col_comm = {c: membership[i] for i, c in enumerate(X.columns)}
    rows = []
    for _, r in top3.iterrows():
        dim, rep = r["维度"], r["代表"]
        comm = col_comm[rep]
        members = [c for c in X.columns if col_comm[c] == comm]
        best, best_abs = None, -1.0
        for c in members:
            a = abs(spearmanr(X[c].to_numpy(dtype=float),
                              z[dim].to_numpy(dtype=float)).statistic)
            if np.isnan(a):
                a = 0.0
            if a > best_abs:
                best, best_abs = c, float(a)
        rows.append({"维度": dim, "rank": r["rank"], "代表": rep,
                     "簇内机制成员": best, "abs_rho": best_abs})
    return pd.DataFrame(rows, columns=["维度", "rank", "代表", "簇内机制成员", "abs_rho"])


# ===================== T17 · bootstrap 500 检查点续跑（R19/Z02） =====================

def _top3_features(series: pd.Series, k: int = 3) -> list:
    """副本重要性 Top-K 特征（|·| 降序，平局字典序）。"""
    return sorted(series.index, key=lambda f: (-abs(series[f]), f))[:k]


def _fit_replicate(Xb: pd.DataFrame, zb: pd.DataFrame, n_jobs: int | None = 1) -> dict:
    """单副本三法重要性（委托共享 fitter _fit_importances，D9#11 消重）。

    副本内图结构冻结于主划分（R19 口径=重要性层 bootstrap，不重做共识聚类）；
    GBM/perm 预注册种子逐字（seed_of(21,0)/seed_of(21,1)），与执行次序无关→可并行。
    """
    return _fit_importances(Xb, zb, n_jobs=n_jobs)


def bootstrap500(X: pd.DataFrame, z: pd.DataFrame, B: int = 500, resume: bool = True,
                 ckpt_path=None, checkpoint_every: int = 100, progress_every: int = 200,
                 n_jobs: int | None = 1, full_imp: dict | None = None) -> dict:
    """bootstrap 重要性稳定性（R19）：单 rng=default_rng(seed_of(22,0)) ENet/GBM 共用、
    含检查点续跑（每 checkpoint_every 次落 pkl：{done, rng_state, acc}，重启恢复 rng
    状态与已完成副本，无重复副本）；入选=该副本该方法重要性 Top-3。

    full_imp：可选复用调用方已算的全数据三法重要性（D9#10，与内部重算同种子
    确定性相同）；缺省内部重算。
    返回 {sel_freq, top1_keep, replicate_indices, B}：
    - sel_freq[方法][维度][特征] = 特征落入副本 Top-3 的频率；
    - top1_keep[方法][维度] = 全数据 Top-1 在副本仍居 Top-1 的频率。
    """
    import pickle

    rng = np.random.default_rng(seed_of(22, 0))
    acc = []       # 每副本 {dim: {method: top3 特征列表}}
    idx_acc = []   # 每副本行重采样索引（重复副本审计用）
    done = 0
    if ckpt_path is not None and Path(ckpt_path).exists() and resume:
        with open(ckpt_path, "rb") as fh:
            ck = pickle.load(fh)
        done = ck["done"]
        rng.bit_generator.state = ck["rng_state"]
        acc = ck["acc"]
        idx_acc = ck["idx_acc"]
        print(f"[bootstrap] 从检查点恢复：已完成 {done}/{B}")
    n = len(X)
    for b in range(done, B):
        idx = rng.integers(0, n, n)
        fitted = _fit_replicate(X.iloc[idx], z.iloc[idx], n_jobs=n_jobs)
        acc.append({dim: {m: _top3_features(v[m]) for m in v}
                    for dim, v in fitted.items()})
        idx_acc.append([int(i) for i in idx])
        if (b + 1) % checkpoint_every == 0 or (b + 1) == B:
            if ckpt_path is not None:
                with open(ckpt_path, "wb") as fh:
                    pickle.dump({"done": b + 1, "rng_state": rng.bit_generator.state,
                                 "acc": acc, "idx_acc": idx_acc}, fh)
        if progress_every and ((b + 1) % progress_every == 0 or (b + 1) == B):
            print(f"[bootstrap] 副本 {b + 1}/{B}")
    # 全数据重要性（Top-1 保持基准）
    full = full_imp if full_imp is not None else importance(X, z)
    sel_freq = {"enet": {}, "gbm": {}, "perm": {}}
    top1_keep = {"enet": {}, "gbm": {}, "perm": {}}
    for m in ("enet", "gbm", "perm"):
        for dim in full[m]:
            full_top1 = _top3_features(full[m][dim], k=1)[0]
            full_top3 = _top3_features(full[m][dim])
            keep = 0
            counts = {}
            for rep in acc:
                top3 = rep[dim][m]
                if top3 and top3[0] == full_top1:
                    keep += 1
                for f in top3:
                    counts[f] = counts.get(f, 0) + 1
            freq = {f: c / B for f, c in counts.items() if B}
            for f in full_top3:
                freq.setdefault(f, 0.0)
            sel_freq[m][dim] = freq
            top1_keep[m][dim] = keep / B if B else 0.0
    checkpoint_state = None
    if ckpt_path is not None and Path(ckpt_path).exists():
        import pickle as _p
        with open(ckpt_path, "rb") as fh:
            checkpoint_state = _p.load(fh)
    return {"sel_freq": sel_freq, "top1_keep": top1_keep,
            "replicate_indices": idx_acc, "B": B,
            "checkpoint_state": checkpoint_state}


# ===================== T18 · 论证层/稳定性双口径/Q2 集成 =====================

def _write_csv(df: pd.DataFrame, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, encoding="utf-8-sig", index=False)


def sixcsv_table(d1, z, d6mapped) -> pd.DataFrame:
    """问题2_6csv复算对照.csv（44×50 长表）：rho_6csv vs 1.csv 原始值复算。"""
    rows = []
    for c in d6mapped.index:
        xc = d1[c].to_numpy(dtype=float)
        for d in d6mapped.columns:
            stored = d6mapped.loc[c, d]
            if pd.isna(stored):
                continue
            rec = spearmanr(xc, z[d].to_numpy(dtype=float)).statistic
            rows.append({"化合物": c, "维度": d, "rho_6csv": float(stored),
                         "rho_复算": float(rec), "偏差": float(rec) - float(stored)})
    return pd.DataFrame(rows, columns=["化合物", "维度", "rho_6csv", "rho_复算", "偏差"])


def origin_main_counts(origin_map: dict) -> dict:
    """origin 落盘计数（R20：以 origin映射_S1到1csv.csv 落盘为准，规格括号数不复述）。"""
    from collections import Counter
    return dict(Counter(origin_map.values()))


def argumentation_layer(top3_expanded: pd.DataFrame, origin_map: dict,
                        tier_map: dict, six_ref: dict) -> pd.DataFrame:
    """R20 论证层：origin=落盘映射计数、OAV 三档口径标注（官方/文献/A.U.）、6.csv 逐格
    参照（同数据参照非独立验证）。"""
    rows = []
    for _, r in top3_expanded.iterrows():
        member, dim = r["簇内机制成员"], r["维度"]
        rows.append({
            "维度": dim, "rank": r["rank"], "因素": member,
            "origin_main": origin_map.get(member, "（未匹配）"),
            "阈值档": tier_map.get(member, "—"),
            "6csv参照": six_ref.get((member, dim), "—"),
        })
    return pd.DataFrame(rows, columns=["维度", "rank", "因素", "origin_main",
                                       "阈值档", "6csv参照"])


def _pair_jaccard(imp: dict, ma: str, mb: str) -> float:
    """方法间 Jaccard（R19）：三配对各自 Top-3 集 Jaccard 对维度取算术平均。"""
    vals = []
    for dim in imp[ma]:
        ta = set(_top3_features(imp[ma][dim]))
        tb = set(_top3_features(imp[mb][dim]))
        union = ta | tb
        vals.append(len(ta & tb) / len(union) if union else 1.0)
    return float(np.mean(vals)) if vals else 0.0


def stability_and_jaccard(imp_post: dict, imp_pre: dict, boot: dict):
    """稳定性双口径：方法间 Jaccard 两版（去共线前=imp_pre/231 列，去共线后=imp_post/119
    代表列）+ bootstrap Top-3 入选频率与 Top-1 保持频率并表。"""
    pairs = [("ENet_GBM", "enet", "gbm"), ("ENet_perm", "enet", "perm"),
             ("GBM_perm", "gbm", "perm")]
    jac_rows = []
    for label, imp in (("去共线前", imp_pre), ("去共线后", imp_post)):
        row = {"版本": label}
        vals = []
        for col, ma, mb in pairs:
            j = _pair_jaccard(imp, ma, mb)
            row[col] = j
            vals.append(j)
        row["平均"] = float(np.mean(vals))
        jac_rows.append(row)
    jac = pd.DataFrame(jac_rows, columns=["版本", "ENet_GBM", "ENet_perm",
                                          "GBM_perm", "平均"])
    stab_rows = []
    for m, label in (("enet", "ENet"), ("gbm", "GBM"), ("perm", "perm")):
        for dim in imp_post[m]:
            top3 = _top3_features(imp_post[m][dim])
            freqs = [boot["sel_freq"][m][dim].get(f, 0.0) for f in top3]
            stab_rows.append({
                "维度": dim, "方法": label,
                "bootstrap_top3_频率": float(np.mean(freqs)) if freqs else 0.0,
                "top1_保持频率": float(boot["top1_keep"][m][dim]),
            })
    stab = pd.DataFrame(stab_rows, columns=["维度", "方法",
                                            "bootstrap_top3_频率", "top1_保持频率"])
    return jac, stab


def tau_sensitivity(rho: pd.DataFrame, node_types: dict | None = None,
                    n_runs: int = 100, bounds=(10, 100)) -> list:
    """τ∈{0.3,0.5} 同 Z01 参数包跑共识，社区计数如实报（整数级锚点，允许偏离）。"""
    out = []
    for tau in (0.3, 0.5):
        g = build_graph(rho, tau=tau, node_types=node_types)
        res = leiden_consensus(g, n_runs=n_runs, min_communities=bounds[0],
                               max_communities=bounds[1], verbose_every=0)
        out.append({"tau": tau, "n_communities": res["n_communities"]})
        print(f"[tau_sensitivity] tau={tau} 社区数={res['n_communities']}")
    return out


def gbm_global_comparison(our_global_mdi: pd.Series,
                          official_mdi: pd.Series) -> dict:
    """官方 GBM 仅全局对照（规格 §4.4：top-20 重叠+共同化合物秩相关；"目标不同质"声明，
    严禁逐维度冒用）。"""
    common_idx = our_global_mdi.index.intersection(official_mdi.index)
    top_ours = set(our_global_mdi.sort_values(ascending=False).head(20).index)
    top_off = set(official_mdi.sort_values(ascending=False).head(20).index)
    rho = spearmanr(our_global_mdi.loc[common_idx],
                    official_mdi.loc[common_idx]).statistic
    return {"top20_overlap": len(top_ours & top_off),
            "rank_spearman": float(rho),
            "声明": "官方 GBM 与本文逐维目标不同质，仅作全局对照，不逐维冒用"}


def produce_outputs(ctx: dict, out_dir) -> None:
    """九件+pkl+F2/F3 契约件落盘（ctx 键见 run()；schema 列名逐字=MOD-05 §四）。"""
    import pickle

    out_dir = Path(out_dir)
    fd = out_dir / "figures_data"
    rho, tau = ctx["rho"], ctx["tau"]
    boot = ctx["boot"]
    # Top3 清单（频率=Borda 成员在三法副本 Top-3 的入选频率均值）
    top3 = ctx["top3_post"].copy()
    for k in (1, 2, 3):
        freqs = []
        for _, r in top3.iterrows():
            member = r[f"rank{k}"]
            vals = [boot["sel_freq"][m][r["维度"]].get(member, 0.0)
                    for m in ("enet", "gbm", "perm")]
            freqs.append(float(np.mean(vals)))
        top3[f"rank{k}_频率"] = freqs
    _write_csv(top3, out_dir / "问题2_Top3清单.csv")
    jac, stab = stability_and_jaccard(ctx["imp_post"], ctx["imp_pre"], boot)
    _write_csv(jac, out_dir / "问题2_方法间Jaccard.csv")
    _write_csv(stab, out_dir / "问题2_稳定性表.csv")
    _write_csv(ctx["top3_expanded"], out_dir / "问题2_Top3回簇展开.csv")
    arg = argumentation_layer(ctx["top3_expanded"], ctx["origin_map"],
                              ctx["tier_map"], ctx["six_ref"])
    _write_csv(arg, out_dir / "问题2_论证层_维度Top3与origin.csv")
    _write_csv(ctx["six_table"], out_dir / "问题2_6csv复算对照.csv")
    _write_csv(ctx["neg_pairs"], out_dir / "问题2_负强对披露.csv")
    dump_json(ctx["proof"], out_dir / "问题2_复现证明_原始值口径.json")
    # 汇总（SHAP 依预注册砍序砍除、如实披露："四法设计、三法实现"）
    summary = {
        "社区数": ctx["n_communities"],
        "代表数": len(set(ctx["reps"].values())),
        "τ扫描": ctx["tau_scan"],
        "Jaccard两版": {row["版本"]: {c: row[c] for c in
                                ("ENet_GBM", "ENet_perm", "GBM_perm", "平均")}
                        for _, row in jac.iterrows()},
        "jaccard_detail": {  # D9 致命#1：F3 收敛单值行后，三配对明细的落盘出处
            row["版本"]: {c: float(row[c]) for c in
                      ("ENet_GBM", "ENet_perm", "GBM_perm")}
            for _, row in jac.iterrows()},
        "Top-1频率": {m: float(np.mean(list(boot["top1_keep"][m].values())))
                  for m in ("enet", "gbm", "perm")},
        "SHAP砍除声明": "四法设计、三法实现：SHAP 依预注册砍序砍除，ENet/GBM/permutation 三法交付",
        "复现证明摘要": ctx["proof"],
        "origin计数": origin_main_counts(ctx["origin_map"]),
        "GBM全局对照": ctx["gbm_global"],
        "负强对条数": int(len(ctx["neg_pairs"])),
    }
    dump_json(summary, out_dir / "问题2_汇总.json")
    # 内部件：bootstrap 检查点（断点续跑用，不入九件对表，Z02）
    with open(out_dir / "问题2_bootstrap检查点.pkl", "wb") as fh:
        pickle.dump(ctx.get("boot_checkpoint",
                            {"done": boot.get("B", 0), "rng_state": None,
                             "acc": [], "idx_acc": []}), fh)
    # figures_data 契约件
    names = list(rho.index)
    mat = rho.to_numpy(dtype=float)
    types = ctx.get("node_types") or {}
    membership = ctx["partition"]["membership"]
    rep_names = set(ctx["reps"].values())
    node_rows = []
    for i, name in enumerate(names):
        wdeg = float(sum(mat[i, j] for j in range(len(names))
                         if j != i and mat[i, j] >= tau))
        node_rows.append({"node": name, "node_type": types.get(name, "化合物"),
                          "community_id": int(membership[i]),
                          "is_representative": bool(name in rep_names),
                          "weighted_degree": wdeg})
    _write_csv(pd.DataFrame(node_rows), fd / "F2_网络节点.csv")
    edge_rows = [{"src": names[i], "dst": names[j], "rho": float(mat[i, j])}
                 for i in range(len(names)) for j in range(i + 1, len(names))
                 if mat[i, j] >= tau]
    _write_csv(pd.DataFrame(edge_rows), fd / "F2_网络边.csv")
    jac_rows = []
    for label, imp in (("去共线前", ctx["imp_pre"]), ("去共线后", ctx["imp_post"])):
        vals = {col: _pair_jaccard(imp, ma, mb)
                for col, ma, mb in (("ENet_GBM", "enet", "gbm"),
                                    ("ENet_perm", "enet", "perm"),
                                    ("GBM_perm", "gbm", "perm"))}
        # D1-R19/D9 致命#1 修复：F3_Jaccard 每版单值行（三配对算术平均），
        # 三配对明细保留于 问题2_汇总.json 的 jaccard_detail 键
        jac_rows.append({"版本": label, "配对": "三法平均",
                         "jaccard": float(np.mean(list(vals.values())))})
    _write_csv(pd.DataFrame(jac_rows), fd / "F3_Jaccard.csv")
    f3_rows = []
    lookup = {(r["维度"], r["方法"]): r for _, r in stab.iterrows()}
    for dim in ctx["imp_post"]["enet"]:
        row = {"维度": dim}
        for lab in ("ENet", "GBM", "perm"):
            row[f"{lab}_top3_freq"] = lookup[(dim, lab)]["bootstrap_top3_频率"]
        for lab in ("ENet", "GBM", "perm"):
            row[f"{lab}_top1_keep"] = lookup[(dim, lab)]["top1_保持频率"]
        f3_rows.append(row)
    f3_cols = ["维度"] + [f"{lab}_top3_freq" for lab in ("ENet", "GBM", "perm")] \
        + [f"{lab}_top1_keep" for lab in ("ENet", "GBM", "perm")]
    _write_csv(pd.DataFrame(f3_rows, columns=f3_cols), fd / "F3_稳定性频率.csv")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="问题 2 主管线（MOD-05）")
    ap.add_argument("--smoke", action="store_true",
                    help="冒烟：Leiden 5 种子、bootstrap 20 口径")
    args = ap.parse_args()
    run(smoke=args.smoke)
