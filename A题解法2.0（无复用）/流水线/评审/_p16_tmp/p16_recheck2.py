# -*- coding: utf-8 -*-
import re, os, difflib
base = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线\论文\paper"
bk = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线\评审\Z1_质量控制归档\_pre_v4_backup"
a = open(os.path.join(base,"references.tex"),encoding="utf-8").read()
b = open(os.path.join(bk,"references.tex"),encoding="utf-8").read()
diff_lines = [l for l in difflib.unified_diff(b.splitlines(),a.splitlines(),lineterm='') if l[:1] in '+-' and l[:3] not in ('+++','---')]
print("references.tex changed lines vs pre_v4_backup:", len(diff_lines))
for l in diff_lines[:12]: print("  ", l[:110])
print("cite-like keys now:", re.findall(r'\\bibitem\[[^\]]*\]\{([^}]*)\}', a) or re.findall(r'item\s+\\textbf\{([^}]*)\}', a)[:5])
sec2 = open(os.path.join(base,"sections","sec2.tex"),encoding="utf-8").read()
print("sec2 contains 表述规则:", "表述规则" in sec2, "| sec2 headings:", re.findall(r'\\subsection\{([^}]*)\}', sec2))
for f in ["sections/sec5.tex","sections/sec7.tex"]:
    s = open(os.path.join(base,f.replace("/",os.sep)),encoding="utf-8").read()
    s = "\n".join(l.split("%")[0] for l in s.splitlines())
    print(f, "eqref:", len(re.findall(r"\\eqref", s)), "eq_labels:", len(re.findall(r"\\label\{eq:", s)), "cite:", len(re.findall(r"\\cite", s)))
