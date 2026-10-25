# -*- coding: utf-8 -*-
"""P16 复检轮统计脚本。只读论文 tex/pdf，输出 JSON 到 _p16_tmp。不修改任何原文件。"""
import re, json, os, statistics as st, datetime
from collections import Counter

BASE = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线"
PAPER = os.path.join(BASE, "论文", "paper")
OUT = os.path.join(BASE, "评审", "_p16_tmp")
FILES = {
    "abstract": "abstract.tex",
    "sec1": "sections/sec1.tex", "sec2": "sections/sec2.tex",
    "sec3": "sections/sec3.tex", "sec4": "sections/sec4.tex",
    "sec5": "sections/sec5.tex", "sec6": "sections/sec6.tex",
    "sec7": "sections/sec7.tex", "sec8": "sections/sec8.tex",
    "sec9": "sections/sec9.tex",
    "appendix": "appendix.tex", "references": "references.tex",
}
BODY = ["abstract","sec1","sec2","sec3","sec4","sec5","sec6","sec7","sec8","sec9"]

def read(p):
    with open(p, encoding="utf-8") as f: return f.read()

def strip_comments(src):
    out = []
    for line in src.split("\n"):
        res, i = [], 0
        while i < len(line):
            if line[i] == "\\" and i+1 < len(line):
                res.append(line[i:i+2]); i += 2; continue
            if line[i] == "%":
                break
            res.append(line[i]); i += 1
        out.append("".join(res))
    return "\n".join(out)

def latex_to_text(s):
    s = re.sub(r"\\begin\{(equation|align\*?|table|tabular|figure|minipage|algorithmic|algorithm|longtable|enumerate|itemize|abstract)\*?\}", " ", s)
    s = re.sub(r"\\end\{[^}]*\}", " ", s)
    s = re.sub(r"\\(caption|title|section|subsection|paragraph|item|label)\s*\{([^{}]*)\}", r" \2 ", s)
    s = re.sub(r"\\cite\s*\{([^}]*)\}", " 引用 ", s)
    s = re.sub(r"\\ref\s*\{[^}]*\}", " REF ", s)
    s = re.sub(r"\\(textbf|textit|texttt|emph|mathrm|mathbf|text)\{([^{}]*)\}", r"\2", s)
    s = re.sub(r"\$[^$]*\$", " MATH ", s)
    s = re.sub(r"\$\$.*?\$\$", " MATH ", s, flags=re.S)
    s = re.sub(r"\\[a-zA-Z]+(\[[^\]]*\])?(\{[^{}]*\})?", " ", s)
    s = re.sub(r"[{}\[\]]", " ", s)
    s = re.sub(r"~", " ", s)
    return s

def clean_body(s):
    return re.sub(r"\\begin\{(table|tabular|longtable|equation|algorithm|algorithmic)\*?\}.*?\\end\{\1\*?\}", " ", s, flags=re.S)

def sentences(text):
    text = re.sub(r"\s+", "", text)
    parts = re.split(r"[。！？；]", text)
    return [p for p in parts if len(p) >= 4]

def slen(sent):
    han = len(re.findall(r"[\u4e00-\u9fff]", sent))
    words = len(re.findall(r"[A-Za-z0-9]+", sent))
    return han + words

def paragraphs(text):
    paras = []
    for blk in re.split(r"\n\s*\n", text):
        blk = blk.strip()
        if len(blk) > 40: paras.append(blk)
    return paras

res = {"files": {}}
texts = {}
for k, rel in FILES.items():
    src = read(os.path.join(PAPER, rel))
    nc = strip_comments(src)
    body = latex_to_text(clean_body(nc))
    body = re.sub(r"\s+", " ", body).strip()
    sents = sentences(body)
    lens = [slen(s) for s in sents] if sents else []
    mean = st.mean(lens) if lens else 0
    sd = st.pstdev(lens) if len(lens) > 1 else 0
    cv = sd/mean if mean else 0
    han = len(re.findall(r"[\u4e00-\u9fff]", body))
    words = len(re.findall(r"[A-Za-z0-9]+", body))
    # 段落级句长 CV（低突发段检测）
    paras = paragraphs(body)
    lowcv_paras = []
    for pi, p in enumerate(paras):
        ps = sentences(re.sub(r"\s+","",p))
        pl = [slen(x) for x in ps]
        if len(pl) >= 3:
            m = st.mean(pl); c = st.pstdev(pl)/m if m else 0
            if c < 0.30:
                lowcv_paras.append({"para_index": pi, "n_sent": len(pl), "cv": round(c,3),
                                    "head": re.sub(r"\s+","",p)[:50]})
    res["files"][k] = {
        "n_sent": len(lens), "sent_len_mean": round(mean,2), "sent_len_sd": round(sd,2),
        "sent_len_cv": round(cv,3),
        "han_chars": han, "western_tokens": words,
        "n_para": len(paras), "low_cv_paras": lowcv_paras,
    }
    texts[k] = body

# ---- 模板词库 ----
TPL = ["值得注意的是","综上所述","总而言之","不难发现","扮演着至关重要","至关重要","首先","其次",
       "本文提出","本文建立","本文将","有力支撑","此外","因此","然而","需要指出的是","具体而言",
       "与此同时","旨在","显著提升","全面提升","有效地","本章小结","结果表明","研究表明",
       "delve","It is worth noting","In conclusion","furthermore","moreover","comprehensive","crucial role","leverage"]
tpl = {}
for k in BODY:
    t = texts[k]; det = []
    for pat in TPL:
        for m in re.finditer(re.escape(pat), t, re.I if pat[0].isascii() else 0):
            det.append({"pat": pat, "ctx": t[max(0,m.start()-15):m.end()+15]})
    tot = max(1, res["files"][k]["han_chars"] + res["files"][k]["western_tokens"])
    tpl[k] = {"total": len(det), "per_1000": round(len(det)*1000/tot,2), "detail": det[:10]}

# ---- 指纹词 ----
FP = ["锚","口径","披露","如实","实锤","坐实","钉","点名","兜底","门带","指纹","复算","对账"]
fp = {}
for k, rel in FILES.items():
    src = read(os.path.join(PAPER, rel))
    nc = strip_comments(src)
    body_t = latex_to_text(nc)
    body_t = re.sub(r"\s+","",body_t)
    fp[k] = {w: body_t.count(w) for w in FP}
fp_body_total = {w: sum(fp[k][w] for k in FILES) for w in FP}
total_units = sum(res["files"][k]["han_chars"] + res["files"][k]["western_tokens"] for k in FILES)
fp_density = round(sum(fp_body_total.values())*1000/total_units, 2)

# ---- 注释层流水线痕迹重扫 ----
TRACE_PATS = {
    "SRC注释": r"%\s*SRC",
    "L阶段标记": r"L0[1-9]|L1[0-5]",
    "契约引用": r"契约",
    "logs路径": r"logs\\",
    "评审引用": r"M\d+|评审|红队|终审|质询",
    "数字底表": r"数字底表|SRC-0\d",
    "阶段writer": r"(abstract-writer|compiler|writer)",
    "禁词/措辞纪律": r"措辞纪律|禁词|表述规则",
}
traces = {}
all_comment_lines = []
for k, rel in FILES.items():
    src = read(os.path.join(PAPER, rel))
    # 注释行
    cl = []
    for i, line in enumerate(src.split("\n"), 1):
        m = re.search(r"(?<!\\)%", line)
        if m:
            cl.append((i, line[m.start():]))
    all_comment_lines.append({"file": k, "n_comment_lines": len(cl)})
    traces[k] = {}
    for name, pat in TRACE_PATS.items():
        # 注释层命中
        nh = sum(len(re.findall(pat, c)) for _, c in cl)
        # 全文（含正文层）命中，用于区分
        na = len(re.findall(pat, src))
        traces[k][name] = {"comment_layer": nh, "whole_file": na}
    traces[k]["comment_samples"] = [f"L{i}:{c[:60]}" for i, c in cl[:5]]

# ---- 对话残留 / Markdown / 未编译残留（正文层）----
DIAL = ["以下是","希望对您有帮助","作为一个人工智能","作为一个AI","抱歉，我不能","根据指示","TODO","待补充","占位符"]
dial = []
for k in BODY:
    t = texts[k]
    for p in DIAL:
        for m in re.finditer(re.escape(p), t):
            dial.append({"file": k, "pat": p, "ctx": t[max(0,m.start()-20):m.end()+20]})
md = {}
for k in BODY:
    t = texts[k]
    md[k] = {"bold_md": len(re.findall(r"\*\*[^*]+\*\*", t)),
             "emoji": len(re.findall(r"[\U0001F300-\U0001FAFF\u2700-\u27BF]", t)),
             "dollar_visible": len(re.findall(r"\$[^$]{1,60}\$", t))}

# ---- 图注/表注同构（S8）----
caps = []
for k, rel in FILES.items():
    src = read(os.path.join(PAPER, rel))
    for m in re.finditer(r"\\caption\s*\{", src):
        # 括号配平取 caption 全文
        start = m.end(); depth = 1; j = start
        while j < len(src) and depth > 0:
            if src[j] == "{": depth += 1
            elif src[j] == "}": depth -= 1
            j += 1
        caps.append({"file": k, "text": src[start:j-1]})
cap_datasync = [c for c in caps if re.search(r"数据源：", c["text"])]
cap_mech = [c for c in caps if "机制示意" in c["text"] and "不含数据" in c["text"]]
cap_mech_any = [c for c in caps if "机制" in c["text"] or "示意" in c["text"]]
cap_tails = [re.sub(r"\s+","",c["text"])[-25:] for c in caps if re.search(r"[\u4e00-\u9fff]", c["text"])]
tail_counter = Counter(cap_tails)

# ---- 章间风格距离 ----
def jaccard(a, b):
    A, B = Counter(re.findall(r"[\u4e00-\u9fff]", a)), Counter(re.findall(r"[\u4e00-\u9fff]", b))
    inter = sum((A & B).values()); union = sum((A | B).values())
    return inter/union if union else 0
dists = []
keys = BODY[1:]
for i in range(len(keys)-1):
    a, b = keys[i], keys[i+1]
    dists.append({"pair": f"{a}->{b}", "char_jaccard": round(jaccard(texts[a], texts[b]),3),
                  "sent_mean_gap": round(abs(res["files"][a]["sent_len_mean"]-res["files"][b]["sent_len_mean"]),2),
                  "cv_gap": round(abs(res["files"][a]["sent_len_cv"]-res["files"][b]["sent_len_cv"]),3)})

# ---- 元数据（S9）----
meta = {"tex_mtime": {}, "pdf": {}}
for k, rel in FILES.items():
    p = os.path.join(PAPER, rel)
    st_ = os.stat(p)
    meta["tex_mtime"][k] = datetime.datetime.fromtimestamp(st_.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
mp = os.path.join(PAPER, "main.pdf")
if os.path.exists(mp):
    st_ = os.stat(mp)
    meta["pdf"] = {"mtime": datetime.datetime.fromtimestamp(st_.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                   "size_kb": round(st_.st_size/1024,1)}
# PDF Producer/Creator 字符串粗提取
try:
    raw = open(mp, "rb").read()
    m = re.findall(rb"(Producer|Creator|CreationDate|ModDate)\s*\(([^)]{0,80})\)", raw)
    meta["pdf"]["info_pairs_inflat"] = [(a.decode(), b.decode("latin1")) for a, b in m[:8]]
    import zlib
    found = []
    for mm in re.finditer(rb"stream\r?\n", raw):
        s = mm.end()
        e = raw.find(b"endstream", s)
        if e == -1 or e - s > 3_000_000: continue
        try:
            d = zlib.decompress(raw[s:e])
            for a, b in re.findall(rb"(Producer|Creator|CreationDate|ModDate)\s*\(([^)]{0,80})\)", d):
                found.append((a.decode(), b.decode("latin1")))
        except Exception:
            pass
        if found: break
    meta["pdf"]["info_pairs"] = found[:8]
except Exception as ex:
    meta["pdf"]["extract_error"] = str(ex)

# ---- 附录守卫残留核对 ----
app = read(os.path.join(PAPER, "appendix.tex"))
guards = {"pendingtable_macro": len(re.findall(r"\\pendingtable", app)),
          "IfFileExists_guard": len(re.findall(r"\\IfFileExists", app)),
          "L15_or_L10_in_appendix": len(re.findall(r"L1[05]|L10", app))}

out = {"per_file": res["files"], "tpl": tpl, "fingerprint_words": {"per_file": fp, "total": fp_body_total, "density_per_1000": fp_density},
       "traces": traces, "comment_line_counts": all_comment_lines, "dialogue": dial[:20], "markdown": md,
       "captions": {"n_total": len(caps), "datasync_tail": len(cap_datasync), "mech_verbatim": len(cap_mech),
                    "mech_any": len(cap_mech_any), "tail_top": tail_counter.most_common(8),
                    "mech_samples": [c["text"][-60:] for c in cap_mech_any[:5]]},
       "chapter_distances": dists, "metadata": meta, "appendix_guards": guards}
with open(os.path.join(OUT, "p16_recheck.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print(json.dumps({"per_file": {k: {kk: vv for kk, vv in v.items() if kk != "low_cv_paras"} for k, v in res["files"].items()},
                  "low_cv": {k: [p["head"] for p in res["files"][k]["low_cv_paras"]] for k in BODY if res["files"][k]["low_cv_paras"]},
                  "tpl_totals": {k: (v["total"], v["per_1000"]) for k, v in tpl.items()},
                  "fp_total": fp_body_total, "fp_density": fp_density,
                  "traces_body": {k: {n: traces[k][n]["comment_layer"] for n in TRACE_PATS} for k in BODY},
                  "caps": out["captions"], "dists": dists, "meta": meta, "guards": guards,
                  "dial_n": len(dial), "md": md}, ensure_ascii=False, indent=1))
