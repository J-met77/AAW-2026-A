# -*- coding: utf-8 -*-
"""合成 fixture 构造器（图表/校验自测专用，D7-图表校验工位）。

一切数字为 rng(seed=7) 生成的**合成数据**，仅用于 tests（渲染不抛错/校验门判定逻辑），
绝不写入 流水线\results 或 流水线\论文——真实数据集成由总控阶段执行。
schema 依据：接口契约 §3（有列名契约的照契约；无契约的由本文件声明，见 D7 报告）。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

FIX_SEED = 7


def _rng() -> np.random.Generator:
    return np.random.default_rng(FIX_SEED)


def _w(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def dims50() -> list:
    """50 个合成维度名（结构同 4.csv 规范名风格：前缀_名）。"""
    pre = ["A"] * 15 + ["F"] * 15
    names = [f"{p}_dim{i:02d}" for i, p in enumerate(pre, start=1)]
    tail = [
        "body", "bitternes", "co2", "aftertaste", "alcohol", "sweetness",
        "acidity", "dms", "metallic", "X4vg", "t2n", "diacetyl", "stale_hops",
        "orange", "coriander", "clove", "lactic", "acetic", "barnyard", "overall",
    ]
    return names + tail


# ---------------------------------------------------------------------------
# figures_data fixtures（渲染层输入）
# ---------------------------------------------------------------------------
def write_figures_data(figdata: Path) -> dict:
    """写全部渲染/深化图所需的 figures_data 契约 CSV，返回 {逻辑名: 路径}。"""
    rng = _rng()
    out: dict = {}

    # F1a 量纲全景：列名,量纲类别,n_loD（n_loD=检出限哨兵计数）
    cats = ["log10浓度"] * 12 + ["原始浓度"] * 6 + ["理化log10"] * 3 + ["派生汇总"] * 2 + ["标识符"] * 1
    rows = []
    for i, c in enumerate(cats):
        n_lod = int(rng.integers(3, 60)) if c == "log10浓度" else 0
        rows.append({"列名": f"col_{i:03d}", "量纲类别": c, "n_loD": n_lod})
    out["F1a"] = _w(pd.DataFrame(rows), figdata / "F1a_量纲全景.csv")

    # F1b 校准对账：列名,判定,rel_err
    rows = []
    for i in range(20):
        kind = "log10" if i < 10 else "raw"
        err = float(10 ** rng.uniform(-10.5, -9.3)) if kind == "log10" else float(10 ** rng.uniform(-9.5, -8.2))
        rows.append({"列名": f"shr_{i:02d}", "判定": kind, "rel_err": err})
    out["F1b"] = _w(pd.DataFrame(rows), figdata / "F1b_校准对账.csv")

    # S1 层0逐维性能（契约列名）
    n = 50
    enet = np.clip(rng.normal(0.16, 0.10, n), -0.05, 0.45)
    s1 = pd.DataFrame({
        "dim": dims50(),
        "pls_r2": np.clip(enet - 0.05 + rng.normal(0, 0.02, n), -0.1, 0.5),
        "pls_rho": np.clip(rng.normal(0.35, 0.10, n), 0.0, 0.7),
        "ridge_r2": np.clip(rng.normal(-0.02, 0.03, n), -0.2, 0.1),
        "enet_r2": enet,
        "bridge_r2_insample": np.clip(rng.normal(0.4, 0.12, n), 0.0, 0.8),
        "paper_GB": np.clip(enet + rng.normal(0.03, 0.05, n), -0.05, 0.5),
    })
    out["S1"] = _w(s1, figdata / "S1_层0逐维性能对S3.csv")

    # F2 网络节点/边（镜像 q2_pipeline 实际产物 schema：节点,列名,类别,加权度,总度,社区,是否代表 / 源,目标,权重）
    nodes = [f"n{i:02d}" for i in range(30)]
    comm = rng.integers(0, 5, 30)
    rep = {f"n{i:02d}" for i in (0, 5, 11, 17, 24)}
    f2n = pd.DataFrame({
        "节点": nodes,
        "列名": [f"compound_{i:02d}" for i in range(30)],
        "类别": ["化合物"] * 30,
        "加权度": np.round(rng.uniform(0, 8, 30), 3),
        "总度": rng.integers(0, 12, 30),
        "社区": comm,
        "是否代表": [x in rep for x in nodes],
    })
    out["F2_nodes"] = _w(f2n, figdata / "F2_网络节点.csv")
    edges = []
    for _ in range(60):
        a, b = rng.choice(30, 2, replace=False)
        edges.append({"源": nodes[int(a)], "目标": nodes[int(b)], "权重": round(float(rng.uniform(0.4, 0.9)), 3)})
    out["F2_edges"] = _w(pd.DataFrame(edges), figdata / "F2_网络边.csv")

    # F3 Jaccard / 稳定性频率（镜像 q2_pipeline 实际产物 schema：长表）
    f3_dims = [f"dim_{i:02d}" for i in range(4)]
    f3j_rows = []
    for d in f3_dims:
        for ver in ("去共线前", "去共线后"):
            for pair in ("ENet~MDI", "ENet~Perm", "MDI~Perm"):
                f3j_rows.append({"维度": d, "version": ver, "pair": pair,
                                 "jaccard": round(float(rng.uniform(0.0, 0.8)), 3)})
    out["F3_jaccard"] = _w(pd.DataFrame(f3j_rows), figdata / "F3_Jaccard.csv")
    f3f_rows = []
    for d in f3_dims:
        for meth in ("ENet 系数", "GBM MDI"):
            for memb in ("m_a", "m_b", "m_c"):
                f3f_rows.append({"维度": d, "方法": meth, "成员": memb,
                                 "频率": round(float(rng.uniform(0.0, 0.9)), 3)})
    out["F3_freq"] = _w(pd.DataFrame(f3f_rows), figdata / "F3_稳定性频率.csv")

    # S4 质量门覆盖 / F5 四件套（本文件声明的 schema）
    styles = [f"style_{i:02d}" for i in range(22)]
    named = {"style_00": "Tripel", "style_01": "Kriek", "style_02": "Lambic", "style_03": "Pils/Lager"}
    s4 = pd.DataFrame({
        "style": [named.get(s, s) for s in styles],
        "n": rng.integers(3, 31, 22),
        "nn_ratio": np.round(rng.uniform(0.5, 1.9, 22), 3),
        "ks_pass_ratio": np.round(rng.uniform(0.80, 1.0, 22), 3),
        "chem_ok": [1] * 22,
        "passed": [True] * 22,
    })
    out["S4"] = _w(s4, figdata / "S4_质量门覆盖.csv")
    f5 = pd.DataFrame({
        "style": [named.get(s, s) for s in styles],
        "nn_ratio": s4["nn_ratio"],
        "chem_validity": np.round(rng.uniform(0.97, 1.0, 22), 4),
        "mmd_p": np.round(rng.uniform(0.05, 0.9, 22), 4),
        "ks_pass_ratio": s4["ks_pass_ratio"],
    })
    out["F5"] = _w(f5, figdata / "F5_四件套.csv")

    # Q1 深化族（契约列名）
    d50 = dims50()
    kinds = ["语义直锚"] * 9 + ["类OAV"] * 16 + ["统计锚"] * 25
    rng.shuffle(kinds)
    f4 = pd.DataFrame({
        "dim": d50, "kind": kinds,
        "compound": ["c"] * 50, "basis": ["b"] * 50,
        "rho": np.round(rng.uniform(0.05, 0.6, 50), 3),
        "grade": ["一级锚"] * 50,
    })
    out["F4"] = _w(f4, figdata / "F4_锚定分级表.csv")

    d1 = pd.DataFrame({
        "dim": d50,
        "diff_rate": np.round(rng.uniform(0.3, 1.0, 50), 3),
        "max_diff": rng.integers(1, 5, 50),
        "median_L10": np.round(rng.uniform(-0.2, 0.2, 50), 3),
        "median_L100": np.round(rng.uniform(-0.2, 0.2, 50), 3),
    })
    out["D1"] = _w(d1, figdata / "D1_OAVref敏感性.csv")

    m = 120
    rr = np.round(rng.uniform(-0.6, 0.9, m), 3)
    d2 = pd.DataFrame({
        "dim_i": rng.choice(d50, m), "dim_k": rng.choice(d50, m),
        "rho_rebuild": rr,
        "rho_official": np.clip(rr + rng.normal(0, 0.12, m), -1, 1).round(3),
    })
    out["D2"] = _w(d2, figdata / "D2_V3结构对比.csv")

    d4 = pd.DataFrame({
        "dim": ["dms", "diacetyl", "t2n"],
        "compound": ["dimethyl sulfide", "diacetyl", "X.E..2.nonenal"],
        "rho": [0.05, -0.02, 0.04],
        "pct_oav_gt1": [0.12, 0.03, 0.05],
        "median_oav": [0.2, 0.1, 0.15],
        "max_oav": [3.0, 1.2, 0.9],
    })
    out["D4"] = _w(d4, figdata / "D4_断链OAV证据.csv")

    d5 = pd.DataFrame({"风格": ["Tripel", "Kriek", "Lambic", "Pils/Lager", "Blond"]})
    for k, dim in enumerate(["bitternes", "alcohol", "co2", "lactic", "acetic", "barnyard", "clove", "orange"]):
        d5[dim] = np.round(rng.uniform(0.5, 4.5, 5), 2)
    out["D5"] = _w(d5, figdata / "D5_表面效度热图.csv")

    d6 = pd.DataFrame({
        "level": list(range(7)),
        "chem_anchor": [300, 200, 400, 450, 300, 700, 750],
        "stat_anchor": [150, 120, 180, 200, 160, 300, 340],
    })
    out["D6"] = _w(d6, figdata / "D6_等级分布分锚.csv")

    s2 = pd.DataFrame({
        "dim": d50,
        "median_width": np.round(rng.uniform(1.0, 2.6, 50), 3),
        "p_le2": np.round(rng.uniform(0.5, 1.0, 50), 3),
    })
    out["S2"] = _w(s2, figdata / "S2_区间信息量.csv")
    return out


# ---------------------------------------------------------------------------
# results fixtures（m7 / 校验门输入）
# ---------------------------------------------------------------------------
def write_results(results: Path, n_beers: int = 250, dims: list | None = None) -> dict:
    """写三问 results 合成交付物（Q1 机读层/区间层 + 验证族 json + Q2/Q3 件）。

    dims 缺省用合成维名（figures/m7 测试足够）；校验门测试须传模板实测 50 真实规范维名。
    """
    rng = _rng()
    out: dict = {}
    d50 = list(dims) if dims is not None else dims50()

    # Q1 机读层：250×51 整数 0–6
    levels = rng.integers(0, 7, size=(n_beers, 50))
    mach = pd.DataFrame(levels, columns=d50)
    mach.insert(0, "beer", list(range(1, n_beers + 1)))
    out["machine"] = _w(mach, results / "问题1_感官评分表.csv")

    # Q1 区间层：50×(s,ci_lo,ci_hi) + 附录 A/F_acetaldehyde
    rows = []
    for i in range(n_beers):
        r = {"beer": i + 1}
        for d in d50:
            s = float(levels[i, d50.index(d)])
            lo = max(0.0, s - float(rng.uniform(0.5, 1.5)))
            hi = min(6.0, s + float(rng.uniform(0.5, 1.5)))
            r[f"{d}_s"] = s
            r[f"{d}_ci_lo"] = lo
            r[f"{d}_ci_hi"] = hi
        for d in ("A_acetaldehyde", "F_acetaldehyde"):
            lv = int(rng.integers(0, 7))
            r[f"{d}_等级"] = lv
            r[f"{d}_s"] = float(lv)
            r[f"{d}_ci_lo"] = float(max(0, lv - 1))
            r[f"{d}_ci_hi"] = float(min(6, lv + 1))
            r[f"{d}_置信标注"] = "附录维：纯化学锚定降置信（OAV_ref 两档区间）"
        rows.append(r)
    out["interval"] = _w(pd.DataFrame(rows), results / "问题1_连续分与区间.csv")

    # Q1 验证族 json（契约 §3 键名；数值为合成值）
    v1 = {
        "n_chem_anchor": 25, "n_stat_anchor": 25,
        "V1_化学vs统计_加权κ_均值": 0.121, "V1_可计算维数": 50,
        "V2_等级翻转率": 0.309, "V2b_跳级率_|d|>=2": 0.081, "V2c_最大跳级": 3,
        "V1b_锚定ρ_CI": {"rho_中位": [0.21, 0.43]},
        "V3_结构相关vs5csv": 0.798,
        "V5_表面效度": {"Tripel": {"bitternes": 2.1}},
        "V6_区间中位宽度": 2.02, "V6_宽度≤2占比": 0.97,
        "D1_OAVref敏感性": {"平均等级差异率": 0.751, "化学锚维维度间结构相关_10vs100": 0.779},
        "D2_V3结构对比_n对": 1225,
        "D3_双轨对照": {"rho_中位": 0.487, "rho_化学锚中位": 0.588, "rho_统计锚中位": 0.461},
        "D4_断链证据": {
            "断链维数": 3, "pct_oav_gt1_中位": 0.05,
            "背景_全部阈值化合物_pct_oav_gt1_中位": 0.31,
        },
    }
    p = results / "问题1_验证族.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v1, ensure_ascii=False, indent=1), encoding="utf-8")
    out["v1_json"] = p

    # Q2 件
    t3 = pd.DataFrame({"维度": d50})
    for c in ("top1", "top2", "top3"):
        t3[c] = [f"cand_{i}" for i in range(50)]
        t3[f"{c}_频率"] = np.round(rng.uniform(0.1, 0.5, 50), 3)
    out["top3"] = _w(t3, results / "问题2_Top3清单.csv")
    jac = pd.DataFrame({"version": ["去共线前", "去共线后"], "ENet~GBM": [0.15, 0.24], "ENet~Permutation": [0.12, 0.20]})
    out["jaccard"] = _w(jac, results / "问题2_方法间Jaccard.csv")
    q2 = {
        "n_communities": 12, "n_representatives": 9,
        "jaccard_pre": 0.148, "jaccard_post": 0.231,
        "top1_freq": {"ENet": 0.44, "GBM": 0.38, "Permutation": 0.31},
        "负强对数": 89,
    }
    p = results / "问题2_汇总.json"
    # 镜像真实写方口径（q2_pipeline：encoding="utf-8-sig"，带 BOM）
    p.write_text(json.dumps(q2, ensure_ascii=False, indent=1), encoding="utf-8-sig")
    out["q2_json"] = p
    # 镜像真实复现证明键集（含 n_cells 大整数—— naive max 会把它们误当偏差）
    repro = {
        "口径": "1.csv 原始值 pairwise-complete Spearman",
        "n_cells_2csv": 26565, "max_abs_dev_2csv": 5.2e-16, "mean_abs_dev_2csv": 4.1e-16,
        "n_cells_6csv": 2200, "max_abs_dev_6csv": 6.1e-16, "mean_abs_dev_6csv": 5.0e-16,
        "threshold": 6.7e-16, "pass": True,
    }
    p = results / "问题2_复现证明_原始值口径.json"
    p.write_text(json.dumps(repro, ensure_ascii=False, indent=1), encoding="utf-8-sig")
    out["repro_json"] = p

    # Q3 件
    gate = {}
    named = ["Tripel", "Kriek", "Lambic", "Pils/Lager"]
    for i, s in enumerate(styles_all()):
        gate[s] = {
            "n": int(3 + i % 28),
            "nn_ratio": round(float(0.6 + 0.05 * (i % 9)), 3),
            "ks_pass_ratio": round(float(0.82 + 0.005 * (i % 30)), 3),
            "chem_validity": 1.0,
            "passed": True,
        }
    for s, r in zip(named, (0.84, 0.76, 0.70, 0.76)):
        gate[s]["nn_ratio"] = r
    p = results / "问题3_质量门覆盖.json"
    # 镜像真实写方口径（q3_pipeline：encoding="utf-8-sig"，带 BOM）
    p.write_text(json.dumps(gate, ensure_ascii=False, indent=1), encoding="utf-8-sig")
    out["gate_json"] = p

    rows = []
    for b in range(1, 12):
        for c, base in zip(("DMS", "diacetyl", "X4vg", "t2n"), (2.0, 1.5, 1.2, 0.8)):
            oav_src = round(float(base * rng.uniform(0.7, 1.4)), 4)
            oav_mig = round(float(oav_src * rng.uniform(0.3, 0.95)), 4)
            rows.append({"beer": b, "化合物": c, "阈值档": "官方档1", "阈值": 1.0, "单位": "ug/L",
                         "conc_源": oav_src, "conc_迁移": oav_mig,
                         "OAV_源": oav_src, "OAV_迁移": oav_mig,
                         "strict_ok": oav_mig <= oav_src, "sensitive_ok": True})
    out["defect"] = _w(pd.DataFrame(rows), results / "问题3_缺陷约束严格口径.csv")

    mig = pd.DataFrame({"beer": list(range(1, 12)), "oav_t2n_source": [0.8] * 11, "oav_t2n_migrated": [0.5] * 11})
    out["migrate"] = _w(mig, results / "问题3_迁移结果.csv")

    stale = pd.DataFrame({
        "beer": list(range(1, 12)),
        "等级_源": [1] * 11,
        "等级_迁移": [1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2],
        "ok": [True] * 8 + [False] * 3,
    })
    out["stale"] = _w(stale, results / "问题3_缺陷约束感官级stale_hops.csv")

    fid = pd.DataFrame({
        "style": ["s"] * 6, "对比对象": ["列独立", "列独立", "均值噪声", "均值噪声", "真实对半", "真实对半"],
        "spearman": [0.23, 0.31, 0.02, 0.03, 0.44, 0.57],
    })
    out["fidelity"] = _w(fid, results / "问题3_相关结构保真对照.csv")

    q3 = {
        "迁移有效性_中位距离_源_vs_目标": [22.1, 13.9],
        "迁移有效性_成立款数": 10,
        "迁移有效性_中位缩短率": 0.371,
        "质量门通过数": 22, "质量门总数": 22,
    }
    p = results / "问题3_汇总.json"
    # 镜像真实写方口径（q3_pipeline：encoding="utf-8-sig"，带 BOM）
    p.write_text(json.dumps(q3, ensure_ascii=False, indent=1), encoding="utf-8-sig")
    out["q3_json"] = p
    return out


def styles_all() -> list:
    """22 个合成风格名（前 4 为点名风格）。"""
    named = ["Tripel", "Kriek", "Lambic", "Pils/Lager"]
    return named + [f"style_{i:02d}" for i in range(18)]


# ---------------------------------------------------------------------------
# 卡片版 xlsx fixture（P06b 校验对象；构造与校验路径独立，真源=机读层 CSV+模板）
# ---------------------------------------------------------------------------
CARD_ONLY_DIMS = ("A_acetaldehyde", "F_acetaldehyde")


def inject_cache(xlsx_path, cache: dict, sheet_name: str = "summary") -> None:
    """XML 层缓存值注入：openpyxl 写的公式格 <v></v> 为空 → 替换为 <v>值</v>。

    与规格 §3.7 "保存后 XML 缓存值注入"同机制的最小实现（fixture 用）。
    """
    import re
    import zipfile

    p = Path(xlsx_path)
    zin = zipfile.ZipFile(p)
    wbxml = zin.read("xl/workbook.xml").decode("utf-8")
    rid = None
    for tag in re.finditer(r"<sheet\b[^>]*/>", wbxml):
        t = tag.group(0)
        if f'name="{sheet_name}"' in t:
            m = re.search(r'r:id="(rId\d+)"', t)
            rid = m.group(1) if m else None
    if rid is None:
        raise RuntimeError(f"workbook.xml 未找到 sheet {sheet_name}")
    rels = zin.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    target = None
    for tag in re.finditer(r"<Relationship\b[^>]*/>", rels):
        t = tag.group(0)
        if f'Id="{rid}"' in t:
            m = re.search(r'Target="([^"]+)"', t)
            target = m.group(1)
    if target is None:
        raise RuntimeError(f"rels 未找到 {rid}")
    target = target.lstrip("/")
    if not target.startswith("xl/"):
        target = "xl/" + target
    xmltext = zin.read(target).decode("utf-8")
    for coord, val in cache.items():
        pat = re.compile(
            r'(<c r="' + re.escape(coord) + r'"[^>]*>)(<f>[^<]*</f>)(<v\s*/>|<v>[^<]*</v>)?'
        )
        xmltext, n_sub = pat.subn(lambda mo: mo.group(1) + mo.group(2) + f"<v>{val}</v>", xmltext, count=1)
        if n_sub != 1:
            raise RuntimeError(f"缓存注入失败：{sheet_name}!{coord}")
    tmp = p.with_name(p.stem + "_inj.tmp.xlsx")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == target:
                data = xmltext.encode("utf-8")
            zout.writestr(item, data)
    zin.close()
    tmp.replace(p)


def _card_level(dim, row_m, row_i):
    if dim in CARD_ONLY_DIMS:
        return int(row_i[f"{dim}_等级"])
    return int(row_m[dim])


def build_card(card_path, layout, machine_df, interval_df, n_cards: int = 250,
               break_mode: str | None = None) -> Path:
    """按模板派生 layout 构造合规卡片版 xlsx（含缓存注入）。

    break_mode ∈ {None, display_value, missing_tick, extra_tick, tick_at_zero,
    sub_mark, sheet_order, beer_num, barnyard, summary_formula, no_cache}
    """
    import openpyxl

    mach_idx = machine_df.set_index("beer")
    itv_idx = interval_df.set_index("beer")
    # 勾位类破坏需目标行等级满足前提（≥1 或 =0），确定性搜索首个满足的 beer
    brk_pos = brk_zero = None
    for n in range(1, n_cards + 1):
        lv = int(mach_idx.loc[n, "A_malt_all"])
        if brk_pos is None and lv >= 1:
            brk_pos = n
        if brk_zero is None and lv == 0:
            brk_zero = n
        if brk_pos is not None and brk_zero is not None:
            break
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for n in range(1, n_cards + 1):
        ws = wb.create_sheet(f"beer_{n}")
        ws["R3"] = "Beer#:"
        ws["S3"] = 999 if (break_mode == "beer_num" and n == 3) else n
        row_m = mach_idx.loc[n]
        row_i = itv_idx.loc[n]
        for dim, info in layout["cards"].items():
            lvl = _card_level(dim, row_m, row_i)
            if break_mode == "display_value" and n == 1 and dim == "A_malt_all":
                lvl = (lvl + 1) % 7
            ws[info["cell"]] = int(lvl)
            if info["kind"] == "strength":
                ticks = info["ticks"]
                if lvl >= 1:
                    skip_tick = (break_mode == "missing_tick" and n == brk_pos
                                 and dim == "A_malt_all")
                    if not skip_tick:
                        ws[ticks[str(lvl)]] = "x"
                    if break_mode == "extra_tick" and n == brk_pos and dim == "A_malt_all":
                        other = str(1 if lvl != 1 else 2)
                        ws[ticks[other]] = "x"
                elif break_mode == "tick_at_zero" and n == brk_zero and dim == "A_malt_all":
                    ws[ticks["3"]] = "x"
            else:
                mark = lvl > 0
                if break_mode == "sub_mark" and n == 2 and dim == "A_malt_grain":
                    mark = not mark
                if mark:
                    ws[info["mark"]] = "x"
    ws = wb.create_sheet("summary")
    ws["A1"] = "Beer"
    for dim, info in layout["expected_summary"].items():
        ws[f'{info["col"]}1'] = dim
    ws[f'{layout["comments"]["col"]}1'] = "comments"
    for n in range(1, n_cards + 1):
        r = n + 1
        ws[f"A{r}"] = n
        for dim, info in layout["expected_summary"].items():
            f = info["formula"].replace("beer_1!", f"beer_{n}!")
            if break_mode == "barnyard" and dim == "barnyard":
                f = f.replace("$AG$90", "$AG$76")
            if break_mode == "summary_formula" and dim == "A_malt_all" and n == 4:
                f = "=beer_4!$Q$10"
            ws[f'{info["col"]}{r}'] = f
        ws[f'{layout["comments"]["col"]}{r}'] = layout["comments"]["formula"].replace("beer_1!", f"beer_{n}!")
    if break_mode == "sheet_order":
        wb.move_sheet("summary", offset=-3)
    wb.save(card_path)
    if break_mode != "no_cache":
        cache = {}
        for dim, info in layout["expected_summary"].items():
            for n in range(1, n_cards + 1):
                cache[f'{info["col"]}{n + 1}'] = int(mach_idx.loc[n, dim])
        inject_cache(card_path, cache)
    return card_path
