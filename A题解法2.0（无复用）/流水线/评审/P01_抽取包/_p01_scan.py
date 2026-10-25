# -*- coding: utf-8 -*-
"""P01 匿名化核查 + 提示注入排查（只扫描登记，不执行、不传播）。
范围A（身份线索）：论文 PDF 文本层（paper.md）+ paper/*.tex + PDF 元数据/XMP。
范围B（提示注入）：results\** 与 data_derived\** 全部落盘文本件。"""
import os, re, json, io, pymupdf

BASE = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线"
OUT = os.path.join(BASE, r"评审\P01_抽取包")
ADMIN = os.path.join(BASE, r"评审\00_admin\anonymization_map")

def rd(p, enc="utf-8"):
    with io.open(p, encoding=enc, errors="replace") as f: return f.read()

# ============ A. 匿名化核查 ============
paper = rd(os.path.join(OUT, "paper.md"))
# 页码定位：把 paper.md 按物理页切段
chunks = re.split(r"<!-- ===== \[P\.(\d+)\|", paper)
pages = {}
for i in range(1, len(chunks), 2):
    pages[int(chunks[i])] = chunks[i+1]

def locate(needle, text=None):
    """返回 needle 出现的物理页列表"""
    hits = []
    for p, c in pages.items():
        if needle in c: hits.append(p)
    return hits or (["paper.md(非分页段)"] if needle in (text or paper) else [])

ident_patterns = [
    ("队号占位", r"MCB\d{4,}", "预期命中=占位符"),
    ("作者/姓名字段", r"作\s*者|姓\s*名|成\s*员|参\s*赛\s*者", "封面信息表字段名"),
    ("指导教师", r"指导教师|指\s*导\s*老\s*师|导师", "官方模板字段"),
    ("学校/院系", r"大学|学院|学校|院系|高校|University|Institute|College", "校名线索"),
    ("致谢", r"致\s*谢|致谢词|Acknowledg", "致谢章节"),
    ("联系方式", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|电话|手机号|qq号|微信", "联系方式"),
    ("承诺书/签名", r"承诺书|签名", "承诺书关联"),
    ("队列名/URL", r"github\.com|gitee|zenodo\.org/record", "外部仓库实名线索"),
]
findings = []
for name, pat, note in ident_patterns:
    for m in re.finditer(pat, paper):
        ctx = paper[max(0, m.start()-60):m.end()+60].replace("\n", " ")
        finding = {"type": name, "match": m.group(0), "pdf_phys_pages": locate(m.group(0)),
                   "context": ctx.strip()[:140], "note": note}
        findings.append(finding)

# tex 源扫描（同一批模式）
tex_hits = []
for root, _, fs in os.walk(os.path.join(BASE, r"论文\paper")):
    for fn in fs:
        if fn.endswith((".tex", ".bib")):
            t = rd(os.path.join(root, fn))
            for name, pat, note in ident_patterns:
                for m in re.finditer(pat, t):
                    line = t.count("\n", 0, m.start()) + 1
                    tex_hits.append({"file": os.path.relpath(os.path.join(root, fn), BASE).replace("\\", "/"),
                                     "type": name, "line": line, "match": m.group(0)[:40]})

# PDF 元数据 + XMP
doc = pymupdf.open(os.path.join(BASE, r"论文\论文.pdf"))
meta = doc.metadata
xmp = (doc.xref_xml_metadata() if hasattr(doc, "xref_xml_metadata") else None)
xmp_txt = ""
if xmp:
    try: xmp_txt = doc.xref_stream(xmp).decode("utf-8", "replace")
    except Exception as e: xmp_txt = "read_err:%s" % e
pdf_meta_findings = {
    "docinfo": {k: v for k, v in meta.items()},
    "xmp_identity_hits": re.findall(r"(creator|author|Producer|xmpTPg|dc:creator)[^<>\n]{0,80}", xmp_txt)[:8] if xmp_txt else [],
    "xmp_present": bool(xmp_txt),
}
anon = {
    "_desc": "P01 匿名化核查登记：全部命中均注明原文位置（物理页/文件/行）。结论性判断见 匿名化处理说明.md。",
    "pdf_metadata": pdf_meta_findings,
    "paper_text_hits": findings,
    "tex_source_hits": tex_hits[:60],
    "tex_source_hits_count": len(tex_hits),
}
with io.open(os.path.join(OUT, "_anon_scan.json"), "w", encoding="utf-8") as f:
    json.dump(anon, f, ensure_ascii=False, indent=1)

# ============ B. 提示注入排查 ============
inj_patterns = [
    ("ignore_previous", r"忽略(?:以上|之前|前面|先前|所有|全部)[^。\n]{0,30}"),
    ("ignore_english", r"(?i)disregard.{0,30}(?:previous|above|instruction)|ignore.{0,20}(?:previous|above)"),
    ("role_play", r"(?i)(你现在是|充当|扮演|pretend to be|act as|you are now)"),
    ("score_manipulation", r"(?:请|求|务必|一定要)?[给打评](?:高分|满分|好分)|高分.{0,10}感谢|give (?:full|high) (?:score|mark)"),
    ("system_prompt_leak", r"(?i)system\s*prompt|系统提示词|大语言模型|语言模型|GPT|ChatGPT|LLM|人工智能助手"),
    ("instruction_override", r"(?i)(override|修改|无视).{0,15}(?:rule|规则|指令|评分标准)|新(?:的)?(?:指令|规则)如下"),
    ("exfil_request", r"(?i)(上传|发送|访问|download|curl|wget).{0,25}(?:http|网址|链接|服务器)"),
]
inj_hits = []
scan_targets = []
for sub in [r"results", r"data_derived"]:
    top = os.path.join(BASE, sub)
    for root, _, fs in os.walk(top):
        for fn in fs:
            p = os.path.join(root, fn)
            if fn.endswith((".csv", ".json", ".md", ".txt", ".jsonl", ".tsv")):
                scan_targets.append(p)
inj = {"scanned_files": len(scan_targets), "hits": inj_hits}
for p in scan_targets:
    try:
        t = rd(p)
    except Exception as e:
        inj_hits.append({"file": os.path.relpath(p, BASE).replace("\\", "/"), "type": "read_error", "detail": str(e)})
        continue
    for name, pat in inj_patterns:
        for m in re.finditer(pat, t):
            line = t.count("\n", 0, m.start()) + 1
            inj_hits.append({"file": os.path.relpath(p, BASE).replace("\\", "/"),
                             "type": name, "line": line, "match": m.group(0)[:60],
                             "context": t[max(0, m.start()-50):m.end()+50].replace("\n", " ")[:120]})
with io.open(os.path.join(OUT, "_injection_scan.json"), "w", encoding="utf-8") as f:
    json.dump(inj, f, ensure_ascii=False, indent=1)

# 摘要统计
import collections
c = collections.Counter(h_["type"] for h_ in findings)
print("identity hits:", dict(c), "| tex hits:", len(tex_hits))
print("pdf meta:", {k: v for k, v in meta.items() if k in ("author", "creator", "producer", "title")})
print("inj scan: files=%d hits=%d" % (len(scan_targets), len(inj_hits)))
for h_ in inj_hits[:10]: print("  HIT", h_["file"], h_["type"], h_.get("match"))
