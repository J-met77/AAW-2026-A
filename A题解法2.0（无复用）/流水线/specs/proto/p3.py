# -*- coding: utf-8 -*-
"""
D6 原型 P3（一次性，不进生产）：Leiden 共识聚类 smoke（Q2 §4.2，5 次重跑而非 100 次）
问题：2.csv → 正边 ρ≥0.4 → igraph → leidenalg CPM(res=1.0) 种子 1001–1005
  → 共簇频率矩阵 → 0.5 阈值化 → 终划分 Leiden。
检验：社区数量级（规格预期 30–50）、节点全覆盖、igraph/leidenalg API 可用性、耗时。
种子：leiden seed=1001..1005（任务指定）；τ 敏感扫描附加 seed=1001。
"""
import time
import numpy as np
import pandas as pd
import igraph as ig
import leidenalg
from sklearn.metrics import adjusted_rand_score
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
t0 = time.perf_counter()

R = pd.read_csv(ROOT / "附件" / "2.csv", index_col=0)
names = list(R.index)
A = R.values.astype(float)
N = len(names)
assert A.shape == (231, 231), A.shape
print(f"P3 Leiden 共识聚类 smoke（Q2 §4.2）  2.csv {N} 节点，对称性偏差={np.abs(A - A.T).max():.2e}")
iu = np.triu_indices(N, k=1)
w = A[iu]
print(f"负强对(ρ≤-0.4，披露不入图): {int((w <= -0.4).sum())} 对")


def build_and_run(tau, seed, res=1.0, binary=False):
    m = w >= tau
    src, dst = iu[0][m], iu[1][m]
    g = ig.Graph(n=N, edges=list(zip(src.tolist(), dst.tolist())), directed=False)
    g.vs["name"] = names
    wt = (np.ones(int(m.sum())) if binary else w[m]).tolist()
    g.es["weight"] = wt
    part = leidenalg.find_partition(
        g, leidenalg.CPMVertexPartition, weights=wt,
        resolution_parameter=res, seed=seed, n_iterations=2)
    mem = np.array(part.membership)
    sizes = np.bincount(mem)
    return g, mem, int((sizes > 0).sum()), int((sizes == 1).sum()), int(m.sum())


# ---- τ 敏感快扫（seed=1001）：任务字面口径 res=1.0（退化证据）+ 校准口径 res=0.05 ----
print("\n【τ 敏感快扫（seed=1001, 原始 ρ 权重）】 res=1.0（任务字面默认）→ res=0.05（校准）")
for tau in (0.3, 0.4, 0.5):
    _, _, k1_, _, ne = build_and_run(tau, 1001, res=1.0)
    _, _, k05, ks05, _ = build_and_run(tau, 1001, res=0.05)
    print(f"  τ={tau}: 正边 {ne} 条 → res=1.0 社区数 {k1_}（全 singleton）| res=0.05 社区数 {k05}（singleton {ks05}）")

# ---- 参数矩阵诊断：CPM res=1.0 + ρ∈[0.4,1] 权重下任意对合并收益 w−γ≤0 → 全 singleton ----
print("\n【参数矩阵诊断（τ=0.4, seed=1001）：社区数 | singleton 数】")
print(f"{'res':>6} | {'原始ρ权':>10} | {'二值权':>8}")
for res in (1.0, 0.5, 0.1, 0.05, 0.02):
    _, _, kr, k1r, _ = build_and_run(0.4, 1001, res=res, binary=False)
    _, _, kb, k1b, _ = build_and_run(0.4, 1001, res=res, binary=True)
    print(f"{res:>6} | {kr:>7} {k1r:>3} | {kb:>4} {k1b:>3}")

# ---- 主链 τ=0.4 × 5 种子共识（采用达标配置：res=0.1 原始ρ权，见诊断）----
RES_MAIN, BIN_MAIN = 0.05, False
print(f"\n【主链 τ=0.4, CPM res={RES_MAIN}(命中 30–50 量级的校准值), 原始ρ权, 5 种子(1001–1005)】")
g0, mem0, k0, _, ne0 = build_and_run(0.4, 1001, res=RES_MAIN, binary=BIN_MAIN)
runs = [mem0]
for s in range(1002, 1006):
    _, mem, k, _, _ = build_and_run(0.4, s, res=RES_MAIN, binary=BIN_MAIN)
    runs.append(mem)
    ari = adjusted_rand_score(mem0, mem)
    print(f"  seed={s}: 社区数={k}  与seed1001 ARI={ari:.3f}")
print(f"  seed=1001: 社区数={k0}  正边 {ne0} 条")

# 共簇频率矩阵 + 0.5 阈值化
M = np.zeros((N, N))
for mem in runs:
    M += (mem[:, None] == mem[None, :]).astype(float)
M /= len(runs)
cons = np.triu(M >= 0.5, k=1)
src, dst = cons.nonzero()
g2 = ig.Graph(n=N, edges=list(zip(src.tolist(), dst.tolist())), directed=False)
g2.vs["name"] = names
g2.es["weight"] = M[src, dst].tolist()  # 权重=共簇频率
deg = np.array(g2.degree())
part2 = leidenalg.find_partition(g2, leidenalg.CPMVertexPartition, weights=g2.es["weight"],
                                 resolution_parameter=RES_MAIN, seed=1001, n_iterations=2)
mem2 = np.array(part2.membership)
sizes2 = np.sort(np.bincount(mem2))[::-1]
cover = len(mem2) == N and set(mem2.tolist()) == set(range(mem2.max() + 1))
print(f"\n【共识图】共簇≥0.5 边 {len(src)} 条（原始正边 {ne0} 条）；孤立节点 {int((deg == 0).sum())} 个")
print(f"【终划分】社区数 {mem2.max() + 1}（规格预期量级 30–50）  节点全覆盖={cover} (N={len(mem2)})")
print(f"  社区规模分布: max={sizes2[0]} 中位={np.median(sizes2):.0f} min={sizes2[-1]}  singleton={int((sizes2 == 1).sum())}")
print(f"  终划分 vs 5 个基划分 ARI: {[round(adjusted_rand_score(m, mem2), 3) for m in runs]}")
print(f"\n耗时: 全部(含 τ 扫描+5 种子+共识+终划分) {(time.perf_counter() - t0) * 1000:.0f} ms")
print("API 可用性: igraph", ig.__version__, "/ leidenalg", leidenalg.version, "→ OK")
