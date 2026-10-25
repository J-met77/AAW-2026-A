# -*- coding: utf-8 -*-
"""对账：模板 summary 公式指向 vs 卡片标签映射（一次性核查脚本）。"""
import re
import sys

from openpyxl import load_workbook

sys.path.insert(0, r"C:\Users\21732\Desktop\mathorcup正赛\A题\流水线\code\src")
from q1_card_delivery import CARD_ROWS

ATT = (r"C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛"
       r"—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件")
wb = load_workbook(ATT + r"\3.xlsx")
s = wb["summary"]

mine = {}
for row, ldim, rdim, *_ in CARD_ROWS:
    if ldim:
        mine[ldim] = f"$Q${row}"
    if rdim:
        mine[rdim] = f"$AG${row}"
inv = {"A_ester_fruity": "A_esters_fruity", "F_ester_fruity": "F_esters_fruity", "4vg": "X4vg"}

print("col | header | 模板公式指向 | 我的映射 | 一致?")
mism = 0
for c in range(2, 53):
    h = str(s.cell(1, c).value).strip()
    f = str(s.cell(2, c).value)
    m = re.search(r"beer_1!(\$[A-Z]+\$\d+)", f)
    if h == "comments":
        print(f"{c:2d} | comments | {f} | (评语文本格 S93) | -")
        continue
    dim = inv.get(h, h)
    tgt = m.group(1) if m else "??"
    my = mine.get(dim, "??")
    ok = "✓" if tgt == my else "✗"
    if ok == "✗":
        mism += 1
    print(f"{c:2d} | {h:18s} | {tgt:9s} | {my:9s} | {ok}")
print("不一致数:", mism)
