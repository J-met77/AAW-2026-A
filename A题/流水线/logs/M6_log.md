# M6 执行日志（implementation-coder）· Z0 代执行

> 派发接口限流期间由 Z0 按 specs\M5_algorithm_spec.md 直接实现。2026-10-24。
> 代码：code\src\{common, q1_pipeline, q2_pipeline, q3_pipeline, figures_export, m7_summary}.py + requirements.txt + run.sh

## 一、实现状态

| 模块 | 状态 | 说明 |
|---|---|---|
| common.py | ✅ | 量纲字典驱动的规范特征空间（log10 列 10^x、raw 列 log10(c+ε)）、OAV 管线、种子规则 |
| q1_pipeline.py | ✅ v2.2 | 三锚定标定全五层；层0 CV 择优（ENet 胜出，DG-B1-004）；bootstrap B=1000 层0+标定逐次重拟合 |
| q2_pipeline.py | 🔄 运行中 | 修复映射方向 bug 后重启；三法×bootstrap 500×2 版（joblib 4 并行） |
| q3_pipeline.py | ⏳ 待跑 | 22 风格 copula+质量门+四件套+双口径迁移+画像；画像段已改为吃 Q1 F4 表（mu/sigma 列） |
| figures_export.py | ✅ | F1a 量纲全景+F1b 校准对账（173/48/6/4 分类） |
| m7_summary.py | ✅ 待跑 | 吃三问产出 → V1_validation.json |

## 二、关键实现裁定（B1 级，均已记 DG-B 决议）

1. DG-B1-004：层0 主模型 CV 择优 → ENet（0.167）胜 PLS（0.113）；PLS/Ridge 全报消融。
2. DG-B1-005：SHAP 砍除（M4 砍序首位）；permutation 全数据版；bootstrap 频率覆盖 EN+MDI。
3. bootstrap 区间有效性修正：层0 ENet 多任务单拟合 0.02s → B=1000 全重拟合可行（v2.1 仅标定层重拟合导致区间宽度退化 0）。
4. 语义锚定表：12 个点名维度直锚（含 clove→limonene 主/eugenol 备选——依决策记录「clove 真驱动 limonene」）；30 个 blend 维度 origin 类 OAV（max 聚合，S9）；断链维度（diacetyl/dms/stale_hops 等 10 维）统计锚兜底并披露。
5. 类 OAV origin 桥：field_name_R→(阈值表 chemical_name)→S1.Compound→Origin_main，38/43 阈值化合物挂上 origin（Yeast 25/Bacteria 3/Malt 6/Hops 4）。

## 三、Q1 结果要点（v2.2 实测）

- 层0：PLS(最优 nc=10) CV R²=0.113 / Ridge=-0.017 / **ENet=0.167**；论文 GB 基线 mean=0.359（50 维对表 S1_层0逐维性能对S3.csv——修正 R_name 双词汇表 bug 后 50/50 全匹配）。
- 锚定：化学 31 维（12 语义直锚过审 + 类 OAV + 部分切点失效回退）+ 统计 19 维；断链清单与 DG-A 一致。
- 区间：中位宽度 1.0（≤2 验收通过），宽度≤2 占比 75%；翻转率 0.173；V1 化学vs统计加权 κ=0.135。
- 交付：问题1_感官评分表.csv (250, 201)=250×50×4 列组+附录 2 维。

## 四、已知偏差与披露点（进论文/评审）

1. 7.csv 桥描述符 183 列（186 中 3 列整列缺失排除）。
2. Q1 层0 bootstrap 为「行重采样→层0+标定全重拟合」——非嵌套 CV（披露）。
3. Ridge 表现差（-0.017）系 alpha 网格未调——作为消融如实报告。
4. 2.csv 复现、6.csv 复算、MDI 对照、Jaccard 两版——待 Q2 完成后回填本日志 §五。

## 五、终版结果汇总（2026-10-24 收官）

- Q1（v5）：化学锚 25（9 语义直锚+16 类OAV）+统计锚 25；层0 ENet 0.167（23/50 维反超论文基线）；V1 κ=0.128、V2 翻转率 0.316、V3 结构相关 0.805、V6 区间宽度 2.0（验收线边界）；交付 250×50×4+附录 2 维。
- Q2：46 社区/119 代表；Jaccard 前后 0.172→0.238（EN~MDI）；6.csv 复算原始值口径 max=6.7e-16；MDI 对照 top-20 重叠 1/秩相关 0.434（命名修正后）。
- Q3：22/22 过门（gq 尺度修复后 NN 0.61–1.18）；迁移 4 可行+7 投影精修，44/44 严格达标；MMD p≥0.31；KS 全部优于真实基准。
- 全部可复现：run.sh 一键；检查点机制防长任务丢失。
