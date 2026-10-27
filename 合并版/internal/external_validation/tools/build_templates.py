#!/usr/bin/env python3
"""Build metadata and HEADER-ONLY templates, never synthetic observations.

Writes only inside this package and refuses to overwrite any differing file.
Do not use the templates directory for real collected data.
"""
import csv
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLES = [
    ('source_requests', '原资料请求和权利接收；不是已经发出的请求', 'request_id item_type owner_role source_reference status received_date file_sha256 restriction_notes'),
    ('original_scores', '授权原品评员逐人原分；不得以processed或构造等级填充', 'record_id beer_original_id panelist_pseudo_id session_id replicate_id attribute_id raw_score raw_scale_min raw_scale_max missing_reason source_row source_file_sha256'),
    ('aggregation_formulas', '逐属性缩放与聚合公式、拟合范围及责任签核', 'formula_id attribute_id scaling_formula aggregation_formula panelist_weight_rule replicate_rule missing_rule rounding_rule scope_fit_role parameter_reference implementation_reference owner_signed_date'),
    ('assays', '逐批化学观测/LOD/LOQ/不确定度；未检出与缺失分开', 'assay_id specimen_id analyte_id result_value unit lod_value loq_value censoring_status measurement_method batch_id lab_id replicate_id qc_status measurement_uncertainty'),
    ('external_samples', '真正新来源样本及排重/储运记录', 'specimen_id beer_lot_id producer_pseudo_id style_declared collection_date production_date storage_condition prior_exposure_check duplicate_check role_label blind_specimen_code receipt_id'),
    ('role_registry', '不可挪用的采集角色及标签访问权限', 'specimen_id role_label allocation_version allocation_sha256 custodian_id model_team_access_before_prediction_lock truth_release_allowed_date'),
    ('prediction_lock', '每个盲码/监督目标预测及失败的完整封存', 'prediction_id specimen_id target_id model_version source_hash protocol_id prediction_value lower upper is_ood prediction_status threshold_version prediction_timestamp lock_sha256'),
    ('source_pairs', '真实干预/sham来源对和合法制样；失败留行', 'pair_id source_specimen_id target_style intervention_recipe_id sham_recipe_id recipe_hash manufacturing_batch_id food_safety_release_id manufacturing_success reason_not_served analysis_population'),
    ('blinded_assignments', '发给服务员的盲态顺序；不包含真实condition', 'allocation_id pair_id panelist_pseudo_id session_id period blind_cup_code sequence_block_id allocation_commitment_sha256'),
    ('unblinding_key', '仅密钥保管人持有；不得与评分/模型团队同步', 'blind_cup_code pair_id condition recipe_hash key_custodian_id release_reason release_timestamp'),
    ('sensory_scores', '新0–6锚定量表的真实逐人评分，缺失不补分', 'rating_id pair_id panelist_pseudo_id session_id period blind_cup_code attribute_id score scale_min scale_max scale_version rating_status reason_missing carryover_flag'),
    ('endpoints_and_margins', '六主终点有意义界值；观察条件效应之前签核', 'attribute_id endpoint_role direction contrast noninferiority_margin min_improvement one_sided_alpha scale_name scale_version justification_reference margin_signoff_id locked_at'),
    ('pilot_variance', '独立盲态pilot方差及其上界；不是功效或效应估计', 'pilot_lock_id attribute_id source_pair_count panelist_count variance_of_pair_mean_difference pair_mean_sd_upper variance_estimator blinded_method independent_pilot variance_lock_sha256'),
    ('sample_size_inputs', '规划器的实际授权输入；缺方差/界值不得估计N', 'attribute_id endpoint_type sigma_upper boundary anticipated_delta one_sided_alpha independent_source_pairs pilot_lock_id margin_signoff_id assumptions_reference'),
    ('external_endpoints', '外部点预测/区间验收阈值和源簇统计规则；不填内部五折胜出数', 'endpoint_id estimand threshold_value threshold_unit decision_rule analysis_program_sha256 cluster_unit locked_at signoff_id'),
    ('deviations', '不看效果的偏差、排除和停止决策日志', 'deviation_id event_date stage pair_id specimen_id panelist_pseudo_id rule_id description blinded_decision exclude_from_primary decision_signoff'),
    ('safety_events', '去标识安全事件；详细病史/PII单独机构保管', 'event_id event_date participant_pseudo_id severity relationship_assessment action_taken unblind_needed report_status'),
    ('consent_status', '资格/同意的匿名证明，不收身份证/联系方式/诊断', 'panelist_pseudo_id eligibility_attested adult_legal_eligibility consent_version consent_date training_session_id withdrawal_requested'),
    ('approval_gates', 'G01至G10审批证据；不是本包已有批准', 'gate_id owner_role required_evidence status signed_at evidence_sha256'),
    ('blinding_checks', '结尾的条件猜测/原因，不作删样标准', 'panelist_pseudo_id session_id pair_id guessed_intervention_cup confidence reason')
]
NUMERIC = set('raw_score raw_scale_min raw_scale_max result_value lod_value loq_value measurement_uncertainty prediction_value lower upper score scale_min scale_max noninferiority_margin min_improvement one_sided_alpha variance_of_pair_mean_difference pair_mean_sd_upper sigma_upper boundary anticipated_delta threshold_value confidence'.split())
INTEGER = set('replicate_id source_row period source_pair_count panelist_count'.split())
BOOLEAN = set('model_team_access_before_prediction_lock is_ood manufacturing_success carryover_flag independent_pilot independent_source_pairs blinded_decision exclude_from_primary unblind_needed eligibility_attested adult_legal_eligibility withdrawal_requested'.split())
ENUMS = {
    'role_label': ['external_holdout', 'sensory_pilot', 'sensory_confirmatory', 'reference_training_only'],
    'condition': ['intervention', 'sham'],
    'endpoint_type': ['noninferiority', 'improvement'],
    'endpoint_role': ['primary_noninferiority', 'primary_improvement', 'exploratory'],
    'direction': ['lower_is_better', 'higher_is_better'],
    'contrast': ['intervention_minus_sham'],
    'censoring_status': ['quantified', 'below_lod', 'detected_below_loq', 'above_range', 'not_measured', 'missing'],
    'prediction_status': ['predicted', 'failed', 'missing_input', 'interval_not_available'],
    'rating_status': ['observed', 'declined', 'withdrawn', 'not_served_safety', 'missing', 'invalid_record'],
    'severity': ['mild', 'moderate', 'serious', 'unknown']
}
DESCRIPTIONS = {
    'raw_score': '原品评员真实原分，非processed值；缺失留空并填missing_reason',
    'score': '新研究逐人观察分；0–6锚在确认前签核，缺失留空，禁止模型/最差界伪观测',
    'raw_scale_min': '当时真实原量表下界；未知留空，不能默认0',
    'raw_scale_max': '当时真实原量表上界；未知留空，不能默认6',
    'scale_min': '本研究批准量表下界，拟0；不是旧分数恢复',
    'scale_max': '本研究批准量表上界，拟6；不是旧分数恢复',
    'attribute_id': '原属性静态ID或六终点ID；语义由所属表/量表版本区分，不按相关性重命名',
    'target_id': '冻结监督目标身份，保持特征/目标顺序字典，不补造未监督A/F',
    'result_value': '测得定量值；删失/未测不以0替代，单位见unit',
    'lod_value': '本analyte/批次/方法检出限，和result_value同unit',
    'loq_value': '本analyte/批次/方法定量限，和result_value同unit',
    'measurement_uncertainty': '机构提供的测量不确定度；须方法说明和同unit',
    'prediction_value': '冻结模型processed尺度点预测，不是原感官分数',
    'lower': 'prediction_lock中为同中心固定校准区间下端；不可用时空',
    'upper': 'prediction_lock中为同中心固定校准区间上端；不可用时空',
    'is_ood': '按冻结proper-X guard判定；不是外部概率保证',
    'noninferiority_margin': 'M_j：缺陷Δ上界须严格小于此有意义界；不得从pilot效应设定',
    'min_improvement': 'δ_min：典型性Δ下界须严格大于此最小改善',
    'boundary': '样本量用界值；NI为M_j，improvement为δ_min；同新研究评分单位',
    'anticipated_delta': '预登记替代真差假设，须独立理由；不读取盲态pilot处理效应',
    'sigma_upper': '独立源对面板均值差SD的pilot保守上界，正数；不是个人评分SD',
    'pair_mean_sd_upper': 'pilot源对均值差SD保守上界及来源，非已达功效',
    'variance_of_pair_mean_difference': '按遮蔽规则计算的源对面板均值差方差，不能用评分员重复数充N',
    'one_sided_alpha': '主终点固定为0.025/6；不是双侧α或p值',
    'independent_source_pairs': '只有主要一生产商一独立源批次且固定面板条件推断才为true；不满足不可用简单规划器',
    'source_pair_count': 'pilot独立来源对数量，不是瓶/杯/评级条数',
    'panelist_count': '固定面板人数，重复测量数量不能当独立来源N',
    'condition': '真实干预/sham钥匙，仅保管人可见至授权揭盲',
    'period': '同会话呈样次序的正整数，按随机平衡序列执行',
    'scope_fit_role': '缩放参数实际拟合人群/样本角色和时间，不得笼统写全数据',
    'scaling_formula': '原分到公布坐标每一步顺序/参数/单位及可逆性',
    'aggregation_formula': '按人/重复/场次的真实聚合公式与先后顺序',
    'panelist_weight_rule': '评分员权重及估计范围，若等权也需权利人证实',
    'replicate_rule': '重复测量合并与分母规则，非自拟贴合旧结果',
    'missing_rule': '缺失/删失编码、分母/删选/插补的实际规则',
    'rounding_rule': '实际舍入精度及在哪一步执行',
    'prior_exposure_check': '独立保管人核查原250/训练/先前反馈交集的结果及依据',
    'duplicate_check': '产品/生产批次/技术重复排重证据，不仅查文件名',
    'confidence': '盲态猜测把握度，使用预注册量表；不作主要端点或删样条件',
    'analysis_population': '随机化/未呈样/完整/敏感性归属；不得隐去制造失败',
    'manufacturing_success': '真实合法固定配方制造成功，不含回退原酒冒充成功',
    'food_safety_release_id': '有资质食品安全释放证明引用，未获准不得呈样',
    'model_team_access_before_prediction_lock': '标签在预测锁前是否对模型团队可见，真则重大盲态偏差',
    'truth_release_allowed_date': '按授权可释放外部真值的日期，不以实际提前访问合理化',
    'missing_reason': '原评分缺失的原编码/解释，未知不造原因',
    'reason_missing': '新评分为何空白；不将最差界写入观察分',
    'reason_not_served': '因安全/制造/撤回等未呈样原因；仍保留流程分母',
    'blinded_method': 'pilot如何遮蔽条件并仅估方差，附锁/访问说明',
    'variance_estimator': '方差/SD上界方法、独立单位、自由度/置信水平及程序引用',
    'independent_pilot': 'pilot来源与确认队列是否不重叠；false不能称独立pilot',
    'assumptions_reference': '预期效应和独立设计假设的签核理由，不是观察结果',
    'status': '该表请求/审批的真实状态；不得用包ready冒充已接收/已批准',
    'unit': '原始测量单位及坐标定义；未知留空而非猜mg/L',
    'decision_rule': '外部验收数值/不确定性/失败规则，须采标签前签核',
    'cluster_unit': '外部推断的生产商/源批次簇，不是杯/评分/目标数',
    'threshold_value': '预登记外部工程验收阈值；未知不默认内部表现',
    'threshold_unit': '阈值量纲/尺度和方向，关联decision_rule',
    'estimand': '预定义对象、人群、对比、尺度、时间与聚合单位',
    'locked_at': '真正签名锁定时间，ISO8601带时区；模板不填当前时间',
    'restriction_notes': '使用许可/保密/再发布限制，不存个人隐私内容'
}


def field_info(name):
    dtype = 'number' if name in NUMERIC else 'integer' if name in INTEGER else 'boolean' if name in BOOLEAN else 'string'
    description = DESCRIPTIONS.get(name)
    if description is None:
        if name.endswith('_sha256') or name in ('source_hash', 'recipe_hash'):
            description = '对应原文件/承诺对象的SHA-256，小写64位十六进制；不是同意或独立性证明'
        elif name.endswith('_id') or name.endswith('_code'):
            description = '本表唯一或关联的去标识键/受控引用；不得含姓名、身份证、联系方式'
        elif name.endswith('_date') or name.endswith('_at') or name.endswith('_timestamp'):
            description = '真实事件日期/时间；时间含时区，未发生留空，不填示例'
        else:
            description = '按该表用途记录的'+name+'；未知/未发生留空，不填写虚构观察'
    return {'name': name, 'type': dtype, 'empty_template_allowed': True,
            'description': description, 'allowed_values': ENUMS.get(name, [])}


def store(path, text):
    path = path.resolve()
    if ROOT not in path.parents:
        raise ValueError('Refuse writes outside package')
    if path.exists():
        if path.read_text(encoding='utf-8') == text:
            return
        raise FileExistsError('Refuse overwrite of differing file: '+str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def csv_text(rows):
    stream = io.StringIO(newline='')
    csv.writer(stream, lineterminator='\n').writerows(rows)
    return stream.getvalue()


def main():
    schema = {'status': 'protocol_ready_data_not_collected', 'observations_collected': 0,
              'templates_are_header_only': True, 'tables': []}
    dictionary = [['table', 'field', 'type', 'empty_template_allowed', 'allowed_values', 'description']]
    index = ['# 空白采集模板索引', '', '**所有CSV只有表头，没有真实或示例观察。** 不在本目录写入个人身份/条件钥匙或真实研究记录；复制到获批受控采集库。',
             '', '原分/新研究分/processed预测为不同尺度；空值不等于0。完整字段见[字典](<../data_dictionary.csv>)与[机器合同](<../template_schema.json>)。', '', '| 文件 | 用途 |', '|---|---|']
    for table, purpose, fields in TABLES:
        columns = [field_info(name) for name in fields.split()]
        filename = table+'.csv'
        store(ROOT/'templates'/filename, csv_text([[c['name'] for c in columns]]))
        schema['tables'].append({'name': table, 'path': 'templates/'+filename,
                                  'purpose': purpose, 'columns': columns})
        for c in columns:
            dictionary.append([table, c['name'], c['type'], 'true', '|'.join(c['allowed_values']), c['description']])
        index.append('| [%s](<%s>) | %s |' % (filename, filename, purpose))
    store(ROOT/'data_dictionary.csv', csv_text(dictionary))
    store(ROOT/'template_schema.json', json.dumps(schema, ensure_ascii=False, indent=2)+'\n')
    store(ROOT/'templates'/'README.md', '\n'.join(index)+'\n')
    print(json.dumps({'status': schema['status'], 'header_only_templates': len(TABLES),
                      'observation_rows': 0, 'dictionary_fields': len(dictionary)-1}, ensure_ascii=False))


if __name__ == '__main__':
    main()
