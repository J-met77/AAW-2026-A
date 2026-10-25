# -*- coding: utf-8 -*-
"""MOD-09 §六 测试 seam：run.sh 语法/分段序 + requirements 版本一致性 + 测试库收集。

T32：编排底座（S-1 bash -n+dry 分段序；S-2 requirements↔实装版本；S-3 全库收集过）。
注：pytest 未装机（沙箱环境），S-3 以 unittest TestLoader 等价实现（偏离登记于 D7 报告）。
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
SRC = CODE / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

RUN_SH = CODE / "run.sh"
REQUIREMENTS = CODE / "requirements.txt"

STAGE_ORDER = [
    "s1_量纲字典.py", "s2_命名映射终版.py", "s3_感官桥接.py",
    "s4_nan报告.py", "s5_常量表.py",
    "q1_pipeline.py", "q1_delivery.py", "q1_card_delivery.py", "q1_deepen.py",
    "q2_pipeline.py", "q3_pipeline.py",
    "figures_export.py", "figures_render.py", "figures_flow.py",
    "figures_deepen.py", "m7_summary.py", "p_first_round.py",
]

EXPECTED_REQUIREMENTS = """pandas==3.1.0
numpy==2.5.4
scipy==1.18.1
scikit-learn==1.9.1
openpyxl==3.1.5
networkx==3.7
igraph==1.0.0
leidenalg==0.12.0
joblib==1.6.0
matplotlib>=3.10,<3.11
"""


class T32RunSh(unittest.TestCase):
    """T32 编排底座：run.sh 语法/序/续跑注释/引号纪律 + requirements 锁定 + 收集。"""

    def test_run_sh_exists_and_bash_n_passes(self):
        self.assertTrue(RUN_SH.exists(), "缺 run.sh")
        r = subprocess.run(["bash", "-n", str(RUN_SH)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_step_order_and_set_euo(self):
        text = RUN_SH.read_text(encoding="utf-8")
        self.assertIn("set -euo pipefail", text)
        pos = -1
        for step in STAGE_ORDER:
            i = text.find(step)
            self.assertGreater(i, pos, f"{step} 未按执行序出现（或缺失）")
            pos = i

    def test_q2_checkpoint_note_and_quoting(self):
        text = RUN_SH.read_text(encoding="utf-8")
        self.assertIn("检查点", text)
        self.assertIn("问题2_bootstrap检查点.pkl", text)
        # 全角括号路径整体双引号（开工 §五）：python 调用行必须带双引号
        for m in re.finditer(r"python\s+([^&|;]+)", text):
            arg = m.group(1).strip()
            self.assertTrue(arg.startswith('"'), f"python 参数未整体加双引号: {arg}")
            self.assertTrue(arg.endswith('"') or '"$' in arg or arg.count('"') >= 2,
                            f"python 参数引号不闭合: {arg}")

    def test_requirements_exact_lock(self):
        self.assertEqual(REQUIREMENTS.read_text(encoding="utf-8").strip(),
                         EXPECTED_REQUIREMENTS.strip())

    def test_requirements_match_installed_versions(self):
        import matplotlib
        import numpy
        import openpyxl
        import pandas
        import scipy
        import sklearn
        pins = dict(
            line.split("==") for line in
            REQUIREMENTS.read_text(encoding="utf-8").strip().splitlines() if "==" in line)
        self.assertEqual(pins["pandas"], pandas.__version__)
        self.assertEqual(pins["numpy"], numpy.__version__)
        self.assertEqual(pins["scipy"], scipy.__version__)
        self.assertEqual(pins["scikit-learn"], sklearn.__version__)
        self.assertEqual(pins["openpyxl"], openpyxl.__version__)
        self.assertGreaterEqual(matplotlib.__version__, "3.10")
        self.assertLess(matplotlib.__version__, "3.11")

    def test_unittest_library_collects(self):
        """S-3 等价：unittest TestLoader 本包测试库可加载（全库收集归 T35 集成门，
        B/C 在途件不作为本包底座的稳定性条件）。"""
        loader = unittest.TestLoader()
        suite = loader.discover(str(HERE), pattern="test_*.py")
        mine = ("test_figures", "test_m7_summary", "test_p_first_round", "test_run_sh")
        import importlib
        total = 0
        for name in mine:
            m = importlib.import_module(name)
            total += loader.loadTestsFromModule(m).countTestCases()
        self.assertGreaterEqual(total, 50)
        my_errors = [e for e in loader.errors if any(name in e for name in mine)]
        self.assertEqual(my_errors, [], str(my_errors))
        _ = suite


if __name__ == "__main__":
    unittest.main()
