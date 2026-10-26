# -*- coding: utf-8 -*-
"""nn_subsampling_check.py —— NN 比对生成侧行数敏感性复核（论文 v5.0 §1.2，代码件 C1 任务3）

== 问题与动机 ==
互斥化保真段（make_fidelity_table.py §7）的 A 半估参生成输出 len(B) = n − n//2 行，
而质量门 nn_ratio（工作/results/问题3_质量门覆盖.json）为生成侧 n 行口径——
需验证两口径的可比性。预研期曾以单例观测到子抽样后比值不变（本实验以 20 次抽样给出完整分布）。

== 断言口径变更备案（总控裁定，2026-10-25） ==
原预注册断言 N1（单次子抽样 |nn_sub − nn_gate| ≤ 0.01）实测 7/8 风格未过
（Blond Δ=0.31、Tripel Δ=0.11、Strong ale Δ=0.10 …），归因诊断
（_probe_nn_diag.py 底稿）证实为 NN 比=少行**中位估计量的次序统计量涨落**：
Blond syn 行最小距在中位附近的次序统计量自 17.3 稀疏跳至 24.9（ng=n−1 即偏 0.012），
Brown 分布紧贴则 20 次子抽样全落 [0.743, 0.763]；20 次子抽样的中位≈全量值。
"单次子抽样不变"定性过强。总控裁定改为**双层诚实口径**：
  A（硬断言，不过→不写盘、退出码非 0）：每风格 20 次子抽样的 NN 比全部落在
     质量门带 [0.45, 2.0] 内（λ 门控判定不受生成侧行数影响）；
  B（预注册阈值）：20 次子抽样中位与全量 NN 差 ≤ 0.05；若仍有风格不过，
     按裁定第 2 条**降格为仅断言 A**，并在输出与落盘中如实标注中位偏差最大
     的风格与数值（不放宽阈值、不隐去负结果）。
  N2（硬断言）：整表双跑逐字段一致（P0 双跑守门，抗本机 numpy 分配历史讹误）。

== 设计 ==
- 生成段：直接复用 make_fidelity_table.replay_generation()（与保真表同一重放、
  同一 A1 NN 指纹守门口径，不二次复刻，防口径漂移）；
- 子抽样：每风格独立 rng = np.random.default_rng(seed_of(18)) = 18042
  （R2 种子表：实验号 18 = NN 子抽样），连续 20 次 perm(n) 各取前 ng = n − n//2 行
  （与互斥段生成行数同口径）；行集纯 Python 逐元素取行后重建 numpy 阵
  （P0 备案：不经 numpy 花式索引 gather）；20 值中位用纯 Python 中位
  （偶数个取中间两数均值，与 make_fidelity_table._median20 同语义）；
- 全量参照：质量门 JSON nn_ratio（生成侧 n 行原跑值，重放自证值一并记录）。

== 落盘 ==
工作/results/nn_subsampling_check.json
  spec（口径、裁定备案、种子）、styles 逐风格六字段
  {full, median20, min, max, in_band, med_diff}（另附 n/ng/nn_full_replay 元数据；
  min/max 为 20 次子抽样 NN 的最小/最大值）、verdict 与 conclusion 总结论行。

== 种子表补行 ==
实验号 18 = NN 子抽样（42+1000×18 = 18042，每风格独立流、流内连续 20 次消耗）。
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
R = HERE.parents[1]                                 # -> A题解法2.0
sys.path.insert(0, str(HERE))                       # make_fidelity_table 同目录
sys.path.insert(0, str(R / "工作" / "code" / "src"))
import common as C                                  # noqa: E402
import q3_pipeline as Q3                            # noqa: E402
import make_fidelity_table as MFT                   # noqa: E402

GATE_JSON = R / "工作" / "results" / "问题3_质量门覆盖.json"
OUT_JSON = R / "工作" / "results" / "nn_subsampling_check.json"
SEED = C.seed_of(18)                                # 18042
BAND = (0.45, 2.0)                                  # 质量门带（断言 A）
MED_TOL = 0.05                                      # 断言 B 阈值（总控裁定）


def run_once():
    """一遍完整复核：重放生成段 → 逐风格 20 次子抽样至 ng 行 → 复算 NN 比族。"""
    gen, gmed, gq, _X, _groups = MFT.replay_generation()
    gate = json.loads(GATE_JSON.read_text(encoding="utf-8"))
    out = {}
    for st, g in gen.items():
        n = g["n"]
        ng = n - n // 2                              # 互斥段生成行数口径
        rng = np.random.default_rng(SEED)            # 每风格独立流（R2）
        syn_rows = [[float(v) for v in row] for row in g["syn"]]   # 纯取行（P0）
        vals = []
        for _ in range(20):
            perm = rng.permutation(n)
            sub = np.array([syn_rows[p] for p in perm[:ng]], dtype=float)
            vals.append(float(Q3.nn_ratio(g["S"], sub, gmed, gq)))
        s = sorted(vals)
        med20 = (s[9] + s[10]) / 2.0                 # 纯 Python 中位（20 值）
        full = float(gate[st]["nn_ratio"])
        out[st] = dict(
            n=n, ng=ng,
            full=full,                               # 全量口径（质量门原跑值）
            median20=round(med20, 4),
            min=round(s[0], 4),
            max=round(s[-1], 4),
            in_band=bool(s[0] >= BAND[0] and s[-1] <= BAND[1]),
            med_diff=round(abs(med20 - full), 4),
            nn_full_replay=round(float(g["nn"]), 3))  # 重放自证（应=门值，A1 同源）
    return out


def main():
    t0 = time.time()
    print("=" * 76)
    print(f"[nn_subsampling_check] NN 比行数敏感性复核（双层口径，总控裁定 2026-10-25）")
    print(f"  种子 seed_of(18)={SEED}；每风格 20 次子抽样至 ng=n−n//2 行；"
          f"门带 {BAND}（断言 A）；|median20−full|≤{MED_TOL}（断言 B，不过降格仅 A）")
    print("=" * 76)
    print("[1/3] 第一遍复核（重放生成 → 20 次子抽样 → NN 比族）...")
    r1 = run_once()
    print("[2/3] 第二遍复核（幂等 N2，P0 双跑守门）...")
    r2 = run_once()
    if r1 != r2:
        print("[!! N2 未过] 两遍结果不一致（P0 numpy 讹误或确定性破坏，停工上报）")
        return 1
    print("  [PASS] N2 双跑逐字段一致")

    print("[3/3] 断言 A（门带）/ B（中位偏差 ≤0.05）逐风格判定：")
    a_fail = [st for st, d in r1.items() if not d["in_band"]]
    b_fail = [st for st, d in r1.items() if d["med_diff"] > MED_TOL]
    print(f"  {'style':14s} {'n':>3s} {'ng':>3s} {'full':>7s} {'median20':>9s} "
          f"{'min':>7s} {'max':>7s} {'med_diff':>8s}  in_band")
    for st, d in r1.items():
        print(f"  {st:14s} {d['n']:3d} {d['ng']:3d} {d['full']:7.3f} {d['median20']:9.4f} "
              f"{d['min']:7.4f} {d['max']:7.4f} {d['med_diff']:8.4f}  {d['in_band']}")
    if a_fail:
        print("[!! A 未过] 子抽样 NN 出门带的风格: " + ", ".join(a_fail)
              + "（λ 门控判定受行数影响，停工上报）")
        return 1
    print(f"  [PASS] A：8 风格 20 次子抽样 NN 全部落在门带 {BAND} 内")
    worst = max(r1, key=lambda st: r1[st]["med_diff"])
    if b_fail:
        verdict = ("A_PASS_B_FAIL_DOWNGRADED_A_ONLY")
        print(f"  [B 未过→降格] 中位偏差 >{MED_TOL} 的风格: "
              + ", ".join(f"{st}(Δ={r1[st]['med_diff']:.4f})" for st in b_fail)
              + f"；按裁定第 2 条降格为仅断言 A，如实标注最大偏差："
              f"{worst} Δ={r1[worst]['med_diff']:.4f}（full={r1[worst]['full']:.3f} "
              f"vs median20={r1[worst]['median20']:.4f}）")
    else:
        verdict = "A_PASS_B_PASS"
        print(f"  [PASS] B：8 风格 |median20−full| 全部 ≤{MED_TOL}"
              f"（max={r1[worst]['med_diff']:.4f} @ {worst}）")

    if verdict == "A_PASS_B_PASS":
        conclusion = (f"8 风格（n≥12）生成侧子抽样至 ng=n−n//2 行共 20 次：NN 比全部"
                      f"落在质量门带 {BAND} 内（λ 门控判定不受行数影响），且 20 次子抽样"
                      f"中位与全量 NN 偏差 ≤{MED_TOL}（max={r1[worst]['med_diff']:.4f}@{worst}）"
                      "——单次子抽样的中位涨落系少行中位估计量的次序统计量噪声"
                      "（2026-10-25 裁定口径），互斥段 ng 行口径与质量门 n 行口径可比")
    else:
        conclusion = (f"8 风格（n≥12）生成侧子抽样至 ng=n−n//2 行共 20 次：NN 比全部"
                      f"落在质量门带 {BAND} 内（断言 A 过，λ 门控判定不受行数影响）；"
                      f"断言 B（中位偏差 ≤{MED_TOL}）未全过——最大偏差 {worst} "
                      f"Δ={r1[worst]['med_diff']:.4f}（full={r1[worst]['full']:.3f} vs "
                      f"median20={r1[worst]['median20']:.4f}），未过风格: "
                      + ", ".join(f"{st}({r1[st]['med_diff']:.4f})" for st in b_fail)
                      + "——按 2026-10-25 总控裁定降格为仅断言 A，负结果如实记档")

    payload = dict(
        spec=dict(
            purpose="NN 比对生成侧行数敏感性复核（v5.0 §1.2；互斥段 ng=n−n//2 行 vs 质量门 n 行）",
            ruling=("2026-10-25 总控裁定：原单次子抽样 |Δ|≤0.01 断言 7/8 风格未过"
                    "（归因=少行中位估计量次序统计量涨落，见 _probe_nn_diag.py），"
                    "改为双层口径——A 门带内（硬）/ B 中位偏差≤0.05（不过降格仅 A 并如实标注）"),
            generation="make_fidelity_table.replay_generation（rng=42 重放，A1 NN 指纹同源）",
            subsample="每风格独立 rng=default_rng(seed_of(18)=18042)，连续 20 次 perm(n) 前 "
                      "ng=n−n//2 行（纯 Python 取行，P0 备案）；中位=纯 Python 中位",
            nn_fn="q3_pipeline.nn_ratio(S, syn_sub, gmed, gq)（S=该风格全量真实谱）",
            gate_ref="工作/results/问题3_质量门覆盖.json nn_ratio（生成侧 n 行原跑值）",
            asserts=dict(A=f"20 次子抽样 NN 全部∈{BAND}：PASS",
                         B=(f"|median20−full|≤{MED_TOL}："
                            + ("PASS" if not b_fail else
                               f"FAIL（降格仅 A；未过: "
                               + ", ".join(b_fail) + "）")),
                         N2="整表双跑逐字段一致：PASS"),
            seed_table_row="实验号 18 = NN 子抽样（42+1000×18=18042）"),
        styles=r1,
        verdict=verdict,
        b_fail_styles=b_fail,
        worst_med_diff=dict(style=worst, med_diff=r1[worst]["med_diff"],
                            full=r1[worst]["full"], median20=r1[worst]["median20"]),
        conclusion=conclusion)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    back = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    assert back == payload, "写盘往返不一致"
    print(f"\n[written] {OUT_JSON}（verdict={verdict}，{time.time()-t0:.0f}s）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
