# -*- coding: utf-8 -*-
"""test_common.py —— MOD-01 §六 seam S-1..S-5（T01/T02）。

标准库 unittest（不新增依赖）。真实档 schema 断言直接跑（快、确定性）；
重计算类冒烟在 test_q1_pipeline.py 的 SLOW 层。
"""
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import common  # noqa: E402


class TestS1SeedOf(unittest.TestCase):
    """S-1 seed_of 纯函数值（契约 §2 / 裁定书 §六）。"""

    def test_seed_of_values(self):
        self.assertEqual(common.seed_of(1, 0), 1042)
        self.assertEqual(common.seed_of(22, 0), 22042)
        self.assertEqual(common.seed_of(31, 7), 31049)

    def test_seed_of_default_sub(self):
        self.assertEqual(common.seed_of(1), 1042)
        self.assertEqual(common.seed_of(11), 11042)

    def test_path_constants(self):
        for p in (common.ATT, common.PIPE, common.DERIVED, common.RESULTS, common.FIGDATA, common.ZEN):
            self.assertTrue(os.path.isdir(p), p)
        self.assertTrue(common.MASTER_SEED == 42)
        self.assertEqual(common.ID_COLS, ["beer", "beer_id", "tasting_category_fine"])
        self.assertEqual(common.MUST_PASS_STYLES, ["Tripel", "Kriek", "Lambic", "Pils/Lager"])


class TestS1SbRootResolution(unittest.TestCase):
    """S-1 沙箱根可移植解析（回修 B1：P10 硬编码路径 / P15 配置错误延迟到首次 I/O）。

    模块常量在 import 时定型，进程内无法重演 → 子进程隔离驱动。
    判据=候选根下 附件\\1.csv 存在（模块加载即断言）。骨架附件 1.csv 仅为
    存在性探针（模块加载只断言存在、不读内容），非数据替身。
    """

    HERE = os.path.dirname(os.path.abspath(__file__))
    SRC = os.path.abspath(os.path.join(HERE, "..", "src"))
    SCRATCH = os.path.join(HERE, "_tmp_pathres")

    @classmethod
    def setUpClass(cls):
        os.makedirs(cls.SCRATCH, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.SCRATCH, ignore_errors=True)

    def _mk_root(self, name: str, with_attachment: bool) -> str:
        root = os.path.join(self.SCRATCH, name)
        os.makedirs(root, exist_ok=True)
        if with_attachment:
            att = os.path.join(root, "附件")
            os.makedirs(att, exist_ok=True)
            with open(os.path.join(att, "1.csv"), "wb") as f:
                f.write(b"beer,beer_id\nx,1\n")  # 存在性探针，不会被读取
        return root

    def _child_import(self, src_dir: str, env_over: dict) -> subprocess.CompletedProcess:
        code = "import common,sys; sys.stdout.write(common.ATT)"
        env = {k: v for k, v in os.environ.items() if k != "MATHORCUP_SB_ROOT"}
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONPATH"] = src_dir
        env.update(env_over)
        return subprocess.run([sys.executable, "-c", code], capture_output=True,
                              cwd=self.SCRATCH, env=env)

    def test_env_var_root_wins_when_set(self):
        # ① MATHORCUP_SB_ROOT 有效（其下有 附件\1.csv）→ 接管解析（P10 可移植主通道）
        root = self._mk_root("envroot", with_attachment=True)
        p = self._child_import(self.SRC, {"MATHORCUP_SB_ROOT": root})
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        self.assertEqual(p.stdout.decode("utf-8"), os.path.join(root, "附件"))

    def test_env_var_invalid_halts_at_import(self):
        # ① 无效（缺 附件\1.csv）→ import 即停（P15：错误不再延迟到首次读文件）
        root = self._mk_root("envbad", with_attachment=False)
        p = self._child_import(self.SRC, {"MATHORCUP_SB_ROOT": root})
        self.assertNotEqual(p.returncode, 0, p.stdout.decode("utf-8", "replace"))
        self.assertIn("MATHORCUP_SB_ROOT", p.stderr.decode("utf-8", "replace"))

    def test_file_backtrack_when_env_unset(self):
        # ② 未设环境变量：__file__ 回溯 parents[3]——复制代码树+骨架附件，
        #    解析须跟随文件位置而非任何硬编码根（P10）
        root = self._mk_root("fback", with_attachment=True)
        src_copy = os.path.join(root, "流水线", "code", "src")
        os.makedirs(src_copy)
        for fn in os.listdir(self.SRC):
            if fn.endswith(".py"):
                shutil.copy2(os.path.join(self.SRC, fn), src_copy)
        p = self._child_import(src_copy, {})
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        self.assertEqual(p.stdout.decode("utf-8"), os.path.join(root, "附件"))

    def test_default_resolves_real_sandbox(self):
        # 真树+无环境变量：解析到真实沙箱根（tests 目录 parents[2]，与 src 的
        # parents[3] 同一约定）且附件档在位——原部署行为回归守卫
        p = self._child_import(self.SRC, {})
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        expected_root = str(Path(self.HERE).resolve().parents[2])
        self.assertEqual(p.stdout.decode("utf-8"), os.path.join(expected_root, "附件"))


class TestS3RealArchives(unittest.TestCase):
    """S-3 真实档断言（234/43/52/50/22 + 五类计数）。"""

    def test_load_raw_shapes(self):
        d1, d4, d5, d6, d7 = common.load_raw()
        self.assertEqual(d1.shape, (250, 234))
        self.assertEqual(d4.shape, (250, 53))
        self.assertEqual(d5.shape, (50, 50))
        self.assertEqual(d6.shape, (44, 50))
        self.assertEqual(d7.shape, (250, 189))

    def test_load_dict(self):
        dd = common.load_dict()
        self.assertEqual(dd.shape, (234, 2))
        self.assertEqual(dd.columns.tolist(), ["列名", "量纲类别"])
        counts = dd["量纲类别"].value_counts().to_dict()
        self.assertEqual(counts, {"log10浓度": 173, "原始浓度": 48, "理化log10": 6,
                                  "派生汇总": 4, "标识符": 3})

    def test_load_thresholds(self):
        thr = common.load_thresholds()
        self.assertEqual(len(thr), 43)
        for k, (v, u) in thr.items():
            self.assertTrue(np.isfinite(v) and v > 0, (k, v))
        # 规格 §1.5 点名值
        self.assertAlmostEqual(thr["ethanol..v.v."][0], 1.757256, places=5)
        self.assertAlmostEqual(thr["DMS"][0], 17.25, places=6)
        self.assertAlmostEqual(thr["X4VG"][0], 0.206333, places=5)
        self.assertEqual(thr["linalool"][1], "mg/L")

    def test_load_lit_thresholds(self):
        lit, oav_ref = common.load_lit_thresholds()
        self.assertEqual(oav_ref, 10.0)
        self.assertAlmostEqual(lit["X.E..2.nonenal"][0], 0.05, places=8)   # t2n 档2-a 主值
        self.assertAlmostEqual(lit["eugenol"][0], 40.0, places=8)          # 档2-b
        self.assertAlmostEqual(lit["limonene"][0], 200.0, places=8)        # R 型主值
        # 敏感性行不入主字典：0.035/0.1/500 不得作为主值出现
        self.assertNotIn(0.035, [v for v, _ in lit.values()])

    def test_missing_archive_halts(self):
        with self.assertRaises(Exception):
            common.load_dict(path=os.path.join(common.DERIVED, "不存在_量纲字典.csv"))

    def test_threshold_cache_fallback(self):
        # MOD-01 §七 唯一允许的直读例外：中间档缺失→回退直读 8.xlsx 重建，仍得 43 条
        thr = common.load_thresholds(path=os.path.join(common.DERIVED, "中间档", "不存在_官方阈值表.csv"))
        self.assertEqual(len(thr), 43)
        in_place = common.load_thresholds()
        self.assertEqual(set(thr), set(in_place))
        for k in thr:
            # 缓存 CSV 落盘有舍入（6 位有效），重建一致性按相对偏差 <1e-5
            self.assertTrue(abs(thr[k][0] - in_place[k][0]) <= 1e-5 * abs(in_place[k][0]), k)

    def test_csv_read_explicit_utf8(self):
        # 读文本显式 utf-8（工程纪律自检：1.csv 首行可读）
        d1 = pd.read_csv(os.path.join(common.ATT, "1.csv"), encoding="utf-8", nrows=2)
        self.assertEqual(d1.shape[0], 2)


class TestS2FeatureSpaceSynthetic(unittest.TestCase):
    """S-2 feature_space 合成 5 行三量纲类逐值断言（R01）。"""

    def _synthetic(self):
        d1 = pd.DataFrame({
            "beer": ["a", "b", "c", "d", "e"],
            "beer_id": [1, 2, 3, 4, 5],
            "tasting_category_fine": ["A", "A", "B", "B", "B"],
            "col_raw": [1.0, np.nan, 4.0, 0.0, 8.0],       # 原始浓度（含缺失与 0）
            "col_log": [0.0, np.nan, 1.0, 2.0, -1.0],      # log10浓度（含缺失）
            "col_sum": [2.0, 2.0, 2.0, 2.0, 2.0],          # 派生汇总
        })
        dd = pd.DataFrame({"列名": ["beer", "beer_id", "tasting_category_fine",
                                    "col_raw", "col_log", "col_sum"],
                           "量纲类别": ["标识符", "标识符", "标识符",
                                        "原始浓度", "log10浓度", "派生汇总"]})
        return d1, dd

    def test_impute_then_transform(self):
        d1, dd = self._synthetic()
        Xn, Xc = common.feature_space(d1, dd)
        # 插补：col_raw 组 A（行0/1）中位=1.0 补行1；组 B（行2/3/4）中位=4.0（0 保留）
        exp_raw = np.array([1.0, 1.0, 4.0, 0.0, 8.0])
        # col_log 组 A 中位 0.0；组 B [1,2,-1] 中位 1.0
        exp_log_imp = np.array([0.0, 0.0, 1.0, 2.0, -1.0])
        # ε=0.5×插补后最小正值（0/负不计入亦不剔除）
        eps_raw = 0.5 * 1.0      # 正值 {1,1,4,8} 最小 1
        eps_sum = 0.5 * 2.0
        np.testing.assert_allclose(Xc["col_raw"].to_numpy(), exp_raw)
        np.testing.assert_allclose(Xc["col_log"].to_numpy(), 10.0 ** exp_log_imp)
        np.testing.assert_allclose(Xc["col_sum"].to_numpy(), 2.0)
        np.testing.assert_allclose(Xn["col_log"].to_numpy(), exp_log_imp)
        np.testing.assert_allclose(Xn["col_raw"].to_numpy(), np.log10(exp_raw + eps_raw))
        np.testing.assert_allclose(Xn["col_sum"].to_numpy(), np.log10(2.0 + eps_sum))
        self.assertFalse(Xn.isna().any().any())
        self.assertFalse(Xc.isna().any().any())
        self.assertTrue(np.isfinite(Xc.to_numpy()).all())
        # 标识符三列不在特征空间
        for c in common.ID_COLS:
            self.assertNotIn(c, Xn.columns)
            self.assertNotIn(c, Xc.columns)
        self.assertEqual(Xn.shape, (5, 3))
        self.assertEqual(Xc.shape, (5, 3))

    def test_real_feature_space_shape(self):
        Xn, Xc = common.feature_space()
        d1 = common.load_raw()[0]
        self.assertEqual(Xn.shape, (250, 231))
        self.assertEqual(Xc.shape, (250, 231))
        self.assertFalse(Xn.isna().any().any())
        self.assertTrue(np.isfinite(Xc.to_numpy()).all())
        # 列=1.csv 231 特征列原序
        feats = [c for c in d1.columns if c not in common.ID_COLS]
        self.assertEqual(Xn.columns.tolist(), feats)


class TestS4OavSeriesSynthetic(unittest.TestCase):
    """S-4 oav_series：档序、单位换算、标注串。"""

    def _xc(self, vals, col):
        return pd.DataFrame({col: vals})

    def test_official_tier1(self):
        thr = {"DMS": (17.25, "ug/L")}
        Xc = self._xc([17.25, 172.5, 1.725], "DMS")
        oav, label = common.oav_series(Xc, "DMS", thr, {})
        np.testing.assert_allclose(oav.to_numpy(), [1.0, 10.0, 0.1])
        self.assertIn("官方档1", label)

    def test_literature_tier2(self):
        lit = {"eugenol": (40.0, "二手性质披露")}
        Xc = self._xc([40.0, 80.0], "eugenol")
        oav, label = common.oav_series(Xc, "eugenol", {}, lit)
        np.testing.assert_allclose(oav.to_numpy(), [1.0, 2.0])
        self.assertIn("文献档2", label)

    def test_unit_alignment(self):
        # g/L 列 vs g/L 阈值；mg/L 列 vs mg/L 阈值（裁定书 §四-2 统一 μg/L）
        thr = {"acetic_acid.g.L.": (0.14025, "g/L"), "lactic_acid.mg.L.": (416.667, "mg/L")}
        Xc = pd.DataFrame({"acetic_acid.g.L.": [0.14025, 1.4025],
                           "lactic_acid.mg.L.": [416.667, 41.6667]})
        oav1, _ = common.oav_series(Xc, "acetic_acid.g.L.", thr, {})
        oav2, _ = common.oav_series(Xc, "lactic_acid.mg.L.", thr, {})
        np.testing.assert_allclose(oav1.to_numpy(), [1.0, 10.0])
        np.testing.assert_allclose(oav2.to_numpy(), [1.0, 0.1])

    def test_physicochemical_native_ratio(self):
        # 理化锚（IBU/%vol）原生量纲比值：Xc=10^x 与阈值同量纲
        thr = {"bitterness": (5.0, "IBU"), "ethanol..v.v.": (1.757256, "v/v")}
        Xc = pd.DataFrame({"bitterness": [10.0, 20.0], "ethanol..v.v.": [1.757256, 3.514512]})
        oav_b, lab_b = common.oav_series(Xc, "bitterness", thr, {})
        oav_e, _ = common.oav_series(Xc, "ethanol..v.v.", thr, {})
        np.testing.assert_allclose(oav_b.to_numpy(), [2.0, 4.0])
        np.testing.assert_allclose(oav_e.to_numpy(), [1.0, 2.0])
        self.assertIn("官方档1", lab_b)

    def test_missing_threshold_raises(self):
        # 官方/文献都不在 → 由调用方防（此处 KeyError 语义）
        with self.assertRaises(KeyError):
            common.oav_series(self._xc([1.0], "unknown"), "unknown", {}, {})


class TestS5Rosters(unittest.TestCase):
    """S-5 sensory_dims/style_groups/protocol_card_dims 真实档。"""

    def test_sensory_dims(self):
        dims = common.sensory_dims()
        self.assertEqual(len(dims), 50)
        self.assertIn("X4vg", dims)
        self.assertIn("bitternes", dims)  # 4.csv 原拼写

    def test_style_groups(self):
        sg = common.style_groups()
        self.assertEqual(len(sg), 22)
        self.assertIn("Pils/Lager", sg)  # 拼写红线：斜杠原值
        n = sum(len(v) for v in sg.values())
        self.assertEqual(n, 250)
        self.assertEqual(len(set(sg["Pils/Lager"])), len(sg["Pils/Lager"]))

    def test_protocol_card_dims(self):
        pc = common.protocol_card_dims()
        self.assertEqual(pc["summary_dims"], 50)
        self.assertEqual(pc["card_only"], ["A_acetaldehyde", "F_acetaldehyde"])
        self.assertEqual(len(pc["card_dims"]), 52)
        # 多重集闭合：card_dims = sensory_dims ∪ card_only
        from collections import Counter
        self.assertEqual(Counter(pc["card_dims"]),
                         Counter(common.sensory_dims()) + Counter(pc["card_only"]))
        # 强度 28 + 子项 24
        m = pd.read_csv(os.path.join(common.DERIVED, "中间档", "3xlsx_52维映射.csv"),
                        encoding="utf-8-sig")
        vc = m["行类型"].value_counts().to_dict()
        self.assertEqual(vc.get("强度", 0), 28)
        self.assertEqual(vc.get("子项", 0), 24)


if __name__ == "__main__":
    unittest.main(verbosity=2)
