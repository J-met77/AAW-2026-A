# -*- coding: utf-8 -*-
"""漂移对账：工作区重跑 results vs 基线 results（解法2.0 §3.1 重跑纪律）。
判定：IDENTICAL（字节级）/ VALUE-EQUAL（数值相等，仅浮点序列化差异）/ DIFF / MISSING。
用法: python code/src/_drift_check.py
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0\基线\results")
WORK = Path(r"C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0\工作\results")

# 已知豁免（非漂移）：2026-10-24 审计侧线增补件，无产生脚本（先例：D1 schema 扩展，解法2.0 §3.1）
EXEMPT_MISSING = {
    "问题2_复现证明_原始值口径.json",
    "问题2_6csv复算_原始值口径.json",
}
# 已知豁免（非漂移）：内容级差异但已备案再生的件（2026-10-25 论文v4 修订阶段2 起）
# —— 保真表 v2 由正式脚本从固定种子重放再生；v1（树外原型脚本产物）永久存档于基线/results
#    + DG-B2 备案，基线件保持 v1 原样，故工作区 vs 基线为预期内容差异、非漂移。
EXEMPT_DIFF = {
    "问题3_相关结构保真对照.csv":
        "由 论文v4_全流程/code/make_fidelity_table.py 再生（v2 重算，旧版存基线/results+DG-B2 备案）",
}
# 工作区新增件备案（基线无此件，EXTRA 不判漂移，此处补注产生脚本）
EXEMPT_EXTRA = {
    r"figures_data\G_resolution三档.csv":
        "由 论文v4_全流程/code/_probe_gamma.py 产生（v4 修订阶段1 新增绘图数据，基线无此件，非漂移）",
}
# 基线 JSON 中审计侧线手工加入、脚本不写的键（重跑缺失属预期，非漂移）
EXEMPT_BASELINE_ONLY_KEYS = {"问题2_汇总.json": {"spearman_repro_max_raw口径"},
                                "V1_validation.json": {"spearman_repro_max_raw口径"}}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cmp_json(a: Path, b: Path):
    ja, jb = json.loads(a.read_text(encoding="utf-8")), json.loads(b.read_text(encoding="utf-8"))
    drop = EXEMPT_BASELINE_ONLY_KEYS.get(a.name)
    if drop and isinstance(ja, dict):
        ja = {k: v for k, v in ja.items() if k not in drop}
    if a.name == "V1_validation.json" and isinstance(ja, dict) and isinstance(jb, dict):
        # 2026-10-24 审计侧线 schema 扩展（解法2.0 §3.1 备案）：重跑按新 schema，工作区 Q1 新增键非漂移；
        # 基线 Q2 的 spearman_repro_max_raw口径 为审计侧线手工加入键
        for side, keys in ((jb, ["D1_OAVref敏感性", "D2_V3结构对比_n对", "D3_双轨对照", "D4_断链证据",
                                 "V1b_锚定ρ_CI", "V2b_跳级率_|d|>=2", "V2c_最大跳级"]),):
            q1 = side.get("Q1", {})
            for k in keys:
                q1.pop(k, None)
            side["Q1"] = q1
        q2b = jb.get("Q2", {})
        q2a = ja.get("Q2", {})
        q2b.pop("spearman_repro_max_raw口径", None)
        q2a.pop("spearman_repro_max_raw口径", None)
        ja["Q2"], jb["Q2"] = q2a, q2b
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
    return ("VALUE-EQUAL", []) if not d else ("DIFF", d[:8])


def cmp_csv(a: Path, b: Path):
    da = pd.read_csv(a, low_memory=False)
    db = pd.read_csv(b, low_memory=False)
    if da.shape != db.shape:
        return "DIFF", [f"形状 {da.shape} vs {db.shape}"]
    if list(da.columns) != list(db.columns):
        return "DIFF", ["列名不一致"]
    try:
        da_s = da.astype(str)
        db_s = db.astype(str)
        if da_s.equals(db_s):
            return "VALUE-EQUAL", []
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
    return ("VALUE-EQUAL", []) if not diffs else ("DIFF", diffs[:8])


def cmp_xlsx(a: Path, b: Path):
    from openpyxl import load_workbook
    wa = load_workbook(a, read_only=True, data_only=True)
    wb = load_workbook(b, read_only=True, data_only=True)
    if wa.sheetnames != wb.sheetnames:
        return "DIFF", [f"sheet 集不同: 基线{len(wa.sheetnames)} vs 工作{len(wb.sheetnames)}"]
    diffs = []
    for sn in wa.sheetnames:
        sa, sb = wa[sn], wb[sn]
        ra = [tuple(r) for r in sa.iter_rows(values_only=True)]
        rb = [tuple(r) for r in sb.iter_rows(values_only=True)]
        if len(ra) != len(rb):
            diffs.append(f"{sn}: 行数 {len(ra)} vs {len(rb)}")
            continue
        # 逐格精确比较（None/NaN 等价）
        for i, (x, y) in enumerate(zip(ra, rb)):
            if len(x) != len(y):
                diffs.append(f"{sn} 行{i+1}: 列数不同")
                break
            for j, (u, v) in enumerate(zip(x, y)):
                ua = None if u is None or (isinstance(u, float) and np.isnan(u)) else u
                vb = None if v is None or (isinstance(v, float) and np.isnan(v)) else v
                if ua != vb:
                    diffs.append(f"{sn}!R{i+1}C{j+1}: {ua!r} vs {vb!r}")
                    if len(diffs) > 8:
                        break
            if len(diffs) > 8:
                break
        if len(diffs) > 8:
            break
    wa.close(); wb.close()
    return ("VALUE-EQUAL", []) if not diffs else ("DIFF", diffs[:8])


def main():
    rows = []
    files = sorted(p.relative_to(BASE) for p in BASE.rglob("*") if p.is_file())
    for rel in files:
        a, b = BASE / rel, WORK / rel
        if not b.exists():
            if str(rel) in EXEMPT_MISSING:
                rows.append((str(rel), "EXEMPT", "审计侧线增补件（无产生脚本，非漂移，解法2.0 §3.1 先例）"))
            else:
                rows.append((str(rel), "MISSING", "工作区缺文件"))
            continue
        ha, hb = sha(a), sha(b)
        if ha == hb:
            rows.append((str(rel), "IDENTICAL", ""))
            continue
        suf = a.suffix.lower()
        if suf == ".csv":
            st, d = cmp_csv(a, b)
        elif suf == ".json":
            st, d = cmp_json(a, b)
        elif suf in (".xlsx", ".xls"):
            st, d = cmp_xlsx(a, b)
        else:
            st, d = ("DIFF", ["二进制/其他文件字节不同（如为图形渲染件，注意版本差异）"])
        if st == "DIFF" and str(rel) in EXEMPT_DIFF:
            rows.append((str(rel), "EXEMPT", EXEMPT_DIFF[str(rel)]))
            continue
        rows.append((str(rel), st, "; ".join(str(x) for x in d)[:200]))
    # 工作区多出的文件
    extra = sorted(
        str(p.relative_to(WORK)) for p in WORK.rglob("*") if p.is_file()
        and not (BASE / p.relative_to(WORK)).exists()
    )
    print(f"{'文件':52s} {'判定':12s} 详情")
    print("-" * 110)
    n_id = n_ve = n_df = n_ms = n_ex = 0
    for rel, st, d in rows:
        n_id += st == "IDENTICAL"; n_ve += st == "VALUE-EQUAL"
        n_df += st == "DIFF"; n_ms += st == "MISSING"; n_ex += st == "EXEMPT"
        flag = "  <<<" if st in ("DIFF", "MISSING") else ""
        print(f"{rel:52s} {st:12s} {d}{flag}")
    for rel in extra:
        note = EXEMPT_EXTRA.get(rel)
        if note:
            n_ex += 1
            print(f"{rel:52s} {'EXEMPT':12s} {note}")
        else:
            print(f"{rel:52s} {'EXTRA':12s} 工作区新增文件（基线没有，不判漂移）")
    print("-" * 110)
    print(f"合计 {len(rows)}：IDENTICAL={n_id} VALUE-EQUAL={n_ve} DIFF={n_df} MISSING={n_ms} "
          f"EXEMPT={n_ex} EXTRA={len(extra) - sum(1 for e in extra if e in EXEMPT_EXTRA)}")
    return 0 if (n_df == 0 and n_ms == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
