# -*- coding: utf-8 -*-
"""q1_card_delivery · Q1 层③ 卡片式主交付（MOD-03；票据 T10/T12/T13）。

职责：读 附件\\3.xlsx 模板骨架 -> 251 sheet（beer_1..beer_250 + summary）逐格写卡
（52 维按 中间档\\3xlsx_52维映射.csv）-> summary 跨表公式镜像（barnyard 唯一修正
$AG$76->$AG$90）-> 写前自检 -> 保存 -> XML 缓存注入 -> 保存后缓存复核。

XML 缓存注入（T10 spike 核心，规格 §3.7 层③）：openpyxl 保存公式格不写缓存
（data_only 读回 None）；本模块在保存后的 xlsx zip 内改写 sheetN.xml，为公式格
补 <v> 缓存节点，使机读 data_only=True 可读、且缓存值=公式重算值（Excel 打开
重算恒等，缓存只是预演同一结果）。验收判据见 MOD-03 S-3（本模块只注入公式格，
静态格一律拒绝，防误改真值）。

路径常量优先取 common（契约 §2）；B1 并行未落位期间以本地等价回退（值与契约
一致，common 落位后自动切换，见 D7 报告偏离登记 B2-DEV-01）。
"""
from __future__ import annotations

import os
import tempfile
import zipfile
import xml.etree.ElementTree as ET

try:  # 契约路径（common 落位后启用）
    from common import ATT, DERIVED, PIPE, RESULTS
except ImportError:  # B2 与 B1 并行期回退：与契约 §2 常量逐值一致
    _SRC = os.path.dirname(os.path.abspath(__file__))
    _CODE = os.path.dirname(_SRC)
    PIPE = os.path.dirname(_CODE)
    DERIVED = os.path.join(PIPE, "data_derived")
    RESULTS = os.path.join(PIPE, "results")
    ATT = os.path.join(os.path.dirname(PIPE), "附件")

# ---- xlsx OOXML 命名空间 ----
NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
ET.register_namespace("", NS_MAIN)
ET.register_namespace("r", NS_R)

# ---- 写卡常量（MOD-03 §二；考据 §2.2/§五 逐字）----
MARKER = "x"  # 勾位字符（小写，规格 §3.7 层③）
SCALE_COLS = {  # 块 -> 刻度列（位序=分值 0..6；考据 §2.2 实测奇数列起止）
    "Aroma": ["C", "E", "G", "I", "K", "M", "O"],
    "Flavour": ["S", "U", "W", "Y", "AA", "AC", "AE"],
}
APPENDIX_NOTE = "附录维：纯化学锚定降置信"  # R15 固定串（行 45 批注与层② _note 同源）

# summary 50 列（模板表头变体归一：A_/F_ester_fruity→esters_fruity、4vg→X4vg；
# 考据 §三 实测表头序逐字，GLOSSARY #23 主表一律 4.csv 规范名）
SUMMARY_COLS = [
    "A_malt_all", "A_malt_grain", "A_malt_bread", "A_malt_cara", "A_malt_burn",
    "A_hops_all", "A_hops_citrus", "A_hops_tropical", "A_hops_noble", "A_hops_woody",
    "A_esters_all", "A_esters_ethac", "A_esters_isoaa", "A_esters_flower", "A_esters_fruity",
    "F_malt_all", "F_malt_grain", "F_malt_bread", "F_malt_cara", "F_malt_burn",
    "F_hops_all", "F_hops_citrus", "F_hops_tropical", "F_hops_noble", "F_hops_woody",
    "F_esters_all", "F_esters_ethac", "F_esters_isoaa", "F_esters_flower", "F_esters_fruity",
    "body", "bitternes", "co2", "aftertaste", "alcohol", "sweetness", "acidity", "dms",
    "metallic", "X4vg", "t2n", "diacetyl", "stale_hops", "orange", "coriander", "clove",
    "lactic", "acetic", "barnyard", "overall",
]
BARNYARD_FIX = ("AX", 90)  # 模板 barnyard 列错线 $AG$76 的唯一修正目标（规格 §3.7）
N_CARDS = 250
COMMENTS_REF = "S93"  # comments 列引用卡内评语合并区锚点格（考据 §三；AG94 杂散不引用）
TEMPLATE_NAME = "3.xlsx"
OUT_NAME = "问题1_感官评分表_卡片版.xlsx"
INTERNAL_NAME = "问题1_内部_三列组.csv"

import pandas as pd  # noqa: E402  (置于常量区后：CARD_MAP 装载依赖)

CARD_MAP = pd.read_csv(  # 52 维逐格映射（D5 落档考据件，写卡唯一依据）
    os.path.join(DERIVED, "中间档", "3xlsx_52维映射.csv"), encoding="utf-8-sig"
)
if len(CARD_MAP) != 52 or set(CARD_MAP["行类型"]) != {"强度", "子项"}:
    raise RuntimeError(
        "[q1_card_delivery] 3xlsx_52维映射.csv 结构漂移：期望 52 行（强度+子项），"
        f"实得 {len(CARD_MAP)} 行 {sorted(set(CARD_MAP['行类型']))}"
    )


def parent_projection() -> dict:
    """R14 父-子对应：子项行 -> 同族 "_all" 强度行（模板行邻接，考据 §2.4 固化）。

    规则：块内按行号序扫描，最近一个归一维度名以 "_all" 结尾的强度行为当前父维。
    """
    proj = {}
    for block in ("Aroma", "Flavour"):
        current = None
        sub = CARD_MAP[CARD_MAP["块"] == block].sort_values("行号")
        for _, row in sub.iterrows():
            name = row["归一维度名"]
            if row["行类型"] == "强度":
                if name.endswith("_all"):
                    current = name
            else:
                if current is None:
                    raise RuntimeError(f"[parent_projection] {name} 前无 _all 父维（映射漂移）")
                proj[name] = current
    return proj


def write_card(ws, beer_idx: int, grades: dict, appendix_grades: dict, proj: dict) -> dict:
    """写单卡（MOD-03 §二；副作用写 beer_n sheet），返回写前自检 state。

    - 强度行（28）：等级 1–6 -> 对应分数数字正上方刻度格（本行奇数列位序=分值）写
      MARKER；0 分整行留空（含 0 格不勾）；显示格 Q/AG 覆写静态整数=等级。
    - 子项行（24）：自身模型维等级>=1 -> C/S 格 MARKER（R14 出现标记）；显示格=
      出现时父维等级（R14 投影）、未出现留空（覆写为 None）。
    - 附录维 A/F_acetaldehyde（行 45）：同强度行规则 + 显示格批注 R15 固定串。
    - S3=beer_idx（Beer#）；Date/Name 不触碰；AG62/AG94 杂散格不触碰。
    """
    from openpyxl.comments import Comment

    state = {
        "sheet": ws.title,
        "beer_idx": beer_idx,
        "display": {},   # {ref: int|None} —— 52 显示格预期
        "marks": {},     # {ref: MARKER}   —— 预期勾位
        "comments": {},  # {ref: 批注文本} —— 附录维
    }
    ws["S3"] = beer_idx
    for _, row in CARD_MAP.iterrows():
        block, r, name, rtype, disp = (
            row["块"], int(row["行号"]), row["归一维度名"], row["行类型"], row["显示格列"]
        )
        letters = SCALE_COLS[block]
        scale_ref = [f"{col}{r}" for col in letters]
        disp_ref = f"{disp}{r}"
        if rtype == "强度":
            grade = appendix_grades[name] if name in appendix_grades else grades[name]
            if grade >= 1:
                ws[f"{letters[grade]}{r}"] = MARKER
                state["marks"][f"{letters[grade]}{r}"] = MARKER
            ws[disp_ref] = grade
            state["display"][disp_ref] = grade
            if name in appendix_grades:  # 附录维批注（R15）
                ws[disp_ref].comment = Comment(APPENDIX_NOTE, "q1_card_delivery")
                state["comments"][disp_ref] = APPENDIX_NOTE
        else:  # 子项行（R14）
            present = grades[name] >= 1
            if present:
                ws[f"{letters[0]}{r}"] = MARKER  # C/S 格（位序 0 列）
                state["marks"][f"{letters[0]}{r}"] = MARKER
                ws[disp_ref] = grades[proj[name]]  # 显示=父维等级
                state["display"][disp_ref] = grades[proj[name]]
            else:
                ws[disp_ref] = None  # 未出现留空（覆写模板公式）
                state["display"][disp_ref] = None
    state["ws"] = ws
    return state


def self_check_pre(state: dict) -> None:
    """写前自检（MOD-03 §二）：52 显示格+勾位+标记+批注逐格比对，任一失败抛错停机。

    覆盖三类坏件：勾位错（含 0 分行勾 0 格/勾错列/勾位字符非 "x"）、显示格错值、
    附录维漏批注；另核 Beer#。
    """
    ws = state["ws"]
    problems = []
    if ws["S3"].value != state["beer_idx"]:
        problems.append(f"S3={ws['S3'].value!r} ≠ Beer#={state['beer_idx']}")
    # 1) 勾位逐格：强度行 7 个刻度格只允许预期勾（0 分全空/错列/多勾/字符错全拦截）；
    #    子项行只核 C/S 勾位格（E/U 等列承载标签原文，属版面非勾位区——考据 §2.4）
    for _, row in CARD_MAP.iterrows():
        block, r, rtype = row["块"], int(row["行号"]), row["行类型"]
        cols = [SCALE_COLS[block][0]] if rtype == "子项" else SCALE_COLS[block]
        for col in cols:
            ref = f"{col}{r}"
            got = ws[ref].value
            want = state["marks"].get(ref)
            if want is None:
                if got is not None:
                    problems.append(f"多余勾/杂值 {ref}={got!r}")
            elif got != MARKER:
                problems.append(f"勾位缺失或字符错 {ref}={got!r}（应为 {MARKER!r}）")
    # 2) 显示格逐格（覆写静态整数：强度=等级、子项=父维投影或留空）
    for ref, want in state["display"].items():
        got = ws[ref].value
        if got != want:
            problems.append(f"显示格 {ref}={got!r} ≠ {want!r}")
    # 3) 附录维批注（R15 固定串）
    for ref, text in state["comments"].items():
        c = ws[ref].comment
        if c is None or c.text.strip() != text:
            problems.append(f"附录维批注缺失/错文 {ref}")
    if problems:
        raise RuntimeError(
            f"[self_check_pre] sheet {state['sheet']!r} 写前自检失败（"
            f"{len(problems)} 项）：\n  " + "\n  ".join(problems[:10])
        )


def _sheet_xml_map(zf: zipfile.ZipFile) -> dict:
    """sheet 名 -> zip 内 sheetN.xml 路径（workbook.xml r:id -> workbook.xml.rels 两跳）。"""
    wbx = ET.fromstring(zf.read("xl/workbook.xml"))
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    rid2target = {rel.get("Id"): rel.get("Target") for rel in rels}
    out = {}
    for sh in wbx.find(f"{{{NS_MAIN}}}sheets"):
        rid = sh.get(f"{{{NS_R}}}id")
        tgt = rid2target[rid]
        tgt = tgt.lstrip("/") if tgt.startswith("/") else "xl/" + tgt
        out[sh.get("name")] = tgt
    return out


def _format_cache(value) -> tuple:
    """缓存值 -> (<v> 文本, c 元素 t 属性)；数值默认无 t，字符串用 t="str"。"""
    if isinstance(value, bool):
        return ("1" if value else "0"), "b"
    if isinstance(value, (int, float)):
        return str(value), None
    return str(value), "str"


def inject_xml_cache(xlsx_path: str, expected: dict) -> None:
    """保存后 XML 缓存值注入（MOD-03 §二）。

    expected: {sheet_name: {cell_ref: value}}，value 为公式重算应显数值。
    仅注入含 <f> 的公式格；目标缺失/非公式格/空值即抛 RuntimeError（停机，
    MOD-03 §七），防止把缓存写成与公式无关的静态值。
    """
    if not expected:
        return
    replaced: dict[str, bytes] = {}
    with zipfile.ZipFile(xlsx_path) as zf:
        sheet_map = _sheet_xml_map(zf)
        replaced = _build_replacements(zf, sheet_map, expected)
    # Windows：源 zip 必须先关闭才能 os.replace（读句柄未关时替换被拒）
    _rewrite_zip(xlsx_path, replaced)


def _build_replacements(
    zf: zipfile.ZipFile, sheet_map: dict, expected: dict
) -> dict[str, bytes]:
    """逐 sheet 解析 XML、为公式格补 <v>；返回 {archive_path: 新 XML 字节}。"""
    replaced: dict[str, bytes] = {}
    for sheet_name, cells in expected.items():
        if sheet_name not in sheet_map:
            raise RuntimeError(f"[inject_xml_cache] sheet 不存在: {sheet_name!r}")
        arc = sheet_map[sheet_name]
        root = ET.fromstring(zf.read(arc))
        want = {ref.upper(): val for ref, val in cells.items()}
        hit: set[str] = set()
        for c in root.iter(f"{{{NS_MAIN}}}c"):
            ref = c.get("r")
            if ref is None or ref.upper() not in want:
                continue
            f_el = c.find(f"{{{NS_MAIN}}}f")
            if f_el is None:
                raise RuntimeError(
                    f"[inject_xml_cache] {sheet_name}!{ref} 非公式格，拒绝注入静态值"
                )
            for old in c.findall(f"{{{NS_MAIN}}}v"):
                c.remove(old)  # 重复注入幂等：覆盖旧缓存
            text, t_attr = _format_cache(want[ref.upper()])
            if t_attr:
                c.set("t", t_attr)
            else:
                c.attrib.pop("t", None)
            v_el = ET.SubElement(c, f"{{{NS_MAIN}}}v")
            v_el.text = text
            hit.add(ref.upper())
        missed = sorted(set(want) - hit)
        if missed:
            raise RuntimeError(
                f"[inject_xml_cache] {sheet_name} 公式格缺失: {missed[:5]}…"
                f"（共 {len(missed)} 格）——工作簿与 expected 漂移"
            )
        replaced[arc] = ET.tostring(root, xml_declaration=True, encoding="UTF-8")
    return replaced


def _rewrite_zip(xlsx_path: str, replaced: dict) -> None:
    """以替换条目重写 zip（zipfile 不支持在位改写；保留其余条目原样）。"""
    fd, tmp_name = tempfile.mkstemp(suffix=".xlsx", dir=os.path.dirname(xlsx_path))
    os.close(fd)
    try:
        with zipfile.ZipFile(xlsx_path) as zf, zipfile.ZipFile(
            tmp_name, "w", zipfile.ZIP_DEFLATED
        ) as out:
            for info in zf.infolist():
                data = replaced.get(info.filename) or zf.read(info.filename)
                out.writestr(info, data)
        os.replace(tmp_name, xlsx_path)  # 源读句柄已关，Windows 方可替换
    finally:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)


def verify_cache_post(xlsx_path: str, expected: dict) -> None:
    """保存后缓存复核（MOD-03 §二）：data_only=True 读回逐格=expected，任一不符抛错。"""
    from openpyxl import load_workbook  # 延迟导入：模块加载不依赖 openpyxl 读盘

    wb = load_workbook(xlsx_path, data_only=True)
    problems = []
    for sheet_name, cells in expected.items():
        if sheet_name not in wb.sheetnames:
            problems.append(f"缺 sheet {sheet_name!r}")
            continue
        ws = wb[sheet_name]
        for ref, want in cells.items():
            got = ws[ref.upper()].value
            if got != want:
                problems.append(f"{sheet_name}!{ref.upper()}: 读回 {got!r} ≠ 期望 {want!r}")
    if problems:
        raise RuntimeError(
            "[verify_cache_post] 缓存复核失败（" + str(len(problems)) + " 格）：\n  "
            + "\n  ".join(problems[:10])
        )


def check_template_alignment(ws, card_map=None) -> None:
    """模板对齐检查（MOD-03 §七）：52 维映射与 3.xlsx 实测行结构漂移即停机。

    逐行核对：标签原文位置（强度=块首列 r-1 套头行、子项=第二列 r 本行——考据 §2.4）
    与显示格列的 ISBLANK 公式族在位。run() 写卡前调用；参数化 card_map 供漂移演练。
    """
    cm = CARD_MAP if card_map is None else card_map
    for _, row in cm.iterrows():
        blk, r, rtype = row["块"], int(row["行号"]), row["行类型"]
        if rtype == "强度":
            lab = f"{'B' if blk == 'Aroma' else 'R'}{r - 1}"
        else:
            lab = f"{'E' if blk == 'Aroma' else 'U'}{r}"
        got = ws[lab].value
        if got != row["标签原文"]:
            raise RuntimeError(
                f"[check_template_alignment] {row['归一维度名']} 标签漂移：{lab}={got!r}"
                f" ≠ 映射档 {row['标签原文']!r}（§七 模板漂移停机）"
            )
        f = ws[f"{row['显示格列']}{r}"].value
        if not (isinstance(f, str) and f.startswith("=IF(")):
            raise RuntimeError(
                f"[check_template_alignment] {row['归一维度名']} 显示格 "
                f"{row['显示格列']}{r} 非公式格：{f!r}（§七 模板漂移停机）"
            )


def build_summary(wb) -> None:
    """summary 跨表公式镜像（MOD-03 §二）：表头+数据行 2..n+1 逐格 =beer_n!$列$行。

    逐维目标= CARD_MAP 显示格（列,行）；barnyard 由映射天然指向 $AG$90（对模板
    错线 $AG$76 的唯一修正，以 BARNYARD_FIX 守卫防映射档漂移）；comments 列
    =beer_n!$S$93（AG94 杂散公式不引用）。多余残行（mini 裁剪模板 13 行）删除。
    """
    from openpyxl.utils import get_column_letter

    n_cards = sum(1 for s in wb.sheetnames if s.startswith("beer_"))
    if n_cards == 0 or "summary" not in wb.sheetnames:
        raise RuntimeError(f"[build_summary] 工作簿无 beer_* 卡或 summary：{wb.sheetnames[:5]}…")
    disp_target = {}
    for _, row in CARD_MAP.iterrows():
        if row["归一维度名"] in SUMMARY_COLS:
            disp_target[row["归一维度名"]] = (row["显示格列"], int(row["行号"]))
    if len(disp_target) != 50:
        raise RuntimeError("[build_summary] CARD_MAP 与 SUMMARY_COLS 未闭合（≠50 维）")
    # barnyard 唯一修正守卫：列位 AX、目标行 90（映射档漂移即停机）
    bx = get_column_letter(2 + SUMMARY_COLS.index("barnyard"))
    if (bx, disp_target["barnyard"][1]) != BARNYARD_FIX:
        raise RuntimeError(
            f"[build_summary] barnyard 修正守卫失败：({bx}, {disp_target['barnyard'][1]})"
            f" ≠ {BARNYARD_FIX}（§七）"
        )
    sm = wb["summary"]
    sm["A1"] = "Beer"
    for j, name in enumerate(SUMMARY_COLS, start=2):
        sm.cell(row=1, column=j).value = name
    comments_col = 2 + len(SUMMARY_COLS)
    sm.cell(row=1, column=comments_col).value = "comments"
    for n in range(1, n_cards + 1):
        r = n + 1
        sm.cell(row=r, column=1).value = n
        for j, dim in enumerate(SUMMARY_COLS, start=2):
            col_letter, trow = disp_target[dim]
            sm.cell(row=r, column=j).value = f"=beer_{n}!${col_letter}${trow}"
        sm.cell(row=r, column=comments_col).value = f"=beer_{n}!${COMMENTS_REF[:1]}${COMMENTS_REF[1:]}"
    if sm.max_row > 1 + n_cards:  # 模板残行清理（如 mini 3 卡裁 13 行模板）
        sm.delete_rows(2 + n_cards, sm.max_row - (1 + n_cards))


def _ensure_cards(wb, n_cards: int) -> None:
    """模板 12 卡适配 n_cards：多余删除、缺失自 beer_1 复制（调用时 beer_1 未写值）。"""
    for k in range(1, 13):
        name = f"beer_{k}"
        if name in wb.sheetnames and k > n_cards:
            del wb[name]
    for k in range(2, n_cards + 1):
        name = f"beer_{k}"
        if name not in wb.sheetnames:
            cp = wb.copy_worksheet(wb["beer_1"])
            cp.title = name


def _reorder_sheets(wb, n_cards: int) -> None:
    """sheet 序=beer_1..beer_n + summary（copy_worksheet 追加在 summary 之后，需归位）。"""
    want = [f"beer_{k}" for k in range(1, n_cards + 1)] + ["summary"]
    wb._sheets = [wb[nm] for nm in want if nm in wb.sheetnames]  # noqa: SLF001 3.1.5 无公有重排序 API


def run(internal_csv: str | None = None, template_path: str | None = None,
        out_path: str | None = None, n_cards: int | None = None) -> None:
    """全流程（MOD-03 §二）：模板骨架->逐卡写+写前自检->summary->保存->缓存注入->复核。

    缺省真实路径：内部件/模板/出件走 results 与 附件（250 卡）；参数化供 fixture
    迷你跑（T13 S-3）。进度每 50 卡一报；三层任一失败即抛错停机（§七）。
    """
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    from q1_delivery import deliver_machine  # 同包内部件校验复用（单一 schema 真源）

    n = n_cards or N_CARDS
    src = internal_csv or os.path.join(RESULTS, INTERNAL_NAME)
    tpl = template_path or os.path.join(ATT, TEMPLATE_NAME)
    out = out_path or os.path.join(RESULTS, OUT_NAME)
    if not os.path.exists(src):
        raise RuntimeError(f"[q1_card_delivery] 内部件缺失：{src}（先跑 q1_pipeline）")
    if not os.path.exists(tpl):
        raise RuntimeError(f"[q1_card_delivery] 模板缺失：{tpl}（§七）")
    internal = pd.read_csv(src, encoding="utf-8-sig")
    if len(internal) != n:
        raise RuntimeError(f"[q1_card_delivery] 内部件行数 {len(internal)}≠{n}（§七）")
    machine = deliver_machine(internal)  # 211 列 schema+值域校验（层①同源）
    dims = list(machine.columns[1:])
    appendix = {d: internal[f"{d}_等级"].astype("int64").tolist()
                for d in ("A_acetaldehyde", "F_acetaldehyde")}
    wb = load_workbook(tpl)
    if "beer_1" not in wb.sheetnames or "summary" not in wb.sheetnames:
        raise RuntimeError(f"[q1_card_delivery] 模板缺 beer_1/summary：{tpl}")
    check_template_alignment(wb["beer_1"])  # 映射档与模板漂移 -> 停机（§七）
    _ensure_cards(wb, n)
    proj = parent_projection()
    disp_target = {row["归一维度名"]: (row["显示格列"], int(row["行号"]))
                   for _, row in CARD_MAP.iterrows() if row["归一维度名"] in SUMMARY_COLS}
    expected = {}
    for i in range(n):
        card_n = i + 1
        grades = {d: int(machine.iloc[i, 1 + j]) for j, d in enumerate(dims)}
        app = {d: appendix[d][i] for d in appendix}
        state = write_card(wb[f"beer_{card_n}"], card_n, grades, app, proj)
        self_check_pre(state)
        for j, dim in enumerate(SUMMARY_COLS, start=2):  # summary 期望缓存（Excel 空格->0）
            v = state["display"][f"{disp_target[dim][0]}{disp_target[dim][1]}"]
            expected[f"{get_column_letter(j)}{card_n + 1}"] = 0 if v is None else v
        if card_n % 50 == 0 or card_n == n:
            print(f"[q1_card_delivery] 写卡进度 {card_n}/{n}")
    build_summary(wb)
    _reorder_sheets(wb, n)
    wb.save(out)
    inject_xml_cache(out, {"summary": expected})  # 保存后 XML 缓存注入（T10 助手）
    verify_cache_post(out, {"summary": expected})  # 保存后缓存复核（§七）
    size_mb = os.path.getsize(out) / 1e6
    print(f"[q1_card_delivery] 卡片版落盘 {out}（{size_mb:.2f} MB，量级披露非停机项）")


if __name__ == "__main__":
    run()
