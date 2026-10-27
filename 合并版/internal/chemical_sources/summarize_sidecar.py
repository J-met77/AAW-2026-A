#!/usr/bin/env python3
"""Summarize annotation sidecar only; no access to scientific results required."""
import csv
import json
from pathlib import Path
from project_top3 import ROOT, checked_output


def summarize(sidecar):
    sidecar = Path(sidecar)
    with sidecar.open(encoding='utf-8', newline='') as handle:
        rows = list(csv.DictReader(handle))
    grouped = {}
    for row in rows:
        grouped.setdefault(row['target'], []).append(row)
    if len(rows) != 150 or len(grouped) != 50 or any(len(group) != 3 for group in grouped.values()):
        raise ValueError('Expected all 50 targets and 3 retained molecules each')
    output = []
    for target, group in grouped.items():
        supported = [row for row in group if row['literature_level'] != 'unknown']
        unknown = [row['feature'] for row in group if row['literature_level'] == 'unknown']
        limitations = (' | '.join(row['mapping_reason'] + ' ' + row['claim_boundaries'] for row in supported)
                       if supported else 'All three selected pairs lack explicitly keyed fetched-text descriptor support in this limited ledger. Unknown is retained, not a refutation of the statistical association.')
        output.append({'target': target, 'retained_top3': '; '.join(row['feature'] for row in group),
                       'exact_descriptor_count': sum(row['literature_level'] == 'exact_descriptor' for row in group),
                       'family_only_count': sum(row['literature_level'] == 'family_only' for row in group),
                       'unknown_count': len(unknown),
                       'supported_pairs_and_words': ' | '.join(row['feature'] + ' [' + row['literature_level'] + ']: ' + row['descriptor_terms'] for row in supported) or 'none',
                       'unknown_pairs': '; '.join(unknown) or 'none',
                       'target_specific_limitations': limitations,
                       'common_limitations': 'No current-pair causality, sample provenance, OAV, intensity or A/F modality validation; original scientific unknown status unchanged.'})
    path = checked_output(ROOT / 'target_literature_summary.csv')
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)
    manifest = json.loads(sidecar.with_suffix('.manifest.json').read_text(encoding='utf-8'))
    report = ['# 正式Top3的文献注释旁表（原科学表不改）', '',
              '输入Top3 SHA256: `' + manifest['top3_sha256'] + '`。', '',
              '150行全部保留：exact_descriptor 4、family_only 3、unknown 143。这是有限保守描述核对，不是新显著性、因果或感官验证。', '',
              '逐target三候选及限制见[target_literature_summary.csv](<target_literature_summary.csv>)；全部150对见[top3_literature_sidecar.csv](<top3_literature_sidecar.csv>)。', '',
              '|target|分子|确切文献词|support等级|本target限定|', '|---|---|---|---|---|']
    for row in rows:
        if row['literature_level'] != 'unknown':
            report.append('|%s|%s|%s|%s|%s|' % (row['target'], row['feature'], row['descriptor_terms'], row['literature_level'], row['mapping_reason'] + ' ' + row['claim_boundaries']))
    un = [target for target, group in grouped.items() if all(row['literature_level'] == 'unknown' for row in group)]
    report.extend(['', '其余43个target的三候选全部unknown（不能因字典中出现该分子的其他描述而升级）：', '', ', '.join(un), '',
                   '四条exact涉及isoamyl acetate、ethyl acetate、4VG三个明确命名化合物属性的身份对应，并非当前样本的强度或因果实验证明。A/F模态不被文献词典认证。', '',
                   '原研究：DOI [10.1038/s41467-024-46346-0](<https://doi.org/10.1038/s41467-024-46346-0>)；补充综述：DOI [10.3390/foods14244287](<https://doi.org/10.3390/foods14244287>)。', '',
                   '待lead最终canonical重算后核对输入SHA；一致即可复用，不一致须重新投射新文件，不覆盖此前旁表。'])
    report_path = checked_output(ROOT / 'top3_literature_report.md')
    report_path.write_text('\n'.join(report) + '\n', encoding='utf-8')
    return path, report_path


if __name__ == '__main__':
    for path in summarize(ROOT / 'top3_literature_sidecar.csv'):
        print(path)
