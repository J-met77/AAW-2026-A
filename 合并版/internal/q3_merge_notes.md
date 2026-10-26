# Q3 合并实现记录

## 写域与来源

仅新增 `合并版/code/q3_compare.py`、`合并版/code/test_q3_compare.py`、`合并版/results/q3/` 和本文件，不改旧稿/旧代码/基线，不commit。原始最新源为第四届红队B v5及蓝队hzf v3附件；本次统一ABC接口以本地2026初赛的hzf research_v2冻结实验为准。

自包含提取 hzf WorkingTransform、旧Generator及评价必要逻辑，**不直接import q3_research.py**（原模块import即mkdir）；不创建额外copied baseline模块。lead已同意此方案。旧Generator仅哈希验证重播，不重新选主配置，也不覆写原结果。

## 冻结协议

- 新配置固定：`per_style_copula_gate`、`independent_marginal`、`mean_diagonal_noise`。
- A生成、B标度/识别、C留出。A经验边际/工作变换/门、B距离标度与LogisticRegression(C=.03,balanced)均角色局部。C只在最终评价出现。
- 全部9个原ABC划分、每风格40谱；三目标Tripel/Kriek/Lambic等权；20次无放回n_A匹配采用原hzf完全相同seed。逐style/逐split全部保留，不以全数据部署ED冒充留出。
- 逐style copula：average-rank正态分数，active列协方差先规范为相关矩阵，再向单位阵收缩，保证采normalCDF前单位对角；常数列固定。经验分位反变换在A working空间进行，最终转回native。
- λ预定仅由n_A：≥15为.5，≥10为.7，其他.85。最多3次**同λ**A最终状态门重采，取首个通过；耗尽保留末次失败，不转入全局先验/其他生成器。阴性对照仅一次，不针对门优化，明确存在重试预算不等。
- 门为A训练IQR尺度NN比[.45,2]、KS(p≥.05)列比例≥.8、最终有限/风格支持域/常数固定；只是描述性启发式，不是化学/感官有效性。小样本KS无强检验力。两阴性过门不隐藏，也不预设其必败。
- A Faro单例：NN/cov=insufficient，不报通过；C样本<2或无双方可变列对时逐style相关NA。汇总残差相关不等于所有风格可估计。
- 旧十配置主要评价表只读复用。为了最终状态门、逐style相关、聚合经验诊断同口径，原生成器以原seed完整重播；每块数组SHA256须与旧generation_blocks一致，否则中断，不能将新诊断附到不同谱上。
- 每次native反变换/clip/常数固定后，重算最终有限值、支持域、NN/KS门、复制率、B空间相关与A内聚合经验带外率。未知物理恒等未修复；不移植B缺归一化MMD及全250重建4sum。

## 数字解释

新变体**不是旧B算法数字重现**：修复ties、相关单位对角与常数；切为A局部工作尺度、预定λ与有限A内重采；无全量先验混入、无未知汇总回归。旧hzf gaussian_copula是全A共享latent残差，非逐style copula。新变体不替换预定main，不依本次结果选冠军。

9轮共享原250款且原数据已探索，轮间SD仅划分敏感性；20次子样本MC不是新观测/置信区间。三目标A对C实谱是参照，不是必须战胜的门槛。独立列/均值噪声是诊断阴性，不承诺所有指标必差。

## 产物和依赖

默认baseline-root为 `合并版/baseline/hzf`，保持原2026初赛布局。首跑按用户指定外部root；data-dir独立指定官方附件。依赖/usr/bin/python3的numpy/pandas/scipy/sklearn/threadpoolctl；单线程，不用igraph，不安装包。

完整结果位于 `合并版/results/q3/`；机器manifest记录输入、源代码、输出哈希、版本及完整性。新3配置应有594逐style、27逐split、11880匹配MC行；合并旧十配置应有2574逐style/117逐split。最终部署为新3配置×三目标×200=1800化学谱，独立于留出表。Q1接口未接入，不作感官预测或可酿造保证。

运行和复核：

```bash
/usr/bin/python3 -B 合并版/code/test_q3_compare.py
/usr/bin/python3 -B 合并版/code/q3_compare.py --baseline-root /Users/b612-lp/Documents/mathorcup/2026初赛 --data-dir /Users/b612-lp/Documents/mathorcup/2026初赛/题目/初赛赛题/赛道A/附件
/usr/bin/python3 -B 合并版/code/q3_compare.py --data-dir /Users/b612-lp/Documents/mathorcup/2026初赛/题目/初赛赛题/赛道A/附件 --verify-only
```

测试覆盖角色隔离、ABC重复角色拒绝、ties/constant、单调逆变换、最后native状态门、单例/零LOO不足、缺失训练列显式失败及稳定线性数值收缩；8项单元测试通过。

## 首次完整运行结果（外部指定root，84.53秒）

|配置|三目标匹配ED|轮间SD|残差相关MAE|
|---|---:|---:|---:|
|旧main|0.645666|0.058249|0.146039|
|per_style_copula_gate|0.669596|0.049780|0.162460|
|independent_marginal|0.668802|0.049475|0.172382|
|mean_diagonal_noise|0.734986|0.085542|0.172035|

A对C真实子样本参照ED=0.565849。新copula未优于旧main，且ED与独立列近似；保留负结果，不能宣称相关结构提升总体生成质量。

三个新配置均177/198块A门通过，21块n_A=1不足；即所有177个可判定块，包括两阴性，均过门，反映该启发式门无区分能力。copula 197块首批结束，仅1块A内第二次重采。旧十配置零通过主要来自逐style支持域/常数要求，不能解释成旧谱“化学无效”，该门明显偏向按A风格范围裁剪的构造。

新copula的8.586%平均精确复制率全部来自17个单例块，21个单例块均单点/插补点塌缩；其他4块只是A局部插补与B复制距离下未被识别原样精确复制，并非新颖性。Faro 9轮均单例；Brut、Scotch、Flanders old brown部分轮亦单例。三目标非此单例情形。全量部署native键代表1.csv原始存储尺度（部分字段为log10），不是全列物理浓度。

首次9项verify全部通过。最终默认冻结mirror重跑89.47秒后，增强14项检查全部通过：输入/输出/脚本哈希、1980旧块重播、所有不足不通过、最后状态门、n_A匹配、保存新谱哈希、从全部23760保存评估谱独立重算11880次MC ED和复制率、无放回索引、最终门、独立全量部署有限值。最大ED差4.44e-16，复制率差0；完整记录见results/q3/verification.json。首次临时单轮smoke产物已清理，所有科学负结果、失败/不足与A内重试记录在最终全量表中保留。

数值说明：本机sklearn训练内部matmul共记录4293条浮点标记警告（按类型/来源聚合写warnings.json），未全局吞掉。线性预测使用显式einsum、拒绝非有限输出；全部冻结C识别和旧10配置所有generated识别率严格一致，旧化学谱1980块哈希严格一致。警告仍公开，不包装成无条件数值成功。
