# -*- coding: utf-8 -*-
"""D7 问题1 单元测试（测试先行）。

覆盖纯函数：切点反解 solve_knots、融合分段线性 piecewise_fuse、附录维公式
appendix_s、z_atom 峰中心、统计锚拟合与边界回退、二次加权 kappa、
两层切分 split_internal、卡片映射 card_cell_map 与勾位/标记逻辑。

期望值全部为手算字面量或模板实测事实（独立真源），不用实现自身重算。
运行：python -m unittest tests.test_q1 -v   （在 流水线\\code 目录下）
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR / "src"))

import q1_pipeline as qp  # noqa: E402


class TestSolveKnots(unittest.TestCase):
    """切点反解：ζ_ℓ = (ln o_ℓ − β₀)/β₁，o_ℓ = OAV_ref^((ℓ−1)/5)。"""

    def test_exact_linear_recovery(self):
        # z=[0..4], lnOAV = 1 + 0.5z（手算：ζ_ℓ = ((ℓ−1)·ln10/5 − 1)/0.5）
        z = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        ln_oav = 1.0 + 0.5 * z
        expected = np.array(
            [-2.0, -1.0789659628023817, -0.15793192560476332,
             0.7631021115928551, 1.6841361487904733, 2.605170185988092]
        )
        knots = qp.solve_knots(z, ln_oav, oav_ref=10.0)
        self.assertIsNotNone(knots)
        np.testing.assert_allclose(knots, expected, atol=1e-9)

    def test_knots_strictly_increasing_and_six(self):
        rng = np.random.default_rng(3)
        z = rng.normal(0, 0.7, 250)
        ln_oav = -0.3 + 0.9 * z + rng.normal(0, 0.1, 250)
        knots = qp.solve_knots(z, ln_oav, oav_ref=10.0)
        self.assertIsNotNone(knots)
        self.assertEqual(len(knots), 6)
        self.assertTrue(np.all(np.diff(knots) > 0))

    def test_negative_slope_fails(self):
        # lnOAV = 10 − 4z：ζ 随 ℓ 递减 → 断链回退 None
        z = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        knots = qp.solve_knots(z, 10.0 - 4.0 * z, oav_ref=10.0)
        self.assertIsNone(knots)

    def test_out_of_domain_fails(self):
        # lnOAV = −20 + 4z：ζ 全部 > +3（域 ±3 外）→ None
        z = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        knots = qp.solve_knots(z, -20.0 + 4.0 * z, oav_ref=10.0)
        self.assertIsNone(knots)

    def test_ref100_shifts_knots(self):
        # 手算（lnOAV = 2.302585 + 0.8z，ζ_ℓ = ((ℓ−1)·ln(ref)/5 − 2.302585)/0.8）：
        z = np.array([-2.0, -1.0, 0.0, 1.0, 2.0])
        ln_oav = 2.302585 + 0.8 * z
        k10 = qp.solve_knots(z, ln_oav, oav_ref=10.0)
        k100 = qp.solve_knots(z, ln_oav, oav_ref=100.0)
        np.testing.assert_allclose(
            k10, [-2.878231, -2.302585, -1.726939, -1.151293, -0.575646, 0.0],
            atol=1e-5)
        np.testing.assert_allclose(
            k100, [-2.878231, -1.726939, -0.575646, 0.575646, 1.726939, 2.878231],
            atol=1e-5)

    def test_ref100_out_of_domain_fails(self):
        # z=[0..4], lnOAV=1+0.5z 时 ref=100 的 ζ₆=7.21 超 ±3 域 → None（手算核验）
        z = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        self.assertIsNone(qp.solve_knots(z, 1.0 + 0.5 * z, oav_ref=100.0))


class TestPiecewiseFuse(unittest.TestCase):
    """融合：结点 (ζ_ℓ, ℓ−0.5)，clip[0,6]。"""

    KNOTS = np.array([0.0, 1.0, 2.0, 3.0, 4.0, 5.0])

    def test_knot_values(self):
        s = qp.piecewise_fuse(np.array(self.KNOTS), self.KNOTS)
        np.testing.assert_allclose(s, [0.5, 1.5, 2.5, 3.5, 4.5, 5.5])

    def test_left_clip(self):
        s = qp.piecewise_fuse(np.array([-10.0, -1.0]), self.KNOTS)
        np.testing.assert_allclose(s, [0.5, 0.5])

    def test_right_clip(self):
        s = qp.piecewise_fuse(np.array([5.0, 9.0]), self.KNOTS)
        np.testing.assert_allclose(s, [5.5, 5.5])

    def test_linear_midpoint(self):
        # 手算：ζ=2 与 ζ=3 之间线性，z=2.5 → 3.0；z=0.5 → 1.0
        s = qp.piecewise_fuse(np.array([0.5, 2.5]), self.KNOTS)
        np.testing.assert_allclose(s, [1.0, 3.0])

    def test_levels_round_half_even(self):
        # 等级=round(ŝ)：0.5→0、1.5→2、2.5→2、5.5→6（numpy 半偶舍入）
        s = np.array([0.5, 1.5, 2.5, 5.5])
        lv = np.round(s).astype(int)
        np.testing.assert_array_equal(lv, [0, 2, 2, 6])


class TestAppendixS(unittest.TestCase):
    """附录维：ŝ=clip(1+5·log10(OAV)/log10(OAV_ref), 0, 6)。"""

    def test_hand_values_ref10(self):
        self.assertAlmostEqual(qp.appendix_s(1.0, 10.0), 1.0)
        self.assertAlmostEqual(qp.appendix_s(10.0, 10.0), 6.0)
        self.assertAlmostEqual(qp.appendix_s(0.1, 10.0), 0.0)   # 1−5=−4→clip 0
        self.assertAlmostEqual(qp.appendix_s(100.0, 10.0), 6.0)  # 11→clip 6

    def test_hand_values_ref100(self):
        self.assertAlmostEqual(qp.appendix_s(100.0, 100.0), 6.0)
        self.assertAlmostEqual(qp.appendix_s(10.0, 100.0), 3.5)   # 1+2.5
        self.assertAlmostEqual(qp.appendix_s(1.0, 100.0), 1.0)
        self.assertAlmostEqual(qp.appendix_s(0.1, 100.0), 0.0)    # 1−2.5→clip 0


class TestZAtom(unittest.TestCase):
    """z_atom = 左半区（≤40% 分位）24-bin 直方图峰中心。"""

    def test_recovers_zero_cluster(self):
        rng = np.random.default_rng(0)
        atoms = -1.0 + rng.normal(0, 0.02, 60)
        tail = np.linspace(0.0, 3.0, 40)
        z = np.concatenate([atoms, tail])
        za = qp.z_atom_of(z)
        self.assertAlmostEqual(za, -1.0, delta=0.05)

    def test_degenerate_constant(self):
        z = np.full(50, -0.7)
        self.assertAlmostEqual(qp.z_atom_of(z), -0.7)


class TestStatAnchor(unittest.TestCase):
    """统计锚：z_atom 软原子 + Beta 正部 MLE；退化回退边界反解。"""

    def setUp(self):
        rng = np.random.default_rng(1)
        self.z = np.concatenate([rng.normal(-1.0, 0.05, 100),
                                 rng.normal(1.0, 0.5, 150)])

    def test_fit_params_in_bounds(self):
        p = qp.stat_anchor_fit(self.z)
        self.assertTrue(0.05 <= p["sigma"] <= 10.0)
        self.assertTrue(0.5 <= p["alpha"] <= 50.0)
        self.assertTrue(0.5 <= p["beta"] <= 50.0)
        self.assertTrue(1e-3 <= p["eps0"] <= 0.6)
        self.assertAlmostEqual(p["mu"], -p["sigma"] * p["z_atom"], places=12)
        self.assertAlmostEqual(p["z_atom"], -1.0, delta=0.15)

    def test_apply_monotone_and_clipped(self):
        p = qp.stat_anchor_fit(self.z)
        zt = np.linspace(-3.0, 4.0, 200)
        s = qp.stat_anchor_apply(zt, p)
        self.assertTrue(np.all(s >= 0.0) and np.all(s <= 6.0))
        self.assertTrue(np.all(np.diff(s) >= 0))          # 单调不减
        self.assertTrue(np.all(s[zt <= p["z_atom"]] == 0.0))  # 原子点 → 0

    def test_fit_guards_median_level(self):
        # 拟合后（含回退）中位等级必须 ≤4.5（规格退化回退保证）
        for seed in (2, 3, 4):
            rng = np.random.default_rng(seed)
            zz = np.concatenate([rng.normal(-0.5, 0.1, 120),
                                 rng.normal(0.8, 0.6, 130)])
            p = qp.stat_anchor_fit(zz)
            s = qp.stat_anchor_apply(zz, p)
            self.assertLessEqual(float(np.median(s)), 4.5)

    def test_boundary_fallback_hand_values(self):
        # z=[−2..2], z_atom=−2：σ=6/(2−(−2))=1.5，μ=3；ŝ=1.5(z+2)
        z = np.array([-2.0, -1.0, 0.0, 1.0, 2.0])
        sigma, mu = qp.stat_anchor_boundary(z, z_atom=-2.0)
        self.assertAlmostEqual(sigma, 1.5)
        self.assertAlmostEqual(mu, 3.0)
        p = dict(sigma=sigma, mu=mu)
        np.testing.assert_allclose(
            qp.stat_anchor_apply(z, p), [0.0, 1.5, 3.0, 4.5, 6.0], atol=1e-12)

    def test_single_start_quick_fit_runs(self):
        p1 = qp.stat_anchor_fit(self.z, single_start=1.0)
        self.assertTrue(np.isfinite(p1["sigma"]))
        self.assertTrue(0.05 <= p1["sigma"] <= 10.0)


class TestWeightedKappa(unittest.TestCase):
    """二次加权 κ（k=3 权重 w=(i−j)²/4；手算真源修正）。"""

    def test_hand_computed(self):
        # u=[0,1,2,2], v=[0,2,2,2]：Σw·o=1/4；Σw·e=3/2；κ=1−(1/4)/(3/2)=5/6
        kap = qp.weighted_kappa([0, 1, 2, 2], [0, 2, 2, 2], k=3)
        self.assertAlmostEqual(kap, 5.0 / 6.0, places=12)

    def test_perfect_agreement(self):
        self.assertAlmostEqual(qp.weighted_kappa([0, 3, 6], [0, 3, 6], k=7), 1.0)

    def test_constant_vs_varying_is_zero(self):
        # 一方常量、另一方变化：观测与期望加权失配相等 → κ=0（手算核验）
        self.assertAlmostEqual(qp.weighted_kappa([2, 2, 2], [0, 1, 2], k=3), 0.0)

    def test_both_constant_returns_nan(self):
        self.assertTrue(np.isnan(qp.weighted_kappa([1, 1], [1, 1], k=3)))


class TestCardMap(unittest.TestCase):
    """卡片 52 维→分数格映射与勾位逻辑（期望值=3.xlsx 模板实测事实）。"""

    @classmethod
    def setUpClass(cls):
        import q1_card_delivery as qcard
        cls.qcard = qcard
        cls.m = qcard.card_cell_map()

    def test_52_dims_split_28_intensity_24_subitem(self):
        self.assertEqual(len(self.m), 52)
        kinds = [d["kind"] for d in self.m.values()]
        self.assertEqual(kinds.count("intensity"), 28)
        self.assertEqual(kinds.count("subitem"), 24)

    def test_intensity_cells_from_template(self):
        # 模板实测：显示格坐标（列, 行）
        expect = {
            "A_malt_all": ("Q", 7), "A_hops_all": ("Q", 20),
            "A_esters_all": ("Q", 33), "A_acetaldehyde": ("Q", 45),
            "body": ("Q", 50), "bitternes": ("Q", 54), "co2": ("Q", 58),
            "aftertaste": ("Q", 62), "dms": ("Q", 68), "metallic": ("Q", 72),
            "X4vg": ("Q", 76), "orange": ("Q", 82), "coriander": ("Q", 86),
            "clove": ("Q", 90), "overall": ("Q", 94),
            "F_malt_all": ("AG", 7), "F_hops_all": ("AG", 20),
            "F_esters_all": ("AG", 33), "F_acetaldehyde": ("AG", 45),
            "alcohol": ("AG", 50), "sweetness": ("AG", 54),
            "acidity": ("AG", 58), "t2n": ("AG", 68), "diacetyl": ("AG", 72),
            "stale_hops": ("AG", 76), "lactic": ("AG", 82),
            "acetic": ("AG", 86), "barnyard": ("AG", 90),
        }
        for dim, (col, row) in expect.items():
            self.assertIn(dim, self.m, dim)
            self.assertEqual((self.m[dim]["col"], self.m[dim]["row"]), (col, row), dim)
            self.assertEqual(self.m[dim]["kind"], "intensity", dim)

    def test_subitem_cells_and_sections(self):
        expect = {
            "A_malt_grain": ("Q", 10, "A_malt_all"),
            "A_malt_bread": ("Q", 12, "A_malt_all"),
            "A_malt_cara": ("Q", 14, "A_malt_all"),
            "A_malt_burn": ("Q", 16, "A_malt_all"),
            "A_hops_citrus": ("Q", 23, "A_hops_all"),
            "A_hops_tropical": ("Q", 25, "A_hops_all"),
            "A_hops_noble": ("Q", 27, "A_hops_all"),
            "A_hops_woody": ("Q", 29, "A_hops_all"),
            "A_esters_ethac": ("Q", 36, "A_esters_all"),
            "A_esters_isoaa": ("Q", 38, "A_esters_all"),
            "A_esters_flower": ("Q", 40, "A_esters_all"),
            "A_esters_fruity": ("Q", 42, "A_esters_all"),
            "F_malt_grain": ("AG", 10, "F_malt_all"),
            "F_esters_fruity": ("AG", 42, "F_esters_all"),
            "F_hops_noble": ("AG", 27, "F_hops_all"),
        }
        for dim, (col, row, sec) in expect.items():
            self.assertEqual(
                (self.m[dim]["col"], self.m[dim]["row"], self.m[dim]["section"]),
                (col, row, sec), dim)
            self.assertEqual(self.m[dim]["kind"], "subitem", dim)

    def test_ag62_and_ag94_not_dimensions(self):
        # 右块行 62 杂散 / 94 Comments 跳过：不得作为任何维的格子
        used = {(d["col"], d["row"]) for d in self.m.values()}
        self.assertNotIn(("AG", 62), used)
        self.assertNotIn(("AG", 94), used)

    def test_intensity_tick_cells(self):
        # 勾位：1–6 分在分数数字正上方格（左 E..O/右 U..AE 奇数列），0 分整行留空
        tc = self.qcard.tick_cell
        self.assertEqual(tc("Q", 7, 0), None)              # 0 分整行留空
        self.assertEqual(tc("Q", 7, 1), ("E", 7))
        self.assertEqual(tc("Q", 7, 4), ("K", 7))
        self.assertEqual(tc("Q", 7, 6), ("O", 7))
        self.assertEqual(tc("AG", 90, 1), ("U", 90))
        self.assertEqual(tc("AG", 90, 4), ("AA", 90))
        self.assertEqual(tc("AG", 90, 6), ("AE", 90))
        with self.assertRaises(ValueError):
            tc("Q", 7, 7)

    def test_subitem_mark_cells(self):
        # 子项出现标记：左 C 列/右 S 列
        mc = self.qcard.mark_cell
        self.assertEqual(mc("Q", 10, True), ("C", 10))
        self.assertEqual(mc("Q", 10, False), None)
        self.assertEqual(mc("AG", 42, True), ("S", 42))

    def test_summary_columns_and_formulas(self):
        qcard = self.qcard
        self.assertEqual(qcard.summary_col_of("A_malt_all"), "B")
        self.assertEqual(qcard.summary_col_of("A_esters_fruity"), "P")
        self.assertEqual(qcard.summary_col_of("F_malt_all"), "Q")
        self.assertEqual(qcard.summary_col_of("X4vg"), "AO")
        self.assertEqual(qcard.summary_col_of("stale_hops"), "AR")
        self.assertEqual(qcard.summary_col_of("barnyard"), "AX")
        self.assertEqual(qcard.summary_col_of("overall"), "AY")
        self.assertEqual(qcard.summary_col_of("comments"), "AZ")
        # 模板同款公式镜像；唯一修正=barnyard 指向 $AG$90（模板错指 $AG$76）
        self.assertEqual(qcard.summary_formula("barnyard", 5), "=beer_5!$AG$90")
        self.assertEqual(qcard.summary_formula("stale_hops", 5), "=beer_5!$AG$76")
        self.assertEqual(qcard.summary_formula("A_malt_all", 250), "=beer_250!$Q$7")
        self.assertEqual(qcard.summary_formula("comments", 12), "=beer_12!$S$93")
        self.assertEqual(len(qcard.SUMMARY_DIM_ORDER), 50)

    def test_display_value_projection(self):
        # 显示格覆写：强度=等级；子项=协议投影（出现时继承分类强度，否则 0）
        dv = self.qcard.display_value
        self.assertEqual(dv(3, None), 3)          # 强度行
        self.assertEqual(dv(0, None), 0)
        self.assertEqual(dv(3, True), 3)          # 子项出现→继承分类强度
        self.assertEqual(dv(3, False), 0)         # 不出现→0

    def test_template_label_recheck(self):
        # 逐行标签复核：映射行上的模板标签文本必须吻合（防错行）
        checks = self.qcard.verify_template_labels()
        self.assertTrue(checks, "标签复核未执行")
        self.assertTrue(all(ok for ok, _ in checks),
                        f"标签复核失败：{[c for c in checks if not c[0]]}")


class TestSplitInternal(unittest.TestCase):
    """两层切分：内部三列组 → 机读层（250×51 整数）+ 区间层。"""

    @classmethod
    def setUpClass(cls):
        import q1_delivery as qd
        cls.qd = qd
        dims = ["A_malt_all", "bitternes", "barnyard"]
        rows = []
        for beer in (1, 2):
            r = {"beer": beer}
            for d in dims:
                r[f"{d}_等级"] = (beer * 3) % 7
                r[f"{d}_s_hat"] = (beer * 3) % 7 + 0.25
                r[f"{d}_ci_lo"] = max(0, (beer * 3) % 7 - 1)
                r[f"{d}_ci_hi"] = min(6, (beer * 3) % 7 + 1)
            r["A_acetaldehyde_等级"] = 1
            r["A_acetaldehyde_s_hat"] = 1.4
            r["A_acetaldehyde_ci_lo"] = 0
            r["A_acetaldehyde_ci_hi"] = 6
            r["A_acetaldehyde_note"] = "附录维：纯化学锚定降置信"
            rows.append(r)
        cls.df = pd.DataFrame(rows)
        cls.machine, cls.interval = qd.split_internal(cls.df, dims_50=dims)

    def test_machine_layer_shape_and_int(self):
        # 250×51 同构：beer + 50 整数列、无附加列（此处以 3 维缩样验证形状规则）
        self.assertEqual(self.machine.columns.tolist(),
                         ["beer", "A_malt_all", "bitternes", "barnyard"])
        self.assertEqual(self.machine.shape, (2, 4))
        for c in self.machine.columns[1:]:
            self.assertTrue(pd.api.types.is_integer_dtype(self.machine[c]), c)
            self.assertTrue(self.machine[c].between(0, 6).all())

    def test_interval_layer_names(self):
        expect = ["beer"]
        for d in ["A_malt_all", "bitternes", "barnyard"]:
            expect += [f"{d}_s", f"{d}_ci_lo", f"{d}_ci_hi"]
        # 附录维：等级+ŝ+区间+置信标注
        expect += ["A_acetaldehyde_等级", "A_acetaldehyde_s",
                   "A_acetaldehyde_ci_lo", "A_acetaldehyde_ci_hi",
                   "A_acetaldehyde_置信"]
        self.assertEqual(self.interval.columns.tolist(), expect)

    def test_interval_values_passthrough(self):
        self.assertAlmostEqual(self.interval.loc[0, "A_malt_all_s"], 3.25)
        self.assertEqual(self.interval.loc[0, "A_acetaldehyde_等级"], 1)
        self.assertEqual(self.interval.loc[0, "A_acetaldehyde_置信"],
                         "附录维：纯化学锚定降置信")
        lo = self.interval.loc[0, "A_malt_all_ci_lo"]
        hi = self.interval.loc[0, "A_malt_all_ci_hi"]
        self.assertLessEqual(lo, hi)

    def test_appendix_excluded_from_machine_layer(self):
        self.assertNotIn("A_acetaldehyde", self.machine.columns)


if __name__ == "__main__":
    unittest.main()
