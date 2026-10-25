# -*- coding: utf-8 -*-
"""Z1 第二遍：清除被剪切注释块的孤立续行与残余痕迹（逐条登记 cuts2.json）。"""
import sys, os, re, json

PAT = [
    r"^\s*%\s*\d\)\s",                       # abstract 说明书残段
    r"%\s+\\documentclass", r"%\s+\\begin\{",
    r"%\s+关键词行原样保留",
    r"[ABCDE]-\d{3}\|", r"I-1 披露线", r"A-028（beer",
    r"tabs/tabA\*\.tex", r"src_listing\\（ASCII", r"附录 A7”→A1|附录 A7\"→A1",
    r"01:47:11", r"A5 ← results", r"A6 ← results",
    r"行数超单页", r"CJK 行高超单页", r"（50 行：维度、锚型",
    r"beer_1 工作表（打印区", r"pymupdf 300dpi",
    r"官方规范一-6", r"顺序=表 A9", r"图6=fig15、图7=fig14",
    r"^\s*%\s*格式依据", r"^\s*%\s*（\[1\] sec1", r"^\s*%\s*登记未内联",
    r"^\s*%\s*排序依据", r"^\s*%\s*使用：正文", r"^\s*%\s*注：1.csv", r"^\s*%\s*注：本条",
    r"同上\|",
]
RE = re.compile("|".join(PAT))
SEP = re.compile(r"^\s*%\s*[-=]{6,}\s*$")

def main(root):
    files = []
    for p in sorted(os.listdir(root)):
        if p.endswith(".tex"):
            files.append((p, os.path.join(root, p)))
    sdir = os.path.join(root, "sections")
    for p in sorted(os.listdir(sdir)):
        if p.endswith(".tex"):
            files.append(("sections/" + p, os.path.join(sdir, p)))
    cuts = []
    for rel, path in files:
        lines = open(path, encoding="utf-8").read().split("\n")
        keep = []
        for idx, line in enumerate(lines):
            s = line.strip()
            if s.startswith("%") and (RE.search(line) or SEP.match(line)):
                cuts.append({"file": rel, "line": idx + 1, "text": line, "cat": "孤立续行/残余痕迹"})
                continue
            keep.append(line)
        final, prev_blank = [], False
        for ln in keep:
            blank = (ln.strip() == "")
            if blank and prev_blank:
                continue
            final.append(ln)
            prev_blank = blank
        open(path, "w", encoding="utf-8", newline="\n").write("\n".join(final))
    json.dump(cuts, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cuts2.json"),
           "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"pass2 cut {len(cuts)} lines")

if __name__ == "__main__":
    main(sys.argv[1])
