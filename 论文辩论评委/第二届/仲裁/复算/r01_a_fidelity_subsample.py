# -*- coding: utf-8 -*-
"""复算#1a（争议1延伸）+ #2 A侧准备（争议2）。

动机（争议#1a）：A交付包不含原始22×1000生成谱（results仅画像/迁移谱），
A的保真值0.9308是否由"生成侧1000行 vs 真实侧ng行"的口径主导，需将生成侧
子抽样至ng行×100次取中位后用A自己的corr_fidelity重评。生成谱按A的q3_pipeline
确定性代码路径（seed_of(31,si)逐风格）原样再生，并先对照交付落盘件
（质量门JSON的NN比、保真CSV的元素级Spearman）逐值验证再生保真性。

运行：python r01_a_fidelity_subsample.py   （输出至 stdout，另存 r01_output.txt）
"""
import os, sys, json, time

T0 = time.time()
SB = r"C:\Users\21732\Desktop\论文辩论评委\第二届\仲裁\复算\sbA"
os.environ["MATHORCUP_SB_ROOT"] = SB
sys.path.insert(0, r"C:\Users\21732\Desktop\论文辩论评委\第二届\蓝队专用\交付包\code\src")

import numpy as np
import pandas as pd
import common
import q3_pipeline as q3

assert common._SB == SB, common._SB
# 落盘件对账基准=交付包 results（沙箱不复制 results，直接指向）
common.RESULTS = r"C:\Users\21732\Desktop\论文辩论评委\第二届\蓝队专用\交付包\results"

d1, d4, *_ = common.load_raw()
dims = common.sensory_dims()
Xn, Xc = common.feature_space()
groups = common.style_groups()
style_order = sorted(groups)

# R24 派生列映射（与 run() 相同的拟合步）
members = q3.load_derived_members(os.path.join(common.DERIVED, "中间档", "派生列成员清单.csv"))
fit = q3.fit_derived_map(Xn, members)
print("[r01] 派生列R2:", {k: round(v, 4) for k, v in fit["r2"].items()})

# 交付落盘件（对账基准）
gates_deliv = json.load(open(os.path.join(common.RESULTS, "问题3_质量门覆盖.json"), encoding="utf-8"))
fid_deliv = pd.read_csv(os.path.join(common.RESULTS, "问题3_相关结构保真对照.csv"), encoding="utf-8-sig")
fid_map = {(r["风格"], r["对照"]): r["元素级Spearman"] for _, r in fid_deliv.iterrows()}

N_GEN = 1000
sub_rng_master = np.random.default_rng(20261025)  # 子抽样种子（仲裁自设，仅用于行抽样）

gen_store = {}      # style -> ndarray(1000,231)
rows = []
fid_full, fid_sub = {}, {}
nn_full_A = {}
for si, style in enumerate(style_order):
    real = Xn.iloc[groups[style]]
    rng = np.random.default_rng(q3.seed_of(31, si))          # 与 run() 同种子流
    model = q3.fit_copula(real)
    sampler = (lambda k, _m=model, _r=rng: q3.draw_copula(_m, k, _r))
    gen, exhausted = q3.rejection_resample(sampler(N_GEN), real, rng, sampler)
    gen = q3.rebuild_derived(gen, fit)
    gen_store[style] = gen.to_numpy(dtype=float)

    # --- 再生验证 1：质量门 NN 比（A实现：风格IQR尺度、真实侧LOO） ---
    iqr = q3.column_iqr(real)
    nn_val = q3.nn_ratio(gen, real, iqr)
    nn_full_A[style] = nn_val
    nn_deliv = gates_deliv[style]["NN比"]
    ok_nn = abs(nn_val - nn_deliv) < 1e-9

    # --- 再生验证 2：全量1000行保真值 ---
    f_full = q3.corr_fidelity(gen, real)
    f_deliv = fid_map[(style, "生成vs真实")]
    ok_fid = abs(f_full - f_deliv) < 1e-9

    # --- #1a：子抽样至 ng 行 × 100 次取中位（A自己的corr_fidelity） ---
    ng = len(groups[style])
    vals = np.empty(100)
    for rep in range(100):
        take = sub_rng_master.choice(N_GEN, size=ng, replace=False)
        sub = pd.DataFrame(gen_store[style][take], columns=gen.columns)
        vals[rep] = q3.corr_fidelity(sub, real)
    fid_sub[style] = float(np.median(vals))
    fid_full[style] = float(f_full)
    rows.append(dict(style=style, n=ng, nn_regen=nn_val, nn_deliv=nn_deliv,
                     nn_match=ok_nn, fid_regen=f_full, fid_deliv=f_deliv,
                     fid_match=ok_fid, fid_sub100_median=fid_sub[style]))

df = pd.DataFrame(rows)
pd.set_option("display.width", 200)
print("\n[r01] 逐风格：再生验证与子抽样结果")
print(df.to_string(index=False,
                   formatters={"nn_regen": "{:.4f}".format, "nn_deliv": "{:.4f}".format,
                               "fid_regen": "{:.4f}".format, "fid_deliv": "{:.4f}".format,
                               "fid_sub100_median": "{:.4f}".format}))

gen_vals = df["fid_sub100_median"].to_numpy()
print("\n[r01] #1a 汇总：")
print("  22风格 全量1000行保真中位  =", float(np.median(df['fid_regen'].to_numpy())))
print("  22风格 子抽样ng行×100中位 的中位 =", float(np.median(gen_vals)))
print("  22风格 子抽样ng行×100中位 的范围 = [", float(gen_vals.min()), ",", float(gen_vals.max()), "]")
print("  Tripel: 全量 =", fid_full["Tripel"], " 子抽样中位 =", fid_sub["Tripel"])
print("  再生验证：NN逐风格全对 =", bool(df['nn_match'].all()),
      " 保真逐风格全对 =", bool(df['fid_match'].all()))

# 保存生成谱（供 r02 NN互套复用）
np.savez_compressed(os.path.join(os.path.dirname(os.path.abspath(__file__)), "r01_genA.npz"),
                    **{st.replace("/", "_"): arr for st, arr in gen_store.items()})
json.dump({"fid_full": fid_full, "fid_sub_median": fid_sub, "nn_full_A": nn_full_A},
          open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "r01_results.json"), "w",
               encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"\n[r01] 用时 {time.time()-T0:.1f}s")
