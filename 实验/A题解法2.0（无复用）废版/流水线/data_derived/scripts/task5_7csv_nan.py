# -*- coding: utf-8 -*-
"""阶段1-6 7.csv NaN 处理报告：7csv_NaN处理报告.md

- 7.csv = 250×189（beer/beer_id/风格 + 186 个 aroma_/palate_/taste_ 描述符）；
- palate_acetaldehyde / palate_acetate / palate_dentist 三列 100% 缺失 =
  结构性缺失（论坛爬取语料中该描述符从未出现），判定为结构性排除 + 披露，
  不插补（规格 §1.4）；
- 其余 186 列无任何缺失（本数据实测）；全表不删行（红线）；
- 附 1.csv 73 缺失与检出限删失政策交叉引用（§1.4，特征空间内执行）。
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code" / "src"))
import common  # noqa: E402

REPORT_MD = common.NAN_REPORT_MD


def main() -> int:
    d1, _d4, _d5, _d6, d7 = common.load_raw()
    nn = d7.isna().sum()
    full_missing = [c for c in d7.columns if nn[c] == len(d7)]
    partial = {c: int(nn[c]) for c in d7.columns if 0 < nn[c] < len(d7)}
    n_desc = len(d7.columns) - 3
    prefixes = {}
    for c in d7.columns[3:]:
        p = c.split("_")[0]
        prefixes[p] = prefixes.get(p, 0) + 1

    n1_nan = int(d1.isna().sum().sum())
    n1_cols = {c: int(v) for c, v in d1.isna().sum().items() if v > 0}

    lines = [
        "# 7.csv NaN 处理报告（阶段1 · task5_7csv_nan）",
        "",
        "## 一、数据结构实测",
        "",
        f"- 7.csv 形状：{d7.shape[0]} 行 × {d7.shape[1]} 列 = beer / beer_id / tasting_category_fine 三列标识符 + {n_desc} 个感官描述符列；",
        f"- 描述符前缀分布：{prefixes}；",
        "- 全表 NaN 计数：{} 个缺失单元格（占 {:.2%}）。".format(
            int(nn.sum()), nn.sum() / d7.size,
        ),
        "",
        "## 二、结构性缺失判定（三列，100% 缺失）",
        "",
        "| 列名 | 缺失行数 | 缺失率 | 判定 |",
        "|---|---|---|---|",
    ]
    for c in full_missing:
        lines.append(f"| {c} | {len(d7)} | 100% | 结构性缺失（整列缺失，非随机缺失） |")
    lines += [
        "",
        "判定依据：三列在全部 250 个样品上无一观测值，属论坛评论语料中该描述符"
        "从未被触发（palate_acetaldehyde / palate_acetate / palate_dentist），"
        "为数据采集结构所致而非测量遗漏；任何插补（组内中位数/全局中位数/零填充）"
        "都会制造 250 个纯造假观测，故判定为**结构性排除 + 披露，不插补**"
        "（规格 §1.4）。",
        "",
        "## 三、其余列缺失情况",
        "",
    ]
    if partial:
        lines.append("| 列名 | 缺失行数 | 处理 |")
        lines.append("|---|---|---|")
        for c, k in sorted(partial.items(), key=lambda kv: -kv[1]):
            lines.append(f"| {c} | {k} | 随机缺失（本表无部分缺失列时本段为空） |")
    else:
        lines.append(
            f"除上述 {len(full_missing)} 个结构性缺失列外，其余 {n_desc} 列与 3 个标识符列"
            "在本数据中**零缺失**（无部分缺失单元格），无需插补。"
        )
    lines += [
        "",
        "## 四、处理政策（红线，P04 校验对象）",
        "",
        "- **不删行**：7.csv 保留全部 250 行；不做任何行删除；",
        "- **不删异常值**：负值≠异常（z 值列）；不设异常剔除；",
        "- **结构性排除**：仅上述 3 列整列排除出建模特征，且在论文与方法披露；",
        "- **不插补**：三列不做任何形式的值填充；",
        "- 后续使用（层 0 路径消融 7.csv 三段桥）仅使用 186 个非缺失描述符列。",
        "",
        "## 五、交叉引用：1.csv 缺失与检出限（规格 §1.4）",
        "",
        f"- 1.csv 特征缺失共 {n1_nan} 个，分布：{n1_cols}；政策=风格组内中位数插补、"
        "全列中位数兜底（在 common.feature_space 内执行，不落盘改写原始数据）；",
        "- 1.csv 检出限删失指纹：log10 浓度列含哨兵值 -1.81781854（≈log10(0.0152)，"
        "规格 §1.3-4 记 −1.824=log10(0.015) 指纹家族）；校准集 0 值=低于检出限；"
        "删失值原样保留（Xc=10^x → LOD 值），不按错误值处理、不删除；",
        "- 7.csv 三列 palate 结构性缺失与 1.csv 随机缺失性质不同，处理方式不同"
        "（排除 vs 插补），二者均不触碰行删除。",
        "",
    ]
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"[task5] 写出 {REPORT_MD}")
    print(f"[task5] 结构性缺失列: {full_missing}；部分缺失列: {partial or '无'}")
    if set(full_missing) != {"palate_acetaldehyde", "palate_acetate", "palate_dentist"}:
        print("[task5][失败] 结构性缺失列与规格 §1.2 点名不符")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
