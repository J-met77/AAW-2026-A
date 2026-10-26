# -*- coding: utf-8 -*-
"""任务#4：5/6.csv 感官标签桥接收尾。

A) 5.csv 索引 50 长名 + 6.csv 列 50 长名 → 8.xlsx Sensory names (Trained panel)
   CleanName_PanelFeedback → R_name = 4.csv 维度代码。
   编码归一：'Overall appreciation_x000D_\n(Trained panel)' ↔ 'Overall appreciation\r\n(Trained panel)'
   （openpyxl 把 CR 写成字面 _x000D_；CSV 读回为 \r\n——同一字符序列的两种存储形态）。
B) 6.csv 44 化合物行名 → 1.csv 列（复用任务#3 命名映射-终版）。
"""
import pandas as pd

ATT = r"C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件"
OUT = r"C:\Users\21732\Desktop\mathorcup正赛\A题\流水线\data_derived"


def norm(s):
    return str(s).replace("_x000D_", "\r").replace("\r\n", "\n").replace("\r", "\n").strip()


d4 = pd.read_csv(ATT + r"\4.csv")
d5 = pd.read_csv(ATT + r"\5.csv", index_col=0)
d6 = pd.read_csv(ATT + r"\6.csv", index_col=0)
sn = pd.read_excel(ATT + r"\8.xlsx", sheet_name="Sensory names")
tp = sn[sn["dataset"] == "Trained panel"].copy()

# ---- A：长名 → 4.csv 代码 ----
tp["_key"] = tp["CleanName_PanelFeedback"].map(norm)
lut = dict(zip(tp["_key"], tp["R_name"]))
lut_paper = dict(zip(tp["_key"], tp["CleanName_Paper"]))  # 短名（协议卡措辞）

rows_a = []
for i, name in enumerate(d5.index, 1):
    key = norm(name)
    code = lut.get(key)
    matched_via = "CleanName_PanelFeedback 精确匹配" if code else ""
    if code is None:
        # 兜底：大小写/空白归一后再试
        flat = {norm(k).lower().replace(" ", ""): v for k, v in lut.items()}
        code = flat.get(key.lower().replace(" ", ""))
        matched_via = "大小写/空白归一匹配" if code else ""
    rows_a.append(
        dict(
            序号=i,
            桥接方向="5.csv索引/6.csv列 → 4.csv",
            原始名称=name,
            归一化名称=key,
            维度代码_4csv=code,
            协议卡短名=lut_paper.get(norm(name), ""),
            匹配方式=matched_via or "未匹配",
            在4csv列序位置=(list(d4.columns).index(code) + 1) if code in d4.columns else None,
        )
    )
A = pd.DataFrame(rows_a)
A_ok = A["维度代码_4csv"].notna().sum()
print(f"A 部分：5.csv 50 维 → 4.csv 代码 匹配 {A_ok}/50")
print(A[A["匹配方式"] != "CleanName_PanelFeedback 精确匹配"].to_string() if A_ok < 50 else "  全部精确匹配")
# 6.csv 列与 5.csv 索引一致性
print("6.csv 列 == 5.csv 索引（逐位相同）：", list(d6.columns) == list(d5.index))

# ---- B：6.csv 44 化合物行 → 1.csv 列 ----
final_map = pd.read_csv(OUT + r"\命名映射-终版.csv")
lut2 = dict(zip(final_map["name_2csv"], final_map["col_1csv"]))
rows_b = []
for name in d6.index:
    col = lut2.get(name)
    rows_b.append(
        dict(
            序号=name,
            桥接方向="6.csv行(化合物) → 1.csv",
            原始名称=name,
            归一化名称=name,
            维度代码_4csv=col,  # 此方向实际是 1.csv 列名，复用列位
            协议卡短名="",
            匹配方式="命名映射-终版(任务#3已复核)" if col else "未匹配",
            在4csv列序位置=None,
        )
    )
B = pd.DataFrame(rows_b)
print(f"\nB 部分：6.csv 44 行 → 1.csv 列 匹配 {B['维度代码_4csv'].notna().sum()}/44")
unmatched_b = B[B["维度代码_4csv"].isna()]
if len(unmatched_b):
    print(unmatched_b.to_string())

# ---- 合并出表（A 50 行 + B 44 行）----
bridge = pd.concat(
    [
        A.rename(columns={"维度代码_4csv": "桥接目标代码"}),
        B.rename(
            columns={
                "序号": "序号",
                "维度代码_4csv": "桥接目标代码",
            }
        ),
    ],
    ignore_index=True,
)
bridge.to_csv(OUT + r"\感官标签桥接表.csv", index=False, encoding="utf-8-sig")
print("\n感官标签桥接表.csv 已写出：", bridge.shape)
print(bridge.groupby("桥接方向")["桥接目标代码"].apply(lambda s: s.notna().sum()).to_string())

# ---- 麦芽类措辞差异专项核查 ----
print("\n=== 麦芽类（Malt 系列）措辞对照 ===")
for _, r in tp[tp["R_name"].str.contains("malt")].iterrows():
    print(f"  {r['R_name']:14s} | Paper短名: {r['CleanName_Paper']:22s} | PanelFeedback: {r['CleanName_PanelFeedback']}")
