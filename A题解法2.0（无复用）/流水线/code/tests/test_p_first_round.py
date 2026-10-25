# -*- coding: utf-8 -*-
"""MOD-08 §六 测试 seam：p_first_round 校验器（用已知好/坏件夹具测判定力）。

T30：check_p06（机读/区间层）/check_p04（红线代码扫描+产物断言）。
T31：check_p06b（卡片版逐格）/check_p11+run 聚合+退出码。
"""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
for p in (str(SRC), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import fixtures_results as fx  # noqa: E402

DIMS3 = ["A_malt_all", "bitternes", "overall"]


def _write_p06_pair(results, dims=DIMS3, n=3, grade_override=None,
                    swap_interval=False, note_override=None):
    """现场构造机读/区间层夹具（好件默认；坏件按开关注入）。"""
    import numpy as np
    import pandas as pd
    results = Path(results)
    results.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2370)
    grades = rng.integers(0, 7, (n, len(dims)))
    if grade_override is not None:
        grades[0, 0] = grade_override
    machine = pd.DataFrame(grades, columns=dims)
    machine.insert(0, "beer", [f"b{i}" for i in range(1, n + 1)])
    fx.write_csv(machine, results / "问题1_感官评分表.csv")
    interval = pd.DataFrame({"beer": machine["beer"]})
    for d in dims:
        s = np.round(rng.uniform(0, 6, n), 3)
        lo = np.clip(np.floor(s), 0, 6).astype(int)
        hi = np.clip(np.ceil(s + 0.4), 0, 6).astype(int)
        if swap_interval:
            lo, hi = hi.copy(), lo.copy()  # 坏件：区间倒序
        interval[f"{d}_s"] = s
        interval[f"{d}_ci_lo"] = lo
        interval[f"{d}_ci_hi"] = hi
    for a in ("A_acetaldehyde", "F_acetaldehyde"):
        s = np.round(rng.uniform(0, 6, n), 3)
        interval[f"{a}_等级"] = np.clip(np.round(s), 0, 6).astype(int)
        interval[f"{a}_s"] = s
        interval[f"{a}_ci_lo"] = np.clip(np.floor(s), 0, 6).astype(int)
        interval[f"{a}_ci_hi"] = np.clip(np.ceil(s), 0, 6).astype(int)
        interval[f"{a}_note"] = note_override if note_override else fx.APPENDIX_NOTE
    fx.write_csv(interval, results / "问题1_连续分与区间.csv")
    return machine, interval


def _write_p04_src(src_dir, good=True):
    src = Path(src_dir)
    src.mkdir(parents=True, exist_ok=True)
    header = (
        '# 检出限删失保留：-1.824 为检出限指纹（实测 -1.817819），非异常值，保留不删\n'
        '# 插补政策在场：缺失=风格组内中位数插补（兜底全列中位数）\n'
    )
    if good:
        (src / "fake_q1.py").write_text(
            header + "X = group_median_impute(df)  # 组内中位数插补\n", encoding="utf-8")
    else:
        (src / "fake_q1.py").write_text(
            header + "clean = df.drop(index=[3, 7])  # 行删除\n"
                     "d2 = raw.dropna()\n", encoding="utf-8")
    return src


class T30P06(unittest.TestCase):
    """T30 P06：机读层 250×51/整数 0–6/区间层 161 列/区间序/附录标注值域（R15）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="p06_t30_"))

    def _check(self, results, dims=DIMS3, n=3):
        import p_first_round as pfr
        return pfr.check_p06(results=results, dims=dims, expected_rows=n)

    def test_golden_pass(self):
        results = self.tmp / "good"
        _write_p06_pair(results)
        checks = self._check(results)
        fails = [c for c in checks if c["status"] != "PASS"]
        self.assertEqual(fails, [], f"好件不应 FAIL: {fails}")

    def test_grade_out_of_domain_fails(self):
        results = self.tmp / "grade7"
        _write_p06_pair(results, grade_override=7)
        checks = self._check(results)
        self.assertTrue(any("0-6" in c["check"] or "等级" in c["check"]
                            for c in checks if c["status"] == "FAIL"))

    def test_interval_order_fails(self):
        results = self.tmp / "swap"
        _write_p06_pair(results, swap_interval=True)
        checks = self._check(results)
        self.assertTrue(any("区间序" in c["check"] for c in checks if c["status"] == "FAIL"))

    def test_appendix_note_fails(self):
        results = self.tmp / "note"
        _write_p06_pair(results, note_override="随便写的标注")
        checks = self._check(results)
        self.assertTrue(any("标注" in c["check"] for c in checks if c["status"] == "FAIL"))

    def test_wrong_dim_names_fails(self):
        import pandas as pd
        results = self.tmp / "dims"
        _write_p06_pair(results)
        m = fx.read_csv(results / "问题1_感官评分表.csv")
        m = m.rename(columns={DIMS3[0]: "错误维名"})
        fx.write_csv(m, results / "问题1_感官评分表.csv")
        checks = self._check(results)
        self.assertTrue(any("规范名" in c["check"] for c in checks if c["status"] == "FAIL"))

    def test_row_count_fails(self):
        import pandas as pd
        results = self.tmp / "rows"
        _write_p06_pair(results, n=3)
        m = fx.read_csv(results / "问题1_感官评分表.csv")
        fx.write_csv(m.iloc[:-1], results / "问题1_感官评分表.csv")
        checks = self._check(results)
        self.assertTrue(any("行数" in c["check"] for c in checks if c["status"] == "FAIL"))


class T30P04(unittest.TestCase):
    """T30 P04：代码扫描（drop/dropna/分位过滤）+政策在场锚点+产物断言（250 行/无 NaN/无 palate 泄漏）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="p04_t30_"))

    def _results(self, n=3, leak_palate=False, nan_internal=False):
        results = self.tmp / f"res_{n}_{leak_palate}_{nan_internal}"
        fx.write_q1_results(results, n_beers=n, dims=DIMS3)
        if leak_palate:
            import pandas as pd
            m = fx.read_csv(results / "问题1_内部_三列组.csv")
            m["palate_acetaldehyde"] = 1
            fx.write_csv(m, results / "问题1_内部_三列组.csv")
        if nan_internal:
            import pandas as pd
            it = fx.read_csv(results / "问题1_内部_三列组.csv")
            it.loc[0, it.columns[1]] = float("nan")
            fx.write_csv(it, results / "问题1_内部_三列组.csv")
        return results

    def test_golden_pass(self):
        import p_first_round as pfr
        src = _write_p04_src(self.tmp / "src_good", good=True)
        results = self._results()
        checks = pfr.check_p04(src_dir=src, results=results, expected_rows=3)
        fails = [c for c in checks if c["status"] != "PASS"]
        self.assertEqual(fails, [], f"好件不应 FAIL: {fails}")

    def test_source_with_drop_disclosed_not_failed(self):
        """D9 终裁2：辅助清洗 drop/dropna 入披露清单（PASS+detail），不作 FAIL；
        样本行删除由产物行数断言硬门拦截（见 test_product_*）。"""
        import p_first_round as pfr
        src = _write_p04_src(self.tmp / "src_bad", good=False)
        results = self._results()
        checks = pfr.check_p04(src_dir=src, results=results, expected_rows=3)
        self.assertFalse([c for c in checks if c["status"] == "FAIL"],
                         "辅助清洗不应 FAIL")
        disc = [c for c in checks if "披露清单" in c["check"]]
        self.assertEqual(len(disc), 1)
        self.assertIn("fake_q1.py", disc[0]["detail"])
        self.assertIn("dropna", disc[0]["detail"])
        self.assertIn("行删除.drop", disc[0]["detail"])

    def test_missing_policy_anchor_fails(self):
        import p_first_round as pfr
        src = self.tmp / "src_nopolicy"
        src.mkdir()
        (src / "fake.py").write_text("X = df + 1\n", encoding="utf-8")  # 无检出限/插补锚点
        results = self._results()
        checks = pfr.check_p04(src_dir=src, results=results, expected_rows=3)
        fails = [c["check"] for c in checks if c["status"] == "FAIL"]
        self.assertTrue(any("检出限" in f for f in fails), fails)
        self.assertTrue(any("插补" in f for f in fails), fails)

    def test_product_row_count_and_palate_leak_and_nan_fail(self):
        import p_first_round as pfr
        src = _write_p04_src(self.tmp / "src_good2", good=True)
        results = self._results(n=3, leak_palate=True, nan_internal=True)
        checks = pfr.check_p04(src_dir=src, results=results, expected_rows=250)
        fails = [c["check"] for c in checks if c["status"] == "FAIL"]
        self.assertTrue(any("250" in f for f in fails), fails)
        self.assertTrue(any("palate" in f for f in fails), fails)
        self.assertTrue(any("NaN" in f for f in fails), fails)


# ---------------------------------------------------------------- T31
import openpyxl  # noqa: E402
from openpyxl.comments import Comment  # noqa: E402

MINI_MAP = [  # (块,行号,归一维度名,行类型,显示格列)
    ("Aroma", 7, "A_malt_all", "强度", "Q"),
    ("Aroma", 10, "A_malt_grain", "子项", "Q"),
    ("Aroma", 45, "A_acetaldehyde", "强度", "Q"),
    ("Aroma", 50, "body", "强度", "Q"),
    ("Flavour", 7, "F_malt_all", "强度", "AG"),
    ("Flavour", 10, "F_malt_grain", "子项", "AG"),
    ("Flavour", 45, "F_acetaldehyde", "强度", "AG"),
    ("Flavour", 90, "barnyard", "强度", "AG"),
]
MINI_DIMS = [m[2] for m in MINI_MAP if m[3] != "强度" or m[2] not in
             ("A_acetaldehyde", "F_acetaldehyde")]
MINI_MACHINE_DIMS = [m[2] for m in MINI_MAP
                     if m[2] not in ("A_acetaldehyde", "F_acetaldehyde")]
SCALE = {"Q": list("CEGIKMO"), "AG": list("SUWYACE".replace("E", "A"))}  # 占位，下方按真实构造
SCALE_LEFT = ["C", "E", "G", "I", "K", "M", "O"]      # 0..6
SCALE_RIGHT = ["S", "U", "W", "Y", "AA", "AC", "AE"]  # 0..6
MARKER_COL = {"Q": "C", "AG": "S"}


def _father(dim):
    """子项父维=同族 _all（A_malt_grain→A_malt_all）。"""
    parts = dim.split("_")
    return f"{parts[0]}_{parts[1]}_all"


def _grades_mini(seed=2380, n=2):
    import numpy as np
    rng = np.random.default_rng(seed)
    return {d: int(v) for d, v in zip(MINI_MACHINE_DIMS, rng.integers(0, 7, len(MINI_MACHINE_DIMS)))}


def _appendix_grades(seed=2381):
    import numpy as np
    rng = np.random.default_rng(seed)
    return {a: int(v) for a, v in zip(("A_acetaldehyde", "F_acetaldehyde"),
                                      rng.integers(0, 7, 2))}


def build_card_book(path, machine, interval, errors=None, n_cards=2):
    """现场构造迷你卡片簿（beer_1..n + summary，含公式与缓存注入）。errors 注入坏件。"""
    errors = errors or {}
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    grades_by_beer = {}
    for n in range(1, n_cards + 1):
        ws = wb.create_sheet(f"beer_{n}")
        ws["B1"] = "Date"
        ws["B3"] = "Name:"
        ws["R3"] = "Beer#:"
        ws["S3"] = errors.get("s3", (None, None))[1] if errors.get("s3", (None, None))[0] == n else n
        row_g = {d: int(machine.iloc[n - 1][d]) for d in MINI_MACHINE_DIMS}
        app_g = {a: int(interval.iloc[n - 1][f"{a}_等级"])
                 for a in ("A_acetaldehyde", "F_acetaldehyde")}
        grades_by_beer[n] = (row_g, app_g)
        for blk, rownum, dim, rtype, disp in MINI_MAP:
            grade = app_g[dim] if dim in app_g else row_g[dim]
            scale = SCALE_LEFT if disp == "Q" else SCALE_RIGHT
            if rtype == "强度":
                if grade >= 1:
                    tick_col = scale[grade]
                    if errors.get("wrong_tick") == (n, dim):
                        tick_col = scale[(grade + 1) % 7]
                    ws[f"{tick_col}{rownum}"] = "x"
                    if errors.get("tick_zero") == (n, dim):
                        ws[f"{scale[0]}{rownum}"] = "x"  # 坏件：0 格多勾
                elif errors.get("tick_zero") == (n, dim):
                    ws[f"{scale[0]}{rownum}"] = "x"  # 坏件：0 分勾 0 格
                ws[f"{disp}{rownum}"] = grade
                if dim in app_g:
                    ws[f"{disp}{rownum}"].comment = Comment(fx.APPENDIX_NOTE, "P06b")
            else:
                appeared = grade >= 1
                want = appeared
                if errors.get("subitem_marker") == (n, dim):
                    want = not appeared
                mc = MARKER_COL[disp]
                if want:
                    ws[f"{mc}{rownum}"] = "x"
                father = _father(dim)
                f_grade = app_g[father] if father in app_g else row_g[father]
                ws[f"{disp}{rownum}"] = f_grade if appeared else None
    # summary
    sm = wb.create_sheet("summary")
    sm.cell(row=1, column=1, value="Beer")
    for j, (_, _, dim, _, _) in enumerate(MINI_MAP, start=2):
        sm.cell(row=1, column=j, value=dim)
    sm.cell(row=1, column=len(MINI_MAP) + 2, value="comments")
    for n in range(1, n_cards + 1):
        sm.cell(row=n + 1, column=1, value=n)
        for j, (_, rownum, dim, _, disp) in enumerate(MINI_MAP, start=2):
            ref_row = 90 if dim == "barnyard" else rownum  # barnyard 修正=$AG$90
            sm.cell(row=n + 1, column=j,
                    value=f"=beer_{n}!${disp}${ref_row}")
        sm.cell(row=n + 1, column=len(MINI_MAP) + 2, value=f"=beer_{n}!$S$93")
    if errors.get("missing_sheet") and n_cards >= 2:
        del wb["beer_2"]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    # 缓存注入：summary 各维公式格 <v>=卡片显示值（坏件 cache 可注错值）
    cache = {}
    real_cards = [n for n in range(1, n_cards + 1)
                  if f"beer_{n}" in wb.sheetnames]
    for n in real_cards:
        for j, (_, rownum, dim, _, disp) in enumerate(MINI_MAP, start=2):
            ref_row = 90 if dim == "barnyard" else rownum
            val = wb[f"beer_{n}"][f"{disp}{ref_row}"].value
            if errors.get("cache") and errors["cache"][:2] == (n, dim):
                val = errors["cache"][2]
            if errors.get("cache_none") and errors["cache_none"][:2] == (n, dim) and val is None:
                val = errors["cache_none"][2]  # 模拟 B2 对空引用注入缓存 0
            cache[(f"beer_{n}" if False else "summary",
                   openpyxl.utils.get_column_letter(j) + str(n + 1))] = val
    _inject_cache(path, cache)
    return path


def _inject_cache(xlsx_path, cache):
    """XML 缓存注入：公式格 </f> 后插 <v>（B 包 inject_xml_cache 同判据的夹具侧实现）。"""
    import re
    import zipfile
    src = zipfile.ZipFile(xlsx_path, "r")
    entries = {n: src.read(n) for n in src.namelist()}
    src.close()
    # sheet 名→序：openpyxl 按创建顺序写 sheet1.xml..（夹具簿成立）
    wb_xml = entries["xl/workbook.xml"].decode("utf-8")
    order = re.findall(r'<sheet [^>]*?name="([^"]+)"[^>]*/>', wb_xml)
    by_sheet = {}
    for cell, val in cache.items():
        by_sheet.setdefault(cell[0], {})[cell[1]] = val
    for sheet_name, cells in by_sheet.items():
        idx = order.index(sheet_name) + 1
        key = f"xl/worksheets/sheet{idx}.xml"
        xml = entries[key].decode("utf-8")
        for ref, val in cells.items():
            if val is None:
                continue
            pat = re.compile(r'(<c r="%s"[^>]*>)(<f>[^<]*</f>)(?:<v></v>)?(</c>)' % ref)
            xml = pat.sub(lambda m: f"{m.group(1)}{m.group(2)}<v>{val}</v>{m.group(3)}", xml)
        entries[key] = xml.encode("utf-8")
    with zipfile.ZipFile(xlsx_path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in entries.items():
            z.writestr(n, data)


def _build_mini_template(path):
    """迷你 summary 模板：表头+一行公式（barnyard 故意错线 $AG$76，复刻真实模板）。"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "summary"
    ws.cell(row=1, column=1, value="Beer")
    for j, (_, rownum, dim, _, disp) in enumerate(MINI_MAP, start=2):
        ws.cell(row=1, column=j, value=dim)
    ws.cell(row=1, column=len(MINI_MAP) + 2, value="comments")
    for j, (_, rownum, dim, _, disp) in enumerate(MINI_MAP, start=2):
        ref_row = 76 if dim == "barnyard" else rownum  # 模板错线
        ws.cell(row=2, column=j, value=f"=beer_1!${disp}${ref_row}")
    ws.cell(row=2, column=len(MINI_MAP) + 2, value="=beer_1!$S$93")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def _mini_fixture(tmp, errors=None, n_cards=2):
    """整套迷你夹具：machine/interval/card xlsx/template/card_map。"""
    import numpy as np
    import pandas as pd
    results = Path(tmp) / "results"
    results.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2382)
    machine = pd.DataFrame(
        {d: rng.integers(0, 7, n_cards) for d in MINI_MACHINE_DIMS})
    machine.insert(0, "beer", [f"b{i}" for i in range(1, n_cards + 1)])
    fx.write_csv(machine, results / "问题1_感官评分表.csv")
    interval = pd.DataFrame({"beer": machine["beer"]})
    for d in MINI_MACHINE_DIMS:
        interval[f"{d}_s"] = machine[d].astype(float)
        interval[f"{d}_ci_lo"] = np.clip(machine[d] - 1, 0, 6)
        interval[f"{d}_ci_hi"] = np.clip(machine[d] + 1, 0, 6)
    for a in ("A_acetaldehyde", "F_acetaldehyde"):
        g = rng.integers(0, 7, n_cards)
        interval[f"{a}_等级"] = g
        interval[f"{a}_s"] = g.astype(float)
        interval[f"{a}_ci_lo"] = np.clip(g - 1, 0, 6)
        interval[f"{a}_ci_hi"] = np.clip(g + 1, 0, 6)
        interval[f"{a}_note"] = fx.APPENDIX_NOTE
    fx.write_csv(interval, results / "问题1_连续分与区间.csv")
    card_map = pd.DataFrame(MINI_MAP, columns=["块", "行号", "归一维度名", "行类型", "显示格列"])
    card = build_card_book(Path(tmp) / "card.xlsx", machine, interval,
                           errors=errors, n_cards=n_cards)
    template = _build_mini_template(Path(tmp) / "template_mini.xlsx")
    return results, card, template, card_map


class T31P06b(unittest.TestCase):
    """T31 P06b：251 sheet/Beer# 序列/52 显示格/勾位/子项标记/summary 公式镜像+缓存值。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="p06b_t31_"))

    def _check(self, errors=None):
        import p_first_round as pfr
        results, card, template, card_map = _mini_fixture(self.tmp / _nk(errors), errors=errors)
        return pfr.check_p06b(card_path=card, results=results,
                              card_map=card_map, template_path=template)

    def test_golden_pass(self):
        checks = self._check()
        fails = [c for c in checks if c["status"] != "PASS"]
        self.assertEqual(fails, [], f"好件不应 FAIL: {fails}")

    def test_wrong_tick_fails(self):
        checks = self._check({"wrong_tick": (1, "body")})
        self.assertTrue(any("勾位" in c["check"] for c in checks if c["status"] == "FAIL"))

    def test_zero_grade_ticked_fails(self):
        # 造一张 body=0 的卡（直接用错误注入：0 分勾 0 格）
        checks = self._check({"tick_zero": (1, "body")})
        self.assertTrue(any("勾位" in c["check"] for c in checks if c["status"] == "FAIL"))

    def test_subitem_marker_fails(self):
        checks = self._check({"subitem_marker": (2, "A_malt_grain")})
        self.assertTrue(any("子项" in c["check"] for c in checks if c["status"] == "FAIL"))

    def test_cache_value_fails(self):
        checks = self._check({"cache": (1, "body", 9)})
        self.assertTrue(any("缓存" in c["check"] for c in checks if c["status"] == "FAIL"))

    def test_cache_zero_vs_display_none_passes(self):
        """致命#4 回归：子项未出现格显示 None、B2 注入缓存 0 → 判等 PASS（Excel 空引用显示 0）。"""
        checks = self._check({"cache_none": (1, "A_malt_grain", 0)})
        cache_checks = [c for c in checks if "缓存" in c["check"]]
        self.assertTrue(cache_checks)
        self.assertTrue(all(c["status"] == "PASS" for c in cache_checks),
                        str(cache_checks))

    def test_missing_sheet_fails(self):
        checks = self._check({"missing_sheet": True})
        self.assertTrue(any("sheet" in c["check"].lower() for c in checks if c["status"] == "FAIL"))

    def test_barnyard_fix_enforced(self):
        """summary barnyard 列公式必须=$AG$90（模板错线 $AG$76 唯一修正）。"""
        import p_first_round as pfr
        results, card, template, card_map = _mini_fixture(self.tmp / "bf")
        checks = pfr.check_p06b(card_path=card, results=results,
                                card_map=card_map, template_path=template)
        self.assertTrue(all(c["status"] == "PASS" for c in checks
                            if "summary" in c["check"]))
        # 坏件：把 barnyard 公式改回模板错线
        import openpyxl
        wb = openpyxl.load_workbook(card)
        wb["summary"].cell(row=2, column=1 + 1 + MINI_MAP.index(
            [m for m in MINI_MAP if m[2] == "barnyard"][0]) - 1 + 1,
            value="=beer_1!$AG$76")
        wb.save(card)
        checks2 = pfr.check_p06b(card_path=card, results=results,
                                 card_map=card_map, template_path=template)
        self.assertTrue(any("summary" in c["check"] and "公式" in c["check"]
                            for c in checks2 if c["status"] == "FAIL"))


class T31P11Scope(unittest.TestCase):
    """T31 P11 措辞扫描域（回修票：P11 范围收正）。

    扫描域=论文正文源（论文\\paper\\sections\\*.tex + abstract/appendix/references.tex）；
    内部规划（大纲契约等）、材料包、logs、specs 一律不入域——它们含禁词不构成红线 FAIL。
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="p11_scope_"))

    @staticmethod
    def _results(tmp):
        results = Path(tmp) / "results"
        results.mkdir(parents=True, exist_ok=True)
        fx.write_json({"Q1": {}, "Q2": {}, "Q3": {}},
                      results / "m7_关键数字底表.json")
        return results

    @staticmethod
    def _paper(tmp, banned_in=None):
        paper_dir = Path(tmp) / "论文"
        body = paper_dir / "paper"
        (body / "sections").mkdir(parents=True, exist_ok=True)
        (body / "abstract.tex").write_text("摘要正文", encoding="utf-8")
        (body / "appendix.tex").write_text("附录正文", encoding="utf-8")
        (body / "references.tex").write_text("参考文献正文", encoding="utf-8")
        (body / "sections" / "sec1.tex").write_text("正文第一章", encoding="utf-8")
        # 内部规划/材料包文档（含禁词）——不入扫描域
        (paper_dir / "大纲契约.md").write_text(
            "内部规划：措辞红线自查（赛题错误/题目错误 示例）", encoding="utf-8")
        mat = paper_dir / "材料包"
        mat.mkdir(exist_ok=True)
        (mat / "表述规则核对单.md").write_text("核对单：禁词示例 不实", encoding="utf-8")
        if banned_in == "sections":
            (body / "sections" / "sec2.tex").write_text(
                "此处出现禁词：赛题错误", encoding="utf-8")
        if banned_in == "abstract":
            (body / "abstract.tex").write_text("摘要出现禁词：不实", encoding="utf-8")
        return paper_dir

    def _scan_check(self, paper_dir, results):
        import p_first_round as pfr
        checks = pfr.check_p11(results=results, paper_dir=paper_dir)
        return next(c for c in checks if c["check"] == "P11-措辞红线扫描")

    def test_internal_planning_docs_out_of_scan_domain(self):
        """内部规划/材料包含禁词不入域：措辞红线扫描仍 PASS。"""
        check = self._scan_check(self._paper(self.tmp), self._results(self.tmp))
        self.assertEqual(check["status"], "PASS",
                         f"内部文档不应入扫描域: {check}")

    def test_paper_body_sections_in_scan_domain(self):
        """正文 sections/*.tex 含禁词必须 FAIL 并点名文件。"""
        paper = self._paper(self.tmp / "in_sec", banned_in="sections")
        check = self._scan_check(paper, self._results(self.tmp / "in_sec"))
        self.assertEqual(check["status"], "FAIL")
        self.assertIn("sec2.tex", check["detail"])
        self.assertIn("赛题错误", check["detail"])

    def test_paper_abstract_in_scan_domain(self):
        """正文 abstract.tex 属扫描域：含禁词 FAIL。"""
        paper = self._paper(self.tmp / "in_abs", banned_in="abstract")
        check = self._scan_check(paper, self._results(self.tmp / "in_abs"))
        self.assertEqual(check["status"], "FAIL")
        self.assertIn("abstract.tex", check["detail"])


class T31Run(unittest.TestCase):
    """T31 P11+run 聚合：黄金好件全 PASS 退出 0；坏件逐项 FAIL 退出 1；报告 JSON schema。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="run_t31_"))

    def _env(self, banned_word=None, m7_mismatch=False):
        """黄金环境：results（Q1/Q2/Q3+m7）+迷你卡片+合规 src。"""
        import m7_summary as m7
        results = self.tmp / ("results_" + _nk(banned_word) + str(m7_mismatch))
        fx.write_q1_results(results, n_beers=2, dims=MINI_MACHINE_DIMS)
        fx.write_q2_results(results)
        fx.write_q3_results(results)
        # 机读/区间层以迷你卡片同源夹具覆写（等级与卡片逐格一致）
        results2, card, template, card_map = _mini_fixture(self.tmp / ("cards_" + _nk(banned_word)))
        for f in ("问题1_感官评分表.csv", "问题1_连续分与区间.csv"):
            fx.write_csv(fx.read_csv(results2 / f), results / f)
        m7.run(results=results, out=results)
        if m7_mismatch:
            j = fx.read_json(results / "m7_关键数字底表.json")
            j["Q2"]["社区数"]["数值"] = 999  # 与 问题2_汇总.json 不符
            fx.write_json(j, results / "m7_关键数字底表.json")
        if banned_word:
            (results / "复盘.md").write_text("这里出现禁词：" + banned_word, encoding="utf-8")
        src = _write_p04_src(self.tmp / ("src_" + _nk(banned_word)), good=True)
        return results, card, template, card_map, src

    def test_golden_run_exit0_and_report_schema(self):
        import p_first_round as pfr
        results, card, template, card_map, src = self._env()
        code = pfr.run(results=results, src_dir=src, card_path=card,
                       card_map=card_map, template_path=template,
                       dims=MINI_MACHINE_DIMS, expected_rows=2,
                       review_dir=self.tmp / "评审", out_report=None)
        self.assertEqual(code, 0)
        rep = fx.read_json(results / "P_first_round_校验报告.json")
        for k in ("P04", "P06", "P06b", "P11", "summary"):
            self.assertIn(k, rep)
        self.assertTrue(rep["summary"]["pass"])
        self.assertEqual(rep["summary"]["n_fail"], 0)
        v1 = self.tmp / "评审" / "V1_validation验证族总表.md"
        self.assertTrue(v1.exists() and v1.stat().st_size > 0)

    def test_banned_word_exit1(self):
        import p_first_round as pfr
        for w in fx.__dict__.get("BANNED", ["赛题错误", "题目错误", "声明错误", "不实"]):
            results, card, template, card_map, src = self._env(banned_word=w)
            code = pfr.run(results=results, src_dir=src, card_path=card,
                           card_map=card_map, template_path=template,
                           dims=MINI_MACHINE_DIMS, expected_rows=2,
                           review_dir=self.tmp / "评审2", out_report=None)
            self.assertEqual(code, 1, f"禁词 {w} 应退出 1")
            rep = fx.read_json(results / "P_first_round_校验报告.json")
            self.assertFalse(rep["summary"]["pass"])

    def test_m7_mismatch_exit1(self):
        import p_first_round as pfr
        results, card, template, card_map, src = self._env(m7_mismatch=True)
        code = pfr.run(results=results, src_dir=src, card_path=card,
                       card_map=card_map, template_path=template,
                       dims=MINI_MACHINE_DIMS, expected_rows=2,
                       review_dir=self.tmp / "评审3", out_report=None)
        self.assertEqual(code, 1)
        rep = fx.read_json(results / "P_first_round_校验报告.json")
        self.assertTrue(any(c["status"] == "FAIL" for c in rep["P11"]))

    def test_missing_inputs_exit2(self):
        import p_first_round as pfr
        empty = self.tmp / "empty_results"
        empty.mkdir()
        code = pfr.run(results=empty, src_dir=self.tmp / "no_src",
                       card_path=self.tmp / "no_card.xlsx",
                       card_map=self.tmp / "no_map.csv",
                       template_path=self.tmp / "no_tpl.xlsx",
                       review_dir=self.tmp / "评审4", out_report=None)
        self.assertEqual(code, 2)


def _nk(obj) -> str:
    """临时目录名键（避免重复 setUp 覆盖）。"""
    import hashlib
    return hashlib.md5(repr(obj).encode("utf-8")).hexdigest()[:8]


if __name__ == "__main__":
    unittest.main()
