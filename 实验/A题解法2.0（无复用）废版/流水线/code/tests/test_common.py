# -*- coding: utf-8 -*-
"""D7 数据层单元测试：common.py 公共 API（契约 §2）。

测试先行：本文件先于 common.py 实现编写。
运行：python -m unittest tests.test_common -v   （在 流水线\code 目录下）
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR / "src"))

import common  # noqa: E402


class TestConstants(unittest.TestCase):
    def test_master_seed(self):
        self.assertEqual(common.MASTER_SEED, 42)

    def test_id_cols(self):
        self.assertEqual(common.ID_COLS, ["beer", "beer_id", "tasting_category_fine"])

    def test_derived_sum(self):
        self.assertEqual(
            common.DERIVED_SUM,
            {"esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"},
        )

    def test_must_pass_styles(self):
        self.assertEqual(
            common.MUST_PASS_STYLES, ["Tripel", "Kriek", "Lambic", "Pils/Lager"]
        )

    def test_summary_variants(self):
        self.assertEqual(
            common.SUMMARY_VS_4CSV_VARIANTS,
            {
                "A_ester_fruity": "A_esters_fruity",
                "F_ester_fruity": "F_esters_fruity",
                "4vg": "X4vg",
            },
        )

    def test_seed_of(self):
        self.assertEqual(common.seed_of(0), 42)
        self.assertEqual(common.seed_of(1), 1042)
        self.assertEqual(common.seed_of(1, 0), 1042)
        self.assertEqual(common.seed_of(3, 7), 3049)
        self.assertEqual(common.seed_of(11), 11042)


class TestPathConstants(unittest.TestCase):
    def test_paths_exist(self):
        # 沙箱内真实目录
        self.assertTrue(common.ATT.is_dir(), msg=f"ATT={common.ATT}")
        self.assertTrue(common.PIPE.is_dir())
        self.assertTrue(common.ZEN.is_dir())

    def test_derived_results_names(self):
        self.assertEqual(common.DERIVED.name, "data_derived")
        self.assertEqual(common.RESULTS.name, "results")
        self.assertEqual(common.FIGDATA.name, "figures_data")
        self.assertEqual(common.RESULTS.parent, common.PIPE)
        self.assertEqual(common.DERIVED.parent, common.PIPE)


class TestLoadRaw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d1, cls.d4, cls.d5, cls.d6, cls.d7 = common.load_raw()

    def test_shapes(self):
        self.assertEqual(self.d1.shape, (250, 234))
        self.assertEqual(self.d4.shape, (250, 53))
        self.assertEqual(self.d5.shape, (50, 50))
        self.assertEqual(self.d6.shape, (44, 50))
        self.assertEqual(self.d7.shape, (250, 189))

    def test_56_indexed(self):
        # 5.csv/6.csv index_col=0：索引为长名/化合物名，非 RangeIndex
        self.assertNotIsInstance(self.d5.index, pd.RangeIndex)
        self.assertNotIsInstance(self.d6.index, pd.RangeIndex)
        self.assertIn("Malt aroma - overall", self.d5.index)
        self.assertIn("Ethyl acetate", self.d6.index)

    def test_1csv_ids(self):
        for c in common.ID_COLS:
            self.assertIn(c, self.d1.columns)
        # 1.csv 行序不按 beer 排列（实测乱序），但 beer 为 1..250 的无重复排列
        self.assertEqual(sorted(self.d1["beer"].tolist()), list(range(1, 251)))
        self.assertEqual(self.d1["beer"].nunique(), 250)


class TestFeatureSpace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d1 = common.load_raw()[0]
        cls.Xn, cls.Xc = common.feature_space()
        cls.feats = [c for c in cls.d1.columns if c not in common.ID_COLS]

    def test_shape_231(self):
        self.assertEqual(self.Xn.shape, (250, 231))
        self.assertEqual(self.Xc.shape, (250, 231))
        self.assertEqual(list(self.Xn.columns), self.feats)

    def test_identifiers_excluded(self):
        for c in common.ID_COLS:
            self.assertNotIn(c, self.Xn.columns)
            self.assertNotIn(c, self.Xc.columns)

    def test_no_nan(self):
        self.assertFalse(self.Xn.isna().any().any(), "Xn 含 NaN")
        self.assertFalse(self.Xc.isna().any().any(), "Xc 含 NaN")

    def test_log10_class_passthrough_and_power(self):
        dd = common.load_dict()
        log10_cols = dd.index[dd["量纲类别"] == "log10浓度"]
        self.assertGreater(len(log10_cols), 0)
        for c in ["DMS", "CS2", "ethyl_acetate", "limonene"]:
            self.assertIn(c, log10_cols, msg=c)
            xn = self.d1[c].astype(float)
            # Xn=原值（含检出限哨兵原样保留）
            np.testing.assert_allclose(self.Xn[c].to_numpy(), xn.to_numpy(), atol=0)
            # Xc=10**x（检出限删失：哨兵→10^x≈LOD）
            np.testing.assert_allclose(
                self.Xc[c].to_numpy(), np.power(10.0, xn.to_numpy()), rtol=1e-12
            )

    def test_raw_class_passthrough(self):
        dd = common.load_dict()
        raw_cols = dd.index[dd["量纲类别"] == "原始浓度"]
        for c in ["ethyl.butyrate", "ethyl.isobutyrate", "hexyl.acetate"]:
            self.assertIn(c, raw_cols, msg=f"{c} 应为原始浓度（规格红线：勿 10^x）")
            obs = self.d1[c].astype(float).notna().to_numpy()
            np.testing.assert_allclose(
                self.Xc.loc[obs, c].to_numpy(),
                self.d1.loc[obs, c].astype(float).to_numpy(),
                atol=0,
            )

    def test_raw_class_log_with_eps(self):
        dd = common.load_dict()
        raw_cols = dd.index[dd["量纲类别"] == "原始浓度"]
        c = "ethyl.butyrate"
        v = self.d1[c].astype(float)
        pos = v[v > 0]
        eps = float(pos.min()) / 2.0
        expect = np.log10(v.to_numpy() + eps)
        np.testing.assert_allclose(self.Xn[c].to_numpy(), expect, rtol=1e-12)

    def test_derived_sum_class_and_logscale(self):
        dd = common.load_dict()
        for c in common.DERIVED_SUM:
            self.assertEqual(dd.loc[c, "量纲类别"], "派生汇总")
        # 派生汇总列为 log10 尺度（含负值，原始浓度求和不可能为负）→ 按对数分支
        for c in ["esters_sum", "acids_sum", "sulfur_sum"]:
            v = self.d1[c].astype(float)
            self.assertGreater(int((v < 0).sum()), 0, msg=c)
            obs = v.notna().to_numpy()
            np.testing.assert_allclose(self.Xn.loc[obs, c].to_numpy(), v.to_numpy()[obs], atol=0)
            np.testing.assert_allclose(
                self.Xc[c].to_numpy(), np.power(10.0, self.Xn[c].to_numpy()), rtol=1e-12
            )

    def test_missing_imputation_group_median(self):
        # 1.csv 73 个缺失：风格组内中位数插补（红线 §1.4）；插补在原值空间进行
        n_missing = int(self.d1[self.feats].isna().sum().sum())
        self.assertEqual(n_missing, 73, msg="1.csv 特征缺失应恰为 73")
        dd = common.load_dict()
        col = "aroma_hops_sum"  # 派生汇总，13 缺失（log 分支：Xn=插补后原值）
        self.assertEqual(dd.loc[col, "量纲类别"], "派生汇总")
        raw = self.d1[col].astype(float)
        grp_med = raw.groupby(self.d1["tasting_category_fine"]).transform("median")
        mask = raw.isna()
        self.assertEqual(int(mask.sum()), 13)
        np.testing.assert_allclose(
            self.Xn.loc[mask.to_numpy(), col].to_numpy(),
            grp_med[mask].to_numpy(),
            rtol=1e-12,
        )


class TestLoadDict(unittest.TestCase):
    def test_load_dict(self):
        dd = common.load_dict()
        self.assertEqual(len(dd), 234)
        self.assertEqual(dd.index.name, "列名")
        self.assertIn("量纲类别", dd.columns)
        allowed = {"log10浓度", "原始浓度", "理化log10", "派生汇总", "标识符"}
        self.assertTrue(set(dd["量纲类别"]) <= allowed)


class TestLoadThresholds(unittest.TestCase):
    def test_43_rows_and_values(self):
        thr = common.load_thresholds()
        self.assertEqual(len(thr), 43)
        self.assertIsInstance(thr, dict)
        # 规格点名值抽查
        self.assertAlmostEqual(thr["DMS"][0], 17.25, places=6)
        self.assertAlmostEqual(thr["X2.3.butanedione"][0], 0.29925, places=6)
        self.assertAlmostEqual(thr["X4VG"][0], 0.206333, places=6)
        self.assertAlmostEqual(thr["lactic_acid.mg.L."][0], 416.666667, places=4)
        self.assertAlmostEqual(thr["acetic_acid.g.L."][0], 0.14025, places=6)
        self.assertAlmostEqual(thr["linalool"][0], 0.027285, places=9)
        self.assertAlmostEqual(thr["iron"][0], 0.1, places=9)
        self.assertAlmostEqual(thr["ethanol..v.v."][0], 1.757256, places=6)
        self.assertAlmostEqual(thr["bitterness"][0], 5.0, places=9)
        self.assertAlmostEqual(thr["acetaldehyde"][0], 50.0, places=9)
        # 值为 (threshold_mean, unit) 二元组
        for k, v in thr.items():
            self.assertIsInstance(v, tuple) and self.assertEqual(len(v), 2)
            self.assertIsInstance(v[1], str)


class TestLoadLitThresholds(unittest.TestCase):
    def test_tuple_and_anchor(self):
        lit, ref = common.load_lit_thresholds()
        self.assertIsInstance(lit, dict)
        self.assertEqual(ref, 10.0)

    def test_lit_entries(self):
        lit, _ = common.load_lit_thresholds()
        keys = list(lit.keys())
        self.assertTrue(any("2.nonenal" in k for k in keys), msg=keys)
        self.assertTrue(any("eugenol" in k for k in keys))
        self.assertTrue(any("limonene" in k and "R" in k for k in keys))
        # 主值
        t2n = [v for k, v in lit.items() if "2.nonenal" in k][0]
        eug = [v for k, v in lit.items() if "eugenol" in k][0]
        lim_r = [v for k, v in lit.items() if "limonene" in k and "R" in k][0]
        self.assertEqual(t2n[0], 0.05)
        self.assertEqual(t2n[1], "stale_hops")
        self.assertEqual(eug[0], 40)
        self.assertEqual(eug[1], "clove")
        self.assertEqual(lim_r[0], 200)
        self.assertEqual(lim_r[1], "orange")


class TestOavSeries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d1 = common.load_raw()[0]
        cls.Xn, cls.Xc = common.feature_space()
        cls.thr = common.load_thresholds()
        cls.lit, cls.ref = common.load_lit_thresholds()

    def test_official_first(self):
        oav, label = common.oav_series(self.Xc, "X4VG", self.thr, self.lit)
        self.assertEqual(label, "官方档1")
        expect = self.Xc["X4VG"].to_numpy() / self.thr["X4VG"][0]
        np.testing.assert_allclose(oav.to_numpy(), expect, rtol=1e-12)
        # 官方档优于文献档：linalool 有官方值，即便文献表不含亦应官方
        oav2, label2 = common.oav_series(self.Xc, "linalool", self.thr, self.lit)
        self.assertEqual(label2, "官方档1")

    def test_lit_fallback(self):
        oav, label = common.oav_series(self.Xc, "X.E..2.nonenal", self.thr, self.lit)
        self.assertTrue(label.startswith("文献档2"), msg=label)
        expect = self.Xc["X.E..2.nonenal"].to_numpy() / 0.05
        np.testing.assert_allclose(oav.to_numpy(), expect, rtol=1e-12)

    def test_limonene_prefers_R(self):
        # 规格 §1.5：1.csv 未拆分对映体取 R 型并披露
        _, label = common.oav_series(self.Xc, "limonene", self.thr, self.lit)
        self.assertTrue(label.startswith("文献档2"), msg=label)
        self.assertIn("200", label, msg=f"limonene 应取 R-(+)-200，实际 {label}")

    def test_no_threshold(self):
        oav, label = common.oav_series(self.Xc, "esters_sum", self.thr, self.lit)
        self.assertEqual(label, "无阈值")
        self.assertTrue(oav.isna().all())


class TestStyleGroups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = common.style_groups()

    def test_22_styles(self):
        self.assertEqual(len(self.groups), 22)

    def test_must_pass_counts(self):
        self.assertEqual(len(self.groups["Tripel"]), 28)
        self.assertEqual(len(self.groups["Kriek"]), 10)
        self.assertEqual(len(self.groups["Lambic"]), 11)
        self.assertEqual(len(self.groups["Pils/Lager"]), 11)

    def test_partition(self):
        all_idx = sorted(i for v in self.groups.values() for i in v)
        self.assertEqual(all_idx, list(range(250)))


class TestSensoryDims(unittest.TestCase):
    def test_50_dims(self):
        dims = common.sensory_dims()
        self.assertEqual(len(dims), 50)
        self.assertEqual(dims[0], "A_malt_all")
        self.assertIn("X4vg", dims)
        self.assertIn("bitternes", dims)
        self.assertIn("overall", dims)

    def test_matches_4csv(self):
        d4 = common.load_raw()[1]
        d4_dims = [c for c in d4.columns if c not in common.ID_COLS]
        self.assertEqual(common.sensory_dims(), d4_dims)

    def test_cached(self):
        self.assertIs(common.sensory_dims(), common.sensory_dims())


class TestProtocolCardDims(unittest.TestCase):
    def test_structure(self):
        pcd = common.protocol_card_dims()
        self.assertEqual(set(pcd.keys()), {"summary_dims", "card_only", "card_dims"})
        self.assertEqual(pcd["card_dims"], 52)
        self.assertEqual(len(pcd["summary_dims"]), 50)
        self.assertEqual(pcd["card_only"], ["A_acetaldehyde", "F_acetaldehyde"])

    def test_variants_normalized(self):
        pcd = common.protocol_card_dims()
        # 变体归一：主表一律 4.csv 规范名
        self.assertNotIn("A_ester_fruity", pcd["summary_dims"])
        self.assertIn("A_esters_fruity", pcd["summary_dims"])
        self.assertIn("F_esters_fruity", pcd["summary_dims"])
        self.assertIn("X4vg", pcd["summary_dims"])
        self.assertNotIn("4vg", pcd["summary_dims"])

    def test_summary_equals_4csv_dims(self):
        pcd = common.protocol_card_dims()
        self.assertEqual(sorted(pcd["summary_dims"]), sorted(common.sensory_dims()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
