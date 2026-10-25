# -*- coding: utf-8 -*-
"""D7 阶段1 产物测试：数据考据六件（契约 §3 阶段1）。

测试先行：本文件先于阶段1 脚本实现编写，先跑红、实现后跑绿。
前置：阶段1 六脚本已执行（run.sh 或单独执行 data_derived\scripts\）。
运行：python -m unittest tests.test_stage1 -v   （在 流水线\code 目录下）
"""
import sys
import unittest
from pathlib import Path

import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR / "src"))

import common  # noqa: E402

DERIVED = common.DERIVED
DICT_CSV = DERIVED / "量纲字典-正式版.csv"
MAP_CSV = DERIVED / "命名映射-终版.csv"
BRIDGE_CSV = DERIVED / "感官标签桥接表.csv"
NAN_MD = DERIVED / "7csv_NaN处理报告.md"
LIT_CSV = DERIVED / "文献阈值表.csv"
OAVREF_CSV = DERIVED / "OAV_ref锚点表.csv"

STRUCTURAL_7CSV = ["palate_acetaldehyde", "palate_acetate", "palate_dentist"]


def read_csv_sig(path, **kw):
    """以 utf-8-sig 读取（与写入口径一致）。"""
    return pd.read_csv(path, encoding="utf-8-sig", **kw)


class TestDictCSV(unittest.TestCase):
    """量纲字典-正式版.csv：234 行全覆盖、类别计数、红线抽查。"""

    @classmethod
    def setUpClass(cls):
        cls.dd = read_csv_sig(DICT_CSV)
        cls.d1 = common.load_raw()[0]
        cls.by_class = cls.dd.groupby("量纲类别")["列名"].apply(list).to_dict()

    def test_file_exists(self):
        self.assertTrue(DICT_CSV.is_file())

    def test_234_full_coverage(self):
        self.assertEqual(len(self.dd), 234)
        self.assertEqual(set(self.dd["列名"]), set(self.d1.columns))
        self.assertEqual(self.dd["列名"].nunique(), 234, "列名不得重复")

    def test_class_counts_match_spec(self):
        # 规格 §1.3：log10 浓度 173 + 原始浓度 48 + 理化 log10 6 + 派生汇总 4 + 标识符 3
        counts = self.dd["量纲类别"].value_counts().to_dict()
        self.assertEqual(counts.get("log10浓度"), 173, msg=counts)
        self.assertEqual(counts.get("原始浓度"), 48)
        self.assertEqual(counts.get("理化log10"), 6)
        self.assertEqual(counts.get("派生汇总"), 4)
        self.assertEqual(counts.get("标识符"), 3)

    def test_physchem_six(self):
        phys = set(self.by_class.get("理化log10", []))
        self.assertEqual(
            phys,
            {"pH", "bitterness", "ethanol..v.v.", "color.EBC.", "CO2.PSI.", "glycerol"},
            msg="理化 log10 6 列须为 pH/bitterness/ethanol/color.EBC./CO2.PSI./glycerol",
        )

    def test_spec_redline_raw_three(self):
        # 规格 §1.3 点名：ethyl.butyrate / ethyl.isobutyrate / hexyl.acetate 实测 raw
        for c in ["ethyl.butyrate", "ethyl.isobutyrate", "hexyl.acetate"]:
            self.assertEqual(self.dd.set_index("列名").loc[c, "量纲类别"], "原始浓度")

    def test_identifiers_and_derived(self):
        self.assertEqual(set(self.by_class.get("标识符", [])), set(common.ID_COLS))
        self.assertEqual(set(self.by_class.get("派生汇总", [])), common.DERIVED_SUM)

    def test_shared_cols_have_reconciliation(self):
        # 共享 70 列须有校准集对账证据（对账列名非空）
        dd = self.dd.set_index("列名")
        cal = pd.read_excel(common.ATT / "8.xlsx", sheet_name="Calibrated chemical dataset")
        cal_feat = set(cal.columns) - {"beer", "beer_id", "tasting_category_fine"}
        col = "校准集列名" if "校准集列名" in dd.columns else None
        self.assertIsNotNone(col, msg="字典须含校准对账证据列")
        n_with = dd[col].notna().sum()
        self.assertGreaterEqual(n_with, 70, msg=f"对账证据列覆盖 {n_with}，应≥70 共享列")
        # 抽查对账判定
        self.assertEqual(dd.loc["DMS", "量纲类别"], "log10浓度")
        self.assertEqual(dd.loc["CS2", "量纲类别"], "log10浓度")
        self.assertEqual(dd.loc["X2.3.butanedione", "量纲类别"], "原始浓度")

    def test_utf8_sig(self):
        raw = DICT_CSV.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), msg="产物 CSV 须 utf-8-sig")


class TestMappingFinal(unittest.TestCase):
    """命名映射-终版.csv：231 条、全量 Spearman 验证通过、fuzzy 排他性证据。"""

    @classmethod
    def setUpClass(cls):
        cls.mp = read_csv_sig(MAP_CSV)

    def test_file_exists(self):
        self.assertTrue(MAP_CSV.is_file())

    def test_231_rows(self):
        self.assertEqual(len(self.mp), 231)

    def test_columns(self):
        for c in ["name_2csv", "col_1csv", "match_type"]:
            self.assertIn(c, self.mp.columns)

    def test_all_verified(self):
        # 全量行须有验证通过标记且偏差 ~0
        for c in ["验证通过", "spearman最大偏差"]:
            self.assertIn(c, self.mp.columns, msg="终版须含验证结论列")
        self.assertTrue(self.mp["验证通过"].all(), msg="存在未通过验证的映射行")
        self.assertLess(self.mp["spearman最大偏差"].max(), 1e-9)

    def test_fuzzy_evidence(self):
        fz = self.mp[self.mp["match_type"].astype(str).str.contains("fuzzy")]
        self.assertGreater(len(fz), 0)
        self.assertIn("argmin排他", self.mp.columns, msg="fuzzy 须有全列扫描排他性证据")
        # 排他 = 该行 col_1csv 是全 231 列扫描的唯一最优
        self.assertTrue(fz["argmin排他"].all(), msg="存在非排他 fuzzy 条目")

    def test_match_types(self):
        # 与初版同源（231 条初版全量复核，不经手改）
        init = read_csv_sig(common.PIPE.parent / "输入" / "命名映射-2csv到1csv-初版.csv")
        self.assertEqual(len(init), 231)
        merged = self.mp.merge(
            init, on=["name_2csv", "col_1csv", "match_type"], how="left", indicator=True
        )
        self.assertEqual((merged["_merge"] == "both").sum(), 231,
                         msg="终版与初版映射内容须一致（验证器只复核不改写）")

    def test_utf8_sig(self):
        self.assertTrue(MAP_CSV.read_bytes().startswith(b"\xef\xbb\xbf"))


class TestBridgeCSV(unittest.TestCase):
    """感官标签桥接表.csv：94 行全通（50 五csv长名 + 44 六csv化合物名）。"""

    @classmethod
    def setUpClass(cls):
        cls.br = read_csv_sig(BRIDGE_CSV)
        cls.d1, cls.d4, cls.d5, cls.d6, _ = common.load_raw()
        cls.dims4 = set(common.sensory_dims())

    def test_file_exists(self):
        self.assertTrue(BRIDGE_CSV.is_file())

    def test_94_rows_all_pass(self):
        self.assertEqual(len(self.br), 94)

    def test_pinned_columns(self):
        for c in ["原始名称", "桥接目标代码"]:
            self.assertIn(c, self.br.columns)
        self.assertFalse(self.br["桥接目标代码"].isna().any(), msg="94/94 全通，目标代码不得缺失")

    def test_source_split_50_plus_44(self):
        # 4 个化合物名（Diacetyl/Acetic acid/Lactic acid/Dimethyl sulfide）与
        # 5.csv 长名同名异义，必须按 来源表 列分组
        self.assertIn("来源表", self.br.columns)
        n5 = (self.br["来源表"].astype(str).str.contains("5")).sum()
        n6 = (self.br["来源表"].astype(str).str.contains("6")).sum()
        self.assertEqual((n5, n6), (50, 44))
        names5 = self.br.loc[self.br["来源表"].astype(str).str.contains("5"), "原始名称"]
        self.assertEqual(set(names5.astype(str)), {str(x) for x in self.d5.index})
        names6 = self.br.loc[self.br["来源表"].astype(str).str.contains("6"), "原始名称"]
        self.assertEqual(set(names6.astype(str)), {str(x) for x in self.d6.index})

    def test_targets_resolvable(self):
        is5 = self.br["来源表"].astype(str).str.contains("5")
        t5 = set(self.br.loc[is5, "桥接目标代码"])
        self.assertTrue(t5 <= self.dims4, msg=f"5.csv 桥接目标须为 4.csv 维代码，越界: {t5 - self.dims4}")
        self.assertEqual(len(t5), 50)
        t6 = set(self.br.loc[~is5, "桥接目标代码"])
        self.assertTrue(t6 <= set(self.d1.columns),
                        msg=f"6.csv 桥接目标须为 1.csv 列，越界: {t6 - set(self.d1.columns)}")
        self.assertEqual(len(t6), 44)

    def test_utf8_sig(self):
        self.assertTrue(BRIDGE_CSV.read_bytes().startswith(b"\xef\xbb\xbf"))


class Test7CsvNanReport(unittest.TestCase):
    def test_exists_and_content(self):
        self.assertTrue(NAN_MD.is_file())
        text = NAN_MD.read_text(encoding="utf-8")
        for c in STRUCTURAL_7CSV:
            self.assertIn(c, text, msg=f"报告须点名结构性缺失列 {c}")
        self.assertIn("250", text)
        # 三列 100% 缺失判定 + 不插补政策在场
        self.assertIn("结构性", text)
        self.assertIn("插补", text)


class TestLitThresholdCSV(unittest.TestCase):
    """文献阈值表.csv：规格 §1.5 内联常量逐字生成。"""

    @classmethod
    def setUpClass(cls):
        cls.lit = read_csv_sig(LIT_CSV)

    def test_exists_and_schema(self):
        self.assertTrue(LIT_CSV.is_file())
        for c in ["compound", "sensory_dimension", "threshold_value", "unit",
                  "source_citation", "DOI_or_link", "类别", "备注"]:
            self.assertIn(c, self.lit.columns)

    def test_core_values(self):
        t = self.lit
        t2n = t[t["compound"].astype(str).str.contains("2.nonenal")]
        self.assertTrue((t2n["threshold_value"] == 0.05).any(), msg="t2n 主值 0.05")
        self.assertTrue((t2n["threshold_value"] == 0.035).any(), msg="t2n 敏感性下界 0.035")
        self.assertTrue((t2n["threshold_value"] == 0.1).any(), msg="t2n 敏感性上界 0.1")
        self.assertTrue((t2n["sensory_dimension"] == "stale_hops").all())
        self.assertAlmostEqual(
            float(t[t["compound"].astype(str).str.contains("eugenol")]["threshold_value"].iloc[0]), 40)
        lim = t[t["compound"].astype(str).str.contains("limonene")]
        r_row = lim[lim["compound"].astype(str).str.contains("R")]
        self.assertAlmostEqual(float(r_row["threshold_value"].iloc[0]), 200)
        self.assertTrue((lim["sensory_dimension"] == "orange").all())
        ibu = t[t["sensory_dimension"] == "bitterness"]
        self.assertGreaterEqual(len(ibu), 1)

    def test_doi_for_grade2(self):
        g2 = self.lit[self.lit["类别"].astype(str).str.startswith("档2")]
        self.assertGreaterEqual(len(g2), 4)
        self.assertTrue(g2["DOI_or_link"].astype(str).str.strip().ne("").all()
                        and g2["DOI_or_link"].notna().all(),
                        msg="档2 行须带 DOI/链接")

    def test_utf8_sig(self):
        self.assertTrue(LIT_CSV.read_bytes().startswith(b"\xef\xbb\xbf"))


class TestOavRefCSV(unittest.TestCase):
    def test_exists_and_values(self):
        self.assertTrue(OAVREF_CSV.is_file())
        t = read_csv_sig(OAVREF_CSV)
        text = " ".join(t.astype(str).fillna("").values.ravel())
        self.assertIn("10", text, msg="OAV_ref 主锚 10")
        self.assertIn("100", text, msg="敏感性 [10,100]")
        self.assertTrue(t.shape[0] >= 2, msg="至少含主锚与敏感性两档")
        self.assertTrue(t.notna().all().all())

    def test_utf8_sig(self):
        self.assertTrue(OAVREF_CSV.read_bytes().startswith(b"\xef\xbb\xbf"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
