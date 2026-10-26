# -*- coding: utf-8 -*-
r"""
s3_感官桥接.py —— 任务3：感官标签桥接表（规格 §二.3，94 条全通）

目标 94 条 = 50（5.csv 索引长名 → 4.csv 维度代码）+ 44（6.csv 行名 → 1.csv 映射目标列）。

桥接路径（全部经 8.xlsx 官方表，禁止自由文本猜测）：
  A. 5.csv 索引(50 长名) --规范化匹配--> 8.xlsx 'Sensory names'!CleanName_PanelFeedback
     (dataset='Trained panel') --同行--> R_name --> 校验 ∈ 4.csv 列（50 维代码）。
     命名变体由官方表自动桥接（如 Hops aroma-grassy↔A_hops_noble、
     Esters aroma-banana↔A_esters_isoaa、Malt aroma-smoked↔A_malt_burn）。
  B. 6.csv 行名(44 化合物/理化名) --规范化匹配--> 8.xlsx 'Sensory thresholds'!
     chemical_name_short（优先）或 chemical_name --同行--> field_name_R
     --> 校验 ∈ 1.csv 列。官方表自动桥接同物异名（Isoamyl acetate→isopentyl_acetate、
     Ethyl 3-methylbutyrate→ethyl_isovalerate、Diacetyl→X2.3.butanedione、
     4-vinylguaiacol→X4VG、Iso-alpha acids→bitterness、Sugars→GFS、
     Caryophyllene→E.caryophyllene 等）。

规范化规则（大小写/点号/空格差异）：
  1) Excel 内嵌控制符 '_x000D_'（CR 转义）与 '\r'/'\n' 统一替换为空格；
  2) 转小写；'.' 替换为空格；
  3) 非字母数字字符替换为空格；连续空白折叠为单空格并去首尾。
  规范化仅用于"匹配"，产出表保留原始名称与桥接表键的原值作为证据。

产物：流水线\data_derived\感官标签桥接表.csv（94 行：
  原始名称,桥接目标代码,来源表,桥接路径,匹配方式,桥接表键原值,目标核验,备注）
  任何一条桥不通 → 打印证据并以退出码 1 失败（不硬凑）。
"""
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
ATT = ROOT / "附件"
DERIVED = ROOT / "流水线" / "data_derived"
MID = DERIVED / "中间档"


def norm(s) -> str:
    if not isinstance(s, str):
        return ""
    s = s.replace("_x000D_", " ").replace("\r", " ").replace("\n", " ")
    s = s.lower().replace(".", " ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)

    d1 = pd.read_csv(ATT / "1.csv", encoding="utf-8")
    d4 = pd.read_csv(ATT / "4.csv", encoding="utf-8")
    d5 = pd.read_csv(ATT / "5.csv", encoding="utf-8", index_col=0)
    d6 = pd.read_csv(ATT / "6.csv", encoding="utf-8", index_col=0)
    sn = pd.read_excel(ATT / "8.xlsx", sheet_name="Sensory names")
    st = pd.read_excel(ATT / "8.xlsx", sheet_name="Sensory thresholds")
    print(f"[s3] 5.csv {d5.shape}（索引=长名） | 6.csv {d6.shape}（行=化合物） | "
          f"Sensory names {sn.shape} | Sensory thresholds {st.shape}")

    # 6.csv 列与 5.csv 索引同构性（口径证据，非交付项）
    cols_same = [norm(a) == norm(b) for a, b in zip(d6.columns, d5.index)]
    print(f"[s3] 6.csv 列名与 5.csv 索引规范化一致: {sum(cols_same)}/50")

    rows, fails = [], []

    # ---------------- A. 5.csv 索引 → 4.csv 维度代码（50 条） ----------------
    tp = sn[sn["dataset"] == "Trained panel"]
    lut = {}
    for _, r in tp.iterrows():
        lut.setdefault(norm(r["CleanName_PanelFeedback"]), []).append(
            (r["R_name"], r["CleanName_PanelFeedback"]))
    # 语义命名变体（官方表实锤的代码↔长名异词，非字面变换可推出，考据记录）
    sem_var = {"hops_noble": "noble↔grassy", "malt_burn": "burn↔smoked",
               "esters_isoaa": "isoaa↔banana", "esters_ethac": "ethac↔nail polish"}
    for name in d5.index:
        key = norm(name)
        cands = lut.get(key)
        if not cands:
            fails.append((str(name), "5.csv索引→Sensory names 无规范化匹配键"))
            continue
        if len(cands) > 1:
            fails.append((str(name), f"CleanName_PanelFeedback 规范化键多义: {cands}"))
            continue
        rname, cn_pf = cands[0]
        ok = rname in set(d4.columns)
        sv = next((v for suf, v in sem_var.items() if str(rname).endswith(suf)), None)
        if sv:
            remark = f"语义命名变体（{sv}），官方表桥接"
        elif str(name).strip() != str(cn_pf).strip():
            remark = "空白/换行差异，规范化匹配"
        else:
            remark = "长名与官方键逐字一致"
        rows.append({
            "原始名称": name,
            "桥接目标代码": rname,
            "来源表": "5.csv",
            "桥接路径": "5.csv索引长名 → 8.xlsx!Sensory names.CleanName_PanelFeedback → R_name → 4.csv列",
            "匹配方式": "规范化匹配",
            "桥接表键原值": cn_pf,
            "目标核验": "∈4.csv" if ok else "不在4.csv",
            "备注": remark,
        })
        if not ok:
            fails.append((str(name), f"R_name={rname} 不在 4.csv 列"))

    # ---------------- B. 6.csv 行名 → 1.csv 映射目标列（44 条） ----------------
    short = {}
    for _, r in st.iterrows():
        if isinstance(r["chemical_name_short"], str):
            short.setdefault(norm(r["chemical_name_short"]), []).append(
                (r["field_name_R"], r["chemical_name_short"]))
    full = {}
    for _, r in st.iterrows():
        if isinstance(r["chemical_name"], str):
            full.setdefault(norm(r["chemical_name"]), []).append(
                (r["field_name_R"], r["chemical_name"]))
    for name in d6.index:
        key = norm(name)
        cands, src_col = (short.get(key), "chemical_name_short")
        if not cands:
            cands, src_col = (full.get(key), "chemical_name")
        if not cands:
            fails.append((str(name), "6.csv行名→Sensory thresholds 化学名无规范化匹配键"))
            continue
        if len(cands) > 1:
            fails.append((str(name), f"{src_col} 规范化键多义: {cands}"))
            continue
        fr, cn = cands[0]
        ok = fr in set(d1.columns)
        if norm(fr) != norm(name):
            remark = "目标代码与行名非字面对应（同物异名/代码含X前缀或单位后缀），官方表桥接"
        else:
            remark = "行名与官方键逐字一致"
        rows.append({
            "原始名称": name,
            "桥接目标代码": fr,
            "来源表": "6.csv",
            "桥接路径": f"6.csv行名 → 8.xlsx!Sensory thresholds.{src_col} → field_name_R → 1.csv列",
            "匹配方式": "规范化匹配",
            "桥接表键原值": cn,
            "目标核验": "∈1.csv" if ok else "不在1.csv",
            "备注": remark,
        })
        if not ok:
            fails.append((str(name), f"field_name_R={fr} 不在 1.csv 列"))

    # ---------------- 交付与自检 ----------------
    out = pd.DataFrame(rows)
    n5 = int((out["来源表"] == "5.csv").sum())
    n6 = int((out["来源表"] == "6.csv").sum())
    dup_t5 = out[out["来源表"] == "5.csv"]["桥接目标代码"].duplicated().sum()
    dup_t6 = out[out["来源表"] == "6.csv"]["桥接目标代码"].duplicated().sum()
    print(f"[s3] 桥接成功 {len(out)} 条 = 5.csv侧 {n5} + 6.csv侧 {n6}（目标 50+44=94）；"
          f"失败 {len(fails)} 条；目标代码重复：5.csv侧 {dup_t5}、6.csv侧 {dup_t6}")
    if fails:
        for f in fails:
            print("  [FAIL]", f)
        pd.DataFrame(fails, columns=["原始名称", "失败原因"]).to_csv(
            MID / "感官桥接_失败证据.csv", index=False, encoding="utf-8-sig")
        return 1
    if len(out) != 94 or n5 != 50 or n6 != 44:
        print(f"[s3] 计数异常：{len(out)}/{n5}/{n6} ≠ 94/50/44，如实上报不硬凑")
        return 1

    out.to_csv(DERIVED / "感官标签桥接表.csv", index=False, encoding="utf-8-sig")
    v5 = out[(out["来源表"] == "5.csv") & out["备注"].str.startswith("语义命名变体")]
    v6 = out[(out["来源表"] == "6.csv") & out["备注"].str.startswith("目标代码与行名非字面")]
    print(f"[s3] 语义命名变体：5.csv侧 {len(v5)} 条 {[f'{a}→{b}' for a, b in zip(v5['原始名称'], v5['桥接目标代码'])]}")
    print(f"[s3] 非字面对应：6.csv侧 {len(v6)} 条（如 "
          f"{[f'{a}→{b}' for a, b in list(zip(v6['原始名称'], v6['桥接目标代码']))[:5]]}）")
    print(f"[s3] 完成：{DERIVED / '感官标签桥接表.csv'}（94 行）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
