# -*- coding: utf-8 -*-
"""L13 数字复核增补扫描 + P11 措辞扫描（对 论文v4/paper_v4.tex）。
用法: python code/src/_l13_p11_scan.py
"""
import re
import sys
from pathlib import Path

TEX = Path(__file__).resolve().parents[3] / "论文v4" / "paper_v4.tex"   # __file__ 相对推导
s = TEX.read_text(encoding="utf-8")
body = s  # 含摘要（摘要数字须与正文一致）

fails = []

# ---- 1) 解法2.0 §3.2.4 L13 增补数字：必须存在且值正确 ----
must_numbers = {
    "2109": 1,        # F1 0级计数（正文+附录D6说明至少1处；出现≥2）
    "0.765": 1,       # D1 平均差异率
    "0.782": 1,       # D1 结构相关
    "0.919": 1,       # D1 排序保持中位
    "0.109": 1,       # D1 排序保持最小（coriander）
    "0.494": 1,       # D3 双轨中位
    "0.596": 1,       # D3 化学锚中位
    "0.468": 1,       # D3 统计锚中位
    "16.0\\%": 1,     # D4 t2n 超阈（tex 转义）
    "45.6\\%": 1,     # D4 diacetyl
    "67.2\\%": 1,     # D4 dms
    "6.8\\%": 1,      # D4 背景中位
    "29/50": 1,       # S2 绿色维数
    "0.805": 1,       # V3
    "2.0 级": 1,      # V6 中位宽
    "903": 1,         # D2 对数
    "251 个工作表": 1,  # 卡片版
    "AG90": 1,        # barnyard 修正
    "0.450": 1,       # Top-3 频率 EN
    "0.389": 1,       # Top-3 频率 MDI
    "8/11": 1,        # stale_hops 感官级
    "0.238": 1,       # Jaccard post
    "0.172": 1,       # Jaccard pre
}
for k, n in must_numbers.items():
    c = body.count(k)
    if c < n:
        fails.append(f"[L13] 缺数字 {k}（出现 {c} 次，要求 ≥{n}）")

# ---- 2) 旧错误数字/旧表述残留：必须为 0 ----
forbidden = [
    ("2609", "F1 旧笔误 0 级计数"),
    ("[2609,1048", "F1 旧分布串"),
    ("0.310", "表8-2 旧 MMD p（Lambic）"),
    ("p≥0.31", "旧 MMD 下界表述"),
    ("Top-1 平均入选频率 EN 0.45", "Top-3 频率误标"),
    ("预期多数维", "F2 被推翻的原预期"),
    ("多数维度等级不敏感", "F2 被推翻的原预期"),
    ("排序严格不变", "F2 禁用措辞"),
    ("普遍低于 1，感官维度", "F3 旧断链表述"),
    ("OAV 普遍低于 1，", "F3 旧断链表述"),
    ("题目错误", "P11 禁用措辞"),
    ("赛题错误", "P11 禁用措辞"),
    ("题目有误", "P11 禁用措辞"),
    ("【R:", "残留数字占位符"),
]
for k, why in forbidden:
    if k in body:
        line = body[: body.index(k)].count("\n") + 1
        fails.append(f"[残留] '{k}'（{why}）第 {line} 行")

# ---- 3) F2 禁写项正向确认 ----
if "多数维不变" in body and "被实测推翻" not in body:
    fails.append("[F2] 出现'多数维不变'但无推翻声明")

# ---- 4) 图引用完整性：\\ref 的标签都有定义 ----
labels = set(re.findall(r"\\label\{([^}]+)\}", body))
refs = set(re.findall(r"\\ref\{([^}]+)\}", body))
for r in sorted(refs - labels):
    fails.append(f"[引用] \\ref{{{r}}} 无对应 \\label")
unused = sorted(labels - refs)
if unused:
    print("[提示] 未被引用的 label:", unused)

# ---- 5) P11 补充：'约 40' 表述必须是澄清式 ----
i = body.find("约 40")
if i == -1:
    fails.append("[F5] 缺'约 40 个感官维度'口径澄清段")

print("=" * 60)
if fails:
    print(f"未通过 {len(fails)} 项：")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("L13 增补数字对账 + P11 措辞扫描：全部通过")
