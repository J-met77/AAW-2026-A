# -*- coding: utf-8 -*-
"""D7 图表+校验工位测试（TDD 先行）。

覆盖：15 张图渲染不抛错且 PDF+PNG 双出（合成 fixture）、渲染规范（契约 §4）、
m7 汇总键齐全、P06/P06b 对故意破坏的 fixture 报错、对合规 fixture PASS。

运行：python -m unittest tests.test_figures_gate -v   （在 流水线\code 目录下）
一切 fixture 数字均为合成（seed=7），不冒充真实结果。
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR / "src"))
sys.path.insert(0, str(CODE_DIR / "tests"))

import fixture_builders as fb  # noqa: E402

FIG_STEMS_RENDER = [
    "fig1_量纲全景与检出限指纹",
    "fig4_层0性能对S3基线",
    "fig6_共表达网络",
    "fig7_Top3稳定性",
    "fig10_质量门与四件套",
    "fig11_真实风格谱对比",
    "fig12_迁移缺陷OAV对照",
]
FIG_STEMS_FLOW = [
    "fig0_全局技术路线",
    "fig3_三锚定标定路线",
    "fig8_生成与迁移机制",
]
FIG_STEMS_DEEPEN = [
    "fig13_V3结构对比散点",
    "fig14_断链OAV证据",
    "fig15_等级分布与OAVref敏感性",
    "fig16_表面效度热图",
    "fig17_逐维区间信息量",
]


class TempDirsMixin:
    """每个测试类一套临时目录：figures_data + results 合成 fixture。"""

    @classmethod
    def mk_env(cls):
        tmp = tempfile.TemporaryDirectory(prefix="figgate_")
        root = Path(tmp.name)
        results = root / "results"
        figdata = results / "figures_data"  # 镜像真实布局：契约 FIGDATA=results\figures_data
        fb.write_figures_data(figdata)
        fb.write_results(results)
        out = root / "figures_out"
        return tmp, figdata, results, out


class TestRenderStyle(unittest.TestCase):
    def test_rcparams_match_contract(self):
        import matplotlib.pyplot as plt
        import figures_render
        figures_render.setup_style()
        fam = plt.rcParams["font.family"]
        fam_list = fam if isinstance(fam, list) else [fam]
        self.assertIn("Microsoft YaHei", fam_list)
        self.assertEqual(fam_list[0], "Microsoft YaHei")
        self.assertEqual(plt.rcParams["font.size"], 8.5)
        self.assertFalse(plt.rcParams["axes.unicode_minus"])

    def test_okabe_ito_palette(self):
        import figures_render
        for hexv in ("#0072B2", "#E69F00", "#009E73", "#56B4E9", "#D55E00", "#CC79A7", "#F0E442"):
            self.assertIn(hexv, figures_render.OKABE.values())


class TestFiguresRender(TempDirsMixin, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.figdata, cls.results, cls.out = cls.mk_env()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_render_all_dual_output(self):
        import figures_render
        paths = figures_render.main(
            figdata_dir=self.figdata, results_dir=self.results, out_dir=self.out
        )
        self.assertEqual(len(paths), 14)  # 7 图 ×2 格式
        names = {p.name for p in self.out.iterdir()}
        for stem in FIG_STEMS_RENDER:
            self.assertIn(stem + ".pdf", names, stem)
            self.assertIn(stem + ".png", names, stem)
        for p in self.out.iterdir():
            self.assertGreater(p.stat().st_size, 1000, p.name)


class TestFiguresRealSchema(TempDirsMixin, unittest.TestCase):
    """D9 集成前修复回归：fig6/fig7/fig12 读方须兼容 C 工位实际产物列名
    （F2_网络边=源/目标/权重；F3 两表为长表；缺陷约束=OAV_源/OAV_迁移）。
    fixture 已镜像真实 schema，逐图渲染不抛错且双格式落盘。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.figdata, cls.results, cls.out = cls.mk_env()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_fig6_renders_real_edge_columns(self):
        import figures_render
        figs = figures_render.fig6(self.figdata, self.out)
        self.assertEqual(len(figs), 2)

    def test_fig7_renders_long_tables(self):
        """F3 长表口径：频率按方法聚合；Jaccard 按 (version,pair) 透视矩阵。"""
        import figures_render
        figs = figures_render.fig7(self.figdata, self.out)
        self.assertEqual(len(figs), 2)

    def test_fig12_renders_real_oav_columns(self):
        import figures_render
        figs = figures_render.fig12(self.results, self.out)
        self.assertEqual(len(figs), 2)


class TestRunScriptContract(unittest.TestCase):
    """D9 P2-1 回归：run.sh 调用的每个 src 模块必须实际存在
    （figures_export.py 不存在且职能已被三问管线内联覆盖——其调用行已删）。"""

    def test_runsh_references_existing_modules(self):
        run_sh = CODE_DIR / "run.sh"
        self.assertTrue(run_sh.exists())
        missing = []
        for line in run_sh.read_text(encoding="utf-8").splitlines():
            m = re.search(r'\$SRC/([A-Za-z0-9_]+\.py)', line)
            if m and not (CODE_DIR / "src" / m.group(1)).exists():
                missing.append(m.group(1))
        self.assertEqual(missing, [], f"run.sh 引用了不存在的模块：{missing}")


class TestFiguresFlow(TempDirsMixin, unittest.TestCase):
    """流程图三张（fig0/fig3/fig8）：纯 matplotlib 矢量示意，双格式产出。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="figflow_")
        cls.out = Path(cls.tmp.name) / "figures_out"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_flow_all_dual_output(self):
        import figures_flow
        paths = figures_flow.main(out_dir=self.out)
        self.assertEqual(len(paths), 6)  # 3 图 ×2 格式
        names = {p.name for p in self.out.iterdir()}
        for stem in FIG_STEMS_FLOW:
            self.assertIn(stem + ".pdf", names, stem)
            self.assertIn(stem + ".png", names, stem)
        for p in self.out.iterdir():
            self.assertGreater(p.stat().st_size, 1000, p.name)


class TestFiguresDeepen(TempDirsMixin, unittest.TestCase):
    """深化图五张（fig13-17）：D2/D4/D6+D1/D5/S2 数据驱动，双格式产出。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.figdata, cls.results, cls.out = cls.mk_env()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_deepen_all_dual_output(self):
        import figures_deepen
        paths = figures_deepen.main(
            figdata_dir=self.figdata, results_dir=self.results, out_dir=self.out
        )
        self.assertEqual(len(paths), 10)  # 5 图 ×2 格式
        names = {p.name for p in self.out.iterdir()}
        for stem in FIG_STEMS_DEEPEN:
            self.assertIn(stem + ".pdf", names, stem)
            self.assertIn(stem + ".png", names, stem)
        for p in self.out.iterdir():
            self.assertGreater(p.stat().st_size, 1000, p.name)

    def test_fig13_annotates_spearman_and_n(self):
        """fig13 的 y=x 参考线与 Spearman 标注来自数据本身（903 对→n=行数）。"""
        import figures_deepen
        figs = figures_deepen.fig13(self.figdata, self.out)
        self.assertEqual(len(figs), 2)

    def test_fig17_acceptance_line_at_2(self):
        """fig17 验收线=2.0（规格预注册：区间中位宽 ≤2 级），绿色=达标维。"""
        import figures_deepen
        figs = figures_deepen.fig17(self.figdata, self.out)
        self.assertEqual(len(figs), 2)


class TestM7Summary(TempDirsMixin, unittest.TestCase):
    """m7 汇总：V1_validation.json 三问关键验证值齐全；字段缺失→null+注明。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.figdata, cls.results, cls.out = cls.mk_env()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_v1_validation_keys_complete(self):
        import m7_summary
        out_path = Path(self.tmp.name) / "V1_validation.json"
        m7 = m7_summary.main(results_dir=self.results, out_path=out_path)
        self.assertTrue(out_path.exists())
        # 透传返回值 = 落盘内容
        self.assertEqual(m7["_meta"]["missing"], [])

        q1 = m7["q1"]
        self.assertEqual(q1["V3_结构相关vs5csv"], 0.798)
        self.assertEqual(q1["V2_等级翻转率"], 0.309)
        self.assertEqual(q1["V6_区间中位宽度"], 2.02)
        self.assertIn("V6_宽度≤2占比", q1)
        self.assertIn("等级分布", q1)  # 由机读层现算（7 计数）
        self.assertEqual(len(q1["等级分布"]), 7)

        q2 = m7["q2"]
        self.assertEqual(q2["社区数"], 12)
        self.assertEqual(q2["代表集节点数"], 9)
        self.assertEqual(q2["jaccard_pre"], 0.148)
        self.assertEqual(q2["jaccard_post"], 0.231)
        self.assertAlmostEqual(q2["复现最大偏差"], 6.1e-16)

        q3 = m7["q3"]
        self.assertEqual(q3["质量门通过"], 22)
        self.assertEqual(q3["质量门总数"], 22)
        self.assertEqual(set(q3["点名风格NN比"]), {"Tripel", "Kriek", "Lambic", "Pils/Lager"})
        self.assertEqual(q3["化合物级达标"], 44)
        self.assertEqual(q3["化合物级总数"], 44)
        self.assertEqual(q3["感官级达标"], 8)
        self.assertEqual(q3["感官级总数"], 11)
        lo, hi = q3["结构保真区间"]
        self.assertAlmostEqual(lo, 0.02)
        self.assertAlmostEqual(hi, 0.57)

    def test_v1_validation_missing_fields_null_and_noted(self):
        import m7_summary
        empty = Path(self.tmp.name) / "empty_results"
        empty.mkdir(exist_ok=True)
        out_path = Path(self.tmp.name) / "V1_empty.json"
        m7 = m7_summary.main(results_dir=empty, out_path=out_path)
        for sec, keys in [
            ("q1", ["V3_结构相关vs5csv", "V2_等级翻转率", "V6_区间中位宽度"]),
            ("q2", ["社区数", "jaccard_pre", "jaccard_post", "复现最大偏差"]),
            ("q3", ["质量门通过", "化合物级达标", "感官级达标", "结构保真区间"]),
        ]:
            for k in keys:
                self.assertIsNone(m7[sec][k], f"{sec}.{k}")
        self.assertTrue(m7["_meta"]["missing"], "缺失字段须逐一注明")


# ---------------------------------------------------------------------------
# 校验门（p_first_round）：P06 / P06b / P04 / P11
# ---------------------------------------------------------------------------
def _gate_env(prefix: str):
    """校验门专用环境：Q1 交付 fixtures 用模板实测 50 真实规范维名。"""
    import p_first_round
    tmp = tempfile.TemporaryDirectory(prefix=prefix)
    root = Path(tmp.name)
    results = root / "results"
    layout = p_first_round.card_layout()
    dims = list(layout["expected_summary"].keys())
    fb.write_figures_data(results / "figures_data")  # P11 需 S1（enet 均值）
    fb.write_results(results, dims=dims)
    return tmp, root, results, layout, dims


class TestP06(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root, cls.results, cls.layout, cls.dims = _gate_env("p06_")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _broken_results(self, mutate):
        """复制合规 results → 施加破坏 → 返回临时目录。"""
        import shutil
        dst = Path(self.tmp.name) / f"broken_{abs(hash(mutate.__name__)) % 10**8}"
        shutil.copytree(self.results, dst)
        mutate(dst)
        return dst

    @staticmethod
    def _load_csv(d: Path, name: str):
        return pd.read_csv(d / name, encoding="utf-8-sig")

    @staticmethod
    def _save_csv(df, d: Path, name: str):
        df.to_csv(d / name, index=False, encoding="utf-8-sig")

    def test_compliant_fixtures_pass(self):
        import p_first_round
        self.assertEqual(p_first_round.check_p06(self.results), [])

    def test_machine_layer_breaks(self):
        import p_first_round

        def out_of_range(d):
            m = self._load_csv(d, "问题1_感官评分表.csv")
            m.iloc[0, 1] = 7
            self._save_csv(m, d, "问题1_感官评分表.csv")

        def missing_col(d):
            m = self._load_csv(d, "问题1_感官评分表.csv")
            self._save_csv(m.drop(columns=[m.columns[1]]), d, "问题1_感官评分表.csv")

        def fewer_rows(d):
            m = self._load_csv(d, "问题1_感官评分表.csv")
            self._save_csv(m.iloc[:249], d, "问题1_感官评分表.csv")

        def non_integer(d):
            m = self._load_csv(d, "问题1_感官评分表.csv")
            m[m.columns[2]] = m[m.columns[2]].astype(float)
            m.iloc[5, 2] = 2.5
            self._save_csv(m, d, "问题1_感官评分表.csv")

        for mut, expect in [(out_of_range, "0–6"), (missing_col, "列"), (fewer_rows, "250"),
                            (non_integer, "整数")]:
            with self.subTest(mut=mut.__name__):
                failures = p_first_round.check_p06(self._broken_results(mut))
                self.assertTrue(failures, f"{mut.__name__} 应报错")
                self.assertIn("P06.", failures[0])

    def test_interval_layer_breaks(self):
        import p_first_round

        def ci_order(d):
            df = self._load_csv(d, "问题1_连续分与区间.csv")
            df.loc[0, f"{self.dims[0]}_ci_lo"] = df.loc[0, f"{self.dims[0]}_ci_hi"] + 1
            self._save_csv(df, d, "问题1_连续分与区间.csv")

        def note_empty(d):
            df = self._load_csv(d, "问题1_连续分与区间.csv")
            df.loc[0, "A_acetaldehyde_置信标注"] = ""
            self._save_csv(df, d, "问题1_连续分与区间.csv")

        for mut in (ci_order, note_empty):
            with self.subTest(mut=mut.__name__):
                failures = p_first_round.check_p06(self._broken_results(mut))
                self.assertTrue(failures, f"{mut.__name__} 应报错")
                self.assertIn("P06.", failures[0])

    def test_q2_q3_delivery_breaks(self):
        import p_first_round

        def top3_rows(d):
            df = self._load_csv(d, "问题2_Top3清单.csv")
            self._save_csv(df.iloc[:49], d, "问题2_Top3清单.csv")

        def jaccard_rows(d):
            df = self._load_csv(d, "问题2_方法间Jaccard.csv")
            self._save_csv(df.iloc[:1], d, "问题2_方法间Jaccard.csv")

        def migrate_rows(d):
            df = self._load_csv(d, "问题3_迁移结果.csv")
            self._save_csv(df.iloc[:10], d, "问题3_迁移结果.csv")

        def defect_not_all_ok(d):
            df = self._load_csv(d, "问题3_缺陷约束严格口径.csv")
            df.loc[0, "strict_ok"] = False
            self._save_csv(df, d, "问题3_缺陷约束严格口径.csv")

        def named_style_failed(d):
            p = d / "问题3_质量门覆盖.json"
            data = json.loads(p.read_text(encoding="utf-8-sig"))
            data["Tripel"]["passed"] = False
            p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8-sig")

        for mut in (top3_rows, jaccard_rows, migrate_rows, defect_not_all_ok, named_style_failed):
            with self.subTest(mut=mut.__name__):
                failures = p_first_round.check_p06(self._broken_results(mut))
                self.assertTrue(failures, f"{mut.__name__} 应报错")
                self.assertIn("P06.", failures[0])


class TestP06b(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import p_first_round
        cls.tmp, cls.root, cls.results, cls.layout, cls.dims = _gate_env("p06b_")
        cls.machine = pd.read_csv(cls.results / "问题1_感官评分表.csv", encoding="utf-8-sig")
        cls.interval = pd.read_csv(cls.results / "问题1_连续分与区间.csv", encoding="utf-8-sig")
        # 全规模合规卡（251 sheet）一次构造
        cls.card_full = fb.build_card(
            cls.root / "card_full.xlsx", cls.layout, cls.machine, cls.interval, n_cards=250
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_compliant_card_full_scale_passes(self):
        import p_first_round
        failures = p_first_round.check_p06b(self.card_full, self.results, layout=self.layout)
        self.assertEqual(failures, [])

    def _broken_card(self, mode, n_cards=20):
        card = self.root / f"card_brk_{mode}.xlsx"
        fb.build_card(card, self.layout, self.machine, self.interval,
                      n_cards=n_cards, break_mode=mode)
        return card, n_cards

    def test_display_and_tick_breaks_detected(self):
        import p_first_round
        for mode in ("display_value", "missing_tick", "extra_tick", "tick_at_zero"):
            with self.subTest(mode=mode):
                card, n = self._broken_card(mode)
                failures = p_first_round.check_p06b(card, self.results, layout=self.layout,
                                                    n_cards=n)
                self.assertTrue(failures, f"{mode} 应报错")
                self.assertIn("P06b.", failures[0])

    def test_summary_layer_breaks_detected(self):
        import p_first_round
        for mode in ("barnyard", "summary_formula", "no_cache"):
            with self.subTest(mode=mode):
                card, n = self._broken_card(mode)
                failures = p_first_round.check_p06b(card, self.results, layout=self.layout,
                                                    n_cards=n)
                self.assertTrue(failures, f"{mode} 应报错")
                self.assertIn("P06b.", failures[0])

    def test_structure_breaks_detected(self):
        import p_first_round
        for mode in ("sheet_order", "beer_num", "sub_mark"):
            with self.subTest(mode=mode):
                card, n = self._broken_card(mode)
                failures = p_first_round.check_p06b(card, self.results, layout=self.layout,
                                                    n_cards=n)
                self.assertTrue(failures, f"{mode} 应报错")
                self.assertIn("P06b.", failures[0])


class TestP04(unittest.TestCase):
    def test_detector_flags_row_deletion_patterns(self):
        import p_first_round
        dirty = {
            "a.py": ["df = df.dropna(axis=0)", "x = 1"],
            "b.py": ["df = df.dropna()", "df.dropna(axis=1)  # 删列允许"],
            "c.py": ["df = df.dropna(subset=['col'])"],
        }
        hits = p_first_round.scan_redlines(dirty)
        files = {h.split(":")[0] for h in hits}
        self.assertEqual(files, {"a.py", "b.py", "c.py"})
        self.assertEqual(len(hits), 3)  # axis=1 不计入
        self.assertEqual(p_first_round.scan_redlines({"clean.py": ["x = df.fillna(0)"]}), [])

    def test_real_src_currently_clean(self):
        import p_first_round
        hits = p_first_round.check_p04(CODE_DIR / "src")
        self.assertEqual(hits, [])


class TestP11(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root, cls.results, cls.layout, cls.dims = _gate_env("p11_")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_paper_absent_skips(self):
        import p_first_round
        status, lines = p_first_round.check_p11(self.root / "论文", self.results)
        self.assertEqual(status, "SKIP")
        self.assertTrue(any("跳过" in ln for ln in lines))

    def test_paper_with_matching_numbers_passes(self):
        import p_first_round
        paper = self.root / "论文"
        paper.mkdir(exist_ok=True)
        s1 = pd.read_csv(self.results / "figures_data" / "S1_层0逐维性能对S3.csv", encoding="utf-8-sig")
        mach = pd.read_csv(self.results / "问题1_感官评分表.csv", encoding="utf-8-sig")
        vals = mach[[c for c in mach.columns if c != "beer"]].to_numpy().ravel()
        dist = [int((vals == L).sum()) for L in range(7)]
        body = (
            f"V3 结构相关 {0.798:.3f}；ENet 均值 R² {s1['enet_r2'].mean():.3f}；"
            f"区间中位宽 {2.02:.2f}；翻转率 {0.309:.3f}；跳级率 {0.081:.3f}；"
            f"双轨中位 ρ {0.487:.3f}；社区数 {12}；代表集 {9}；"
            f"Jaccard {0.148:.3f}→{0.231:.3f}；化合物级 {44}/{44}；感官级 {8}/{11}；"
            f"质量门 {22}/{22}；等级 0 级计数 {dist[0]}；复现偏差 6.1e-16；"
            f"迁移中位缩短率 0.371。"
            f"上述差异均以口径澄清呈现。"  # 合规措辞（不含任何红线词）
        )
        (paper / "paper.md").write_text(body, encoding="utf-8")
        status, lines = p_first_round.check_p11(paper, self.results)
        self.assertEqual(status, "PASS", lines)

    def test_paper_missing_number_or_redword_fails(self):
        import p_first_round
        paper = self.root / "论文2"
        paper.mkdir(exist_ok=True)
        (paper / "paper.md").write_text("V3 结构相关 0.798。", encoding="utf-8")
        status, lines = p_first_round.check_p11(paper, self.results)
        self.assertEqual(status, "FAIL")
        self.assertTrue(any("对账" in ln or "缺席" in ln for ln in lines))

        paper3 = self.root / "论文3"
        paper3.mkdir(exist_ok=True)
        (paper3 / "paper.md").write_text("全部数字齐备，但涉嫌声明错误。", encoding="utf-8")
        status, lines = p_first_round.check_p11(paper3, self.results)
        self.assertEqual(status, "FAIL")
        self.assertTrue(any("措辞" in ln for ln in lines))


class TestGateMain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root, cls.results, cls.layout, cls.dims = _gate_env("gate_")
        machine = pd.read_csv(cls.results / "问题1_感官评分表.csv", encoding="utf-8-sig")
        interval = pd.read_csv(cls.results / "问题1_连续分与区间.csv", encoding="utf-8-sig")
        fb.build_card(cls.results / "问题1_感官评分表_卡片版.xlsx", cls.layout,
                      machine, interval, n_cards=250)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_full_gate_passes_on_compliant_fixtures(self):
        import p_first_round
        out_md = self.root / "评审" / "P首轮_程序化校验.md"
        report = p_first_round.main(
            results_dir=self.results, paper_dir=self.root / "论文_none",
            card_path=self.results / "问题1_感官评分表_卡片版.xlsx",
            out_path=out_md,
        )
        self.assertEqual(report["总体"], "PASS", report)
        self.assertTrue(out_md.exists())
        text = out_md.read_text(encoding="utf-8")
        for key in ("P06", "P06b", "P04", "P11"):
            self.assertIn(key, text)


if __name__ == "__main__":
    unittest.main()
