# -*- coding: utf-8 -*-
"""由 cuts.json/cuts2.json 生成 溯源注释归档.md（Z1 剪切登记件）。"""
import json
from collections import Counter

cuts = json.load(open('cuts.json', encoding='utf-8'))
cuts2 = json.load(open('cuts2.json', encoding='utf-8'))
manual = [
 {"file": "abstract.tex", "line": 1, "kind": "整行",
  "comment": r"%    直接取 \begin{abstract} 与 \end{abstract} 之间的段落文本粘入「摘 要」栏，",
  "cat": "孤立续行（L15 说明书残段）"},
 {"file": "references.tex", "line": 1, "kind": "整行",
  "comment": r"%   （沙箱根《2026年MathorCup数学应用挑战赛—大数据挑战赛论文格式及提交规范.pdf》第 1 页）",
  "cat": "孤立续行（规格头注残段）"},
 {"file": "preamble.tex", "line": 2, "kind": "整行",
  "comment": r"%       [12pt,a4paper]{ctexart} 之后、\begin{document} 之前）。",
  "cat": "孤立续行（L15 用法说明残段）"},
]
all_cuts = cuts + cuts2 + manual
order = ["abstract.tex", "sections/sec1.tex", "sections/sec2.tex", "sections/sec3.tex",
         "sections/sec4.tex", "sections/sec5.tex", "sections/sec6.tex", "sections/sec7.tex",
         "sections/sec8.tex", "sections/sec9.tex", "references.tex", "appendix.tex",
         "main.tex", "preamble.tex"]
out = []
out.append("# Z1 溯源注释归档（论文 v4 · 剪切非删除）")
out.append("")
out.append("> 生成：Z1 ai-humanizer · 2026-10-25。对象：流水线\\论文\\paper\\ 全部 tex 源。")
out.append("> 背景：P16 检测（评审\\P16_论文AI检测.json 信号 3，得分 92/100）判定源注释层为最强流水线指纹"
           "（% SRC 对账注释 145 处、L 阶段标记约 76 处、契约/logs 引用等共 250+ 处）。Z1 按任务卡将全部痕迹注释"
           "从论文源剪切至本件——论文源净化，但逐条保留原行号与原文，L13/P11 对账与回查以本件为凭。")
out.append("> 行号说明：第一遍剪切（cuts.json，325 条）行号为剪切前原文件行号；第二遍（cuts2.json，72 条）"
           "与手工补剪（3 条）行号为第一遍剪切后的行号。改写（图注/叙事/词汇轮换）发生于剪切之后，行号不再"
           "一一对应现行文件，回查时以原文内容检索为准。")
out.append("> 数字底表（SRC-03）与材料包未做任何改动；正文一切数字零漂移（见 logs\\Z1_报告.md）。")
out.append("")
cnt = Counter((c['cat'].split('+')[0] if '+' in c['cat'] else c['cat']) for c in all_cuts)
nfull = sum(1 for c in cuts + manual if c.get('kind') == '整行') + len(cuts2)
ntail = sum(1 for c in cuts if c.get('kind') == '行尾')
out.append(f"剪切合计：{len(all_cuts)} 条（整行 {nfull} / 行尾 {ntail}）。")
out.append("")
out.append("| 主分类 | 条数 |")
out.append("|---|---|")
for k, v in cnt.most_common():
    out.append(f"| {k} | {v} |")
out.append("")
out.append("另：`_l09_main_test.tex`（L09 编译验证用临时主文件，不在编译链内）整件移出论文目录，"
           "存为本目录 `_removed_l09_main_test.tex`。")
out.append("")
out.append("保留未删的编译守卫代码（含内部字样；删除会触发数字漂移或破坏编译，详见 Z1_报告『红线自检』节）："
           "appendix.tex 的 `\\pendingtable` 宏（表件缺件兜底，当前 tabs/ 六件齐全、永不渲染）与样卡截图 "
           "`\\IfFileExists` 兜底框文本（figures/figA1_card_beer1.pdf 在位、永不渲染）。")
out.append("")
for f in order:
    fc = [c for c in all_cuts if c['file'] == f]
    if not fc:
        continue
    out.append(f"## {f}（{len(fc)} 条）")
    out.append("")
    out.append("| 原行号 | 形态 | 分类 | 内容（⟨保留代码⟩=行尾剪切时保留的代码前缀） |")
    out.append("|---|---|---|---|")
    for c in sorted(fc, key=lambda x: x['line']):
        txt = (c.get('comment') or c.get('text', '')).replace('|', '\\|')
        if len(txt) > 150:
            txt = txt[:150] + '…'
        code = c.get('code', '')
        if code.strip():
            txt = code.strip()[:40].replace('|', '\\|') + ' **⟨保留代码⟩** ' + txt
        out.append(f"| {c['line']} | {c.get('kind', '整行')} | {c['cat']} | `{txt}` |")
    out.append("")
open('溯源注释归档.md', 'w', encoding='utf-8').write('\n'.join(out))
print("archived", len(all_cuts), "entries")
