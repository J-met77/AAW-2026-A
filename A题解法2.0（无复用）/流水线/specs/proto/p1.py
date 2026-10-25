# -*- coding: utf-8 -*-
"""
D6 原型 P1（一次性，不进生产）：ζ 切点反解可行性（Q1 §3.4）
问题：z→lnOAV 线性回归反解 ζ_ℓ=(ln o_ℓ−β₀)/β₁（o_ℓ=10^((ℓ−1)/5), OAV_ref=10）
      在真实 blend 相关化合物×维度对上，切点是否 有限/跨度>0/域±3 内？
      失效时回退统计锚（边界反解简版）是否顺滑？
输入：附件\1.csv、附件\4.csv、附件\8.xlsx(Sensory thresholds)、流水线\data_derived\量纲字典-正式版.csv
种子：本原型全程确定性（OLS 无随机）；统计锚简版亦无随机。
"""
import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats

ROOT = Path(__file__).resolve().parents[3]
EXP = 1  # 种子规则实验号（本原型无随机消耗，仅登记）

d1 = pd.read_csv(ROOT / "附件" / "1.csv")
d4 = pd.read_csv(ROOT / "附件" / "4.csv")
th = pd.read_excel(ROOT / "附件" / "8.xlsx", sheet_name="Sensory thresholds")
dic = pd.read_csv(ROOT / "流水线" / "data_derived" / "量纲字典-正式版.csv")
dim_class = dict(zip(dic["列名"], dic["量纲类别"]))

# ---- 官方阈值（threshold_mean），键规范化到 1.csv 列名 ----
th = th[th["threshold_mean"].notna()].copy()
th["key"] = th["field_name_python"].str.strip().str.replace(" ", "_").str.replace("-", ".")
thr = {r.key: float(r.threshold_mean) for r in th.itertuples()}

# blend 相关有机化合物（排除 bitterness/ethanol/glycerol/GFS/protein 等理化直锚列）
BLEND_CANDS = [
    "ethyl_acetate", "ethyl_decanoate", "ethyl_hexanoate", "ethyl_isovalerate",
    "ethyl_octanoate", "ethyl_propionate", "isobutyl_acetate", "isopentyl_acetate",
    "octyl_acetate", "phenethyl_acetate",
    "acetaldehyde", "X4VG", "DMS", "H2S", "CS2", "DES", "X2.3.butanedione",
    "furfural", "methylpyrazine", "linalool", "geraniol", "citronellol",
    "isobutanol", "iron", "SO2.mg.L.",
]
PRIMARY = ["ethyl_hexanoate", "isopentyl_acetate", "ethyl_octanoate"]

DIMS = [c for c in d4.columns if c not in ("beer", "beer_id", "tasting_category_fine")]
m = d1[["beer"]].merge(d4[["beer"] + DIMS], on="beer", how="inner")
assert len(m) == 250, f"对齐后 {len(m)} 行"

LN_O = np.log(10.0) * np.arange(6) / 5.0  # ln o_ℓ, ℓ=1..6 → [0, .4605, .9210, 1.3816, 1.8421, 2.3026]


def conc(col):
    """按量纲字典把 1.csv 列还原为浓度（native 单位，与阈值表单位一致）"""
    x = d1.set_index("beer").loc[m["beer"].values, col].astype(float).values
    if dim_class[col] == "log10浓度":
        return 10.0 ** x
    return x  # 原始浓度（实测与 Calibrated 逐行相等）


def stat_anchor_light(z):
    """统计锚简版（§3.3 退化边界反解）：σ=6/(z_max−z_min), μ=−σ·z_min → ŝ=clip(μ+σz,0,6)"""
    zmin, zmax = np.nanmin(z), np.nanmax(z)
    sig = 6.0 / (zmax - zmin)
    s = np.clip(-sig * zmin + sig * z, 0, 6)
    return s


rows = []
for comp in BLEND_CANDS:
    if comp not in thr or comp not in d1.columns:
        continue
    c = conc(comp)
    oav = c / thr[comp]
    lnO = np.log(np.where(oav > 0, oav, np.nan))
    # 维度匹配：argmax |Spearman| （数据驱动，代替 blend 类 OAV 聚合的近似）
    best, best_mag, best_rho = None, -1.0, np.nan
    for d in DIMS:
        r = stats.spearmanr(m[d].values, lnO, nan_policy="omit").statistic
        if np.isfinite(r) and abs(r) > best_mag:
            best, best_mag, best_rho = d, abs(r), r
    z = m[best].values.astype(float)
    ok = np.isfinite(lnO) & np.isfinite(z)
    res = stats.linregress(z[ok], lnO[ok])  # lnO = β0 + β1 z
    b0, b1, r2 = res.intercept, res.slope, res.rvalue ** 2
    zeta = np.sort((LN_O - b0) / b1) if b1 != 0 else np.full(6, np.nan)
    finite = bool(np.all(np.isfinite(zeta)))
    span = float(zeta[-1] - zeta[0]) if finite else np.nan
    in_dom = bool(finite and np.all(np.abs(zeta) <= 3))
    literal = finite and span > 0 and in_dom
    strict = literal and (b1 > 0) and (best_rho >= 0.10)
    # 回退顺滑性：统计锚简版跑 argmax 维
    s_fb = stat_anchor_light(z[ok])
    lv = np.round(s_fb).astype(int)
    fb_ok = bool(np.isfinite(s_fb).all() and (s_fb.min() >= 0) and (s_fb.max() <= 6)
                 and len(np.unique(lv)) >= 3)
    rows.append(dict(comp=comp, dim=best, rho=best_rho, n=int(ok.sum()), b0=b0, b1=b1,
                     r2=r2, zeta=zeta, finite=finite, span=span, in_dom=in_dom,
                     literal=literal, strict=strict, fb_levels=len(np.unique(lv)), fb_ok=fb_ok))

df = pd.DataFrame(rows)

# ---- 变体 B：固定 blend 维配对（贴近生产：blend 维不经 argmax 挑维）----
FIXED_PAIRS = [("ethyl_hexanoate", "A_esters_fruity"), ("isopentyl_acetate", "A_esters_isoaa"),
               ("ethyl_octanoate", "F_esters_fruity")]


def run_pair(lnO, dim):
    z = m[dim].values.astype(float)
    ok = np.isfinite(lnO) & np.isfinite(z)
    res = stats.linregress(z[ok], lnO[ok])
    zeta = np.sort((LN_O - res.intercept) / res.slope) if res.slope != 0 else np.full(6, np.nan)
    fin = bool(np.all(np.isfinite(zeta)))
    sp = float(zeta[-1] - zeta[0]) if fin else np.nan
    dom = bool(fin and np.all(np.abs(zeta) <= 3))
    rho = stats.spearmanr(z[ok], lnO[ok]).statistic
    return dict(dim=dim, rho=rho, n=int(ok.sum()), b0=res.intercept, b1=res.slope,
                r2=res.rvalue ** 2, zeta=zeta, finite=fin, span=sp, in_dom=dom,
                literal=fin and sp > 0 and dom, strict=fin and sp > 0 and dom and res.slope > 0 and rho >= 0.10)


print("\n【变体 B：固定 blend 维配对（z 取指定 blend 维，不经 argmax）】")
for comp, dim in FIXED_PAIRS:
    lnO = np.log(conc(comp) / thr[comp])
    lnO = np.where(np.isfinite(lnO), lnO, np.nan)
    r = run_pair(lnO, dim)
    print(f"  {comp:20s} ↔ {dim:16s} ρ={r['rho']:+.3f} β1={r['b1']:+.3f} 跨度={r['span']:.3f} "
          f"ζ={np.round(r['zeta'],3)} 字面通过={r['literal']} 严格通过={r['strict']}")

# ---- 变体 C：类 OAV max 聚合（最贴近生产 §3.4 blend 路径：Origin 类内阈值成员 max）----
print("\n【变体 C：A_esters_fruity × Yeast 类 OAV max 聚合（生产最贴近版）】")
yeast_members = [r.key for r in th.itertuples()
                 if r.origin_paper == "Yeast" and r.key in set(d1.columns) and r.key in thr
                 and dim_class.get(r.key) == "log10浓度" and r.key not in ("SO2.mg.L.",)]  # 排除理化/助剂列
oav_mat = np.column_stack([conc(c) / thr[c] for c in yeast_members])
lnO_class = np.log(np.nanmax(oav_mat, axis=1))
r = run_pair(lnO_class, "A_esters_fruity")
print(f"  成员 {len(yeast_members)} 个: {yeast_members}")
print(f"  ρ={r['rho']:+.3f} β0={r['b0']:+.3f} β1={r['b1']:+.3f} R²={r['r2']:.3f} 跨度={r['span']:.3f}")
print(f"  ζ={np.round(r['zeta'],3)}  字面通过={r['literal']}  严格通过={r['strict']}")

# ---- 变体 D：酯类子集 max（诊断：剔除低阈值硫化合物污染后机制是否可救）----
ester_members = [c for c in yeast_members if "acetate" in c or c.startswith("ethyl_")]
lnO_e = np.log(np.nanmax(np.column_stack([conc(c) / thr[c] for c in ester_members]), axis=1))
r = run_pair(lnO_e, "A_esters_fruity")
print(f"\n【变体 D：A_esters_fruity × 酯类子集 {len(ester_members)} 成员 max】")
print(f"  ρ={r['rho']:+.3f} β0={r['b0']:+.3f} β1={r['b1']:+.3f} R²={r['r2']:.3f} 跨度={r['span']:.3f}")
print(f"  ζ={np.round(r['zeta'],3)}  字面通过={r['literal']}  严格通过={r['strict']}")



print("=" * 100)
print("P1 ζ 切点反解可行性（Q1 §3.4）  lnOAV = β0 + β1·z,  ζ_ℓ=(ln o_ℓ−β0)/β1,  ln o =",
      np.round(LN_O, 4))
print("=" * 100)
print("\n【主证 3 例：真实 blend 维度相关化合物 × argmax|ρ| 维度】")
for comp in PRIMARY:
    r = df[df.comp == comp].iloc[0]
    print(f"\n  {comp} ↔ {r.dim}  (ρ={r.rho:+.3f}, n={r.n}, R²={r.r2:.3f})")
    print(f"    β0={r.b0:+.4f}  β1={r.b1:+.4f}")
    print(f"    ζ(排序后) = {np.round(r.zeta, 3)}")
    print(f"    有限={r.finite}  跨度={r.span:.3f}  域±3内={r.in_dom}  → 字面通过={r.literal}  严格通过(含β1>0且ρ≥0.10)={r.strict}")
    if not r.literal:
        s = stat_anchor_light(m[r.dim].values.astype(float))
        print(f"    ↳ 回退统计锚：ŝ∈[{s.min():.2f},{s.max():.2f}] 等级数={len(np.unique(np.round(s)))} 顺滑={r.fb_ok}")

print("\n【全量扫描：{} 个有官方阈值的 blend 相关化合物 × argmax|ρ| 维度】".format(len(df)))
print(df.assign(zeta=lambda d: d.zeta.map(lambda a: np.round(a, 2).tolist()),
                rho=lambda d: d.rho.round(3), b0=lambda d: d.b0.round(3),
                b1=lambda d: d.b1.round(3), r2=lambda d: d.r2.round(3),
                span=lambda d: d.span.round(3))
      [["comp", "dim", "rho", "b1", "span", "in_dom", "literal", "strict", "fb_ok"]]
      .to_string(index=False))

lit_n, str_n = int(df.literal.sum()), int(df.strict.sum())
print(f"\n【结论数字】字面通过(有限+跨度>0+域±3) {lit_n}/{len(df)} = {lit_n/len(df):.0%}；"
      f"严格通过(再要求 β1>0 且 ρ≥0.10) {str_n}/{len(df)} = {str_n/len(df):.0%}")
print(f"失效主因统计：非域±3内 {int((~df.in_dom).sum())} 例（其中 |β1|<ln10/6≈0.384 即斜率过平 "
      f"{int((( df.b1.abs() < np.log(10)/6 ) & ~df.in_dom).sum())} 例）；β1≤0 {int((df.b1 <= 0).sum())} 例")
print(f"回退统计锚简版：失效 {len(df)-lit_n} 例全部可跑通且等级数≥3 的有 "
      f"{int(df[~df.literal].fb_ok.sum())}/{len(df)-lit_n}")
