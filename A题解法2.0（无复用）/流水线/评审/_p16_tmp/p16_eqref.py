# -*- coding: utf-8 -*-
import re, os, io, sys, statistics as st
from collections import Counter
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
B = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线"
P = os.path.join(B, "论文", "paper")
files = {"abstract": "abstract.tex"}
files.update({f"sec{i}": os.path.join("sections", f"sec{i}.tex") for i in range(1, 10)})
files["appendix"] = "appendix.tex"; files["references"] = "references.tex"

eqs = {}; eqrefs = []; cites = []; bibitems = []; allsrc = ""
for k, rel in files.items():
    s = open(os.path.join(P, rel), encoding="utf-8").read(); allsrc += s
    for m in re.finditer(r"\\label\{(eq:[^}]*)\}", s): eqs[m.group(1)] = k
    eqrefs += [(k, m.group(1)) for m in re.finditer(r"\\eqref\{([^}]*)\}", s)]
    cites += [(k, kk) for m in re.finditer(r"\\cite\{([^}]*)\}", s) for kk in m.group(1).split(",")]
    bibitems += [m.group(1) for m in re.finditer(r"\\bibitem\{([^}]*)\}", s)]
print("equations:", len(eqs), "eqrefs:", len(eqrefs))
print("eq labels:", sorted(eqs))
unref = [e for e in eqs if e not in {r[1] for r in eqrefs}]
print("never-referenced eqs:", unref)
print("dangling eqrefs:", [r for r in eqrefs if r[1] not in eqs])
print("cite freq:", dict(Counter(c for _, c in cites)))
print("bibitems:", bibitems)
print("cited-not-in-bib:", [c for c in {c for _, c in cites} if c not in bibitems])
print("bib-not-cited:", [b for b in bibitems if b not in {c for _, c in cites}])

caps = re.findall(r"\\caption\{((?:[^{}]|\{[^{}]*\})*)\}", allsrc)
lens = [len(re.findall(r"[\u4e00-\u9fff]", c)) for c in caps]
ends = Counter()
for c in caps:
    if "数据源" in c: ends["含数据源标注"] += 1
    if "机制示意图" in c: ends["机制示意图"] += 1
    if "如实" in c: ends["含如实"] += 1
print("n_captions:", len(caps), "caption han len mean/sd/min/max:",
      round(st.mean(lens), 1), round(st.pstdev(lens), 1), min(lens), max(lens))
print("caption patterns:", dict(ends))
for i, c in enumerate(caps):
    print(f"cap{i+1}: han={lens[i]} head={c[:28]}")

# figure file inventory + PNG check
F = os.path.join(B, "论文", "figures")
figs = sorted(os.listdir(F))
pngs = [f for f in figs if f.endswith(".png")]
print("figures dir:", len(figs), "entries;", len(pngs), "png")
# PDF metadata (raw scan)
pdf = os.path.join(P, "main.pdf")
raw = open(pdf, "rb").read()
for key in [b"/Producer", b"/Creator", b"/CreationDate", b"/ModDate", b"/Author", b"/Title"]:
    m = re.search(key + rb"\s*\(([^)]{0,80})\)", raw)
    print(key.decode(), "=>", m.group(1).decode("utf-8", "replace") if m else "(not found literal)")
import time
stt = os.stat(pdf)
print("main.pdf size:", stt.st_size, "mtime:", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stt.st_mtime)))
