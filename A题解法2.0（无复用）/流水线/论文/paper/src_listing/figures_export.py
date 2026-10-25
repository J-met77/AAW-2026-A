# -*- coding: utf-8 -*-
"""figures_export.py —— 契约 CSV 导出与对表（MOD-07 §二；MOD-00 §五 写者归属）。

自产件：F1a/F1b（源=中间档两件）、F2/F3（源=Q2 results，补缺语义：Q2 已直落则不重写）、
F5/S4（源=Q3 results）、F11/F12（契约 §5 尾注授权补充件）。
非自产件（F4/S1/S2/D1–D6，写者=q1_pipeline/q1_deepen）：verify_contract 在位 schema 对表
（缺失/越界→停机），不重算。
"""
from pathlib import Path

import pandas as pd

import figures_common as fc

# 19 契约件登记：文件名 -> (必备列名逐字, 行数判定)  行数=("exact", n) | ("min", n) | None
CONTRACT = {
    "F1a_量纲全景.csv": (["量纲类别", "列数", "检出限指纹值", "检出限重复列数"], ("exact", 4)),
    "F1b_校准对账.csv": (["列名", "胜出候选", "log10_中位相对偏差", "raw_中位相对偏差"], ("exact", 70)),
    "F2_网络节点.csv": (["node", "node_type", "community_id", "is_representative",
                         "weighted_degree"], ("exact", 231)),
    "F2_网络边.csv": (["src", "dst", "rho"], ("min", 1)),
    "F3_Jaccard.csv": (["版本", "配对", "jaccard"], ("exact", 2)),
    "F3_稳定性频率.csv": (["维度", "ENet_top3_freq", "GBM_top3_freq", "perm_top3_freq",
                           "ENet_top1_keep", "GBM_top1_keep", "perm_top1_keep"], ("exact", 50)),
    "F4_锚定分级表.csv": (["维度", "锚型", "锚定对象", "ρ", "置信标注"], ("exact", 50)),
    "F5_四件套.csv": (["风格", "NN比", "化学有效率", "KS_p05占比", "MMD_p", "聚合KS_p",
                       "通过"], ("exact", 22)),
    "S1_层0逐维性能对S3.csv": (["维度", "ENet_R2", "PLS_R2", "Ridge_R2", "S3_GB_R2",
                                "主模型"], ("exact", 50)),
    "S2_区间信息量.csv": (["维度", "中位区间宽", "预注册线(2.0)", "置信标注"], ("exact", 50)),
    "S4_质量门覆盖.csv": (["风格", "n", "λ", "NN比", "KS占比", "化学有效率", "通过",
                           "点名必过"], ("exact", 22)),
    "D1_OAVref敏感性.csv": (["维度", "逐格等级差异率(10vs100)", "ŝ排序Spearman"], ("min", 3)),
    "D2_V3结构对比.csv": (["dim_a", "dim_b", "rho_本文", "rho_5csv", "abs_gap"],
                        # 补裁-03：50 维全桥接全对 1225、成对删 NaN（常数维对）后 1081；
                        # 903（43 维）系规格旧口径澄清
                        ("exact", 1081)),
    "D3_双轨对照.csv": (["维度", "锚型", "spearman_直通vs重建"], ("exact", 50)),
    "D4_断链OAV证据.csv": (["对象", "类型", "超阈占比"], ("min", 4)),
    "D5_表面效度热图.csv": (["风格", "维度", "中位等级"], ("exact", 40)),
    "D6_等级分布分锚.csv": (["锚型", "维数"] + [f"等级{g}" for g in range(7)], ("min", 2)),
    "F11_真实风格谱对比.csv": (["风格", "维度", "真实中位等级", "生成等级中位"], ("min", 1)),
    "F12_迁移缺陷OAV对照.csv": (["源啤酒", "化合物", "OAV_源", "OAV_迁移", "达标"], ("exact", 44)),
}

# fig11 关键维名单（R13.6；D5 同名单）
KEY_DIMS = ["bitternes", "alcohol", "lactic", "acetic", "coriander",
            "orange", "X4vg", "stale_hops"]


def _skip_if_present(path: Path) -> bool:
    """补缺语义（单一写者原则）：Q1/Q2/Q3 管线已直落的契约件不重写。"""
    if path.exists():
        print(f"[figures_export] 已在位，跳过（单一写者）：{path.name}")
        return True
    return False


def export_dimension_panorama(derived_mid=None, figdata=None) -> None:
    """F1a_量纲全景 ← 中间档\\量纲全景_逐列minmax负值占比.csv + 检出限指纹_分布.csv + 量纲字典。"""
    mid = Path(derived_mid) if derived_mid else fc.DERIVED / "中间档"
    figdata = Path(figdata) if figdata else fc.FIGDATA
    out = figdata / "F1a_量纲全景.csv"
    if _skip_if_present(out):
        return
    pano = pd.read_csv(mid / "量纲全景_逐列minmax负值占比.csv", encoding="utf-8-sig")
    counts = pano.groupby("量纲类别", sort=False).size().reset_index(name="列数")
    lod = pd.read_csv(mid / "检出限指纹_分布.csv", encoding="utf-8-sig")
    row0 = lod.iloc[0]
    counts["检出限指纹值"] = float(row0["min值"])
    counts["检出限重复列数"] = int(row0["共享列数"])
    fc.write_contract(counts, out)
    print(f"[figures_export] F1a_量纲全景：{len(counts)} 类 {int(counts['列数'].sum())} 列")


def export_calibration_check(derived_mid=None, figdata=None) -> None:
    """F1b_校准对账 ← 中间档\\量纲对账明细.csv（70 共享列投影）。"""
    mid = Path(derived_mid) if derived_mid else fc.DERIVED / "中间档"
    figdata = Path(figdata) if figdata else fc.FIGDATA
    out = figdata / "F1b_校准对账.csv"
    if _skip_if_present(out):
        return
    det = pd.read_csv(mid / "量纲对账明细.csv", encoding="utf-8-sig")
    proj = det[["列名", "胜出候选", "log10候选中位相对偏差", "raw候选中位相对偏差"]].copy()
    proj.columns = ["列名", "胜出候选", "log10_中位相对偏差", "raw_中位相对偏差"]
    fc.write_contract(proj, out)
    print(f"[figures_export] F1b_校准对账：{len(proj)} 共享列")


def export_network(figdata=None, results=None, nodes=None, edges=None) -> None:
    """F2_网络节点/F2_网络边 ← Q2 直落件优先；缺则由调用方传入节点/边表（检查点重导）。"""
    figdata = Path(figdata) if figdata else fc.FIGDATA
    results = Path(results) if results else fc.RESULTS
    node_path, edge_path = figdata / "F2_网络节点.csv", figdata / "F2_网络边.csv"
    done = _skip_if_present(node_path) and _skip_if_present(edge_path)
    if done:
        return
    if nodes is None or edges is None:
        print("[figures_export] F2 不在位且未提供节点/边表（Q2 未直落）——由 verify_contract 对表兜底")
        return
    fc.write_contract(nodes, node_path)
    fc.write_contract(edges, edge_path)
    print(f"[figures_export] F2_网络节点 {len(nodes)} / F2_网络边 {len(edges)}")


def export_stability(figdata=None, results=None) -> None:
    """F3_Jaccard(2)/F3_稳定性频率(50) ← 问题2_方法间Jaccard.csv + 问题2_稳定性表.csv。"""
    figdata = Path(figdata) if figdata else fc.FIGDATA
    results = Path(results) if results else fc.RESULTS
    jac_out, freq_out = figdata / "F3_Jaccard.csv", figdata / "F3_稳定性频率.csv"
    if not _skip_if_present(jac_out):
        jac = pd.read_csv(results / "问题2_方法间Jaccard.csv", encoding="utf-8-sig")
        long_jac = pd.DataFrame({
            "版本": jac["版本"].astype(str),
            "配对": "三法平均",
            "jaccard": jac["平均"].astype(float),
        })
        fc.write_contract(long_jac, jac_out)
    if not _skip_if_present(freq_out):
        stab = pd.read_csv(results / "问题2_稳定性表.csv", encoding="utf-8-sig")
        cols = {"ENet": ["ENet_top3_freq", "ENet_top1_keep"],
                "GBM": ["GBM_top3_freq", "GBM_top1_keep"],
                "perm": ["perm_top3_freq", "perm_top1_keep"]}
        parts = []
        for m, (c3, c1) in cols.items():
            sub = stab[stab["方法"] == m][["维度", "bootstrap_top3_频率", "top1_保持频率"]].copy()
            sub.columns = ["维度", c3, c1]
            sub = sub.set_index("维度")
            parts.append(sub)
        freq = pd.concat(parts, axis=1).reset_index()
        ordered = ["ENet_top3_freq", "GBM_top3_freq", "perm_top3_freq",
                   "ENet_top1_keep", "GBM_top1_keep", "perm_top1_keep"]
        freq = freq[["维度"] + ordered]
        fc.write_contract(freq, freq_out)
        print(f"[figures_export] F3_稳定性频率 {len(freq)} 维 / F3_Jaccard 2 版")


def export_q3_gate(figdata=None, results=None) -> None:
    """F5_四件套(22)/S4_质量门覆盖(22) ← 问题3_四件套评估.csv + 问题3_质量门覆盖.json。"""
    import json
    figdata = Path(figdata) if figdata else fc.FIGDATA
    results = Path(results) if results else fc.RESULTS
    s4_out, f5_out = figdata / "S4_质量门覆盖.csv", figdata / "F5_四件套.csv"
    gate = json.loads((results / "问题3_质量门覆盖.json").read_text(encoding="utf-8"))
    if not _skip_if_present(s4_out):
        rows = [{"风格": s, "n": v["n"], "λ": v["λ"], "NN比": v["NN比"],
                 "KS占比": v["KS占比"], "化学有效率": v["化学有效率"],
                 "通过": v["通过"], "点名必过": v["点名必过"]} for s, v in gate.items()]
        fc.write_contract(pd.DataFrame(rows), s4_out)
    if not _skip_if_present(f5_out):
        four = pd.read_csv(results / "问题3_四件套评估.csv", encoding="utf-8-sig")
        four = four.set_index("风格")
        four["通过"] = [gate[s]["通过"] for s in four.index]
        four = four.reset_index()[["风格", "NN比", "化学有效率", "KS_p05占比",
                                   "MMD_p", "聚合KS_p", "通过"]]
        fc.write_contract(four, f5_out)
        print(f"[figures_export] S4/F5 各 {len(four)} 风格")


def export_style_contrast(figdata=None, results=None, att=None) -> None:
    """F11_真实风格谱对比 ← 问题3_生成画像.csv（生成侧）+ 问题1_感官评分表.csv 分风格中位
    （真实侧，风格标签取 附件\\1.csv tasting_category_fine；关键维 8=R13.6 名单）。"""
    figdata = Path(figdata) if figdata else fc.FIGDATA
    results = Path(results) if results else fc.RESULTS
    att = Path(att) if att else fc.ATT
    out = figdata / "F11_真实风格谱对比.csv"
    if _skip_if_present(out):
        return
    profile = pd.read_csv(results / "问题3_生成画像.csv", encoding="utf-8-sig")
    gen = profile[profile["维度"].isin(KEY_DIMS)][["风格", "维度", "等级中位"]]
    gen = gen.rename(columns={"等级中位": "生成等级中位"})
    machine = pd.read_csv(results / "问题1_感官评分表.csv", encoding="utf-8-sig")
    labels = pd.read_csv(att / "1.csv", encoding="utf-8-sig")[["beer", "tasting_category_fine"]]
    machine = machine.merge(labels, on="beer", how="left")
    key_cols = [d for d in KEY_DIMS if d in machine.columns]
    real = (machine.groupby("tasting_category_fine")[key_cols]
            .median().round().astype(int).stack().reset_index())
    real.columns = ["风格", "维度", "真实中位等级"]
    f11 = gen.merge(real, on=["风格", "维度"], how="left")
    f11 = f11[["风格", "维度", "真实中位等级", "生成等级中位"]]
    fc.write_contract(f11, out)
    print(f"[figures_export] F11_真实风格谱对比：{len(f11)} 行（{f11['风格'].nunique()} 风格×关键维）")


def export_transfer_oav(figdata=None, results=None) -> None:
    """F12_迁移缺陷OAV对照 ← 问题3_缺陷约束严格口径.csv（+迁移结果 路径补充列）。"""
    figdata = Path(figdata) if figdata else fc.FIGDATA
    results = Path(results) if results else fc.RESULTS
    out = figdata / "F12_迁移缺陷OAV对照.csv"
    if _skip_if_present(out):
        return
    strict = pd.read_csv(results / "问题3_缺陷约束严格口径.csv", encoding="utf-8-sig")
    # 防御式列名映射：C 写出为带括号枚举的长列名（"化合物(DMS/diacetyl/4VG/t2n)"），
    # 契约口径亦接受裸"化合物"——F12 输出一律归一为契约列名"化合物"。
    cmp_col = next((c for c in strict.columns
                    if c == "化合物" or c.startswith("化合物")), None)
    if cmp_col is None:
        raise RuntimeError("[figures_export] 严格口径件缺化合物列："
                           f"{list(strict.columns)}")
    strict = strict.rename(columns={cmp_col: "化合物"})
    f12 = strict[["源啤酒", "化合物", "OAV_源", "OAV_迁移", "达标"]].copy()
    route = pd.read_csv(results / "问题3_迁移结果.csv", encoding="utf-8-sig")
    route_map = dict(zip(route["源啤酒"].astype(str), route["直接命中/投影精修"].astype(str)))
    f12["路径"] = f12["源啤酒"].astype(str).map(route_map)
    fc.write_contract(f12, out)
    print(f"[figures_export] F12_迁移缺陷OAV对照：{len(f12)} 行")


def verify_contract(figdata=None) -> dict:
    """全部 19 契约件在位+行数/列名对表；缺失/越界→RuntimeError 停机（S-1）。"""
    figdata = Path(figdata) if figdata else fc.FIGDATA
    problems, files = [], []
    for name, (cols, row_rule) in CONTRACT.items():
        p = figdata / name
        if not p.exists():
            problems.append(f"{name}: 缺失")
            continue
        df = pd.read_csv(p, encoding="utf-8-sig")
        if list(df.columns)[:len(cols)] != cols and not set(cols).issubset(df.columns):
            problems.append(f"{name}: 列名不符（期望含 {cols}，实测 {list(df.columns)}）")
            continue
        if row_rule:
            kind, n = row_rule
            bad = (len(df) != n) if kind == "exact" else (len(df) < n)
            if bad:
                problems.append(f"{name}: 行数不符（期望 {kind} {n}，实测 {len(df)}）")
                continue
        files.append(name)
    if problems:
        raise RuntimeError(
            f"[figures_export] 契约件对表失败（{len(problems)} 项）: " + "; ".join(problems))
    return {"pass": True, "files": files}


def run() -> None:
    """入口：七导出器→verify_contract 对表收口。"""
    export_dimension_panorama()
    export_calibration_check()
    export_network()
    export_stability()
    export_q3_gate()
    export_style_contrast()
    export_transfer_oav()
    rep = verify_contract()
    print(f"[figures_export] 契约对表 PASS：{len(rep['files'])} 件在位")


if __name__ == "__main__":
    run()
