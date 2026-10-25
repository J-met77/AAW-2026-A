# 2026 MathorCup 大数据竞赛 A 题 附件说明

## 目录结构

```
code/            全部源码（Python 3.12）
  run.sh         一键复现入口（安装依赖→依次执行三问管线→导出图表数据）
  requirements.txt  固定版本依赖
  src/common.py      公共件：量纲字典驱动的特征空间/OAV 管线/种子规则（全局 42）
  src/q1_pipeline.py 问题 1：三锚定标定+双轨重建（层0 ENet/PLS/Ridge CV + 统计锚 + 化学锚 + bootstrap B=1000）
  src/q2_pipeline.py 问题 2：Spearman 复现→建图→Leiden 共识→三法×bootstrap500→Jaccard 两版→论证层
  src/q3_pipeline.py 问题 3：22 风格 copula 生成+质量门+四件套+双口径缺陷约束+迁移+画像
  src/figures_*.py   图表渲染（数据图/流程图）
  src/m7_summary.py  验证族汇总    src/m9_materials.py 材料包索引
  src/p_first_round.py / p_final_review.py  评审程序化校验
results/         三问交付物 + figures_data/（图表数据契约）
                 问题1 三层交付（增补裁定 A1）：
                 问题1_感官评分表_卡片版.xlsx（主交付·形式层 = 251 sheet 复刻 3.xlsx 协议卡按协议填好：
                   强度行勾选刻度 1-6 打 x、0 分整行留空；子项行出现标记 x；显示列静态整数（子项=协议投影，
                   即出现时显示分类总体强度——独立等级以 CSV 机读层为准）；A/F_acetaldehyde 附录降置信批注；
                   summary=模板同款跨表公式镜像+缓存值注入（机读可读；模板 barnyard 错线已修正））
                 问题1_感官评分表.csv（机读层 = 250×51 整数宽表，与品评协议 summary 同构）
                 + 问题1_连续分与区间.csv（区间层 = 50 维连续分 ŝ+bootstrap 区间+附录降置信维）
                 注：卡片版 xlsx 约 3 MB，打包 zip 时确认计入
data_derived/    数据考据产出：量纲字典-正式版（234 列）、命名映射-终版（231）、感官标签桥接表（94/94）、
                 文献阈值表、OAV_ref 锚点表、7csv_NaN 处理报告 + 复核脚本 scripts/
```

## 一键复现

```bash
cd code && bash run.sh
```

约 1.5–3 小时（问题 2 的 bootstrap 500×2 为主导；含检查点断点续跑）。

## 关键口径（详见论文第 5 章数据核查与口径校准）

- 2/5/6.csv 均为 Spearman（原始值重算偏差 ≤6.7×10⁻¹⁶，双矩阵机器精度复现）
- 量纲：1.csv 231 特征列 = log10 浓度 173 + 原始浓度 48 + 理化 log10 6 + 派生汇总 4（共享 70 列校准对账 = 37 log10 + 33 raw）
- OAV 浓度源：log 列 10^x 优先；校准集 0 值=低于检出限
- OAV_ref=10（文献惯例+工作约定，敏感性 [10,100]）
- 随机种子：全局 42，派生规则 seed=42+1000×实验号+子序号
