# -*- coding: utf-8 -*-
"""L15 合稿：sections markdown → paper.tex（本论文特定模式转换）+ 编译。"""
import os, re, subprocess, sys
from pathlib import Path as _Path

P = str(_Path(__file__).resolve().parents[3] / "基线" / "论文")   # __file__ 相对推导
S = P + r"\sections"
ORDER = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]

FIG_MAP = {
    "fig0": "fig0_全局技术路线图", "图 3": "fig3_三锚定标定路线图", "fig3": "fig3_三锚定标定路线图",
    "图 6": "fig6_共表达网络图", "图 8": "fig8_生成机制示意图", "fig8": "fig8_生成机制示意图",
    "图 1": "fig1_量纲全景与检出限指纹", "图 4": "fig4_层0性能对S3基线",
    "图 10": "fig10_质量门与四件套", "图 12": "fig12_迁移缺陷OAV对照",
    "fig10": "fig10_质量门与四件套", "fig12": "fig12_迁移缺陷OAV对照", "fig1": "fig1_量纲全景与检出限指纹",
    "fig4": "fig4_层0性能对S3基线",
}


def md2tex(md):
    seen_h1 = [False]
    out = []
    lines = md.split("\n")
    i = 0
    # 去标题行（首行 # 章名由 section 生成）
    def inline(t):
        t = re.sub(r"<!--.*?-->", "", t)
        t = re.sub(r"!\[(.*?)\]\((.*?)\)",
                   lambda m: "\\begin{figure}[H]\\centering\\includegraphics[width=0.9\\linewidth]{"
                             + m.group(2) + "}\\caption{" + m.group(1) + "}\\end{figure}", t)
        t = t.replace("⟪TODO:M6⟫", "{\\color{red}[待填]}").replace("⟪TODO:Q2⟫", "{\\color{red}[待填]}")
        t = re.sub(r"⟪(图[^⟫]*?)⟫", r"【\\textcolor{gray}{占位图：\1}】", t)
        t = re.sub(r"⟪[^⟫]*⟫", "", t)
        t = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", t)
        for a, b in [("①", "(1)"), ("②", "(2)"), ("③", "(3)"), ("④", "(4)"), ("⑤", "(5)"), ("⑥", "(6)")]:
            t = t.replace(a, b)
        # 数学段($...$)内的 _ 保留，文本段转义
        parts = re.split(r"(\$[^$]*\$)", t)
        for k in range(0, len(parts), 2):
            parts[k] = parts[k].replace("_", "\\_").replace("&", "\\&").replace("#", "\\#").replace("%", "\\%")
        return "".join(parts)

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("<!--"):
            i += 1
            continue
        if not s:
            out.append("")  # 保留段落分隔
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and set(lines[i + 1].strip()) <= set("|-: ") and i + 2 < len(lines) and lines[i + 2].strip().startswith("|"):
            # markdown 表格（至少 表头+分隔+1 数据行）
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(cells)
                i += 1
            if len(rows) < 3:
                out.append(inline(s))
                i -= len(rows) - 1
                continue
            rows.pop(1)  # 分隔行
            ncol = max(len(r) for r in rows)
            out.append("\\begin{table}[H]\\centering\\footnotesize")
            out.append("\\begin{tabularx}{\\linewidth}{" + "X" * ncol + "}")
            out.append("\\toprule")
            for ri, r in enumerate(rows):
                r = r + [""] * (ncol - len(r))
                out.append(" & ".join(inline(c) for c in r) + " \\\\")
                if ri == 0:
                    out.append("\\midrule")
            out.append("\\bottomrule\\end{tabularx}\\end{table}")
            continue
        if s.startswith("#"):
            m = re.match(r"(#+)\s*(.*)", s)
            lv, title = len(m.group(1)), inline(m.group(2))
            title = re.sub(r"^\d+(\.\d+)*\s*", "", title)
            cmds = {1: "section", 2: "subsection", 3: "subsubsection"}
            if lv == 1 and not seen_h1[0]:
                seen_h1[0] = True  # 章名由外部处理，跳过首个一级标题（文件常以注释开头）
            else:
                out.append("\\" + cmds[min(lv, 3)] + "{" + title + "}")
            i += 1
            continue
        if s.startswith("$$"):
            # 展示公式（单行或多行）
            eq = s[2:]
            if eq.endswith("$$"):
                out.append("\\[" + inline(eq[:-2]) + "\\]")
                i += 1
                continue
            buf = [eq]
            i += 1
            while i < len(lines) and not lines[i].strip().endswith("$$"):
                buf.append(lines[i]); i += 1
            if i < len(lines):
                buf.append(lines[i].strip()[:-2]); i += 1
            body = "\n".join(inline(x) for x in buf)
            body = body.replace("\\\\", "\\")
            out.append("\\begin{align*}\n" + body + "\n\\end{align*}")
            continue
        if s.startswith("- ") or re.match(r"\d+\.\s", s):
            items = []
            while i < len(lines) and (lines[i].strip().startswith("- ") or re.match(r"\d+\.\s", lines[i].strip())):
                items.append(inline(re.sub(r"^(- |\d+\.\s)", "", lines[i].strip())))
                i += 1
            out.append("\\begin{itemize}" + "".join("\\item " + t for t in items) + "\\end{itemize}")
            continue
        out.append(inline(s))
        i += 1
    return "\n".join(out)


def chapter_files():
    fs = []
    for pref in ORDER:
        for f in sorted(os.listdir(S)):
            if f.startswith(pref) and f.endswith(".md"):
                fs.append(f)
                break
    return fs


def main():
    parts = []
    for f in chapter_files():
        md = open(S + "\\" + f, encoding="utf-8").read()
        m = None
        for ln in md.split("\n")[:6]:
            mm = re.match(r"#\s*(.*)", ln.strip())
            if mm and not ln.strip().startswith("<!--"):
                m = mm
                break
        title = m.group(1) if m else f[:-3]
        title = re.sub(r"^\d+(\.\d+)*\s*", "", title).replace("_初稿", "").replace("_", " ")
        body = md2tex(md)
        parts.append("\n".join([f"% ===== {f} =====",
                                "\\section{" + title.replace("_", " ").replace("初稿", "") + "}", body]))
    tex = open(P + r"\paper.tex", encoding="utf-8").read()
    tex = tex.replace("⟪SECTIONS-PLACEHOLDER⟫", "\n\n".join(parts))
    # 摘要
    abst = open(S + r"\00_摘要.md", encoding="utf-8").read()
    abst_body = md2tex(re.sub(r"^#.*?\n", "", abst))
    abst_body = re.sub(r"关键词.*$", "", abst_body, flags=re.S)
    kw = re.search(r"\*\*关键词\*\*：(.*)", abst).group(1)
    tex = tex.replace("⟪ABSTRACT-PLACEHOLDER⟫", abst_body.strip())
    tex = tex.replace("⟪KEYWORDS-PLACEHOLDER⟫", kw.strip())
    # 附录
    appendix = r"""
\section{附录A：软件与复现说明}
本文全部计算使用 Python 3.12（pandas 3.1、numpy 2.5、scipy 1.18、scikit-learn 1.9、igraph 1.0、leidenalg 0.12、matplotlib）。随机种子全局 42 并按实验号派生（种子=42+1000×实验号+子序号），一键复现命令：\texttt{bash run.sh}（依序执行三问管线与图表导出）。

\section{附录B：补充表}
B1 锚定分级全表（50 维：化合物/ρ/锚级/μ/σ）；B2 层0 逐维性能三法×论文基线；B3 Top-3 全清单与入选频率；B4 质量门逐风格 λ 与 NN 比；B5 迁移逐款对照与投影精修记录；B6 负强对清单；B7 分辨率与 τ 敏感性。（对应 results 目录交付文件，随附件提交）

\section{附录C：源程序}
见附件 zip（code/src 全部源码 + run.sh + requirements.txt）。
"""
    tex = tex.replace("⟪APPENDIX-PLACEHOLDER⟫", appendix)
    open(P + r"\paper_merged.tex", "w", encoding="utf-8").write(tex)
    print("merged → paper_merged.tex, chapters:", len(chapter_files()))
    r = subprocess.run(["xelatex", "-interaction=nonstopmode", "paper_merged.tex"],
                       cwd=P, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    log = open(P + r"\paper_merged.log", encoding="utf-8", errors="ignore").read() if os.path.exists(P + r"\paper_merged.log") else ""
    errs = [l for l in log.split("\n") if l.startswith("!")][:10]
    print("编译:", "OK" if os.path.exists(P + r"\paper_merged.pdf") else "FAIL", "| 错误:", errs if errs else "无")
    if os.path.exists(P + r"\paper_merged.pdf"):
        os.system(f'powershell -Command "(Get-Item \'{P}\\paper_merged.pdf\').Length"')


if __name__ == "__main__":
    main()
