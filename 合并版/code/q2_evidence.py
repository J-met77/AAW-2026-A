#!/usr/bin/env python3
"""Export and independently validate frozen evidence; no fitting or training.

Python 3.9+, standard library only. Historical bootstrap frequencies are replayed
from saved selection rows, not rerun models. Prior audits do not validate new Q1
anchors or Q3 generators. Run from any directory with --baseline-root if needed.
"""
import argparse
import collections
import csv
import gzip
import hashlib
import json
import math
import shutil
import statistics
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE = BASE / 'baseline/hzf'
REL = Path('赛道A-啤酒/output/research_v2')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    opener = gzip.open if path.name.endswith('.gz') else open
    with opener(path, 'rt', encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def save_csv(path, data, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or list(data[0])
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(data)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def frozen_assets(root):
    manifest = json.loads((root / 'SOURCE_MANIFEST.json').read_text(encoding='utf-8'))
    items = manifest['files']
    require(len({x['path'] for x in items}) == len(items), 'duplicate frozen asset')
    for item in items:
        path = (root / item['path']).resolve()
        require(root.resolve() in path.parents, 'manifest path escapes baseline')
        require(path.is_file() and sha(path) == item['sha256'], 'frozen hash mismatch: ' + item['path'])
        if path.suffix == '.npz':
            require(zipfile.is_zipfile(path), 'invalid/truncated NPZ: ' + item['path'])
            with zipfile.ZipFile(path) as archive:
                require(archive.testzip() is None, 'NPZ CRC failure: ' + item['path'])
                require(bool(archive.namelist()) and all(x.endswith('.npy') for x in archive.namelist()), 'NPZ members invalid')
    return manifest


def validate_top3(top, mapping, all_pairs):
    candidates = {x['feature'] for x in mapping if x['feature_type'] == 'individual_compound'}
    require(len(mapping) == 231 and len(candidates) == 217, 'expected 231 fields / 217 molecules')
    require(len(top) == 150 and len({(x['target'], x['feature']) for x in top}) == 150, 'Top3 rows not unique 150')
    targets = {x['target'] for x in top}
    require(len(targets) == 50, 'expected 50 targets')
    require(len(all_pairs) == 217 * 50, 'full candidate table is incomplete')
    require(len({(x['target'], x['feature']) for x in all_pairs}) == 217 * 50, 'duplicate full evidence pair')
    lookup = {(x['target'], x['feature']): x for x in all_pairs}
    for target in targets:
        require({x['feature'] for x in all_pairs if x['target'] == target} == candidates, 'incomplete candidate pool')
        selected = [x for x in top if x['target'] == target]
        require(sorted(int(x['rank']) for x in selected) == [1, 2, 3], 'bad rank set')
    for item in top:
        require(item['feature'] in candidates and item['feature_type'] == 'individual_compound', 'mixed-pool Top3')
        full = lookup[(item['target'], item['feature'])]
        for key, value in full.items():
            require(item[key] == value, 'Top3/full evidence disagreement: ' + key)
        freq = float(item['consensus_stratified_frequency'])
        require(math.isfinite(freq) and 0 <= freq <= 1, 'invalid frequency')
        require(abs(freq * 200 - round(freq * 200)) < 1e-8, 'frequency not B=200 multiple')
    return candidates, targets


def replay_frequencies(path, top):
    # Preserve every method/scheme in the frozen file; replay main consensus only.
    counts, seen, repeats = collections.Counter(), set(), collections.defaultdict(set)
    total = 0
    with gzip.open(path, 'rt', encoding='utf-8-sig', newline='') as handle:
        for item in csv.DictReader(handle):
            total += 1
            if item['scheme'] != 'style_stratified' or item['method'] != 'consensus':
                continue
            key = (item['bootstrap'], item['target'], item['rank'])
            require(key not in seen, 'duplicate bootstrap target/rank')
            seen.add(key)
            repeats[item['target']].add(int(item['bootstrap']))
            counts[(item['target'], item['feature'])] += 1
    require(len(seen) == 200 * 50 * 3, 'bootstrap consensus rows incomplete')
    require(all(v == set(range(200)) for v in repeats.values()), 'bootstrap replicates incomplete')
    for item in top:
        expected = counts[(item['target'], item['feature'])] / 200
        require(abs(expected - float(item['consensus_stratified_frequency'])) < 1e-12, 'frequency replay mismatch')
    return total


def validate_groups(groups, candidates):
    counts = {}
    for threshold, expected in ((0.6, 159), (0.7, 182), (0.8, 200)):
        sub = [x for x in groups if float(x['abs_rho_threshold']) == threshold]
        require(len(sub) == 217 and {x['feature'] for x in sub} == candidates, 'group membership missing or duplicate')
        sets = collections.defaultdict(list)
        for item in sub:
            sets[item['group']].append(item)
        require(len(sets) == expected, 'unexpected reference group count')
        for group in sets.values():
            require(all(int(x['group_size']) == len(group) for x in group), 'group size mismatch')
        counts[str(threshold)] = {'n_groups': len(sets), 'multimember': sum(len(v) > 1 for v in sets.values())}
    return counts


def stratified_wins(style_rows):
    buckets = collections.defaultdict(lambda: [0, 0])
    for item in style_rows:
        n = int(item['n_A']) + int(item['n_B']) + int(item['n_C'])
        win = float(item['matched_ED']) < float(item['baseline_ED'])
        for kind, key in [('style', item['style']), ('total_n', str(n)), ('n_band', 'n<=6' if n <= 6 else 'n>6')]:
            buckets[(kind, key)][0] += int(win)
            buckets[(kind, key)][1] += 1
    return [dict(stratum=k, value=v, wins=w, cells=n, fraction=w/n)
            for (k, v), (w, n) in sorted(buckets.items())]


def validate_q3(split_rows, style_rows):
    require(len(split_rows) == 90 and len(style_rows) == 1980, 'not ten-config v2 tables')
    require(len({(x['split'], x['config']) for x in split_rows}) == 90, 'duplicate split/config')
    require(len({(x['split'], x['config'], x['style']) for x in style_rows}) == 1980, 'duplicate style cell')
    configs = {x['config'] for x in split_rows}
    require(len(configs) == 10 and configs == {x['config'] for x in style_rows}, 'config mismatch')
    for key in {(x['split'], x['config']) for x in split_rows}:
        sub = [x for x in style_rows if (x['split'], x['config']) == key]
        require(len(sub) == 22, 'missing style cells')
        target = [x for x in sub if x['style'] in ('Tripel', 'Kriek', 'Lambic')]
        require(len(target) == 3, 'missing target style')
        row = next(x for x in split_rows if (x['split'], x['config']) == key)
        for column, field in [('primary_matched_ED', 'matched_ED'), ('primary_matched_baseline', 'baseline_ED')]:
            require(abs(float(row[column]) - statistics.mean(float(x[field]) for x in target)) < 1e-10, 'primary macro mismatch')
    primary = sum(float(x['primary_matched_ED']) < float(x['primary_matched_baseline']) for x in split_rows)
    wins = sum(float(x['matched_ED']) < float(x['baseline_ED']) for x in style_rows)
    require(primary == 0 and wins == 415, 'baseline conclusions changed')
    return {'primary_wins': primary, 'primary_cells': 90, 'style_wins': wins, 'style_cells': 1980,
            'strict_comparison': 'matched_ED < same_split_same_style_baseline_ED',
            'target_style_wins': {s: sum(x['style'] == s and float(x['matched_ED']) < float(x['baseline_ED']) for x in style_rows)
                                  for s in ('Tripel', 'Kriek', 'Lambic')},
            'sd_interpretation': 'descriptive split sensitivity, not independent-population uncertainty',
            'historical_receipts_do_not_validate_new_merged_models': True}


def run(root=DEFAULT_BASELINE, output=BASE / 'results', input_dir=BASE / 'inputs'):
    root, output = Path(root).resolve(), Path(output).resolve()
    require(root != output and root not in output.parents and output not in root.parents, 'outputs overlap frozen baseline')
    manifest = frozen_assets(root)
    q2, q3, q1 = (root / REL / part for part in ('q2', 'q3', 'q1'))
    top, mapping, pairs = rows(q2/'top3_all_50_dimensions.csv'), rows(q2/'feature_mapping.csv'), rows(q2/'all_compound_target_evidence.csv')
    candidates, targets = validate_top3(top, mapping, pairs)
    bootstrap_rows = replay_frequencies(q2/'bootstrap_top3_selections.csv.gz', top)
    group_counts = validate_groups(rows(q2/'reference_group_membership.csv'), candidates)
    ledger = json.loads((q2/'chemical_source_ledger.json').read_text(encoding='utf-8'))
    sources = {x['source_id']: x for x in ledger}
    require(len(sources) == len(ledger), 'duplicate chemical source ID')
    chemical = []
    for item in top:
        ids = [x for x in item['source_ids'].split('|') if x]
        ids = [x.strip() for x in ids]
        require(all(x in sources for x in ids), 'unknown chemical source ID')
        exact = [sources[x] for x in ids if sources[x]['feature'] == item['feature'] and item['target'] in sources[x]['targets']]
        record = {k: item[k] for k in ('target', 'feature', 'rank', 'chemistry_level', 'source_ids', 'source_urls', 'chemical_boundary')}
        record.update(exact_pair_source_found=bool(exact), causal_evidence=False,
                      external_descriptor_source_found=any(x['evidence_type'] == 'external_review_not_this_dataset_validation' for x in exact),
                      source_evidence_types=' | '.join(x['evidence_type'] for x in exact),
                      source_locators=' | '.join(x['locator'] for x in exact),
                      evidence_gap='descriptor/context/assay only, not intervention or unique attribution' if exact else 'no exact source-verified pair in this finite ledger')
        chemical.append(record)
    priors = rows(q2/'chemical_prior_audit_and_counterexamples.csv')
    require(len(priors) == 27, 'missing prior counterexamples')
    for item in priors:
        require(item['chemical_prior_id'] in sources, 'prior missing source')
    frequencies = [float(x['consensus_stratified_frequency']) for x in top]
    summary = {'status': 'validated_frozen_evidence_export_no_training', 'n_candidates': len(candidates), 'n_targets': len(targets),
               'top3_rows': len(top), 'bootstrap_saved_rows_replayed': bootstrap_rows,
               'mean_frequency': statistics.mean(frequencies), 'median_frequency': statistics.median(frequencies),
               'frequency_ge_0_5': sum(x >= .5 for x in frequencies), 'groups': group_counts,
               'chemical_prior_rows': len(priors), 'chemical_priors_not_top3': sum(x['selected_primary_top3'] == 'False' for x in priors),
               'top3_without_exact_pair_source': sum(not x['exact_pair_source_found'] for x in chemical),
               'top3_external_descriptor_sources': sum(x['external_descriptor_source_found'] for x in chemical),
               'top3_proxy_or_unverified': sum(x['chemistry_level'] == 'proxy_or_unverified' for x in top),
               'top3_family_origin_only': sum(x['chemistry_level'] == 'origin_family_only_not_single_molecule_evidence' for x in top),
               'all_sign_reversals': sum(x['marginal_adjusted_sign_flip'] == 'True' for x in pairs),
               'top3_sign_reversals': sum(x['marginal_adjusted_sign_flip'] == 'True' for x in top),
               'main_pool': '217 individual compounds only; no quota or rank fusion with 231 mixed nodes',
               'group_boundary': 'full-X descriptive complete-link sets; any-member frequency has group-size advantage; not causal intervals',
               'historical_receipts_do_not_validate_new_merged_models': True}
    require(abs(summary['mean_frequency'] - .3298666666666667) < 1e-12, 'mean frequency mismatch')
    require(summary['chemical_priors_not_top3'] == 18 and summary['top3_without_exact_pair_source'] == 141, 'chemical evidence gap mismatch')
    require(summary['top3_proxy_or_unverified'] == 124 and summary['top3_family_origin_only'] == 17, 'source evidence levels changed')
    out = output/'q2'
    out.mkdir(parents=True, exist_ok=True)
    exports = {'top3_all_50_dimensions.csv': 'top3.csv', 'reference_group_membership.csv': 'groups.csv',
               'all_compound_target_evidence.csv': 'all_compound_target_evidence.csv',
               'all_group_target_evidence.csv': 'all_group_target_evidence.csv',
               'top3_candidate_groups_all_50.csv': 'top3_candidate_groups.csv',
               'chemical_prior_audit_and_counterexamples.csv': 'chemical_priors_and_counterexamples.csv',
               'chemical_source_ledger.json': 'chemical_source_ledger.json',
               'feature_mapping.csv': 'feature_mapping.csv',
               'unverified_primary_top3_counterexamples.csv': 'unverified_primary_top3.csv',
               'group_matching_uncertainty.csv': 'group_matching_uncertainty.csv',
               'all_marginal_adjusted_sign_reversals.csv': 'all_sign_reversals.csv',
               'wide_candidate_sensitivity.csv': 'mixed_pool_sensitivity.csv',
               'bootstrap_top3_selections.csv.gz': 'bootstrap_top3_selections.csv.gz'}
    for src, dst in exports.items():
        shutil.copyfile(str(q2/src), str(out/dst))
    save_csv(out/'chemical_evidence.csv', chemical)
    save_json(out/'summary.json', summary)
    (out/'report.md').write_text(
        '# Q2：冻结单分子证据导出（未训练）\n\n'
        '正式范围为217个单分子、50目标全部150条Top3，不与混合231池配额或合榜。完整链接替代组只作辅助视图。\n\n'
        '从保存的200次主分层bootstrap选择行重数：均频%.6f，中位%.6f，仅%d/150达到0.5；频率不是因果概率。\n\n'
        '27条先验中18条未入Top3；150主配对中124条为代理/未核实，17条仅有来源家族语义，9条有精确配对来源（其中7条为外部描述综述，2条为同研究背景/检测身份），无精确配对来源共141条。家族来源不能冒充精确分子致味证据。所有反例、负置换、全部10850配对及全部阈值分组保留。\n\n'
        '0.70完整链接为182组（26多成员）；0.60/0.80为159/200组。全X分组不是折内分组学习的无偏泛化证据；任一成员入选率受组大小影响，不能取代单体频率或因果作用。\n\n'
        '来源链接、定位和边界见chemical_evidence.csv及chemical_source_ledger.json；原分不可识别，历史1112审计/104复现不能验证新的合并Q1/Q3计算。\n'
        % (summary['mean_frequency'], summary['median_frequency'], summary['frequency_ge_0_5']), encoding='utf-8')
    checks = output/'baseline_checks'
    checks.mkdir(parents=True, exist_ok=True)
    split_rows, style_rows = rows(q3/'evaluation_splits.csv'), rows(q3/'evaluation_by_style.csv')
    baseline_summary = validate_q3(split_rows, style_rows)
    for name in ('evaluation_splits.csv', 'evaluation_by_style.csv'):
        shutil.copyfile(str(q3/name), str(checks/name))
    save_csv(checks/'wins_by_stratum.csv', stratified_wins(style_rows))
    config_stats = []
    for config in dict.fromkeys(x['config'] for x in split_rows):
        values = [float(x['primary_matched_ED']) for x in split_rows if x['config'] == config]
        config_stats.append(dict(config=config, mean_primary_matched_ED=statistics.mean(values), split_sd=statistics.stdev(values)))
    save_csv(checks/'configuration_summary.csv', config_stats)
    coverage_rows = rows(q1/'interval_per_target.csv')
    coverage = statistics.mean(float(x['coverage']) for x in coverage_rows)
    require(len(coverage_rows) == 50 and abs(coverage - .89104) < 1e-12, 'coverage mismatch')
    defects = rows(q3/'defect_units_thresholds.csv')
    require(len(defects) == 9 and len({x['field'] for x in defects}) == 9, 'nine chemical endpoints required')
    full_selected = [x for x in rows(q3/'migration_selected.csv') if int(x['split']) == -1]
    require(len(full_selected) == 11 and len({x['source_beer'] for x in full_selected}) == 11, 'full-fit source count')
    selected_ids = {x['candidate_id'] for x in full_selected}
    certificates = [x for x in rows(q3/'migration_defects.csv.gz') if x['candidate_id'] in selected_ids]
    observed = [x for x in certificates if x['source_observed'] == 'True']
    unknown = [x for x in certificates if x['source_observed'] != 'True']
    require(len(certificates) == 99 and len(observed) == 97 and len(unknown) == 2, 'certificate counts changed')
    require(all(x['concentration_nonincrease'] == 'True' and float(x['output']) <= float(x['source']) + 1e-9 for x in observed), 'observed endpoint increased')
    require({(x['source_beer'], x['feature']) for x in unknown} == {('119', 'X2.3.butanedione'), ('28', 'X2.3.butanedione')}, 'unknown endpoints changed')
    threshold_counts = {}
    for convention in ('mean', 'median'):
        comparable = [x for x in observed if x['threshold_' + convention]]
        threshold_counts[convention] = {'comparable_pairs': len(comparable),
            'source_above': sum(float(x['source']) > float(x['threshold_' + convention]) for x in comparable),
            'output_above': sum(float(x['output']) > float(x['threshold_' + convention]) for x in comparable)}
    require(threshold_counts['mean'] == {'comparable_pairs': 75, 'source_above': 15, 'output_above': 15}, 'mean threshold mismatch')
    require(threshold_counts['median'] == {'comparable_pairs': 75, 'source_above': 17, 'output_above': 17}, 'median threshold mismatch')
    save_csv(checks/'selected_defect_certificates.csv', certificates)
    redlines = {'marginal_coverage': coverage, 'nominal_coverage': .9, 'coverage_meets_nominal': False,
                'below_nominal_targets': sum(float(x['coverage']) < .9 for x in coverage_rows),
                'protected_chemical_endpoints': 9, 'full_fit_sources': 11, 'source_endpoint_pairs': 99,
                'observed_pairs': len(observed), 'unknown_original_diacetyl_pairs': len(unknown), 'threshold_counts': threshold_counts,
                'required_wording': ['实测边际覆盖89.104%，接近但低于名义90%；不称平均达标', '11源×9项化学物质=99配对，不写9轮',
                                     '目标中心更近不等于真实风格转换；不增不等于安全或缺陷消除'],
                'scope': 'frozen baseline claims only, not fresh merged model coverage or feasibility'}
    save_json(checks/'claim_redlines.json', redlines)
    save_json(checks/'summary.json', baseline_summary)
    hashes = {'frozen_manifest_sha256': sha(root/'SOURCE_MANIFEST.json'), 'frozen_file_count': len(manifest['files']),
              'frozen_assets': manifest['files'], 'export_script_sha256': sha(Path(__file__)),
              'export_test_sha256': sha(Path(__file__).with_name('test_q2_evidence.py')),
              'snapshot_export_mode': manifest.get('export_mode', 'unspecified'),
              'npz_crc_verified_count': sum(x['path'].endswith('.npz') for x in manifest['files']),
              'official_inputs': [], 'scope': 'byte integrity and saved evidence recomputation; no retraining'}
    input_manifest = BASE/'internal/official_input_hashes.json'
    if input_manifest.is_file():
        for item in json.loads(input_manifest.read_text(encoding='utf-8'))['files']:
            path = Path(input_dir)/item['name']
            require(path.is_file() and sha(path) == item['sha256'], 'official input hash mismatch: ' + item['name'])
            hashes['official_inputs'].append(item)
    require(len(hashes['official_inputs']) == 8, 'all eight official input hashes required')
    frozen_assets(root)  # Detect accidental mutation during export.
    hashes['exports'] = [{'path': str(p.relative_to(output)), 'sha256': sha(p)}
                         for folder in (out, checks) for p in sorted(folder.iterdir()) if p.is_file() and p.name != 'hashes.json']
    save_json(checks/'hashes.json', hashes)
    (checks/'report.md').write_text(
        '# 冻结基线完整补件与机器核对\n\n'
        '十配置90行主表及1980行逐风格表已完整导出；不使用旧包54/1188行非匹配表。\n\n'
        '三目标主指标配置×split胜出0/90；逐风格胜出415/1980（20.96%）。三目标270单元仅Kriek7项胜出，Tripel与Lambic为0。\n\n'
        '风格原始总n≤6：247/450（54.89%）胜出；n>6：168/1530（10.98%）。n4–6贡献206/415（49.64%），不称全部或多数胜出集中n4–6。细分计数见wins_by_stratum.csv。\n\n'
        '仅核对冻结输入/代码哈希和既有计算资产，未新增训练。历史1112审计和104复现不审计新合并模型。覆盖89.104%低于90%；99配对来自11源×9项化学物质而非9轮。\n', encoding='utf-8')
    # Include report in final export fingerprint (the file above may have existed on rerun).
    hashes['exports'] = [{'path': str(p.relative_to(output)), 'sha256': sha(p)}
                         for folder in (out, checks) for p in sorted(folder.iterdir()) if p.is_file() and p.name != 'hashes.json']
    save_json(checks/'hashes.json', hashes)
    return {'q2': summary, 'baseline_checks': baseline_summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-root', type=Path, default=DEFAULT_BASELINE)
    parser.add_argument('--output', type=Path, default=BASE/'results')
    parser.add_argument('--input-dir', type=Path, default=BASE/'inputs')
    args = parser.parse_args()
    print(json.dumps(run(args.baseline_root, args.output, args.input_dir), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
