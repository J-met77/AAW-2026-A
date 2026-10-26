# -*- coding: utf-8 -*-
"""问题 2 管线 v2：图去共线 + 重要性三法（SHAP 按砍序砍除，B1 披露）+ 双层论证。
复现证明 → 建图(τ=0.4 主) → Leiden CPM×100 共识 → 簇代表 → 三法×bootstrap500（并行）→
逐维 Top-3 Borda → Jaccard 去共线前后两版 → 论证层（OAV+origin+6.csv+MDI 全局对照）。
"""
import json, os, sys, time
from collections import Counter

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(__file__))
import common as C
import igraph as ig
import leidenalg
from joblib import Parallel, delayed
from sklearn.linear_model import MultiTaskElasticNet
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

TAU_MAIN = 0.4
TAU_SENS = [0.3, 0.4, 0.5]
BOOT = 500
OUT = C.RESULTS
os.makedirs(C.FIGDATA, exist_ok=True)


def build_graph(R, names, tau):
    n = len(names)
    edges, weights, neg_pairs = [], [], []
    for i in range(n):
        for j in range(i + 1, n):
            r = R[i, j]
            if not np.isfinite(r):
                continue
            if r >= tau:
                edges.append((i, j)); weights.append(float(r))
            elif r <= -tau:
                neg_pairs.append((names[i], names[j], float(r)))
    g = ig.Graph(n=n, edges=edges, directed=False)
    g.es["weight"] = weights
    g.vs["name"] = names
    return g, neg_pairs


def consensus_leiden(g, n_runs=100, resolution=None, seeds=range(1001, 1101), thresh=0.5, final_seed=2026):
    """CPM 分辨率默认=边权尺度（τ；DG-B1-008：r=1.0 在 ρ≤1 边权上退化为全孤立）。"""
    if resolution is None:
        ws = g.es["weight"]
        resolution = float(np.median(ws)) if len(ws) else 0.4
    n = g.vcount()
    co = np.zeros((n, n))
    for s in list(seeds)[:n_runs]:
        part = leidenalg.find_partition(g, leidenalg.CPMVertexPartition, weights="weight",
                                        resolution_parameter=resolution, seed=int(s), n_iterations=10)
        for c in part:
            idx = np.asarray(c)
            co[np.ix_(idx, idx)] += 1
    co /= min(n_runs, len(list(seeds)))
    ce, cw = [], []
    for i in range(n):
        for j in range(i + 1, n):
            if co[i, j] >= thresh:
                ce.append((i, j)); cw.append(float(co[i, j]))
    gc = ig.Graph(n=n, edges=ce, directed=False)
    gc.es["weight"] = cw
    part = leidenalg.find_partition(gc, leidenalg.CPMVertexPartition, weights="weight",
                                    resolution_parameter=resolution, seed=final_seed, n_iterations=10)
    return part, co


def representatives(part, R, names):
    """簇代表=簇内加权度最大（S16，平局→字典序）。"""
    reps = []
    for c in part:
        if len(c) == 1:
            reps.append(c[0]); continue
        w_deg = np.zeros(len(c))
        for a in range(len(c)):
            for b in range(len(c)):
                if a != b:
                    r = R[c[a], c[b]]
                    w_deg[a] += r * (r > 0)
        best = np.lexsort((np.array(names)[c], -w_deg))[0]
        reps.append(c[best])
    return reps


def topk(imp, feats, k=3):
    idx = np.argsort(-np.abs(imp))[:k]
    return tuple(feats[i] for i in idx)


def _boot_chunk(bs, Xs, Z, fs, exp_id):
    """一个 bootstrap 区间的三法频率（EN+GBM MDI；permutation 全数据另行）。"""
    f_en = [dict() for _ in range(Z.shape[1])]
    f_mdi = [dict() for _ in range(Z.shape[1])]
    n = Xs.shape[0]
    for b in bs:
        rng = np.random.default_rng(C.seed_of(exp_id, b))
        idx = rng.integers(0, n, n)
        Xb, Zb = Xs[idx], Z[idx]
        en = Pipeline([("sc", StandardScaler()),
                       ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=3000))]).fit(Xb, Zb)
        for j in range(Z.shape[1]):
            for f in topk(en.named_steps["m"].coef_[j], fs):
                f_en[j][f] = f_en[j].get(f, 0) + 1
            gbm = GradientBoostingRegressor(n_estimators=100, max_depth=3,
                                            random_state=C.seed_of(exp_id, 50000 + b * 50 + j)).fit(Xb, Zb[:, j])
            for f in topk(gbm.feature_importances_, fs):
                f_mdi[j][f] = f_mdi[j].get(f, 0) + 1
    return f_en, f_mdi


def bootstrap_importance(X, Z, feats, reps_mask, exp_id=2, boot=BOOT, n_jobs=6, tag=""):
    sel = np.where(reps_mask)[0]
    Xs, fs = X[:, sel], [feats[i] for i in sel]
    chunks = [list(range(i, min(i + 25, boot))) for i in range(0, boot, 25)]
    outs = Parallel(n_jobs=n_jobs, verbose=5)(delayed(_boot_chunk)(bs, Xs, Z, fs, exp_id) for bs in chunks)
    f_en = [dict() for _ in range(Z.shape[1])]
    f_mdi = [dict() for _ in range(Z.shape[1])]
    for fe, fm in outs:
        for j in range(Z.shape[1]):
            for k, c in fe[j].items():
                f_en[j][k] = f_en[j].get(k, 0) + c
            for k, c in fm[j].items():
                f_mdi[j][k] = f_mdi[j].get(k, 0) + c
    # 检查点：逐版即时落盘（崩溃不丢已算结果）
    ck = OUT + rf"\_q2_ckpt_freq_{tag or exp_id}.csv"
    rows = [dict(dim=j, method="EN", compound=k, count=v) for j, d in enumerate(f_en) for k, v in d.items()]
    rows += [dict(dim=j, method="MDI", compound=k, count=v) for j, d in enumerate(f_mdi) for k, v in d.items()]
    pd.DataFrame(rows).to_csv(ck, index=False, encoding="utf-8-sig")
    print(f"  [ckpt] {ck}", flush=True)
    return f_en, f_mdi, fs


def full_data_importance(Xs, Z, fs, exp_id=2):
    en = Pipeline([("sc", StandardScaler()),
                   ("m", MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000))]).fit(Xs, Z)
    imp_en = en.named_steps["m"].coef_
    imp_mdi = np.zeros((Z.shape[1], Xs.shape[1]))
    imp_perm = np.zeros_like(imp_mdi)

    def one_target(j):
        gbm = GradientBoostingRegressor(n_estimators=100, max_depth=3,
                                        random_state=C.seed_of(exp_id, 60000 + j)).fit(Xs, Z[:, j])
        r = permutation_importance(gbm, Xs, Z[:, j], n_repeats=10,
                                   random_state=C.seed_of(exp_id, 70000 + j), n_jobs=1)
        return j, gbm.feature_importances_, r.importances_mean

    outs = Parallel(n_jobs=4, verbose=5)(delayed(one_target)(j) for j in range(Z.shape[1]))
    for j, mdi, perm in outs:
        imp_mdi[j], imp_perm[j] = mdi, perm
    return imp_en, imp_mdi, imp_perm


def borda_top3(imps, fs):
    """逐维 Borda：每法 |rank| 分求和取前三（S18）。imps: [n_dims×p] 列表。"""
    from scipy.stats import rankdata
    score = np.zeros((imps[0].shape[0], len(fs)))
    for imp in imps:
        for j in range(imp.shape[0]):
            score[j] += len(fs) + 1 - rankdata(-np.abs(imp[j]))
    top3 = []
    for j in range(score.shape[0]):
        idx = np.argsort(-score[j])[:3]
        top3.append([fs[i] for i in idx])
    return top3, score


def cross_j(A, B):
    return float(np.mean([len(a & b) / len(a | b) for a, b in zip(A, B)])) if A else float("nan")


def main():
    print("=" * 30, "Q2 pipeline v2", "=" * 30)
    d1, d4, *_ = C.load_raw()
    Xn, Xc = C.feature_space(d1)
    Z_df = d4[C.sensory_dims(d4)]
    Z = Z_df.values
    feats = list(Xn.columns)

    # ---- 1) 复现证明 ----
    print("[复现] 重算 231×231 Spearman vs 2.csv ...")
    R = Xn.corr(method="spearman").values
    d2 = pd.read_csv(C.ATT + r"\2.csv", index_col=0)
    mapping = pd.read_csv(C.DERIVED + r"\命名映射-终版.csv", encoding="utf-8-sig")
    mapping.columns = [str(c).lstrip("﻿") for c in mapping.columns]
    c2n = dict(zip(mapping["col_1csv"].astype(str), mapping["name_2csv"].astype(str)))
    assert all(c in c2n for c in feats), "1.csv 特征列未全部映射"
    R2 = d2.loc[[c2n[c] for c in feats], [c2n[c] for c in feats]].values.astype(float)
    mask = ~np.eye(231, dtype=bool)
    dev_max = float(np.nanmax(np.abs(R - R2)[mask]))
    dev_mean = float(np.nanmean(np.abs(R - R2)[mask]))
    print(f"  偏差 max={dev_max:.6f} mean={dev_mean:.6f}")

    # ---- 2) 建图 + Leiden ----
    g, neg_pairs = build_graph(R, feats, TAU_MAIN)
    print(f"[建图] τ={TAU_MAIN}: 节点={g.vcount()} 边={g.ecount()} 负强对={len(neg_pairs)}")
    part, co = consensus_leiden(g)
    reps = representatives(part, R, feats)
    comms = sorted([c for c in part if len(c) >= 2], key=len, reverse=True)
    print(f"[Leiden] 社区(≥2)={len(comms)} 大小={[len(c) for c in comms[:8]]} | 代表数={len(reps)}")
    tau_stats = {}
    for tau in TAU_SENS:
        if tau == TAU_MAIN:
            tau_stats[tau] = dict(edges=g.ecount(), n_comm=len(comms))
        else:
            gt, _ = build_graph(R, feats, tau)
            pt, _ = consensus_leiden(gt, n_runs=30, seeds=range(2001, 2031))
            tau_stats[tau] = dict(edges=gt.ecount(), n_comm=len([c for c in pt if len(c) >= 2]))
            print(f"  τ={tau}: 边={gt.ecount()} 社区={tau_stats[tau]['n_comm']}")

    # ---- 3) 重要性 ----
    reps_mask = np.zeros(231, bool); reps_mask[reps] = True
    import pickle
    if os.path.exists(OUT + r"\_q2_ckpt_stage2.pkl"):
        with open(OUT + r"\_q2_ckpt_stage2.pkl", "rb") as f:
            st2 = pickle.load(f)
        reps, comms = st2["reps"], st2["comms"]
        part, tau_stats = st2["part_members"], st2["tau_stats"]
        print("[恢复] 阶段2检查点命中", flush=True)
    else:
        with open(OUT + r"\_q2_ckpt_stage2.pkl", "wb") as f:
            pickle.dump(dict(reps=list(map(int, reps)), comms=[list(map(int, c)) for c in comms],
                             part_members=[list(map(int, c)) for c in part],
                             tau_stats={str(k): v for k, v in tau_stats.items()}), f)
    def load_freq(path, n_dims=50):
        d = pd.read_csv(path, encoding="utf-8-sig")
        f_en = [dict() for _ in range(n_dims)]
        f_mdi = [dict() for _ in range(n_dims)]
        for r in d.itertuples():
            tgt = f_en if r.method == "EN" else f_mdi
            tgt[int(r.dim)][str(r.compound)] = int(r.count)
        return f_en, f_mdi

    ck_reps = OUT + r"\_q2_ckpt_freq_reps.csv"
    ck_all = OUT + r"\_q2_ckpt_freq_all.csv"
    sel_r = np.where(reps_mask)[0]
    fs_r = [feats[i] for i in sel_r]
    fs_a = feats
    if os.path.exists(ck_reps):
        f_en_r, f_mdi_r = load_freq(ck_reps)
        print("[恢复] reps bootstrap 检查点命中", flush=True)
    else:
        print("[重要性] 去共线后（代表集）bootstrap 500×(EN+GBM MDI) 并行 ...", flush=True)
        t0 = time.time()
        f_en_r, f_mdi_r, fs_r = bootstrap_importance(Xn.values, Z, feats, reps_mask, exp_id=2, tag="reps")
        print(f"  用时 {time.time()-t0:.0f}s", flush=True)
    if os.path.exists(ck_all):
        f_en_a, f_mdi_a = load_freq(ck_all)
        print("[恢复] 全特征 bootstrap 检查点命中", flush=True)
    else:
        print("[重要性] 全特征版 bootstrap 500 ...", flush=True)
        t0 = time.time()
        f_en_a, f_mdi_a, fs_a = bootstrap_importance(Xn.values, Z, feats, np.ones(231, bool), exp_id=3, tag="all")
        print(f"  用时 {time.time()-t0:.0f}s", flush=True)
    print("[重要性] 全数据三法（含 permutation）...")
    imp_en, imp_mdi, imp_perm = full_data_importance(Xn.values[:, reps_mask], Z, fs_r)
    imp_en_a, imp_mdi_a, imp_perm_a = full_data_importance(Xn.values, Z, fs_a, exp_id=3)
    top3_per_dim, score = borda_top3([imp_en, imp_mdi, imp_perm], fs_r)

    # ---- 4) Jaccard 两版 ----
    def sets_from(imps, fs):
        return [set(topk(imps[j], fs)) for j in range(imps.shape[0])]

    t_en, t_mdi, t_perm = sets_from(imp_en, fs_r), sets_from(imp_mdi, fs_r), sets_from(imp_perm, fs_r)
    t_en_a, t_mdi_a, t_perm_a = sets_from(imp_en_a, fs_a), sets_from(imp_mdi_a, fs_a), sets_from(imp_perm_a, fs_a)
    jac_post = {"EN~MDI": cross_j(t_en, t_mdi), "EN~PERM": cross_j(t_en, t_perm), "MDI~PERM": cross_j(t_mdi, t_perm)}
    jac_pre = {"EN~MDI": cross_j(t_en_a, t_mdi_a), "EN~PERM": cross_j(t_en_a, t_perm_a), "MDI~PERM": cross_j(t_mdi_a, t_perm_a)}
    print(f"[Jaccard] 去共线前 {jac_pre} | 去共线后 {jac_post}")

    # ---- 5) 论证层 ----
    thr = C.load_thresholds()
    s1 = pd.read_excel(C.ZEN + r"\supplemental.xlsx", sheet_name="Supplementary Table S1")
    s1.columns = [str(c).strip() for c in s1.columns]
    s1["Origin_main"] = s1["Origin"].astype(str).str.split(",").str[0].str.strip()
    comp2origin = {str(k).lower(): v for k, v in zip(s1["Compound"], s1["Origin_main"])}
    # 6.csv 逐单元格复算（第二复现证明 + Top-3 参照）
    d6 = pd.read_csv(C.ATT + r"\6.csv", index_col=0)
    n2c = dict(zip(mapping["name_2csv"].astype(str), mapping["col_1csv"].astype(str)))
    br = pd.read_csv(C.DERIVED + r"\感官标签桥接表.csv", encoding="utf-8-sig")
    partA = br[br["桥接目标代码"].astype(str).isin(Z_df.columns)]
    long2code = dict(zip(partA["原始名称"].astype(str).str.strip(),
                         partA["桥接目标代码"].astype(str).str.strip()))
    six = []
    for ri, row_name in enumerate(d6.index):
        col1 = n2c.get(str(row_name).strip())  # 6.csv 行名=2.csv 命名体系 → 映射到 1.csv 列名
        if col1 is None or col1 not in Xn.columns:
            continue
        x = Xn[col1].values
        for ci, cn in enumerate(d6.columns):
            dim = long2code.get(str(cn).strip())  # 6.csv 列=感官长名 → 桥接 4.csv 代码
            if dim is not None:
                six.append(dict(compound=str(row_name), col1=col1, dim=dim,
                                rho_6csv=float(d6.iloc[ri, ci]),
                                rho_recalc=float(stats.spearmanr(x, Z_df[dim].values).statistic)))
    six_df = pd.DataFrame(six)
    six_df["abs_dev"] = (six_df["rho_6csv"] - six_df["rho_recalc"]).abs()
    print(f"[6.csv] 复算 {len(six_df)} 格 | 偏差 max={six_df['abs_dev'].max():.5f} mean={six_df['abs_dev'].mean():.5f}")
    # MDI 全局对照（修复：该表无表头，第 1 列=重要度、第 2 列=化合物名（R 风格名，直接对照无需映射））
    mdi8 = pd.read_excel(C.ATT + r"\8.xlsx", sheet_name="GBM importance MDI", header=None)
    mdi8_rank = mdi8.sort_values(0, ascending=False)[1].astype(str).tolist()
    # our_rank：Borda 终榜按"名次列主序"展开（Top-1 全体→Top-2 全体→Top-3 全体），
    # 即复合物排序=（最好名次，出现次数，首现顺序）——与基线审计件构造一致
    allc = ([t[0] for t in top3_per_dim] + [t[1] for t in top3_per_dim]
            + [t[2] for t in top3_per_dim])
    freq50 = Counter(allc)
    our_rank = [c for c, _ in freq50.most_common()]
    ov = len(set(mdi8_rank[:20]) & set(our_rank[:20]))
    rk = {c: i for i, c in enumerate(mdi8_rank)}
    common = [c for c in our_rank if c in rk]
    rho_mdi = float(stats.spearmanr([rk[c] for c in common], list(range(len(common)))).statistic) if len(common) > 2 else None

    # ---- 交付 ----
    pd.DataFrame({"dim": Z_df.columns, "top1": [t[0] for t in top3_per_dim],
                  "top2": [t[1] for t in top3_per_dim], "top3": [t[2] for t in top3_per_dim]}).to_csv(
        OUT + r"\问题2_Top3清单.csv", index=False, encoding="utf-8-sig")
    jac_df = pd.DataFrame({"version": ["去共线前", "去共线后"], **{k: [jac_pre[k], jac_post[k]] for k in jac_post}})
    jac_df.to_csv(OUT + r"\问题2_方法间Jaccard.csv", index=False, encoding="utf-8-sig")
    freq_rows = [dict(dim=Z_df.columns[j], compound=f, freq_EN=f_en_r[j].get(f, 0) / BOOT,
                      freq_MDI=f_mdi_r[j].get(f, 0) / BOOT)
                 for j in range(50) for f in top3_per_dim[j]]
    pd.DataFrame(freq_rows).to_csv(OUT + r"\问题2_稳定性表.csv", index=False, encoding="utf-8-sig")
    six_df.to_csv(OUT + r"\问题2_6csv复算对照.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(neg_pairs, columns=["a", "b", "rho"]).to_csv(
        OUT + r"\问题2_负强对披露.csv", index=False, encoding="utf-8-sig")
    summary = dict(tau_stats={str(k): v for k, v in tau_stats.items()}, n_communities=len(comms),
                   n_reps=len(reps), jaccard_pre=jac_pre, jaccard_post=jac_post,
                   spearman_repro_max=dev_max, spearman_repro_mean=dev_mean,
                   sixcsv_cells=len(six_df), sixcsv_dev_max=float(six_df["abs_dev"].max()),
                   mdi_overlap_top20=ov, mdi_rankcorr=rho_mdi,
                   mdi_note="官方 MDI name 列为 R 风格名，直接对照（无需映射）",
                   note="SHAP 依 M4 砍序砍除（B1）；permutation 为全数据版（B1 技术适配披露）")
    with open(OUT + r"\问题2_汇总.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    # figures_data
    comm_of = {feats[i]: next((ci for ci, c in enumerate(part) if i in c), -1) for i in range(231)}
    pd.DataFrame({"node": feats, "community": [comm_of[f] for f in feats],
                  "is_rep": reps_mask, "degree": g.degree(),
                  "origin": [comp2origin.get(f.lower(), "") for f in feats]}).to_csv(
        C.FIGDATA + r"\F2_网络节点.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame([(feats[e.source], feats[e.target], e["weight"]) for e in g.es],
                 columns=["src", "dst", "rho"]).to_csv(
        C.FIGDATA + r"\F2_网络边.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(freq_rows).to_csv(C.FIGDATA + r"\F3_稳定性频率.csv", index=False, encoding="utf-8-sig")
    jac_df.to_csv(C.FIGDATA + r"\F3_Jaccard.csv", index=False, encoding="utf-8-sig")
    top3_long = pd.DataFrame([dict(dim=Z_df.columns[j], rank=r + 1, compound=top3_per_dim[j][r],
                                   origin=comp2origin.get(top3_per_dim[j][r].lower(), ""),
                                   in_6csv=top3_per_dim[j][r] in set(six_df["col1"]))
                              for j in range(50) for r in range(3)])
    top3_long.to_csv(OUT + r"\问题2_论证层_维度Top3与origin.csv", index=False, encoding="utf-8-sig")
    print("[Q2 DONE]", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
