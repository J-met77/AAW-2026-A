# -*- coding: utf-8 -*-
"""MOD-07 §七 测试 seam：figures 四模块（export/render/flow/deepen）。

T23：渲染基座（figures_common 私有助手 + fig17 首图）。
T24：render 主组 fig1/fig4/fig6/fig7。
T25：render 补充组 fig10/fig11/fig12。
T26：deepen 图组 fig13–16 + 15 图清单收口。
T27：flow 示意图组 fig0/fig3/fig8。
T28：figures_export 契约导出与对表（S-1）。
全部为 fixture 态（合成契约 CSV，不读真实附件/results 真件）。
"""
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
for p in (str(SRC), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import fixtures_results as fx  # noqa: E402  测试夹具库（tests\fixtures_results.py）


def _render_no_glyph_warning(fn, *args, **kw):
    """执行渲染并捕获 matplotlib 缺字告警（MOD-07 S-2：中文缺字=停机项）。"""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fn(*args, **kw)
    glyphs = [w for w in caught if "missing from font" in str(w.message)]
    return glyphs


class T23RenderBase(unittest.TestCase):
    """T23 渲染基座：色板/双出/300dpi/中文字体/fig17 首图。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fig_t23_"))
        self.figdata = self.tmp / "figures_data"
        self.figdata.mkdir(parents=True, exist_ok=True)
        self.out = self.tmp / "figures"

    def test_okabe_ito_palette_literal(self):
        import figures_common as fc
        self.assertEqual(
            fc.OKABE_ITO,
            ["#000000", "#E69F00", "#56B4E9", "#009E73",
             "#F0E442", "#0072B2", "#D55E00", "#CC79A7"],
        )
        self.assertEqual(fc.DPI, 300)
        self.assertEqual(fc.FONT_FAMILY, "Microsoft YaHei")

    def test_fig17_renders_pdf_png_300dpi_no_glyph_warning(self):
        import figures_render as fr
        fx.write_s2(self.figdata)
        glyphs = _render_no_glyph_warning(
            fr.render_fig17, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        for ext in ("pdf", "png"):
            p = self.out / f"fig17_逐维区间信息量.{ext}"
            self.assertTrue(p.exists() and p.stat().st_size > 0, f"缺 {p}")
        from PIL import Image
        with Image.open(self.out / "fig17_逐维区间信息量.png") as im:
            dpi = im.info.get("dpi")
            self.assertIsNotNone(dpi)
            # PNG pHYs 按像素/米整数量化（300dpi -> 299.9994），容差 0.05
            self.assertAlmostEqual(dpi[0], 300.0, delta=0.05)
            self.assertAlmostEqual(dpi[1], 300.0, delta=0.05)


class T24RenderMain(unittest.TestCase):
    """T24 render 主组：fig1 量纲全景+检出限指纹 / fig4 层0对S3 / fig6 共表达网络 / fig7 Top-3 稳定性。"""

    EXPECT = {
        1: "fig1_量纲全景与检出限指纹",
        4: "fig4_层0性能对S3",
        6: "fig6_共表达网络",
        7: "fig7_Top3稳定性",
    }

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fig_t24_"))
        cls.figdata = cls.tmp / "figures_data"
        cls.out = cls.tmp / "figures"
        fx.write_f1a(cls.figdata)
        fx.write_f1b(cls.figdata, n=12)
        fx.write_s1(cls.figdata)
        fx.write_f2(cls.figdata, n_nodes=20)
        fx.write_f3(cls.figdata)

    def _assert_both(self, name):
        for ext in ("pdf", "png"):
            p = self.out / f"{name}.{ext}"
            self.assertTrue(p.exists() and p.stat().st_size > 0, f"缺 {p}")

    def test_fig1_renders(self):
        import figures_render as fr
        glyphs = _render_no_glyph_warning(fr.render_fig1, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[1])

    def test_fig4_renders(self):
        import figures_render as fr
        glyphs = _render_no_glyph_warning(fr.render_fig4, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[4])

    def test_fig6_renders(self):
        import figures_render as fr
        glyphs = _render_no_glyph_warning(fr.render_fig6, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[6])

    def test_fig7_renders(self):
        import figures_render as fr
        glyphs = _render_no_glyph_warning(fr.render_fig7, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[7])


class T25RenderSupp(unittest.TestCase):
    """T25 render 补充组：fig10 质量门面板 / fig11 真实vs生成风格谱双联热图 / fig12 迁移缺陷 OAV 成对 log 图。"""

    EXPECT = {10: "fig10_质量门与四件套", 11: "fig11_真实风格谱对比", 12: "fig12_迁移缺陷OAV对照"}

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fig_t25_"))
        cls.figdata = cls.tmp / "figures_data"
        cls.out = cls.tmp / "figures"
        fx.write_s4_f5(cls.figdata)
        fx.write_f11(cls.figdata)
        fx.write_f12(cls.figdata, beers=[f"beer_{i}" for i in range(1, 4)])

    def _assert_both(self, name):
        for ext in ("pdf", "png"):
            p = self.out / f"{name}.{ext}"
            self.assertTrue(p.exists() and p.stat().st_size > 0, f"缺 {p}")

    def test_fig10_renders(self):
        import figures_render as fr
        glyphs = _render_no_glyph_warning(fr.render_fig10, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[10])

    def test_fig11_renders(self):
        import figures_render as fr
        glyphs = _render_no_glyph_warning(fr.render_fig11, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[11])

    def test_fig12_renders(self):
        import figures_render as fr
        glyphs = _render_no_glyph_warning(fr.render_fig12, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[12])


class T26Deepen(unittest.TestCase):
    """T26 deepen 图组：fig13 V3 散点 / fig14 断链证据 / fig15 等级分布+D1 / fig16 表面效度 + 15 图收口。"""

    EXPECT = {13: "fig13_V3结构对比散点", 14: "fig14_断链OAV证据",
              15: "fig15_等级分布与OAV_ref敏感性", 16: "fig16_表面效度热图"}

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fig_t26_"))
        cls.figdata = cls.tmp / "figures_data"
        cls.out = cls.tmp / "figures"
        fx.write_all_figdata(cls.figdata)

    def _assert_both(self, name):
        for ext in ("pdf", "png"):
            p = self.out / f"{name}.{ext}"
            self.assertTrue(p.exists() and p.stat().st_size > 0, f"缺 {p}")

    def test_fig13_renders_pairs(self):
        """补裁-03 口径：成对删 NaN 后 1081 行（50 维全桥接全对 1225；903 系旧口径）。"""
        import figures_deepen as fd
        glyphs = _render_no_glyph_warning(fd.render_fig13, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[13])
        d2 = fx.read_csv(self.figdata / "D2_V3结构对比.csv")
        self.assertEqual(len(d2), 1081)

    def test_fig14_renders(self):
        import figures_deepen as fd
        glyphs = _render_no_glyph_warning(fd.render_fig14, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[14])

    def test_fig15_renders(self):
        import figures_deepen as fd
        glyphs = _render_no_glyph_warning(fd.render_fig15, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[15])

    def test_fig16_renders(self):
        import figures_deepen as fd
        glyphs = _render_no_glyph_warning(fd.render_fig16, figdata=self.figdata, out_dir=self.out)
        self.assertEqual(glyphs, [])
        self._assert_both(self.EXPECT[16])

    def test_verify_figures_requires_all_15(self):
        """收口：15 图（fig{0,1,3,4,6,7,8,10,11,12,13,14,15,16,17}）×2 格式齐全才 PASS。"""
        import figures_common as fc
        import figures_deepen as fd
        with self.assertRaises(FileNotFoundError):
            fd.verify_figures(out_dir=self.out)
        # 本 seam 只测清单完备性：其余 11 图以占位文件落位（真渲染由 T24/T25/T27 各自 seam 覆盖）
        for fig_id in (0, 1, 3, 4, 6, 7, 8, 10, 11, 12, 17):
            for ext in ("pdf", "png"):
                p = self.out / f"{fc.FIG_NAMES[fig_id]}.{ext}"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"placeholder")
        report = fd.verify_figures(out_dir=self.out)
        self.assertEqual(report["missing"], [])
        expected_files = sorted(
            f"{fc.FIG_NAMES[i]}.{ext}" for i in fd.FIG_IDS_ALL for ext in ("pdf", "png"))
        self.assertEqual(sorted(report["present"]), expected_files)
        # 坏件：删除一张 png → 停机（G4 门语义：缺失即抛错且报文含缺失件名）
        (self.out / "fig16_表面效度热图.png").unlink()
        with self.assertRaises(FileNotFoundError) as ctx:
            fd.verify_figures(out_dir=self.out)
        self.assertIn("fig16_表面效度热图.png", str(ctx.exception))


class T27Flow(unittest.TestCase):
    """T27 flow 示意图组：fig0 技术路线泳道 / fig3 三锚定汇入 / fig8 copula 公式链+迁移阶梯。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fig_t27_"))
        self.out = self.tmp / "figures"

    def _assert_both(self, name):
        for ext in ("pdf", "png"):
            p = self.out / f"{name}.{ext}"
            self.assertTrue(p.exists() and p.stat().st_size > 0, f"缺 {p}")

    def test_fig0_swimlane_elements(self):
        import figures_flow as fl
        elems = _render_no_glyph_warning_and_call(fl.render_fig0, out_dir=self.out)
        self.assertEqual(elems, [])
        self._assert_both("fig0_技术路线")

    def test_fig3_three_anchor_merge(self):
        import figures_flow as fl
        elems = _render_no_glyph_warning_and_call(fl.render_fig3, out_dir=self.out)
        self.assertEqual(elems, [])
        self._assert_both("fig3_三锚定标定路线")

    def test_fig8_formula_chain_and_ladder(self):
        import figures_flow as fl
        elems = _render_no_glyph_warning_and_call(fl.render_fig8, out_dir=self.out)
        self.assertEqual(elems, [])
        self._assert_both("fig8_生成与迁移机制")


def _render_no_glyph_warning_and_call(fn, *args, **kw):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fn(*args, **kw)
    return [w for w in caught if "missing from font" in str(w.message)]


class T28ExportContract(unittest.TestCase):
    """T28 figures_export：契约导出与对表（MOD-07 S-1 缺件/错列名→停机；全件在位→PASS）。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fig_t28_"))
        cls.figdata = cls.tmp / "figures_data"
        cls.results = cls.tmp / "results"
        cls.mid = cls.tmp / "中间档"
        cls.att = cls.tmp / "附件"
        fx.write_mid_archive(cls.mid)
        fx.write_q2_results(cls.results)
        fx.write_q3_results(cls.results)
        fx.write_q1_results(cls.results, n_beers=6, dims=fx.KEY8)
        fx.write_att_styles(cls.att, [f"b{i}" for i in range(1, 7)],
                            ["Tripel", "Tripel", "Kriek", "Kriek", "Pils/Lager", "Pils/Lager"])

    def test_verify_contract_missing_file_stops(self):
        import figures_export as fe
        empty = self.tmp / "empty_figdata"
        empty.mkdir(exist_ok=True)
        with self.assertRaises(RuntimeError) as ctx:
            fe.verify_contract(figdata=empty)
        self.assertIn("F4_锚定分级表.csv", str(ctx.exception))

    def test_verify_contract_wrong_columns_stops(self):
        import figures_export as fe
        fg = self.tmp / "figdata_badcol"
        fx.write_all_figdata(fg)
        s2 = fx.read_csv(fg / "S2_区间信息量.csv")
        s2 = s2.rename(columns={"中位区间宽": "错误列名"})
        fx.write_csv(s2, fg / "S2_区间信息量.csv")
        with self.assertRaises(RuntimeError) as ctx:
            fe.verify_contract(figdata=fg)
        self.assertIn("S2_区间信息量.csv", str(ctx.exception))

    def test_verify_contract_all_present_passes(self):
        import figures_export as fe
        fg = self.tmp / "figdata_full"
        fx.write_all_figdata(fg)
        report = fe.verify_contract(figdata=fg)
        self.assertTrue(report["pass"])
        self.assertEqual(len(report["files"]), 19)

    def test_export_f1a_f1b_from_mid_archive(self):
        import figures_export as fe
        fe.export_dimension_panorama(derived_mid=self.mid, figdata=self.figdata)
        fe.export_calibration_check(derived_mid=self.mid, figdata=self.figdata)
        f1a = fx.read_csv(self.figdata / "F1a_量纲全景.csv")
        self.assertEqual(list(f1a.columns),
                         ["量纲类别", "列数", "检出限指纹值", "检出限重复列数"])
        self.assertEqual(int(f1a["列数"].sum()), 231)
        self.assertAlmostEqual(float(f1a["检出限指纹值"].iloc[0]), -1.817819, places=6)
        self.assertEqual(int(f1a["检出限重复列数"].iloc[0]), 142)
        f1b = fx.read_csv(self.figdata / "F1b_校准对账.csv")
        self.assertEqual(len(f1b), 70)
        self.assertEqual(list(f1b.columns),
                         ["列名", "胜出候选", "log10_中位相对偏差", "raw_中位相对偏差"])

    def test_export_stability_from_q2(self):
        import figures_export as fe
        fe.export_stability(figdata=self.figdata, results=self.results)
        jac = fx.read_csv(self.figdata / "F3_Jaccard.csv")
        self.assertEqual(list(jac.columns), ["版本", "配对", "jaccard"])
        self.assertEqual(len(jac), 2)
        self.assertAlmostEqual(float(jac.loc[jac["版本"] == "去共线后", "jaccard"].iloc[0]),
                               0.238, places=6)
        freq = fx.read_csv(self.figdata / "F3_稳定性频率.csv")
        self.assertEqual(len(freq), 50)
        self.assertEqual(list(freq.columns),
                         ["维度", "ENet_top3_freq", "GBM_top3_freq", "perm_top3_freq",
                          "ENet_top1_keep", "GBM_top1_keep", "perm_top1_keep"])

    def test_export_q3_gate(self):
        import figures_export as fe
        fe.export_q3_gate(figdata=self.figdata, results=self.results)
        s4 = fx.read_csv(self.figdata / "S4_质量门覆盖.csv")
        self.assertEqual(len(s4), 22)
        self.assertEqual(list(s4.columns),
                         ["风格", "n", "λ", "NN比", "KS占比", "化学有效率", "通过", "点名必过"])
        f5 = fx.read_csv(self.figdata / "F5_四件套.csv")
        self.assertEqual(list(f5.columns),
                         ["风格", "NN比", "化学有效率", "KS_p05占比", "MMD_p", "聚合KS_p", "通过"])
        self.assertEqual(len(f5), 22)

    def test_export_style_contrast_schema(self):
        import figures_export as fe
        fe.export_style_contrast(figdata=self.figdata, results=self.results, att=self.att)
        f11 = fx.read_csv(self.figdata / "F11_真实风格谱对比.csv")
        self.assertEqual(list(f11.columns), ["风格", "维度", "真实中位等级", "生成等级中位"])
        # 生成画像夹具 22 风格×50 维；关键维=8 → 22×8=176 行
        self.assertEqual(len(f11), 176)
        for d in f11["维度"].unique():
            self.assertIn(d, fx.KEY8)

    def test_export_transfer_oav_schema(self):
        import figures_export as fe
        fe.export_transfer_oav(figdata=self.figdata, results=self.results)
        f12 = fx.read_csv(self.figdata / "F12_迁移缺陷OAV对照.csv")
        self.assertEqual(len(f12), 44)
        for col in ("源啤酒", "化合物", "OAV_源", "OAV_迁移", "达标"):
            self.assertIn(col, f12.columns)
        self.assertIn("路径", f12.columns)  # D3 授权补充列（fig12 投影精修标记）
        strict = fx.read_csv(self.results / "问题3_缺陷约束严格口径.csv")
        self.assertEqual(int((f12["达标"] == strict["达标"]).sum()), 44)


if __name__ == "__main__":
    unittest.main()
