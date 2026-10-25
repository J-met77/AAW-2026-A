# -*- coding: utf-8 -*-
"""MOD-07 §七 S-4：m7_summary 数字底表契约（P11 上游）。

T29：collect/to_markdown/run——三问分组键逐字、每数字带出处（文件名+字段名）、MD 表列名=JSON 键。
"""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
for p in (str(SRC), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import fixtures_results as fx  # noqa: E402


class T29M7Summary(unittest.TestCase):
    """T29 数字底表：合成 results 夹具 → JSON 键齐+出处齐+MD 对齐。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="m7_t29_"))
        cls.results = cls.tmp / "results"
        fx.write_q1_results(cls.results, n_beers=6, dims=fx.KEY8)
        fx.write_q2_results(cls.results)
        fx.write_q3_results(cls.results)
        # Q1 均值类数字源：figures_data S1
        fx.write_s1(cls.results / "figures_data")

    def test_collect_three_question_groups_with_provenance(self):
        import m7_summary as m7
        d = m7.collect(results=self.results)
        for q in ("Q1", "Q2", "Q3"):
            self.assertIn(q, d, f"缺三问分组键 {q}")
        # 逐叶子断言：数值+出处文件+出处字段齐全
        for q, group in (("Q1", d["Q1"]), ("Q2", d["Q2"]), ("Q3", d["Q3"])):
            self.assertGreater(len(group), 0)
            for name, entry in group.items():
                self.assertIn("数值", entry, f"{q}.{name} 缺数值")
                self.assertIn("出处文件", entry, f"{q}.{name} 缺出处文件")
                self.assertIn("出处字段", entry, f"{q}.{name} 缺出处字段")
                self.assertTrue(entry["出处文件"] and entry["出处字段"])

    def test_collect_literals_from_fixture_sources(self):
        """期望值=夹具落盘字面量（独立真源），非与实现同源重算。"""
        import m7_summary as m7
        d = m7.collect(results=self.results)
        self.assertEqual(d["Q1"]["V3"]["数值"], 0.805)
        self.assertEqual(d["Q1"]["V3"]["出处文件"], "问题1_验证族.json")
        self.assertEqual(d["Q2"]["社区数"]["数值"], 46)
        self.assertEqual(d["Q2"]["Jaccard_去共线后"]["数值"], 0.238)
        self.assertEqual(d["Q3"]["门覆盖"]["数值"], "22/22")
        self.assertEqual(d["Q3"]["迁移化合物级"]["数值"], "44/44")
        # 等级七计数：与机读层夹具逐档计数一致（手算真源=6 行×8 维=48 格）
        machine = fx.read_csv(self.results / "问题1_感官评分表.csv")
        import numpy as np
        flat = machine[machine.columns[1:]].to_numpy().ravel()
        for g in range(7):
            self.assertEqual(d["Q1"][f"等级七计数_等级{g}"]["数值"], int((flat == g).sum()))

    def test_to_markdown_columns_match_json_keys(self):
        import m7_summary as m7
        d = m7.collect(results=self.results)
        md = m7.to_markdown(d)
        for col in ("指标", "数值", "出处文件", "出处字段"):
            self.assertIn(col, md)
        for q in ("Q1", "Q2", "Q3"):
            self.assertIn(q, md)
        for name in d["Q2"]:
            self.assertIn(name, md)

    def test_defensive_q2_summary_shapes(self):
        """致命#3 回归：C 侧三种在途/历史形状（嵌套含平均、旧扁平 float、小写 top1/τ dict）皆可读。"""
        import copy
        import m7_summary as m7
        d = m7.collect(results=self.results)
        self.assertEqual(d["Q2"]["Jaccard_去共线后"]["数值"], 0.238)  # 嵌套"平均"路径
        self.assertEqual(d["Q2"]["Top1频率_ENet"]["数值"], 0.45)    # 小写 enet
        self.assertEqual(d["Q2"]["τ扫描_0.5"]["数值"], 83)          # list 形状
        tmp2 = self.tmp / "results_legacy"
        fx.write_q1_results(tmp2, n_beers=6, dims=fx.KEY8)
        fx.write_q3_results(tmp2)
        fx.write_q2_results(tmp2)
        j = fx.read_json(tmp2 / "问题2_汇总.json")
        legacy = copy.deepcopy(j)
        legacy["Jaccard"] = {"去共线前": 0.111, "去共线后": 0.222}  # 旧扁平键
        legacy["Jaccard两版"] = {"去共线前": 0.111, "去共线后": 0.222}  # C 收敛目标：两行单值
        legacy["Top-1频率"] = {"ENet": 0.51, "GBM": 0.42}           # 大写变体
        legacy["τ扫描"] = {"0.3": 21, "0.5": 77}                    # 旧 dict 形状
        fx.write_json(legacy, tmp2 / "问题2_汇总.json")
        d2 = m7.collect(results=tmp2)
        self.assertEqual(d2["Q2"]["Jaccard_去共线后"]["数值"], 0.222)
        self.assertEqual(d2["Q2"]["Top1频率_ENet"]["数值"], 0.51)
        self.assertEqual(d2["Q2"]["τ扫描_0.5"]["数值"], 77)
        # P11 独立置读对新旧形状逐条对上（τ扫描[i] 列表下标路径）
        import p_first_round as pfr
        bad = []
        for q in ("Q1", "Q2", "Q3"):
            for name, e in d2[q].items():
                got = pfr._resolve_source(tmp2, e["出处文件"], e["出处字段"])
                if isinstance(e["数值"], (int, float)):
                    if abs(float(got) - float(e["数值"])) > 1e-9:
                        bad.append(f"{q}.{name}")
                elif str(got) != str(e["数值"]):
                    bad.append(f"{q}.{name}")
        self.assertEqual(bad, [], str(bad))

    def test_all_values_scalar(self):
        """D9 #13：底表数值全标量（dict 入底表会使 P11 对账退化为字符串自等）。"""
        import m7_summary as m7
        d = m7.collect(results=self.results)
        for q in ("Q1", "Q2", "Q3"):
            for name, e in d[q].items():
                self.assertNotIsInstance(e["数值"], (dict, list),
                                         f"{q}.{name} 数值为容器型")

    def test_corr_fidelity_coverage_entry(self):
        """M8 F-1：corr_fidelity_coverage 新键（C 契约逐字）→ 覆盖风格数条目；min/max 全值件直算。"""
        import m7_summary as m7
        d = m7.collect(results=self.results)
        e = d["Q3"]["相关保真_覆盖风格数"]
        cov = fx.read_json(self.results / "问题3_汇总.json")["corr_fidelity_coverage"]
        self.assertEqual(e["数值"], cov["覆盖风格数"])
        self.assertEqual(e["出处文件"], "问题3_汇总.json")
        self.assertEqual(e["出处字段"], "corr_fidelity_coverage.覆盖风格数")
        cf = fx.read_csv(self.results / "问题3_相关结构保真对照.csv")
        gen = cf.loc[cf["对照"] == "生成vs真实", "元素级Spearman"].astype(float)
        self.assertEqual(d["Q3"]["相关保真_最小"]["数值"], float(gen.min()))
        self.assertEqual(d["Q3"]["相关保真_最大"]["数值"], float(gen.max()))

    def test_corr_fidelity_key_missing_pending_not_fail(self):
        """键缺失 → 数值 None+标注；P11 对账按挂起处理（不 FAIL）。"""
        import m7_summary as m7
        import p_first_round as pfr
        tmp2 = self.tmp / "results_no_cov"
        fx.write_q1_results(tmp2, n_beers=6, dims=fx.KEY8)
        fx.write_q2_results(tmp2)
        fx.write_q3_results(tmp2)
        j = fx.read_json(tmp2 / "问题3_汇总.json")
        del j["corr_fidelity_coverage"]
        fx.write_json(j, tmp2 / "问题3_汇总.json")
        d = m7.collect(results=tmp2)
        e = d["Q3"]["相关保真_覆盖风格数"]
        self.assertIsNone(e["数值"])
        self.assertIn("挂起", e["出处字段"])
        m7.run(results=tmp2, out=tmp2)
        checks = pfr.check_p11(results=tmp2)
        acct = [c for c in checks if "数字一致性" in c["check"]]
        self.assertEqual(len(acct), 1)
        self.assertEqual(acct[0]["status"], "PASS", acct[0]["detail"])
        self.assertIn("挂起", acct[0]["detail"])

    def test_run_writes_json_and_md(self):
        import m7_summary as m7
        out = self.tmp / "out"
        m7.run(results=self.results, out=out)
        j = fx.read_json(out / "m7_关键数字底表.json")
        self.assertIn("Q1", j)
        md = (out / "m7_关键数字底表.md").read_text(encoding="utf-8")
        self.assertIn("出处", md)


if __name__ == "__main__":
    unittest.main()
