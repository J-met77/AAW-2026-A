# Q3 v2：小样本生成对照与多目标迁移

**这是同一250款啤酒、看过v1后的探索性再分析，不是新外部验证。**

## 冻结规格与实测执行

- 协议SHA256：`640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524`。Python 3.9.6；单线程；旧9个A/B/C成员和顺序不变。
- 十个配置均计算、全部保留；每轮22风格各40谱，共79,200评估谱。最终三个目标每配置各200，共6,000谱。
- 主指标是三个目标风格等权、20次固定无放回n_A样本匹配的经验ED；B独立拟合距离标度/识别器，C不选择配置或迁移参数。
- 9轮共享原250啤酒，SD只是重划分敏感性；20次MC也不是新增实样本或置信区间。

## 生成比较：完整候选而非只报获胜者

|配置|三目标匹配ED↓|轮间SD|22风格多样性比|22风格精确复制率|
|---|---:|---:|---:|---:|
|main|0.645666|0.058249|0.5955|0.0000|
|no_mean_shrink|0.682844|0.056844|0.5781|0.0000|
|strong_shrink|0.713681|0.068052|0.6029|0.0000|
|diagonal|0.641567|0.056787|0.5995|0.0000|
|low_temperature|0.706321|0.057451|0.3318|0.0000|
|full_temperature|0.667506|0.076447|0.8651|0.0000|
|style_bootstrap|0.784063|0.057376|0.7097|1.0000|
|shared_residual_bootstrap|0.657136|0.049859|0.8418|0.0000|
|factor_gaussian_rank8|0.641233|0.060007|0.5989|0.0000|
|gaussian_copula|0.684633|0.067939|0.4831|0.0000|

样本数匹配A实谱对C基线ED为0.565849；main为0.645666。
风格bootstrap是记忆阳性对照，保留被抽原行的NA；其复制率/缺失和重复不是新算法成功。共享残差bootstrap无额外温度；因子模型rank≤8，剩余方差对角噪声；copula只用A经验边际。
所有配置的识别率、全40谱ED、匹配coverage、相关误差、裁剪和支持域计数保留于[逐风格指标](<evaluation_by_style.csv>)和[逐轮指标](<evaluation_splits.csv>)。识别率提高可能来自集中到风格中心，不能单凭该指标宣称真实。
近复制阈值=.1×每轮C到全部A最近B空间距离的中位数，仅用于事后报告；退化阈值NA。距离和复制率不是隐私或无记忆保证。

## 五项聚合：没有公式就不能伪造恒等

kcalperc和四sum都是计算属性，但本轮证据未识别完整组分/权重/单位/构造次序。五项formula_verified均为false，未实施物理恒等投影。
另用排除全部五聚合项的226维基础特征、A内3折Ridge(alpha=10)预测每项，目标仅用观测值拟合。90%绝对OOF残差带是描述性的经验一致性诊断，既不是严格预测区间，也不是质量守恒/正确公式。所有预处理在相应训练内。
B/C及每配置每风格的经验带外率完整保留于[聚合经验诊断](<aggregate_diagnostics.csv.gz>)；带内不能解除公式unknown。

## 多目标迁移、约束代价与回退

主迁移生成器预定为main，不根据C选择。每源64候选：alpha=0唯一原NA谱，加alpha=.05…1/1.25、rho=0/.5/1。Gaussian条件投影后支持域repair，不声称含支持域约束的全局QP最优。
三个最小化目标为A目标距离、源位移和正交风格主方向的残差损失；最后一项仅为统计个体性定义，不等于感官个体性。逐源Pareto保留重复标识和全部失败/拒绝原因。
固定代表只在位移≤.5、残差损失≤.5内最小目标距离，须严格改善，否则精确回退。预算是统计尺度，不是物理安全阈值。
- 外层C源共33次出现：B独立Tripel识别率 0.0303 → 0.0909；概率 0.047262 → 0.078646。只在选择完成后打分，不进入Pareto/代表选择。
- 全量11源：非零迁移11，原谱回退0；平均A目标距离 0.947945 → 0.524522；平均改动 0.474300。全量拟合和全量B描述不是泛化证据。
- 全量源九缺陷97项观测、2项Diacetyl未知；九项完整可核验9/11。缺测正迁移零输出仅来自非负边界假设，证书仍NA；回退保留原NA。
- DMS/DES/H2S/MeSH单位ug/L，其他保护项mg/L。mean/median感官参考阈值分别计算超阈负担；MeSH、nonenal阈值NA。阈值不是食品安全限值或全风格适宜上限，不增加也不等于低于阈值。
- 留出源低于A下界时优先保留缺陷上界；支持域冲突原样报告，不伪称完全分布内。Stale hops无一对一化学字段/阈值，真实非恶化不可核验。

## 模型闭环 ≠ 现实品评

Q1 v1全数据部署模型只提供50维处理后感官画像与逐源代理冲突诊断，不用于本轮化学选择；它已见过原250啤酒，预测不是独立品评。原始0–6仍不可识别。
化学不增加不能保证50维多变量感官预测单调；所有代理恶化也保留。未验证真实酿造可达性、反应/质量守恒、真实stale hops、真实口感安全。需要新批次、盲品、受控添加/酿造与主办方公式/LOD说明。

## 复现与审计数据

```bash
/usr/bin/python3 赛道A-啤酒/code/research_v2/q3_research.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/q3_research.py --verify-only --replay
```

- [配置与哈希](<run_manifest.json>)、[复算检查](<checks.json>)、[警告](<warnings.json>)、[失败/solver日志](<failure_log.json>)。
- [20次匹配子样本指标](<matched_mc.csv.gz>)、[块seed/完整数组哈希](<generation_blocks.csv>)和[评估复核谱](<evaluation_samples.npz>)；--replay逐块重建并核对全部79,200谱哈希。
- [最终6000谱](<final_generated_profiles.npz>)、[全部迁移候选](<migration_candidates.csv.gz>)、[未投影/条件投影/repair后谱](<migration_profiles.npz>)、[逐源选择](<migration_selected.csv>)。
- [逐候选逐缺陷原单位/双阈值/NA证书](<migration_defects.csv.gz>)、[预算敏感性](<migration_budget_sensitivity.csv>)。
- [生成比较图](<generation_comparison.png>)、[Pareto图](<migration_pareto.png>)（另有SVG/PDF）。

本报告由实际数值表自动生成；独立审计另行执行。

## 补充复核与同口径对照

**主要负结果：十个生成配置的三目标匹配ED均不及同样本数A实谱基线。**rank8只比main略低，仍非成功的分布改进；不据此更换预定main。
样本匹配后结论弱于“40生成谱对少量A实谱”的非等样本比较；匹配ED含对角项且每类n很小，统计量仍有有限样本偏差。bootstrap有放回会产生重复，ED高于无放回A基线并不矛盾。
采用/不提升为主方案的逐配置理由见[方法决策表](<method_decisions.csv>)；全部配置与负结果不删除。

### source / 原v1约束端点 / 新代表：相同C源上的比较

原v1端点即当前网格alpha=1,rho=1（main同一A拟合及投影），不是直接拼接旧报告数字。以下每行使用相同33次C源出现、同一B识别器；pooled33按源出现加权，equal9按split等权，不能混比。33次为11款原啤酒各三次，不是33个独立外部样本。

|权重|方案|Tripel识别率|Tripel概率|B目标距离↓|A目标距离↓|
|---|---|---:|---:|---:|---:|
|pooled33_C_source_occurrences|source|0.030303|0.047262|0.996738|0.971328|
|equal9_split_mean|source|0.027778|0.046772|1.000834|0.976325|
|pooled33_C_source_occurrences|legacy_alpha1_rho1|0.181818|0.093405|0.887009|0.787675|
|equal9_split_mean|legacy_alpha1_rho1|0.194444|0.092535|0.889169|0.788727|
|pooled33_C_source_occurrences|new_fixed_budget|0.090909|0.078646|0.628064|0.547987|
|equal9_split_mean|new_fixed_budget|0.092593|0.078036|0.630591|0.551372|

完整逐split值及SD见[九split对照](<migration_point_comparison_by_split.csv>)和[两种权重汇总](<migration_point_comparison_summary.csv>)。
新代表更接近模型目标均值，却不保证比原端点更容易被独立B判为Tripel；它优化的是预定A目标与预算，不是B分类成功率。
固定.5预算当前没有选择原谱回退，不等于无法失败；所有44组原NA回退候选及.25/.5/1预算结果均保留，回退分支经过逐值含NA复核。

### 聚合经验一致性与感官代理负结果

|聚合项|真实C带外率(9轮均值)|main生成带外率(9轮×22风格宏均值)|
|---|---:|---:|
|kcalperc|0.0880|0.0188|
|esters_sum|0.0667|0.0432|
|aroma_hops_sum|0.0971|0.0611|
|acids_sum|0.0521|0.0244|
|sulfur_sum|0.0786|0.0034|

这些只是原存储数值的可预测性；生成落入经验带也不能把五个公式unknown变成通过。

|感官代理|平均变化|最大个体变化|不增源数/11|
|---|---:|---:|---:|
|X4vg|+0.304987|+0.499672|0|
|diacetyl|-0.077993|+0.160141|7|
|dms|-0.253923|+0.156305|9|
|stale_hops|-0.095814|+0.153892|6|
|t2n|-0.369304|+0.136563|10|

全量代表rho=0的源9/11、rho=.5的源2/11；固定目标优先会牺牲部分源类残差，不可宣称全部保留个性。
[感官逐源变化](<sensory_transfer_diagnostics.csv>)保留所有550项，且没有反馈筛选；[代理冲突图](<sensory_proxy_conflicts.png>)不是真实品评。
mean/median逐原单位阈值汇总见[阈值表](<migration_threshold_summary.csv>)；未加总ug/L与mg/L超阈负担。[候选排除理由](<migration_candidate_decisions.csv.gz>)分开化学可行、预算不符、无严格改进和代理/物理未知。

### 数值警告不隐藏

运行环境会发出matmul除零/溢出/invalid告警，原始计数与位置保留于[warnings](<warnings.json>)，不是把警告静默当作成功。
以不调用BLAS的einsum重新构造A/B收缩协方差、Cholesky重构、B/C及留存G的Logistic分数/概率，并以独立dual线性方程解核对全部180个A-inner/full Ridge。238个数组数值比较按rtol1e-9/atol1e-11通过。
最大绝对差：协方差1.11e-16、Logistic分数1.07e-14、Ridge预测1.95e-14。详见[数值交叉核查](<numerical_crosschecks.json>)。这是对已计算数组的核验，不是外部验证，也不声称已经识别/消除底层告警根因。

NumPy matmul、独立scipy BLAS dgemm及einsum对照的最大绝对差分别为7.99e-15 / 7.99e-15；全部输入与结果有限。触发操作、形状、幅度界、警告位置和可复核操作数见[触发操作](<matmul_trigger_operations.json>)及[操作数](<matmul_operands.npz>)。
三次非收敛（若数值相同重跑）以实际[solver收据](<solver_receipt.json>)为准：共3项、被选代表0项；最大投影梯度残差1.91e-09、上界违反0。非收敛可行迭代点原样保留，不声称全局QP最优，repair后结果同样没有该最优性证明。
