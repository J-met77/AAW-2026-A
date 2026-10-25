# -*- coding: utf-8 -*-
"""test_q1_deepen.py —— MOD-04 §六 seam S-1..S-6（T08/T09）。

纯函数合成测试 + 真件 schema（SLOW 层，环境变量 MATHORCUP_SLOW=1）。
"""
import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

SLOW = os.environ.get("MATHORCUP_SLOW", "") == "1"

import q1_deepen as dq  # noqa: E402


def _slow(cls):
    return unittest.skipUnless(SLOW, "slow: 需 q1_deepen.run() 真件")(cls)


class TestD1Metrics(unittest.TestCase):
    """S-1 D1 口径：差异率按维计（分母=样本数）、排序不变性=1.000。"""

    def test_diff_rate_and_invariance(self):
        s10 = np.array([0.4, 1.6, 2.4, 3.6, 4.5, 5.5])
        s100 = np.array([0.4, 1.4, 2.4, 3.4, 4.5, 5.5])   # round 后 2/6 格不同
        rate, rho, viol = dq.d1_metrics(s10, s100)        # 原始 ŝ 传入，函数内取整
        self.assertAlmostEqual(rate, 2 / 6, places=12)    # round(1.6)=2≠1, round(3.6)=4≠3
        self.assertAlmostEqual(rho, 1.0, places=12)       # 连续 ŝ 均严格单调（无打平）
        self.assertEqual(viol, 0)
        # clip 打平情形：Spearman<1 但零逆序对（序仍严格保持）
        s10c = np.array([5.5, 5.8, 6.0, 6.0])
        s100c = np.array([3.0, 3.1, 3.2, 3.3])            # ref10 侧后两样本 clip 并列
        _, rho_c, viol_c = dq.d1_metrics(s10c, s100c)
        self.assertLess(rho_c, 1.0)
        self.assertEqual(viol_c, 0)

    def test_invariance_monotone_pair(self):
        rng = np.random.default_rng(3)
        z = rng.normal(0, 1, 250)
        s10 = 3 + z
        s100 = 3 + 0.7 * z                  # 两 ref 下同为 z 单调增 → Spearman=1
        _, rho, viol = dq.d1_metrics(s10, s100)
        self.assertAlmostEqual(rho, 1.0, places=12)
        self.assertEqual(viol, 0)


class TestD2UpperPairs(unittest.TestCase):
    """S-2 D2：上三角展开（含对角剔除）与 gap。"""

    def test_upper_triangle_5x5(self):
        corr = pd.DataFrame(np.array([
            [1.0, 0.1, 0.2, 0.3, 0.4],
            [0.1, 1.0, 0.5, 0.6, 0.7],
            [0.2, 0.5, 1.0, 0.8, 0.9],
            [0.3, 0.6, 0.8, 1.0, 0.95],
            [0.4, 0.7, 0.9, 0.95, 1.0],
        ]), index=list("abcde"), columns=list("abcde"))
        a, b, vals = dq.upper_pairs(corr)
        self.assertEqual(len(a), 10)                      # C(5,2)
        self.assertEqual((a[0], b[0]), ("a", "b"))
        self.assertEqual(vals[0], 0.1)
        self.assertEqual((a[-1], b[-1]), ("d", "e"))
        self.assertEqual(vals[-1], 0.95)
        self.assertNotIn(("a", "a"), list(zip(a, b)))


class TestD3Rho(unittest.TestCase):
    """S-3 D3：已知两轨 ρ 计算与锚型标注。"""

    def test_known_correlation(self):
        rng = np.random.default_rng(4)
        z_direct = rng.normal(0, 1, 250)
        z_rebuilt = 0.8 * z_direct + 0.6 * rng.normal(0, 1, 250)
        rho = dq.d3_rho(z_direct, z_rebuilt)
        self.assertAlmostEqual(rho, 0.8, delta=0.06)
        # 完全一致 → 1
        self.assertAlmostEqual(dq.d3_rho(z_direct, z_direct), 1.0, places=12)


def superfrac_np(vals):
    return float(np.mean(np.asarray(vals) > 1.0))


class TestD4Superfrac(unittest.TestCase):
    """S-4 D4：超阈占比与背景中位。"""

    def test_superfrac(self):
        oav = np.array([0.5, 1.0, 2.0, 10.0])   # >1 者仅 2.0/10.0（1.0 不算超阈）
        self.assertAlmostEqual(dq.superfrac(oav), 0.5, places=12)
        bg = [superfrac_np([2.0, 3.0]), superfrac_np([0.1, 0.2]),
              superfrac_np([1.0, 5.0])]                     # [1.0, 0.0, 0.5]
        self.assertAlmostEqual(dq.background_median(bg), 0.5, places=12)


class TestD5D6(unittest.TestCase):
    """S-5 名单拼写红线 + D6 12500 失败路径。"""

    def test_d6_table_sum_invariant(self):
        dims = [f"d{i}" for i in range(50)]
        rng = np.random.default_rng(0)
        grades = pd.DataFrame((rng.integers(0, 7, (250, 50))),
                              columns=dims)
        tiers = pd.DataFrame({"维度": dims,
                              "锚型": ["A" if i % 2 else "B" for i in range(50)]})
        tab = dq.d6_table(tiers, grades)
        self.assertEqual(int(tab.loc[tab["锚型"] == "总计",
                                     [f"等级{i}" for i in range(7)]].to_numpy().sum()),
                         12500)
        self.assertEqual(int(tab["维数"].iloc[:-1].sum()), 50)
        # 失败路径：行数不符（总和无法=12500）→ 抛错停机
        with self.assertRaises(RuntimeError):
            dq.d6_table(tiers, grades.iloc[:100])

    def test_v5_styles_spelling(self):
        self.assertIn("Pils/Lager", dq.V5_STYLES)          # 拼写红线
        self.assertEqual(len(dq.V5_STYLES), 5)
        self.assertEqual(len(dq.V5_DIMS), 8)
        self.assertIn("stale_hops", dq.V5_DIMS)


@_slow
class TestD1D6RealFiles(unittest.TestCase):
    """S-6 六件 schema 收口（q1_deepen.run() 之后）。"""

    def _read(self, name):
        import common
        return pd.read_csv(os.path.join(common.FIGDATA, name), encoding="utf-8-sig")

    def test_d1_schema(self):
        df = self._read("D1_OAVref敏感性.csv")
        self.assertEqual(df.columns.tolist(),
                         ["维度", "逐格等级差异率(10vs100)", "ŝ排序Spearman"])
        self.assertIn("__均值__", df["维度"].tolist())
        self.assertIn("__维度间结构相关__", df["维度"].tolist())
        chem_rows = df[~df["维度"].astype(str).str.startswith("__")]
        # Spearman 受 clip 打平惩罚可 <1（coriander 0.34/orange NaN），零逆序对
        # 已由 run 时停机断言保证；schema 只校验值域与差异率
        self.assertTrue(chem_rows["ŝ排序Spearman"].dropna().between(-1, 1).all())
        self.assertTrue(chem_rows["逐格等级差异率(10vs100)"].between(0, 1).all())

    def test_d2_schema(self):
        df = self._read("D2_V3结构对比.csv")
        self.assertEqual(df.columns.tolist(),
                         ["dim_a", "dim_b", "rho_本文", "rho_5csv", "abs_gap"])
        self.assertTrue((df["abs_gap"] >= 0).all())
        self.assertTrue(df["rho_本文"].between(-1, 1).all())
        self.assertEqual(len(df), len(df.dropna()))

    def test_d3_schema(self):
        df = self._read("D3_双轨对照.csv")
        self.assertEqual(df.columns.tolist(), ["维度", "锚型", "spearman_直通vs重建"])
        self.assertEqual(len(df), 50)
        # 常数 ŝ 维（如全 0 分的 orange/clove）ρ=NaN 如实保留；有限值域校验
        self.assertTrue(df["spearman_直通vs重建"].dropna().between(-1, 1).all())

    def test_d4_schema(self):
        df = self._read("D4_断链OAV证据.csv")
        self.assertEqual(df.columns.tolist(), ["对象", "类型", "超阈占比"])
        self.assertIn("背景中位", df["类型"].tolist())
        self.assertTrue((df["类型"] == "背景化合物").sum() == 43)
        self.assertTrue((df["类型"] == "断链维").sum() >= 1)
        self.assertTrue(df["超阈占比"].between(0, 1).all())

    def test_d5_schema(self):
        df = self._read("D5_表面效度热图.csv")
        self.assertEqual(df.columns.tolist(), ["风格", "维度", "中位等级"])
        self.assertEqual(len(df), 40)
        self.assertIn("Pils/Lager", df["风格"].unique())

    def test_d6_schema(self):
        df = self._read("D6_等级分布分锚.csv")
        self.assertEqual(df.columns.tolist(),
                         ["锚型", "维数"] + [f"等级{i}" for i in range(7)])
        total = df[df["锚型"] == "总计"]
        self.assertEqual(len(total), 1)
        self.assertEqual(int(total[[f"等级{i}" for i in range(7)]].to_numpy().sum()),
                         12500)


if __name__ == "__main__":
    unittest.main(verbosity=2)
