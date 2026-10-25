# -*- coding: utf-8 -*-
"""
_l15_gen_appendix.py —— L15 一次性附录注入脚本（2026-10-25）
1) 自 results 落盘件生成 6 个 tabular/longtable tex 至 tabs\（数据由脚本自 results 生成，勿手改）；
2) 自 code\ 复制全部源程序 ASCII 路径副本至 src_listing\（字节等价复制，勿改内容）。
纪律：只做格式化转写（小数位保留、LaTeX 转义、希腊字母转数学模式），不改任何数据值/文字。
"""
import csv
import shutil
from pathlib import Path

ROOT = Path(r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线")
RESULTS = ROOT / "results"
PAPER = ROOT / "论文" / "paper"
TABS = PAPER / "tabs"
LST = PAPER / "src_listing"
TABS.mkdir(exist_ok=True)
LST.mkdir(exist_ok=True)
(LST / "tests").mkdir(exist_ok=True)

STAMP = "% 本文件由 _l15_gen_appendix.py 一次性生成（2026-10-25）——数据由脚本自 results 落盘件生成，勿手改。\n"

# ---------- 转义与符号映射（只改排版写法，不改文字/数值） ----------
SYM = {
    "β1": r"$\beta_1$", "β": r"$\beta$", "ζ": r"$\zeta$", "ρ": r"$\rho$",
    "σ": r"$\sigma$", "Σ": r"$\Sigma$", "λ": r"$\lambda$", "γ": r"$\gamma$",
    "μ": r"$\mu$", "ŝ": r"$\hat{s}$", "≈": r"$\approx$", "≥": r"$\ge$",
    "≤": r"$\le$", "→": r"$\to$", "×": r"$\times$", "±": r"$\pm$", "−": r"$-$",
}

def esc(s: str) -> str:
    s = s.replace("\\", r"\textbackslash{}")
    for ch, rep in [("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"),
                    ("_", r"\_"), ("{", r"\{"), ("}", r"\}"),
                    ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}")]:
        s = s.replace(ch, rep)
    for k, v in SYM.items():
        s = s.replace(k, v)
    return s

def num(v: str, nd: int) -> str:
    """数值格式化：保留 nd 位小数并去尾零（源件浮点全精度，位数见各表注）。"""
    if v is None or v == "":
        return "---"
    s = f"{float(v):.{nd}f}".rstrip("0")
    return s + "0" if s.endswith(".") else s

def read_csv(p: Path):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))

def tex_tt(s: str) -> str:
    return r"\texttt{" + esc(s) + "}"

def note_tex(text: str) -> str:
    return ("\\par\n\\begin{minipage}{\\linewidth}\\raggedright\\scriptsize 注："
            + text + "\\end{minipage}\n")

def plain_tabular(header, colspec, rows, note) -> str:
    out = [STAMP, colspec[0]]
    out.append("\\begin{tabular}{" + colspec[1] + "}\n\\toprule\n")
    out.append(" & ".join(header) + " \\\\\n\\midrule\n")
    out.extend(" & ".join(r) + " \\\\\n" for r in rows)
    out.append("\\bottomrule\n\\end{tabular}\n")
    if colspec[0].find("\\resizebox") >= 0:
        out.append("}%\n")  # 关闭 resizebox 花括号
    out.append(note_tex(note))
    out.append("}%\n")  # 关闭字号组
    return "".join(out)

def long_tabular(caption, label, header, colspec, rows, note) -> str:
    n = len(header)
    out = [STAMP, colspec[0]]
    out.append("\\begin{longtable}{" + colspec[1] + "}\n")
    # \caption 置于 longtable 首行（编号随源序正确推进；分页装箱的 infinite-glue 告警为
    # 已知无害提示，见 L15 报告"遗留格式项"）。
    out.append("\\caption{" + caption + "}\\label{" + label + "}\\\\\n\\toprule\n")
    out.append(" & ".join(header) + " \\\\\n\\midrule\n\\endfirsthead\n")
    out.append("\\multicolumn{%d}{l}{\\footnotesize 表~\\ref{%s}（续）}\\\\\n\\toprule\n" % (n, label))
    out.append(" & ".join(header) + " \\\\\n\\midrule\n\\endhead\n")
    out.append("\\bottomrule\n\\endlastfoot\n")
    out.extend(" & ".join(r) + " \\\\\n" for r in rows)
    out.append("\\end{longtable}\n")
    out.append("}%\n")  # 关闭字号组（组内只含表体，注释段放组外）
    out.append("\\medskip\n{\\scriptsize\\raggedright\\noindent 注：" + note + "}\\par\\medskip\n")
    return "".join(out)

# ---------- 附表 A4：Q2 Top-3 清单（50 行） ----------
rows = read_csv(RESULTS / "问题2_Top3清单.csv")
hdr = [esc(c) for c in rows[0]]
body = []
for r in rows[1:]:
    body.append([tex_tt(r[0]), esc(r[1]), esc(r[2]), esc(r[3]),
                 num(r[4], 3), num(r[5], 3), num(r[6], 3)])
spec = ("{\\scriptsize\\setlength{\\tabcolsep}{2pt}\\resizebox{\\linewidth}{!}{%\n", "@{}llllrrr@{}")
note = ("频率为三法 bootstrap（$B{=}500$）Top-3 入选频率，保留 3 位小数（源件为浮点全精度）。"
        "数据由脚本自 results\\textbackslash 问题2\\_Top3清单.csv 生成。")
(TABS / "tabA4_q2_top3.tex").write_text(
    plain_tabular(hdr, spec, body, note), encoding="utf-8")

# ---------- 附表 A5：Q2 Top-3 回簇展开（150 行，longtable） ----------
rows = read_csv(RESULTS / "问题2_Top3回簇展开.csv")
hdr = [esc(c) for c in rows[0]]
body = [[tex_tt(r[0]), r[1], esc(r[2]), esc(r[3]), num(r[4], 4)] for r in rows[1:]]
spec = ("{\\scriptsize\\setlength{\\tabcolsep}{3pt}\n", "@{}lrllr@{}")
note = ("abs\\_rho 为簇内机制成员与目标感官维度的 $|\\mathrm{Spearman}\\ \\rho|$，保留 4 位小数。"
        "数据由脚本自 results\\textbackslash 问题2\\_Top3回簇展开.csv 生成。")
(TABS / "tabA5_q2_expand.tex").write_text(
    long_tabular("问题二 Top-3 回簇展开明细（150 行）", "tab:A5", hdr, spec, body, note),
    encoding="utf-8")

# ---------- 附表 A6：Q2 论证层（150 行，longtable） ----------
rows = read_csv(RESULTS / "问题2_论证层_维度Top3与origin.csv")
hdr = [esc(c) for c in rows[0]]
body = [[tex_tt(r[0]), r[1], esc(r[2]), esc(r[3]), esc(r[4]),
         (num(r[5], 4) if r[5] not in ("", "—", "---") else "---")] for r in rows[1:]]
spec = ("{\\scriptsize\\setlength{\\tabcolsep}{3pt}\n", "@{}lrlllr@{}")
note = ("origin\\_main 为来源归类；``---''为源件空值（6.csv 参照列无可算值）；数值保留 4 位小数。"
        "数据由脚本自 results\\textbackslash 问题2\\_论证层\\_维度Top3与origin.csv 生成。")
(TABS / "tabA6_q2_argument.tex").write_text(
    long_tabular("问题二论证层：维度 Top-3 与 origin/阈值档/6.csv 参照（150 行）",
                 "tab:A6", hdr, spec, body, note), encoding="utf-8")

# ---------- 附表 A7：双轨对照 50 维全表（50 行 CJK 行高超单页浮载，自含 longtable） ----------
rows = read_csv(RESULTS / "figures_data" / "D3_双轨对照.csv")
hdr = [esc(c) for c in rows[0]]
body = [[tex_tt(r[0]), esc(r[1]), num(r[2], 4)] for r in rows[1:]]
spec = ("{\\scriptsize\\setlength{\\tabcolsep}{4pt}\n", "@{}llr@{}")
note = ("spearman\\_直通vs重建 为直通 $z$ 轨与化学重建轨评分的逐维 Spearman，保留 4 位小数"
        "（正文所引全 50 维中位 0.5185 与分锚型中位可在此复核）。"
        "数据由脚本自 results\\textbackslash figures\\_data\\textbackslash D3\\_双轨对照.csv 生成。")
(TABS / "tabA7_dual_track.tex").write_text(
    long_tabular("双轨对照 50 维全表（分锚型）", "tab:A7", hdr, spec, body, note),
    encoding="utf-8")

# ---------- 附表 A8：OAV_ref 敏感性明细（7 维+汇总行） ----------
rows = read_csv(RESULTS / "figures_data" / "D1_OAVref敏感性.csv")
hdr = [esc(c) for c in rows[0]]
body = []
for r in rows[1:]:
    if r[0].startswith("__"):
        body.append(["\\midrule " + esc(r[0]), num(r[1], 4), num(r[2], 4)])
    else:
        body.append([tex_tt(r[0]), num(r[1], 4), num(r[2], 4)])
spec = ("{\\footnotesize\\setlength{\\tabcolsep}{5pt}\n", "@{}lcc@{}")
note = ("$\\mathrm{OAV}_{\\mathrm{ref}}$ 取 10 与 100 两档实跑对照；``---''为常数维不可算（源件空值）；"
        "数值保留 4 位小数（正文第 8.1 节灵敏度总表之明细）。"
        "数据由脚本自 results\\textbackslash figures\\_data\\textbackslash D1\\_OAVref敏感性.csv 生成。")
(TABS / "tabA8_oavref.tex").write_text(
    plain_tabular(hdr, spec, body, note), encoding="utf-8")

# ---------- 附表：锚定分级 50 维全表（新增，L12 悬空修复落点） ----------
rows = read_csv(RESULTS / "figures_data" / "F4_锚定分级表.csv")
hdr = [esc(c) for c in rows[0]]
degen = {"orange", "clove", "dms", "coriander", "A_hops_citrus"}
body = []
for r in rows[1:]:
    dim = tex_tt(r[0]) + ("$^{\\ast}$" if r[0] in degen else "")
    body.append([dim, esc(r[1]), esc(r[2]), num(r[3], 4), esc(r[4]), esc(r[5]), esc(r[6])])
spec = ("{\\scriptsize\\setlength{\\tabcolsep}{3pt}\\renewcommand{\\arraystretch}{1.08}\n",
        "@{}p{2.3cm}p{2.75cm}p{2.0cm}rp{1.15cm}p{3.5cm}p{1.2cm}@{}")
note = ("$^{\\ast}$ 为退化维（\\texttt{orange}/\\texttt{clove}/\\texttt{dms} 常数维、"
        "\\texttt{coriander}/\\texttt{A\\_hops\\_citrus} 饱和维，形态与成因见正文表~\\ref{tab:q1-degen}）；"
        "$\\rho$ 保留 4 位小数。数据由脚本自 "
        "results\\textbackslash figures\\_data\\textbackslash F4\\_锚定分级表.csv 生成。")
(TABS / "tabAtier_anchor_full.tex").write_text(
    long_tabular("锚定分级 50 维全表", "tab:Atier", hdr, spec, body, note),
    encoding="utf-8")

# ---------- 源程序 ASCII 路径副本（字节等价复制） ----------
COPIED = []
for rel in ["run.sh", "requirements.txt"] + \
           [f"src/{p.name}" for p in sorted((ROOT / "code" / "src").glob("*.py"))] + \
           [f"tests/{p.name}" for p in sorted((ROOT / "code" / "tests").glob("*.py"))]:
    src = ROOT / "code" / rel
    # src/*.py 平铺入 src_listing\；tests\*.py 入 src_listing\tests\（与 appendix \lstinputlisting 路径一致）
    dst = LST / (Path(rel).name if rel.startswith("src/") else rel)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    COPIED.append(rel)
    assert src.read_bytes() == dst.read_bytes(), rel

print("tabs :", sorted(p.name for p in TABS.glob("*.tex")))
print("copy :", len(COPIED), "files")
for t in sorted(TABS.glob("*.tex")):
    n = t.read_text(encoding="utf-8").count("\\\\\n")
    print(f"  {t.name}: rows={n}")
