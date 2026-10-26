# 合并版证据导出与只读审查

## 实现范围

新增[导出器](<../code/q2_evidence.py>)与[测试](<../code/test_q2_evidence.py>)，不训练模型、不改冻结基线、不改原稿。不把历史1112审计或104复现收据当作新Q1/Q3模型验收。

从联合研究工作树根目录运行：

```bash
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 合并版/code/q2_evidence.py
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 合并版/code/test_q2_evidence.py
```

导出器可显式指定 `--baseline-root`、`--output`、`--input-dir`。默认读冻结baseline/hzf树和本地inputs；校验335份冻结资产、8份官方输入的SHA256，并对全部NPZ检查ZIP结构/成员/CRC，输出自身及测试源码哈希和每项结果哈希。路径不能覆盖或包含冻结根目录。所有检查失败直接报错，不减少检查范围。

冻结来源已由lead切为 `immutable_git_objects`，避免其他会话重算污染活工作区。当前镜像迁移NPZ已独立以 `np.load(..., allow_pickle=False)` 全数组读取：14,625,649字节，unprojected/conditioned/repaired各2816×231，columns为231。此前活工作区截断NPZ不再被当作稳定artifact；新SOURCE_MANIFEST哈希已随导出刷新。

## Q2保留了什么

- [正式Top3](<../results/q2/top3.csv>)保留原始字段和排序，217单分子、50目标全部150行，不按化学直觉改榜，不给231混合池强加配额。
- 逐目标全217候选共10850配对、全部阈值分组及27050组×目标配对，主0.70的182组与0.60/0.80的159/200组全部保留。组是完整链接的描述性替代视图，不等同图连通分量或生化通路。
- 对压缩文件内180000条已存bootstrap选择行进行读取，重数主分层consensus的30000条选择，核对150个主配对频率，不重新训练。均频0.3298666667、中位0.255、28/150≥0.5。
- 全部27条化学先验和落选反例、124条proxy/unverified、2723方向反转及主Top3中5条反转完整保留。

### 旧稿一处化学证据语义需要纠正

[化学证据新表](<../results/q2/chemical_evidence.csv>)逐行核对台账source_id、feature和target。

- 124/150 = `proxy_or_unverified`，并非严格“无精确配对来源”的总数。
- 另17/150仅有来源家族语义，不能当成单分子直接致味依据。
- 只有9/150有精确配对来源：7项外部描述综述、2项同研究背景/检测身份；这9项也不是因果或独立验证。
- 严格没有精确配对来源的是 **141/150**。因此旧稿“124项缺少精确化学配对”应改为“124项代理/未核实，17项仅家族语义，9项有描述/背景依据”。

## 基线完整补件与文字红线

- [十配置90行表](<../results/baseline_checks/evaluation_splits.csv>)、[1980行逐风格表](<../results/baseline_checks/evaluation_by_style.csv>)完整复制，机器重算三目标macro与保存结果一致。不是旧提交包54/1188行的六配置非匹配表。
- 配置×split三目标主指标胜出0/90；逐风格次要诊断415/1980胜出；Tripel/Kriek/Lambic仅0/7/0（每个90单元）。不能将主指标十配置失败写成1980单元全部失败。
- [分层表](<../results/baseline_checks/wins_by_stratum.csv>)：总风格样本n≤6为247/450（54.89%）胜出，n>6为168/1530（10.98%）。n4–6贡献206/415=49.64%，不是全部或多数；可写小样本风格胜出比例较高。
- [红线机器表](<../results/baseline_checks/claim_redlines.json>)由50目标覆盖表重算89.104%，29/50低于90%；禁止“平均覆盖达标”。这是旧连续响应的边际覆盖，不是新代理等级覆盖。
- 从逐候选压缩缺陷表筛选全量11源代表，导出[99条证书](<../results/baseline_checks/selected_defect_certificates.csv>)：11源×9项化学物质（不是9轮），97观测不增、2原始双乙酰未知；mean/median阈值下75可比配对仍15→15、17→17。

## 合并思想边界

统一的是证据接口，不是将两套方法名或榜单拼接。Q1预测可验证的处理后响应，下游构造等级明确假设；Q2回答候选与可替代性，不把来源或频率升级为机制；Q3在冻结ABC内比较条件生成，并保留未知和阴性对照误收。

红队旧代码不应直接移植的实现：未规范的统计锚MLE、双argsort处理并列秩、未经单位方差规范化的latent covariance→标准正态CDF、把全250线性汇总回归称物理恒等式、未归一化且不等样本量的MMD。上述风险已发lead，由对应实现者处理；本导出器未运行这些代码。
