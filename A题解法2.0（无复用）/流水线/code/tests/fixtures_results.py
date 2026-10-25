# -*- coding: utf-8 -*-
"""D 包测试夹具库：按契约 §5 / MOD-02/03/04/05/06 §四 schema 合成最小契约件与 results 产物。

只写合成数据（fixture 态并行开发，不读真实附件/results 真件）。
命名与列名一律逐字对 MOD 规格；行数为最小可渲染/可校验规模。
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

# ---- 合成名册（真实规模：50 维/22 风格/231 节点/8 关键维） ----
DIMS50 = [f"dim_{i:02d}" for i in range(1, 51)]
DIMS6 = DIMS50[:6]
KEY8 = ["bitternes", "alcohol", "lactic", "acetic", "coriander", "orange", "X4vg", "stale_hops"]
GRADES = list(range(7))
CONF_DOMAIN = ["一级锚", "二级锚", "统计锚", "断链-统计锚"]
APPENDIX_NOTE = "附录维：纯化学锚定降置信"
STYLES22 = [f"style_{i:02d}" for i in range(1, 23)]
STYLES22[:4] = ["Tripel", "Kriek", "Lambic", "Pils/Lager"]
STYLES6 = STYLES22[:6]
BEERS11 = [f"beer_{i}" for i in range(1, 12)]
PALATE_COLS = ["palate_acetaldehyde", "palate_acetate", "palate_dentist"]


def write_csv(df: pd.DataFrame, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def read_csv(path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig")


def write_json(obj, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------- figures_data 契约件（17 件 schema 逐字） ----------------

def write_s2(figdata, dims=None):
    """S2_区间信息量：维度,中位区间宽,预注册线(2.0),置信标注（MOD-02 §四，50 行）。"""
    dims = dims or DIMS50
    rng = np.random.default_rng(2317)
    df = pd.DataFrame({
        "维度": dims,
        "中位区间宽": np.round(rng.uniform(0.5, 3.0, len(dims)), 2),
        "预注册线(2.0)": 2.0,
        "置信标注": [CONF_DOMAIN[i % 4] for i in range(len(dims))],
    })
    return write_csv(df, Path(figdata) / "S2_区间信息量.csv")


def write_s1(figdata, dims=None):
    """S1_层0逐维性能对S3：维度,ENet_R2,PLS_R2,Ridge_R2,S3_GB_R2,主模型（50 行）。"""
    dims = dims or DIMS50
    rng = np.random.default_rng(2301)
    df = pd.DataFrame({
        "维度": dims,
        "ENet_R2": np.round(rng.uniform(0.0, 0.35, len(dims)), 3),
        "PLS_R2": np.round(rng.uniform(0.0, 0.25, len(dims)), 3),
        "Ridge_R2": np.round(rng.uniform(-0.05, 0.10, len(dims)), 3),
        "S3_GB_R2": np.round(rng.uniform(0.05, 0.30, len(dims)), 3),
        "主模型": ["ENet"] * len(dims),
    })
    return write_csv(df, Path(figdata) / "S1_层0逐维性能对S3.csv")


def write_f4(figdata, dims=None):
    """F4_锚定分级表：维度,锚型,锚定对象,ρ,置信标注（50 行）。"""
    dims = dims or DIMS50
    rng = np.random.default_rng(2304)
    df = pd.DataFrame({
        "维度": dims,
        "锚型": [CONF_DOMAIN[i % 4] for i in range(len(dims))],
        "锚定对象": [f"cmp_{i}" for i in range(len(dims))],
        "ρ": np.round(rng.uniform(-0.05, 0.6, len(dims)), 3),
        "置信标注": [CONF_DOMAIN[i % 4] for i in range(len(dims))],
    })
    return write_csv(df, Path(figdata) / "F4_锚定分级表.csv")


def write_f1a(figdata, counts=None, lod_value=-1.817819, lod_cols=142):
    """F1a_量纲全景：量纲类别,列数,检出限指纹值,检出限重复列数（D3 授权补充列）。"""
    counts = counts or {"log10浓度": 173, "原始浓度": 48, "理化log10": 6, "派生汇总": 4}
    df = pd.DataFrame({
        "量纲类别": list(counts),
        "列数": list(counts.values()),
        "检出限指纹值": lod_value,
        "检出限重复列数": lod_cols,
    })
    return write_csv(df, Path(figdata) / "F1a_量纲全景.csv")


def write_f1b(figdata, n=70):
    """F1b_校准对账：列名,胜出候选,log10_中位相对偏差,raw_中位相对偏差。"""
    rng = np.random.default_rng(2311)
    df = pd.DataFrame({
        "列名": [f"cmp_{i}" for i in range(n)],
        "胜出候选": ["log10" if i % 2 == 0 else "raw" for i in range(n)],
        "log10_中位相对偏差": rng.uniform(0, 0.01, n),
        "raw_中位相对偏差": rng.uniform(0, 2.0, n),
    })
    return write_csv(df, Path(figdata) / "F1b_校准对账.csv")


def write_f2(figdata, n_nodes=231, tau_edges=None):
    """F2_网络节点(231)/F2_网络边：node,node_type,community_id,is_representative,weighted_degree；src,dst,rho。"""
    rng = np.random.default_rng(2302)
    types = ["化合物", "理化", "Σ汇总"]
    nodes = pd.DataFrame({
        "node": [f"n{i}" for i in range(n_nodes)],
        "node_type": [types[i % 3] for i in range(n_nodes)],
        "community_id": rng.integers(0, max(2, n_nodes // 5), n_nodes),
        "is_representative": rng.random(n_nodes) < 0.5,
        "weighted_degree": np.round(rng.uniform(0.4, 25.0, n_nodes), 3),
    })
    rows, seen = [], set()
    for _ in range(n_nodes * 2):
        a, b = rng.integers(0, n_nodes, 2)
        if a == b:
            continue
        k = (min(a, b), max(a, b))
        if k in seen:
            continue
        seen.add(k)
        rows.append({"src": f"n{a}", "dst": f"n{b}", "rho": round(rng.uniform(0.4, 0.99), 4)})
    edges = pd.DataFrame(rows)
    write_csv(nodes, Path(figdata) / "F2_网络节点.csv")
    write_csv(edges, Path(figdata) / "F2_网络边.csv")
    return nodes, edges


def write_f3(figdata):
    """F3_Jaccard(2)：版本,配对,jaccard；F3_稳定性频率(50)：维度+6 频率列。"""
    jac = pd.DataFrame({
        "版本": ["去共线前", "去共线后"],
        "配对": ["三法平均", "三法平均"],
        "jaccard": [0.172, 0.238],
    })
    rng = np.random.default_rng(2303)
    freq = pd.DataFrame({
        "维度": DIMS50,
        "ENet_top3_freq": np.round(rng.uniform(0.1, 0.8, 50), 3),
        "GBM_top3_freq": np.round(rng.uniform(0.1, 0.8, 50), 3),
        "perm_top3_freq": np.round(rng.uniform(0.1, 0.8, 50), 3),
        "ENet_top1_keep": np.round(rng.uniform(0.2, 0.6, 50), 3),
        "GBM_top1_keep": np.round(rng.uniform(0.2, 0.6, 50), 3),
        "perm_top1_keep": np.round(rng.uniform(0.2, 0.6, 50), 3),
    })
    write_csv(jac, Path(figdata) / "F3_Jaccard.csv")
    write_csv(freq, Path(figdata) / "F3_稳定性频率.csv")
    return jac, freq


def write_s4_f5(figdata, styles=None):
    """S4_质量门覆盖(22)：风格,n,λ,NN比,KS占比,化学有效率,通过,点名必过；F5_四件套：同四件套+通过。"""
    styles = styles or STYLES22
    rng = np.random.default_rng(2320)
    s4 = pd.DataFrame({
        "风格": styles,
        "n": rng.integers(3, 31, len(styles)),
        "λ": [0.5 if i % 2 else 0.85 for i in range(len(styles))],
        "NN比": np.round(rng.uniform(0.5, 1.9, len(styles)), 3),
        "KS占比": np.round(rng.uniform(0.82, 1.0, len(styles)), 3),
        "化学有效率": [1.0] * len(styles),
        "通过": [True] * len(styles),
        "点名必过": [s in ("Tripel", "Kriek", "Lambic", "Pils/Lager") for s in styles],
    })
    f5 = pd.DataFrame({
        "风格": styles,
        "NN比": s4["NN比"],
        "化学有效率": s4["化学有效率"],
        "KS_p05占比": s4["KS占比"],
        "MMD_p": np.round(rng.uniform(0.05, 0.9, len(styles)), 3),
        "聚合KS_p": np.round(rng.uniform(0.05, 0.9, len(styles)), 3),
        "通过": [True] * len(styles),
    })
    write_csv(s4, Path(figdata) / "S4_质量门覆盖.csv")
    write_csv(f5, Path(figdata) / "F5_四件套.csv")
    return s4, f5


def write_f11(figdata, styles=None, dims=None):
    """F11_真实风格谱对比：风格,维度,真实中位等级,生成等级中位（22×8 关键维）。"""
    styles = styles or STYLES22
    dims = dims or KEY8
    rng = np.random.default_rng(2311 + 1)
    rows = [{"风格": s, "维度": d,
             "真实中位等级": int(rng.integers(0, 7)),
             "生成等级中位": int(rng.integers(0, 7))}
            for s in styles for d in dims]
    return write_csv(pd.DataFrame(rows), Path(figdata) / "F11_真实风格谱对比.csv")


def write_f12(figdata, beers=None, compounds=("DMS", "diacetyl", "4VG", "t2n")):
    """F12_迁移缺陷OAV对照：源啤酒,化合物,OAV_源,OAV_迁移,达标（+路径 D3 授权补充列）。44 行=11×4。"""
    beers = beers or BEERS11
    rng = np.random.default_rng(2312)
    rows = []
    for b in beers:
        for c in compounds:
            src = round(float(10 ** rng.uniform(-1, 2)), 4)
            ok = bool(rng.random() < 0.8)
            tgt = round(src * float(rng.uniform(0.2, 1.0)) if ok
                        else src * float(rng.uniform(1.1, 2.0)), 4)
            rows.append({"源啤酒": b, "化合物": c, "OAV_源": src,
                         "OAV_迁移": tgt, "达标": ok, "路径": "直接命中" if ok else "投影精修"})
    return write_csv(pd.DataFrame(rows), Path(figdata) / "F12_迁移缺陷OAV对照.csv")


def write_d1(figdata, chem_dims=None):
    """D1_OAVref敏感性：维度,逐格等级差异率(10vs100),ŝ排序Spearman；首两行汇总（__均值__/__维度间结构相关__）。"""
    chem_dims = chem_dims or DIMS6[:3]
    rng = np.random.default_rng(2321)
    body = pd.DataFrame({
        "维度": chem_dims,
        "逐格等级差异率(10vs100)": np.round(rng.uniform(0.5, 0.9, len(chem_dims)), 3),
        "ŝ排序Spearman": [1.000] * len(chem_dims),
    })
    head = pd.DataFrame({
        "维度": ["__均值__", "__维度间结构相关__"],
        "逐格等级差异率(10vs100)": [round(float(body.iloc[:, 1].mean()), 3), np.nan],
        "ŝ排序Spearman": [np.nan, 0.782],
    })
    return write_csv(pd.concat([head, body], ignore_index=True),
                     Path(figdata) / "D1_OAVref敏感性.csv")


def write_d2(figdata, n_pairs=1081):
    """D2_V3结构对比：dim_a,dim_b,rho_本文,rho_5csv,abs_gap。

    补裁-03 口径：50 维全桥接全对 1225、成对删 NaN（常数维对）后 1081 行；
    903（43 维）系规格旧口径。C(47,2)=1081。"""
    rng = np.random.default_rng(2322)
    m = int((1 + (1 + 8 * n_pairs) ** 0.5) / 2)  # 反解维度数
    dims = [f"dim_{i}" for i in range(m)]
    rows = []
    for i in range(m):
        for j in range(i + 1, m):
            a = round(float(rng.uniform(-0.9, 0.95)), 4)
            b = round(float(np.clip(a + rng.normal(0, 0.15), -1, 1)), 4)
            rows.append({"dim_a": dims[i], "dim_b": dims[j],
                         "rho_本文": a, "rho_5csv": b,
                         "abs_gap": round(abs(a - b), 4)})
    return write_csv(pd.DataFrame(rows), Path(figdata) / "D2_V3结构对比.csv")


def write_d3(figdata, dims=None):
    """D3_双轨对照：维度,锚型,spearman_直通vs重建（50 行）。"""
    dims = dims or DIMS50
    rng = np.random.default_rng(2323)
    df = pd.DataFrame({
        "维度": dims,
        "锚型": [CONF_DOMAIN[i % 4] for i in range(len(dims))],
        "spearman_直通vs重建": np.round(rng.uniform(0.2, 0.9, len(dims)), 3),
    })
    return write_csv(df, Path(figdata) / "D3_双轨对照.csv")


def write_d4(figdata, broken=("dms", "diacetyl", "t2n"), n_bg=43):
    """D4_断链OAV证据：对象,类型,超阈占比（断链维+背景化合物+背景中位）。"""
    rng = np.random.default_rng(2324)
    rows = [{"对象": d, "类型": "断链维", "超阈占比": round(float(rng.uniform(0.85, 1.0)), 3)}
            for d in broken]
    bg = [round(float(rng.uniform(0.0, 0.6)), 3) for _ in range(n_bg)]
    rows += [{"对象": f"cmp_{i}", "类型": "背景化合物", "超阈占比": v} for i, v in enumerate(bg)]
    rows.append({"对象": "__背景中位__", "类型": "背景中位",
                 "超阈占比": round(float(np.median(bg)), 3)})
    return write_csv(pd.DataFrame(rows), Path(figdata) / "D4_断链OAV证据.csv")


def write_d5(figdata, styles=None, dims=None):
    """D5_表面效度热图：风格,维度,中位等级（5×8=40）。"""
    styles = styles or ["Tripel", "Kriek", "Lambic", "Pils/Lager", "Blond"]
    dims = dims or ["bitternes", "alcohol", "lactic", "acetic",
                    "coriander", "orange", "X4vg", "stale_hops"]
    rng = np.random.default_rng(2325)
    rows = [{"风格": s, "维度": d, "中位等级": int(rng.integers(0, 7))}
            for s in styles for d in dims]
    return write_csv(pd.DataFrame(rows), Path(figdata) / "D5_表面效度热图.csv")


def write_d6(figdata, tiers=None):
    """D6_等级分布分锚：锚型,维数,等级0..等级6；末行总计（总和=12500）。"""
    tiers = tiers or ["一级锚", "二级锚", "统计锚", "断链-统计锚"]
    rng = np.random.default_rng(2326)
    rows, total = [], [0] * 7
    for t in tiers:
        cnt = rng.integers(50, 3000, 7).tolist()
        rows.append({"锚型": t, "维数": int(rng.integers(6, 16)),
                     **{f"等级{g}": int(c) for g, c in enumerate(cnt)}})
        total = [a + b for a, b in zip(total, cnt)]
    scale = 12500 / sum(total)
    total = [int(round(c * scale)) for c in total]
    total[-1] += 12500 - sum(total)
    rows.append({"锚型": "总计", "维数": 50,
                 **{f"等级{g}": c for g, c in enumerate(total)}})
    return write_csv(pd.DataFrame(rows), Path(figdata) / "D6_等级分布分锚.csv")


def write_all_figdata(figdata):
    """17 契约件全量落位（渲染冒烟+对表用；真实规模）。"""
    for fn in (write_s1, write_s2, write_f4, write_f1a, write_f1b, write_f2,
               write_f3, write_s4_f5, write_f11, write_f12, write_d1,
               write_d3, write_d4, write_d5, write_d6):
        fn(figdata)
    write_d2(figdata, n_pairs=1081)
    return figdata


# ---------------- 中间档夹具（F1a/F1b 真源同 schema） ----------------

def write_mid_archive(derived_mid):
    """量纲全景_逐列minmax负值占比.csv（231 行）+ 检出限指纹_分布.csv + 量纲对账明细.csv（70 行）。"""
    mid = Path(derived_mid)
    mid.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2330)
    counts = {"log10浓度": 173, "原始浓度": 48, "理化log10": 6, "派生汇总": 4}
    rows = []
    for cat, n in counts.items():
        for i in range(n):
            neg = rng.random() * 0.9 if cat == "log10浓度" else 0.0
            rows.append({"列名": f"{cat}_{i}", "量纲类别": cat,
                         "min": -1.9 if cat == "log10浓度" else -0.1,
                         "max": round(rng.uniform(0, 3), 6),
                         "负值占比": round(neg, 3), "NaN数": 0,
                         "min为检出限指纹": cat == "log10浓度" and i % 2 == 0})
    write_csv(pd.DataFrame(rows), mid / "量纲全景_逐列minmax负值占比.csv")
    write_csv(pd.DataFrame({
        "指标": ["log空间min众数(实测检出限指纹)", "log空间min次众数"],
        "min值": [-1.817819, -1.902829],
        "隐含浓度(μg/L)": [0.015212, 0.012508],
        "共享列数": [142, 1],
        "名义检出限log10(0.015)": [-1.823909, -1.823909],
        "偏差(名义-实测)": [-0.00609, np.nan],
    }), mid / "检出限指纹_分布.csv")
    write_csv(pd.DataFrame({
        "列名": [f"cmp_{i}" for i in range(70)],
        "log10候选中位相对偏差": rng.uniform(0, 0.01, 70),
        "raw候选中位相对偏差": rng.uniform(0, 2.0, 70),
        "胜出候选": ["log10" if i % 2 == 0 else "raw" for i in range(70)],
        "偏差优势比(败者/胜者)": rng.uniform(1.0, 9e9, 70),
        "有效对账行数": rng.integers(2, 250, 70),
        "LOD零值排除行数": rng.integers(0, 210, 70),
        "1csvNaN排除行数": [0] * 70,
        "胜出候选离群行数(>5%)": [0] * 70,
        "备注": [""] * 70,
    }), mid / "量纲对账明细.csv")
    return mid


# ---------------- results 三问夹具 ----------------

def write_q1_results(results, n_beers=6, dims=None):
    """问题1 机读层/区间层/内部件/验证族.json + 附件 1.csv 风格标签夹具（迷你 N 行）。"""
    results = Path(results)
    results.mkdir(parents=True, exist_ok=True)
    dims = dims or DIMS6
    rng = np.random.default_rng(2340)
    beers = [f"b{i}" for i in range(1, n_beers + 1)]
    grades = rng.integers(0, 7, (n_beers, len(dims)))
    machine = pd.DataFrame(grades, columns=dims)
    machine.insert(0, "beer", beers)
    write_csv(machine, results / "问题1_感官评分表.csv")
    # 区间层：beer + 50×(_s/_ci_lo/_ci_hi) + 附录 2×5（迷你=按 dims 数）
    interval = pd.DataFrame({"beer": beers})
    for d in dims:
        s = np.round(rng.uniform(0, 6, n_beers), 3)
        lo = np.clip(np.floor(s), 0, 6).astype(int)
        hi = np.clip(np.ceil(s + 0.5), 0, 6).astype(int)
        interval[f"{d}_s"] = s
        interval[f"{d}_ci_lo"] = lo
        interval[f"{d}_ci_hi"] = hi
    for a in ("A_acetaldehyde", "F_acetaldehyde"):
        s = np.round(rng.uniform(0, 6, n_beers), 3)
        interval[f"{a}_等级"] = np.clip(np.round(s), 0, 6).astype(int)
        interval[f"{a}_s"] = s
        interval[f"{a}_ci_lo"] = np.clip(np.floor(s), 0, 6).astype(int)
        interval[f"{a}_ci_hi"] = np.clip(np.ceil(s), 0, 6).astype(int)
        interval[f"{a}_note"] = APPENDIX_NOTE
    write_csv(interval, results / "问题1_连续分与区间.csv")
    # 内部件：beer + dims×(等级/_s_hat/_ci_lo/_ci_hi) + 附录 5 列
    internal = pd.DataFrame({"beer": beers})
    for d in dims:
        internal[f"{d}_等级"] = machine[d]
        internal[f"{d}_s_hat"] = np.round(rng.uniform(0, 6, n_beers), 3)
        internal[f"{d}_ci_lo"] = rng.integers(0, 4, n_beers)
        internal[f"{d}_ci_hi"] = rng.integers(4, 7, n_beers)
    for a in ("A_acetaldehyde", "F_acetaldehyde"):
        internal[f"{a}_等级"] = interval[f"{a}_等级"]
        internal[f"{a}_s_hat"] = interval[f"{a}_s"]
        internal[f"{a}_ci_lo"] = interval[f"{a}_ci_lo"]
        internal[f"{a}_ci_hi"] = interval[f"{a}_ci_hi"]
        internal[f"{a}_note"] = APPENDIX_NOTE
    write_csv(internal, results / "问题1_内部_三列组.csv")
    write_json({
        "V1": 0.128, "V1b": {"lo": 0.05, "hi": 0.35}, "V2": 0.316, "V2b": 0.086,
        "V2c": 3, "V3": 0.805, "V5": {}, "V6": 2.0,
        "锚定分级分布": {"一级锚": 9, "二级锚": 5, "统计锚": 33, "断链-统计锚": 3},
        "副本内回退发生率": 0.04,
        "各参考锚点值": {"ENet_CV_R2": 0.167, "PLS_CV_R2": 0.113, "Ridge_CV_R2": -0.017,
                          "S3_GB_R2": 0.189, "区间中位宽": 2.0},
    }, results / "问题1_验证族.json")
    return results


def write_att_styles(att_dir, beers, styles):
    """附件 1.csv 迷你夹具：beer + tasting_category_fine。"""
    att = Path(att_dir)
    att.mkdir(parents=True, exist_ok=True)
    write_csv(pd.DataFrame({"beer": beers, "tasting_category_fine": styles}),
              att / "1.csv")
    return att


def write_q2_results(results):
    """问题2_汇总.json + 方法间Jaccard(2) + 稳定性表(150 长表) + Top3清单(50)。"""
    results = Path(results)
    results.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2350)
    # 形状=q2_pipeline.produce_outputs 实际写出（合同测试；jaccard_detail 为 C 侧
    # 收敛中的明细键，m7 做防御式读取不消费）
    write_json({
        "社区数": 46, "代表数": 46,
        "τ扫描": [{"tau": 0.3, "n_communities": 25}, {"tau": 0.5, "n_communities": 83}],
        "Jaccard两版": {"去共线前": {"ENet_GBM": 0.15, "ENet_perm": 0.18,
                                    "GBM_perm": 0.19, "平均": 0.172},
                        "去共线后": {"ENet_GBM": 0.22, "ENet_perm": 0.25,
                                    "GBM_perm": 0.24, "平均": 0.238}},
        "jaccard_detail": {"去共线前": {"ENet_GBM": 0.15, "ENet_perm": 0.18,
                                        "GBM_perm": 0.19},
                           "去共线后": {"ENet_GBM": 0.22, "ENet_perm": 0.25,
                                        "GBM_perm": 0.24}},
        "Top-1频率": {"enet": 0.45, "gbm": 0.39, "perm": 0.35},
        "SHAP砍除声明": "四法设计、三法实现：SHAP 依预注册砍序砍除，ENet/GBM/permutation 三法交付",
        "复现证明摘要": {"vs2csv_n_cells": 26565, "vs6csv_n_cells": 2200, "max_dev": 6.7e-16},
    }, results / "问题2_汇总.json")
    jac = pd.DataFrame({
        "版本": ["去共线前", "去共线后"],
        "ENet_GBM": [0.15, 0.22], "ENet_perm": [0.18, 0.25], "GBM_perm": [0.19, 0.24],
        "平均": [0.172, 0.238],
    })
    write_csv(jac, results / "问题2_方法间Jaccard.csv")
    rows = []
    for d in DIMS50:
        for m in ("ENet", "GBM", "perm"):
            rows.append({"维度": d, "方法": m,
                         "bootstrap_top3_频率": round(float(rng.uniform(0.1, 0.9)), 3),
                         "top1_保持频率": round(float(rng.uniform(0.2, 0.6)), 3)})
    write_csv(pd.DataFrame(rows), results / "问题2_稳定性表.csv")
    write_csv(pd.DataFrame({
        "维度": DIMS50,
        "rank1": [f"rep_{i}" for i in range(50)],
        "rank2": [f"rep_{i+50}" for i in range(50)],
        "rank3": [f"rep_{i+100}" for i in range(50)],
        "rank1_频率": np.round(rng.uniform(0.1, 0.9, 50), 3),
        "rank2_频率": np.round(rng.uniform(0.1, 0.9, 50), 3),
        "rank3_频率": np.round(rng.uniform(0.1, 0.9, 50), 3),
    }), results / "问题2_Top3清单.csv")
    return results


def write_q3_results(results, styles=None, dims=None):
    """Q3：质量门覆盖.json/四件套评估/生成画像/缺陷约束严格口径/迁移结果/相关保真对照/汇总.json。"""
    results = Path(results)
    results.mkdir(parents=True, exist_ok=True)
    styles = styles or STYLES22
    dims = dims or (KEY8 + [f"dim_{i:02d}" for i in range(9, 51)])
    rng = np.random.default_rng(2360)
    gate = {}
    for s in styles:
        gate[s] = {"n": int(rng.integers(3, 31)),
                   "λ": 0.5 if rng.random() < 0.5 else 0.85,
                   "NN比": round(float(rng.uniform(0.5, 1.9)), 3),
                   "KS占比": round(float(rng.uniform(0.82, 1.0)), 3),
                   "化学有效率": 1.0, "通过": True,
                   "点名必过": s in ("Tripel", "Kriek", "Lambic", "Pils/Lager")}
    write_json(gate, results / "问题3_质量门覆盖.json")
    write_csv(pd.DataFrame({
        "风格": styles,
        "NN比": [gate[s]["NN比"] for s in styles],
        "化学有效率": [1.0] * len(styles),
        "KS_p05占比": [gate[s]["KS占比"] for s in styles],
        "MMD_p": np.round(rng.uniform(0.05, 0.9, len(styles)), 3),
        "聚合KS_p": np.round(rng.uniform(0.05, 0.9, len(styles)), 3),
    }), results / "问题3_四件套评估.csv")
    rows = [{"风格": s, "维度": d, "等级中位": int(rng.integers(0, 7)),
             "ŝ中位": round(float(rng.uniform(0, 6)), 3),
             "lo": int(rng.integers(0, 3)), "hi": int(rng.integers(4, 7))}
            for s in styles for d in dims]
    write_csv(pd.DataFrame(rows), results / "问题3_生成画像.csv")
    strict_rows = []
    for b in BEERS11:
        for c in ("DMS", "diacetyl", "4VG", "t2n"):
            src = round(float(10 ** rng.uniform(-1, 2)), 4)
            ok = bool(rng.random() < 0.8)
            tgt = round(src * float(rng.uniform(0.2, 1.0)) if ok
                        else src * float(rng.uniform(1.1, 2.0)), 4)
            strict_rows.append({"源啤酒": b, "化合物(DMS/diacetyl/4VG/t2n)": c,
                                "OAV_源": src, "OAV_迁移": tgt, "达标": ok,
                                "后处理满足": not ok})
    write_csv(pd.DataFrame(strict_rows), results / "问题3_缺陷约束严格口径.csv")
    write_csv(pd.DataFrame({
        "源啤酒": BEERS11, "目标风格": ["Tripel"] * 11,
        "直接命中/投影精修": ["直接命中" if i < 4 else "投影精修" for i in range(11)],
        "距源距离": np.round(rng.uniform(1, 30, 11), 3),
        "距Tripel质心_迁移": np.round(rng.uniform(10, 16, 11), 3),
        "距Tripel质心_源": np.round(rng.uniform(18, 28, 11), 3),
        "缩短比": np.round(rng.uniform(0.3, 0.7, 11), 3),
        "有效基准成立": [True] * 10 + [False],
    }), results / "问题3_迁移结果.csv")
    write_csv(pd.DataFrame({
        "风格": [s for s in styles for _ in range(3)],
        "对照": ["生成vs真实", "列独立基线", "均值噪声基线"] * len(styles),
        "元素级Spearman": np.round(np.concatenate([
            rng.uniform(0.23, 0.57, len(styles)),
            rng.uniform(-0.02, 0.02, len(styles)),
            rng.uniform(-0.02, 0.02, len(styles))]), 3),
    }), results / "问题3_相关结构保真对照.csv")
    write_json({
        "门覆盖": "22/22", "迁移化合物级": "44/44", "感官级": "8/11",
        "四件套摘要": {"MMD_p中位": 0.45, "聚合KS_p中位": 0.4},
        "区分力边界披露": "KS 近自动通过、列独立基线 NN 比亦在带内；真判别证据=相关结构保真",
        "内禀限制披露": "对拟合样本评估、无留出集；MMD 不拒绝≠生成=真实",
        # M8 F-1 契约键（C 写出；键名逐字）
        "corr_fidelity_coverage": {"覆盖风格数": 22, "总风格数": 22},
    }, results / "问题3_汇总.json")
    return results
