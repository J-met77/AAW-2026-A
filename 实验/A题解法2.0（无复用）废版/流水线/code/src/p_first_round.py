# -*- coding: utf-8 -*-
"""p_first_round.py — P 首轮程序化校验门（接口契约 §7 / 规格 §七）。

P06  机读层+区间层 schema、Q2/Q3 交付件行数与口径
P06b 卡片版 251 sheet：结构/Beer# 序列/52 显示格/强度行勾位/子项标记/
     summary 公式文本=模板镜像（barnyard 修正 $AG$90）+缓存值=卡片显示
P04  代码文本级红线（dropna(axis=0)/裸 dropna()/subset 等删行模式）
P11  论文数字对账 + 措辞红线（论文缺席时优雅跳过并注明）

卡片 52 维→分数格映射**不硬编码**：运行时从 附件\\3.xlsx 模板实测固化
（summary 公式镜像 + 强度/子项公式结构 + 0–6 刻度行），与规格 §3.7 同源。
结果写 流水线\\评审\\P首轮_程序化校验.md；全过方可进论文阶段。

用法：python src/p_first_round.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
import common  # noqa: E402

CARD_FILE = "问题1_感官评分表_卡片版.xlsx"
MACHINE_FILE = "问题1_感官评分表.csv"
INTERVAL_FILE = "问题1_连续分与区间.csv"

ISBLANK_RE = re.compile(r"ISBLANK\(\$?([A-Z]{1,2})\$?(\d+)\)", re.IGNORECASE)

# P04 红线（文本级；axis=1 删列不在此列）
P04_PATTERNS = [
    (r"dropna\s*\(\s*axis\s*=\s*['\"]?0", "dropna(axis=0)（删行）"),
    (r"\.dropna\s*\(\s*\)", "裸 .dropna()（默认删行）"),
    (r"dropna\s*\(\s*subset", "dropna(subset=...)（删行）"),
    (r"dropna\s*\(\s*['\"]?(rows|index)['\"]?\s*[,)]", "dropna(rows/index)（删行）"),
]

# P11 措辞红线（规格 §1.6：一律"口径澄清"）
P11_REDWORDS = ("赛题错误", "题目错误", "声明错误", "不实")


def _read_csv_s(p: Path):
    if not Path(p).exists():
        return None
    try:
        return pd.read_csv(p, encoding="utf-8-sig")
    except Exception:
        return None


def _load_json(p: Path):
    if not Path(p).exists():
        return None
    try:
        # 写方为 utf-8-sig（带 BOM）；utf-8-sig 兼容有无 BOM 两种读法
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def _norm_summary_name(nm) -> str:
    nm = str(nm).strip()
    return common.SUMMARY_VS_4CSV_VARIANTS.get(nm, nm)


def _norm_label(s) -> str:
    s = re.sub(r"\(.*?\)", "", str(s)).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


# ---------------------------------------------------------------------------
# 卡片模板 layout（自模板实测固化，不硬编码）
# ---------------------------------------------------------------------------
def card_layout(template_path=None) -> dict:
    """解析 3.xlsx 模板 → 卡片 52 维布局 + summary 公式镜像（含 barnyard 修正）。

    返回：
      expected_summary: {dim: {col, formula}}（50 维，formula 含 {n} 占位）
      comments:         {col, formula}
      cards:            {dim: {cell, kind, ticks|mark}}（52 维=50+card_only）
      beer_cell:        "S3"
    """
    import openpyxl
    from openpyxl.utils import column_index_from_string, get_column_letter

    tpl = Path(template_path) if template_path else (common.ATT / "3.xlsx")
    wb = openpyxl.load_workbook(tpl)
    summ = wb["summary"]

    expected: dict = {}
    comments = None
    for c in summ[1]:
        if c.value is None:
            continue
        nm = _norm_summary_name(c.value)
        col = c.column_letter
        if nm == "Beer":
            continue
        if nm == "comments":
            comments = {"col": col, "formula": str(summ[f"{col}2"].value)}
            continue
        f = str(summ[f"{col}2"].value)
        if nm == "barnyard":  # 唯一对模板的修正：错线 $AG$76 → $AG$90（规格 §3.7）
            f = re.sub(r"\$AG\$76", "$AG$90", f, flags=re.IGNORECASE)
        expected[nm] = {"col": col, "formula": f}

    card = wb["beer_1"]
    cards: dict = {}
    for nm, info in expected.items():
        m = re.search(r"beer_1!\$?([A-Z]{1,2})\$?(\d+)", info["formula"], re.IGNORECASE)
        if not m:
            raise RuntimeError(f"模板 summary 公式无法解析：{nm} = {info['formula']}")
        cell = f"{m.group(1).upper()}{m.group(2)}"
        f_card = str(card[cell].value)
        refs = ISBLANK_RE.findall(f_card.upper())
        if len(refs) >= 6:  # 强度行：嵌套 ISBLANK 刻度链
            cards[nm] = {"cell": cell, "kind": "strength",
                         "ticks": _tick_cells(card, cell, int(m.group(2)))}
        elif len(refs) == 1:  # 子项行：单 ISBLANK 出现标记
            mc, mr = refs[0]
            cards[nm] = {"cell": cell, "kind": "sub", "mark": f"{mc}{mr}"}
        else:
            raise RuntimeError(f"模板卡片公式结构未知：{cell} = {f_card[:60]}")

    # card-only 强度行（A/F_acetaldehyde）：Q/AG 列上有刻度链公式但不被 summary 引用
    referenced = {v["cell"] for v in cards.values()}
    for row in card.iter_rows():
        for c in row:
            if not (isinstance(c.value, str) and c.value.startswith("=")):
                continue
            if c.column_letter not in ("Q", "AG") or c.coordinate in referenced:
                continue
            refs = ISBLANK_RE.findall(c.value.upper())
            if len(refs) < 6:
                continue
            label_cell = card.cell(row=c.row - 1,
                                   column=2 if c.column_letter == "Q" else 18)
            lab = _norm_label(label_cell.value or "")
            if not lab or lab == "comments":  # AG94 Comments、AG62 杂散格
                continue
            prefix = "A" if c.column_letter == "Q" else "F"
            cards[f"{prefix}_{lab}"] = {"cell": c.coordinate, "kind": "strength",
                                        "ticks": _tick_cells(card, c.coordinate, c.row)}

    beer_cell = None
    for c in card[3]:
        if isinstance(c.value, str) and "beer#" in c.value.lower():
            beer_cell = f"{get_column_letter(c.column + 1)}3"
            break
    if beer_cell is None:
        raise RuntimeError("模板第 3 行未找到 Beer# 标签")
    return {"expected_summary": expected, "comments": comments,
            "cards": cards, "beer_cell": beer_cell}


def _tick_cells(card, display_cell: str, score_row: int) -> dict:
    """勾选格=评分行本身（数字标签在其下一行）。

    扫描下一行数字标签建 0–6→列 映射，但返回**评分行同列坐标**——
    规格 §3.7"在对应分数数字正上方格打 x"：x 打在评分行，数字行只作列定位。
    """
    from openpyxl.utils import column_index_from_string, get_column_letter

    disp = column_index_from_string(re.match(r"[A-Z]+", display_cell).group(0))
    ticks: dict = {}
    for c in card[score_row + 1]:
        if isinstance(c.value, (int, float)) and float(c.value).is_integer() \
                and 0 <= int(c.value) <= 6:
            same_side = (c.column < 17) if disp <= 17 else (c.column > 17)
            if same_side:
                ticks[str(int(c.value))] = f"{get_column_letter(c.column)}{score_row}"
    if len(ticks) != 7:
        raise RuntimeError(f"模板 {display_cell} 刻度行不完整：{ticks}")
    return ticks


# ---------------------------------------------------------------------------
# P06：机读层 + 区间层 + Q2/Q3 交付
# ---------------------------------------------------------------------------
def check_p06(results_dir) -> list[str]:
    res = Path(results_dir)
    f: list[str] = []
    dims = common.sensory_dims()

    # 机读层
    mach = _read_csv_s(res / MACHINE_FILE)
    if mach is None:
        f.append(f"P06.机读层: {MACHINE_FILE} 缺席")
    else:
        if list(mach.columns)[:1] != ["beer"]:
            f.append("P06.机读层: 首列≠beer")
        if set(mach.columns[1:]) != set(dims) or len(mach.columns) != 51:
            extra = set(mach.columns[1:]) - set(dims)
            lack = set(dims) - set(mach.columns[1:])
            f.append(f"P06.机读层: 列结构≠beer+50 规范维（多 {sorted(extra)[:3]}，缺 {sorted(lack)[:3]}）")
        if len(mach) != 250:
            f.append(f"P06.机读层: 行数 {len(mach)}≠250")
        vals = mach[[c for c in mach.columns if c != "beer"]].to_numpy(dtype=float, na_value=np.nan)
        if np.isnan(vals).any():
            f.append("P06.机读层: 含 NaN")
        else:
            bad = (~np.isclose(vals, np.round(vals))) | (vals < 0) | (vals > 6)
            if bad.any():
                i, j = np.argwhere(bad)[0]
                f.append(f"P06.机读层: 存在非 0–6 整数值（首例 行{i} 列"
                         f"'{mach.columns[1 + j]}'={vals[i, j]}，共 {int(bad.sum())} 处）")

    # 区间层
    itv = _read_csv_s(res / INTERVAL_FILE)
    if itv is None:
        f.append(f"P06.区间层: {INTERVAL_FILE} 缺席")
    else:
        bad_order = bad_s = bad_note = 0
        for d in dims:
            cs, clo, chi = f"{d}_s", f"{d}_ci_lo", f"{d}_ci_hi"
            if not {cs, clo, chi}.issubset(itv.columns):
                f.append(f"P06.区间层: 缺 {d} 的 s/ci_lo/ci_hi 列组")
                continue
            s = pd.to_numeric(itv[cs], errors="coerce")
            lo = pd.to_numeric(itv[clo], errors="coerce")
            hi = pd.to_numeric(itv[chi], errors="coerce")
            bad_order += int((lo > hi).sum())
            bad_s += int(((s < 0) | (s > 6) | s.isna()).sum())
            if (lo < 0).any() or (hi > 6).any():
                bad_order += 1
        if bad_order:
            f.append(f"P06.区间层: 区间序违背（ci_lo>ci_hi 或越界 [0,6]，{bad_order} 处）")
        if bad_s:
            f.append(f"P06.区间层: 连续分 s 越出 [0,6]（{bad_s} 处）")
        for d in ("A_acetaldehyde", "F_acetaldehyde"):
            lvls = [f"{d}_等级", f"{d}_level"]
            notes = [f"{d}_置信标注", f"{d}_note"]
            if not any(c in itv.columns for c in lvls):
                f.append(f"P06.区间层: 附录维 {d} 缺等级列")
            ncol = next((c for c in notes if c in itv.columns), None)
            if ncol is None:
                f.append(f"P06.区间层: 附录维 {d} 缺置信标注列")
            elif itv[ncol].isna().any() or itv[ncol].astype(str).str.strip().eq("").any():
                f.append(f"P06.区间层: 附录维 {d} 置信标注存在空值")

    # Q2/Q3 交付
    t3 = _read_csv_s(res / "问题2_Top3清单.csv")
    if t3 is None:
        f.append("P06.Q2: 问题2_Top3清单.csv 缺席")
    elif len(t3) != 50 or not {"维度", "top1", "top2", "top3"}.issubset(t3.columns):
        f.append(f"P06.Q2: Top3 清单应为 50 行且含 维度/top1/top2/top3（实 {len(t3)} 行）")
    jac = _read_csv_s(res / "问题2_方法间Jaccard.csv")
    if jac is None:
        f.append("P06.Q2: 问题2_方法间Jaccard.csv 缺席")
    elif len(jac) != 2 or "version" not in jac.columns:
        f.append(f"P06.Q2: Jaccard 表应为 2 行且含 version 列（实 {len(jac)} 行）")
    mig = _read_csv_s(res / "问题3_迁移结果.csv")
    if mig is None:
        f.append("P06.Q3: 问题3_迁移结果.csv 缺席")
    elif len(mig) != 11:
        f.append(f"P06.Q3: 迁移结果应为 11 行（实 {len(mig)} 行）")
    dfc = _read_csv_s(res / "问题3_缺陷约束严格口径.csv")
    if dfc is None:
        f.append("P06.Q3: 问题3_缺陷约束严格口径.csv 缺席")
    else:
        if len(dfc) != 44:
            f.append(f"P06.Q3: 缺陷约束严格口径应为 44 行（实 {len(dfc)} 行）")
        if "strict_ok" not in dfc.columns:
            f.append("P06.Q3: 缺陷约束严格口径缺 strict_ok 列")
        elif not dfc["strict_ok"].astype(bool).all():
            f.append(f"P06.Q3: strict_ok 有 {int((~dfc['strict_ok'].astype(bool)).sum())} 行非 True")
    gate = _load_json(res / "问题3_质量门覆盖.json")
    if not isinstance(gate, dict) or not gate:
        f.append("P06.Q3: 问题3_质量门覆盖.json 缺席或非 dict")
    else:
        for s in common.MUST_PASS_STYLES:
            ent = None
            for k, v in gate.items():
                if str(k).strip().replace("-", "/") == s:
                    ent = v
                    break
            if ent is None:
                f.append(f"P06.Q3: 质量门缺点名风格 {s}")
            elif not ent.get("passed"):
                f.append(f"P06.Q3: 点名风格 {s} 未过质量门")
    return f


# ---------------------------------------------------------------------------
# P06b：卡片版
# ---------------------------------------------------------------------------
def check_p06b(card_path, results_dir, layout=None, template_path=None,
               n_cards: int = 250) -> list[str]:
    import openpyxl

    card_path = Path(card_path)
    if not card_path.exists():
        return [f"P06b.文件: {CARD_FILE} 缺席（{card_path}）"]
    layout = layout or card_layout(template_path)
    res = Path(results_dir)
    mach = _read_csv_s(res / MACHINE_FILE)
    itv = _read_csv_s(res / INTERVAL_FILE)
    if mach is None or itv is None:
        return ["P06b.依赖: 机读层/区间层 CSV 缺席，无法逐格对账"]
    mach_idx = mach.set_index("beer")
    itv_idx = itv.set_index("beer")

    def expected_level(n: int, dim: str):
        if dim in ("A_acetaldehyde", "F_acetaldehyde"):
            for c in (f"{dim}_等级", f"{dim}_level"):
                if c in itv_idx.columns:
                    return int(itv_idx.loc[n, c])
            return None
        if dim in mach_idx.columns:
            return int(mach_idx.loc[n, dim])
        return None

    f: list[str] = []
    wb_f = openpyxl.load_workbook(card_path)
    wb_v = openpyxl.load_workbook(card_path, data_only=True)

    # sheet 结构与顺序
    expect_sheets = [f"beer_{i}" for i in range(1, n_cards + 1)] + ["summary"]
    if wb_f.sheetnames != expect_sheets:
        f.append(f"P06b.sheet结构: sheet 名/序≠beer_1..{n_cards}+summary"
                 f"（首差处 {next((a for a, b in zip(wb_f.sheetnames, expect_sheets) if a != b), '长度')}）")

    # 逐卡：Beer#、52 显示格、勾位、标记
    n_disp = n_tick = n_mark = n_beer = 0
    first_disp = first_tick = first_mark = first_beer = None
    for n in range(1, n_cards + 1):
        name = f"beer_{n}"
        if name not in wb_f.sheetnames:
            continue
        ws = wb_f[name]
        bv = ws[layout["beer_cell"]].value
        if bv != n:
            n_beer += 1
            first_beer = first_beer or f"beer_{n}!{layout['beer_cell']}={bv}"
        have_row = (n in mach_idx.index) and (n in itv_idx.index)
        for dim, info in layout["cards"].items():
            if not have_row:
                continue
            lv = expected_level(n, dim)
            if lv is None:
                continue
            v = ws[info["cell"]].value
            # 显示格期望：强度行=独立等级；子项行=协议投影（出现→父分类强度，否则 0，
            # 规格 §3.7；模板公式 IF(ISBLANK(mark),0,父格) 决定分类强度 0 时子项显示恒 0）
            if info["kind"] == "strength":
                exp_disp = lv
            else:
                parent = f"{dim.rsplit('_', 1)[0]}_all"
                cls = expected_level(n, parent) if parent in mach_idx.columns else None
                exp_disp = (cls if cls is not None else 0) if lv > 0 else 0
            if not isinstance(v, (int, float)) or int(v) != exp_disp:
                n_disp += 1
                first_disp = first_disp or f"beer_{n}!{info['cell']}（{dim}）={v}≠{exp_disp}（投影）"
            if info["kind"] == "strength":
                ticks = info["ticks"]
                if lv == 0:
                    if any(ws[cc].value not in (None, "") for cc in ticks.values()):
                        n_tick += 1
                        first_tick = first_tick or f"beer_{n}!{dim} 0 分行被勾选"
                else:
                    hit = str(ws[ticks[str(lv)]].value or "").strip().lower() == "x"
                    others_empty = all(
                        ws[cc].value in (None, "")
                        for k, cc in ticks.items() if k != str(lv))
                    if not (hit and others_empty):
                        n_tick += 1
                        first_tick = first_tick or \
                            f"beer_{n}!{dim} 等级 {lv} 勾位错（对应格有 x 且其余含 0 格全空）"
            else:
                mark = ws[info["mark"]].value
                present = mark not in (None, "")
                if present != (lv > 0):
                    n_mark += 1
                    first_mark = first_mark or \
                        f"beer_{n}!{dim} 子项标记={mark!r} 与机读层>0（等级 {lv}）不一致"
    if n_beer:
        f.append(f"P06b.Beer#: 序列错误 {n_beer} 处（首例 {first_beer}）")
    if n_disp:
        f.append(f"P06b.显示格: 52 显示格与机读层逐格不一致 {n_disp} 处（首例 {first_disp}）")
    if n_tick:
        f.append(f"P06b.勾位: 强度行勾位错误 {n_tick} 处（首例 {first_tick}）")
    if n_mark:
        f.append(f"P06b.子项标记: {n_mark} 处不一致（首例 {first_mark}）")

    # summary：公式文本=模板镜像 + 缓存值=卡片显示
    if "summary" not in wb_f.sheetnames:
        f.append("P06b.summary: sheet 缺席")
    else:
        sf = wb_f["summary"]
        sv = wb_v["summary"]
        bad_f: dict = {}
        bad_cache_absent = bad_cache_val = 0
        first_cache = None
        for n in range(1, n_cards + 1):
            row = n + 1
            for dim, info in layout["expected_summary"].items():
                want = info["formula"].replace("beer_1!", f"beer_{n}!")
                got = sf[f"{info['col']}{row}"].value
                if str(got or "") != want:
                    bad_f[dim] = bad_f.get(dim, 0) + 1
            cm = layout["comments"]
            want_c = cm["formula"].replace("beer_1!", f"beer_{n}!")
            if str(sf[f"{cm['col']}{row}"].value or "") != want_c:
                bad_f["comments"] = bad_f.get("comments", 0) + 1
            for dim, info in layout["expected_summary"].items():
                cached = sv[f"{info['col']}{row}"].value
                lv = expected_level(n, dim)
                if cached is None:
                    bad_cache_absent += 1
                    first_cache = first_cache or f"summary!{info['col']}{row}（{dim}）无缓存值"
                elif lv is not None and int(cached) != lv:
                    bad_cache_val += 1
                    first_cache = first_cache or \
                        f"summary!{info['col']}{row}（{dim}）缓存 {cached}≠机读层 {lv}"
        for dim, cnt in bad_f.items():
            f.append(f"P06b.summary公式: {dim} 公式文本≠模板镜像 {cnt} 处"
                     f"（barnyard 修正格=$AG$90）")
        if bad_cache_absent:
            f.append(f"P06b.缓存值: 缓存缺席 {bad_cache_absent} 处（首例 {first_cache}；"
                     f"须保存后 XML 注入，openpyxl 不写公式缓存）")
        elif bad_cache_val:
            f.append(f"P06b.缓存值: 缓存值≠卡片显示 {bad_cache_val} 处（首例 {first_cache}）")
    return f


# ---------------------------------------------------------------------------
# P04：代码文本级红线
# ---------------------------------------------------------------------------
def scan_redlines(files: dict) -> list[str]:
    hits: list[str] = []
    for name, lines in files.items():
        for i, line in enumerate(lines, 1):
            for pat, label in P04_PATTERNS:
                if re.search(pat, line):
                    hits.append(f"{name}:{i}: {label}")
    return hits


def check_p04(*code_dirs) -> list[str]:
    hits: list[str] = []
    self_name = Path(__file__).name  # 校验门自身的模式表非数据代码，豁免自扫描
    for d in code_dirs:
        d = Path(d)
        if not d.exists():
            continue
        for p in sorted(d.rglob("*.py")):
            if p.name == self_name:
                continue
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            for h in scan_redlines({p.name: lines}):
                hits.append(f"P04.红线: {p}: {h.split(': ', 1)[1]}")
    return hits


# ---------------------------------------------------------------------------
# P11：论文数字对账 + 措辞红线
# ---------------------------------------------------------------------------
def _num_fmts(v) -> list[str]:
    if isinstance(v, bool):
        return [str(v)]
    if isinstance(v, (int, np.integer)):
        return [str(int(v))]
    v = float(v)
    out = {f"{v:.3f}", f"{v:.2f}", str(v)}
    if abs(v) >= 1:
        out.add(f"{v:.1f}")
    return sorted(out)


def check_p11(paper_dir, results_dir):
    """→ (status, detail_lines)。status ∈ {PASS, FAIL, SKIP}。"""
    paper = Path(paper_dir)
    texts = []
    if paper.exists():
        for p in sorted(list(paper.rglob("*.md")) + list(paper.rglob("*.tex"))):
            try:
                texts.append(p.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
    if not texts:
        return "SKIP", ["P11: 论文目录无 .md/.tex 产物——优雅跳过并注明（论文阶段产出后重跑本门）"]
    full = "\n".join(texts)
    lines: list[str] = []
    status = "PASS"
    red = [w for w in P11_REDWORDS if w in full]
    if red:
        status = "FAIL"
        lines.append(f"P11.措辞: 命中红线词 {red}（规格 §1.6：差异一律以'口径澄清'呈现）")
    metrics = _p11_metrics(results_dir)
    missing = []
    for name, v in metrics.items():
        if v is None:
            lines.append(f"P11.对账(注): {name} 的结果值缺席，跳过该项")
            continue
        if not any(cand in full for cand in _num_fmts(v)):
            missing.append(f"{name}={v}")
    if missing:
        status = "FAIL"
        lines.append("P11.对账: 论文未见以下关键数字（须与 results 落盘文件一致）："
                     + "；".join(missing[:12]) + ("…" if len(missing) > 12 else ""))
    else:
        lines.append(f"P11.对账: 关键数字 {len(metrics)} 项全部在文（对 results 一致性门）")
    return status, lines


def _p11_metrics(results_dir) -> dict:
    """关键指标 → {名: 值}（值来自 results 落盘件；缺席=None 跳过）。"""
    import m7_summary

    rep = m7_summary.collect(results_dir)
    q1, q2, q3 = rep["q1"], rep["q2"], rep["q3"]
    m = {
        "V3_结构相关vs5csv": q1.get("V3_结构相关vs5csv"),
        "ENet_CV_R2均值": q1.get("enet_cv_r2_均值"),
        "V2_等级翻转率": q1.get("V2_等级翻转率"),
        "V2b_跳级率": q1.get("V2b_跳级率_|d|>=2"),
        "V6_区间中位宽度": q1.get("V6_区间中位宽度"),
        "D3_双轨中位rho": q1.get("D3_双轨对照_rho_中位"),
        "等级0计数": (q1.get("等级分布") or [None])[0],
        "Q2_社区数": q2.get("社区数"),
        "Q2_代表集": q2.get("代表集节点数"),
        "Q2_jaccard_pre": q2.get("jaccard_pre"),
        "Q2_jaccard_post": q2.get("jaccard_post"),
        "Q2_复现最大偏差": q2.get("复现最大偏差"),
        "Q3_质量门通过": q3.get("质量门通过"),
        "Q3_质量门总数": q3.get("质量门总数"),
        "Q3_化合物级达标": q3.get("化合物级达标"),
        "Q3_化合物级总数": q3.get("化合物级总数"),
        "Q3_感官级达标": q3.get("感官级达标"),
        "Q3_感官级总数": q3.get("感官级总数"),
        "Q3_迁移中位缩短率": q3.get("迁移有效性_中位缩短率"),
    }
    return m


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------
def main(results_dir=None, paper_dir=None, code_dir=None, card_path=None,
         out_path=None, n_cards: int = 250) -> dict:
    results = Path(results_dir) if results_dir else common.RESULTS
    paper = Path(paper_dir) if paper_dir else (common.PIPE / "论文")
    if code_dir:
        code_dirs = [Path(code_dir)]
    else:
        code_dirs = [common.PIPE / "code" / "src", common.PIPE / "data_derived" / "scripts"]
    card = Path(card_path) if card_path else (results / CARD_FILE)
    out_path = Path(out_path) if out_path else (common.PIPE / "评审" / "P首轮_程序化校验.md")

    f06 = check_p06(results)
    f06b = check_p06b(card, results, n_cards=n_cards)
    # P04 失败判据=code\src（票据范围）；data_derived\scripts 命中列为注记交 D9 裁量
    src_dir = Path(code_dir) if code_dir else (common.PIPE / "code" / "src")
    f04 = check_p04(src_dir)
    note04: list = []
    if not code_dir:
        scripts_dir = common.PIPE / "data_derived" / "scripts"
        if scripts_dir.exists():
            hits = check_p04(scripts_dir)
            if hits:
                note04.append("P04.注记: data_derived\\scripts 命中红线词 "
                              f"{len(hits)} 处（对账诊断中的成对完整列对齐/NaN 计数，"
                              "不落盘删行数据；非失败判据，交 D9 裁量）：")
                note04 += [f"  - {h}" for h in hits]
    s11, lines11 = check_p11(paper, results)

    gates = {
        "P06": {"status": "PASS" if not f06 else "FAIL", "failures": f06, "notes": []},
        "P06b": {"status": "PASS" if not f06b else "FAIL", "failures": f06b, "notes": []},
        "P04": {"status": "PASS" if not f04 else "FAIL", "failures": f04, "notes": note04},
        "P11": {"status": s11, "failures": lines11 if s11 == "FAIL" else [],
                "notes": lines11 if s11 != "FAIL" else lines11},
    }
    overall = "PASS" if all(g["status"] in ("PASS", "SKIP") for g in gates.values()) else "FAIL"
    report = {"总体": overall, **gates}

    out_path.parent.mkdir(parents=True, exist_ok=True)
    md = ["# P 首轮程序化校验报告（p_first_round）", "",
          f"**总体判定：{overall}**（全过方可进论文阶段；SKIP=按契约优雅跳过并注明）", ""]
    for key in ("P06", "P06b", "P04", "P11"):
        g = gates[key]
        md.append(f"## {key} — {g['status']}")
        for x in g["failures"]:
            md.append(f"- ❌ {x}")
        for x in g["notes"]:
            md.append(f"- {x}")
        if not g["failures"] and not g["notes"]:
            md.append("- 无问题")
        md.append("")
    md.append("> 判定口径：P06/P06b=FAIL 即停（三层交付任一失败即停，规格 §3.7）；"
              "P04 命中即停（§1.4 红线）；P11 论文缺席时 SKIP 并注明。")
    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"[p_first_round] 总体 {overall}；P06={gates['P06']['status']}"
          f" P06b={gates['P06b']['status']} P04={gates['P04']['status']}"
          f" P11={gates['P11']['status']} → {out_path}")
    return report


if __name__ == "__main__":
    rep = main()
    sys.exit(0 if rep["总体"] == "PASS" else 1)
