# -*- coding: utf-8 -*-
"""L13 数字对账底表生成器：从落盘文件提取 v4 论文引用的全部数字，注明来源。
用法: python code/src/_make_factsheet.py   （在 工作/ 下运行，输出 论文v4/L13_数字对账底表.md）
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]          # 仓库根 A题解法2.0（__file__ 相对推导）
RES = ROOT / "工作" / "results"
RES_BASE = ROOT / "基线" / "results"
FIG = RES / "figures_data"
FIG_BASE = RES_BASE / "figures_data"
OUT = ROOT / "论文v4" / "L13_数字对账底表.md"


def rfile(rel: str) -> Path:
    """优先工作区，缺失回退基线（漂移对账将证明二者一致）。"""
    p = RES / rel
    return p if p.exists() else RES_BASE / rel


def ffile(rel: str) -> Path:
    p = FIG / rel
    return p if p.exists() else FIG_BASE / rel

L: list[str] = []


def sec(t: str):
    L.append(f"\n## {t}\n")


def item(label: str, value, src: str):
    L.append(f"- **{label}** = `{value}`　〔{src}〕")


def main():
    # ---- Q1 验证族 ----
    j = json.loads(rfile("问题1_验证族.json").read_text(encoding="utf-8"))
    sec("Q1 验证族（问题1_验证族.json）")
    for k in ["n_chem_anchor", "n_stat_anchor", "V1_化学vs统计_加权κ_均值", "V1_可计算维数",
              "V2_等级翻转率", "V2b_跳级率_|d|>=2", "V2c_最大跳级", "V3_结构相关vs5csv",
              "V6_区间中位宽度", "V6_宽度≤2占比", "D2_V3结构对比_n对"]:
        item(k, j.get(k), "results/问题1_验证族.json")
    d1j = j["D1_OAVref敏感性"]
    for k in ["平均等级差异率", "差异率中位", "化学锚维维度间结构相关_10vs100",
              "排序保持_10vs100_逐维Spearman中位", "排序保持_10vs100_逐维Spearman最小",
              "排序保持_最差维", "主标定ŝ与ẑ秩相关_最小"]:
        item(k, d1j.get(k), "results/问题1_验证族.json D1键")
    d3j = j["D3_双轨对照"]
    for k in ["rho_中位", "rho_化学锚中位", "rho_统计锚中位"]:
        item(k, d3j.get(k), "results/问题1_验证族.json D3键")
    d4j = j["D4_断链证据"]
    for k in ["pct_oav_gt1_中位", "pct_oav_gt1_最大", "背景_全部阈值化合物_pct_oav_gt1_中位"]:
        item(k, d4j.get(k), "results/问题1_验证族.json D4键")

    # ---- 层0 性能（S1） ----
    s1 = pd.read_csv(ffile("S1_层0逐维性能对S3.csv"), encoding="utf-8-sig")
    sec("层0 性能（S1_层0逐维性能对S3.csv）")
    item("ENet 均值R²", round(s1["enet_r2"].mean(), 4), "S1 enet_r2.mean")
    item("PLS 均值R²", round(s1["pls_r2"].mean(), 4), "S1 pls_r2.mean")
    item("Ridge 均值R²", round(s1["ridge_r2"].mean(), 4), "S1 ridge_r2.mean")
    item("论文GB基线均值R²", round(s1["paper_GB"].mean(), 4), "S1 paper_GB.mean")
    item("ENet 反超论文基线维数", int((s1["enet_r2"] > s1["paper_GB"]).sum()), "S1 (enet_r2>paper_GB).sum()")
    item("7.csv三段桥 样本内均值R²", round(s1["bridge_r2_insample"].mean(), 4), "S1 bridge_r2_insample.mean")
    # 按锚型分层 R²
    f4 = pd.read_csv(ffile("F4_锚定分级表.csv"), encoding="utf-8-sig")
    chem = set(f4.loc[f4["kind"] == "chem", "dim"])
    s1c = s1[s1["dim"].isin(chem)]["enet_r2"]
    s1s = s1[~s1["dim"].isin(chem)]["enet_r2"]
    item("化学锚维 ENet R² 中位", round(s1c.median(), 4), "S1×F4 chem 分层")
    item("统计锚维 ENet R² 中位", round(s1s.median(), 4), "S1×F4 stat 分层")
    item("化学锚维 ENet R² [min,max]", [round(s1c.min(), 4), round(s1c.max(), 4)], "S1×F4")
    item("统计锚维 ENet R² [min,max]", [round(s1s.min(), 4), round(s1s.max(), 4)], "S1×F4")

    # ---- 锚定分级（F4） ----
    sec("锚定分级（F4_锚定分级表.csv）")
    b = f4["basis"].fillna("统计兜底")
    item("语义直锚（官方档1+文献档2）", int(b.isin(["官方档1", "文献档2(R-200)", "文献档2(R-200)；eugenol 备选"]).sum()), "F4 basis 计数")
    item("类 OAV blend（官方档1类聚合）", int((b == "官方档1类聚合").sum()), "F4 basis 计数")
    item("统计兜底", int((b == "统计兜底").sum()), "F4 basis 计数")
    item("化学锚/统计锚", [int((f4["kind"] == "chem").sum()), int((f4["kind"] == "stat").sum())], "F4 kind 计数")
    ta = f4[f4["basis"] == "官方档1"][["dim", "compound", "rho"]]
    L.append("\n语义直锚 9 维明细：\n")
    L.append(ta.to_markdown(index=False))

    # ---- D1 逐维表 ----
    d1 = pd.read_csv(ffile("D1_OAVref敏感性.csv"), encoding="utf-8-sig")
    sec("OAV_ref 敏感性逐维（D1_OAVref敏感性.csv）")
    L.append(d1.to_markdown(index=False))

    # ---- D4/D5/D6 ----
    sec("断链证据（D4）/表面效度（D5）/等级分布（D6）")
    L.append(pd.read_csv(ffile("D4_断链OAV证据.csv"), encoding="utf-8-sig").to_markdown(index=False))
    d6 = pd.read_csv(ffile("D6_等级分布分锚.csv"), encoding="utf-8-sig")
    d6["合计"] = d6["chem_anchor"] + d6["stat_anchor"]
    L.append("\nD6 等级分布（含合计）：\n")
    L.append(d6.to_markdown(index=False))
    item("0 级合计（F1 修正）", int(d6.loc[d6["level"] == 0, "合计"].iloc[0]), "D6")
    item("分布七项合计", [int(x) for x in d6["合计"]], "D6")

    # ---- S2 区间信息量 ----
    s2 = pd.read_csv(ffile("S2_区间信息量.csv"), encoding="utf-8-sig")
    sec("区间信息量（S2_区间信息量.csv）")
    item("全维中位宽度", float(s2["median_width"].median()), "S2")
    item("绿色维数（≤2.0）", f"{int((s2['median_width'] <= 2.0).sum())}/{len(s2)}", "S2")

    # ---- Q2 ----
    sec("问题 2（results/问题2_*.csv|json）")
    q2 = json.loads(rfile("问题2_汇总.json").read_text(encoding="utf-8"))
    for k in ["n_communities", "n_reps", "spearman_repro_max_raw口径", "sixcsv_cells", "sixcsv_dev_max",
              "mdi_overlap_top20", "mdi_rankcorr"]:
        item(k, q2.get(k), "results/问题2_汇总.json")
    item("负强对数", len(pd.read_csv(rfile("问题2_负强对披露.csv"), encoding="utf-8-sig")), "results/问题2_负强对披露.csv")
    item("jaccard_pre", q2["jaccard_pre"], "问题2_汇总.json")
    item("jaccard_post", q2["jaccard_post"], "问题2_汇总.json")
    item("tau_stats", q2["tau_stats"], "问题2_汇总.json")
    fa = pd.read_csv(rfile("_q2_ckpt_freq_all.csv"), encoding="utf-8-sig")
    top1 = fa.loc[fa.groupby(["dim", "method"])["count"].idxmax()]
    m = top1.groupby("method")["count"].mean() / 500
    item("Top-1 平均入选频率", {k: round(v, 3) for k, v in m.items()}, "_q2_ckpt_freq_all.csv Top-1 均值/500")
    jac = pd.read_csv(rfile("问题2_方法间Jaccard.csv"), encoding="utf-8-sig")
    L.append("\n方法间 Jaccard 表：\n")
    L.append(jac.to_markdown(index=False))

    # ---- Q3 ----
    sec("问题 3（results/问题3_*.csv|json）")
    qm = json.loads(rfile("问题3_质量门覆盖.json").read_text(encoding="utf-8"))
    item("过门风格数", f"{sum(1 for v in qm.values() if v['passed'])}/{len(qm)}", "问题3_质量门覆盖.json")
    nn = [v["nn_ratio"] for v in qm.values()]
    item("NN 比范围", [round(min(nn), 3), round(max(nn), 3)], "质量门覆盖.json")
    ks = [v["ks_pass_ratio"] for v in qm.values()]
    item("KS p≥0.05 占比范围", [min(ks), max(ks)], "质量门覆盖.json")
    lam = {v["lam_default"] for v in qm.values()}
    lamu = {v["lam_used"] for v in qm.values()}
    item("λ 分档缺省集合", sorted(lam), "质量门覆盖.json")
    item("λ 实用集合", sorted(lamu), "质量门覆盖.json")
    t4 = pd.read_csv(rfile("问题3_四件套评估.csv"), encoding="utf-8-sig")
    L.append("\n四件套评估（22 风格）：\n")
    L.append(t4.to_markdown(index=False))
    tq = pd.read_csv(rfile("问题3_缺陷约束严格口径.csv"), encoding="utf-8-sig")
    item("严格口径约束项", f"{int(tq['strict_ok'].sum())}/{len(tq)}", "问题3_缺陷约束严格口径.csv")
    mv = pd.read_csv(rfile("问题3_迁移结果.csv"), encoding="utf-8-sig")
    item("迁移款数", len(mv), "问题3_迁移结果.csv")
    item("可行集直接命中款数", int((mv["status"] != "投影精修(可行集空,严格口径边界)").sum()), "迁移结果 status")
    item("投影精修款数", int((mv["status"] == "投影精修(可行集空,严格口径边界)").sum()), "迁移结果 status")
    item("迁移距离中位", round(float(mv["dist_src_to_best"].median()), 2), "迁移结果 dist_src_to_best.median")
    gp = pd.read_csv(rfile("问题3_生成画像.csv"), encoding="utf-8-sig")
    item("画像单元数", len(gp), "问题3_生成画像.csv 行数")
    rb = json.loads(rfile("评审补强汇总.json").read_text(encoding="utf-8"))
    item("stale_hops 感官级约束", f"{rb['stale_hops']['ok']}/{rb['stale_hops']['n']}", "评审补强汇总.json")
    item("锚定ρ风格内符号保持", f"{rb['anchor_within']['sign_keep']}/{rb['anchor_within']['n']}（中位 {rb['anchor_within']['med_within']}）", "评审补强汇总.json")
    item("6.csv 风格内符号保持", f"{rb['sixcsv_within_signkeep']['keep']}/{rb['sixcsv_within_signkeep']['tot']}（{rb['sixcsv_within_signkeep']['rate']}）", "评审补强汇总.json")

    # ---- 2.csv 复现 ----
    v1 = json.loads(rfile("V1_validation.json").read_text(encoding="utf-8"))
    sec("复现证明")
    q2c = json.loads(rfile("问题2_复现证明_原始值口径.json").read_text(encoding="utf-8"))
    item("2.csv 复现", json.dumps(q2c, ensure_ascii=False)[:300], "问题2_复现证明_原始值口径.json")

    OUT.write_text("\n".join(L), encoding="utf-8")
    print("写入", OUT, len("\n".join(L)), "字符")


if __name__ == "__main__":
    sys.exit(main())
