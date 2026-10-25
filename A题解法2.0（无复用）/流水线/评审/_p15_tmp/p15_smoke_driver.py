# -*- coding: utf-8 -*-
"""P15 沙箱测试②：q1_pipeline smoke 复跑（不动真 results/）。

方法：真 code/src 以只读方式导入；把 common.RESULTS / common.FIGDATA 指向
评审/_p15_tmp/sbx/，q1_pipeline 全部落盘经 common 模块属性，故全部写入沙箱。
核对项：退出码、ENet CV R²（全量 0.1670）、V3（全量 0.8251）量级一致性。
"""
import json
import os
import sys
import time

SRC = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线\code\src"
SBX = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线\评审\_p15_tmp\sbx"
sys.path.insert(0, SRC)

import common  # noqa: E402

# 落盘重定向（输入路径 ATT/DERIVED 保持原位只读）
common.RESULTS = os.path.join(SBX, "results")
common.FIGDATA = os.path.join(SBX, "results", "figures_data")
os.makedirs(common.FIGDATA, exist_ok=True)

import q1_pipeline  # noqa: E402

t0 = time.time()
try:
    out = q1_pipeline.run(smoke=True)
except SystemExit as e:
    print("[driver] SystemExit", e.code)
    sys.exit(int(e.code or 0))
except Exception as e:  # noqa: BLE001
    print(f"[driver] FAIL {type(e).__name__}: {e}")
    sys.exit(99)

vf = out["vf"]
anchors = {
    "ENet_CV_R2": vf["各参考锚点值"]["ENet_CV_R2"],
    "PLS_CV_R2": vf["各参考锚点值"]["PLS_CV_R2_族代表"],
    "Ridge_CV_R2": vf["各参考锚点值"]["Ridge_CV_R2"],
    "S3_GB_均值": vf["各参考锚点值"]["S3_GB_均值"],
    "V3": vf["V3"],
    "V1": vf.get("V1"),
    "V2_smoke_B20": vf.get("V2"),
    "V6_全局中位宽": vf["V6"]["全局中位宽"],
    "等级分布七计数": vf["等级分布七计数"],
}
print("[driver] anchors =", json.dumps(anchors, ensure_ascii=False, default=str))
print(f"[driver] elapsed {time.time() - t0:.1f}s")
sys.exit(0)
