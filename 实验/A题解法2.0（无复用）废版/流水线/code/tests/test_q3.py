# -*- coding: utf-8 -*-
"""D7 问题3 单元测试（先红后绿，按 seam 逐循环增写）。

seam 清单（交办单确认）：copula 采样边际保形、nn_ratio 口径、MMD 置换 p、
约束筛选与投影精修。另含 D9 集成前修复回归：画像段三锚标定（P1-7），
经公共入口 build_profile_block 验证行为，数据层边界以合成口径注入。
运行：python -m unittest tests.test_q3 -v   （在 流水线\code 目录下）
"""
import sys
import tempfile
import unittest
from math import log10
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR / "src"))

import q3_pipeline as q3  # noqa: E402


class TestCopulaMarginalConformity(unittest.TestCase):
    """风格条件 Gaussian copula（规格 §5.1）：
    秩→正态得分→收缩相关 Σ_λ→Cholesky 采样→Φ→clip[0.5/n,1−0.5/n]
    →经验分位反变换（步进逆 CDF，边际**精确保形**）。
    """

    def _toy_data(self, n=30, seed=7):
        rng = np.random.default_rng(seed)
        base = rng.normal(0, 1, n)
        X = np.column_stack([
            base,                      # 完全相关对
            base * 2 + 0.1,
            rng.normal(5, 2, n),       # 独立列
            rng.normal(-3, 0.5, n),
        ])
        return X

    def test_sample_values_within_observed_support(self):
        X = self._toy_data()
        fit = q3.fit_copula(X, lam=0.7)
        S = q3.sample_copula(fit, n_samples=200, rng=np.random.default_rng(42))
        self.assertEqual(S.shape, (200, 4))
        for j in range(4):
            observed = set(np.round(X[:, j], 12).tolist())
            sampled = set(np.round(S[:, j], 12).tolist())
            self.assertTrue(
                sampled.issubset(observed),
                f"列 {j} 出现观测值域之外的值（边际未保形）",
            )

    def test_dependence_survives_shrinkage(self):
        """λ 收缩后仍保留相关方向：前两列（数据内秩相关=1.0）采样 Spearman 显著为正。
        阈值取 0.3：n=30 步进逆变换仅 30 个支撑点，离散化噪声下 0.44 即强正相关。"""
        from scipy.stats import spearmanr
        X = self._toy_data()
        fit = q3.fit_copula(X, lam=0.5)
        S = q3.sample_copula(fit, n_samples=500, rng=np.random.default_rng(42))
        rho, _ = spearmanr(S[:, 0], S[:, 1])
        self.assertGreater(rho, 0.3)

    def test_full_independence_lam_one(self):
        """λ→1 时退化为列独立采样：相关性被摧毁。"""
        from scipy.stats import spearmanr
        X = self._toy_data()
        fit = q3.fit_copula(X, lam=1.0)
        S = q3.sample_copula(fit, n_samples=500, rng=np.random.default_rng(42))
        rho, _ = spearmanr(S[:, 0], S[:, 1])
        self.assertLess(abs(rho), 0.2)

    def test_deterministic_same_rng(self):
        X = self._toy_data()
        fit = q3.fit_copula(X, lam=0.7)
        a = q3.sample_copula(fit, 50, np.random.default_rng(1))
        b = q3.sample_copula(fit, 50, np.random.default_rng(1))
        self.assertTrue(np.array_equal(a, b))

    def test_lambda_tier_by_n(self):
        """λ 分档（规格 §5.1）：n≥15→0.5、10–14→0.7、<10→0.85。"""
        self.assertEqual(q3.lambda_for_n(15), 0.5)
        self.assertEqual(q3.lambda_for_n(31), 0.5)
        self.assertEqual(q3.lambda_for_n(10), 0.7)
        self.assertEqual(q3.lambda_for_n(14), 0.7)
        self.assertEqual(q3.lambda_for_n(9), 0.85)
        self.assertEqual(q3.lambda_for_n(3), 0.85)


class TestNNRatioIQR(unittest.TestCase):
    """NN 判别比 IQR 尺度口径（规格 §5.2）：
    逐列 (x−风格中位)/IQR 归一；d_real=真实样本互 NN 距离中位（排除自身）；
    ratio = median(d_min(synth→real)) / d_real。

    手算样例（p=1）：real=[0,2,4,6] → 中位=3、IQR=4.5−1.5=3 →
    归一 real=[−1,−1/3,1/3,1]，互 NN 距离全部 2/3 → d_real=2/3。
      synth=[1,5]   → 归一 [−2/3,2/3] → d_min 均 1/3 → ratio=(1/3)/(2/3)=0.5
      synth=[[100]] → 归一 97/3 → 距最近 real（归一 1）距离 94/3
                      → ratio=(94/3)/(2/3)=47.0
      synth=[0]     → 与真实点重合 → d_min=0 → ratio=0.0
    """

    REAL = np.array([[0.0], [2.0], [4.0], [6.0]])

    def test_between_support_ratio_half(self):
        synth = np.array([[1.0], [5.0]])
        self.assertAlmostEqual(q3.nn_ratio_iqr(self.REAL, synth), 0.5, places=12)

    def test_far_samples_ratio_47(self):
        synth = np.array([[100.0]])
        self.assertAlmostEqual(q3.nn_ratio_iqr(self.REAL, synth), 47.0, places=10)

    def test_on_support_ratio_zero(self):
        synth = np.array([[0.0]])
        self.assertAlmostEqual(q3.nn_ratio_iqr(self.REAL, synth), 0.0, places=12)

    def test_iqr_zero_falls_back_to_std(self):
        """IQR=0（常数列）回退列 std；std 亦 0 则该列尺度=1（不产生 NaN/inf）。

        手算：col1=[5,7,9] 中位 7、IQR=2 → 归一 real=[0,−1],[0,0],[0,1]、
        synth=[0,−0.5] → d_min=0.5；d_real=1 → ratio=0.5。
        """
        real = np.array([[1.0, 5.0], [1.0, 7.0], [1.0, 9.0]])
        synth = np.array([[1.0, 6.0]])
        r = q3.nn_ratio_iqr(real, synth)
        self.assertTrue(np.isfinite(r))
        self.assertAlmostEqual(r, 0.5, places=12)

    def test_multicolumn_midpoint(self):
        """两维格点（归一 [−1,1]^2、d_real=2）：合成点取边中点 → d_min=1 → ratio=0.5。"""
        real = np.array([[0.0, 0.0], [2.0, 0.0], [0.0, 2.0], [2.0, 2.0]])
        synth = np.array([[1.0, 0.0], [1.0, 2.0]])
        self.assertAlmostEqual(q3.nn_ratio_iqr(real, synth), 0.5, places=12)


class TestMMDPermP(unittest.TestCase):
    """MMD 置换检验（规格 §5.4）：RBF 核带宽=1/中位成对平方距、
    n_perm 次置换、p=(cnt+1)/(n_perm+1)。"""

    def test_same_distribution_p_not_small(self):
        rng = np.random.default_rng(0)
        real = rng.normal(0, 1, (40, 6))
        synth = rng.normal(0, 1, (40, 6))
        mmd2, p = q3.mmd_perm_p(real, synth, n_perm=199, rng=np.random.default_rng(1))
        self.assertGreaterEqual(p, 0.05)
        # MMD² 无偏估计期望为 0，有限样本可微负：同分布应接近 0（远分布臂为大值）
        self.assertLess(abs(mmd2), 0.5)

    def test_far_distribution_p_minimal(self):
        rng = np.random.default_rng(0)
        real = rng.normal(0, 1, (40, 6))
        synth = rng.normal(50, 1, (40, 6))
        mmd2, p = q3.mmd_perm_p(real, synth, n_perm=199, rng=np.random.default_rng(1))
        self.assertAlmostEqual(p, 1.0 / 200, places=12)  # cnt=0 → (0+1)/(199+1)

    def test_p_in_valid_range_and_formula(self):
        rng = np.random.default_rng(0)
        real = rng.normal(0, 0.5, (15, 3))
        synth = rng.normal(0.8, 0.5, (25, 3))
        _mmd2, p = q3.mmd_perm_p(real, synth, n_perm=49, rng=np.random.default_rng(5))
        self.assertTrue(1.0 / 50 <= p <= 1.0)
        # p 只能取 (cnt+1)/50 的格点值
        self.assertAlmostEqual(p * 50, round(p * 50), places=12)

    def test_identical_samples_not_rejected(self):
        """synth=real（同分布）：p 不应落入拒绝区（同分布不被拒绝）。"""
        rng = np.random.default_rng(0)
        real = rng.normal(0, 1, (20, 4))
        _mmd2, p = q3.mmd_perm_p(real, real.copy(), n_perm=99, rng=np.random.default_rng(2))
        self.assertGreaterEqual(p, 0.05)


class TestConstraintFilterAndProjection(unittest.TestCase):
    """缺陷约束筛选/投影精修（规格 §5.3）。

    约束（log 空间比较）：合成谱在约束列上 ≤ 源（允许 1e-12 数值容差）；
    投影精修：违约坐标钉至源水平 min(·,源)=不恶化边界。
    """

    # 3 个合成样本 × 4 列；约束列 = {0, 2}
    SYNTH = np.array([
        [0.5, 10.0, 1.0, -2.0],
        [2.0, 10.0, 0.5, -2.0],   # 列 0 违约
        [0.1, 10.0, 3.0, -2.0],   # 列 2 违约
    ])
    SOURCE = np.array([1.0, 10.0, 2.0, -2.0])
    COLS = [0, 2]

    def test_filter_feasible_mask(self):
        mask = q3.filter_feasible(self.SYNTH, self.SOURCE, self.COLS)
        self.assertEqual(mask.tolist(), [True, False, False])

    def test_filter_tolerance_boundary(self):
        """恰好等于源视为可行（≤ 语义 + 1e-12 容差）。"""
        synth = np.array([[1.0, 10.0, 2.0, -2.0]])
        mask = q3.filter_feasible(synth, self.SOURCE, self.COLS)
        self.assertTrue(bool(mask[0]))

    def test_project_refine_clamps_violations_only(self):
        out = q3.project_refine(self.SYNTH, self.SOURCE, self.COLS)
        # 违约坐标钉到源；非违约坐标与非约束列原样
        self.assertEqual(out[0].tolist(), [0.5, 10.0, 1.0, -2.0])
        self.assertEqual(out[1, 0], 1.0)                      # 钉到源
        self.assertEqual(out[1, 1:].tolist(), [10.0, 0.5, -2.0])  # 其余不动
        self.assertEqual(out[2, 2], 2.0)                      # 钉到源
        # 投影后全部可行
        mask = q3.filter_feasible(out, self.SOURCE, self.COLS)
        self.assertTrue(bool(mask.all()))

    def test_project_refine_no_mutation(self):
        copy = self.SYNTH.copy()
        q3.project_refine(self.SYNTH, self.SOURCE, self.COLS)
        self.assertTrue(np.array_equal(self.SYNTH, copy))

    def test_pick_nearest_source_iqr(self):
        """IQR 尺度等权欧氏距源最近者入选。"""
        real = self.RECT_REAL
        cands = np.array([
            [1.0, 1.0],    # 归一 [0,0]        → 距源(=real[0] 归一 [−1,−1]) √2
            [2.0, 1.0],    # 归一 [1,0]        → 距源 √5
            [1.0, 2.0],    # 归一 [0,1]        → 距源 √5
        ])
        idx = q3.pick_nearest_source(cands, real[0], real)
        self.assertEqual(idx, 0)

    RECT_REAL = np.array([[0.0, 0.0], [2.0, 0.0], [0.0, 2.0], [2.0, 2.0]])


class TestProfileAnchoring(unittest.TestCase):
    """D9 P1-7 集成前修复回归（规格 §5.3 画像三锚标定）。

    F4 kind 实测取值=语义直锚/类OAV/统计锚（非"化学"子串）。行为规格：
      语义直锚  compound=真实列名 → OAV 浓度/阈值 → lnOAV 对参考切点插值；
      类OAV     compound="Origin_main=类" → 按官方阈值成员 max 聚合重建类 OAV
                （规格 §3.4 同机制）→ 同口径插值；
      统计锚    clip(mu+sigma·ẑ, 0, 6)。
    期望值独立手算：OAV_ref=10 → 切点 log10∈{0,.2,…,1.0} 对应 ŝ∈{0.5,…,5.5}。
    fixture：malt_a 阈值 2、malt_b 阈值 5、ethanol..v.v. 阈值 10。
    """

    FEATS = ["malt_a", "malt_b", "ethanol..v.v."]
    DIMS = ["d_stat", "d_direct", "d_class"]
    LOG2 = log10(2)  # 0.3010299956639812

    def _run(self):
        import common

        tmp = tempfile.TemporaryDirectory(prefix="q3prof_")
        self.addCleanup(tmp.cleanup)
        figdata = Path(tmp.name) / "figures_data"
        results = Path(tmp.name) / "results"
        figdata.mkdir(parents=True)
        results.mkdir(parents=True)

        # F4（真实 schema 与 kind 取值）：断链维 mu/sigma 置 0——若误走统计锚
        # 	s_hat 恒 0，与化学期望 2.0/3.75 必然相左
        f4 = pd.DataFrame({
            "dim": self.DIMS,
            "kind": ["统计锚", "语义直锚", "类OAV"],
            "compound": ["", "ethanol..v.v.", "Origin_main=Malt"],
            "basis": ["stat fit", "官方阈值 10 mg/L", "Table S1 Malt 类 2 个官方阈值成员 max 聚合"],
            "rho": [0.05, 0.45, 0.40],
            "grade": ["断链→统计兜底", "一级锚", "一级锚"],
            "mu_stat": [3.0, 0.0, 0.0],
            "sigma_stat": [0.0, 0.0, 0.0],
            "eps0": [0.6, 0.6, 0.6],
        })
        f4.to_csv(figdata / "F4_锚定分级表.csv", index=False, encoding="utf-8-sig")
        # results 无区间层 → 宽度回退 2.0（ci=ŝ±1）

        rng = np.random.default_rng(7)
        n = 8
        Xn_a = pd.DataFrame(rng.normal(0, 1, (n, 3)), columns=self.FEATS)
        d4 = pd.DataFrame(rng.normal(0, 1, (n, 3)), columns=self.DIMS)
        # 迁移谱（log10 浓度）：ethanol OAV=10^0.3；malt_a OAV=10^0.65、malt_b OAV=0.2
        # 镜像真实调用约定：tra_df 首列为 beer（run_q3: columns=["beer"]+feats）
        tra_row = {"beer": 42, "malt_a": 0.65 + self.LOG2, "malt_b": 0.0,
                   "ethanol..v.v.": 1.3}
        tra_df = pd.DataFrame([{c: tra_row[c] for c in ["beer"] + self.FEATS}])
        thr = {"malt_a": (2.0, "ug/L"), "malt_b": (5.0, "ug/L"),
               "ethanol..v.v.": (10.0, "mg/L")}
        origin = {"malt_a": "Malt", "malt_b": "Malt"}
        cache_bak = common._SENSORY_DIMS
        common._SENSORY_DIMS = None
        self.addCleanup(setattr, common, "_SENSORY_DIMS", cache_bak)
        with mock.patch.multiple(
            common, FIGDATA=figdata, RESULTS=results,
            load_raw=lambda: (None, d4),
            load_thresholds=lambda: thr,
            load_lit_thresholds=lambda: ({}, 10.0),
        ), mock.patch("q1_pipeline.load_s1_origin_main", return_value=origin):
            profile, note = q3.build_profile_block(Xn_a, tra_df, [42])
        self.assertIsNotNone(profile, note)
        return profile.set_index("维度")

    def test_stat_anchor_dim_uses_mu_sigma(self):
        row = self._run().loc["d_stat"]
        self.assertEqual(row["锚型"], "统计锚")
        self.assertAlmostEqual(float(row["s_hat"]), 3.0, places=12)  # mu=3, sigma=0 → 与 ẑ 无关
        self.assertEqual(int(row["等级"]), 3)

    def test_semantic_direct_dim_interpolates_oav(self):
        # conc=10^1.3 / thr=10 → OAV=10^0.3 → log10∈[0.2,0.4] 中点 → ŝ=2.0
        row = self._run().loc["d_direct"]
        self.assertEqual(row["锚型"], "语义直锚")
        self.assertAlmostEqual(float(row["s_hat"]), 2.0, places=9)
        self.assertEqual(int(row["等级"]), 2)
        self.assertAlmostEqual(float(row["ci_lo"]), 1.0, places=9)
        self.assertAlmostEqual(float(row["ci_hi"]), 3.0, places=9)

    def test_class_oav_dim_rebuilds_max_aggregate(self):
        # 类 OAV = max(10^0.65·2/2, 10^0/5) = 10^0.65 → log10=0.65 →
        # ŝ=3.5+(0.05/0.2)=3.75；mu/sigma=0 下若误走统计锚必得 0
        row = self._run().loc["d_class"]
        self.assertEqual(row["锚型"], "类OAV")
        self.assertAlmostEqual(float(row["s_hat"]), 3.75, places=9)
        self.assertEqual(int(row["等级"]), 4)
        self.assertAlmostEqual(float(row["ci_lo"]), 2.75, places=9)
        self.assertAlmostEqual(float(row["ci_hi"]), 4.75, places=9)

    def test_profile_rows_shape(self):
        profile = self._run()
        self.assertEqual(len(profile), 3)
        self.assertTrue(np.isfinite(profile["s_hat"].to_numpy(dtype=float)).all())


if __name__ == "__main__":
    unittest.main()
