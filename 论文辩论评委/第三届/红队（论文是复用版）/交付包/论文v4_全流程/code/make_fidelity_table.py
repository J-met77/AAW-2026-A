# -*- coding: utf-8 -*-
"""make_fidelity_table.py —— 问题3《相关结构保真对照》表 v2 正式再生脚本
（论文 v4 修订 · 阶段 2；M5 规格 2026-10-25 冻结，D7 TDD 实现，D9 评审基线）

== M5 规格冻结（口径全文；实现须逐条对应，改动即漂移） =====================

[产物] 工作/results/问题3_相关结构保真对照.csv（覆写 v2；9 列 × 8 风格）
    列序：style, n, lam_used, nn_ratio, copula, indep, meannoise, real_halfsplit, real_self

[1. 生成样本 —— B 路线：用现行代码从固定种子重放 q3 生成段]
- 数据/分组：X = common.feature_space(d1)[0].values（250×231 规范特征空间）；
  groups = common.style_groups(d1)；
- 尺度参数：gmed / gq 按 q3_pipeline.main L145–148 口径冻结
  （gmed=全局中位数；IQR=Q75−Q25；零 IQR 列以中位 IQR 代尺度）；
- 随机流：rng = np.random.default_rng(42)（= q3_pipeline.SEED）；
- 重放循环：按 sorted(groups.items(), key=lambda kv: -len(kv[1])) 顺序对全部 22 风格
  依次 generate_style_tuned(S, lam_for(n), n, rng, gmed, gq)——与 q3 主循环同序消耗 rng；
- 入表风格：n≥12 的 8 风格（恰为排序前 8：Blond31/Tripel28/Strong ale18/Hoppy17/
  Stout-Porter13/Amber12/Brown12/Wheat12），syn 行数与质量门运行同源（=n）。

[2. 相关结构保真指标（语义：Spearman=平均秩的 Pearson，与 pandas/scipy 同约定）]
- 相关阵：spmat(M) = M 的 231×231 Spearman 相关阵（每列秩化一次，逐对 Pearson）；
- 元素级对照：elem_spear(A,B) = 两相关阵上三角（i<j）全体非 NaN 元素的 Spearman
  （NaN 成对剔除；对称阵上三角与 ~eye 全掩码严格等价——元素成对复制是秩的严格线性变换，
  实测两种掩码结果逐位一致）；
- copula = elem_spear(spmat(S), spmat(syn))。

[3. 基线两列 —— rng_b = np.random.default_rng(common.seed_of(15)) 单独重放 q3 基线段]
（遍历 sorted-by-n 前 8 风格；rng_b 独立于主 rng，单独重放即与原跑逐位一致）
- b1 = np.clip(copula_sample(S, 1.0, n, rng_b), S.min(0), S.max(0))        → indep
- b2 = np.clip(S.mean(0) + rng_b.standard_normal((n,231)) * noise,
               S.min(0), S.max(0))                                          → meannoise
  其中 noise = sqrt(diag(cov(S)).clip(min=1e-18))。

[4. real_halfsplit —— 真实谱内在参照]
- 每风格独立 rng = np.random.default_rng(2026)（独立于生成流的固定种子）；
- 20 次随机对半分裂：perm = rng.permutation(n)，A = S[perm[:n//2]]，B = S[perm[n//2:]]；
- 各次 elem_spear(spmat(A), spmat(B))，取 20 次中位 → real_halfsplit。

[5. real_self —— 原 real2real 列保留并更名（2026-10-25 用户拍板）]
- 语义：真实谱自比恒等参照（真实谱与自身相关阵对照，值恒 1.0）；
- 旧版该列名 real2real 曾被解读为生成谱对照，实为自比恒等（8 风格全 1.0）；
  v2 更名为 real_self 澄清语义，数值恒 1.0 不变。

[6. 舍入] copula / indep / meannoise / real_halfsplit / nn_ratio 均 3 位小数。

[断言（D7；任一不过 → 不写盘、退出码非 0，停工上报，不放宽）]
A1 NN 指纹：8 风格 round(nn_ratio,3) 与 工作/results/问题3_质量门覆盖.json 的
   nn_ratio（原跑已 round3）逐一相等——证明 rng 重放与 2026-10-24 原跑逐位一致；
A2 copula ∈ [0.20, 0.55] 且 8/8 风格 copula > 各自 real_halfsplit；
A3 indep 与 meannoise ∈ [−0.05, 0.05]（列独立 / 均值+对角噪声基线不保相关结构）；
A4 real_self 8 风格均 = 1.0；
A5 幂等：完整重放连跑两遍，两表逐元素相等（固定种子确定性）。

[P0 环境缺陷备案（2026-10-25 实测，D9 记录）—— 指标层为何用纯 Python 实现]
本机 numpy 2.5.4 / pandas 3.1.0 / scipy 1.18.1（Python 3.12.10, win64）存在
与分配历史相关的数值讹误（可复现实测）：
  (a) numpy 花式索引 gather 偶发取错行：同一 S、同一 perm，S[perm[15:]] 的
      sha256 在不同进程出现 14d7e29e… 与 8f135d8f… 两版，纯 Python 逐元素取行
      证明 8f13 版为真值（与逐元素对照全等）；
  (b) 小样本(≤16 行×231 列)相关阵计算被污染：同一 halves 的元素级 Spearman
      在不同进程稳定分为 0.333282（真值）与 0.770663（讹误）两营；
  (c) np.median 亦被污染：某进程 hv 列表面中位 0.5395 而 np.median 返回 0.590。
后果：试算底稿(_probe_fidelity_recompute.py)的中位数恰好落在真值营（20 值中位
对个别讹误分裂鲁棒），而本脚本首版 pandas corr 实现落入讹误营致 A2b 误报。
处置：①生成段保留 numpy（A1 NN 指纹 + A5 双跑守门：重放若被污染即拒绝写盘）；
②指标层（spmat/elem_spear/median/行 gather）全部纯 Python 实现（timsort 秩 +
Pearson，零 numpy 向量化排序/归约），经纯算术复算验证与试算预言逐位一致。
此项偏离 M5 规格字面（"pandas corr"）以保其冻结数值，已在 D9 评审与 M7 验收
中单列报备；根治需升级/更换 numpy 或换机复跑。

[v2 变更缘由与旧版存档]
- 旧版（6 列：style,n,copula,indep,meannoise,real2real）由树外原型脚本产出、
  主流水线重跑不产出（DG-B2 备案豁免件），且 real2real 列实为自比恒等；
- 旧版已永久存档于 基线/results/问题3_相关结构保真对照.csv（byte 级原样）+
  DG-B2备案_种子可复现性修复与预期差异.md（§四 对账豁免）；
- v2 由本脚本确定性再生；重放口径已经试算底稿
  论文v4_全流程/code/_probe_fidelity_recompute.py 验证（NN 指纹与质量门 JSON
  逐风格吻合）；
- _drift_check.py 豁免登记同步更新：该件自 EXEMPT_MISSING 移入 EXEMPT_DIFF，
  注记「由 论文v4_全流程/code/make_fidelity_table.py 再生（v2 重算，旧版存
  基线/results+DG-B2 备案）」。

[用法与退出码]
    python 论文v4_全流程/code/make_fidelity_table.py
        正式再生（重放×2 → 断言 A1–A5 → 覆写 CSV → 打印逐风格对照日志）；0=成功
    python 论文v4_全流程/code/make_fidelity_table.py --assert-selftest
        TDD 红证：以蓄意篡改的假表验证 A1–A5 断言确会触发（不重放、不写盘）
"""
import json
import sys
import warnings
from pathlib import Path

R = Path(r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0")
sys.path.insert(0, str(R / "工作" / "code" / "src"))

import numpy as np
import pandas as pd

try:  # feature_space 逐列插入触发的 pandas 碎片化警告与口径无关，抑制之以保日志可读
    from pandas.errors import PerformanceWarning
    warnings.filterwarnings("ignore", category=PerformanceWarning)
except Exception:
    pass

import common as C
import q3_pipeline as Q3

GATE_JSON = R / "工作" / "results" / "问题3_质量门覆盖.json"
OUT_CSV = R / "工作" / "results" / "问题3_相关结构保真对照.csv"   # 唯一写盘目标
OLD_CSV = R / "基线" / "results" / "问题3_相关结构保真对照.csv"   # 旧版存档（只读，对照日志用）
P = 231
COLS = ["style", "n", "lam_used", "nn_ratio", "copula",
        "indep", "meannoise", "real_halfsplit", "real_self"]


# ============================================================ 纯算术指标层
# P0 备案：本层零 numpy 向量化排序/归约（timsort + 纯浮点算术），抗本机 numpy 讹误。
def _to_rows(M):
    """numpy 2-D → list[list[float]]（逐元素读，不经向量化 gather）。"""
    return [[float(v) for v in row] for row in M]


def _avg_rank(xs):
    """平均秩（并列取均值）——Spearman=平均秩 Pearson 约定的秩化步。"""
    order = sorted(range(len(xs)), key=lambda i: xs[i])  # timsort，确定性
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        a = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = a
        i = j + 1
    return ranks


def _pearson(a, b):
    n = len(a)
    ma = sum(a) / n
    mb = sum(b) / n
    da = [x - ma for x in a]
    db = [y - mb for y in b]
    num = sum(x * y for x, y in zip(da, db))
    den = (sum(x * x for x in da) ** 0.5) * (sum(y * y for y in db) ** 0.5)
    return num / den if den > 0 else float("nan")


def _spearman_matrix(rows):
    """rows(list[list[float]]，n×231) → 231×231 Spearman 相关阵（纯 Python）。

    秩化每列一次（平均秩和恒为 n(n+1)/2，故列均值统一），逐对 Pearson；
    常数列（秩向量零方差）相关系数记 NaN，与 pandas/scipy 约定一致。
    """
    ranked = [_avg_rank(list(col)) for col in zip(*rows)]
    n = len(rows)
    mean = (n + 1) / 2.0  # 平均秩列均值（数学恒等，纯浮点下精确）
    dem = []
    for r in ranked:
        d = [x - mean for x in r]
        s = sum(x * x for x in d)
        dem.append((d, s ** 0.5) if s > 0 else (None, 0.0))
    mat = [[0.0] * P for _ in range(P)]
    for i in range(P):
        mat[i][i] = 1.0
        di, ei = dem[i]
        for j in range(i + 1, P):
            dj, ej = dem[j]
            if di is None or dj is None:
                v = float("nan")
            else:
                v = sum(x * y for x, y in zip(di, dj)) / (ei * ej)
            mat[i][j] = v
            mat[j][i] = v
    return mat


def _elem_spear(Ma, Mb):
    """两 231×231 相关阵的元素级 Spearman：上三角(i<j) 非 NaN 元素（成对剔除）。"""
    xs, ys = [], []
    for i in range(P):
        Mai, Mbi = Ma[i], Mb[i]
        for j in range(i + 1, P):
            a, b = Mai[j], Mbi[j]
            if a != a or b != b:  # NaN
                continue
            xs.append(a)
            ys.append(b)
    return _pearson(_avg_rank(xs), _avg_rank(ys))


def _median20(vals):
    """20 值中位（纯 Python；偶数个取中间两数均值）。"""
    s = sorted(vals)
    return (s[9] + s[10]) / 2.0


# ---------------------------------------------------------------- 重放
def replay():
    """完整重放（生成段+基线段 numpy+指纹守门 → 指标层纯算术）→ 9 列表。"""
    Xn, _ = C.feature_space()
    X = Xn.values
    d1, *_ = C.load_raw()
    groups = C.style_groups(d1)
    # gmed/gq：q3_pipeline.main L145–148 口径（冻结，勿改）
    gmed = np.median(X, 0)
    iqr = np.quantile(X, 0.75, 0) - np.quantile(X, 0.25, 0)
    pos = iqr[iqr > 1e-12]
    gq = np.where(iqr > 1e-12, iqr, np.median(pos) if len(pos) else 1.0)

    # 生成段重放（numpy；A1 NN 指纹证明与原跑逐位一致）：22 风格全跑同序消耗 rng
    rng = np.random.default_rng(Q3.SEED)
    gen = {}
    for st, idx in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        S = X[idx]
        n = len(idx)
        syn, r_nn, lam, _att, _tuned = Q3.generate_style_tuned(
            S, Q3.lam_for(n), n, rng, gmed, gq)
        if n >= 12:
            gen[st] = dict(S=S, n=n, syn=syn, nn=r_nn, lam=lam)

    # 基线段重放：rng_b = seed_of(15) 单独流，sorted-by-n 前 8 风格（规格 §3）
    rng_b = np.random.default_rng(C.seed_of(15))
    base = {}
    for st in sorted(groups, key=lambda s: -len(groups[s]))[:8]:
        S = X[groups[st]]
        n = len(S)
        b1 = np.clip(Q3.copula_sample(S, 1.0, n, rng_b), S.min(0), S.max(0))  # 列独立
        noise = np.sqrt(np.diag(np.cov(S, rowvar=False)).clip(min=1e-18))     # 均值+对角噪声
        b2 = np.clip(S.mean(0)[None, :] + rng_b.standard_normal((n, P)) * noise[None, :],
                     S.min(0), S.max(0))
        base[st] = (b1, b2)

    # 指标层（纯算术；行集经逐元素转换，不经 numpy gather）
    rows = []
    for st, g in gen.items():  # dict 保序 = sorted-by-n 序
        S_rows = _to_rows(g["S"])
        MS = _spearman_matrix(S_rows)
        cop = _elem_spear(MS, _spearman_matrix(_to_rows(g["syn"])))
        b1, b2 = base[st]
        ind = _elem_spear(MS, _spearman_matrix(_to_rows(b1)))
        mns = _elem_spear(MS, _spearman_matrix(_to_rows(b2)))
        # 对半分裂参照：每风格独立种子 2026，行集纯取（防 gather 讹误）
        rr = np.random.default_rng(2026)
        n = g["n"]
        hv = []
        for _ in range(20):
            perm = rr.permutation(n)
            A = [S_rows[p] for p in perm[: n // 2]]
            B = [S_rows[p] for p in perm[n // 2:]]
            hv.append(_elem_spear(_spearman_matrix(A), _spearman_matrix(B)))
        rows.append(dict(
            style=st, n=n, lam_used=g["lam"], nn_ratio=round(g["nn"], 3),
            copula=round(cop, 3), indep=round(ind, 3), meannoise=round(mns, 3),
            real_halfsplit=round(_median20(hv), 3),
            real_self=1.0))  # 规格 §5：自比恒等参照，恒 1.0
    return pd.DataFrame(rows)[COLS]


# ---------------------------------------------------------------- 断言（D7）
def assert_nn_fingerprint(df, gate):
    """A1：重放 NN 比指纹与质量门 JSON 逐风格相等（重放正确性的充分证据）。"""
    bad = []
    for st, nn in zip(df["style"], df["nn_ratio"]):
        want = float(gate[st]["nn_ratio"])  # JSON 存的即原跑 round3 值
        if round(float(nn), 3) != want:
            bad.append(f"{st}: 重放 {round(float(nn), 3)} vs 质量门 {want}")
    if bad:
        raise AssertionError(
            "[A1 未过] NN 指纹与 问题3_质量门覆盖.json 不吻合（rng 重放口径漂移？）:\n  "
            + "\n  ".join(bad))


def assert_ranges(df):
    """A2/A3/A4：copula 区间与半分裂优越性；基线列零带；real_self 恒等。"""
    bad = []
    for r in df.itertuples():
        if not (0.20 <= r.copula <= 0.55):
            bad.append(f"[A2a] {r.style}: copula={r.copula} 出 [0.20,0.55]")
        if not (r.copula > r.real_halfsplit):
            bad.append(f"[A2b] {r.style}: copula={r.copula} ≤ real_halfsplit={r.real_halfsplit}")
        if not (-0.05 <= r.indep <= 0.05):
            bad.append(f"[A3] {r.style}: indep={r.indep} 出 [-0.05,0.05]")
        if not (-0.05 <= r.meannoise <= 0.05):
            bad.append(f"[A3] {r.style}: meannoise={r.meannoise} 出 [-0.05,0.05]")
        if r.real_self != 1.0:
            bad.append(f"[A4] {r.style}: real_self={r.real_self} ≠ 1.0")
    if bad:
        raise AssertionError("断言未过:\n  " + "\n  ".join(bad))


def assert_idempotent(df1, df2):
    """A5：两遍完整重放输出逐元素一致。"""
    if not df1.equals(df2):
        diff = df1.astype(str) != df2.astype(str)
        raise AssertionError(
            "[A5 未过] 两遍重放输出不一致（种子确定性被破坏？）:\n"
            + df1.loc[diff.any(axis=1)].to_string(index=False))


# ------------------------------------------------- TDD 红证夹具（仅 selftest 用）
# 试算底稿已验证且经纯算术复核的口径真值（2026-10-25）作假表夹具；
# 仅用于证明断言有牙齿（会触发），不进入正式重放路径。
SELFTEST_FIXTURE = [
    # style, n, lam, nn_ratio(=质量门 JSON), copula, indep, meannoise, real_halfsplit
    ("Blond", 31, 0.5, 1.038, 0.523, 0.004, -0.003, 0.365),
    ("Tripel", 28, 0.5, 0.932, 0.523, -0.002, -0.009, 0.291),
    ("Strong ale", 18, 0.5, 0.830, 0.413, 0.001, -0.001, 0.180),
    ("Hoppy", 17, 0.5, 0.790, 0.474, 0.007, 0.008, 0.234),
    ("Stout/Porter", 13, 0.7, 0.945, 0.275, -0.002, -0.004, 0.195),
    ("Amber", 12, 0.7, 0.871, 0.300, 0.003, 0.006, 0.141),
    ("Brown", 12, 0.7, 0.756, 0.230, 0.001, -0.004, 0.125),
    ("Wheat", 12, 0.7, 0.937, 0.239, -0.004, 0.003, 0.133),
]


def _fixture():
    return pd.DataFrame(
        [dict(zip(COLS[:8], f[:8]), real_self=1.0) for f in SELFTEST_FIXTURE])[COLS]


def selftest():
    """TDD 红证：逐条蓄意破坏假表，验证 A1–A5 断言确会触发；未篡改夹具须全绿。"""
    print("[selftest] TDD 红证：验证断言对篡改必触发（不重放、不写盘）")
    gate = {f[0]: {"nn_ratio": f[3]} for f in SELFTEST_FIXTURE}
    fired = []

    def must_fail(name, fn):
        try:
            fn()
        except AssertionError:
            fired.append(name)
            print(f"  [RED OK ] {name}: 断言如期触发")
            return
        raise SystemExit(f"[红证失败] {name}: 篡改未被断言捕获（断言无效！）")

    d = _fixture(); d.loc[d["style"] == "Brown", "nn_ratio"] = 0.001
    must_fail("A1  nn_ratio 指纹篡改", lambda: assert_nn_fingerprint(d, gate))
    d = _fixture(); d.loc[d["style"] == "Wheat", "copula"] = 0.10
    must_fail("A2a copula 出下界", lambda: assert_ranges(d))
    d = _fixture()
    hs = float(d.loc[d["style"] == "Blond", "real_halfsplit"].iloc[0])
    d.loc[d["style"] == "Blond", "copula"] = hs - 0.01
    must_fail("A2b copula ≤ 半分裂参照", lambda: assert_ranges(d))
    d = _fixture(); d.loc[d["style"] == "Tripel", "indep"] = 0.2
    must_fail("A3  indep 出零带", lambda: assert_ranges(d))
    d = _fixture(); d.loc[d["style"] == "Hoppy", "meannoise"] = -0.3
    must_fail("A3  meannoise 出零带", lambda: assert_ranges(d))
    d = _fixture(); d.loc[d["style"] == "Amber", "real_self"] = 0.5
    must_fail("A4  real_self ≠ 1.0", lambda: assert_ranges(d))
    d2 = _fixture(); d2.loc[d2["style"] == "Stout/Porter", "copula"] = 0.276
    must_fail("A5  两遍输出不一致", lambda: assert_idempotent(_fixture(), d2))
    # 未篡改夹具须全过（防"断言永假"假绿）
    assert_nn_fingerprint(_fixture(), gate)
    assert_ranges(_fixture())
    assert_idempotent(_fixture(), _fixture())
    print(f"  [GREEN OK] 未篡改夹具全过；红证 {len(fired)}/7 如期触发")
    return 0


# ---------------------------------------------------------------- 主流程
def main():
    print("=" * 76)
    print("[make_fidelity_table v2] M5 规格再生：完整重放 → 断言 A1–A5 → 覆写唯一目标")
    print("  指标层=纯算术（P0 备案：本机 numpy 讹误，见 docstring）；生成段=指纹守门")
    print("=" * 76)
    gate = json.loads(GATE_JSON.read_text(encoding="utf-8"))
    old = pd.read_csv(OLD_CSV, encoding="utf-8-sig").set_index("style")  # 只读对照
    try:
        print("[1/4] 第一遍完整重放（rng=42 生成 + rng_b=seed_of(15) 基线 + 半分裂 2026）...")
        df1 = replay()
        print("[2/4] 断言 A1（NN 指纹）/A2（copula 区间+优越性）/A3（基线零带）/A4（恒等）...")
        assert_nn_fingerprint(df1, gate)
        assert_ranges(df1)
        print("[3/4] 第二遍完整重放（幂等 A5）...")
        df2 = replay()
        assert_idempotent(df1, df2)
        print("[4/4] 全部断言通过 → 写盘:", OUT_CSV)
        df1.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
        back = pd.read_csv(OUT_CSV, encoding="utf-8-sig")  # 写盘往返复核
        assert list(back.columns) == COLS and back.astype(str).equals(df1.astype(str)), \
            "写盘往返不一致"
    except AssertionError as e:
        print("[!!] " + str(e), file=sys.stderr)
        print("[!!] 断言未过：不写盘退出（口径漂移须停工上报，不放宽断言迁就）", file=sys.stderr)
        return 1

    # 逐风格对照日志（旧=基线存档 v1，新=本次 v2）
    print("\n[对照日志] 旧=基线/results v1（原型脚本产物，存档）；新=本次 v2（种子重放）")
    hdr = (f"{'style':14s} {'n':>3s} {'λ':>4s} {'NN(重放=门)':>11s} "
           f"{'cop新':>6s} {'cop旧':>6s} {'半分裂':>6s} {'新-旧':>6s} "
           f"{'ind新':>6s} {'ind旧':>6s} {'mns新':>6s} {'mns旧':>6s} {'self':>5s}")
    print(hdr)
    for r in df1.itertuples():
        oc = float(old.loc[r.style, "copula"])
        print(f"{r.style:14s} {r.n:3d} {r.lam_used:4.1f} {r.nn_ratio:11.3f} "
              f"{r.copula:6.3f} {oc:6.3f} {r.real_halfsplit:6.3f} {r.copula - oc:+6.3f} "
              f"{r.indep:+6.3f} {float(old.loc[r.style, 'indep']):+6.3f} "
              f"{r.meannoise:+6.3f} {float(old.loc[r.style, 'meannoise']):+6.3f} "
              f"{r.real_self:5.1f}")
    print(f"\n[DONE] copula 新区间 [{df1.copula.min():.3f}, {df1.copula.max():.3f}]，"
          f"8/8 高于各自半分裂参照；indep∈[{df1.indep.min():+.3f},{df1.indep.max():+.3f}] "
          f"meannoise∈[{df1.meannoise.min():+.3f},{df1.meannoise.max():+.3f}]；"
          f"输出 {len(df1)} 行 × {len(df1.columns)} 列")
    return 0


if __name__ == "__main__":
    if "--assert-selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
