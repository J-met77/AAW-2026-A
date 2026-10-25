# -*- coding: utf-8 -*-
"""q1_delivery 测试库（MOD-03 §六 seam S-1；票据 T11）。

- S-1：deliver_machine/deliver_interval 以 5 行合成内部件（MOD-02 §四 211 列 schema
  逐字构造）断言 schema、列名逐字、区间序 ci_lo≤ci_hi、等级∈[0,6]、_note=R15 固定串。
- §七 输入 schema 不符（211 列/等级越界/区间倒序/标注串错）→ 停机路径。
- 快测试不读真实附件；50 维名取自考据 summary 表头（变体归一后），与 4.csv 规范名一致。
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pandas as pd

APPENDIX_NOTE = "附录维：纯化学锚定降置信"

# 50 维规范名（考据 §三 summary 表头变体归一：ester_fruity→esters_fruity、4vg→X4vg）
DIMS50 = [
    "A_malt_all", "A_malt_grain", "A_malt_bread", "A_malt_cara", "A_malt_burn",
    "A_hops_all", "A_hops_citrus", "A_hops_tropical", "A_hops_noble", "A_hops_woody",
    "A_esters_all", "A_esters_ethac", "A_esters_isoaa", "A_esters_flower", "A_esters_fruity",
    "F_malt_all", "F_malt_grain", "F_malt_bread", "F_malt_cara", "F_malt_burn",
    "F_hops_all", "F_hops_citrus", "F_hops_tropical", "F_hops_noble", "F_hops_woody",
    "F_esters_all", "F_esters_ethac", "F_esters_isoaa", "F_esters_flower", "F_esters_fruity",
    "body", "bitternes", "co2", "aftertaste", "alcohol", "sweetness", "acidity", "dms",
    "metallic", "X4vg", "t2n", "diacetyl", "stale_hops", "orange", "coriander", "clove",
    "lactic", "acetic", "barnyard", "overall",
]
APPENDIX2 = ["A_acetaldehyde", "F_acetaldehyde"]


def make_internal(n_rows: int = 5) -> pd.DataFrame:
    """合成内部件：MOD-02 §四 211 列逐字 schema；等级/区间为手设确定性模式。"""
    data = {"beer": [f"beer{i+1:03d}" for i in range(n_rows)]}
    for j, d in enumerate(DIMS50):
        grades = [(i * 3 + j) % 7 for i in range(n_rows)]
        data[f"{d}_等级"] = grades
        data[f"{d}_s_hat"] = [float(g) + 0.25 for g in grades]
        data[f"{d}_ci_lo"] = [max(0, g - 1) for g in grades]
        data[f"{d}_ci_hi"] = [min(6, g + 1) for g in grades]
    for j, d in enumerate(APPENDIX2):
        grades = [(i + 2 * j) % 7 for i in range(n_rows)]
        data[f"{d}_等级"] = grades
        data[f"{d}_s_hat"] = [float(g) + 0.5 for g in grades]
        data[f"{d}_ci_lo"] = [max(0, g - 1) for g in grades]
        data[f"{d}_ci_hi"] = [min(6, g + 1) for g in grades]
        data[f"{d}_note"] = [APPENDIX_NOTE] * n_rows
    return pd.DataFrame(data)


class TestDeliverMachine(unittest.TestCase):
    def test_schema_51_cols_and_values(self):
        from q1_delivery import deliver_machine
        internal = make_internal(5)
        out = deliver_machine(internal)
        self.assertEqual(list(out.columns), ["beer"] + DIMS50)
        self.assertEqual(out.shape, (5, 51))
        for d in DIMS50:  # 值=fixture 手设等级（独立真源）
            self.assertEqual(out[d].tolist(), internal[f"{d}_等级"].tolist())
            self.assertEqual(str(out[d].dtype), "int64")
        self.assertTrue(all(isinstance(b, str) for b in out["beer"]))

    def test_row_order_preserved(self):
        from q1_delivery import deliver_machine
        internal = make_internal(5)
        out = deliver_machine(internal)
        self.assertEqual(out["beer"].tolist(), internal["beer"].tolist())

    def test_bad_schema_missing_column_halts(self):
        from q1_delivery import deliver_machine
        internal = make_internal(5).drop(columns=["body_等级"])
        with self.assertRaises(RuntimeError):
            deliver_machine(internal)

    def test_bad_schema_extra_column_halts(self):
        from q1_delivery import deliver_machine
        internal = make_internal(5)
        internal["zzz_extra"] = 1
        with self.assertRaises(RuntimeError):
            deliver_machine(internal)

    def test_grade_out_of_range_halts(self):
        from q1_delivery import deliver_machine
        internal = make_internal(5)
        internal.loc[2, "body_等级"] = 7
        with self.assertRaises(RuntimeError):
            deliver_machine(internal)

    def test_noninteger_grade_halts(self):
        from q1_delivery import deliver_machine
        internal = make_internal(5)
        internal["body_等级"] = internal["body_等级"].astype(float)  # 容许浮点载体
        internal.loc[0, "body_等级"] = 2.5  # 但 2.5 非整数值 → 停机
        with self.assertRaises(RuntimeError):
            deliver_machine(internal)

    def test_inverted_interval_halts(self):
        from q1_delivery import deliver_machine
        internal = make_internal(5)
        i = next(i for i, g in enumerate(internal["body_等级"]) if g >= 2)
        internal.loc[i, "body_ci_lo"] = internal.loc[i, "body_ci_hi"] + 1
        with self.assertRaises(RuntimeError):
            deliver_machine(internal)


class TestDeliverInterval(unittest.TestCase):
    def test_schema_161_cols_literal(self):
        from q1_delivery import deliver_interval
        internal = make_internal(5)
        out = deliver_interval(internal, internal[[f"{d}_{s}" for d in APPENDIX2
                                                   for s in ("等级", "s_hat", "ci_lo", "ci_hi", "note")]])
        want = (
            ["beer"]
            + [f"{d}_{sfx}" for d in DIMS50 for sfx in ("s", "ci_lo", "ci_hi")]
            + [f"{d}_{sfx}" for d in APPENDIX2
               for sfx in ("等级", "s", "ci_lo", "ci_hi", "note")]
        )
        self.assertEqual(list(out.columns), want)
        self.assertEqual(out.shape, (5, 161))

    def test_values_types_and_note(self):
        from q1_delivery import deliver_interval
        internal = make_internal(5)
        app = internal[[f"{d}_{s}" for d in APPENDIX2
                        for s in ("等级", "s_hat", "ci_lo", "ci_hi", "note")]]
        out = deliver_interval(internal, app)
        for d in DIMS50:
            self.assertEqual(out[f"{d}_s"].tolist(), internal[f"{d}_s_hat"].tolist())
            self.assertEqual(str(out[f"{d}_s"].dtype), "float64")
            self.assertEqual(out[f"{d}_ci_lo"].tolist(), internal[f"{d}_ci_lo"].tolist())
            self.assertEqual(out[f"{d}_ci_hi"].tolist(), internal[f"{d}_ci_hi"].tolist())
        for d in APPENDIX2:
            self.assertEqual(out[f"{d}_等级"].tolist(), internal[f"{d}_等级"].tolist())
            self.assertEqual(str(out[f"{d}_等级"].dtype), "int64")
            self.assertEqual(out[f"{d}_s"].tolist(), internal[f"{d}_s_hat"].tolist())
            self.assertTrue((out[f"{d}_note"] == APPENDIX_NOTE).all())

    def test_interval_ordering_invariant(self):
        from q1_delivery import deliver_interval
        internal = make_internal(5)
        app = internal[[f"{d}_{s}" for d in APPENDIX2
                        for s in ("等级", "s_hat", "ci_lo", "ci_hi", "note")]]
        out = deliver_interval(internal, app)
        for d in DIMS50 + APPENDIX2:
            self.assertTrue((out[f"{d}_ci_lo"] <= out[f"{d}_ci_hi"]).all(), d)

    def test_bad_note_halts(self):
        from q1_delivery import deliver_interval
        internal = make_internal(5)
        app = internal[[f"{d}_{s}" for d in APPENDIX2
                        for s in ("等级", "s_hat", "ci_lo", "ci_hi", "note")]].copy()
        app.loc[1, "A_acetaldehyde_note"] = "统计锚"  # 不在 R15 附录固定串
        with self.assertRaises(RuntimeError):
            deliver_interval(internal, app)

    def test_appendix_grade_out_of_range_halts(self):
        from q1_delivery import deliver_interval
        internal = make_internal(5)
        app = internal[[f"{d}_{s}" for d in APPENDIX2
                        for s in ("等级", "s_hat", "ci_lo", "ci_hi", "note")]].copy()
        app.loc[0, "F_acetaldehyde_等级"] = 8
        with self.assertRaises(RuntimeError):
            deliver_interval(internal, app)


class TestRunCsvWriting(unittest.TestCase):
    def test_run_writes_both_csv_with_bom(self):
        """run() 落盘两件：utf-8-sig BOM + index 不落盘 + 逐字文件名（参数化目录）。"""
        import q1_delivery as qd
        internal = make_internal(5)
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "问题1_内部_三列组.csv")
            internal.to_csv(src, index=False, encoding="utf-8-sig")
            qd.run(internal_csv=src, out_dir=td, expect_rows=None)
            m = os.path.join(td, "问题1_感官评分表.csv")
            v = os.path.join(td, "问题1_连续分与区间.csv")
            self.assertTrue(os.path.exists(m) and os.path.exists(v))
            with open(m, "rb") as f:
                self.assertEqual(f.read(3), b"\xef\xbb\xbf")  # utf-8-sig BOM
            back = pd.read_csv(m, encoding="utf-8-sig")
            self.assertEqual(back.shape, (5, 51))
            self.assertEqual(list(back.columns), ["beer"] + DIMS50)
            back2 = pd.read_csv(v, encoding="utf-8-sig")
            self.assertEqual(back2.shape, (5, 161))
            with open(m, "rb") as f:
                self.assertNotIn(b"Unnamed", f.read())  # index 未落盘

    def test_run_row_count_guard(self):
        """run() 真实路径行数护栏：非 250 行（默认 expect_rows）→ 停机。"""
        import q1_delivery as qd
        internal = make_internal(5)
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "问题1_内部_三列组.csv")
            internal.to_csv(src, index=False, encoding="utf-8-sig")
            with self.assertRaises(RuntimeError):
                qd.run(internal_csv=src, out_dir=td)  # 5 行 ≠ 250


if __name__ == "__main__":
    unittest.main(verbosity=2)
