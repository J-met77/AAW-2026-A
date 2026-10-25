# -*- coding: utf-8 -*-
"""test_q1_pipeline.py —— MOD-02 §六 seam S-1..S-8（T03..T07）。

标准库 unittest（不新增依赖）。合成数据用固定 rng/字面量构造；
真实附件重计算类用例置于 SLOW 层（环境变量 MATHORCUP_SLOW=1 才跑）。
"""
import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

SLOW = os.environ.get("MATHORCUP_SLOW", "") == "1"

import json

import q1_pipeline as qp  # noqa: E402


def _slow(cls):
    return unittest.skipUnless(SLOW, "slow: 真实附件重计算")(cls)


# ===========================================================================
# T03 · 统计锚（S-1 / S-2，纯合成）
# ===========================================================================
class TestS1ZAtom(unittest.TestCase):
    """S-1 z_atom_estimate：R05 分箱/平局/峰中心口径（手算字面量）。"""

    def test_tie_takes_smaller_z_side(self):
        # z: [0]*5 + [0.01]*5 + [0.02]*5 + [1.0]*5；Q40(线性)=0.01；
        # 域 [0,0.01] 24 bin（宽 1/2400）：bin0 计 5（值 0），bin23 计 5（值 0.01=右端闭）；
        # 平局 → 取小 z 侧 bin0 中点 = (0 + 1/2400)/2
        z = np.array([0.0] * 5 + [0.01] * 5 + [0.02] * 5 + [1.0] * 5)
        self.assertAlmostEqual(qp.z_atom_estimate(z), 1.0 / 4800, places=12)

    def test_interior_and_right_edge_peak(self):
        # z: [0]*3+[0.001]*3+[0.002]*6+[0.003]*2+[5]*6；Q40=0.002；
        # 值 0.002 落最后 bin（右端闭，计 6）→ 峰=最后 bin 中点 = 0.002*(47/48)
        z = np.array([0.0] * 3 + [0.001] * 3 + [0.002] * 6 + [0.003] * 2 + [5.0] * 6)
        self.assertAlmostEqual(qp.z_atom_estimate(z), 0.002 * 47.0 / 48.0, places=12)

    def test_left_cluster_peak(self):
        # z: [0.004]*8+[0.008]*2+[0.01]*10；Q40=0.0064；域 [0.004,0.0064]：
        # 仅 0.004 的 8 个值在域内 → 峰=bin0 中点 = 0.004+0.0024/48
        z = np.array([0.004] * 8 + [0.008] * 2 + [0.01] * 10)
        self.assertAlmostEqual(qp.z_atom_estimate(z), 0.004 + 0.0024 / 48.0, places=12)

    def test_single_value_degenerate_range(self):
        # min==Q40：域宽度 0 → 峰=该值本身（防御式）
        z = np.array([1.0, 1.0, 1.0, 1.0, 1.0])
        self.assertEqual(qp.z_atom_estimate(z), 1.0)


class TestS2StatAnchorMLE(unittest.TestCase):
    """S-2 stat_anchor_mle：R04/R06 约束可恢复、退化闭式、bounds 不越。"""

    def _mixture_sample(self, n=250, sigma=1.5, z_atom=-1.0, eps0=0.2,
                        alpha=2.0, beta=2.0, seed=7):
        """从真模型生成 z：s~混合密度，z=(s−μ)/σ，μ=−σ·z_atom。"""
        rng = np.random.default_rng(seed)
        mu = -sigma * z_atom
        u = rng.random(n)
        s = np.where(u < eps0,
                     rng.normal(0.0, 0.35, n),
                     6.0 * rng.beta(alpha, beta, n))
        return (s - mu) / sigma

    def test_constraint_and_recovery(self):
        z = self._mixture_sample()
        p = qp.stat_anchor_mle(z)
        # μ=−σ·z_atom 约束恒成立（返回参数自洽）
        self.assertAlmostEqual(p["mu"], -p["sigma"] * p["z_atom"], places=10)
        # 参数恢复（宽松容差，MLE 数值性）
        self.assertAlmostEqual(p["sigma"], 1.5, delta=0.5)
        self.assertAlmostEqual(p["z_atom"], -1.0, delta=0.5)
        self.assertFalse(p["degenerate"])

    def test_bounds_never_exceeded(self):
        rng = np.random.default_rng(3)
        for trial in range(5):
            z = rng.normal(0, 1, 250) * (0.5 + trial)
            p = qp.stat_anchor_mle(z)
            self.assertTrue(0.05 <= p["sigma"] <= 10 + 1e-9, p)
            self.assertTrue(0.5 <= p["alpha"] <= 50 + 1e-9, p)
            self.assertTrue(0.5 <= p["beta"] <= 50 + 1e-9, p)
            self.assertTrue(1e-3 <= p["eps0"] <= 0.6 + 1e-9, p)

    def test_degenerate_closed_form(self):
        # 构造使 MLE 线性值中位>4.5 的 z（左簇软原子远离高偏主体），闭式逐字成立（R06）
        rng = np.random.default_rng(3)
        left = rng.normal(-2.0, 0.05, 80)
        right = rng.normal(1.8, 0.30, 170)
        z = np.concatenate([left, right])
        p = qp.stat_anchor_mle(z)
        self.assertTrue(p["degenerate"], "合成用例必须触发退化分支（med_linear>4.5）")
        self.assertAlmostEqual(p["sigma"], 6.0 / (z.max() - z.min()), places=12)
        self.assertAlmostEqual(p["mu"], -p["sigma"] * p["z_atom"], places=12)

    def test_stat_anchor_apply_clip(self):
        p = {"mu": 0.0, "sigma": 1.0}
        out = qp.stat_anchor_apply(np.array([-10.0, 0.0, 3.0, 10.0]), p)
        np.testing.assert_allclose(out, [0.0, 0.0, 3.0, 6.0])


# ===========================================================================
# T05/T06 · 化学锚 ζ 反解与融合（S-3 / S-4，纯合成）
# ===========================================================================
class TestS3SolveZeta(unittest.TestCase):
    """S-3 solve_zeta：D6-P1 预检拦截、精确反解、域校验回退。"""

    def test_precheck_intercepts_flat_slope(self):
        # |β₁|<ln10/6≈0.3838 → 预检拦截
        rng = np.random.default_rng(5)
        z = rng.normal(0, 1, 250)
        ln_oav = 0.1 * z + 0.2 * rng.normal(0, 1, 250) + 1.0
        out = qp.solve_zeta(z, ln_oav)
        self.assertFalse(out["ok"])
        self.assertIn("预检", out["reason"])

    def test_exact_inversion(self):
        # 无噪声良好数据：ζ_ℓ=(ln o_ℓ−β₀)/β₁ 精确反解（β₁=1>0.3838，域内）
        rng = np.random.default_rng(6)
        z = rng.normal(0, 1, 250)
        beta0, beta1 = 0.3, 0.8
        ln_oav = beta0 + beta1 * z
        out = qp.solve_zeta(z, ln_oav)
        self.assertTrue(out, out)
        exp = np.sort((np.log(10.0 ** (np.arange(6) / 5.0)) - beta0) / beta1)
        np.testing.assert_allclose(np.sort(out["zeta"]), exp, atol=1e-8)
        # 域校验：全部 ζ ∈ ±3
        self.assertTrue(np.all(np.abs(out["zeta"]) <= 3.0))

    def test_domain_check_rejects_far_cutpoints(self):
        # β₁ 刚过预检但截距把切点推到域外 → 回退 {"ok": False}
        rng = np.random.default_rng(8)
        z = rng.normal(0, 1, 250)
        ln_oav = 5.0 + 0.5 * z   # β₁=0.5 过预检；ζ₁=(ln1−5)/0.5=−10 → 域外
        out = qp.solve_zeta(z, ln_oav)
        self.assertFalse(out["ok"])
        self.assertIn("域", out["reason"])


class TestS4FuseAndGrade(unittest.TestCase):
    """S-4 fuse_chemical + to_grade：R10 结点线性/外推、R11 banker's round。"""

    def test_knots_linear_inside(self):
        zeta = np.array([-1.0, -0.5, 0.0, 0.5, 1.0, 1.5])
        z = np.array([-1.0, -0.5, 0.0, 0.5, 1.0, 1.5])
        out = qp.fuse_chemical(z, zeta)
        np.testing.assert_allclose(out, [0.5, 1.5, 2.5, 3.5, 4.5, 5.5])

    def test_interpolation_between_knots(self):
        zeta = np.array([-1.0, -0.5, 0.0, 0.5, 1.0, 1.5])
        out = qp.fuse_chemical(np.array([-0.75, 0.25]), zeta)
        np.testing.assert_allclose(out, [1.0, 3.0])

    def test_extrapolation_and_clip(self):
        zeta = np.array([-1.0, -0.5, 0.0, 0.5, 1.0, 1.5])
        # 首段斜率 2：z=−2 → 0.5+2*(−1)=−1.5 → clip 0；末段斜率 2：z=2 → 5.5+2*0.5=6.5 → clip 6
        out = qp.fuse_chemical(np.array([-2.0, 2.0, -0.9]), zeta)
        np.testing.assert_allclose(out, [0.0, 6.0, 0.5 + 2 * 0.1])

    def test_decreasing_relation_preserved(self):
        # β₁<0 情形：ζ 随 ℓ 递减，按对 (ζ_ℓ, ℓ−0.5) 排序后映射方向保持递减
        zeta = np.array([1.5, 1.0, 0.5, 0.0, -0.5, -1.0])
        out = qp.fuse_chemical(np.array([-1.0, 1.5]), zeta)
        np.testing.assert_allclose(out, [5.5, 0.5])

    def test_bankers_round(self):
        s = np.array([0.5, 1.5, 2.5, 3.5, 0.4, 0.6, 5.5])
        np.testing.assert_array_equal(qp.to_grade(s), np.array([0, 2, 2, 4, 0, 1, 6]))


# ===========================================================================
# T05 · 化学锚分级（S-5：真实数据 50 行闭合）
# ===========================================================================
R15_DOMAIN = {"一级锚", "二级锚", "统计锚", "断链-统计锚"}


class TestS5AnchoringTiersReal(unittest.TestCase):
    """S-5 anchoring_tiers 真实数据：50 行闭合、映射固定无 argmax、R15 值域。"""

    @classmethod
    def setUpClass(cls):
        import common
        d1, d4, *_ = common.load_raw()
        Xn, Xc = common.feature_space()
        cls.dims = common.sensory_dims()
        cls.tiers = qp.anchoring_tiers(Xc=Xc, z=d4[cls.dims],
                                       thr=common.load_thresholds(),
                                       lit=common.load_lit_thresholds()[0])

    def test_direct_blend_stat_closure(self):
        t = self.tiers
        self.assertEqual(len(t), 50)
        self.assertEqual(set(t.columns) >= {"维度", "锚型", "锚定对象", "ρ", "置信标注"}, True)
        direct_dims = set(qp.DIRECT_ANCHOR)
        blend_dims = set(qp.BLEND_MAP)
        stat_dims = set(qp.STAT_DIMS_8)
        self.assertEqual(len(direct_dims), 12)
        self.assertEqual(len(blend_dims), 30)
        self.assertEqual(len(stat_dims), 8)
        self.assertEqual(direct_dims | blend_dims | stat_dims, set(self.dims))
        # 映射固定无 argmax：12 直锚维的锚定对象=固定化合物列名
        tdi = t.set_index("维度")
        for dim, comp in qp.DIRECT_ANCHOR.items():
            self.assertEqual(tdi.loc[dim, "锚定对象"], comp, dim)
        for dim, cls_ in qp.BLEND_MAP.items():
            self.assertEqual(tdi.loc[dim, "锚定对象"], cls_, dim)
            self.assertIn(cls_, {"Yeast", "Hops", "Malt"})
        for dim in qp.STAT_DIMS_8:
            self.assertEqual(tdi.loc[dim, "锚型"], "统计锚", dim)

    def test_confidence_domain_and_rho(self):
        t = self.tiers
        self.assertTrue(set(t["置信标注"]) <= R15_DOMAIN,
                        set(t["置信标注"]) - R15_DOMAIN)
        rho = t["ρ"].astype(float)
        self.assertTrue(((rho >= -1) & (rho <= 1) | rho.isna()).all())

    def test_f4_export_schema(self):
        import tempfile
        import common
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "F4.csv")
            df = qp.export_f4(self.tiers, out_path=out)
            self.assertEqual(df.columns.tolist()[:5],
                             ["维度", "锚型", "锚定对象", "ρ", "置信标注"])
            self.assertEqual(len(pd.read_csv(out, encoding="utf-8-sig")), 50)

    def test_anchor_rho_synthetic(self):
        z = np.arange(1.0, 11.0)
        self.assertAlmostEqual(qp.anchor_rho(z, np.arange(1.0, 11.0)), 1.0, places=12)
        self.assertAlmostEqual(qp.anchor_rho(z, -np.arange(1.0, 11.0)), -1.0, places=12)
        # 已知离散例：z=[1..10], oav 随机排列 → |ρ|<1
        rng = np.random.default_rng(1)
        self.assertLess(abs(qp.anchor_rho(z, rng.permutation(np.arange(1.0, 11.0)))), 1.0)


# ===========================================================================
# T06 · 附录维（纯化学锚定）
# ===========================================================================
class TestAppendixDims(unittest.TestCase):
    def test_appendix_formula(self):
        # 合成浓度→ OAV（阈值 50 mg/L）→ ŝ=clip(1+5·log10(OAV),0,6)
        Xc = pd.DataFrame({"acetaldehyde": [0.5, 5.0, 50.0, 500.0]})
        thr = {"acetaldehyde": (50.0, "mg/L")}
        out = qp.appendix_dims(Xc, thr, {})
        cols = out.columns.tolist()
        self.assertEqual(cols,
                         ["A_acetaldehyde_等级", "A_acetaldehyde_s_hat",
                          "A_acetaldehyde_ci_lo", "A_acetaldehyde_ci_hi", "A_acetaldehyde_note",
                          "F_acetaldehyde_等级", "F_acetaldehyde_s_hat",
                          "F_acetaldehyde_ci_lo", "F_acetaldehyde_ci_hi", "F_acetaldehyde_note"])
        # 手算：OAV=[0.01,0.1,1,10]；ŝ10=clip(1+5·log10 OAV)=[0,0,1,6]
        # ŝ100=clip(1+2.5·log10 OAV)=[0,0,1,3.5]；区间=[round(min),round(max)]
        np.testing.assert_allclose(out["A_acetaldehyde_s_hat"].to_numpy(), [0, 0, 1, 6])
        np.testing.assert_array_equal(out["A_acetaldehyde_等级"].to_numpy(), [0, 0, 1, 6])
        np.testing.assert_array_equal(out["A_acetaldehyde_ci_lo"].to_numpy(), [0, 0, 1, 4])
        np.testing.assert_array_equal(out["A_acetaldehyde_ci_hi"].to_numpy(), [0, 0, 1, 6])
        for c in cols:
            if c.endswith("_note"):
                self.assertTrue((out[c] == "附录维：纯化学锚定降置信").all())
        # A/F 同源（同一化合物数据）
        np.testing.assert_array_equal(out["A_acetaldehyde_等级"].to_numpy(),
                                      out["F_acetaldehyde_等级"].to_numpy())



# ===========================================================================
# T07 · bootstrap 与验证族（S-6 合成 + S-8 schema、SLOW）
# ===========================================================================
class TestS6BootstrapSynthetic(unittest.TestCase):
    """S-6 bootstrap_intervals 降配 B=20 合成冒烟：R12 结构。"""

    def _syn(self):
        rng = np.random.default_rng(21)
        n, p = 80, 8
        X = pd.DataFrame(rng.normal(0, 1, (n, p)), columns=[f"f{i}" for i in range(p)])
        B = rng.normal(0, 1, (p, 2))
        z = pd.DataFrame(X.to_numpy() @ B + 0.1 * rng.normal(0, 1, (n, 2)),
                         columns=["s0", "s1"])   # 非 DIRECT/BLEND 名单→全统计锚路径
        return X, z

    def test_b20_smoke_structure(self):
        X, z = self._syn()
        out = qp.bootstrap_intervals(X, z, B=20, best_arch="Ridge")
        lo, hi = out["ci_lo"], out["ci_hi"]
        self.assertEqual(lo.shape, (80, 2))
        self.assertTrue((lo <= hi).all().all())
        self.assertTrue((lo >= 0).all().all() and (hi <= 6).all().all())
        self.assertIn("fallback_rate", out)
        self.assertEqual(lo.index.tolist(), list(z.index))

    def test_single_rng_replay(self):
        X, z = self._syn()
        o1 = qp.bootstrap_intervals(X, z, B=5, best_arch="Ridge")
        o2 = qp.bootstrap_intervals(X, z, B=5, best_arch="Ridge")
        pd.testing.assert_frame_equal(o1["ci_lo"], o2["ci_lo"])
        pd.testing.assert_frame_equal(o1["ci_hi"], o2["ci_hi"])


@_slow
class TestS8ProductSchema(unittest.TestCase):
    """S-8 产物 schema 硬不变量（在 --smoke/正式 run 产出后跑）。"""

    def test_internal_three_col_group(self):
        import common
        path = os.path.join(common.RESULTS, "问题1_内部_三列组.csv")
        df = pd.read_csv(path, encoding="utf-8-sig")
        self.assertEqual(df.shape, (250, 211))
        dims = common.sensory_dims()
        self.assertEqual(df.columns[0], "beer")
        for i, d in enumerate(dims):
            self.assertEqual(df.columns[1 + i * 4: 5 + i * 4].tolist(),
                             [f"{d}_等级", f"{d}_s_hat", f"{d}_ci_lo", f"{d}_ci_hi"])
        for d in dims:
            self.assertTrue(pd.api.types.is_integer_dtype(df[f"{d}_等级"]))
            self.assertTrue(pd.api.types.is_float_dtype(df[f"{d}_s_hat"]))
            self.assertTrue((df[f"{d}_ci_lo"] <= df[f"{d}_ci_hi"]).all())
            self.assertTrue((df[f"{d}_等级"].between(0, 6)).all())
        for pre in ("A", "F"):
            for suf in ("等级", "s_hat", "ci_lo", "ci_hi", "note"):
                self.assertIn(f"{pre}_acetaldehyde_{suf}", df.columns)
        self.assertTrue((df["A_acetaldehyde_note"] == qp.APPENDIX_NOTE).all())
        # 12500 硬不变量 = 七计数之和（格数）
        grade_cols = [f"{d}_等级" for d in dims]
        import numpy as _np
        counts = _np.bincount(df[grade_cols].to_numpy().ravel(), minlength=7)
        self.assertEqual(int(counts.sum()), 12500)
        self.assertEqual(len(counts), 7)

    def test_validation_family_json_keys(self):
        import common
        with open(os.path.join(common.RESULTS, "问题1_验证族.json"),
                  encoding="utf-8") as f:
            vf = json.load(f)
        for k in ["V1", "V1b", "V2", "V2b", "V2c", "V3", "V5", "V6"]:
            self.assertIn(k, vf)
        for k in ["锚定分级分布", "副本内回退发生率", "各参考锚点值"]:
            self.assertIn(k, vf)

    def test_path_ablation_real_183(self):
        # S-7 真实数据：183 列闭合、端到端 R² 有界
        import common
        d1, d4, d5, d6, d7 = common.load_raw()
        res = qp.path_ablation_7csv(d1, d7)
        self.assertEqual(res["n_usable"], 183)
        self.assertEqual(len(res["逐维R2"]), 50)
        self.assertTrue(np.all(np.isfinite(res["逐维R2"].to_numpy())))
        self.assertTrue(res["逐维R2"].max() <= 1.0)

    def test_figures_data_three_files(self):
        import common
        f4 = pd.read_csv(os.path.join(common.FIGDATA, "F4_锚定分级表.csv"),
                         encoding="utf-8-sig")
        self.assertEqual(f4.columns.tolist()[:5],
                         ["维度", "锚型", "锚定对象", "ρ", "置信标注"])
        self.assertEqual(len(f4), 50)
        s1 = pd.read_csv(os.path.join(common.FIGDATA, "S1_层0逐维性能对S3.csv"),
                         encoding="utf-8-sig")
        self.assertEqual(s1.columns.tolist(),
                         ["维度", "ENet_R2", "PLS_R2", "Ridge_R2", "S3_GB_R2", "主模型"])
        self.assertEqual(len(s1), 50)
        s2 = pd.read_csv(os.path.join(common.FIGDATA, "S2_区间信息量.csv"),
                         encoding="utf-8-sig")
        self.assertEqual(s2.columns.tolist(),
                         ["维度", "中位区间宽", "预注册线(2.0)", "置信标注"])
        self.assertEqual(len(s2), 50)



if __name__ == "__main__":
    unittest.main(verbosity=2)


# ===========================================================================
# T04 · 层 0 重建（S-7 部分 + 合成 CV）
# ===========================================================================
class TestLayer0CVSynthetic(unittest.TestCase):
    """layer0_cv/layer0_predict：R02 三候选共享折分、CV 聚合口径、可重放。"""

    def _syn(self):
        rng = np.random.default_rng(42)
        n, p, k = 90, 30, 3   # p≥26 使 PLS(25) 候选合法
        X = pd.DataFrame(rng.normal(0, 1, (n, p)),
                         columns=[f"f{i}" for i in range(p)])
        B = rng.normal(0, 1, (p, k))
        z = pd.DataFrame(X.to_numpy() @ B + 0.05 * rng.normal(0, 1, (n, k)),
                         columns=[d for d in ["d0", "d1", "d2"]])
        return X, z

    def test_cv_table_structure_and_reproducible(self):
        X, z = self._syn()
        out1 = qp.layer0_cv(X, z)
        out2 = qp.layer0_cv(X, z)
        cv = out1["cv_table"]
        self.assertEqual(set(cv.columns), {"R2_mean", "ρ_mean"})
        names = list(cv.index)
        self.assertEqual(len(names), 8)             # PLS 六候选 + Ridge + ENet
        self.assertIn("Ridge", names)
        self.assertIn("ENet", names)
        self.assertIn(out1["best"], names)
        pd.testing.assert_frame_equal(cv, out2["cv_table"])   # seed_of(1) 可重放
        self.assertTrue((cv["R2_mean"] <= 1.0).all())
        self.assertEqual(out1["cv_per_dim"].shape, (3, 3))
        # 线性数据：PLS/ENet 逐维近完美；Ridge(alpha=100) 强收缩仅要求为正
        self.assertTrue((out1["cv_per_dim"]["PLS"] > 0.9).all())
        self.assertTrue((out1["cv_per_dim"]["ENet"] > 0.5).all())
        self.assertTrue((out1["cv_per_dim"]["Ridge"] > 0.0).all())
        self.assertGreater(out1["cv_table"].loc[out1["best"], "R2_mean"], 0.9)

    def test_layer0_predict(self):
        X, z = self._syn()
        out = qp.layer0_cv(X, z)
        zh = qp.layer0_predict(out["model"], X)
        self.assertEqual(zh.shape, (90, 3))
        self.assertEqual(list(zh.columns), list(z.columns))
        self.assertTrue(np.isfinite(zh.to_numpy()).all())

    def test_baseline_vs_s3_schema(self):
        # 合成逐维表 + 合成 S3 档（含 # 备注行）→ S1 六列 schema
        import tempfile
        dims = ["d0", "d1"]
        cv_per_dim = pd.DataFrame({"PLS": [0.3, 0.2], "Ridge": [0.1, 0.05],
                                   "ENet": [0.4, 0.25]}, index=dims)
        with tempfile.TemporaryDirectory() as td:
            s3p = os.path.join(td, "s3.csv")
            pd.DataFrame({"dim_4csv": dims + ["# 备注"],
                          "aspect_S3": ["a", "b", "note"],
                          "gb_r2": [0.2, 0.1, np.nan]}).to_csv(
                s3p, index=False, encoding="utf-8-sig")
            out_path = os.path.join(td, "S1.csv")
            tab = qp.baseline_vs_s3(cv_per_dim, s3_path=s3p, out_path=out_path)
            self.assertEqual(tab.columns.tolist(),
                             ["维度", "ENet_R2", "PLS_R2", "Ridge_R2", "S3_GB_R2", "主模型"])
            self.assertEqual(len(tab), 2)
            self.assertTrue(os.path.exists(out_path))
            back = pd.read_csv(out_path, encoding="utf-8-sig")
            self.assertEqual(back.columns.tolist(), tab.columns.tolist())

    def test_path_ablation_synthetic(self):
        # 合成 7.csv 桥：描述符=特征列线性组合+噪声；两段 PLS(10)、R² 有界
        rng = np.random.default_rng(9)
        n = 80
        z = pd.DataFrame(rng.normal(0, 1, (n, 3)), columns=["d0", "d1", "d2"])
        W = rng.normal(0, 1, (3, 12))
        desc = z.to_numpy() @ W + 0.1 * rng.normal(0, 1, (n, 12))
        cols = [f"c{i}" for i in range(12)]
        d7 = pd.DataFrame(desc, columns=cols)
        d7.insert(0, "beer", np.arange(n))
        d7.insert(1, "beer_id", np.arange(n) * 2)
        d7.insert(2, "tasting_category_fine", ["S"] * n)
        d1 = d7.copy()
        for c in cols:
            d1[c] = np.abs(d7[c]) + 1.0   # 原始浓度列（正值）
        dd = pd.DataFrame({"列名": ["beer", "beer_id", "tasting_category_fine"] + cols,
                           "量纲类别": ["标识符"] * 3 + ["原始浓度"] * 12})
        res = qp.path_ablation_7csv(d1, d7, z=z, dd=dd)
        self.assertEqual(len(res["逐维R2"]), 3)
        self.assertTrue(np.all(res["逐维R2"].to_numpy() <= 1.0))
        self.assertTrue(np.isfinite(res["均值R2"]))
