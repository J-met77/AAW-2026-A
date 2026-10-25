# -*- coding: utf-8 -*-
"""P01 索引构建：formulas_index.json / figures_index.json / code_index.json / results_files_index.json
数据源：论文\paper\main.aux（label→编号→页码，权威）、sections/*.tex（公式 LaTeX 原文）、
appendix.tex（附录表）、code\（行数实测）、results\（清单实测）。只读不执行。"""
import os, re, json, io, hashlib

BASE = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线"
OUT = os.path.join(BASE, r"评审\P01_抽取包")
PAP = os.path.join(BASE, r"论文\paper")

def rd(p):
    with io.open(p, encoding="utf-8") as f: return f.read()

# ---------- 1. aux label 表 ----------
aux = rd(os.path.join(PAP, "main.aux"))
label_re = re.compile(r"\\newlabel\{([^}]+)\}\{\{([^}]*)\}\{(\d+)\}\{")
labels = {}
for m in label_re.finditer(aux):
    labels[m.group(1)] = {"num": m.group(2), "page": int(m.group(3))}

def phys(p):  # 正文页码→物理页
    return p + 4

# ---------- 2. 公式索引（16 编号式） ----------
eq_index = []
sec_files = ["sec1", "sec2", "sec3", "sec4", "sec5", "sec6", "sec7", "sec8", "sec9"]
eq_re = re.compile(r"\\begin\{equation\}(.*?)\\end\{equation\}", re.S)
lbl_re = re.compile(r"\\label\{([^}]+)\}")
for sf in sec_files:
    tex = rd(os.path.join(PAP, "sections", sf + ".tex"))
    for m in eq_re.finditer(tex):
        body = m.group(1)
        lm = lbl_re.search(body)
        key = lm.group(1) if lm else None
        latex = body.strip()
        latex = re.sub(r"\\label\{[^}]+\}", "", latex).strip()
        latex = re.sub(r"\s+", " ", latex)
        entry = {
            "eq_no": labels[key]["num"] if key in labels else None,
            "label": key,
            "printed_page": labels[key]["page"] if key in labels else None,
            "pdf_phys_page": phys(labels[key]["page"]) if key in labels else None,
            "source_tex": "paper/sections/%s.tex" % sf,
            "latex": latex[:400],
        }
        eq_index.append(entry)
eq_index.sort(key=lambda e: (e["eq_no"] or "?") .replace("A", "9") if e["eq_no"] else "z")
# 按编号自然排序
def eqkey(e):
    n = e["eq_no"] or ""
    m = re.match(r"(\d+)\.(\d+)", n)
    return (int(m.group(1)), int(m.group(2))) if m else (99, 99)
eq_index.sort(key=eqkey)
with io.open(os.path.join(OUT, "formulas_index.json"), "w", encoding="utf-8") as f:
    json.dump({"_desc": "16 个编号公式索引；printed_page=正文页脚页码，pdf_phys_page=物理页（=页脚+4）；latex 为原文（label 已剥）",
               "count": len(eq_index), "equations": eq_index}, f, ensure_ascii=False, indent=1)

# ---------- 3. 图表索引 ----------
# 图：正文的 figure 环境 label fig:*；附录 fig:A1
fig_caps = {}
for sf in sec_files:
    tex = rd(os.path.join(PAP, "sections", sf + ".tex"))
    for env in re.finditer(r"\\begin\{figure\}.*?\\end\{figure\}", tex, re.S):
        b = env.group(0)
        lm = re.search(r"\\label\{(fig:[^}]+)\}", b)
        cm = re.search(r"\\caption\{", b)
        cap = ""
        if cm:
            s = cm.end(); depth = 1; i = s
            while i < len(b) and depth:
                if b[i] == "{": depth += 1
                elif b[i] == "}": depth -= 1
                i += 1
            cap = b[s:i-1]
            cap = re.sub(r"\\(?:texttt|textbf|textit|mathrm|mathbf)\{([^{}]*)\}", r"\1", cap)
            cap = re.sub(r"\$[^$]*\$", "…", cap)
            cap = re.sub(r"\\[a-zA-Z]+", "", cap)
            cap = re.sub(r"[{}]", "", cap)
            cap = re.sub(r"\s+", " ", cap).strip()
        if lm: fig_caps[lm.group(1)] = (cap, "paper/sections/%s.tex" % sf)
# appendix 图 A1
apx = rd(os.path.join(PAP, "appendix.tex"))
lmA = re.search(r"\\label\{fig:A1\}", apx)
fig_caps["fig:A1"] = ("问题一卡片式交付样张（卡片版 xlsx 的 beer_1 工作表）：勾位/0 分留空/子项标记/批注与 summary 数值；Excel COM 导出非程序重绘", "paper/appendix.tex")

figs = []
for key, (cap, src) in fig_caps.items():
    if key not in labels: continue
    figs.append({"fig_no": "图" + labels[key]["num"], "label": key,
                 "title": cap[:120], "printed_page": labels[key]["page"],
                 "pdf_phys_page": phys(labels[key]["page"]), "source_tex": src})
def figkey(e):
    m = re.match(r"图(\d+)", e["fig_no"]); return int(m.group(1)) if m else 99
figs.sort(key=figkey)

# 表：正文 10 + 附录 10
tabs = []
for sf in sec_files:
    tex = rd(os.path.join(PAP, "sections", sf + ".tex"))
    envs = list(re.finditer(r"\\begin\{table\}.*?\\end\{table\}", tex, re.S))
    if "\\begin{longtable}" in tex:  # longtable 自含 caption/label（如 tab:symbol）
        envs += list(re.finditer(r"\\begin\{longtable\}.*?\\end\{longtable\}", tex, re.S))
    for env in envs:
        b = env.group(0)
        lm = re.search(r"\\label\{(tab:[^}]+)\}", b)
        cm = re.search(r"\\caption\{([^}]*)\}", b)
        if lm and lm.group(1) in labels:
            tabs.append({"tab_no": "表" + labels[lm.group(1)]["num"], "label": lm.group(1),
                         "title": (cm.group(1) if cm else "")[:80].replace("\\", ""),
                         "printed_page": labels[lm.group(1)]["page"],
                         "pdf_phys_page": phys(labels[lm.group(1)]["page"]),
                         "source_tex": "paper/sections/%s.tex" % sf,
                         "where": "正文"})
# longtable/表件在 tabs/*.tex（附录 A5/A6/A7/A9）
for tf in ["tabA4_q2_top3.tex", "tabA5_q2_expand.tex", "tabA6_q2_argument.tex",
           "tabA7_dual_track.tex", "tabA8_oavref.tex", "tabAtier_anchor_full.tex"]:
    t = rd(os.path.join(PAP, "tabs", tf))
    cm = re.search(r"\\caption\{", t)
    cap = ""
    if cm:
        s = cm.end(); depth = 1; i = s; b = t
        while i < len(b) and depth:
            if b[i] == "{": depth += 1
            elif b[i] == "}": depth -= 1
            i += 1
        cap = re.sub(r"\$[^$]*\$", "…", b[s:i-1]); cap = re.sub(r"\\[a-zA-Z]+|[{}]", "", cap)
        cap = re.sub(r"\s+", " ", cap).strip()
    lm = re.search(r"\\label\{(tab:[^}]+)\}", t)
    key = lm.group(1) if lm else None
    if key in labels:
        tabs.append({"tab_no": "表" + labels[key]["num"], "label": key, "title": cap[:80],
                     "printed_page": labels[key]["page"], "pdf_phys_page": phys(labels[key]["page"]),
                     "source_tex": "paper/tabs/" + tf, "where": "附录（脚本自 results 生成）"})
# appendix.tex 内联/守卫表（A1/A2/A3 表体 + A4/A8 \input 守卫 + A9 代码索引）
for lm in re.finditer(r"\\label\{(tab:A\d+)\}", apx):
    key = lm.group(1)
    cm = re.findall(r"\\caption\{([^}\n]*)\}", apx)
    tabs.append({"tab_no": "表" + labels[key]["num"], "label": key,
                 "title": [c for c in cm if c][:0] or labels.get(key, {}).get("num", ""),
                 "printed_page": labels[key]["page"], "pdf_phys_page": phys(labels[key]["page"]),
                 "source_tex": "paper/appendix.tex", "where": "附录"})
def tabkey(e):
    m = re.match(r"表A?(\d+)", e["tab_no"]); return (1 if "A" in e["tab_no"] else 0, int(m.group(1)))
tabs.sort(key=tabkey)
# 修正内联表标题（从 appendix.tex caption 抓）
fix = {"tab:A1": "复现审计事实表", "tab:A2": "run.sh 全序执行与实测耗时", "tab:A3": "随机种子指派表",
       "tab:A4": "问题二 50 维 Top-3 清单（含频率）", "tab:A8": "OAV_ref 敏感性明细（7 化学锚维+汇总行）",
       "tab:A9": "核心代码索引"}
for t in tabs:
    if t["label"] in fix: t["title"] = fix[t["label"]]

with io.open(os.path.join(OUT, "figures_index.json"), "w", encoding="utf-8") as f:
    json.dump({"_desc": "图表索引：正文 15 图 + 附录样卡 1 图 + 正文 10 表 + 附录 10 表；printed_page=页脚页码，pdf_phys_page=物理页；源数据文件见 caption 尾部'数据源：'标注",
               "figures": {"count": len(figs), "body": [x for x in figs if x["label"] != "fig:A1"],
                           "appendix": [x for x in figs if x["label"] == "fig:A1"]},
               "tables": {"count": len(tabs),
                          "body": [x for x in tabs if x["where"] == "正文"],
                          "appendix": [x for x in tabs if x["where"] != "正文"]}},
              f, ensure_ascii=False, indent=1)

# ---------- 4. 代码索引（28 件） ----------
roles = {
    "run.sh": "四阶段全序编排（--stage/--skip-stage1；Q2 检查点续跑）",
    "requirements.txt": "Python 依赖锁定",
    "common.py": "唯一公共依赖：seed_of、load_raw、feature_space、oav_series、style_groups 与路径常量",
    "q1_pipeline.py": "问题一主管线：三锚定标定、融合、验证族 V1–V6（Q3 画像链函数级复用）",
    "q1_delivery.py": "机读层与区间层交付（250×51 整数、161 列区间）",
    "q1_card_delivery.py": "卡片版 xlsx 交付（251 sheet，52 维卡片口径）",
    "q1_deepen.py": "D1–D6 深化：OAV_ref 敏感性、双轨对照、断链证据、等级分布",
    "q2_pipeline.py": "问题二：建图、Leiden 共识、三法重要性、bootstrap 稳定性（检查点续跑）",
    "q3_pipeline.py": "问题三：copula 生成、质量门、画像、迁移与缺陷约束双口径",
    "figures_export.py": "figures_data 契约件导出与对表",
    "figures_render.py": "数据图渲染（15 图主体）",
    "figures_flow.py": "机制示意图（技术路线、三锚链、copula 链）",
    "figures_deepen.py": "深化图与 15 图收口",
    "figures_common.py": "图样式与色板公共件",
    "m7_summary.py": "m7 关键数字底表生成",
    "p_first_round.py": "校验门 P04/P06/P06b/P11（27 项）",
    "fixtures_results.py": "results fixtures（测试）", "test_common.py": "common 单元测试",
    "test_figures.py": "图表模块测试", "test_m7_summary.py": "m7_summary 测试",
    "test_p_first_round.py": "校验门测试", "test_q1_card_delivery.py": "卡片版交付测试",
    "test_q1_deepen.py": "深化件测试", "test_q1_delivery.py": "交付层测试",
    "test_q1_pipeline.py": "Q1 主管线测试", "test_q2_pipeline.py": "Q2 主管线测试",
    "test_q3_pipeline.py": "Q3 主管线测试", "test_run_sh.py": "run.sh 编排测试",
}
order = ["run.sh", "requirements.txt"] + \
        ["common.py","q1_pipeline.py","q1_delivery.py","q1_card_delivery.py","q1_deepen.py",
         "q2_pipeline.py","q3_pipeline.py","figures_export.py","figures_render.py","figures_flow.py",
         "figures_deepen.py","figures_common.py","m7_summary.py","p_first_round.py"] + \
        ["fixtures_results.py","test_common.py","test_q1_pipeline.py","test_q1_delivery.py",
         "test_q1_card_delivery.py","test_q1_deepen.py","test_q2_pipeline.py","test_q3_pipeline.py",
         "test_figures.py","test_m7_summary.py","test_p_first_round.py","test_run_sh.py"]
code = []
for i, fn in enumerate(order, 1):
    if fn in ("run.sh", "requirements.txt"): rel = os.path.join("code", fn)
    elif fn.startswith("test") or fn == "fixtures_results.py": rel = os.path.join("code", "tests", fn)
    else: rel = os.path.join("code", "src", fn)
    p = os.path.join(BASE, rel)
    with io.open(p, "rb") as f: raw = f.read()
    nlines = raw.count(b"\n") + (0 if raw.endswith(b"\n") or not raw else 1)
    code.append({"idx": i, "file": fn, "path": rel.replace("\\", "/"),
                 "lines": nlines, "bytes": len(raw),
                 "sha256_12": hashlib.sha256(raw).hexdigest()[:12],
                 "role": roles.get(fn, ""),
                 "in_appendix": "附录 A7 源程序清单（全量 \\lstinputlisting）"})
total = sum(c["lines"] for c in code)
with io.open(os.path.join(OUT, "code_index.json"), "w", encoding="utf-8") as f:
    json.dump({"_desc": "代码索引 28 件=run.sh+requirements.txt+src 14+tests 12；行数/字节/sha256 均为本次实测；论文附录 A7 逐件全量收录",
               "count": len(code), "total_lines": total,
               "src_lines": sum(c["lines"] for c in code if c["path"].startswith("code/src")),
               "tests_lines": sum(c["lines"] for c in code if c["path"].startswith("code/tests")),
               "files": code}, f, ensure_ascii=False, indent=1)

# ---------- 5. 结果文件索引 ----------
qmap = {
 "问题1_内部_三列组.csv": ("Q1", "内部件：等级+ŝ+区间全量（敏感性分析用）"),
 "问题1_感官评分表.csv": ("Q1", "机读层：250×51 整数等级（官方投递口径）"),
 "问题1_感官评分表_卡片版.xlsx": ("Q1", "卡片层：251 sheet 品评卡样式"),
 "问题1_连续分与区间.csv": ("Q1", "区间层：连续分+bootstrap 95% 区间（161 列）"),
 "问题1_验证族.json": ("Q1", "验证族 V1–V6 落盘"),
 "P_first_round_校验报告.json": ("公共", "首轮校验门 P04/P06/P06b/P11（27 项全 PASS）"),
 "m7_关键数字底表.json": ("公共", "关键数字底表（机读）"),
 "m7_关键数字底表.md": ("公共", "关键数字底表（人读）"),
}
for f_ in ["问题2_6csv复算对照.csv","问题2_Top3回簇展开.csv","问题2_Top3清单.csv","问题2_bootstrap检查点.pkl",
           "问题2_复现证明_原始值口径.json","问题2_方法间Jaccard.csv","问题2_汇总.json","问题2_稳定性表.csv",
           "问题2_论证层_维度Top3与origin.csv","问题2_负强对披露.csv"]:
    qmap[f_] = ("Q2", "")
qmap["问题2_Top3清单.csv"] = ("Q2", "50 维 Top-3 清单（含三档频率）")
qmap["问题2_Top3回簇展开.csv"] = ("Q2", "Top-3 回簇展开 150 行")
qmap["问题2_论证层_维度Top3与origin.csv"] = ("Q2", "论证层：origin/阈值档/6csv 参照 150 行")
qmap["问题2_复现证明_原始值口径.json"] = ("Q2", "Spearman 口径复现证明（26565 格 max_dev 6.661e-16）")
qmap["问题2_稳定性表.csv"] = ("Q2", "bootstrap 500 稳定性")
qmap["问题2_方法间Jaccard.csv"] = ("Q2", "方法间 Jaccard（0.335→0.416）")
qmap["问题2_负强对披露.csv"] = ("Q2", "负强对 91 条披露（不入图）")
qmap["问题2_bootstrap检查点.pkl"] = ("Q2", "bootstrap 检查点（续跑用，非评审数据件）")
for f_ in ["问题3_t2n阈值敏感性.csv","问题3_四件套评估.csv","问题3_基线对照.csv","问题3_汇总.json",
           "问题3_生成画像.csv","问题3_相关结构保真对照.csv","问题3_缺陷约束严格口径.csv",
           "问题3_缺陷约束感官级stale_hops.csv","问题3_质量门覆盖.json","问题3_迁移结果.csv","问题3_迁移谱.csv"]:
    qmap[f_] = ("Q3", "")
qmap["问题3_生成画像.csv"] = ("Q3", "22 风格×50 维生成画像（1100 行）")
qmap["问题3_迁移结果.csv"] = ("Q3", "11 款 Pils/Lager→Tripel 迁移（含缩短比）")
qmap["问题3_缺陷约束严格口径.csv"] = ("Q3", "缺陷约束严格口径 44 行逐格复核")
qmap["问题3_质量门覆盖.json"] = ("Q3", "质量门覆盖 22 风格（21/22 过门）")
qmap["问题3_四件套评估.csv"] = ("Q3", "评估四件套")
qmap["问题3_相关结构保真对照.csv"] = ("Q3", "相关结构保真（中位 0.9308 对基线）")
qmap["问题3_基线对照.csv"] = ("Q3", "列独立/均值噪声两基线")
qmap["问题3_t2n阈值敏感性.csv"] = ("Q3", "t2n 阈值三档敏感性")
qmap["问题3_缺陷约束感官级stale_hops.csv"] = ("Q3", "感官级 stale_hops 约束（10/11）")
qmap["问题3_迁移谱.csv"] = ("Q3", "迁移谱（补充件）")

res = []
rdir = os.path.join(BASE, "results")
for fn in sorted(os.listdir(rdir)):
    p = os.path.join(rdir, fn)
    if os.path.isfile(p):
        with open(p, "rb") as f: raw = f.read(64*1024)
        import os as _os
        size = _os.path.getsize(p)
        q, d = qmap.get(fn, ("?", ""))
        res.append({"file": fn, "path": "results/" + fn, "group": q,
                    "desc": d, "bytes": size, "kind": fn.split(".")[-1]})
figs_dir = os.path.join(rdir, "figures_data")
fd = []
for fn in sorted(os.listdir(figs_dir)):
    q, d = ("figures_data", "论文图表数据契约件（图 N 数据源）")
    fd.append({"file": fn, "path": "results/figures_data/" + fn, "group": q,
               "desc": d, "bytes": os.path.getsize(os.path.join(figs_dir, fn)), "kind": fn.split(".")[-1]})
# data_derived 六件
ddir = os.path.join(BASE, "data_derived")
dd = []
for fn in sorted(os.listdir(ddir)):
    p = os.path.join(ddir, fn)
    if os.path.isfile(p):
        dd.append({"file": fn, "path": "data_derived/" + fn, "group": "data_derived",
                   "desc": "数据考据产物（六件之一）" if fn != "scripts" else "",
                   "bytes": os.path.getsize(p), "kind": fn.split(".")[-1]})
with io.open(os.path.join(OUT, "results_files_index.json"), "w", encoding="utf-8") as f:
    json.dump({"_desc": "结果文件索引：results 根 29 件（Q1 5+Q2 10+Q3 11+公共 3）+figures_data 19 件+data_derived 6 件；与任务简报口径（Q1 六/Q2 十/Q3 十三）差异见 P01 报告 §对账",
               "results_root": {"count": len(res), "files": res},
               "counts_by_group": {g: sum(1 for x in res if x["group"] == g) for g in ["Q1","Q2","Q3","公共"]},
               "figures_data": {"count": len(fd), "files": fd},
               "data_derived": {"count": len(dd), "files": dd}}, f, ensure_ascii=False, indent=1)

print("eq=%d figs=%d tabs=%d code=%d(+%d lines) res_root=%d fd=%d dd=%d" % (
    len(eq_index), len(figs), len(tabs), len(code), total, len(res), len(fd), len(dd)))
