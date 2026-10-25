# -*- coding: utf-8 -*-
"""Z1 机检自评脚本（只读论文源）。
用法: python z1_metrics.py <tex_root> <out_json>
指标: 指纹词频/套话词库(一级+二级)/句长均值与CV/段落句长突发度/图注句式雷同度/数字清单/引用键计数
统计口径: 注释剥离后的可见文本(与编译 PDF 散文层一致)。
"""
import sys, os, re, json, statistics

TIER1 = ["值得注意的是", "综上所述", "总而言之", "不难发现", "至关重要", "有力支撑",
         "扮演着", "毋庸讳言", "众所周知", "毋庸置疑", "delve", "It is worth noting",
         "In conclusion", "首先值得注意的是"]
TIER2 = ["此外", "与此同时", "因此", "然而", "首先", "其次", "最后", "进一步"]
FPRINT = ["锚定", "锚", "口径", "披露", "如实", "实锤", "坐实", "钉定", "钉", "点名",
          "兜底", "门带", "指纹", "联立", "恒为"]

def strip_comments(text):
    out = []
    for line in text.split("\n"):
        i, n = 0, len(line)
        cut = None
        while i < n:
            c = line[i]
            if c == "\\":
                i += 2
                continue
            if c == "%":
                cut = i
                break
            i += 1
        out.append(line if cut is None else line[:cut])
    return "\n".join(out)

def math_strip(t):
    t = re.sub(r"(?s)\\begin\{(equation|align|gather|cases|algorithm|algorithmic|tabular|longtable)\*?\}.*?\\end\{\1\*?\}", " ", t)
    t = re.sub(r"(?s)\\\[.*?\\\]", " ", t)
    t = re.sub(r"(?s)\$\$.*?\$\$", " ", t)
    t = re.sub(r"\$[^$]*\$", " ", t)
    return t

def prose_view(t):
    t = re.sub(r"(?s)%.*", "", t)  # safety
    t = math_strip(t)
    t = re.sub(r"\\begin\{[a-zA-Z*]+\}", " ", t)
    t = re.sub(r"\\end\{[a-zA-Z*]+\}", " ", t)
    t = re.sub(r"\\(label|ref|eqref|cite|includegraphics|input|lstinputlisting)\s*(\[[^\]]*\])?\{[^{}]*\}", " ", t)
    t = re.sub(r"\\[a-zA-Z]+\*?", " ", t)
    t = t.replace("~", " ")
    t = re.sub(r"[{}\[\]]", " ", t)
    return t

def sentences(t):
    parts = re.split(r"[。！？]", t)
    return [p.strip() for p in parts if len(p.strip()) >= 2]

def cjk_len(t):
    return len(re.findall(r"[\u4e00-\u9fff]", t))

def main(root, out_path):
    files = []
    for p in sorted(os.listdir(root)):
        if p.endswith(".tex"):
            files.append((p, os.path.join(root, p)))
    sdir = os.path.join(root, "sections")
    if os.path.isdir(sdir):
        for p in sorted(os.listdir(sdir)):
            if p.endswith(".tex"):
                files.append(("sections/" + p, os.path.join(sdir, p)))
    res = {"files": {}, "totals": {}}
    tot = {"cjk": 0, "sent": 0, "t1": 0, "t2": 0, "fp": {k: 0 for k in FPRINT},
           "cap_src": 0, "cap_mech": 0, "nums": []}
    for rel, path in files:
        raw = open(path, encoding="utf-8").read()
        body = strip_comments(raw)
        pv = prose_view(body)
        cjk = cjk_len(pv)
        sents = sentences(pv)
        slens = [cjk_len(s) + len(re.findall(r"[A-Za-z0-9]+", s)) for s in sents]
        mean = statistics.mean(slens) if slens else 0
        cv = (statistics.pstdev(slens) / mean) if mean else 0
        # paragraph burstiness (blank-line blocks, prose view of body w/o caption-mangling)
        pblocks = [prose_view(b) for b in re.split(r"\n\s*\n", body)]
        pcvs = []
        for pb in pblocks:
            ss = sentences(pb)
            if len(ss) >= 3:
                L = [cjk_len(s) + len(re.findall(r"[A-Za-z0-9]+", s)) for s in ss]
                m = statistics.mean(L)
                if m:
                    pcvs.append(statistics.pstdev(L) / m)
        t1 = {w: pv.count(w) for w in TIER1}
        t2 = {w: pv.count(w) for w in TIER2}
        fp = {}
        for w in FPRINT:
            fp[w] = len(re.findall(w, body))  # 全文可见层计数(含表格/图注)
        caps = re.findall(r"\\caption\{", body)
        cap_src = len(re.findall(r"数据源：", body))
        cap_mech = len(re.findall(r"机制示意图，不含数据", body))
        nums = re.findall(r"\d+(?:\.\d+)?", body)
        res["files"][rel] = {
            "cjk": cjk, "n_sent": len(sents), "sent_mean": round(mean, 2),
            "sent_cv": round(cv, 3), "para_cv_median": round(statistics.median(pcvs), 3) if pcvs else None,
            "para_n": len(pcvs), "para_cv_lt030": sum(1 for c in pcvs if c < 0.30),
            "tier1": {k: v for k, v in t1.items() if v}, "tier1_total": sum(t1.values()),
            "tier2_total": sum(t2.values()),
            "tier2_per_k": round(sum(t2.values()) / cjk * 1000, 2) if cjk else 0,
            "fingerprint": fp, "cap_data_source": cap_src, "cap_mech_fixed": cap_mech,
            "n_caption_cmds": len(caps), "n_numbers": len(nums),
            "cite": len(re.findall(r"\\cite\{", body)), "ref": len(re.findall(r"\\ref\{", body)),
            "eqref": len(re.findall(r"\\eqref\{", body)), "label": len(re.findall(r"\\label\{", body)),
        }
        tot["cjk"] += cjk
        tot["sent"] += len(sents)
        tot["t1"] += sum(t1.values())
        tot["t2"] += sum(t2.values())
        for k in FPRINT:
            tot["fp"][k] += fp[k]
        tot["cap_src"] += cap_src
        tot["cap_mech"] += cap_mech
        tot["nums"] += nums
        res["files"][rel]["numbers_multiset"] = dict(sorted(((k, nums.count(k)) for k in set(nums)), key=lambda x: -x[1]))
    res["totals"] = {
        "cjk": tot["cjk"], "n_sent": tot["sent"],
        "tier1_total": tot["t1"],
        "tier2_per_k": round(tot["t2"] / tot["cjk"] * 1000, 2) if tot["cjk"] else 0,
        "fingerprint": tot["fp"],
        "fp_per_k": round(sum(tot["fp"].values()) / tot["cjk"] * 1000, 2) if tot["cjk"] else 0,
        "cap_data_source": tot["cap_src"], "cap_mech_fixed": tot["cap_mech"],
        "numbers_total": len(tot["nums"]),
    }
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    t = res["totals"]
    print(f"cjk={t['cjk']} sent={t['n_sent']} tier1={t['tier1_total']} tier2/k={t['tier2_per_k']}")
    print(f"fp/k={t['fp_per_k']} fp={t['fingerprint']}")
    print(f"cap数据源={t['cap_data_source']} cap机制={t['cap_mech_fixed']} nums={t['numbers_total']}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
