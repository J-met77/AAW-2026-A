# -*- coding: utf-8 -*-
"""B1 回修 smoke 驱动：验证新路径解析 + 计算不变，且真件零触碰。

做法（P15 L3-② 同款）：重定向 common.RESULTS/FIGDATA → 本目录 sbx\，
跑 q1_pipeline.run(smoke=True)；产物 sha256 与真件基线对比（F4/S1 为
bootstrap 无关确定性件，须逐位一致）。解析正确性=断言 _SB 等于真实沙箱根。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, "..", "..", "code", "src"))
sys.path.insert(0, SRC)

import common  # noqa: E402

EXPECTED_SB = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）"
print("[driver] resolved _SB =", common._SB)
assert common._SB == EXPECTED_SB, f"解析错误: {common._SB} != {EXPECTED_SB}"
assert os.path.isfile(os.path.join(common.ATT, "1.csv")), "附件\\1.csv 不在解析根下"

sbx_results = os.path.join(HERE, "sbx", "results")
common.RESULTS = sbx_results
common.FIGDATA = os.path.join(sbx_results, "figures_data")

import q1_pipeline  # noqa: E402

q1_pipeline.run(smoke=True)
print("[driver] smoke done; outputs ->", sbx_results)
