# M3 执行日志（data-engineer）· DG-A §四 六项收尾

> 执行：M3 会话（2026-10-24，任务 #3/#4/#5）+ Z0 代执行（#6/#7/#8，子智能体派发接口限流期间总指挥接手）。
> 工作区：C:\Users\21732\Desktop\mathorcup正赛\A题\流水线\data_derived\

## 一、六项状态汇总

| # | 任务 | 状态 | 产出 |
|---|---|---|---|
| 3 | 模糊映射复核 | ✅ | 命名映射-终版.csv + 映射复核报告.md（fuzzy 10 条全为 E/Z 异构体命名转换，重算偏差 ~1e-16 全实锤；221 条 direct/chemrow/manual 偏差 0.000000） |
| 4 | 5/6.csv 感官标签桥接 | ✅ | 感官标签桥接表.csv（94/94 全桥接，无未匹配）+ 桥接报告.md（麦芽类措辞=CleanName_PanelFeedback 双措辞体系所致，已闭合；A_hops_noble/orange 的 PaperLong 官方表笔误，L 层禁用 Long 名） |
| 5 | 7.csv 750 NaN | ✅ | 7csv_NaN处理报告.md（3 列 palate 整列 100% 缺失=结构性 missing-by-design，排除+披露不插补；政策三点优于论文 NaN→0，附 1.csv 73 NaN 联动定位） |
| 6 | 文献阈值表 | ✅ | 文献阈值表.csv（t2n 0.05/0.035/0.1、eugenol 40、limonene R200/S500、IBU 4–7 参考；pH/CO₂/乙醇无单点阈值如实标注按 S8 回退；isovaleric 未定位备查） |
| 7 | OAV_ref 锚点 | ✅ | OAV_ref锚点表.csv + OAV_ref锚点说明.md（主锚 10、敏感性 [10,100]；性质=文献惯例+工作约定双重披露；对答案机制兜底） |
| 8 | 量纲字典正式回写 | ✅ | 量纲字典-正式版.csv（234 列全覆盖）+ scripts\task8_*.py |

## 二、#8 量纲字典定案详情（Z0 代执行）

- **共享 70 列对账终判：37 log10 + 33 raw，零混合**（判据=中位偏差：log10 列 10^x 与校准值中位偏差≤0.05；raw 列直接差中位偏差≈0）。
- 偏差结构（诊断脚本 task8_diag.py 落档）：log10 组的偏差行全部对应校准集 y=0（低于检出限）行——10^(−1.824)=0.015 vs 0 的 LOD 约定差，非对账失败；raw 组偏差为 1–5 行个别离群（如 linalool max 32.485 vs 33.568，M2 已记载）。
- **全 234 列分类**：log10浓度 173 + 原始浓度 48 + 理化log10 6（pH/bitterness/ethanol/color.EBC./glycerol/CO2.PSI. 按共享对账与指纹）+ 派生汇总 4（*_sum）+ 标识符 3。
- 未共享 161 列用检出限指纹（min≈−1.824）与结构启发式判定，证据列明标「无校准对账」，附录披露。

## 三、两处权威文档勘误（不构成铁律冲突，落档备 L13 对账）

1. **M2 档案 §六「log10 27 列 + raw 41 列」计数不准**：实测共享 70 列=37 log10 + 33 raw。M2 列举的列名清单与实测判定**方向完全一致**（DMS/bitterness 等确为 log10；X2.3.butanedione/linalool 等确为 raw），仅合计数与个别归类有误。
2. **M2 档案「全部酯类 log10」表述过宽**：ethyl.butyrate / ethyl.isobutyrate / hexyl.acetate 实测为 **raw**（raw 中位偏差 0.0000，log 中位偏差 ~1.0+）。OAV 计算时这三列直接用值、勿 10^x。isopentyl_acetate 则确为 log10（组内不同列不同量纲——量纲字典逐列为准的根本原因）。
3. **M2 §二「阈值表 262 vs 261 行差 1」不成立**：实测 8.xlsx 与 zenodo supplemental.xlsx 的 Sensory thresholds 均 261 行、共同行数值差 0（疑此前按 max_row 把尾部空行计入）。
4. 阶段0 报告 §二「233 数值列」口径（含 beer/beer_id）→ 统一为「234 列=3 元列+231 特征列」（映射复核报告 §四已定案）。

## 四、待 Z0 裁决

无（上述勘误均为实测更正，不触碰铁律与 DG-A 条目；已由 Z0 以 DG-B1-003 记录转正）。
