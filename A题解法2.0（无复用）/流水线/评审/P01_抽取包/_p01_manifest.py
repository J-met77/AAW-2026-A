# -*- coding: utf-8 -*-
"""P01 manifest 生成：登记抽取包全部产出（含 sha256/字节数）与页码映射。"""
import os, io, json, hashlib, datetime

BASE = r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线"
OUT = os.path.join(BASE, r"评审\P01_抽取包")

def sha(p):
    h = hashlib.sha256()
    with io.open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""): h.update(b)
    return h.hexdigest()

deliverables = [
    ("paper.md", "论文抽取全文（219 物理页，带 [P.物理页|页脚] 双标记，头注不可信数据声明）"),
    ("formulas_index.json", "16 个编号公式索引（编号/页码/LaTeX 原文/源 tex）"),
    ("figures_index.json", "图表索引：正文 15 图+附录样卡 A1；正文表 1–10+附录表 A1–A10"),
    ("code_index.json", "代码索引 28 件（run.sh+requirements+src14+tests12；行数/字节/sha256_12/职责）"),
    ("results_files_index.json", "结果文件索引：results 根 29（Q1 5/Q2 10/Q3 11/公共 3）+figures_data 19+data_derived 6"),
    ("匿名化处理说明.md", "匿名结论/扫描证据/占位队号保留依据"),
    ("injection_log.md", "提示注入排查登记（66 件 0 命中）"),
    ("_page_map.json", "逐物理页→页脚页码→首行 映射（附检索用）"),
    ("_anon_scan.json", "匿名化扫描原始登记（含误报上下文）"),
    ("_injection_scan.json", "注入扫描原始登记"),
    ("dossier/_九看权重与索引总览.md", "九看权重总览+全员定位规则+纪律"),
    ("dossier/P02_摘要评委导读.md", "P02 摘要 15"),
    ("dossier/P03_分析评委导读.md", "P03 分析 10"),
    ("dossier/P04_数据评委导读.md", "P04 数据 15"),
    ("dossier/P05_模型评委导读.md", "P05 模型 25"),
    ("dossier/P06_求解评委导读.md", "P06 求解 15"),
    ("dossier/P07_评估评委导读.md", "P07 评估 12"),
    ("dossier/P08_创新评委导读.md", "P08 创新 8"),
    ("dossier/P09_写作评委导读.md", "P09 写作 5"),
    ("dossier/P10_附录评委导读.md", "P10 附录 5"),
]
files = []
for fn, desc in deliverables:
    p = os.path.join(OUT, fn)
    files.append({"file": fn, "bytes": os.path.getsize(p), "sha256_12": sha(p)[:12], "desc": desc})

manifest = {
  "stage": "P01 preprocess-anonymizer（评审流水线 S0）",
  "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
  "inputs": {
    "paper": "论文\\论文.pdf（219 物理页；LaTeX 源=论文\\paper\\）",
    "results": "results\\（根 29 件+figures_data 19 件）",
    "code": "code\\（run.sh+requirements.txt+src 14+tests 12=28 件）",
    "data_derived": "data_derived\\（考据六件+scripts+中间档）",
    "submission_plan": "沙箱根《解法2.0-全量规格-从零重跑.md》§九（提交包规划：A******.pdf+承诺书 pdf+附件 zip+检查单；承诺书=用户手动项）——流水线\\提交包\\ 现为空目录，待 Z0 装配"
  },
  "page_mapping": {
    "rule": "物理页 = 页脚页码 + 4",
    "phys_1": "封面（无页码：队号占位 MCB260XXXX+赛道 A+题目+摘要+关键词）",
    "phys_2_4": "目录（3 页，无页码）",
    "phys_5_32": "正文 §1–§9+参考文献（页脚 1–28，≤30 达标）",
    "phys_32_219": "附录 A1–A8（页脚 28–215；源码清单约页脚 41–214）"
  },
  "counts": {
    "formulas_numbered": 16,
    "figures_body": 15, "figures_appendix_sample_card": 1,
    "tables_body": 10, "tables_appendix": 10,
    "code_files": 28, "code_lines_total": 10116,
    "code_lines_src": 5544, "code_lines_tests": 4481, "code_lines_runsh": 81, "code_lines_requirements": 10,
    "results_root": 29, "results_by_group": {"Q1": 5, "Q2": 10, "Q3": 11, "公共": 3},
    "figures_data": 19, "data_derived_root": 6
  },
  "anonymization": {
    "verdict": "合规：未发现真实身份信息；唯一身份槽位=封面占位队号 MCB260XXXX（提交时用户替换）",
    "pdf_metadata": "author/title/subject/keywords 空；creator=LaTeX with hyperref；producer=xdvipdfmx",
    "map_for_chairman_only": "..\\00_admin\\anonymization_map\\P01_匿名映射表.json"
  },
  "injection_scan": {"files_scanned": 66, "patterns": 7, "hits": 0,
                     "note": "论文文本面已在 paper.md 头部标注不可信数据声明；二进制件（xlsx/pkl）不适用文本扫描并已登记"},
  "dossier": {"judges": ["P02 摘要 15", "P03 分析 10", "P04 数据 15", "P05 模型 25",
                          "P06 求解 15", "P07 评估 12", "P08 创新 8", "P09 写作 5", "P10 附录 5"],
              "framework_source": "logs\\L14_评委模拟.md 六维基准 + P00 下发九看拆分"},
  "red_flags_for_P00": [
    "流水线\\提交包\\ 为空目录：支撑材料 zip 未装配（规格 §九，Z0 阶段项，提交阻断）",
    "references.tex 残留 1 处[待补充]（L14 时为 5 处，L15 已补 4）",
    "封面队号仍为占位 MCB260XXXX：提交前必须替换+重编译+改名 A{队号}.pdf（规格 §九红线）"
  ],
  "outputs": files,
  "_admin_note": "本包不含任何真实身份信息；匿名映射表存放于 00_admin（仅主席终审后核查用，评委不可见）。"
}
with io.open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
    json.dump(manifest, f, ensure_ascii=False, indent=1)
print("manifest written:", len(files), "deliverables")
