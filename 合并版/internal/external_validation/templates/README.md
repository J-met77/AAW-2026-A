# 空白采集模板索引

**所有CSV只有表头，没有真实或示例观察。** 不在本目录写入个人身份/条件钥匙或真实研究记录；复制到获批受控采集库。

原分/新研究分/processed预测为不同尺度；空值不等于0。完整字段见[字典](<../data_dictionary.csv>)与[机器合同](<../template_schema.json>)。

| 文件 | 用途 |
|---|---|
| [source_requests.csv](<source_requests.csv>) | 原资料请求和权利接收；不是已经发出的请求 |
| [original_scores.csv](<original_scores.csv>) | 授权原品评员逐人原分；不得以processed或构造等级填充 |
| [aggregation_formulas.csv](<aggregation_formulas.csv>) | 逐属性缩放与聚合公式、拟合范围及责任签核 |
| [assays.csv](<assays.csv>) | 逐批化学观测/LOD/LOQ/不确定度；未检出与缺失分开 |
| [external_samples.csv](<external_samples.csv>) | 真正新来源样本及排重/储运记录 |
| [role_registry.csv](<role_registry.csv>) | 不可挪用的采集角色及标签访问权限 |
| [prediction_lock.csv](<prediction_lock.csv>) | 每个盲码/监督目标预测及失败的完整封存 |
| [source_pairs.csv](<source_pairs.csv>) | 真实干预/sham来源对和合法制样；失败留行 |
| [blinded_assignments.csv](<blinded_assignments.csv>) | 发给服务员的盲态顺序；不包含真实condition |
| [unblinding_key.csv](<unblinding_key.csv>) | 仅密钥保管人持有；不得与评分/模型团队同步 |
| [sensory_scores.csv](<sensory_scores.csv>) | 新0–6锚定量表的真实逐人评分，缺失不补分 |
| [endpoints_and_margins.csv](<endpoints_and_margins.csv>) | 六主终点有意义界值；观察条件效应之前签核 |
| [pilot_variance.csv](<pilot_variance.csv>) | 独立盲态pilot方差及其上界；不是功效或效应估计 |
| [sample_size_inputs.csv](<sample_size_inputs.csv>) | 规划器的实际授权输入；缺方差/界值不得估计N |
| [external_endpoints.csv](<external_endpoints.csv>) | 外部点预测/区间验收阈值和源簇统计规则；不填内部五折胜出数 |
| [deviations.csv](<deviations.csv>) | 不看效果的偏差、排除和停止决策日志 |
| [safety_events.csv](<safety_events.csv>) | 去标识安全事件；详细病史/PII单独机构保管 |
| [consent_status.csv](<consent_status.csv>) | 资格/同意的匿名证明，不收身份证/联系方式/诊断 |
| [approval_gates.csv](<approval_gates.csv>) | G01至G10审批证据；不是本包已有批准 |
| [blinding_checks.csv](<blinding_checks.csv>) | 结尾的条件猜测/原因，不作删样标准 |
