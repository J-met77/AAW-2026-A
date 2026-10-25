# -*- coding: utf-8 -*-
"""m7_summary.py —— 三问关键数字底表（MOD-07 §四；M9/P11 直接输入）。

读 results 全部关键产物 → m7_关键数字底表.json + .md。每条数字附落盘出处（文件名+字段名），
论文每个数字只能引自本底表所注出处置读值（规格 §八 表述规则⑦）。
出处字段约定（P11 对账解析口径）：
  - JSON 件：点路径（如 "各参考锚点值.ENet_CV_R2"）；
  - CSV 件："<列名>[agg]" 或 "<列名>[agg|筛选列=筛选值]"（先按筛选列过滤再聚合），
    agg ∈ {median, mean, min, max, sum, count}；
  - 机读层等级计数："等级计数[0]".."等级计数[6]"。
"""
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import figures_common as fc


def _entry(value, file, field):
    return {"数值": value, "出处文件": file, "出处字段": field}


def _q2_jaccard(q2j: dict, version: str):
    """Jaccard 两版防御式读取：Jaccard两版（嵌套三配对含"平均"，C 现行；明细移 jaccard_detail
    后收敛为两行单值）或旧键 Jaccard（扁平 float）皆可取。
    -> (数值, 实际走过的出处字段路径)（P11 独立置读按同路径可复）。"""
    for key in ("Jaccard两版", "Jaccard"):
        node = q2j.get(key)
        if isinstance(node, dict) and version in node:
            v = node[version]
            if isinstance(v, dict):
                for sub in ("平均", "mean", "jaccard"):
                    if sub in v:
                        return float(v[sub]), f"{key}.{version}.{sub}"
            elif isinstance(v, (int, float)):
                return float(v), f"{key}.{version}"
    raise KeyError(f"问题2_汇总.json Jaccard 键缺“{version}”（支持 Jaccard两版/Jaccard，"
                   f"实际顶层键 {sorted(q2j)}）")


def _q2_top1(q2j: dict, method: str):
    """Top-1 频率防御式读取（C 写出=小写 enet/gbm/perm，兼容大写变体）。
    -> (数值, 实际命中键的出处字段路径)。"""
    node = q2j["Top-1频率"]
    for k in (method, method.lower(), method.upper(), method.capitalize()):
        if k in node:
            return float(node[k]), f"Top-1频率.{k}"
    raise KeyError(f"问题2_汇总.json Top-1频率缺 {method}（实际键 {list(node)}）")


def _q2_tau_scan(q2j: dict) -> list:
    """τ 扫描防御式读取：list[{tau,n_communities}]（C 现行）或 dict{τ:社区数}（旧）。
    -> [(tau, n_communities, 出处字段路径)]（路径随实际形状记录，P11 同路径可复）。"""
    raw = q2j.get("τ扫描")
    out = []
    if isinstance(raw, list):
        for i, it in enumerate(raw):
            tau = it.get("tau", it.get("τ"))
            n = it.get("n_communities", it.get("社区数"))
            out.append((tau, n, f"τ扫描[{i}].n_communities"))
    elif isinstance(raw, dict):
        for k, v in raw.items():
            n = v.get("n_communities", v.get("社区数")) if isinstance(v, dict) else v
            out.append((k, n, f"τ扫描.{k}"))
    else:
        raise KeyError(f"问题2_汇总.json τ扫描形状不识别（list/dict，实际 {type(raw).__name__}）")
    return out


def _json_load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def collect(results=None) -> dict:
    """汇总三问关键数字（只读不写业务产物）。"""
    results = Path(results) if results else fc.RESULTS
    figdata = results / "figures_data"

    # ---- Q1 ----
    vf = _json_load(results / "问题1_验证族.json")
    machine = pd.read_csv(results / "问题1_感官评分表.csv", encoding="utf-8-sig")
    flat = machine[machine.columns[1:]].to_numpy(dtype=float).ravel()
    q1 = {
        "ENet_CV_R2": _entry(vf["各参考锚点值"]["ENet_CV_R2"],
                             "问题1_验证族.json", "各参考锚点值.ENet_CV_R2"),
        "V1": _entry(vf["V1"], "问题1_验证族.json", "V1"),
        "V2": _entry(vf["V2"], "问题1_验证族.json", "V2"),
        "V3": _entry(vf["V3"], "问题1_验证族.json", "V3"),
        "区间中位宽": _entry(vf["V6"], "问题1_验证族.json", "V6"),
        "副本内回退发生率": _entry(vf["副本内回退发生率"],
                                   "问题1_验证族.json", "副本内回退发生率"),
    }
    for tier, cnt in vf["锚定分级分布"].items():
        q1[f"锚型分布_{tier}"] = _entry(cnt, "问题1_验证族.json", f"锚定分级分布.{tier}")
    for g in range(7):
        q1[f"等级七计数_等级{g}"] = _entry(int((flat == g).sum()),
                                            "问题1_感官评分表.csv", f"等级计数[{g}]")
    s1_path = figdata / "S1_层0逐维性能对S3.csv"
    if s1_path.exists():
        s1 = pd.read_csv(s1_path, encoding="utf-8-sig")
        q1["S3_GB_R2_均值"] = _entry(float(s1["S3_GB_R2"].mean()),
                                     "figures_data/S1_层0逐维性能对S3.csv", "S3_GB_R2[mean]")

    # ---- Q2（键名与 q2_pipeline.produce_outputs 实际写出对齐；防御式读取） ----
    q2j = _json_load(results / "问题2_汇总.json")
    q2 = {
        "社区数": _entry(q2j["社区数"], "问题2_汇总.json", "社区数"),
        "代表数": _entry(q2j["代表数"], "问题2_汇总.json", "代表数"),
        "Jaccard_去共线前": (lambda vr: _entry(vr[0], "问题2_汇总.json", vr[1]))(
            _q2_jaccard(q2j, "去共线前")),
        "Jaccard_去共线后": (lambda vr: _entry(vr[0], "问题2_汇总.json", vr[1]))(
            _q2_jaccard(q2j, "去共线后")),
        "Top1频率_ENet": (lambda vr: _entry(vr[0], "问题2_汇总.json", vr[1]))(
            _q2_top1(q2j, "ENet")),
        "Top1频率_GBM": (lambda vr: _entry(vr[0], "问题2_汇总.json", vr[1]))(
            _q2_top1(q2j, "GBM")),
    }
    for tau, n_comm, path in _q2_tau_scan(q2j):
        q2[f"τ扫描_{tau}"] = _entry(n_comm, "问题2_汇总.json", path)

    # ---- Q3 ----
    q3j = _json_load(results / "问题3_汇总.json")
    q3 = {
        "门覆盖": _entry(q3j["门覆盖"], "问题3_汇总.json", "门覆盖"),
        "迁移化合物级": _entry(q3j["迁移化合物级"], "问题3_汇总.json", "迁移化合物级"),
        "迁移感官级": _entry(q3j["感官级"], "问题3_汇总.json", "感官级"),
    }
    mig = pd.read_csv(results / "问题3_迁移结果.csv", encoding="utf-8-sig")
    q3["质心缩短比_中位"] = _entry(float(mig["缩短比"].median()),
                                   "问题3_迁移结果.csv", "缩短比[median]")
    cf = pd.read_csv(results / "问题3_相关结构保真对照.csv", encoding="utf-8-sig")
    gen_side = pd.to_numeric(cf.loc[cf["对照"] == "生成vs真实", "元素级Spearman"],
                             errors="coerce")
    gen_side = gen_side[gen_side.notna()]
    q3["相关保真_最小"] = _entry(float(gen_side.min()),
                                 "问题3_相关结构保真对照.csv", "元素级Spearman[min|对照=生成vs真实]")
    q3["相关保真_最大"] = _entry(float(gen_side.max()),
                                 "问题3_相关结构保真对照.csv", "元素级Spearman[max|对照=生成vs真实]")
    cov = q3j.get("corr_fidelity_coverage")
    if isinstance(cov, dict) and "覆盖风格数" in cov:
        q3["相关保真_覆盖风格数"] = _entry(cov["覆盖风格数"], "问题3_汇总.json",
                                          "corr_fidelity_coverage.覆盖风格数")
    else:  # 防御式：C 未落键 → None+挂起标注（P11 按挂起处理，不 FAIL）
        q3["相关保真_覆盖风格数"] = {"数值": None, "出处文件": "问题3_汇总.json",
                                  "出处字段": "corr_fidelity_coverage.覆盖风格数"
                                              "（键缺失，挂起——待 C 落盘后置读）"}

    return {"Q1": q1, "Q2": q2, "Q3": q3,
            "元信息": {"生成时间": datetime.now().isoformat(timespec="seconds"),
                        "说明": "每数字附落盘出处；论文数字对账以本底表为接口"}}


def to_markdown(d: dict) -> str:
    """MD 表列名=JSON 键（指标,数值,出处文件,出处字段）；三问分节。"""
    lines = ["# M7 关键数字底表（论文数字唯一来源接口）", ""]
    for q in ("Q1", "Q2", "Q3"):
        lines += [f"## {q}", "", "| 指标 | 数值 | 出处文件 | 出处字段 |",
                  "|---|---|---|---|"]
        for name, e in d[q].items():
            lines.append(f"| {name} | {e['数值']} | {e['出处文件']} | {e['出处字段']} |")
        lines.append("")
    lines.append(f"> 生成时间：{d['元信息']['生成时间']}")
    return "\n".join(lines)


def run(results=None, out=None) -> None:
    """入口：collect → results\\m7_关键数字底表.json + .md。"""
    results = Path(results) if results else fc.RESULTS
    out = Path(out) if out else results
    d = collect(results=results)
    out.mkdir(parents=True, exist_ok=True)
    (out / "m7_关键数字底表.json").write_text(
        json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "m7_关键数字底表.md").write_text(to_markdown(d), encoding="utf-8")
    n = sum(len(d[q]) for q in ("Q1", "Q2", "Q3"))
    print(f"[m7_summary] 数字底表：三问 {n} 条数字（每条带出处）→ m7_关键数字底表.json/.md")


if __name__ == "__main__":
    run()
