# -*- coding: utf-8 -*-
"""仲裁员甲·定向复算（≤5分钟，不重跑管线）
用途：
  A. 自证护栏：scipy 指标层复算交付全量口径 copula/indep/meannoise（8风格）
     与互斥口径 copula_heldout（生成流 20261025）+ halfsplit_paired，
     须与交付 问题3_相关结构保真对照.csv 逐值（round3）相符，否则中止。
  B. #1 补算：互斥口径（A半估参、B半评估、分裂流 2026 与交付配对一致）下的
     列独立基线（λ=1）与均值+对角噪声基线的 elem_spear 值——交付包内无此计算。
  C. #4 复测：互斥 copula 换生成流种子（2027、31337）后的量级与 wins——
     交付包内无换种子复测落盘件，红方主张"换种子复测同量级"静态无解。
随机流登记（本复算自选、与交付流无冲突）：
  基线互斥生成流 default_rng(1515)（按 sorted-by-n 8 风格序消耗）；
  copula 换种子复测生成流 default_rng(2027)、default_rng(31337)；
  分裂流一律 default_rng(2026)（与交付参照列同种子同分裂，配对口径不变）。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ORIG = Path(r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0")
sys.path.insert(0, str(ORIG / "工作" / "code" / "src"))
import common as C           # noqa: E402
import q3_pipeline as Q3     # noqa: E402

PKG_CSV = Path(r"C:\Users\21732\Desktop\论文辩论评委\第四届\红队\附件解包\results"
               r"\问题3_相关结构保真对照.csv")
LAM = {"Blond": 0.5, "Tripel": 0.5, "Strong ale": 0.5, "Hoppy": 0.5,
       "Stout/Porter": 0.7, "Amber": 0.7, "Brown": 0.7, "Wheat": 0.7}
SEED_SPLIT = 2026  # 与交付一致（配对）


def spmat(M):
    return stats.spearmanr(M, axis=0).statistic


def elem_spear(A, B):
    iu = np.triu_indices(A.shape[0], 1)
    a, b = A[iu], B[iu]
    ok = np.isfinite(a) & np.isfinite(b)
    return stats.spearmanr(a[ok], b[ok]).statistic


def median20(v):
    s = sorted(v)
    return (s[9] + s[10]) / 2.0


def build_gen():
    """与 make_fidelity_table.replay_generation 同口径：SEED=42 重放，取 n>=12 的 8 风格。"""
    Xn, _ = C.feature_space()
    X = Xn.values
    d1, *_ = C.load_raw()
    groups = C.style_groups(d1)
    gmed = np.median(X, 0)
    iqr = np.quantile(X, 0.75, 0) - np.quantile(X, 0.25, 0)
    pos = iqr[iqr > 1e-12]
    gq = np.where(iqr > 1e-12, iqr, np.median(pos) if len(pos) else 1.0)
    rng = np.random.default_rng(Q3.SEED)
    gen = {}
    for st, idx in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        S = X[idx]
        n = len(idx)
        syn, r_nn, lam, _att, _tuned = Q3.generate_style_tuned(
            S, Q3.lam_for(n), n, rng, gmed, gq)
        if n >= 12:
            gen[st] = dict(S=S, n=n, syn=syn, nn=r_nn, lam=lam)
    return gen, gmed, gq


def splits(S, n):
    """分裂流 2026 → 20 个 (A, B) 对半分裂（与交付同种子同分裂）。"""
    rm = np.random.default_rng(SEED_SPLIT)
    out = []
    for _ in range(20):
        perm = rm.permutation(n)
        out.append((S[perm[: n // 2]], S[perm[n // 2:]]))
    return out


def mutual(kind, gen, gmed, gq, seed_gen):
    """互斥口径：A 半估参生成 len(B) 行，对 B 半相关阵评估。
    kind: 'copula' | 'indep' | 'meannoise'。返回(中位, wins, paired中位)。"""
    rng_gen = np.random.default_rng(seed_gen)
    cops, refs = [], []
    for st, g in gen.items():
        pass  # 占位（保持 rng_gen 消耗序与风格循环一致的结构在下方实现）
    # 重新按风格序单流消耗（与交付 r01 同款：整个实验共用一个生成流）
    rng_gen = np.random.default_rng(seed_gen)
    cops, refs = [], []
    st_med, st_ref, st_win = {}, {}, {}
    for st, g in gen.items():
        S, n, lam = g["S"], g["n"], g["lam"]
        cops_st, refs_st = [], []
        for A, B in splits(S, n):
            if kind == "copula":
                syn = Q3.generate_style_tuned(A, lam, len(B), rng_gen, gmed, gq)[0]
            elif kind == "indep":
                syn = np.clip(Q3.copula_sample(A, 1.0, len(B), rng_gen),
                              A.min(0), A.max(0))
            else:  # meannoise
                noise = np.sqrt(np.diag(np.cov(A, rowvar=False)).clip(min=1e-18))
                syn = np.clip(A.mean(0)[None, :]
                              + rng_gen.standard_normal((len(B), S.shape[1])) * noise[None, :],
                              A.min(0), A.max(0))
            cops_st.append(elem_spear(spmat(B), spmat(syn)))
            refs_st.append(elem_spear(spmat(A), spmat(B)))
        st_med[st] = round(median20(cops_st), 3)
        st_ref[st] = round(median20(refs_st), 3)
        st_win[st] = sum(c > f for c, f in zip(cops_st, refs_st))
    return st_med, st_ref, st_win


def main():
    deliv = pd.read_csv(PKG_CSV, encoding="utf-8-sig").set_index("style")
    gen, gmed, gq = build_gen()

    # ---- A. 自证护栏 1：全量口径 copula / indep / meannoise（rng_b=seed_of(15) 单独流）----
    rng_b = np.random.default_rng(C.seed_of(15))
    bad = []
    print("[自证1] 全量口径 copula/indep/meannoise（应与交付 9 列逐值相符）")
    for st, g in gen.items():
        S, n = g["S"], g["n"]
        b1 = np.clip(Q3.copula_sample(S, 1.0, n, rng_b), S.min(0), S.max(0))
        noise = np.sqrt(np.diag(np.cov(S, rowvar=False)).clip(min=1e-18))
        b2 = np.clip(S.mean(0)[None, :]
                     + rng_b.standard_normal((n, S.shape[1])) * noise[None, :],
                     S.min(0), S.max(0))
        cop = round(elem_spear(spmat(S), spmat(g["syn"])), 3)
        ind = round(elem_spear(spmat(S), spmat(b1)), 3)
        mns = round(elem_spear(spmat(S), spmat(b2)), 3)
        line = (f"  {st:14s} copula {cop:+.3f}/{deliv.loc[st,'copula']:+.3f}"
                f"  indep {ind:+.3f}/{deliv.loc[st,'indep']:+.3f}"
                f"  mns {mns:+.3f}/{deliv.loc[st,'meannoise']:+.3f}")
        okk = (cop == deliv.loc[st, "copula"] and ind == deliv.loc[st, "indep"]
               and mns == deliv.loc[st, "meannoise"])
        bad += [] if okk else [line]
        print(line + ("" if okk else "  <-- 不符"))
    if bad:
        print("[中止] 全量口径自证未过，本进程指标层不可信，不输出复算结论")
        return 1

    # ---- A. 自证护栏 2：互斥口径 copula_heldout（生成流 20261025）与 halfsplit_paired ----
    med, ref, win = mutual("copula", gen, gmed, gq, 20261025)
    print("\n[自证2] 互斥 copula_heldout（生成流 20261025，应与交付逐值相符）+ wins")
    bad = []
    for st in gen:
        line = (f"  {st:14s} heldout {med[st]:+.3f}/{deliv.loc[st,'copula_heldout']:+.3f}"
                f"  paired {ref[st]:+.3f}/{deliv.loc[st,'halfsplit_paired']:+.3f}"
                f"  wins {win[st]}/20")
        okk = (med[st] == deliv.loc[st, "copula_heldout"]
               and ref[st] == deliv.loc[st, "halfsplit_paired"])
        bad += [] if okk else [line]
        print(line + ("" if okk else "  <-- 不符"))
    if bad:
        print("[中止] 互斥口径自证未过（分裂流或指标层漂移），不输出复算结论")
        return 1

    # ---- B. #1 补算：互斥口径两基线（分裂流 2026 配对；生成流 1515 本复算自选）----
    for kind in ("indep", "meannoise"):
        med, ref, _ = mutual(kind, gen, gmed, gq, 1515)
        vals = [med[st] for st in gen]
        print(f"\n[B·#1] 互斥口径基线 {kind}（A半估参、B半评估、20 次中位；生成流 1515）")
        for st in gen:
            print(f"  {st:14s} {med[st]:+.3f}   (paired_ref {ref[st]:.3f})")
        print(f"  => 区间 [{min(vals):+.3f}, {max(vals):+.3f}]")

    # ---- C. #4 复测：换生成流种子 2027 / 31337 ----
    for seed in (2027, 31337):
        med, ref, win = mutual("copula", gen, gmed, gq, seed)
        vals = [med[st] for st in gen]
        wtot = sum(win.values())
        print(f"\n[C·#4] 互斥 copula 换生成流种子 {seed}（分裂流仍 2026）")
        for st in gen:
            print(f"  {st:14s} heldout {med[st]:+.3f}  paired {ref[st]:.3f}  wins {win[st]}/20")
        print(f"  => 区间 [{min(vals):+.3f}, {max(vals):+.3f}]，全部>0："
              f"{all(v > 0 for v in vals)}，全部<paired："
              f"{all(med[st] < ref[st] for st in gen)}，wins 合计 {wtot}/160")
    print("\n[完成] 双自证护栏均过，以上复算结论可用")
    return 0


if __name__ == "__main__":
    sys.exit(main())
