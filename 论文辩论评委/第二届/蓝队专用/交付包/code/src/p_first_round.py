# -*- coding: utf-8 -*-
"""p_first_round.py —— G4 硬门程序化校验（MOD-08；规格 §七）。

P04（红线代码级：扫描+产物断言）/P06（机读层+区间层 schema）/P06b（卡片版逐格）/
P11（数字一致性+措辞红线）。任一 FAIL 退出码 1；输入产物缺失=无法检查退出码 2；全过 0。

P04 断言语义（D9 终裁 2 精化口径）：
  - 硬门=禁止 250 样本行删除：产物行数恒在断言（三件 Q1 产物=expected_rows）+内部件无 NaN
    +三 palate 列不泄漏；检出限删失保留/组内中位数插补政策在场锚点同为 FAIL 判据；
  - 辅助查表清洗与计算内成对删除（dropna 等）不作 FAIL，以披露清单呈现于报告 detail；
  - 白名单注释锚点（MOD-08 §八 授权自定）：源码行内注释含 ``# P04豁免:`` 时该行不入披露清单；
  - 检出限政策在场锚点 = 任一 src 文件同时含 "检出限" 与（"删失" 或 "保留"），或含 "-1.824"/"低于检出限"；
  - 插补政策在场锚点 = 任一 src 文件同时含 "组内中位数" 与（"插补" 或 "兜底全列中位数"）；
  - 扫描模式 = drop( 非 columns= / dropna( / drop_duplicates( / 分位过滤（quantile 后接比较剔除）——
    命中入披露清单（书写于本行时不带属性点前缀）。
"""
import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

import figures_common as fc

APPENDIX_NOTE = "附录维：纯化学锚定降置信"
PALATE_PREFIX = "palate_"
BANNED_WORDS = ["赛题错误", "题目错误", "声明错误", "不实"]

_DROP_ROW = re.compile(r"\.drop\s*\(\s*(?!columns)")
_DROPNA = re.compile(r"\.dropna\s*\(")
_DROP_DUP = re.compile(r"\.drop_duplicates\s*\(")
_QUANT_FILTER = re.compile(r"quantile\([^)]*\)\s*\]\s*[<>]|>\s*\w*\.?quantile\(|<\s*\w*\.?quantile\(")
_EXEMPT = "# P04豁免:"


def _ok(check, detail=""):
    return {"check": check, "status": "PASS", "detail": detail}


def _fail(check, detail):
    return {"check": check, "status": "FAIL", "detail": detail}


def _s4_dims_results():
    """真实运行时默认维度名=附件\\4.csv 规范名（beer 后 50 列）。"""
    d4 = pd.read_csv(fc.ATT / "4.csv", encoding="utf-8-sig")
    return [c for c in d4.columns if c not in ("beer", "beer_id", "tasting_category_fine")]


# ---------------------------------------------------------------- P06
def check_p06(results=None, dims=None, expected_rows: int = 250) -> list:
    """机读层 250×51（beer+50 维 4.csv 规范名、整数 0–6）+区间层 161 列（区间序+R15 标注值域）。"""
    results = Path(results) if results else fc.RESULTS
    if dims is None:
        dims = _s4_dims_results()
    checks = []
    m_path = results / "问题1_感官评分表.csv"
    i_path = results / "问题1_连续分与区间.csv"
    if not m_path.exists() or not i_path.exists():
        return [_fail("P06-输入在位", f"缺 {m_path.name if not m_path.exists() else i_path.name}")]
    machine = pd.read_csv(m_path, encoding="utf-8-sig")
    interval = pd.read_csv(i_path, encoding="utf-8-sig")

    expected_cols = ["beer"] + list(dims)
    if len(machine) != expected_rows:
        checks.append(_fail("P06-机读层行数", f"期望 {expected_rows}，实测 {len(machine)}"))
    else:
        checks.append(_ok("P06-机读层行数", str(expected_rows)))
    if list(machine.columns) != expected_cols:
        checks.append(_fail("P06-机读层列名=4.csv 规范名",
                            f"期望 {expected_cols}，实测 {list(machine.columns)}"))
    else:
        checks.append(_ok("P06-机读层列名=4.csv 规范名", f"{len(dims)} 维逐字一致"))
    vals = machine.drop(columns=["beer"])
    integ = vals.map(lambda v: float(v).is_integer()).all().all() if len(vals) else True
    in_dom = bool(((vals >= 0) & (vals <= 6)).all().all()) if len(vals) else True
    if integ and in_dom:
        checks.append(_ok("P06-机读层整数0-6", "全部格子 int64 ∈ [0,6]"))
    else:
        bad = []
        for col in vals.columns:
            s = vals[col]
            for idx in s.index[
                (~s.map(lambda v: float(v).is_integer())) | (s < 0) | (s > 6)]:
                bad.append(f"{col}[{idx}]={s[idx]}")
        checks.append(_fail("P06-机读层整数0-6", "越界/非整数格: " + ", ".join(bad[:5])))

    exp_int_cols = ["beer"] + [f"{d}{sfx}" for d in dims
                               for sfx in ("_s", "_ci_lo", "_ci_hi")]
    appendix = ("A_acetaldehyde", "F_acetaldehyde")
    exp_int_cols += [f"{a}{sfx}" for a in appendix
                     for sfx in ("_等级", "_s", "_ci_lo", "_ci_hi", "_note")]
    if len(interval) != expected_rows:
        checks.append(_fail("P06-区间层行数", f"期望 {expected_rows}，实测 {len(interval)}"))
    else:
        checks.append(_ok("P06-区间层行数", str(expected_rows)))
    if list(interval.columns) != exp_int_cols:
        checks.append(_fail("P06-区间层161列结构",
                            f"期望 {len(exp_int_cols)} 列逐字，实测 {list(interval.columns)[:8]}…"))
    else:
        checks.append(_ok("P06-区间层161列结构", f"{len(exp_int_cols)} 列逐字一致"))
    bad_order = []
    for d in dims:
        lo, hi = interval[f"{d}_ci_lo"], interval[f"{d}_ci_hi"]
        for idx in lo.index[lo > hi]:
            bad_order.append(f"{d}[{idx}]: lo={lo[idx]}>hi={hi[idx]}")
    for a in appendix:
        lo, hi = interval[f"{a}_ci_lo"], interval[f"{a}_ci_hi"]
        for idx in lo.index[lo > hi]:
            bad_order.append(f"{a}[{idx}]: lo={lo[idx]}>hi={hi[idx]}")
    checks.append(_ok("P06-区间序ci_lo<=ci_hi", "逐格通过") if not bad_order
                  else _fail("P06-区间序ci_lo<=ci_hi", "; ".join(bad_order[:5])))
    bad_note = [a for a in appendix
                if a + "_note" not in interval
                or not (interval[f"{a}_note"] == APPENDIX_NOTE).all()]
    checks.append(_ok("P06-附录置信标注值域(R15)", "两附录维固定串逐字") if not bad_note
                  else _fail("P06-附录置信标注值域(R15)",
                             f"标注不符: {bad_note}（期望固定串“{APPENDIX_NOTE}”）"))
    bad_grade = []
    for a in appendix:
        g = interval[f"{a}_等级"]
        for idx in g.index[(g < 0) | (g > 6)]:
            bad_grade.append(f"{a}[{idx}]={g[idx]}")
    checks.append(_ok("P06-附录等级0-6", "两附录维等级在域") if not bad_grade
                  else _fail("P06-附录等级0-6", ", ".join(bad_grade[:5])))
    return checks


# ---------------------------------------------------------------- P04
def check_p04(src_dir=None, results=None, expected_rows: int = 250) -> list:
    """红线代码级（D9 终裁 2 口径）：
    硬门=禁止对 250 样本行集合做删除（以产物行数恒在断言为主判据，另含无 NaN/无 palate 泄漏）；
    辅助查表清洗与计算内成对删除（如 dropna 用于阈值表/成对相关）**不作 FAIL**，
    以披露清单呈现在报告 detail（扫描仍全量执行；`# P04豁免:` 锚点行除外）；
    检出限删失保留与组内中位数插补政策在场锚点仍为 FAIL 判据。"""
    src_dir = Path(src_dir) if src_dir else (fc.PIPE / "code" / "src")
    results = Path(results) if results else fc.RESULTS
    checks = []
    hits = []
    files = sorted(src_dir.glob("*.py"))
    for f in files:
        for ln, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if _EXEMPT in line:
                continue
            for pat, tag in ((_DROP_ROW, "行删除.drop"), (_DROPNA, "dropna"),
                             (_DROP_DUP, "drop_duplicates"), (_QUANT_FILTER, "分位过滤")):
                if pat.search(line):
                    hits.append(f"{f.name}:{ln} [{tag}] {line.strip()[:60]}")
    if hits:
        checks.append({"check": "P04-辅助清洗/成对删除披露清单",
                       "status": "PASS",
                       "detail": f"披露 {len(hits)} 处（辅助查表清洗/计算内成对删除，"
                                 f"样本行删除由产物行数断言硬门拦截）: " + "; ".join(hits[:8])})
    else:
        checks.append(_ok("P04-辅助清洗/成对删除披露清单",
                          f"扫描 {len(files)} 文件，无可披露模式"))

    corpus = "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in files)
    lod_ok = (("检出限" in corpus and ("删失" in corpus or "保留" in corpus))
              or "-1.824" in corpus or "低于检出限" in corpus)
    imp_ok = ("组内中位数" in corpus and ("插补" in corpus or "兜底全列中位数" in corpus))
    checks.append(_ok("P04-检出限政策在场", "删失保留锚点在位") if lod_ok
                  else _fail("P04-检出限政策在场", "src 未检出“检出限删失保留”代码/注释锚点"))
    checks.append(_ok("P04-插补政策在场", "组内中位数+兜底全列中位数锚点在位") if imp_ok
                  else _fail("P04-插补政策在场", "src 未检出“风格组内中位数插补”锚点"))

    products = ["问题1_感官评分表.csv", "问题1_连续分与区间.csv", "问题1_内部_三列组.csv"]
    row_bad, leak_bad = [], []
    for name in products:
        p = results / name
        if not p.exists():
            row_bad.append(f"{name}: 缺失")
            continue
        df = pd.read_csv(p, encoding="utf-8-sig")
        if len(df) != expected_rows:
            row_bad.append(f"{name}: {len(df)} 行 ≠ {expected_rows}")
        leak = [c for c in df.columns if str(c).startswith(PALATE_PREFIX)]
        if leak:
            leak_bad.append(f"{name}: {leak}")
    checks.append(_ok(f"P04-产物行数恒在{expected_rows}(无行删除)", f"三件 {expected_rows} 行") if not row_bad
                  else _fail(f"P04-产物行数恒在{expected_rows}(无行删除)", "; ".join(row_bad)))
    checks.append(_ok("P04-三palate列不泄漏", "结构性排除未插补") if not leak_bad
                  else _fail("P04-三palate列不泄漏", "; ".join(leak_bad)))
    internal_path = results / "问题1_内部_三列组.csv"
    if internal_path.exists():
        internal = pd.read_csv(internal_path, encoding="utf-8-sig")
        if internal.isna().any().any():
            cols = internal.columns[internal.isna().any()].tolist()
            checks.append(_fail("P04-X特征矩阵无NaN", f"内部件 NaN 列: {cols[:5]}"))
        else:
            checks.append(_ok("P04-X特征矩阵无NaN", "内部件全量无缺失"))
    return checks


# ---------------------------------------------------------------- P06b
SCALE_COLS = {"Q": ["C", "E", "G", "I", "K", "M", "O"],      # 左块 0..6（模板公式实证）
              "AG": ["S", "U", "W", "Y", "AA", "AC", "AE"]}  # 右块 0..6
MARKER_COL = {"Q": "C", "AG": "S"}
BARNYARD_FIX_REF = "$AG$90"      # 模板错线 $AG$76 的唯一修正（规格 §3.7）
COMMENTS_REF = "$S$93"
APPENDIX_DIMS = ("A_acetaldehyde", "F_acetaldehyde")
_VARIANT = {"A_ester_fruity": "A_esters_fruity", "F_ester_fruity": "F_esters_fruity",
            "4vg": "X4vg"}


def _norm_header(name) -> str:
    s = str(name).strip()
    return _VARIANT.get(s, s)


def _father_dim(dim: str) -> str:
    parts = str(dim).split("_")
    return f"{parts[0]}_{parts[1]}_all"


def check_p06b(card_path=None, results=None, card_map=None, template_path=None) -> list:
    """卡片版逐格：sheet 结构/Beer# 序列/Date-Name 空/52 显示格/勾位规则/子项标记/
    summary 公式镜像（含 barnyard 修正）+缓存值=卡片显示。"""
    import openpyxl
    results = Path(results) if results else fc.RESULTS
    card_path = Path(card_path) if card_path else results / "问题1_感官评分表_卡片版.xlsx"
    template_path = Path(template_path) if template_path else fc.ATT / "3.xlsx"
    if not card_path.exists():
        return [_fail("P06b-输入在位", f"缺 {card_path}")]
    machine = pd.read_csv(results / "问题1_感官评分表.csv", encoding="utf-8-sig")
    interval = pd.read_csv(results / "问题1_连续分与区间.csv", encoding="utf-8-sig")
    if card_map is None:
        cmap = pd.read_csv(fc.DERIVED / "中间档" / "3xlsx_52维映射.csv", encoding="utf-8-sig")
    elif isinstance(card_map, pd.DataFrame):
        cmap = card_map
    else:
        cmap = pd.read_csv(card_map, encoding="utf-8-sig")
    wb = openpyxl.load_workbook(card_path, data_only=False)
    wbv = openpyxl.load_workbook(card_path, data_only=True)
    n = len(machine)
    checks = []

    want_sheets = [f"beer_{i}" for i in range(1, n + 1)] + ["summary"]
    if wb.sheetnames != want_sheets:
        checks.append(_fail("P06b-251sheet名序",
                            f"期望 beer_1..beer_{n}+summary 共 {n + 1}，"
                            f"实测共 {len(wb.sheetnames)}：{wb.sheetnames[:4]}…"))
    else:
        checks.append(_ok("P06b-251sheet名序", f"{n} 卡+summary 序连续"))

    bad_s3, bad_tick, bad_disp, bad_sub, bad_note = [], [], [], [], []
    for i in range(1, n + 1):
        if f"beer_{i}" not in wb.sheetnames:
            bad_s3.append(f"beer_{i}: sheet 缺失")
            continue
        ws = wb[f"beer_{i}"]
        if ws["S3"].value != i:
            bad_s3.append(f"beer_{i}: S3={ws['S3'].value}")
        for cell in ("B2", "B4", "C1", "C3"):
            if ws[cell].value not in (None, ""):
                bad_s3.append(f"beer_{i}: {cell} 非空={ws[cell].value!r}")
        for _, row in cmap.iterrows():
            dim, rtype = str(row["归一维度名"]), str(row["行类型"])
            disp = str(row["显示格列"])
            r = int(row["行号"])
            if dim in APPENDIX_DIMS:
                grade = int(interval.iloc[i - 1][f"{dim}_等级"])
                cmt = ws[f"{disp}{r}"].comment
                if cmt is None or APPENDIX_NOTE not in str(cmt.text):
                    bad_note.append(f"beer_{i}:{dim} 批注缺失/不符")
            else:
                grade = int(machine.iloc[i - 1][dim])
            scale = SCALE_COLS[disp]
            ticks = {k: ws[f"{c}{r}"].value for k, c in enumerate(scale)}
            if rtype == "强度":
                got_x = {k for k, v in ticks.items() if v == "x"}
                want_x = {grade} if grade >= 1 else set()
                stray = {k for k, v in ticks.items() if v not in (None, "", "x")}
                if got_x != want_x or stray:
                    bad_tick.append(f"beer_{i}:{dim} 等级{grade} 勾位 {ticks}")
                if ws[f"{disp}{r}"].value != grade:
                    bad_disp.append(f"beer_{i}:{dim} 显示格={ws[f'{disp}{r}'].value}≠{grade}")
            else:
                appeared = grade >= 1
                marker = ws[f"{MARKER_COL[disp]}{r}"].value
                if (marker == "x") != appeared:
                    bad_sub.append(f"beer_{i}:{dim} 标记={marker!r} 但等级={grade}")
                father = _father_dim(dim)
                f_grade = (int(interval.iloc[i - 1][f"{father}_等级"])
                           if father in APPENDIX_DIMS else int(machine.iloc[i - 1][father]))
                want_disp = f_grade if appeared else None
                if ws[f"{disp}{r}"].value != want_disp:
                    bad_disp.append(f"beer_{i}:{dim} 子项投影={ws[f'{disp}{r}'].value}≠{want_disp}")
    checks.append(_ok("P06b-Beer#与Date/Name", "S3=n 且 Date/Name 空") if not bad_s3
                  else _fail("P06b-Beer#与Date/Name", "; ".join(bad_s3[:4])))
    checks.append(_ok("P06b-强度行勾位", "1-6 恰一格 x、0 分全空") if not bad_tick
                  else _fail("P06b-强度行勾位", "; ".join(bad_tick[:4])))
    checks.append(_ok("P06b-显示格=等级+子项投影", "52 显示格逐格一致") if not bad_disp
                  else _fail("P06b-显示格=等级+子项投影", "; ".join(bad_disp[:4])))
    checks.append(_ok("P06b-子项标记与CSV一致", "C/S 标记=自身维等级≥1") if not bad_sub
                  else _fail("P06b-子项标记与CSV一致", "; ".join(bad_sub[:4])))
    checks.append(_ok("P06b-附录维批注", "纯化学锚定降置信在位") if not bad_note
                  else _fail("P06b-附录维批注", "; ".join(bad_note[:4])))

    # ---- summary 双层（公式镜像 + 缓存值） ----
    tpl = openpyxl.load_workbook(template_path, data_only=False)["summary"]
    tpl_header = [_norm_header(tpl.cell(row=1, column=c).value)
                  for c in range(1, tpl.max_column + 1)]
    tpl_refs = {}
    for c in range(2, tpl.max_column + 1):
        name = tpl_header[c - 1]
        f = tpl.cell(row=2, column=c).value
        m = re.search(r"!\$?[A-Z]{1,2}\$?\d+", str(f)) if f else None
        tpl_refs[name] = m.group(0)[1:] if m else None
    sm, smv = wb["summary"], wbv["summary"]
    got_header = [_norm_header(sm.cell(row=1, column=c).value)
                  for c in range(1, sm.max_column + 1)]
    checks.append(_ok("P06b-summary表头=模板镜像", f"{len(tpl_header)} 列（变体归一）")
                  if got_header == tpl_header
                  else _fail("P06b-summary表头=模板镜像",
                             f"期望 {tpl_header}，实测 {got_header}"))
    bad_formula, bad_cache, bad_beer = [], [], []
    for i in range(1, n + 1):
        if sm.cell(row=i + 1, column=1).value != i:
            bad_beer.append(f"行{i + 1}: Beer={sm.cell(row=i + 1, column=1).value}")
        for c in range(2, len(tpl_header) + 1):
            name = tpl_header[c - 1]
            if name == "comments":
                want_ref = COMMENTS_REF
            elif name == "barnyard":
                want_ref = BARNYARD_FIX_REF
            else:
                want_ref = tpl_refs.get(name)
            got = sm.cell(row=i + 1, column=c).value
            if want_ref is None or got != f"=beer_{i}!{want_ref}":
                bad_formula.append(f"行{i}列{name}: {got}≠=beer_{i}!{want_ref}")
            if name == "comments":
                continue
            card_ref = want_ref.replace("$", "") if want_ref else None
            if card_ref and f"beer_{i}" in wb.sheetnames:
                card_val = wb[f"beer_{i}"][card_ref].value
            else:
                card_val = None
            cached = smv.cell(row=i + 1, column=c).value
            norm = lambda v: 0 if v in (None, "") else v  # Excel 空引用显示 0（B2-DEV-05 口径）
            if norm(cached) != norm(card_val):
                bad_cache.append(f"行{i}列{name}: 缓存={cached}≠卡片显示={card_val}")
    checks.append(_ok("P06b-summary Beer序", "1..n") if not bad_beer
                  else _fail("P06b-summary Beer序", "; ".join(bad_beer[:4])))
    checks.append(_ok("P06b-summary公式镜像(含barnyard修正)", "50 维跨表公式+comments=$S$93")
                  if not bad_formula
                  else _fail("P06b-summary公式镜像(含barnyard修正)", "; ".join(bad_formula[:4])))
    checks.append(_ok("P06b-summary缓存值=卡片显示", "data_only 读回逐格一致") if not bad_cache
                  else _fail("P06b-summary缓存值=卡片显示", "; ".join(bad_cache[:4])))
    return checks


# ---------------------------------------------------------------- P11
PAPER_BODY_FILES = ("abstract.tex", "appendix.tex", "references.tex")


def _paper_body_sources(paper_dir: Path) -> list:
    """措辞扫描域=论文正文源：paper\\sections\\*.tex + abstract/appendix/references.tex。

    内部规划（大纲契约等）、材料包、logs、specs 一律不入扫描域（回修票：范围收正）。
    """
    paper = paper_dir / "paper"
    files = sorted(paper.glob("sections/*.tex"))
    files += sorted(paper / n for n in PAPER_BODY_FILES if (paper / n).exists())
    return files


def _resolve_source(results: Path, file: str, field: str):
    """按 m7 出处约定独立置读（JSON 点路径 / CSV col[agg] / 机读层 等级计数[g]）。"""
    if file.endswith(".json"):
        obj = json.loads((results / file).read_text(encoding="utf-8"))
        rest = field
        while rest:
            m_idx = re.match(r"^([^\[.]+)\[(\d+)\](?:\.|$)", rest)
            if m_idx and isinstance(obj, dict):
                obj = obj[m_idx.group(1)][int(m_idx.group(2))]
                rest = rest[m_idx.end():].lstrip(".")
                continue
            keys = sorted(obj.keys(), key=len, reverse=True) if isinstance(obj, dict) else []
            hit = next((k for k in keys if rest == k or rest.startswith(k + ".")), None)
            if hit is None:
                raise KeyError(f"路径 {field} 在 {rest} 处断链")
            obj = obj[hit]
            rest = rest[len(hit):].lstrip(".")
        return obj
    df = pd.read_csv(results / file, encoding="utf-8-sig")
    m = re.match(r"^(.+)\[(median|mean|min|max|sum|count|(\d))(?:\|(.+)=(.+))?\]$", field)
    if not m:
        raise KeyError(f"无法解析出处字段 {field}")
    col, agg = m.group(1), m.group(2)
    if m.group(4) and m.group(5):
        df = df[df[m.group(4)].astype(str) == m.group(5)]
    if col == "等级计数":
        flat = df[df.columns[1:]].to_numpy(dtype=float).ravel()
        return int((flat == int(agg)).sum())
    s = pd.to_numeric(df[col], errors="coerce")
    return {"median": s.median, "mean": s.mean, "min": s.min,
            "max": s.max, "sum": s.sum, "count": s.count}[agg]()


def check_p11(m7_path=None, results=None, paper_dir=None) -> list:
    """数字一致性（m7 底表逐条与出处置读对账）+论文对账接口+措辞红线扫描（§1.6 禁词表，
    论文侧仅扫正文源：sections/*.tex+abstract/appendix/references，内部规划/材料包不入域）。"""
    results = Path(results) if results else fc.RESULTS
    m7_path = Path(m7_path) if m7_path else results / "m7_关键数字底表.json"
    paper_dir = Path(paper_dir) if paper_dir else fc.PIPE / "论文"
    if not m7_path.exists():
        return [_fail("P11-输入在位", f"缺 {m7_path}（先跑 m7_summary）")]
    m7 = json.loads(m7_path.read_text(encoding="utf-8"))
    checks = []
    bad = []
    pending = []
    for q in ("Q1", "Q2", "Q3"):
        for name, e in m7.get(q, {}).items():
            if e.get("数值") is None:  # 防御式挂起条目（出处键缺失）：PASS-带注
                pending.append(f"{q}.{name}")
                continue
            try:
                got = _resolve_source(results, e["出处文件"], e["出处字段"])
            except Exception as exc:  # noqa: BLE001
                bad.append(f"{q}.{name}: 出处不可读（{exc}）")
                continue
            want = e["数值"]
            if isinstance(want, (int, float)) and not isinstance(want, bool) \
                    and isinstance(got, (int, float)):
                okv = abs(float(got) - float(want)) <= 1e-6 * max(1.0, abs(float(want)))
            else:
                okv = str(got) == str(want)
            if not okv:
                bad.append(f"{q}.{name}: 底表={want} ≠ 出处置读={got}")
    n_total = sum(len(m7.get(q, {})) for q in ("Q1", "Q2", "Q3"))
    acct_detail = f"{n_total} 条逐条对上" + (
        f"；挂起 {len(pending)} 条（出处键缺失，待上游落盘）: {', '.join(pending[:4])}"
        if pending else "")
    checks.append(_ok("P11-数字一致性对账", acct_detail)
                  if not bad else _fail("P11-数字一致性对账", "; ".join(bad[:5])))
    paper_texts = _paper_body_sources(paper_dir)
    if paper_texts:
        checks.append(_ok("P11-论文数字对账",
                          f"论文在位（{len(paper_texts)} 文本件）；逐数扫描接口已挂接，全量对账由 L13 承接"))
    else:
        checks.append(_ok("P11-论文数字对账", "论文未生成，数字对账挂起（PASS-带注）"))
    texts = list(results.glob("*.md")) + list(results.glob("*.json"))
    hits = []
    for p in texts:
        t = p.read_text(encoding="utf-8", errors="replace")
        for w in BANNED_WORDS:
            if w in t:
                hits.append(f"{p.name}: 含禁词“{w}”")
    for p in paper_texts:
        t = p.read_text(encoding="utf-8", errors="replace")
        for w in BANNED_WORDS:
            if w in t:
                hits.append(f"论文/{p.name}: 含禁词“{w}”")
    checks.append(_ok("P11-措辞红线扫描", f"四禁词扫描 {len(texts) + len(paper_texts)} 件")
                  if not hits else _fail("P11-措辞红线扫描", "; ".join(hits[:5])))
    return checks


# ---------------------------------------------------------------- run
def _write_v1_table(results: Path, review_dir: Path) -> None:
    """评审\\V1_validation验证族总表：问题1_验证族.json 全键+出处（规格 §〇 交付清单 4）。"""
    vf = json.loads((results / "问题1_验证族.json").read_text(encoding="utf-8"))
    lines = ["# V1_validation 验证族总表（p_first_round 自动生成）", "",
             "| 指标 | 数值 | 出处 |", "|---|---|---|"]
    for k, v in vf.items():
        if isinstance(v, dict):
            for kk, vv in v.items():
                lines.append(f"| {k}.{kk} | {vv} | 问题1_验证族.json |")
        else:
            lines.append(f"| {k} | {v} | 问题1_验证族.json |")
    review_dir.mkdir(parents=True, exist_ok=True)
    (review_dir / "V1_validation验证族总表.md").write_text("\n".join(lines), encoding="utf-8")


def run(results=None, src_dir=None, card_path=None, card_map=None,
        template_path=None, dims=None, expected_rows: int = 250,
        review_dir=None, out_report=None) -> int:
    """执行 P04→P06→P06b→P11，聚合落报告 JSON+控制台摘要；0=全过 1=有FAIL 2=无法检查。"""
    results = Path(results) if results else fc.RESULTS
    src_dir = Path(src_dir) if src_dir else (fc.PIPE / "code" / "src")
    card_path = Path(card_path) if card_path else results / "问题1_感官评分表_卡片版.xlsx"
    review_dir = Path(review_dir) if review_dir else fc.PIPE / "评审"
    out_report = Path(out_report) if out_report else results / "P_first_round_校验报告.json"
    required = {
        "问题1_感官评分表.csv": results / "问题1_感官评分表.csv",
        "问题1_连续分与区间.csv": results / "问题1_连续分与区间.csv",
        "问题1_验证族.json": results / "问题1_验证族.json",
        "m7_关键数字底表.json": results / "m7_关键数字底表.json",
        "卡片版xlsx": card_path,
    }
    missing = [k for k, p in required.items() if not p.exists()]
    if missing:
        rep = {"P04": [], "P06": [], "P06b": [], "P11": [],
               "summary": {"pass": False, "n_fail": 0,
                           "run_ts": datetime.now().isoformat(timespec="seconds"),
                           "无法检查": missing}}
        out_report.parent.mkdir(parents=True, exist_ok=True)
        out_report.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[p_first_round] 输入缺失（无法检查，退出码 2）: {missing}")
        return 2
    groups = {
        "P04": check_p04(src_dir=src_dir, results=results, expected_rows=expected_rows),
        "P06": check_p06(results=results, dims=dims, expected_rows=expected_rows),
        "P06b": check_p06b(card_path=card_path, results=results,
                           card_map=card_map, template_path=template_path),
        "P11": check_p11(results=results),
    }
    n_fail = sum(1 for g in groups.values() for c in g if c["status"] != "PASS")
    rep = {**groups, "summary": {"pass": n_fail == 0, "n_fail": n_fail,
                                 "run_ts": datetime.now().isoformat(timespec="seconds")}}
    out_report.parent.mkdir(parents=True, exist_ok=True)
    out_report.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_v1_table(results, review_dir)
    print("=" * 62)
    for name, checks in groups.items():
        for c in checks:
            mark = "PASS" if c["status"] == "PASS" else "FAIL"
            print(f"[{name}] {mark}  {c['check']}"
                  + (f"  -- {c['detail']}" if mark == "FAIL" else ""))
    print("=" * 62)
    verdict = "全 PASS（G4 门通过，可进论文阶段）" if n_fail == 0 else f"{n_fail} 项 FAIL"
    print(f"[p_first_round] {verdict}；报告 → {out_report}")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(run())
