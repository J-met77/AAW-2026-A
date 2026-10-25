# -*- coding: utf-8 -*-
"""P16 AI-detection statistics. Read-only over paper tex; writes JSON to tmp dir."""
import re, json, os, math, statistics as st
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
    """Remove % comments (keep \%)."""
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
    """text of prose only: drop tabular blocks / equations for sentence stats."""
    s = re.sub(r"\\begin\{(table|tabular|longtable|equation|algorithm|algorithmic)\*?\}.*?\\end\{\1\*?\}", " ", s, flags=re.S)
    return s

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
    paras = paragraphs(body)
    plens = [len(re.findall(r"[\u4e00-\u9fff]", p)) + len(re.findall(r"[A-Za-z0-9]+", p)) for p in paras]
    res["files"][k] = {
        "n_sent": len(lens), "sent_len_mean": round(mean,2), "sent_len_sd": round(sd,2),
        "sent_len_cv": round(cv,3), "min": min(lens) if lens else 0, "max": max(lens) if lens else 0,
        "han_chars": han, "western_tokens": words,
        "n_para": len(paras), "para_len_mean": round(st.mean(plens),1) if plens else 0,
        "para_len_cv": round(st.pstdev(plens)/st.mean(plens),3) if len(plens)>1 and st.mean(plens) else None,
    }
    texts[k] = body

# ---- template lexicon (CN + EN) ----
TPL = {
 "值得注意的是":0,"综上所述":0,"总而言之":0,"不难发现":0,"扮演着至关重要":0,
 "至关重要":0,"首先":0,"其次":0,"最后":0,"本文提出":0,"本文建立":0,"本文将":0,
 "为.*提供了有力支撑":1,"有力支撑":0,"进一步":0,"此外":0,"因此":0,"然而":0,
 "需要指出的是":0,"具体而言":0,"与此同时":0,"在.*背景下":1,"旨在":0,"显著提升":0,
 "全面提升":0,"有效地":0,"本章小结":0,"结果表明":0,"研究表明":0,
 "delve":0,"It is worth noting":0,"In conclusion":0,"furthermore":0,"moreover":0,
 "comprehensive":0,"crucial role":0,"leverage":0,
}
tpl_hits = {}
for k in BODY:
    t = texts[k]; hits = []
    for pat, is_re in TPL.items():
        if is_re:
            n = len(re.findall(pat, t))
        else:
            n = t.count(pat)
        if n:
            for m in re.finditer(pat, t) if is_re else []:
                hits.append({"pat": pat, "ctx": t[max(0,m.start()-18):m.end()+18]})
            if not is_re:
                for m in re.finditer(re.escape(pat), t):
                    hits.append({"pat": pat, "ctx": t[max(0,m.start()-18):m.end()+18]})
            tpl_hits.setdefault(k, {"count":0, "detail":[]})
            tpl_hits[k]["count"] += n
            tpl_hits[k]["detail"] += [{"pat":pat,"ctx":h["ctx"]} for h in hits[:0]] + ([{"pat":pat,"ctx":x["ctx"]} for x in (hits if is_re else hits)][:n] if not is_re else [])
    # simpler: rebuild detail
    del tpl_hits
    tpl_hits = {}
for k in BODY:
    t = texts[k]; det = []
    for pat, is_re in TPL.items():
        if is_re:
            ms = list(re.finditer(pat, t))
        else:
            ms = list(re.finditer(re.escape(pat), t))
        for m in ms:
            det.append({"pat": pat, "ctx": t[max(0,m.start()-15):m.end()+15]})
    tot_chars = max(1, res["files"][k]["han_chars"] + res["files"][k]["western_tokens"])
    tpl_hits[k] = {"total": len(det), "per_1000": round(len(det)*1000/tot_chars, 2), "detail": det}

# ---- connective density ----
CONN = ["因此","然而","此外","其一","其二","其三","即","故","其中","据此","相应","同时","而","须","即"]
conn_stats = {}
for k in BODY:
    t = texts[k]; n = sum(t.count(c) for c in CONN)
    tot = max(1, res["files"][k]["han_chars"])
    conn_stats[k] = {"count": n, "per_1000_han": round(n*1000/tot, 2)}

# ---- dialogue residue / pipeline traces ----
DIAL_BODY = ["以下是","好的，","希望对您有帮助","作为一个人工智能","作为一个AI","抱歉，我不能","根据指示","如您所见","让我们","我们来","TODO","占位符","待补充"]
DIAL_META = ["好的","作为 AI","作为AI","根据指示","以上是","以下是"]
SRC_PAT = re.compile(r"%\s*SRC")
META_TRACE = {
 "SRC注释": 0, "L0X阶段标记": 0, "契约引用": 0, "日志路径": 0,
 "评审记录引用": 0, "数字底表": 0, "表述规则": 0,
}
dial_detail = []
meta_counts = {}
for k, rel in FILES.items():
    src = read(os.path.join(PAPER, rel))
    comments = "\n".join(l for l in src.split("\n") if "%" in l)
    for p in DIAL_BODY + DIAL_META:
        for m in re.finditer(re.escape(p), src):
            dial_detail.append({"file": k, "pat": p, "ctx": src[max(0,m.start()-25):m.end()+25].replace("\n"," ")})
    meta_counts[k] = {
        "src_comments": len(SRC_PAT.findall(src)),
        "L_stage_marks": len(re.findall(r"L0?\d\s*(阶段|writer|compiler|产出|注入|对接|修复|对账)", src)) + len(re.findall(r"L1[0-5]|\bL0[1-9]\b", src)),
        "contract_refs": src.count("契约"),
        "log_paths": len(re.findall(r"logs\\", src)),
        "review_refs": len(re.findall(r"M8|评审记录|SRC-0\d", src)),
        "数字底表": src.count("数字底表"),
    }

# ---- markdown / uncompiled latex residue in BODY text ----
md = {}
for k in BODY:
    t = texts[k]
    md[k] = {
        "bold_md": len(re.findall(r"\*\*[^*]+\*\*", t)),
        "heading_md": len(re.findall(r"##|#\s", t)),
        "emoji": len(re.findall(r"[\U0001F300-\U0001FAFF\u2700-\u27BF]", t)),
        "dollar_latex": len(re.findall(r"\$[^$]{1,60}\$", t)),
    }

# ---- chapter style distances ----
def chapter_tokens(t):
    return re.findall(r"[\u4e00-\u9fff]", t)
def jaccard(a, b):
    A, B = Counter(a), Counter(b)
    inter = sum((A & B).values()); union = sum((A | B).values())
    return inter/union if union else 0
dists = []
keys = BODY[1:]  # sec1..sec9
for i in range(len(keys)-1):
    a, b = keys[i], keys[i+1]
    ja = jaccard(chapter_tokens(texts[a]), chapter_tokens(texts[b]))
    ma, mb = res["files"][a]["sent_len_mean"], res["files"][b]["sent_len_mean"]
    cva, cvb = res["files"][a]["sent_len_cv"], res["files"][b]["sent_len_cv"]
    dists.append({"pair": f"{a}->{b}", "char_jaccard": round(ja,3),
                  "sent_mean_gap": round(abs(ma-mb),2), "cv_gap": round(abs(cva-cvb),3)})

res.update({"tpl_hits": {k: {"total": v["total"], "per_1000": v["per_1000"], "patterns": [d["pat"] for d in v["detail"]], "detail_head": v["detail"][:6]} for k, v in tpl_hits.items()},
            "conn_stats": conn_stats, "dialogue_residue": dial_detail[:20], "meta_traces": meta_counts,
            "markdown_residue": md, "chapter_distances": dists})
with open(os.path.join(OUT, "p16_stats.json"), "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print(json.dumps({"per_file": res["files"], "tpl_totals": {k: (v["total"], v["per_1000"]) for k, v in tpl_hits.items()},
                  "conn": conn_stats, "md": md, "dists": dists}, ensure_ascii=False, indent=1))
print("DIAL:", json.dumps(dial_detail[:10], ensure_ascii=False))
print("META:", json.dumps({k: meta_counts[k] for k in BODY}, ensure_ascii=False))
