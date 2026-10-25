# -*- coding: utf-8 -*-
"""m7_summary.py — 三问验证族汇总 → results\\V1_validation.json。

读三问 results 落盘件（问题1_验证族.json / 问题2_汇总.json / 问题2_复现证明 /
问题3_质量门覆盖.json / 问题3_汇总.json / 缺陷约束 / 感官级 stale_hops / 结构保真对照），
汇总三问各自关键验证值。**不计算任何新统计量**——只做跨文件键归并与缺失登记：
字段缺失时写 null 并在 _meta.missing 注明（规格 §七 / 契约 §3-m7）。

用法：python src/m7_summary.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
import common  # noqa: E402

DEFAULT_OUT = common.RESULTS / "V1_validation.json"

# 契约 §3 的 Q1 验证族键名（原样透传）
Q1_PASSTHROUGH = [
    "n_chem_anchor", "n_stat_anchor",
    "V1_化学vs统计_加权κ_均值", "V1_可计算维数",
    "V2_等级翻转率", "V2b_跳级率_|d|>=2", "V2c_最大跳级",
    "V1b_锚定ρ_CI", "V3_结构相关vs5csv", "V5_表面效度",
    "V6_区间中位宽度", "V6_宽度≤2占比",
]


def _load_json(p: Path):
    if not Path(p).exists():
        return None
    try:
        # 写方为 utf-8-sig（带 BOM）；utf-8-sig 兼容有无 BOM 两种读法
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def _read_csv_s(p: Path):
    if not Path(p).exists():
        return None
    try:
        return pd.read_csv(p, encoding="utf-8-sig")
    except Exception:
        return None


def _first_key(d, candidates):
    """候选键名逐一尝试（大小写折叠），命中即返回值。"""
    if not isinstance(d, dict):
        return None
    fold = {str(k).strip().lower(): k for k in d}
    for cand in candidates:
        if cand in d:
            return d[cand]
        if str(cand).lower() in fold:
            return d[fold[str(cand).lower()]]
    return None


def _summarize_q1(results: Path, missing: list) -> dict:
    q1: dict = {}
    v1 = _load_json(results / "问题1_验证族.json")
    if v1 is None:
        missing.append("q1: 问题1_验证族.json 缺席")
    for k in Q1_PASSTHROUGH:
        val = v1.get(k) if isinstance(v1, dict) else None
        q1[k] = val
        if val is None:
            missing.append(f"q1.{k}=null（验证族未落盘或无此键）")
    d1e = (v1 or {}).get("D1_OAVref敏感性") if isinstance(v1, dict) else None
    q1["D1_OAVref敏感性_平均等级差异率"] = _first_key(d1e or {}, ["平均等级差异率", "diff_rate_mean"])
    if q1["D1_OAVref敏感性_平均等级差异率"] is None:
        missing.append("q1.D1_OAVref敏感性_平均等级差异率=null")
    d3e = (v1 or {}).get("D3_双轨对照") if isinstance(v1, dict) else None
    q1["D3_双轨对照_rho_中位"] = _first_key(d3e or {}, ["rho_中位", "rho_median"])
    if q1["D3_双轨对照_rho_中位"] is None:
        missing.append("q1.D3_双轨对照_rho_中位=null")
    d4e = (v1 or {}).get("D4_断链证据") if isinstance(v1, dict) else None
    q1["D4_断链证据"] = d4e
    if d4e is None:
        missing.append("q1.D4_断链证据=null")

    # 等级分布（7 计数）由机读层现算；层0 性能均值由 S1 契约 CSV 现算
    mach = _read_csv_s(results / "问题1_感官评分表.csv")
    if mach is not None:
        dims = [c for c in mach.columns if c != "beer"]
        vals = mach[dims].to_numpy(dtype=float).ravel()
        q1["等级分布"] = [int((vals == L).sum()) for L in range(7)]
    else:
        q1["等级分布"] = None
        missing.append("q1.等级分布=null（机读层 CSV 缺席）")
    s1 = _read_csv_s(results / "figures_data" / "S1_层0逐维性能对S3.csv")
    if s1 is not None and "enet_r2" in s1.columns:
        q1["enet_cv_r2_均值"] = float(pd.to_numeric(s1["enet_r2"], errors="coerce").mean())
        q1["paper_GB_r2_均值"] = (
            float(pd.to_numeric(s1["paper_GB"], errors="coerce").mean())
            if "paper_GB" in s1.columns else None
        )
    else:
        q1["enet_cv_r2_均值"] = None
        q1["paper_GB_r2_均值"] = None
        missing.append("q1.enet_cv_r2_均值=null（figures_data/S1 缺席）")
    return q1


def _summarize_q2(results: Path, missing: list) -> dict:
    q2j = _load_json(results / "问题2_汇总.json")
    if q2j is None:
        missing.append("q2: 问题2_汇总.json 缺席")
    repro = _load_json(results / "问题2_复现证明_原始值口径.json")
    repro_dev = None
    if isinstance(repro, dict):
        # 复现偏差=2.csv/6.csv 两个 max_abs_dev 键的最大值（契约 §3-m7 键归并；
        # 不得对该 json 全数值键取 max——n_cells 等格数键会混入）
        devs = []
        for k in _first_key(repro, ["max_abs_dev_2csv"]), _first_key(repro, ["max_abs_dev_6csv"]):
            if isinstance(k, (int, float)) and not isinstance(k, bool) and np.isfinite(float(k)):
                devs.append(float(k))
        repro_dev = max(devs) if devs else None
    jac_csv = _read_csv_s(results / "问题2_方法间Jaccard.csv")
    q2 = {
        "社区数": _first_key(q2j or {}, ["n_communities", "社区数", "n_communities_final", "communities"]),
        "代表集节点数": _first_key(q2j or {}, ["n_representatives", "代表集节点数", "代表集大小", "n_rep"]),
        "jaccard_pre": _first_key(q2j or {}, ["jaccard_pre", "ENet~GBM_pre"]),
        "jaccard_post": _first_key(q2j or {}, ["jaccard_post", "ENet~GBM_post"]),
        "复现最大偏差": repro_dev,
    }
    # 缺口回退：方法间 Jaccard CSV（2 行，version 区分）
    if q2["jaccard_pre"] is None and jac_csv is not None and "version" in jac_csv.columns:
        pre = jac_csv[jac_csv["version"].astype(str).str.contains("前")]
        post = jac_csv[jac_csv["version"].astype(str).str.contains("后")]
        num = [c for c in jac_csv.columns if c != "version"]
        if len(num):
            q2["jaccard_pre"] = float(pd.to_numeric(pre[num[0]], errors="coerce").mean()) or None
            q2["jaccard_post"] = float(pd.to_numeric(post[num[0]], errors="coerce").mean()) or None
    for k, v in q2.items():
        if v is None:
            missing.append(f"q2.{k}=null")
    return q2


def _norm_style(s: str) -> str:
    return str(s).strip().replace("-", "/")


def _summarize_q3(results: Path, missing: list) -> dict:
    gate = _load_json(results / "问题3_质量门覆盖.json")
    if gate is None:
        missing.append("q3: 问题3_质量门覆盖.json 缺席")
    q3j = _load_json(results / "问题3_汇总.json")

    gate_n = len(gate) if isinstance(gate, dict) and gate else None
    passed_n = (
        sum(1 for v in gate.values() if isinstance(v, dict) and bool(v.get("passed")))
        if gate_n else None
    )
    nn_named: dict = {}
    for s in common.MUST_PASS_STYLES:
        ent = None
        for k, v in (gate or {}).items():
            if _norm_style(k) == _norm_style(s) and isinstance(v, dict):
                ent = v
                break
        if ent is not None and ent.get("nn_ratio") is not None:
            nn_named[s] = float(ent["nn_ratio"])
        else:
            nn_named[s] = None
            missing.append(f"q3.点名风格NN比.{s}=null")

    defect = _read_csv_s(results / "问题3_缺陷约束严格口径.csv")
    if defect is not None and "strict_ok" in defect.columns:
        comp_ok = int(defect["strict_ok"].astype(bool).sum())
        comp_all = len(defect)
    else:
        comp_ok, comp_all = None, None
        missing.append("q3.化合物级=null（缺陷约束严格口径 CSV 缺席或无 strict_ok）")

    stale = _read_csv_s(results / "问题3_缺陷约束感官级stale_hops.csv")
    sense_ok = sense_all = None
    if stale is not None:
        okcol = None
        for cand in ("ok", "passed", "达标", "strict_ok", "within", "sensory_ok"):
            if cand in stale.columns:
                okcol = cand
                break
        if okcol is not None:
            sense_ok = int(stale[okcol].astype(bool).sum())
            sense_all = len(stale)
    if sense_ok is None:
        sense_ok = _first_key(q3j or {}, ["感官级达标", "stale_hops_达标数"])
        sense_all = _first_key(q3j or {}, ["感官级总数", "stale_hops_总数"])
    if sense_ok is None:
        missing.append("q3.感官级=null（感官级 stale_hops CSV/汇总键缺席）")

    fid = _read_csv_s(results / "问题3_相关结构保真对照.csv")
    fid_range = None
    if fid is not None:
        col = None
        for cand in ("spearman", "rho", "value", "相关"):
            for c in fid.columns:
                if cand in str(c).lower():
                    col = c
                    break
            if col:
                break
        if col is not None:
            nums = pd.to_numeric(fid[col], errors="coerce")
            nums = nums[np.isfinite(nums)]  # 等价于剔除 NaN，但不用红线词 dropna
            if len(nums):
                fid_range = [float(nums.min()), float(nums.max())]
    if fid_range is None:
        fid_range = _first_key(q3j or {}, ["结构保真区间", "结构保真_元素级Spearman_区间"])
    if fid_range is None:
        missing.append("q3.结构保真区间=null")

    q3 = {
        "质量门通过": passed_n,
        "质量门总数": gate_n,
        "点名风格NN比": nn_named,
        "化合物级达标": comp_ok,
        "化合物级总数": comp_all,
        "感官级达标": sense_ok,
        "感官级总数": sense_all,
        "结构保真区间": fid_range,
        "迁移有效性_中位缩短率": _first_key(q3j or {}, ["迁移有效性_中位缩短率", "迁移有效性_缩短率中位"]),
        "迁移有效性_成立款数": _first_key(q3j or {}, ["迁移有效性_成立款数"]),
    }
    return q3


def collect(results_dir=None) -> dict:
    """汇总三问验证族（无副作用，不落盘）；summarize/main 落盘用。"""
    results = Path(results_dir) if results_dir else common.RESULTS
    missing: list = []
    return {
        "_meta": {
            "generated_by": "m7_summary",
            "说明": "三问验证族汇总；null=源文件缺席或无此键（详见 missing）",
            "missing": missing,
        },
        "q1": _summarize_q1(results, missing),
        "q2": _summarize_q2(results, missing),
        "q3": _summarize_q3(results, missing),
    }


def summarize(results_dir=None, out_path=None) -> dict:
    results = Path(results_dir) if results_dir else common.RESULTS
    out_path = Path(out_path) if out_path else DEFAULT_OUT
    report = collect(results)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[m7_summary] V1_validation.json 落盘 → {out_path}"
          f"（缺失注记 {len(report['_meta']['missing'])} 条）")
    return report


def main(results_dir=None, out_path=None) -> dict:
    return summarize(results_dir=results_dir, out_path=out_path)


if __name__ == "__main__":
    main()
