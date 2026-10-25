# -*- coding: utf-8 -*-
"""P15 沙箱测试①：common.py:20 硬编码 _SB 移植性实测（改副本，不写回真件）。

用法: python probe.py <SB值情形 nonexistent|relative>
输出: 首次触达数据装载的异常类型与消息，验证 P10 高危项"异机首跑即 FileNotFoundError"。
"""
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # 优先加载本目录 common.py 副本

mode = sys.argv[1] if len(sys.argv) > 1 else "nonexistent"

if mode == "nonexistent":
    new_sb = r"D:\__p15_nonexistent_root__\A题解法2.0（无复用）"
elif mode == "relative":
    new_sb = "."
else:
    raise SystemExit("mode must be nonexistent|relative")

src = open(os.path.join(HERE, "common.py"), encoding="utf-8").read()
patched = src.replace(
    '_SB = r"C:\\Users\\21732\\Desktop\\mathorcup正赛\\A题解法2.0（无复用）"',
    f"_SB = {new_sb!r}",
)
assert patched != src or mode == "relative", "替换失败：未找到原 _SB 行"
# relative 情形下写字面量 "."
if mode == "relative":
    patched = src.replace(
        '_SB = r"C:\\Users\\21732\\Desktop\\mathorcup正赛\\A题解法2.0（无复用）"',
        '_SB = "."',
    )
    assert patched != src, "relative 替换失败"

tmp = os.path.join(HERE, f"common_{mode}.py")
open(tmp, "w", encoding="utf-8").write(patched)
os.replace(tmp, os.path.join(HERE, "common.py"))  # 副本内自替换

print(f"[probe] mode={mode} _SB -> {new_sb!r}")
print(f"[probe] CWD={os.getcwd()}")
try:
    import common  # noqa: F401
    print("[probe] import common OK；ATT =", common.ATT)
    print("[probe] ATT exists =", os.path.exists(common.ATT))
    common.load_raw()  # 首次载数（1.csv）
    print("[probe] load_raw OK（意外：路径居然可用）")
except Exception as e:  # noqa: BLE001
    print(f"[probe] EXC {type(e).__name__}: {e}")
    tb = traceback.format_exc(limit=3)
    print(tb.splitlines()[-2] if len(tb.splitlines()) >= 2 else "")
    sys.exit(2)
