# -*- coding: utf-8 -*-
"""P 终审：全文 PDF 的程序化检查（写作维度 + 格式规范 + 数字一致性扩展版）。"""
import json, os, re, sys
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import common as C
from pypdf import PdfReader

R = C.RESULTS
issues = []


def sev(level, cat, msg):
    issues.append(f"[{level}] {cat}: {msg}")
    print(f"[{level}] {cat}: {msg}")


pdf = PdfReader(C.PIPE + r"\论文\paper_merged.pdf")
full = "\n".join((p.extract_text() or "") for p in pdf.pages)
n_pages = len(pdf.pages)

# 1. 官方格式规范
if n_pages - 2 > 30:
    sev("致命", "格式", f"正文 {n_pages-2} 页 >30")
else:
    print(f"[PASS] 正文 {n_pages-2} 页 ≤30")
p1 = pdf.pages[0].extract_text() or ""
if "摘要" not in p1 or "关键词" not in p1:
    sev("致命", "格式", "首页缺摘要/关键词")
for bad in ["队号", "姓名", "学校", "学号"]:
    if bad in full:
        sev("致命", "匿名", f"疑似个人信息：{bad}")
# 2. 违禁措辞（全文级）
for bad in ["赛题错误", "题目错误", "声明错误", "不实", "张冠李戴", "废案"]:
    if bad in full:
        sev("致命", "措辞", f"违禁词「{bad}」")
# 3. 内部痕迹（Z1 前扫描）
for pat in ["⟪", "⟫", "[待填]", "TODO", "SRC-", "L0", "DG-A 决策门", "黑板", "B1-", "S2"]:
    hits = len(re.findall(re.escape(pat), full))
    if hits and pat in ("⟪", "⟫", "[待填]", "TODO"):
        sev("高", "内部痕迹", f"{pat} ×{hits}")
# 4. 数字一致性扩展（摘要+结论 vs results）
must_nums = {
    "0.805": "V3 结构相关", "0.167": "ENet R2", "2.0": "区间宽度", "46": "社区数", "119": "代表数",
    "2200": "6csv 复算格数", "0.238": "Jaccard 去共线后", "0.172": "Jaccard 去共线前", "0.434": "MDI 秩相关",
    "44/44": "缺陷达标", "22": "过门风格数", "0.316": "翻转率",
}
for num, desc in must_nums.items():
    if num not in full:
        sev("中", "数字", f"关键数字缺失：{desc}({num})")
# 5. 图表在位
figs = re.findall(r"图\s?(\d+)", full)
print(f"[INFO] 图引用: {sorted(set(figs), key=int)}")
tabs = re.findall(r"表\s?(\d+)[\.:：]", full)
print(f"[INFO] 表引用: {sorted(set(tabs))[:15]}")
# 6. 附录要素
for need in ["复现", "run.sh", "requirements", "源程序"]:
    if need not in full:
        sev("中", "附录", f"附录缺要素：{need}")
# 7. 引用（文献编号 [n] 出现）
cites = re.findall(r"\[\d+\]", full)
print(f"[INFO] 文献编号引用 {len(cites)} 处")

with open(C.PIPE + r"\评审\P终审_程序化.md", "w", encoding="utf-8") as f:
    f.write("# P 终审（程序化）\n\n" + "\n".join(issues if issues else ["[PASS] 全部通过"]) + "\n")
print("\n问题数:", len(issues))
