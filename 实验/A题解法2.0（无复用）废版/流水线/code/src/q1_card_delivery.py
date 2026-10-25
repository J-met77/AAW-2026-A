# -*- coding: utf-8 -*-
"""问题 1 卡片式主交付（规格 §3.7，增补裁定 A1 + 填表规范）。

251 sheet = beer_1..250 + summary：
- 52 维→分数格映射自模板（3.xlsx）实测固化并逐行标签复核；
- 强度行（28 维）=0–6 勾选刻度：1–6 分在分数数字正上方格打 x（左 C..O /
  右 S..AE 奇数列），0 分整行留空；
- 子项行（24 维）=出现标记：C/S 格 x=出现、空=不出现；
- 显示格 Q/AG 覆写静态整数（强度=等级、子项=协议投影）；
- summary 严格按模板=跨表公式镜像（=beer_n!$Q$xx / $AG$xx 适配 250 行）+
  保存后 XML 缓存值注入（openpyxl 写公式格形态 <f>..</f><v></v>，正则整格
  重写注入 <v>数值</v>；注入数=公式数断言）；
- 唯一对模板的修正：summary barnyard 公式错线（模板指向 $AG$76，按卡片标签
  应为 $AG$90）；comments 列=模板同款 =beer_n!$S$93；
- A/F_acetaldehyde 格带批注；Date/Name 留空；Beer#=n。
"""
from __future__ import annotations

import re
import shutil
import zipfile
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.comments import Comment

import common

TEMPLATE_XLSX = common.ATT / "3.xlsx"
OUT_XLSX = common.RESULTS / "问题1_感官评分表_卡片版.xlsx"
INTERNAL_CSV = common.RESULTS / "问题1_内部_三列组.csv"

APPENDIX_NOTE = "附录维：纯化学锚定降置信"

# ---------------------------------------------------------------------------
# 52 维→分数格映射（模板实测固化；kind: intensity=强度行 / subitem=子项行）
# ---------------------------------------------------------------------------
_INTENSITY = {
    # 左块（Aroma）
    "A_malt_all": ("Q", 7), "A_hops_all": ("Q", 20), "A_esters_all": ("Q", 33),
    "A_acetaldehyde": ("Q", 45),
    "body": ("Q", 50), "bitternes": ("Q", 54), "co2": ("Q", 58),
    "aftertaste": ("Q", 62),
    "dms": ("Q", 68), "metallic": ("Q", 72), "X4vg": ("Q", 76),
    "orange": ("Q", 82), "coriander": ("Q", 86), "clove": ("Q", 90),
    "overall": ("Q", 94),
    # 右块（Flavour；AG62 杂散 / AG94 Comments 非维度）
    "F_malt_all": ("AG", 7), "F_hops_all": ("AG", 20), "F_esters_all": ("AG", 33),
    "F_acetaldehyde": ("AG", 45),
    "alcohol": ("AG", 50), "sweetness": ("AG", 54), "acidity": ("AG", 58),
    "t2n": ("AG", 68), "diacetyl": ("AG", 72), "stale_hops": ("AG", 76),
    "lactic": ("AG", 82), "acetic": ("AG", 86), "barnyard": ("AG", 90),
}

_SUBITEM = {
    "A_malt_grain": ("Q", 10, "A_malt_all"), "A_malt_bread": ("Q", 12, "A_malt_all"),
    "A_malt_cara": ("Q", 14, "A_malt_all"), "A_malt_burn": ("Q", 16, "A_malt_all"),
    "A_hops_citrus": ("Q", 23, "A_hops_all"), "A_hops_tropical": ("Q", 25, "A_hops_all"),
    "A_hops_noble": ("Q", 27, "A_hops_all"), "A_hops_woody": ("Q", 29, "A_hops_all"),
    "A_esters_ethac": ("Q", 36, "A_esters_all"), "A_esters_isoaa": ("Q", 38, "A_esters_all"),
    "A_esters_flower": ("Q", 40, "A_esters_all"), "A_esters_fruity": ("Q", 42, "A_esters_all"),
    "F_malt_grain": ("AG", 10, "F_malt_all"), "F_malt_bread": ("AG", 12, "F_malt_all"),
    "F_malt_cara": ("AG", 14, "F_malt_all"), "F_malt_burn": ("AG", 16, "F_malt_all"),
    "F_hops_citrus": ("AG", 23, "F_hops_all"), "F_hops_tropical": ("AG", 25, "F_hops_all"),
    "F_hops_noble": ("AG", 27, "F_hops_all"), "F_hops_woody": ("AG", 29, "F_hops_all"),
    "F_esters_ethac": ("AG", 36, "F_esters_all"), "F_esters_isoaa": ("AG", 38, "F_esters_all"),
    "F_esters_flower": ("AG", 40, "F_esters_all"), "F_esters_fruity": ("AG", 42, "F_esters_all"),
}

# 逐行标签复核（标签格 → 期望子串，全部来自模板实测）
_LABEL_CHECKS = [
    ("B6", "Malt"), ("B19", "Hops"), ("B32", "Esters"),
    ("B44", "Acetaldehyde"), ("B49", "Body"), ("B53", "Bitterness"),
    ("B57", "Carbonation"), ("B61", "Aftertaste"), ("B67", "DMS"),
    ("B71", "Metallic"), ("B75", "4VG"), ("B81", "Orange"),
    ("B85", "Coriander"), ("B89", "Clove"), ("B93", "Overall"),
    ("R6", "Malt"), ("R19", "Hops"), ("R32", "Esters"),
    ("R44", "Acetaldehyde"), ("R49", "Alcohol"), ("R53", "Sweetness"),
    ("R57", "Acidity"), ("R67", "Trans-2-nonenal"), ("R71", "Diacetyl"),
    ("R75", "Stale hops"), ("R81", "Lactic"), ("R85", "Acetic"),
    ("R89", "Barnyard"), ("R93", "Comments"),
    ("E10", "Cereals"), ("E12", "Bread crust"), ("E14", "Caramel"),
    ("E16", "Smoked"), ("E23", "Citrus"), ("E25", "Tropical fruit"),
    ("E27", "Noble hops"), ("E29", "Pine"), ("E36", "Ethyl acetate"),
    ("E38", "Banana"), ("E40", "Flowers"), ("E42", "Sweet, fruity"),
    ("U10", "Cereals"), ("U12", "Bread crust"), ("U14", "Caramel"),
    ("U16", "Smoked"), ("U23", "Citrus"), ("U25", "Tropical fruit"),
    ("U27", "Noble hops"), ("U29", "Pine"), ("U36", "Ethyl acetate"),
    ("U38", "Banana"), ("U40", "Flowers"), ("U42", "Sweet, fruity"),
]

# summary 50 维顺序（模板 header 实测，经 SUMMARY_VS_4CSV_VARIANTS 归一）+
# comments；B..AY = 50 维、AZ = comments
SUMMARY_DIM_ORDER = [
    "A_malt_all", "A_malt_grain", "A_malt_bread", "A_malt_cara", "A_malt_burn",
    "A_hops_all", "A_hops_citrus", "A_hops_tropical", "A_hops_noble", "A_hops_woody",
    "A_esters_all", "A_esters_ethac", "A_esters_isoaa", "A_esters_flower",
    "A_esters_fruity",
    "F_malt_all", "F_malt_grain", "F_malt_bread", "F_malt_cara", "F_malt_burn",
    "F_hops_all", "F_hops_citrus", "F_hops_tropical", "F_hops_noble", "F_hops_woody",
    "F_esters_all", "F_esters_ethac", "F_esters_isoaa", "F_esters_flower",
    "F_esters_fruity",
    "body", "bitternes", "co2", "aftertaste",
    "alcohol", "sweetness", "acidity",
    "dms", "metallic", "X4vg",
    "t2n", "diacetyl", "stale_hops",
    "orange", "coriander", "clove",
    "lactic", "acetic", "barnyard",
    "overall",
]

_TICK_COLS = {  # 勾选刻度列：分数数字正上方（0 分不勾）
    "Q": {1: "E", 2: "G", 3: "I", 4: "K", 5: "M", 6: "O"},
    "AG": {1: "U", 2: "W", 3: "Y", 4: "AA", 5: "AC", 6: "AE"},
}
_MARK_COLS = {"Q": "C", "AG": "S"}  # 子项出现标记列

_MAP_CACHE: dict | None = None


def card_cell_map() -> dict:
    """{dim: dict(col, row, kind, section)}，52 维。"""
    global _MAP_CACHE
    if _MAP_CACHE is None:
        out = {}
        for dim, (col, row) in _INTENSITY.items():
            out[dim] = dict(col=col, row=row, kind="intensity", section=None)
        for dim, (col, row, sec) in _SUBITEM.items():
            out[dim] = dict(col=col, row=row, kind="subitem", section=sec)
        _MAP_CACHE = out
    return _MAP_CACHE


def tick_cell(col: str, row: int, level: int):
    """强度行勾位：1–6 → 数字正上方格；0 → None（整行留空）。越界抛错。"""
    if not 0 <= int(level) <= 6:
        raise ValueError(f"等级越界：{level}")
    if int(level) == 0:
        return None
    return (_TICK_COLS[col][int(level)], row)


def mark_cell(col: str, row: int, present: bool):
    """子项出现标记：出现 → C/S 格 x；不出现 → None。"""
    if not present:
        return None
    return (_MARK_COLS[col], row)


def display_value(level: int, present) -> int:
    """显示格静态整数：强度=等级；子项=协议投影（出现时继承分类强度）。"""
    if present is None:
        return int(level)
    return int(level) if present else 0


def _col_letter(idx: int) -> str:
    # openpyxl.utils.get_column_letter 等价实现（避免额外 import 分叉）
    s = ""
    while idx > 0:
        idx, r = divmod(idx - 1, 26)
        s = chr(65 + r) + s
    return s


_SUM_COLS = {dim: _col_letter(2 + i) for i, dim in enumerate(SUMMARY_DIM_ORDER)}
_SUM_COLS["comments"] = "AZ"


def summary_col_of(dim: str) -> str:
    return _SUM_COLS[dim]


def summary_formula(dim: str, n: int) -> str:
    """summary 公式镜像；唯一修正=barnyard → $AG$90（模板错指 $AG$76）。"""
    col = _SUM_COLS[dim]
    if dim == "comments":
        return f"=beer_{n}!$S$93"
    if dim == "barnyard":
        return f"=beer_{n}!$AG$90"
    cell = card_cell_map()[dim]
    return f"=beer_{n}!${cell['col']}${cell['row']}"


def verify_template_labels() -> list[tuple[bool, str]]:
    """逐行标签复核：映射行上的模板标签必须与映射假设吻合。"""
    wb = openpyxl.load_workbook(TEMPLATE_XLSX, read_only=True)
    ws = wb["beer_1"]
    checks = []
    for ref, expect in _LABEL_CHECKS:
        got = ws[ref].value
        ok = isinstance(got, str) and expect.lower() in got.lower()
        checks.append((ok, f"{ref} 期望含 {expect!r}，实得 {got!r}"))
    wb.close()
    return checks


# ---------------------------------------------------------------------------
# 卡片构建
# ---------------------------------------------------------------------------
def _fill_card(ws, n: int, levels: dict[str, int], sub_present) -> None:
    """填一张卡：Beer#=n；52 显示格覆写 + 勾位/标记；附录维批注。"""
    ws["S3"] = n
    for dim, info in card_cell_map().items():
        lv = int(levels[dim])
        col, row = info["col"], info["row"]
        if info["kind"] == "intensity":
            ws[f"{col}{row}"] = display_value(lv, None)
            tick = tick_cell(col, row, lv)
            if tick is not None:
                ws[f"{tick[0]}{tick[1]}"] = "x"
        else:
            sec_lv = int(levels[info["section"]])
            present = bool(sub_present(dim, lv))
            ws[f"{col}{row}"] = display_value(sec_lv, present)
            mark = mark_cell(col, row, present)
            if mark is not None:
                ws[f"{mark[0]}{mark[1]}"] = "x"
    for dim in common.protocol_card_dims()["card_only"]:
        info = card_cell_map()[dim]
        c = ws[f"{info['col']}{info['row']}"]
        c.comment = Comment(APPENDIX_NOTE, "Q1 模型")


def _sub_present_default(dim: str, lv: int) -> bool:
    """子项出现=重建等级 ≥1（0=Not present ⇒ 不出现）。"""
    return lv >= 1


def _summary_sheet(ws_summary, levels_by_beer: dict[int, dict[str, int]]) -> None:
    """summary 公式镜像：行 1 模板表头保留，行 2..251 重写。"""
    for n, levels in levels_by_beer.items():
        r = n + 1
        ws_summary.cell(row=r, column=1, value=n)
        for j, dim in enumerate(SUMMARY_DIM_ORDER):
            ws_summary.cell(row=r, column=2 + j, value=summary_formula(dim, n))
        ws_summary.cell(row=r, column=52, value=summary_formula("comments", n))


def _sheet_xml_path(zf: zipfile.ZipFile, sheet_name: str) -> str:
    """经 workbook.xml + rels 解析 sheet 名 → xl/worksheets/sheetN.xml。"""
    wb_xml = zf.read("xl/workbook.xml").decode("utf-8")
    m = re.search(
        r'<sheet[^>]*name="' + re.escape(sheet_name) + r'"[^>]*r:id="(rId\d+)"', wb_xml)
    if not m:
        raise RuntimeError(f"workbook.xml 中未找到 sheet {sheet_name}")
    rid = m.group(1)
    rels = zf.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    for rel in re.findall(r"<Relationship\b[^>]*/?>", rels):
        mid = re.search(r'Id="([^"]+)"', rel)
        mtg = re.search(r'Target="([^"]+)"', rel)
        if mid and mtg and mid.group(1) == rid:
            target = mtg.group(1).lstrip("/")
            if not target.startswith("xl/"):
                target = "xl/" + target
            return target
    raise RuntimeError(f"rels 中未找到 {rid}")


def inject_summary_cache(xlsx_path: Path, levels_by_beer: dict[int, dict[str, int]],
                         sheet_name: str = "summary") -> dict:
    """保存后 XML 缓存值注入（规格 §3.7）。

    openpyxl 公式格形态 <c r="B2"><f>beer_1!$Q$7</f><v></v></c>；正则整格重写
    注入 <v>数值</v>（comments 列为空串缓存：加 t="str" 属性）。
    注入数=公式数断言；并核对公式文本（含 barnyard 修正）。
    """
    n_formulas = len(levels_by_beer) * (len(SUMMARY_DIM_ORDER) + 1)
    tmp = xlsx_path.with_suffix(".tmp.xlsx")
    touched, mismatches = 0, []
    with zipfile.ZipFile(xlsx_path) as zin:
        names = zin.namelist()
        target = _sheet_xml_path(zin, sheet_name)
        xml = zin.read(target).decode("utf-8")
        for n, levels in levels_by_beer.items():
            r = n + 1
            for j, dim in enumerate(SUMMARY_DIM_ORDER + ["comments"]):
                ref = f"{_SUM_COLS[dim]}{r}"
                pat = (r'(<c r="' + ref + r'"[^>]*>)(<f>[^<]*</f>)<v></v>(</c>)')
                m = re.search(pat, xml)
                if m is None:
                    mismatches.append(f"{ref}: 公式格形态不符")
                    continue
                ftxt = m.group(2)
                expect_inner = summary_formula(dim, n)[1:]  # 去 '='
                if ftxt[3:-4] != expect_inner:
                    mismatches.append(f"{ref}: 公式 {ftxt} ≠ {expect_inner}")
                    continue
                if dim == "comments":
                    rep = m.group(1)[:-1] + ' t="str">' + ftxt + "<v></v>" + m.group(3)
                else:
                    rep = m.group(1) + ftxt + f"<v>{int(levels[dim])}</v>" + m.group(3)
                xml = xml[:m.start()] + rep + xml[m.end():]
                touched += 1
        assert touched == n_formulas, f"注入数 {touched} ≠ 公式数 {n_formulas}"
        assert not mismatches, f"公式核对失败：{mismatches[:5]}"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for nm in names:
                zout.writestr(nm, xml.encode("utf-8") if nm == target else zin.read(nm))
    shutil.move(tmp, xlsx_path)
    return dict(injected=touched, formulas=n_formulas)


def build_all(internal_csv: Path = INTERNAL_CSV, out_xlsx: Path = OUT_XLSX,
              n_cards: int = 250, verbose: bool = True) -> dict:
    """主入口：内部三列组 → 251 sheet 卡片版 xlsx（写前自检+保存后缓存复核）。

    入口先确保层①②（机读层/区间层）在位：run.sh 运行序（契约 §6）无独立
    q1_delivery 环节，此处幂等重建（纯确定性 CSV 切分，结果不变）。
    """
    import q1_delivery
    q1_delivery.build(verbose=verbose)
    internal = pd.read_csv(internal_csv, encoding="utf-8-sig")
    dims50 = common.sensory_dims()
    lv_cols = {d: f"{d}_等级" for d in dims50}
    for d, c in lv_cols.items():
        if c not in internal.columns:
            raise RuntimeError(f"内部件缺少 {c}")
    levels_by_beer: dict[int, dict[str, int]] = {}
    for _, row in internal.iterrows():
        n = int(row["beer"])
        levels = {d: int(row[c]) for d, c in lv_cols.items()}
        for d in APPENDIX_A_F():
            levels[d] = int(row[f"{d}_等级"])
        levels_by_beer[n] = levels

    checks = verify_template_labels()
    bad = [c for c in checks if not c[0]]
    assert not bad, f"模板标签复核失败：{bad[:5]}"
    if verbose:
        print(f"[card] 标签复核 {len(checks)}/{len(checks)} 通过")

    wb = openpyxl.load_workbook(TEMPLATE_XLSX)
    tpl = wb["beer_1"]
    # 副本临时名（模板 12 卡保留待删）
    for n in range(1, n_cards + 1):
        cp = wb.copy_worksheet(tpl)
        cp.title = f"tmp_card_{n}"
    # 删原 12 卡 → 改终名
    for n in range(1, 13):
        del wb[f"beer_{n}"]
    for n in range(1, n_cards + 1):
        wb[f"tmp_card_{n}"].title = f"beer_{n}"
    # 填卡
    for n in range(1, n_cards + 1):
        _fill_card(wb[f"beer_{n}"], n, levels_by_beer[n], _sub_present_default)
        if verbose and n % 50 == 0:
            print(f"[card] 已填 {n}/{n_cards} 张")
    # summary：清掉模板 12 行后重写 250 行
    ws_sum = wb["summary"]
    ws_sum.delete_rows(2, ws_sum.max_row)
    _summary_sheet(ws_sum, levels_by_beer)
    # sheet 序：beer_1..250 + summary
    order = [f"beer_{n}" for n in range(1, n_cards + 1)] + ["summary"]
    wb._sheets = [wb[nm] for nm in order]
    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_xlsx)
    if verbose:
        print(f"[card] 已保存 {out_xlsx.name}，开始 XML 缓存注入")
    stats = inject_summary_cache(out_xlsx, levels_by_beer)
    if verbose:
        print(f"[card] 缓存注入 {stats['injected']}/{stats['formulas']}")
    return stats


def APPENDIX_A_F():
    return list(common.protocol_card_dims()["card_only"])


if __name__ == "__main__":
    build_all()
