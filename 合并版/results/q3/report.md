# Q3统一ABC探索比较

**新copula是修正变体，不与旧B数字等价；旧main仍为预定基线，不按本表挑选冠军。**

## 协议与边界

- A生成/B训练尺度与识别器/C真实留出严格隔离；预处理、经验边际、λ、门与重试只见A。B的LogisticRegression与原hzf参数相同。
- 逐风格40谱，ED用与原hzf完全相同seed的20次无放回n_A匹配；三个目标Tripel/Kriek/Lambic等权。不是只对保存的全量谱计算ED冒充留出。
- 新逐风格copula用average ranks保留ties，收缩相关矩阵单位对角，常数列固定。λ按n_A分档(.5/.7/.85)，不调参；最多3次同λ批次在A最终状态门内取首个通过，否则保留末次失败。阴性对照仅一次，不针对门优化。
- 训练内IQR尺度NN比[.45,2]、KS(p≥.05)列占比≥.8、有限值、风格支持域、常数固定构成启发式门。**它不是化学/品评认证，小样本KS低功效；阴性过门是局限而非程序出错。**
- n_A<2或真实LOO为零时NN为NA，gate为insufficient，绝不算通过。逐style相关只在C≥2且双方可变的列对上计算，其余NA；汇总残差相关不是22风格均可估计。
- 所有门/复制/相关/聚合诊断均针对最终native状态。未移植未知4sum/kcal物理恒等回归，也未移植旧B缺归一化MMD。聚合项仅A内3折Ridge的90%绝对残差带描述，不能解除physical_identity_verified=false。
- 旧10配置ED/识别/复制等表只读复用；为共同最终状态门和聚合诊断，以自包含原算法重播每块40谱，全部哈希核对通过才附着诊断。旧style_bootstrap原NA保留。
- 距离近复制阈值=.1×每轮C到全部A的B空间最近距离中位数，是事后指标，不参与门或重试。精确复制按B空间1e-8容差，非隐私证明。
- 9轮复用原250款且数据已探索；SD是划分敏感性，不是独立批次置信区间；20次MC亦不是新增实样本。

## 完整配置结果

|配置|三目标匹配ED↓|轮间SD|相关MAE↓|精确复制率|最终A门通过/全部|不足|
|---|---:|---:|---:|---:|---:|---:|
|main|0.645666|0.058249|0.146039|0.0000|0/198|21|
|no_mean_shrink|0.682844|0.056844|0.145816|0.0000|0/198|21|
|strong_shrink|0.713681|0.068052|0.146089|0.0000|0/198|21|
|diagonal|0.641567|0.056787|0.171380|0.0000|0/198|21|
|low_temperature|0.706321|0.057451|0.146108|0.0000|0/198|21|
|full_temperature|0.667506|0.076447|0.145935|0.0000|0/198|21|
|style_bootstrap|0.784063|0.057376|0.171556|1.0000|0/198|21|
|shared_residual_bootstrap|0.657136|0.049859|0.157970|0.0000|0/198|21|
|factor_gaussian_rank8|0.641233|0.060007|0.157420|0.0000|0/198|21|
|gaussian_copula|0.684633|0.067939|0.142574|0.0000|0/198|21|
|per_style_copula_gate|0.669596|0.049780|0.162460|0.0859|177/198|21|
|independent_marginal|0.668802|0.049475|0.172382|0.0859|177/198|21|
|mean_diagonal_noise|0.734986|0.085542|0.172035|0.0859|177/198|21|

三目标A真实子样本对C匹配参照ED=0.565849。该参照不是必须击败的真理门槛；不隐藏未胜或门失败。

## 负结果与诊断局限

- 新copula没有改善旧main的三目标匹配ED，且与独立边际近似；不能据此宣称加入相关结构带来生成质量提升。逐目标结果完整保留。
- 三个新配置在可判定风格块上同样通过A门：阴性也被接收，门不能单独辨别相关结构或总体真实性。旧配置的零通过主要来自更严格的逐style支持域/常数要求，不表示旧谱化学无效；该门偏向按A风格范围裁剪的构造。
- 新copula有21个n_A=1块，全部为单点/插补点塌缩、门状态insufficient；其中17块在B空间复制指标为100%，另外块可能仅因缺失值A局部插补而未被标记精确复制，并非产生了可验证新颖性。
- 本轮记录4293条数值警告，见[warnings](<warnings.json>)（主要为本机sklearn训练内部matmul浮点标记）。没有全局吞掉警告：线性预测改用显式einsum并拒绝非有限输出；全部旧C识别和旧10配置生成识别率均严格复现，全部旧化学谱块哈希一致。警告不被包装成统计成功。
- 聚合带外率低不等于物理正确，近/精确复制低也不等于隐私或无记忆。重试预算copula最多3批、阴性1批不同，因此门通过差异亦不能作无偏算法排名。

## 机器表与全量部署

- [新配置逐style](<new_evaluation_by_style.csv>) / [逐split](<new_evaluation_splits.csv>)；[13配置同口径表](<evaluation_by_style.csv>) / [split](<evaluation_splits.csv>) / [摘要SD](<summary_metrics.csv>)。
- [全部最终质量门与逐style相关](<final_quality_by_style.csv>)、[重试全记录](<gate_attempts.csv>)、[最终聚合经验诊断](<final_aggregate_diagnostics.csv.gz>)。
- [20次匹配与索引](<matched_mc.csv.gz>)、[全部新评估化学谱](<evaluation_spectra.npz>)及[对应索引](<evaluation_spectrum_index.csv>)，可重算而不只保存获胜谱。
- [旧配置重播哈希](<legacy_replay_checks.csv>)、[全部块哈希](<generation_blocks.csv>)、[协议](<protocol.json>)、[输入输出/版本manifest](<manifest.json>)。
- [全量新配置1800谱](<final_generated_profiles.npz>)及[索引](<final_generated_index.csv>)：每个新配置×三个目标×200；是描述性部署，未混入留出。未连接Q1预测接口，没有宣称预测感官或可酿造保证。

## 复现

```bash
/usr/bin/python3 合并版/code/q3_compare.py --data-dir /path/to/附件
/usr/bin/python3 合并版/code/q3_compare.py --data-dir /path/to/附件 --verify-only
/usr/bin/python3 -B 合并版/code/test_q3_compare.py
```

默认baseline-root=合并版/baseline/hzf；首跑使用外部2026初赛，具体位置和哈希见manifest。可覆盖--baseline-root，但不写基线。
本次完整九轮状态：True。
