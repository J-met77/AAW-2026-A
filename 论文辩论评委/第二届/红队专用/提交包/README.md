# 2026 MathorCup 大数据竞赛 A 题 附件说明（v4 提交版）

> 论文版本：v4.3（全册 133 页：摘要 1 页+目录 2 页（均无页码）、正文含文献自 1 起编至 26、附录 104 页全量源程序 26 件）。
> 本附件 zip 与论文 PDF 配套；参赛承诺书（手写或电子签名）需另行单独上传，勿忘。

## 目录结构

```
code/            全部源码（Python 3.12.10，Windows x64 实测）
  run.sh         一键复现入口（七段串行：q1_pipeline → q1_card_delivery → q1_deepen
                 → q2_pipeline → q3_pipeline → figures_export → figures_deepen；含断点续跑）
  requirements.txt  固定版本依赖（与论文附录表 A.1 逐项一致）
  src/common.py        公共件：量纲字典驱动的特征空间/OAV 管线/种子规则（全局 42）
  src/q1_pipeline.py   问题 1：层0 多任务回归（ENet/PLS/Ridge）+ 三锚定标定 + bootstrap B=1000
  src/q1_card_delivery.py  问题 1 卡片版主交付（251 sheet 复刻 3.xlsx 协议卡）
  src/q1_deepen.py     问题 1 深化验证（双轨对照/断链证据/表面效度/等级分布）
  src/q2_pipeline.py   问题 2：Spearman 复现→建图→Leiden 共识→三法重要性→Jaccard 两版
  src/q3_pipeline.py   问题 3：22 风格 copula 生成+质量门+四件套+双口径缺陷约束+迁移+画像
  src/figures_*.py     图表渲染；src/m7_summary.py 验证族汇总；其余为审查/校验辅助脚本
results/         三问交付物 + figures_data/（图表数据契约件）
                 问题 1 三层交付：
                   问题1_感官评分表_卡片版.xlsx（主交付·形式层，251 sheet，约 3.1 MB——打包已确认计入本 zip）
                   问题1_感官评分表.csv（机读层 = 250×51 整数宽表）
                   问题1_连续分与区间.csv（区间层 = 50 维连续分 ŝ + bootstrap 区间）
                 问题 2/3 交付物与验证族 JSON；2 件 DG-B2 备案豁免件随 results/ 续带：
                   问题2_复现证明_原始值口径.json、问题2_6csv复算_原始值口径.json（原始值口径
                   机器精度证明，26 565+2 200 格偏差 ≤6.7×10⁻¹⁶；重跑不产出、随包续带）；
                   问题3_相关结构保真对照.csv（图"结构保真散点"判别主件，v2：9 列×8 风格，
                   含 real_halfsplit 对半分裂参照）由 code/make_fidelity_table.py
                   （亦在 zip 论文v4_全流程/code/）确定性再生
logs/            16 件运行日志（八个主模块日志 + 辅助日志）；建模矩阵口径复现检查行见
                 logs/q2_final.log 的[复现]行（max≈0.067，源于 73 缺失插补，与原始值口径角色分述）
data_derived/    数据考据产出：量纲字典-正式版、命名映射-终版（231）、感官标签桥接表、
                 文献阈值表、OAV_ref 锚点表、7csv_NaN 处理报告 + 复核脚本 scripts/
论文v4_全流程/   论文 v4 专用支撑（与论文附录指引路径一致）：
  code/make_figA_figB.py        图 15（灵敏度全景）与图 13（结构保真散点三层对照）复跑脚本
                                （内置 30 组数字断言，任一与落盘件不符即抛错停工）
  code/make_fidelity_table.py   问题3_相关结构保真对照.csv（v2）确定性再生脚本
                                （固定种子完整重放×2 + 断言 A1–A5 + 幂等校验后覆写）
  code/make_appendix_tables.py  附录制表脚本（数值程序化导出，勿手改表）
  code/q2_repro_audit.py        复现证明件审计脚本（口径逆向锁定 scipy.spearmanr(nan_policy="omit")，
                                断言与豁免件逐字段一致后落盘，幂等）
  figures_data/A_灵敏度全景.csv、B_结构保真散点.csv（新制图数据契约件）
README.md        本文件
```

## 一键复现

```bash
cd code && bash run.sh
```

七段串行含断点检查点；各模块耗时以 logs/ 时间戳为准。两张新制图在仓库根目录执行
`python 论文v4_全流程/code/make_figA_figB.py` 复跑（数据全部来自 results/ 落盘件）。

## 关键口径（详见论文 §4.1）

- 2/5/6.csv 均为 Spearman（原始值口径重算偏差 ≤6.7×10⁻¹⁶ 机器精度；建模矩阵口径因 73 缺失
  组内中位数插补存在 max≈0.067 的口径性偏差，两者角色分述、见 logs/q2_final.log）
- 量纲：1.csv 231 特征列四类分型（log10 浓度/原始浓度/理化 log10/派生汇总），负值为检出限删失
- OAV_ref=10（工作约定，敏感性 [10,100]）；随机种子全局 42，派生 seed=42+1000×实验号+子序号
- 3.xlsx 为空白协议模板（全数据集无 0–6 真值）——问题一为构造性估计而非标签拟合
