# -*- coding: utf-8 -*-
"""问题 1 卡片式主交付（解法 2.0 增补裁定 A1，2026-10-24 用户拍板）。

复刻 3.xlsx 协议卡样式、250 款啤酒逐酒填分的评分表工作簿：
  results\问题1_感官评分表_卡片版.xlsx = 251 sheet（beer_1..beer_250 + summary）
数值来源：主交付 CSV（50 维整数等级）+ 配套 CSV（A/F_acetaldehyde 附录 2 维等级）。
硬约束：与 CSV 同数值——写后内存自检逐格相等；p_first_round P06 独立复读校验。

实现要点（3.xlsx beer_1 模板实测；填表机制=用户规范 2026-10-24 权威版）：
- 强度行（套头/单维/乙醛 28 维）：0–6 勾选刻度——1–6 分在对应数字正上方格打 x，0 分整行留空
  （模板 Q/AG 公式=嵌套 ISBLANK 扫描勾选格：勾 I7→3，全空→0；0 格从不勾）；
- 子项行（24 维）：出现标记——C/S 小格 x=出现（显示格继承分类总体强度）、空=不出现（显示 0），
  显示格覆写静态整数=协议投影值（分类强度 or 0）；
- 显示格 Q/AG 全部覆写为静态整数（任何查看器/机读均正确）；
- 左块 27 个分数行全为维度；右块行 62（杂散格）/94（Comments）跳过不填；
- summary 严格复刻模板机制=跨表公式镜像（=beer_n!$Q$xx / $AG$xx），适配 250 行；openpyxl
  不写公式缓存值，保存后注入 <v>（Excel 打开重算结果与缓存一致，机读 data_only 可直接读数）；
  唯一偏离=修正模板 barnyard 公式错线（模板指向 $AG$76=stale_hops 格，按卡片标签应为 $AG$90，
  其余 51 格与模板逐一核对一致）；comments 列=模板同款引用公式（=beer_n!$S$93 适配 250 行；无评语文本时按模板行为显示 0）；
- Date/Name 留空（模型填表，无真实日期/名称；Beer#=n 已对应 sheet 名）。
确定性变换，无随机性。
"""
import os
import re
import sys
import zipfile

import pandas as pd
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(__file__))
import common as C

OUT = C.RESULTS + r"\问题1_感官评分表_卡片版.xlsx"
APPENDIX_NOTE = "附录维：纯化学锚定降置信（4.csv 无对应目标列，论文主动说明）"

# ---- 卡片行级结构（实测模板；label_kw 用于逐行标签复核，防错位）----
# (score_row, 左块维, 右块维|None, 左标签关键词, 右标签关键词|None)
CARD_ROWS = [
    (7,  "A_malt_all",     "F_malt_all",      "malt",     "malt"),
    (10, "A_malt_grain",   "F_malt_grain",    "cereals",  "cereals"),
    (12, "A_malt_bread",   "F_malt_bread",    "bread",    "bread"),
    (14, "A_malt_cara",    "F_malt_cara",     "caramel",  "caramel"),
    (16, "A_malt_burn",    "F_malt_burn",     "smoked",   "smoked"),
    (20, "A_hops_all",     "F_hops_all",      "hops",     "hops"),
    (23, "A_hops_citrus",  "F_hops_citrus",   "citrus",   "citrus"),
    (25, "A_hops_tropical","F_hops_tropical", "tropical", "tropical"),
    (27, "A_hops_noble",   "F_hops_noble",    "noble",    "noble"),
    (29, "A_hops_woody",   "F_hops_woody",    "pine",     "pine"),
    (33, "A_esters_all",   "F_esters_all",    "esters",   "esters"),
    (36, "A_esters_ethac", "F_esters_ethac",  "ethyl acetate", "ethyl acetate"),
    (38, "A_esters_isoaa", "F_esters_isoaa",  "banana",   "banana"),
    (40, "A_esters_flower","F_esters_flower", "flowers",  "flowers"),
    (42, "A_esters_fruity","F_esters_fruity", "sweet, fruity", "sweet, fruity"),
    (45, "A_acetaldehyde", "F_acetaldehyde",  "acetaldehyde", "acetaldehyde"),
    (50, "body",           "alcohol",         "body",     "alcohol"),
    (54, "bitternes",      "sweetness",       "bitterness", "sweetness"),
    (58, "co2",            "acidity",         "carbonation", "acidity"),
    (62, "aftertaste",     None,              "aftertaste", None),      # 右=AG62 杂散格
    (68, "dms",            "t2n",             "dms",      "trans-2-nonenal"),
    (72, "metallic",       "diacetyl",        "metallic", "diacetyl"),
    (76, "X4vg",           "stale_hops",      "4vg",      "stale hops"),
    (82, "orange",         "lactic",          "orange",   "lactic"),
    (86, "coriander",      "acetic",          "coriander", "acetic"),
    (90, "clove",          "barnyard",        "clove",    "barnyard"),
    (94, "overall",        None,              "overall",  None),        # 右=AG94 Comments
]
GEO = dict(beer_row=3, beer_col=19,          # S3 = Beer# 值格
           left_label_section=2,             # B 列（套头/单维标签，行=score_row-1）
           left_label_sub=5,                 # E 列（子维描述标签，行=score_row）
           right_label_section=18,           # R 列
           right_label_sub=21,               # U 列
           left_score=17, right_score=33)    # Q / AG
SUB_ROWS = frozenset({10, 12, 14, 16, 23, 25, 27, 29, 36, 38, 40, 42})   # 子项行（无强度刻度）
# ---- 填表机制（用户填表规范 2026-10-24，权威）----
# 强度行（28 维）：0–6 勾选刻度——1–6 在对应数字正上方格打 x；0 分整行留空（不勾 0 格，公式全空=0）
# 子项行（24 维）：出现标记——C/S 小格 x=出现（Q/AG 显示继承分类总体强度）、空=不出现（显示 0）
MARK = "x"
BOX_COLS = {"left": (3, 5, 7, 9, 11, 13, 15),      # C..O 奇数列（数字行：0..6；0 格从不勾）
            "right": (19, 21, 23, 25, 27, 29, 31)}  # S..AE 奇数列


def sub_category(dim):
    """子项维 → 所属分类强度维（协议投影：出现=继承分类强度）。"""
    if dim.startswith(("A_", "F_")):
        parts = dim.split("_")
        return f"{parts[0]}_{parts[1]}_all"
    return None

_MAP_CACHE = None


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _label_text(ws, row, col, is_sub):
    """标签格：子维行=同行标签列；套头/单维行=上一行标签列。"""
    r = row if is_sub else row - 1
    v = ws.cell(r, col).value
    return "" if v is None else str(v)


def _input_ref(ws, row, col):
    """从模板分数格公式解析输入格引用（IF(ISBLANK(<ref>),...)），无公式返回 None。"""
    v = ws.cell(row, col).value
    if not (isinstance(v, str) and v.startswith("=")):
        return None
    m = re.search(r"ISBLANK\(([A-Z]+\d+)\)", v)
    return m.group(1) if m else None


def get_card_map(refresh=False):
    """构建并缓存 52 维→分数格映射（自 3.xlsx 模板实测+标签复核）。"""
    global _MAP_CACHE
    if _MAP_CACHE is not None and not refresh:
        return _MAP_CACHE
    wb = load_workbook(C.ATT + r"\3.xlsx", read_only=False)
    ws = wb["beer_1"]
    cells, input_refs = {}, {}
    for row, ldim, rdim, lkw, rkw in CARD_ROWS:
        is_sub = row in SUB_ROWS
        # 左块
        lt = _label_text(ws, row, GEO["left_label_sub" if is_sub else "left_label_section"], is_sub)
        assert _norm(lkw) in _norm(lt), f"左块行{row}标签不符：期望含[{lkw}]，实测[{lt}]"
        cells[(row, GEO["left_score"])] = ldim
        ir = _input_ref(ws, row, GEO["left_score"])
        if ir:
            input_refs[(row, GEO["left_score"])] = ir
        # 右块
        if rdim is not None:
            rt = _label_text(ws, row, GEO["right_label_sub" if is_sub else "right_label_section"], is_sub)
            assert _norm(rkw) in _norm(rt), f"右块行{row}标签不符：期望含[{rkw}]，实测[{rt}]"
            cells[(row, GEO["right_score"])] = rdim
            ir = _input_ref(ws, row, GEO["right_score"])
            if ir:
                input_refs[(row, GEO["right_score"])] = ir
    wb.close()
    dims = set(cells.values())
    assert len(dims) == 52 and len(cells) == 52, f"映射数异常：cells={len(cells)}, dims={len(dims)}"
    _MAP_CACHE = {"cells": cells, "input_refs": input_refs,
                  "beer_cell": (GEO["beer_row"], GEO["beer_col"])}
    return _MAP_CACHE


def summary_header_canon(wb):
    """summary 表头列位映射：列位 → 规范维名（变体归一）；comments→None。"""
    ws = wb["summary"]
    inv = {"A_ester_fruity": "A_esters_fruity", "F_ester_fruity": "F_esters_fruity",
           "4vg": "X4vg"}
    out = {}
    for col in range(1, ws.max_column + 1):
        h = ws.cell(1, col).value
        if h is None:
            continue
        h = str(h).strip()
        if h == "comments":
            out[col] = None
        elif h == "Beer":
            out[col] = "beer"
        else:
            out[col] = inv.get(h, h)
    return out


def _inject_summary_cache(path, inj):
    """给 summary 公式格注入缓存值（openpyxl 写公式格形态=<f>..</f><v></v>，缓存为空）。

    注入后：机读（data_only=True）可直接读到数值；Excel/WPS 打开时重算，
    由于公式引用的卡片显示格是静态整数，重算结果与缓存值恒等。
    单遍正则扫描 summary 的 sheet XML，整格重写（兼容有无 <v> 两种形态）。
    """
    tmp = path + ".tmp"
    pat = re.compile(r'<c r="([A-Z]+\d+)"([^>]*)>(<f>[^<]*</f>)(?:<v>[^<]*</v>)?</c>')
    n_hit = 0
    with zipfile.ZipFile(path) as zin:
        target = None
        for nm in zin.namelist():
            if nm.startswith("xl/worksheets/sheet") and nm.endswith(".xml"):
                txt = zin.read(nm).decode("utf-8")
                if "beer_1!" in txt and "beer_250!" in txt:   # 唯一含跨表引用的 sheet=summary
                    target = nm
                    break
        assert target is not None, "未定位 summary sheet XML"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == target:
                    xml = data.decode("utf-8")

                    def _repl(m):
                        nonlocal n_hit
                        ref = m.group(1)
                        if ref in inj:
                            n_hit += 1
                            return f'<c r="{ref}"{m.group(2)}>{m.group(3)}<v>{inj[ref]}</v></c>'
                        return m.group(0)

                    xml = pat.sub(_repl, xml)
                    data = xml.encode("utf-8")
                zout.writestr(item, data)
    os.replace(tmp, path)
    assert n_hit == len(inj), f"缓存注入命中 {n_hit}/{len(inj)}（正则与 openpyxl 输出形态不符）"


def build(verbose=True):
    card = get_card_map()
    main = pd.read_csv(C.RESULTS + r"\问题1_感官评分表.csv", encoding="utf-8-sig")
    comp = pd.read_csv(C.RESULTS + r"\问题1_连续分与区间.csv", encoding="utf-8-sig")
    dims50 = [c for c in main.columns if c != "beer"]
    main_i = main.set_index("beer")
    comp_i = comp.set_index("beer")
    val = {}
    for n in range(1, 251):
        d = {x: int(main_i.at[n, x]) for x in dims50}
        d["A_acetaldehyde"] = int(comp_i.at[n, "A_acetaldehyde_等级"])
        d["F_acetaldehyde"] = int(comp_i.at[n, "F_acetaldehyde_等级"])
        val[n] = d
    all_dims = set(dims50) | {"A_acetaldehyde", "F_acetaldehyde"}
    missing = all_dims - set(card["cells"].values())
    assert not missing, f"卡片映射缺维度：{missing}"

    if verbose:
        print("[卡片] 载入模板 3.xlsx …")
    wb = load_workbook(C.ATT + r"\3.xlsx")
    tpl = wb["beer_1"]
    for n in range(1, 251):
        ws = wb.copy_worksheet(tpl)
        ws.title = f"__card_{n}"      # 临时名（原 beer_1..12 在场，终名后置避免标题冲突）
        ws.cell(GEO["beer_row"], GEO["beer_col"]).value = n
        for (row, col), dim in card["cells"].items():
            v = val[n][dim]
            side = "left" if col == GEO["left_score"] else "right"
            if row in SUB_ROWS:
                # 子项行=出现标记：C/S 小格 x=出现、空=不出现；显示格=协议投影（分类强度 or 0）
                present = v > 0
                ir = card["input_refs"].get((row, col))
                if ir:
                    ws[ir].value = MARK if present else None
                ws.cell(row, col).value = val[n][sub_category(dim)] if present else 0
            else:
                # 强度行=勾选刻度：1–6 在对应数字正上方打 x；0 分整行留空；显示格=静态整数
                for c in BOX_COLS[side]:
                    ws.cell(row, c).value = None
                if v >= 1:
                    ws.cell(row, BOX_COLS[side][v]).value = MARK
                ws.cell(row, col).value = v
            if dim.endswith("acetaldehyde"):
                ws.cell(row, col).comment = Comment(APPENDIX_NOTE, "pipeline")
    # 删除原 12 张模板卡 → 副本改终名 → 重排：beer_1..250 + summary
    for i in range(1, 13):
        del wb[f"beer_{i}"]
    for n in range(1, 251):
        wb[f"__card_{n}"].title = f"beer_{n}"
    wb._sheets = [wb[f"beer_{n}"] for n in range(1, 251)] + [wb["summary"]]
    # summary：严格复刻模板机制=跨表公式镜像（=beer_n!$Q$xx/$AG$xx），适配 250 行；
    # 唯一偏离=修正模板 barnyard 错线（模板 $AG$76 → 卡片标签映射 $AG$90，其余 51 格照抄）；
    # comments 列留空。缓存值在保存后注入（见 _inject_summary_cache）。
    sub_dims = {dim for (row, _), dim in card["cells"].items() if row in SUB_ROWS}
    smap = summary_header_canon(wb)
    srequired = {v for v in smap.values() if v not in ("beer", None)}
    assert srequired == set(dims50), f"summary 表头与主交付不一致：差 {srequired ^ set(dims50)}"
    dim_ref = {dim: f"${'Q' if col == GEO['left_score'] else 'AG'}${row}"
               for (row, col), dim in card["cells"].items()}
    ws_sum = wb["summary"]
    # comments 列模板公式（row2 形态 =beer_1!$S$93）在覆写前捕获，适配到全部 250 行
    _c_col = next((c for c, k in smap.items() if k is None), None)
    _tmpl_c = ws_sum.cell(2, _c_col).value if _c_col else None
    inj = {}
    for i, n in enumerate(range(1, 251)):
        r = 2 + i
        for col, key in smap.items():
            if key is None:
                # comments 列=模板同款引用公式（无评语文本时按模板行为显示 0）
                if _tmpl_c:
                    ws_sum.cell(r, col).value = str(_tmpl_c).replace("beer_1!", f"beer_{n}!")
                continue
            if key == "beer":
                ws_sum.cell(r, col).value = n
                continue
            ws_sum.cell(r, col).value = f"=beer_{n}!{dim_ref[key]}"
            dval = val[n][key]
            disp = (val[n][sub_category(key)] if dval > 0 else 0) if key in sub_dims else dval
            inj[f"{get_column_letter(col)}{r}"] = disp
    # ---- 写前自检（内存内逐格对账：显示值 + 勾位/出现标记 + 子项投影）----
    errs = 0
    for n in (1, 2, 63, 125, 250):   # 抽样 5 张 + summary 全量在 P06 复读
        ws = wb[f"beer_{n}"]
        if ws.cell(GEO["beer_row"], GEO["beer_col"]).value != n:
            errs += 1
        for (row, col), dim in card["cells"].items():
            v = val[n][dim]
            side = "left" if col == GEO["left_score"] else "right"
            if row in SUB_ROWS:
                ir = card["input_refs"].get((row, col))
                exp_mark = MARK if v > 0 else None
                if ir and ws[ir].value != exp_mark:
                    errs += 1
                exp_disp = val[n][sub_category(dim)] if v > 0 else 0
                if ws.cell(row, col).value != exp_disp:
                    errs += 1
            else:
                if ws.cell(row, col).value != v:
                    errs += 1
                for k, c in enumerate(BOX_COLS[side]):
                    expect = MARK if (k == v and v >= 1) else None
                    if ws.cell(row, c).value != expect:
                        errs += 1
    for n in range(1, 251):          # summary 公式文本全量对账
        r = n + 1
        for col, key in smap.items():
            if key in (None, "beer"):
                continue
            if ws_sum.cell(r, col).value != f"=beer_{n}!{dim_ref[key]}":
                errs += 1
    if errs:
        raise RuntimeError(f"写前自检失败：{errs} 处不一致")
    try:
        wb.save(OUT)
        out_path = OUT
    except PermissionError:
        out_path = OUT.replace(".xlsx", "_new.xlsx")   # 旧文件被占用（如 Excel 开着）时降级另存
        wb.save(out_path)
    _inject_summary_cache(out_path, inj)
    # 保存后复核：公式缓存值=卡片显示值（机读 data_only 视角）
    wb2 = load_workbook(out_path, read_only=True, data_only=True)
    s2 = wb2["summary"]
    bad = 0
    for i, row in enumerate(s2.iter_rows(min_row=2, max_row=251), start=2):
        n = i - 1
        for j, cell in enumerate(row, start=1):
            key = smap.get(j)
            if key in (None, "beer"):
                continue
            dval = val[n][key]
            disp = (val[n][sub_category(key)] if dval > 0 else 0) if key in sub_dims else dval
            if cell.value != disp:
                bad += 1
    wb2.close()
    if bad:
        raise RuntimeError(f"缓存值注入后复核失败：{bad} 处不一致")
    sz = os.path.getsize(out_path) / 1e6
    if verbose:
        print(f"[卡片] 已产出 {out_path}")
        print(f"[卡片] 251 sheets（beer_1..250 + summary）| 强度行勾选刻度+子项出现标记+显示列静态整数 | "
              f"summary=模板同款公式镜像+缓存注入 | 抽样自检与缓存复核通过 | 文件 {sz:.1f} MB")
    return sz


if __name__ == "__main__":
    build()
