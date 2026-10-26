# 2026 MathorCup 大数据竞赛 A 题 附件说明（v5.0 提交版）

> 论文版本：v5.0（195 页：摘要 1+目录 2 无页码、正文含文献 26 页（自 1 起编）、附录 A 软件/复现命令 1 页+附录 B 全部源程序 34 件约 165 页）。
> 本附件 zip 与论文 PDF 配套；参赛承诺书（签名后）需另行单独上传。
> **全链审计单一入口：`results/审计汇总.md`**（52 项程序化校验+7 项断言资产+56 件 SHA256 一致性报告，逐项计数与运行命令）。

## 目录结构

```
code/            流水线全部源码（Python 3.12.10，Windows x64 实测；26 件，论文附录 B 第一部分）
  run.sh         一键复现（七段串行 + 尾部审计链 q2_repro_audit；断点续跑）
  requirements.txt  固定版本依赖（matplotlib 钉 3.10.*）
  src/           common / q1_pipeline / q1_card_delivery / q1_deepen / q2_pipeline /
                 q2_subgraph_sens / q3_pipeline / figures_* / m7_summary / 审查校验脚本
results/         三问交付物 + figures_data/ 图表契约件 + 审计件
                 · 问题1 三层交付（卡片版 xlsx 主交付约 3.1MB / 机读 CSV / 区间层）
                 · 审计件：审计汇总.md（单一入口）、reproduction_consistency.json（56 件
                   SHA256 五类判定，含 2 件数值等-字节差的机制级归因）、
                   nn_subsampling_check.json（NN 比行数敏感性，双层口径）
                 · 保真对照 v3（11 列：全量 9 列冻结 + copula_heldout/halfsplit_paired
                   互斥口径两列）由 make_fidelity_table.py 确定性再生
results/figures_data/  D1–D6/S1–S4/F1–F5 契约件 + G_resolution三档.csv（γ 披露锚）+
                       J_random119对照.csv（随机子集对照，实验号 17）+ A/B 新制图契约件
logs/            16 件运行日志（复现双口径见 logs/q2_final.log 的[复现]行）
data_derived/    量纲字典/命名映射/桥接表/阈值表/OAV_ref 锚点/NaN 报告 + 复核脚本
论文v4_全流程/   论文支撑脚本（8 件，论文附录 B 第二部分，与附录逐字节一致）：
  code/make_fidelity_table.py     保真表 v3 再生（全量 9 列冻结断言 + 互斥化 2 列；A1–A8）
  code/make_jaccard_random119.py  随机 119 列子集对照（池容量归因；B1–B4 断言）
  code/nn_subsampling_check.py    NN 比行数敏感性（20 次子抽样双层口径）
  code/make_gamma_table.py        γ 三档核验件
  code/q2_repro_audit.py          原始值口径复现证明审计再生（豁免清零）
  code/repro_consistency.py       重跑一致性报告（56 件五类判定）
  code/make_figA_figB.py          图 13/15 渲染（30 组数字断言）
  code/build_v4_zip.py            打包+SHA256 清单生成
  figures_data/                   新制图数据契约件
README.md        本文件
```

## 一键复现

```bash
cd code && bash run.sh
```
七段串行（q1_pipeline → q1_card_delivery → q1_deepen → q2_pipeline → q3_pipeline → figures_export → figures_deepen）+ 尾部审计链；各模块耗时以 logs/ 时间戳为准。论文新制图复跑：`python 论文v4_全流程/code/make_figA_figB.py`。

## 复现与审计制度（v5.0）

- **豁免件清零**：原 3 件备案豁免全部消除——保真对照由 make_fidelity_table.py 确定性再生；两份原始值口径 JSON 由 q2_repro_audit.py 审计再生（与历史归档逐字节一致，历史版本见基线归档）。
- **种子规则**：全局 42，派生 seed=42+1000×实验号+子序号；种子表登记：实验号 17（Jaccard 随机子集）、18（NN 子抽样）+ 互斥化实验显式例外备案（分裂流 2026 与参照列配对、生成流 20261025 验证专用流，详见 make_fidelity_table.py docstring）。
- **SHA256 交付清单**：`提交包/支撑材料清单.json`（zip 全条目+PDF 逐件哈希；打包脚本最后一步自动生成，任何文件改动后须重跑打包刷新清单）。

## 关键口径（详见论文 §4.1 与附录 A）

- 2/5/6.csv 均为 Spearman（原始值口径重算偏差 ≤6.7×10⁻¹⁶ 机器精度；建模矩阵口径因 73 缺失组内中位数插补存在 max≈0.067 的口径性偏差，两口径角色分述、见 logs/q2_final.log）
- 量纲：1.csv 231 特征列四类分型，负值为检出限删失；OAV_ref=10（敏感性 [10,100]）
- 3.xlsx 为空白协议模板（全数据集无 0–6 真值）——问题一为构造性估计而非标签拟合
