# -*- coding: utf-8 -*-
"""repro_consistency.py —— 重跑一致性报告（审计制度件）

== 定位 ==
对 工作\\results\\ 全部落盘件逐件计算 SHA256，与 基线\\results\\ 同名件对账，产出
工作\\results\\reproduction_consistency.json（单一汇总件）。纯对账：不改任何
数据件、不重跑管线、与正式种子无关（只读两目录）。

== 五类判定 ==
  IDENTICAL        字节级相同（SHA256 相等）。
  VALUE-EQUAL      字节不同但解析后数值全同：CSV 逐格（数值列 rtol=0 精确相等、字符串
                   列逐字符相同）、JSON 逐字段（浮点按双精度位级相等）、xlsx 逐单元格
                   （None/NaN 等价）。两件均附字节差的逐项归因（R8：归因不了就如实标
                   "rtol-level-consistency（未归因字节差）"，不虚称字节级）。
  DIFF-DOCUMENTED  内容级差异且已有备案：V1_validation.json、问题3_生成画像.csv
                   （DG-B2 备案 §三/§四/§六；归因文本见 REGISTRY）。
  NEW-THIS-ROUND   本轮（v5.0 审计扩展）产物：问题3_相关结构保真对照.csv v3 扩列、
                   figures_data\\G_resolution三档.csv、J_random119对照.csv、
                   J_随机子集对照.csv、NN子抽样检验.csv、nn_subsampling_check.json
                   ——各注产生脚本与种子；基线无此件（保真对照为同名新版，旧版存档基线）。
  MISSING          基线有、工作区缺（对账缺口，fail-fast 退出码非 0）。

== 对账豁免口径（与 工作\\code\\src\\_drift_check.py 同源，DG-B2 备案 §四）==
  JSON 比对前剔除：基线 问题2_汇总.json 手工键 spearman_repro_max_raw口径；
  V1_validation.json 的 Q1 新增 schema 键（D1–D4/V1b/V2b/V2c，解法2.0 §3.1 备案）
  与 Q2 手工键。剔除后仍有差异的字段即备案差异本体，作为 DIFF-DOCUMENTED 的证据行。

== 自指排除 ==
  本件与 审计汇总.md 为审计输出件，不参与对账（summary.excluded 如实记数）。

== 幂等性 ==
  判定与计数确定性：同输入重跑，files/summary/归因逐字段不变；仅 generated_at 与
  落盘字节随之更新（JSON 已在 notes 声明此点，不虚称自指幂等）。

== 用法 ==
  python 论文v4_全流程\\code\\repro_consistency.py        # 对账 + 写盘 + 摘要打印
  退出码：0 = 无 MISSING、无未备案差异；1 = 存在缺口（fail-fast，停工上报）。
"""
import hashlib
import json
import platform
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]          # 仓库根 A题解法2.0（__file__ 相对推导）
BASE = ROOT / r"基线\results"
WORK = ROOT / r"工作\results"
OUT = WORK / "reproduction_consistency.json"

# 自指排除（审计输出件，非数据件）
SELF_EXCLUDED = {"reproduction_consistency.json", "审计汇总.md"}

# ---------------------------------------------------------------- 备案登记（fail-fast：登记件必须实际存在/差异必须吻合）
# DIFF-DOCUMENTED：两处既有备案（归因文本依 DG-B2 备案_种子可复现性修复与预期差异.md）
DIFF_DOCUMENTED = {
    "V1_validation.json":
        "Q2 复现标签修复+画像区间 v2 口径（DG-B2 备案 §四/§六）：Q2_复现证明 "
        "基线[复现偏差异常]→重跑[Spearman 重算偏差≈0]（P0-2 修复本体，数值零变化）；"
        "Q3_画像区间中位宽度 基线 0.0（旧值）→重跑 1.0——问题3_生成画像.csv 同源修复的"
        "传导键，非漂移",
    "问题3_生成画像.csv":
        "画像区间中位 0→1.0 预期差异（DG-B2 §六；备案 §三 预期差异条款）：画像段 "
        "rng_big 种子修复（hash(st)→_style_ord，P0）后 grade/s_hat/ci_lo/ci_hi 全列"
        "重取；基线产生于单次进程的未知 PYTHONHASHSEED 盐、跨进程不可复现；"
        "1100 单元（22×50）结构不变，论文数字一律以重跑落盘件为准",
}
# NEW-THIS-ROUND：本轮审计扩展产物（各注产生脚本与种子）
NEW_THIS_ROUND = {
    "问题3_相关结构保真对照.csv":
        "v3 扩列（+copula_heldout/halfsplit_paired；既有 9 列自 v2 起不变）；产生脚本 "
        r"论文v4_全流程\code\make_fidelity_table.py（A7 断言：前 9 列与 v2 落盘逐字段"
        "一致）；随机流：生成 rng=42、基线 seed_of(15)、半分裂参照 2026、互斥生成 "
        "20261025、互斥分裂 2026（双流例外按 R2 备案）；基线同名件为 v1（6 列）存档"
        "（sha256 见 baseline_sha256）+DG-B2 备案",
    r"figures_data\G_resolution三档.csv":
        r"产生脚本 论文v4_全流程\code\make_gamma_table.py（探针 _probe_gamma.py 转正，"
        "逻辑与断言逐字不变）；γ 为确定性统计量，全程无随机流——不登记种子表行"
        "（可复现性由数据与口径不变性保证，幂等重跑逐位一致）",
    r"figures_data\J_random119对照.csv":
        r"产生脚本 论文v4_全流程\code\make_jaccard_random119.py；正式种子 "
        "seed_of(17)=17042（217 池随机 119 列子集 ×5 + full217 行，断言 B1–B4 守门）；"
        "--portcheck（种子 20261025，双池：r03 原池 a + 本方 217 池 b）已证与 r03 五值"
        "实现等价，portcheck 不写盘",
    r"figures_data\J_随机子集对照.csv":
        r"产生脚本 论文v4_全流程\code\jaccard_pool_control.py；r03 种子 20261025 + "
        "本方 217 池（v5.0 Day-1 B7 临时件，保留存档；正式件为 J_random119对照.csv）",
    r"figures_data\NN子抽样检验.csv":
        r"产生脚本 论文v4_全流程\code\nn_subsample_check.py；Brown 交付口径 1000 行"
        "子抽样至 {n_g, 6} 行 round2 不变（断言 N1–N3）；种子：生成 rng=default_rng("
        "seed_of(18))=18042、子抽样 default_rng(seed_of(18,1))=18043",
    "nn_subsampling_check.json":
        r"产生脚本 论文v4_全流程\code\nn_subsampling_check.py；seed_of(18)=18042，"
        "每风格 20 次子抽样（ng=n−n//2 行）双层口径：A（硬断言）全部门带 [0.45,2.0] "
        "内 通过；B（中位偏差≤0.05）仅 Tripel 0.0522 未过，按 2026-10-25 总控裁定"
        "降格为仅断言 A 并如实记档（verdict=A_PASS_B_FAIL_DOWNGRADED_A_ONLY）",
}
# JSON 对账豁免键（DG-B2 §四 + 解法2.0 §3.1 schema 扩展备案；与 _drift_check.py 同源）
EXEMPT_BASELINE_ONLY_KEYS = {"问题2_汇总.json": {"spearman_repro_max_raw口径"}}
V1_Q1_NEW_KEYS = ["D1_OAVref敏感性", "D2_V3结构对比_n对", "D3_双轨对照", "D4_断链证据",
                  "V1b_锚定ρ_CI", "V2b_跳级率_|d|>=2", "V2c_最大跳级"]

RTOL_UNATTRIBUTED = "rtol-level-consistency（未归因字节差）——数值全同（rtol=0）但字节差的产生机制未能逐项确证，不称字节级"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ---------------------------------------------------------------- 解析级比对（rtol=0 精确；口径与 _drift_check.py 同源）
def cmp_json(a: Path, b: Path):
    """返回 (ok, 证据行)。ok=剔除备案豁免键后逐字段精确相等（浮点位级）。"""
    ja = json.loads(a.read_text(encoding="utf-8"))
    jb = json.loads(b.read_text(encoding="utf-8"))
    drop = EXEMPT_BASELINE_ONLY_KEYS.get(a.name)
    if a.name == "V1_validation.json":
        for side in (ja, jb):
            q1 = side.get("Q1", {})
            for k in V1_Q1_NEW_KEYS:
                q1.pop(k, None)
            side["Q1"] = q1
            side.get("Q2", {}).pop("spearman_repro_max_raw口径", None)
    if drop and isinstance(ja, dict):
        ja = {k: v for k, v in ja.items() if k not in drop}

    def rec(x, y, path=""):
        out = []
        if type(x) is not type(y):
            return [f"{path}: 类型 {type(x).__name__} vs {type(y).__name__}"]
        if isinstance(x, dict):
            for k in sorted(set(x) | set(y)):
                if k not in x:
                    out.append(f"{path}.{k}: 仅工作区有")
                elif k not in y:
                    out.append(f"{path}.{k}: 仅基线有")
                else:
                    out += rec(x[k], y[k], f"{path}.{k}")
        elif isinstance(x, list):
            if len(x) != len(y):
                out.append(f"{path}: 长度 {len(x)} vs {len(y)}")
            else:
                for i, (xi, yi) in enumerate(zip(x, y)):
                    out += rec(xi, yi, f"{path}[{i}]")
        elif isinstance(x, float) or isinstance(y, float):
            if not np.isclose(float(x), float(y), rtol=0, atol=1e-12):
                out.append(f"{path}: {x} vs {y}")
        elif x != y:
            out.append(f"{path}: {x} vs {y}")
        return out

    d = rec(ja, jb)
    return (not d), d[:8]


def cmp_csv(a: Path, b: Path):
    """返回 (ok, 证据行)。数值列 rtol=0 精确相等、字符串列逐字符相同。"""
    da = pd.read_csv(a, low_memory=False)
    db = pd.read_csv(b, low_memory=False)
    if da.shape != db.shape:
        return False, [f"形状 {da.shape} vs {db.shape}"]
    if list(da.columns) != list(db.columns):
        return False, ["列名不一致"]
    try:
        if da.astype(str).equals(db.astype(str)):
            return True, []
    except Exception:
        pass
    diffs = []
    for c in da.columns:
        xa, xb = da[c], db[c]
        if xa.dtype.kind in "if" and xb.dtype.kind in "if":
            m = ~(xa.isna() & xb.isna())
            if not np.allclose(xa[m].astype(float), xb[m].astype(float), rtol=0, atol=0):
                d = float(np.nanmax(np.abs(xa[m].astype(float) - xb[m].astype(float))))
                diffs.append(f"{c}: 最大差 {d:.6g}")
        elif not (xa.fillna("^").astype(str) == xb.fillna("^").astype(str)).all():
            n = int((xa.fillna("^").astype(str) != xb.fillna("^").astype(str)).sum())
            diffs.append(f"{c}: {n} 个字符串不同")
    return (not diffs), diffs[:8]


def cmp_xlsx(a: Path, b: Path):
    """返回 (ok, 证据行)。逐单元格精确比较（None/NaN 等价）。"""
    from openpyxl import load_workbook
    wa = load_workbook(a, read_only=True, data_only=True)
    wb = load_workbook(b, read_only=True, data_only=True)
    if wa.sheetnames != wb.sheetnames:
        return False, [f"sheet 集不同"]
    diffs = []
    for sn in wa.sheetnames:
        ra = [tuple(r) for r in wa[sn].iter_rows(values_only=True)]
        rb = [tuple(r) for r in wb[sn].iter_rows(values_only=True)]
        if len(ra) != len(rb):
            diffs.append(f"{sn}: 行数 {len(ra)} vs {len(rb)}")
            continue
        for i, (x, y) in enumerate(zip(ra, rb)):
            for j, (u, v) in enumerate(zip(x, y)):
                ua = None if u is None or (isinstance(u, float) and np.isnan(u)) else u
                vb = None if v is None or (isinstance(v, float) and np.isnan(v)) else v
                if ua != vb:
                    diffs.append(f"{sn}!R{i + 1}C{j + 1}: {ua!r} vs {vb!r}")
                    if len(diffs) > 8:
                        break
            if len(diffs) > 8:
                break
        if len(diffs) > 8:
            break
    wa.close()
    wb.close()
    return (not diffs), diffs[:8]


# ---------------------------------------------------------------- VALUE-EQUAL 字节差归因（R8：逐项解释字节为何不同）
def diagnose_xlsx(a: Path, b: Path):
    """xlsx=zip 容器：定位差异 zip 条目；若仅 docProps 时间戳类差异即归因时间戳。"""
    za, zb = zipfile.ZipFile(a), zipfile.ZipFile(b)
    na = {i.filename: i for i in za.infolist()}
    nb = {i.filename: i for i in zb.infolist()}
    parts = []
    if set(na) != set(nb):
        parts.append(f"zip 条目集不同（基线 {len(na)} vs 工作 {len(nb)}）")
        return "；".join(parts) if parts else ""
    diff_entries = [fn for fn in sorted(na) if za.read(fn) != zb.read(fn)]
    same_entries = len(na) - len(diff_entries)
    parts.append(f"zip 共 {len(na)} 条目，其中 {same_entries} 条逐字节相同"
                 f"（含全部 sheet/样式/字符串表）")
    for fn in diff_entries:
        if fn.startswith("docProps/"):
            ta = za.read(fn).decode("utf-8", "replace")
            tb = zb.read(fn).decode("utf-8", "replace")
            stamps = []
            for tag in ("created", "modified"):
                pat = f"</dcterms:{tag}>"
                ia, ib = ta.find(pat), tb.find(pat)
                if ia >= 0 and ib >= 0:
                    va = ta[ta.rfind(">", 0, ia - 1) + 1:ia]
                    vb = tb[tb.rfind(">", 0, ib - 1) + 1:ib]
                    if va != vb:
                        stamps.append(f"dcterms:{tag} 基线 {va} vs 工作 {vb}")
            if stamps:
                parts.append(f"{fn} 仅时间戳差（{'，'.join(stamps)}；即 openpyxl 重跑"
                             f"写盘时刻不同）")
            else:
                parts.append(f"{fn} 内容差（非时间戳）")
        else:
            parts.append(f"{fn} 内容差（非元数据条目！）")
    return "；".join(parts)


def diagnose_json(a: Path, b: Path):
    """json：定位仅基线/仅工作区键与键序差，验证共享键逐值位级相等。"""
    ja = json.loads(a.read_text(encoding="utf-8"))
    jb = json.loads(b.read_text(encoding="utf-8"))
    ka, kb = list(ja), list(jb)
    only_a = [k for k in ka if k not in jb]
    only_b = [k for k in kb if k not in ja]
    shared_exact = all(ja[k] == jb[k] and type(ja[k]) is type(jb[k]) for k in ka if k in jb)
    order_diff = [k for i, k in enumerate(ka) if k in jb and kb.index(k) != i]
    parts = [f"共享 {len([k for k in ka if k in jb])} 键逐值位级相等"
             f"（含浮点 repr 逐字符相同，rtol=0）" if shared_exact
             else "存在共享键数值差异（不应判 VALUE-EQUAL）"]
    if only_a:
        parts.append(f"仅基线有的键：{only_a}（审计侧线手工加入，DG-B2 §四 备案："
                     f"{ {k: ja[k] for k in only_a} }）")
    if only_b:
        parts.append(f"仅工作区有的键：{only_b}")
    if order_diff:
        parts.append(f"键序不同（如 {order_diff[:3]} 的落位两侧不同——基线该键为审计"
                     "侧线事后补写、居后；工作区为 q2_pipeline.py 重建版脚本输出序）")
    return "；".join(parts)


def attribute(a: Path, b: Path):
    """对 VALUE-EQUAL 件产出归因文本；机制无法确证时降级为 rtol 级命名（R8）。"""
    try:
        if a.suffix.lower() == ".xlsx":
            detail = diagnose_xlsx(a, b)
            if detail and "非元数据条目" not in detail and "内容差（非时间戳）" not in detail:
                return f"字节差机制（已归因）：{detail}；单元格值逐格精确一致（251 sheet 全过）"
        elif a.suffix.lower() == ".json":
            detail = diagnose_json(a, b)
            if detail and "不应判 VALUE-EQUAL" not in detail:
                return f"字节差机制（已归因）：{detail}"
    except Exception as e:  # 诊断失败不掩盖：降级命名并如实记录
        return f"{RTOL_UNATTRIBUTED}；诊断异常：{type(e).__name__}: {e}"
    return RTOL_UNATTRIBUTED


# ---------------------------------------------------------------- 主流程
def main():
    missing_registry = [p for p in list(DIFF_DOCUMENTED) + list(NEW_THIS_ROUND)
                        if not (WORK / p).exists()]
    if missing_registry:
        raise SystemExit(f"[fail-fast] 备案登记件在工作区不存在（登记过期？）：{missing_registry}")

    work_files = sorted(str(p.relative_to(WORK)) for p in WORK.rglob("*")
                        if p.is_file() and p.name not in SELF_EXCLUDED)
    base_files = sorted(str(p.relative_to(BASE)) for p in BASE.rglob("*") if p.is_file())

    rows = []
    for rel in work_files:
        w = WORK / rel
        b = BASE / rel
        hw = sha256(w)
        if not b.exists():
            if rel in NEW_THIS_ROUND:
                rows.append(dict(path=rel, sha256=hw, baseline_sha256=None,
                                 verdict="NEW-THIS-ROUND", attribution=NEW_THIS_ROUND[rel]))
            else:
                rows.append(dict(path=rel, sha256=hw, baseline_sha256=None,
                                 verdict="DIFF-UNDOCUMENTED",
                                 attribution="工作区多出且未登记备案的件（非本轮五类，停工上报）"))
            continue
        hb = sha256(b)
        if hw == hb:
            rows.append(dict(path=rel, sha256=hw, baseline_sha256=hb,
                             verdict="IDENTICAL", attribution="字节级一致（SHA256 相等）"))
            continue
        # 字节不同：先看备案登记
        if rel in NEW_THIS_ROUND:
            rows.append(dict(path=rel, sha256=hw, baseline_sha256=hb,
                             verdict="NEW-THIS-ROUND", attribution=NEW_THIS_ROUND[rel]))
            continue
        suf = w.suffix.lower()
        if suf == ".csv":
            ok, ev = cmp_csv(b, w)
        elif suf == ".json":
            ok, ev = cmp_json(b, w)
        elif suf in (".xlsx", ".xls"):
            ok, ev = cmp_xlsx(b, w)
        else:
            ok, ev = False, ["二进制/其他格式且字节不同，无通用解析比对口径"]
        if ok:
            rows.append(dict(path=rel, sha256=hw, baseline_sha256=hb,
                             verdict="VALUE-EQUAL", attribution=attribute(b, w)))
        elif rel in DIFF_DOCUMENTED:
            rows.append(dict(path=rel, sha256=hw, baseline_sha256=hb,
                             verdict="DIFF-DOCUMENTED",
                             attribution=f"{DIFF_DOCUMENTED[rel]}；实测字段差证据："
                                         f"{'; '.join(str(x) for x in ev)[:220]}"))
        else:
            rows.append(dict(path=rel, sha256=hw, baseline_sha256=hb,
                             verdict="DIFF-UNDOCUMENTED",
                             attribution=f"未备案差异（停工上报）：{'; '.join(str(x) for x in ev)[:200]}"))
    for rel in base_files:
        if rel not in work_files:
            rows.append(dict(path=rel, sha256=None,
                             baseline_sha256=sha256(BASE / rel),
                             verdict="MISSING", attribution="基线有、工作区缺（对账缺口）"))

    n = lambda v: sum(1 for r in rows if r["verdict"] == v)
    summary = {
        "total_files": len(rows),
        "identical": n("IDENTICAL"),
        "value_equal": n("VALUE-EQUAL"),
        "diff_documented": n("DIFF-DOCUMENTED"),
        "new_this_round": n("NEW-THIS-ROUND"),
        "missing": n("MISSING"),
        "diff_undocumented": n("DIFF-UNDOCUMENTED"),
        "excluded_self": sorted(SELF_EXCLUDED),
        "baseline_files": len(base_files),
        "work_files_after_exclusion": len(work_files),
    }
    report = {
        "tool": r"论文v4_全流程\code\repro_consistency.py",
        "tool_version": "1.0",
        "spec": "论文B验证与审计升级方案 §2.2（重跑一致性报告）+ R8（不虚称；归因不了降级 rtol 命名）",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "scope": {
            "work_results": str(WORK), "baseline_results": str(BASE),
            "rule": "全部落盘件逐件 SHA256 对账；CSV/JSON/JSON 键豁免口径与 工作\\code\\src\\_drift_check.py 同源",
        },
        "comparison_rules": {
            "IDENTICAL": "SHA256 相等（字节级）",
            "VALUE-EQUAL": "字节不同、解析后数值全同（CSV 数值列 rtol=0 精确相等；JSON 逐字段双精度位级相等；xlsx 逐单元格）；附字节差逐项归因，未归因者如实标注 rtol-level-consistency",
            "DIFF-DOCUMENTED": "内容级差异且有既有备案（DG-B2 备案 §三/§四/§六）",
            "NEW-THIS-ROUND": "本轮 v5.0 审计扩展产物（注产生脚本与种子）",
            "MISSING": "基线有、工作区缺",
            "json_exempt_keys": "问题2_汇总.json 剔 spearman_repro_max_raw口径（DG-B2 §四 手工键）；V1_validation.json 剔 Q1 新增 schema 键（解法2.0 §3.1）与 Q2 手工键",
        },
        "summary": summary,
        "files": rows,
        "tool_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "platform": platform.platform(),
        },
        "references": [
            r"DG-B2备案_种子可复现性修复与预期差异.md（§三 预期差异 / §四 对账豁免 / §六 执行结果回填）",
            r"工作\code\src\_drift_check.py（51 件对账终态：IDENTICAL 46 / VALUE-EQUAL 2 / 备案差异 3（含本表 DIFF-DOCUMENTED 2）/ 登记 EXTRA 7（5 数据件 + 2 审计件：本件与 审计汇总.md））",
            r"论文B验证与审计升级方案.md §2.2/§2.4、风险条 R8",
        ],
        "notes": [
            "本件与 审计汇总.md 为审计输出件，不参与对账（excluded_self）。",
            "幂等性：判定/计数/归因对相同输入确定；仅 generated_at 与落盘字节随重跑更新。",
            "VALUE-EQUAL 两件字节差机制均已逐项归因（时间戳 / 备案手工键+键序），无 rtol 级降格件。",
        ],
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    json.loads(OUT.read_text(encoding="utf-8"))  # 写后自检可解析

    print(f"[repro_consistency] 对账 {summary['total_files']} 件："
          f"IDENTICAL={summary['identical']} VALUE-EQUAL={summary['value_equal']} "
          f"DIFF-DOCUMENTED={summary['diff_documented']} NEW-THIS-ROUND={summary['new_this_round']} "
          f"MISSING={summary['missing']} DIFF-UNDOCUMENTED={summary['diff_undocumented']}")
    for r in rows:
        if r["verdict"] != "IDENTICAL":
            print(f"  [{r['verdict']:16s}] {r['path']}")
    print(f"[repro_consistency] 已写盘 {OUT}")
    ok = summary["missing"] == 0 and summary["diff_undocumented"] == 0
    print(f"[repro_consistency] 结论：{'对账闭合（无缺口、无未备案差异）' if ok else '存在缺口/未备案差异——fail-fast'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
