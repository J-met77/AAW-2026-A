# -*- coding: utf-8 -*-
"""Z1 痕迹剪切脚本：把 tex 源中的流水线痕迹注释（% SRC / L 阶段 / 契约与 logs 引用等）
剪切出论文源（剪切而非删除，逐条登记 JSON 供归档），保持其余字节不变。
用法: python z1_cut.py <paper_root>
产出: <paper_root>/../评审侧由 Z1 读取 cuts.json（写在脚本同目录）。
"""
import sys, os, re, json

TRACE = [
    r"SRC[-0-9]", r"SRC[:\s]", r"\bSRC\b", r"orig:\s*eq",
    r"\bL0[0-9]\b", r"\bL1[0-9]\b",
    r"契约", r"溯源", r"底表", r"评审", r"裁定", r"GLOSSARY", r"材料包",
    r"工程记录", r"修复轮", r"措辞纪律", r"五键", r"logs[\\/]",
    r"DATA:", r"FIGURE:", r"LSTINPUT", r"分工标记", r"悬空",
    r"补裁", r"MOD-", r"信息角色", r"结论三句", r"回引图", r"排版建议",
    r"布线", r"占位", r"待补充", r"规格", r"不臆补", r"缺字段说明",
    r"支撑：", r"表述规则", r"页数张力", r"图占位", r"（#\d+", r"#\d+）",
    r"图落位", r"论文图号", r"内部质检", r"2026-10-2",
]
TRACE_RE = re.compile("|".join(TRACE))

def find_comment(line):
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if c == "\\":
            i += 2
            continue
        if c == "%":
            return i
        i += 1
    return None

def classify(ctext):
    hits = []
    if re.search(r"SRC", ctext):
        hits.append("SRC对账")
    if re.search(r"\bL[01][0-9]\b", ctext):
        hits.append("L阶段标记")
    if re.search(r"契约|规格|GLOSSARY|补裁|MOD-|裁定|底表|评审|材料包|工程记录|修复轮|五键|措辞纪律|表述规则", ctext):
        hits.append("契约/评审引用")
    if re.search(r"logs[\\/]|specs[\\/]", ctext):
        hits.append("logs路径")
    if re.search(r"DATA:|FIGURE:|LSTINPUT|占位|悬空|分工标记|图占位", ctext):
        hits.append("脚手架标记")
    if re.search(r"orig:", ctext):
        hits.append("标签迁移残留")
    return "+".join(hits) if hits else "流程性文字"

def main(root):
    files = []
    for p in sorted(os.listdir(root)):
        if p.endswith(".tex") and p != "_l09_main_test.tex":
            files.append((p, os.path.join(root, p)))
    sdir = os.path.join(root, "sections")
    for p in sorted(os.listdir(sdir)):
        if p.endswith(".tex"):
            files.append(("sections/" + p, os.path.join(sdir, p)))
    cuts = []
    for rel, path in files:
        lines = open(path, encoding="utf-8").read().split("\n")
        out, removed = [], [False] * len(lines)
        for idx, line in enumerate(lines):
            ci = find_comment(line)
            if ci is None:
                out.append(line)
                continue
            code, ctext = line[:ci], line[ci:]
            code_stripped = code.strip()
            is_trace = bool(TRACE_RE.search(ctext))
            # 孤立分隔线（%---- 形式）在前后有剪切时一并移除
            if not is_trace and re.fullmatch(r"%[-=]{6,}", ctext.strip()):
                is_trace = True
            if not is_trace:
                out.append(line)
                continue
            cat = classify(ctext)
            if code_stripped == "":
                cuts.append({"file": rel, "line": idx + 1, "kind": "整行",
                             "code": "", "comment": ctext, "cat": cat})
                out.append(None)  # placeholder, removed later
            else:
                cuts.append({"file": rel, "line": idx + 1, "kind": "行尾",
                             "code": code, "comment": ctext, "cat": cat})
                out.append(code.rstrip() if code.rstrip() else code)
        # 移除整行占位并压缩因剪切产生的连续空行（保持段落结构：至多保留一个空行）
        final = []
        prev_blank = False
        for ln in out:
            if ln is None:
                continue
            blank = (ln.strip() == "")
            if blank and prev_blank:
                continue
            final.append(ln)
            prev_blank = blank
        open(path, "w", encoding="utf-8", newline="\n").write("\n".join(final))
    json.dump(cuts, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
           "cuts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"cut {len(cuts)} comments across {len(files)} files")
    from collections import Counter
    print(Counter([c['cat'] for c in cuts]))

if __name__ == "__main__":
    main(sys.argv[1])
