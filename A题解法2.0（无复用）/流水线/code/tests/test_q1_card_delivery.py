# -*- coding: utf-8 -*-
"""q1_card_delivery 测试库（MOD-03 §六 seam；票据 T10/T12/T13）。

- S-3 两条核心判据（T10 spike，先行立红）：
  1) 机读可读：注入后 data_only=True 读回=期望值；
  2) 重算恒等（代验）：期望值来自手算独立真源（非与实现同源的重算）。
- S-2 单卡黄金用例（T12）：等级 0/3/6 勾位矩阵、0 分全空、子项 R14 投影。
- S-4 自检失败路径（T12）：错勾位/漏批注 → 抛错。
- S-3 迷你簿 roundtrip（T13）：公式文本镜像+缓存注入+读回断言。
- 慢测试（读真实附件 3.xlsx）：默认跳过，设环境变量 B2_SLOW_TESTS=1 启用
  （标准 unittest 形态；与 pytest -m slow 约定等价，见 D7 报告偏离登记）。
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from openpyxl import Workbook, load_workbook


def _slow():
    return os.environ.get("B2_SLOW_TESTS") == "1"


class TestXmlCacheInjection(unittest.TestCase):
    """T10 spike：openpyxl 不写公式缓存 → XML 注入闭环（S-3 两条核心判据）。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "mini.xlsx")
        wb = Workbook()
        a = wb.active
        a.title = "a"
        a["A1"] = 2  # 静态整数
        b = wb.create_sheet("b")
        b["B2"] = "=a!$A$1*3"  # 跨表公式：手算真值 2*3=6
        b["C3"] = "=1+2"       # 常量公式：手算真值 3
        wb.save(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_openpyxl_writes_no_cache(self):
        """前置事实：openpyxl 保存的公式格无缓存（data_only 读回 None）——注入的动机。"""
        wb = load_workbook(self.path, data_only=True)
        self.assertIsNone(wb["b"]["B2"].value)

    def test_inject_then_data_only_read(self):
        """判据 1（机读可读）：注入后 data_only 读回=手算期望值。"""
        from q1_card_delivery import inject_xml_cache
        # 期望值为手算独立真源：2*3=6、1+2=3（非与实现同源重算）
        inject_xml_cache(self.path, {"b": {"B2": 6, "C3": 3}})
        wb = load_workbook(self.path, data_only=True)
        self.assertEqual(wb["b"]["B2"].value, 6)
        self.assertEqual(wb["b"]["C3"].value, 3)

    def test_formula_text_preserved(self):
        """公式文本保留：注入不破坏 <f>，普通模式读回公式原文。"""
        from q1_card_delivery import inject_xml_cache
        inject_xml_cache(self.path, {"b": {"B2": 6, "C3": 3}})
        wb = load_workbook(self.path, data_only=False)
        self.assertEqual(wb["b"]["B2"].value, "=a!$A$1*3")
        self.assertEqual(wb["b"]["C3"].value, "=1+2")

    def test_recalc_identity_handcalc(self):
        """判据 2（重算恒等·代验）：期望值=手算值，且与静态源格独立对账。
        跨表公式 a!A1*3 的重算值由静态源格（读回的 A1）手乘 3 得到，
        与注入缓存逐格相等——Excel 打开重算结果恒等的代验。"""
        from q1_card_delivery import inject_xml_cache
        inject_xml_cache(self.path, {"b": {"B2": 6, "C3": 3}})
        wb_v = load_workbook(self.path, data_only=True)
        wb_f = load_workbook(self.path, data_only=False)
        src = wb_f["a"]["A1"].value  # 静态源格
        hand_recalc = src * 3        # 手算：公式 a!$A$1*3 的重算值
        self.assertEqual(hand_recalc, wb_v["b"]["B2"].value)

    def test_static_cells_untouched(self):
        """未列入 expected 的部件（静态格/其他 sheet）不被破坏。"""
        from q1_card_delivery import inject_xml_cache
        inject_xml_cache(self.path, {"b": {"B2": 6}})
        wb = load_workbook(self.path)
        self.assertEqual(wb["a"]["A1"].value, 2)

    def test_verify_cache_post_pass_and_fail(self):
        from q1_card_delivery import inject_xml_cache, verify_cache_post
        inject_xml_cache(self.path, {"b": {"B2": 6, "C3": 3}})
        verify_cache_post(self.path, {"b": {"B2": 6, "C3": 3}})  # 不抛
        with self.assertRaises(RuntimeError):
            verify_cache_post(self.path, {"b": {"B2": 7, "C3": 3}})  # 坏件：缓存错

    def test_verify_cache_post_missing_cache_fails(self):
        """坏件：未注入即复核 → 读回 None≠期望 → 抛错（P06b 判据红路径）。"""
        from q1_card_delivery import verify_cache_post
        with self.assertRaises(RuntimeError):
            verify_cache_post(self.path, {"b": {"B2": 6}})

    def test_inject_formulaless_cell_raises(self):
        """注入目标必须是公式格：静态格/空格 → 抛错（防误改静态值）。"""
        from q1_card_delivery import inject_xml_cache
        with self.assertRaises(RuntimeError):
            inject_xml_cache(self.path, {"b": {"D4": 5}})  # 空格
        with self.assertRaises(RuntimeError):
            inject_xml_cache(self.path, {"a": {"A1": 9}})  # 静态格

    def test_inject_missing_sheet_raises(self):
        from q1_card_delivery import inject_xml_cache
        with self.assertRaises(RuntimeError):
            inject_xml_cache(self.path, {"nope": {"B2": 1}})

    def test_reinject_idempotent(self):
        """重复注入（换值）幂等：覆盖旧 <v>，不产生重复节点。"""
        from q1_card_delivery import inject_xml_cache
        inject_xml_cache(self.path, {"b": {"B2": 6, "C3": 3}})
        inject_xml_cache(self.path, {"b": {"B2": 5, "C3": 2}})
        wb = load_workbook(self.path, data_only=True)
        self.assertEqual(wb["b"]["B2"].value, 5)
        self.assertEqual(wb["b"]["C3"].value, 2)


class TestCardMap(unittest.TestCase):
    """T12 前置：CARD_MAP 装载与考据结构闭合（52=28 强度+24 子项）。"""

    def test_card_map_structure(self):
        import q1_card_delivery as qcd
        self.assertEqual(len(qcd.CARD_MAP), 52)
        self.assertEqual((qcd.CARD_MAP["行类型"] == "强度").sum(), 28)
        self.assertEqual((qcd.CARD_MAP["行类型"] == "子项").sum(), 24)
        self.assertEqual(set(qcd.CARD_MAP["块"]), {"Aroma", "Flavour"})
        self.assertEqual(qcd.MARKER, "x")
        # 刻度列=考据 §2.2 逐字：左 C..O 奇数列、右 S..AE 奇数列，位序=分值 0..6
        self.assertEqual(
            qcd.SCALE_COLS["Aroma"], ["C", "E", "G", "I", "K", "M", "O"]
        )
        self.assertEqual(
            qcd.SCALE_COLS["Flavour"], ["S", "U", "W", "Y", "AA", "AC", "AE"]
        )

    def test_parent_projection(self):
        """R14：子项行归属同族 _all 强度行（模板行邻接）。"""
        from q1_card_delivery import parent_projection
        proj = parent_projection()
        self.assertEqual(len(proj), 24)
        self.assertEqual(proj["A_malt_grain"], "A_malt_all")
        self.assertEqual(proj["A_esters_fruity"], "A_esters_all")
        self.assertEqual(proj["F_hops_woody"], "F_hops_all")
        self.assertEqual(proj["F_malt_burn"], "F_malt_all")
        self.assertNotIn("A_malt_all", proj)  # 强度行不是子项


class TestWriteCard(unittest.TestCase):
    """T12 S-2 单卡黄金用例：等级 0/3/6/5 勾位矩阵逐格断言、0 分全空、R14 子项投影。"""

    LEFT = ["C", "E", "G", "I", "K", "M", "O"]    # 考据 §2.2 逐字（左块 0..6）
    RIGHT = ["S", "U", "W", "Y", "AA", "AC", "AE"]  # 右块 0..6

    def setUp(self):
        from q1_card_delivery import CARD_MAP
        wb = Workbook()
        self.ws = wb.active
        self.ws.title = "beer_1"
        # 模板残影：AG62/AG94 杂散公式格（写卡禁触碰）
        self.ws["AG62"] = "=IF(ISBLANK(AE62),0,1)"
        self.ws["AG94"] = "=IF(ISBLANK(AE94),0,1)"
        # 52 维等级（缺省 2；黄金覆盖 0/3/6/5 与子项出现/缺席/父维投影）
        self.grades = {row["归一维度名"]: 2 for _, row in CARD_MAP.iterrows()
                       if row["归一维度名"] not in ("A_acetaldehyde", "F_acetaldehyde")}
        self.grades.update({
            "A_malt_all": 0,     # 强度 0 分：整行留空（含 0 格不勾）
            "A_hops_all": 3,     # 强度 3：左块 I 格 x
            "bitternes": 6,      # 强度 6：左块 O 格 x
            "F_malt_all": 5,     # 强度 5：右块 AC 格 x
            "A_malt_grain": 1,   # 子项出现（父 A_malt_all=0 → 显示投影 0）
            "A_malt_bread": 0,   # 子项缺席：C 格空+显示留空
            "F_hops_citrus": 4,  # 子项出现（父 F_hops_all=2 → 显示 2）
        })
        self.grades["F_hops_all"] = 2
        self.appendix = {"A_acetaldehyde": 2, "F_acetaldehyde": 0}

    def _write(self, n=7):
        from q1_card_delivery import parent_projection, write_card
        return write_card(self.ws, n, self.grades, self.appendix, parent_projection())

    def test_golden_marks_and_display(self):
        self._write()
        ws = self.ws
        # 强度 0：整行留空（7 个刻度格全空）、显示格=0（覆写静态整数=等级）
        for col in self.LEFT:
            self.assertIsNone(ws[f"{col}7"].value, f"0 分行不应有勾：{col}7")
        self.assertEqual(ws["Q7"].value, 0)
        # 强度 3（A_hops_all 行 20）：仅 I20="x"，其余 6 格空；Q20=3
        for col in self.LEFT:
            want = "x" if col == "I" else None
            self.assertEqual(ws[f"{col}20"].value, want, f"{col}20")
        self.assertEqual(ws["Q20"].value, 3)
        # 强度 6（bitternes 行 54）：仅 O54；Q54=6
        self.assertEqual(ws["O54"].value, "x")
        self.assertEqual(ws["E54"].value, None)
        self.assertEqual(ws["Q54"].value, 6)
        # 强度 5（F_malt_all 行 7 右块）：仅 AC7；AG7=5
        for col in self.RIGHT:
            want = "x" if col == "AC" else None
            self.assertEqual(ws[f"{col}7"].value, want, f"{col}7 右块")
        self.assertEqual(ws["AG7"].value, 5)
        # 子项出现（A_malt_grain 行 10）：C10=x；显示 Q10=父维 A_malt_all 等级 0（R14 投影）
        self.assertEqual(ws["C10"].value, "x")
        self.assertEqual(ws["Q10"].value, 0)
        # 子项缺席（A_malt_bread 行 12）：C12 空；Q12 留空
        self.assertIsNone(ws["C12"].value)
        self.assertIsNone(ws["Q12"].value)
        # 子项出现（F_hops_citrus 行 23）：S23=x；AG23=父 F_hops_all=2
        self.assertEqual(ws["S23"].value, "x")
        self.assertEqual(ws["AG23"].value, 2)

    def test_appendix_rows_mark_comment_display(self):
        self._write()
        ws = self.ws
        # A_acetaldehyde 行 45 左块等级 2 → G45=x、Q45=2、批注 R15 固定串
        self.assertEqual(ws["G45"].value, "x")
        self.assertEqual(ws["Q45"].value, 2)
        self.assertEqual(ws["Q45"].comment.text.strip(), "附录维：纯化学锚定降置信")
        # F_acetaldehyde 行 45 右块等级 0 → 全空、AG45=0、批注在位
        for col in self.RIGHT:
            self.assertIsNone(ws[f"{col}45"].value, f"{col}45")
        self.assertEqual(ws["AG45"].value, 0)
        self.assertEqual(ws["AG45"].comment.text.strip(), "附录维：纯化学锚定降置信")

    def test_beer_no_and_untouched_cells(self):
        self._write(n=7)
        ws = self.ws
        self.assertEqual(ws["S3"].value, 7)  # Beer#=n（唯一逐卡差异格）
        # Date/Name 区不写（B1/B3 标签区与数据格保持原样——合成卡上即空）
        self.assertIsNone(ws["B1"].value)
        self.assertIsNone(ws["B3"].value)
        # AG62/AG94 杂散公式格不触碰（考据 §2.4 / 契约 §2）
        self.assertEqual(ws["AG62"].value, "=IF(ISBLANK(AE62),0,1)")
        self.assertEqual(ws["AG94"].value, "=IF(ISBLANK(AE94),0,1)")

    def test_strength_rows_full_sweep(self):
        """28 强度行全扫：等级 g → 唯一勾在刻度列位序 g（列字母=考据逐字），显示=g。"""
        from q1_card_delivery import CARD_MAP
        # 用手设确定性等级覆盖全部 52 维（i*3+1 mod 7）
        grades = {}
        appendix = {}
        for i, (_, row) in enumerate(CARD_MAP.iterrows()):
            g = (i * 3 + 1) % 7
            if row["归一维度名"] in ("A_acetaldehyde", "F_acetaldehyde"):
                appendix[row["归一维度名"]] = g
            else:
                grades[row["归一维度名"]] = g
        from q1_card_delivery import parent_projection, write_card
        write_card(self.ws, 1, grades, appendix, parent_projection())
        ws = self.ws
        for _, row in CARD_MAP.iterrows():
            if row["行类型"] != "强度":
                continue
            g = appendix.get(row["归一维度名"], grades.get(row["归一维度名"]))
            letters = self.LEFT if row["块"] == "Aroma" else self.RIGHT
            for pos, col in enumerate(letters):
                want = "x" if (g >= 1 and pos == g) else None
                self.assertEqual(
                    ws[f"{col}{row['行号']}"].value, want,
                    f"{row['归一维度名']} g={g} {col}{row['行号']}",
                )
            disp = row["显示格列"]
            self.assertEqual(ws[f"{disp}{row['行号']}"].value, g, row["归一维度名"])


class TestSelfCheckPre(unittest.TestCase):
    """T12 S-4 写前自检：错勾位/漏批注/缓存外错值 → 抛错停机；好件通过。"""

    def setUp(self):
        from q1_card_delivery import CARD_MAP, parent_projection, write_card
        from q1_card_delivery import write_card as _wc
        wb = Workbook()
        self.ws = wb.active
        self.ws.title = "beer_1"
        self.grades = {row["归一维度名"]: 2 for _, row in CARD_MAP.iterrows()
                       if row["归一维度名"] not in ("A_acetaldehyde", "F_acetaldehyde")}
        self.grades["A_malt_all"] = 0
        self.appendix = {"A_acetaldehyde": 2, "F_acetaldehyde": 0}
        self.state = _wc(self.ws, 1, self.grades, self.appendix, parent_projection())

    def test_good_state_passes(self):
        from q1_card_delivery import self_check_pre
        self_check_pre(self.state)  # 不抛

    def test_extra_mark_on_zero_row_raises(self):
        from q1_card_delivery import self_check_pre
        self.ws["C7"] = "x"  # 0 分行勾了 0 格（错一级勾位）
        with self.assertRaises(RuntimeError):
            self_check_pre(self.state)

    def test_missing_appendix_comment_raises(self):
        from q1_card_delivery import self_check_pre
        self.ws["Q45"].comment = None  # 漏批注
        with self.assertRaises(RuntimeError):
            self_check_pre(self.state)

    def test_tampered_display_raises(self):
        from q1_card_delivery import self_check_pre
        self.ws["Q7"] = 5  # 显示格被改
        with self.assertRaises(RuntimeError):
            self_check_pre(self.state)

    def test_wrong_marker_char_raises(self):
        from q1_card_delivery import self_check_pre
        self.ws["G45"] = "X"  # 勾位字符错（大写 X ≠ "x"）
        with self.assertRaises(RuntimeError):
            self_check_pre(self.state)


class TestBuildSummary(unittest.TestCase):
    """T13：summary 跨表公式镜像（模板行 2 公式目标为独立真源——探针实测逐列）。"""

    # 模板 summary 行 2 实测公式目标（列 -> (卡内列, 行号)），AX 为 barnyard 错线原样
    GOLDEN_TARGETS = {
        "B": ("Q", 7), "C": ("Q", 10), "D": ("Q", 12), "E": ("Q", 14), "F": ("Q", 16),
        "G": ("Q", 20), "H": ("Q", 23), "I": ("Q", 25), "J": ("Q", 27), "K": ("Q", 29),
        "L": ("Q", 33), "M": ("Q", 36), "N": ("Q", 38), "O": ("Q", 40), "P": ("Q", 42),
        "Q": ("AG", 7), "R": ("AG", 10), "S": ("AG", 12), "T": ("AG", 14), "U": ("AG", 16),
        "V": ("AG", 20), "W": ("AG", 23), "X": ("AG", 25), "Y": ("AG", 27), "Z": ("AG", 29),
        "AA": ("AG", 33), "AB": ("AG", 36), "AC": ("AG", 38), "AD": ("AG", 40),
        "AE": ("AG", 42), "AF": ("Q", 50), "AG": ("Q", 54), "AH": ("Q", 58),
        "AI": ("Q", 62), "AJ": ("AG", 50), "AK": ("AG", 54), "AL": ("AG", 58),
        "AM": ("Q", 68), "AN": ("Q", 72), "AO": ("Q", 76), "AP": ("AG", 68),
        "AQ": ("AG", 72), "AR": ("AG", 76), "AS": ("Q", 82), "AT": ("Q", 86),
        "AU": ("Q", 90), "AV": ("AG", 82), "AW": ("AG", 86), "AX": ("AG", 76),  # 模板错线原样
        "AY": ("Q", 94),
    }

    def _mini_wb(self, n=3):
        wb = Workbook()
        wb.active.title = "beer_1"
        for k in range(2, n + 1):
            wb.create_sheet(f"beer_{k}")
        wb.create_sheet("summary")
        return wb

    def test_summary_cols_and_barnyard_fix_constants(self):
        import q1_card_delivery as qcd
        self.assertEqual(len(qcd.SUMMARY_COLS), 50)
        self.assertEqual(len(set(qcd.SUMMARY_COLS)), 50)
        self.assertNotIn("A_ester_fruity", qcd.SUMMARY_COLS)  # 变体已归一
        self.assertIn("A_esters_fruity", qcd.SUMMARY_COLS)
        self.assertIn("X4vg", qcd.SUMMARY_COLS)
        self.assertNotIn("4vg", qcd.SUMMARY_COLS)
        self.assertEqual(qcd.BARNYARD_FIX, ("AX", 90))

    def test_build_summary_formula_mirror(self):
        from q1_card_delivery import build_summary
        wb = self._mini_wb(3)
        build_summary(wb)
        sm = wb["summary"]
        # 表头=Beer + 50 归一名 + comments
        self.assertEqual(sm["A1"].value, "Beer")
        self.assertEqual(sm["AZ1"].value, "comments")
        import q1_card_delivery as qcd
        for j, name in enumerate(qcd.SUMMARY_COLS, start=2):
            self.assertEqual(sm.cell(row=1, column=j).value, name)
        # 逐列公式=模板行 2 目标，唯 barnyard AX 修正为 $AG$90（规格 §3.7 唯一修正）
        for col, (tcol, trow) in self.GOLDEN_TARGETS.items():
            want_row = 90 if col == "AX" else trow
            self.assertEqual(
                sm[f"{col}2"].value, f"=beer_1!${tcol}${want_row}", col
            )
        self.assertEqual(sm["AZ2"].value, "=beer_1!$S$93")  # comments 引用公式
        self.assertEqual(sm["A2"].value, 1)
        # 行 4（第 3 卡）同构
        self.assertEqual(sm["B4"].value, "=beer_3!$Q$7")
        self.assertEqual(sm["AX4"].value, "=beer_3!$AG$90")
        self.assertEqual(sm["A4"].value, 3)
        self.assertEqual(sm.max_row, 4)  # 1 表头 + 3 卡，无残行


class TestMiniRoundtrip(unittest.TestCase):
    """T13 S-3 迷你簿 roundtrip：写卡→summary→自检→保存→注入→读回=显示值。"""

    def _make_internal_grades(self, n_cards=3):
        from q1_card_delivery import CARD_MAP
        all_grades, all_appendix = [], []
        for n in range(n_cards):
            grades, appendix = {}, {}
            for i, (_, row) in enumerate(CARD_MAP.iterrows()):
                g = (i + n * 2) % 7  # 覆盖 0..6 全档（n 变化跨卡差异）
                name = row["归一维度名"]
                if name in ("A_acetaldehyde", "F_acetaldehyde"):
                    appendix[name] = g
                else:
                    grades[name] = g
            all_grades.append(grades)
            all_appendix.append(appendix)
        return all_grades, all_appendix

    def test_roundtrip_inject_readback_and_recalc_identity(self):
        from q1_card_delivery import (
            build_summary, inject_xml_cache, parent_projection, self_check_pre,
            verify_cache_post, write_card,
        )
        n_cards = 3
        grades_list, appendix_list = self._make_internal_grades(n_cards)
        proj = parent_projection()
        wb = Workbook()
        wb.active.title = "beer_1"
        for k in range(2, n_cards + 1):
            wb.create_sheet(f"beer_{k}")
        wb.create_sheet("summary")
        states = []
        for n in range(1, n_cards + 1):
            ws = wb[f"beer_{n}"]
            states.append(write_card(ws, n, grades_list[n - 1], appendix_list[n - 1], proj))
            self_check_pre(states[-1])  # 写前自检逐卡通过
        build_summary(wb)
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "mini3.xlsx")
            wb.save(path)
            # summary 期望缓存：显示格静态整数（读自保存件=roundtrip 真源）；未出现子项=0
            from openpyxl import load_workbook
            saved = load_workbook(path)
            import q1_card_delivery as qcd
            from openpyxl.utils import get_column_letter
            expected = {}
            for n in range(1, n_cards + 1):
                for j, dim in enumerate(qcd.SUMMARY_COLS, start=2):
                    hit = qcd.CARD_MAP[qcd.CARD_MAP["归一维度名"] == dim].iloc[0]
                    v = saved[f"beer_{n}"][f"{hit['显示格列']}{int(hit['行号'])}"].value
                    expected[f"{get_column_letter(j)}{n + 1}"] = 0 if v is None else v
            inject_xml_cache(path, {"summary": expected})
            verify_cache_post(path, {"summary": expected})
            # 判据 1：data_only 读回=期望
            dv = load_workbook(path, data_only=True)["summary"]
            for ref, want in expected.items():
                self.assertEqual(dv[ref].value, want, ref)
            # 判据 2（重算恒等代验）：缓存=卡内静态显示格读回值（Excel 重算同一结果）
            for ref, want in expected.items():
                self.assertEqual(dv[ref].value, want)
            # 公式文本镜像保留
            fv = load_workbook(path)["summary"]
            self.assertEqual(fv["B2"].value, "=beer_1!$Q$7")
            self.assertEqual(fv["AX4"].value, "=beer_3!$AG$90")


class TestRunMini(unittest.TestCase):
    """T13 run() 全流程（合成模板+3 行内部件 fixture；真模板版见慢测试）。"""

    def _fixture_internal_csv(self, td, n=3):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
        from tests.test_q1_delivery import make_internal
        df = make_internal(n)
        p = os.path.join(td, "问题1_内部_三列组.csv")
        df.to_csv(p, index=False, encoding="utf-8-sig")
        return p, df

    @staticmethod
    def _make_synthetic_template(path):
        """按考据规则造合成模板：beer_1（52 行标签+ISBLANK 公式族）+ summary。"""
        import q1_card_delivery as qcd
        wb = Workbook()
        ws = wb.active
        ws.title = "beer_1"
        for _, row in qcd.CARD_MAP.iterrows():
            blk, r, rtype = row["块"], int(row["行号"]), row["行类型"]
            if rtype == "强度":
                lab = f"{'B' if blk == 'Aroma' else 'R'}{r - 1}"
            else:
                lab = f"{'E' if blk == 'Aroma' else 'U'}{r}"
            ws[lab] = row["标签原文"]
            ws[f"{row['显示格列']}{r}"] = "=IF(ISBLANK(C1),0,1)"  # 公式族占位
        wb.create_sheet("summary")
        wb.save(path)

    def test_run_synthetic_template_end_to_end(self):
        import q1_card_delivery as qcd
        with tempfile.TemporaryDirectory() as td:
            src, _ = self._fixture_internal_csv(td)
            tpl = os.path.join(td, "tpl.xlsx")
            self._make_synthetic_template(tpl)
            out = os.path.join(td, "问题1_感官评分表_卡片版.xlsx")
            qcd.run(internal_csv=src, template_path=tpl, out_path=out, n_cards=3)
            from openpyxl import load_workbook
            wb = load_workbook(out, data_only=True)
            self.assertEqual(wb.sheetnames, ["beer_1", "beer_2", "beer_3", "summary"])
            # S3=n / 显示格=fixture 等级（第 1 维 A_malt_all 等级=0）
            self.assertEqual(wb["beer_2"]["S3"].value, 2)
            self.assertEqual(wb["beer_1"]["Q7"].value, 0)  # make_internal 首维等级 0
            # summary 缓存读回=显示值（fixture 第 20 维 X4vg 等级=(0*3+39)%7=4）
            self.assertEqual(wb["summary"]["AO2"].value, 4)  # X4vg -> Q76
            self.assertEqual(wb["beer_1"]["Q76"].value, 4)
            self.assertEqual(wb["summary"]["A2"].value, 1)
            self.assertEqual(wb["summary"]["A4"].value, 3)
            # 附录批注在位（R15）
            wb2 = load_workbook(out)
            self.assertEqual(
                wb2["beer_1"]["Q45"].comment.text.strip(), "附录维：纯化学锚定降置信"
            )

    def test_run_row_count_mismatch_halts(self):
        import q1_card_delivery as qcd
        with tempfile.TemporaryDirectory() as td:
            src, _ = self._fixture_internal_csv(td, n=5)
            tpl = os.path.join(td, "tpl.xlsx")
            self._make_synthetic_template(tpl)
            with self.assertRaises(RuntimeError):
                qcd.run(internal_csv=src, template_path=tpl,
                        out_path=os.path.join(td, "o.xlsx"), n_cards=3)


@unittest.skipUnless(_slow(), "读真实附件 3.xlsx（设 B2_SLOW_TESTS=1 启用；pytest -m slow 等价）")
class TestRealTemplateSlow(unittest.TestCase):
    """真模板慢测试：对齐检查 + 真模板 3 卡 mini 真跑（自测证据链）。"""

    TPL = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "附件", "3.xlsx"
    )

    def test_template_alignment_passes(self):
        from openpyxl import load_workbook
        from q1_card_delivery import check_template_alignment
        wb = load_workbook(self.TPL)
        check_template_alignment(wb["beer_1"])  # 52 行标签+公式逐格对上考据映射

    def test_template_alignment_drift_raises(self):
        from openpyxl import load_workbook
        import q1_card_delivery as qcd
        wb = load_workbook(self.TPL)
        doctored = qcd.CARD_MAP.copy()
        doctored.loc[doctored["归一维度名"] == "bitternes", "行号"] = 55  # 错行号
        with self.assertRaises(RuntimeError):
            qcd.check_template_alignment(wb["beer_1"], doctored)

    def test_real_template_mini_3_cards_roundtrip(self):
        import q1_card_delivery as qcd
        from tests.test_q1_delivery import make_internal
        from openpyxl import load_workbook
        from openpyxl.utils import get_column_letter
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "in.csv")
            make_internal(3).to_csv(src, index=False, encoding="utf-8-sig")
            out = os.path.join(td, "mini_real.xlsx")
            qcd.run(internal_csv=src, template_path=self.TPL, out_path=out, n_cards=3)
            wb = load_workbook(out, data_only=True)
            self.assertEqual(wb.sheetnames, ["beer_1", "beer_2", "beer_3", "summary"])
            # 模板版式保留：合并格与底纹在位
            wb2 = load_workbook(out)
            self.assertGreaterEqual(len(list(wb2["beer_1"].merged_cells.ranges)), 6)
            # Date/Name 留空、Beer#=n（P06b 判据样例）
            self.assertEqual(wb2["beer_1"]["S3"].value, 1)
            self.assertEqual(wb2["beer_3"]["S3"].value, 3)
            # AG62/AG94 杂散公式不触碰
            self.assertTrue(str(wb2["beer_1"]["AG62"].value).startswith("=IF("))
            self.assertTrue(str(wb2["beer_1"]["AG94"].value).startswith("=IF("))
            # summary：公式镜像+缓存读回=显示值（全 50 列×3 行）
            for n in (1, 2, 3):
                for j, dim in enumerate(qcd.SUMMARY_COLS, start=2):
                    hit = qcd.CARD_MAP[qcd.CARD_MAP["归一维度名"] == dim].iloc[0]
                    v = wb2[f"beer_{n}"][f"{hit['显示格列']}{int(hit['行号'])}"].value
                    want = 0 if v is None else v
                    got = wb["summary"][f"{get_column_letter(j)}{n + 1}"].value
                    self.assertEqual(got, want, f"n={n} {dim}")
            self.assertEqual(wb["summary"].max_row, 4)  # 模板残行已清


if __name__ == "__main__":
    unittest.main(verbosity=2)
