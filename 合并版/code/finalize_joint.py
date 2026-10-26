#!/usr/bin/env python3
"""Clean-room complete v3 release; NEVER uploads, signs, or changes old releases.

Default performs a fresh full raw-input run, full --verify-only numerical replay,
scientific comparison, cards, figures and both paper builds. --prepare-only only
stages inputs/sources and records its incomplete status; it is not a release.
All staging (including the eight temporary raw attachments) stays outside repo.
--resume-stage accepts an explicit absolute prior private support stage, verifies
its completed scientific run and provenance, and resumes only post-training work.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from audit_complete_replay import compare, load_json, save_json, sha256, validate_run

ROOT = Path(__file__).resolve().parents[1]
TITLE = '化学谱驱动的啤酒感官稳健推断与拒判约束风味生成'
HELPERS = ('build_paper.py', 'make_complete_figures.py', 'finalize_joint.py',
           'audit_complete_replay.py', 'test_complete_release.py',
           'audit_ks_statistic.py', 'test_ks_statistic.py', 'test_complete_figures.py')
CARD_ROWS = [
    (7,'A_malt_all','F_malt_all'), (10,'A_malt_grain','F_malt_grain'),
    (12,'A_malt_bread','F_malt_bread'), (14,'A_malt_cara','F_malt_cara'),
    (16,'A_malt_burn','F_malt_burn'), (20,'A_hops_all','F_hops_all'),
    (23,'A_hops_citrus','F_hops_citrus'), (25,'A_hops_tropical','F_hops_tropical'),
    (27,'A_hops_noble','F_hops_noble'), (29,'A_hops_woody','F_hops_woody'),
    (33,'A_esters_all','F_esters_all'), (36,'A_esters_ethac','F_esters_ethac'),
    (38,'A_esters_isoaa','F_esters_isoaa'), (40,'A_esters_flower','F_esters_flower'),
    (42,'A_esters_fruity','F_esters_fruity'), (45,'A_acetaldehyde','F_acetaldehyde'),
    (50,'body','alcohol'), (54,'bitternes','sweetness'), (58,'co2','acidity'),
    (62,'aftertaste',None), (68,'dms','t2n'), (72,'metallic','diacetyl'),
    (76,'X4vg','stale_hops'), (82,'orange','lactic'), (86,'coriander','acetic'),
    (90,'clove','barnyard'), (94,'overall',None)]
SUB_ROWS = {10,12,14,16,23,25,27,29,36,38,40,42}
REQUIRED_SECTIONS = ('abstract','problem','analysis','assumptions','q1','q2','q3',
                     'validation','discussion','references')
FORBIDDEN_PARTS = {'.git','__pycache__','.DS_Store','inputs','baseline','logs','交付','交付_v3',
                   '论文辩论评委','paper_v2_source'}


def inside(root, relative):
    """Resolve before any write; reject traversal, absolute paths and symlinks."""
    root, raw = Path(root).resolve(), Path(relative)
    if raw.is_absolute() or '..' in raw.parts:
        raise ValueError('Unsafe relative path: ' + str(relative))
    result = (root / raw).resolve()
    if result == root or root not in result.parents:
        raise ValueError('Path escapes root: ' + str(relative))
    candidate = root / raw
    if any(p.is_symlink() for p in [candidate] + list(candidate.parents) if p != root and root in p.parents):
        raise ValueError('Symlink not allowed: ' + str(relative))
    return result


def copy_once(source, destination):
    source, destination = Path(source), Path(destination)
    if source.is_symlink() or not source.is_file():
        raise ValueError('Source must be a regular non-symlink file: ' + str(source))
    if destination.exists():
        raise FileExistsError('Refusing to overwrite staged file: ' + str(destination))
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def check_placeholders(paper):
    paper = Path(paper).resolve()
    for name in REQUIRED_SECTIONS:
        if not (paper / 'sections' / (name + '.tex')).is_file():
            raise ValueError('Missing required chapter: ' + name)
    paths = [paper / 'main.tex'] + sorted((paper / 'sections').rglob('*.tex'))
    for path in paths:
        if re.search(r'RESULT_PENDING|TODO', path.read_text(encoding='utf-8'), flags=re.IGNORECASE):
            raise ValueError('Unfinished paper placeholder: ' + str(path))
    return paths


def check_delivery_dir(directory, root=ROOT):
    root, directory = Path(root).resolve(), Path(directory).expanduser().absolute()
    if directory.is_symlink():
        raise ValueError('Delivery may not be a symlink')
    directory = directory.resolve()
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise FileExistsError('Final delivery directory must be absent or empty: ' + str(directory))
    for relative in ('inputs','baseline','code','internal','results','paper','paper_v3','交付'):
        protected = (root / relative).resolve()
        if directory == protected or protected in directory.parents or directory in protected.parents:
            raise ValueError('Delivery overlaps protected source/results or old delivery')
    return directory


def validate_origin(root=ROOT):
    root = Path(root).resolve()
    # These imports only inspect frozen contracts; they do not fit or read legacy
    # scientific results. Keep additional release helpers outside frozen globs.
    from unified_common import source_hashes, input_hashes
    origin = root / 'results/unified_v3'
    manifest = validate_run(origin)
    if manifest['source_sha256'] != source_hashes():
        raise ValueError('Canonical run scientific-source fingerprint no longer matches')
    if manifest['input_sha256'] != input_hashes(root / 'inputs'):
        raise ValueError('Canonical run input fingerprint no longer matches')
    check_placeholders(root / 'paper_v3')
    return origin, manifest


def create_stage(root, manifest):
    root = Path(root).resolve()
    parent = Path(tempfile.mkdtemp(prefix='mathorcup-complete-v3-')).resolve()
    if parent == root or root in parent.parents:
        raise ValueError('Temporary support stage must be outside repository')
    os.chmod(parent, 0o700)
    stage, logs = parent / 'support', parent / 'logs'
    stage.mkdir(mode=0o700); logs.mkdir(mode=0o700)
    copied = set()
    def add(relative):
        relative = Path(relative).as_posix()
        if relative not in copied:
            copy_once(inside(root, relative), inside(stage, relative))
            copied.add(relative)
    for relative, digest in sorted(manifest['source_sha256'].items()):
        if not (relative.startswith('code/') or relative == 'internal/official_input_hashes.json'):
            raise ValueError('Unexpected scientific source outside frozen whitelist: ' + relative)
        source = inside(root, relative)
        if sha256(source) != digest:
            raise ValueError('Frozen source changed while staging: ' + relative)
        add(relative)
    add('internal/official_input_hashes.json')
    for name in HELPERS:
        if name.startswith(('unified_', 'test_unified_')):
            raise ValueError('Release helper must not extend frozen hash globs')
        add('code/' + name)
    for subdir in ('internal/external_validation', 'internal/chemical_sources'):
        folder = root / subdir
        if not folder.exists():
            continue
        for source in sorted(folder.rglob('*')):
            if '__pycache__' in source.parts or source.suffix in ('.pyc', '.pyo'):
                continue
            if source.is_file() and source.suffix in ('.py','.json','.csv','.md','.txt'):
                add(source.relative_to(root).as_posix())
    for source in check_placeholders(root / 'paper_v3'):
        relative = source.relative_to(root / 'paper_v3')
        copy_once(source, inside(stage, Path('paper') / relative))
    # Only official bytes, not any old results, enter this temporary input folder.
    rows = load_json(root / 'internal/official_input_hashes.json')['files']
    if len(rows) != 8 or len({r['name'] for r in rows}) != 8:
        raise ValueError('Expected exactly eight official attachments')
    for row in rows:
        source = inside(root / 'inputs', row['name'])
        if sha256(source) != row['sha256'] or manifest['input_sha256'].get(row['name']) != row['sha256']:
            raise ValueError('Official attachment hash differs: ' + row['name'])
        copy_once(source, inside(stage / 'inputs', row['name']))
    for relative, digest in manifest['source_sha256'].items():
        if sha256(inside(stage, relative)) != digest:
            raise ValueError('Copy changed a frozen source')
    # No extra retrain/unified file may alter the stage fingerprint.
    frozen_globs = ('retrain_*.py','test_retrain_*.py','unified_*.py','test_unified_*.py')
    discovered = {p.relative_to(stage).as_posix() for pattern in frozen_globs for p in (stage / 'code').glob(pattern)}
    if not discovered.issubset(set(manifest['source_sha256'])):
        raise ValueError('Staging extended scientific fingerprint globs')
    save_json(parent / 'staging_receipt.json', {
        'status': 'staged_not_replayed', 'clean_stage': str(stage), 'logs': str(logs),
        'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'origin_manifest_sha256': sha256(root / 'results/unified_v3/run_manifest.json'),
        'source_sha256': manifest['source_sha256'], 'raw_inputs_temporary_only': True,
        'copied_active_support_files': sorted(copied), 'external_validation': False})
    return stage, logs


def validate_resume_stage(raw_stage, root, origin, canonical):
    """Read-only validation before refreshing ANY helper or executing commands."""
    raw_stage = Path(raw_stage).expanduser()
    if not raw_stage.is_absolute():
        raise ValueError('--resume-stage requires an explicit absolute support path')
    root, origin = Path(root).resolve(), Path(origin).resolve()
    stage = raw_stage.resolve()
    if (not stage.is_dir() or raw_stage.is_symlink() or stage.name != 'support' or
            not stage.parent.name.startswith('mathorcup-complete-v3-') or
            stage == root or root in stage.parents or stage in root.parents):
        raise ValueError('Not an existing private external complete-release support stage')
    if stage.stat().st_mode & 0o077 or stage.parent.stat().st_mode & 0o077:
        raise ValueError('Resume stage and parent must retain private 0700 permissions')
    logs = stage.parent / 'logs'
    if not logs.is_dir() or logs.is_symlink():
        raise ValueError('Original private logs directory is missing/unsafe')
    receipt = load_json(stage.parent / 'staging_receipt.json')
    if (Path(receipt.get('clean_stage','')).resolve() != stage or
            Path(receipt.get('logs','')).resolve() != logs or
            receipt.get('origin_manifest_sha256') != sha256(origin / 'run_manifest.json') or
            receipt.get('source_sha256') != canonical['source_sha256'] or
            receipt.get('raw_inputs_temporary_only') is not True or
            receipt.get('external_validation') is not False):
        raise ValueError('Private staging receipt does not bind this stage and canonical run')
    scientific = stage / 'results/unified_v3'
    saved = validate_run(scientific)
    for key in ('source_sha256','input_sha256','protocol_id','modules'):
        if saved.get(key) != canonical.get(key):
            raise ValueError('Resume stage differs from canonical ' + key)
    for relative,digest in canonical['source_sha256'].items():
        if sha256(inside(stage,relative)) != digest:
            raise ValueError('Sealed scientific source changed in resume stage: ' + relative)
    patterns = ('retrain_*.py','test_retrain_*.py','unified_*.py','test_unified_*.py')
    discovered = {p.relative_to(stage).as_posix() for pattern in patterns for p in (stage/'code').glob(pattern)}
    if not discovered.issubset(set(canonical['source_sha256'])):
        raise ValueError('Resume stage added files to frozen scientific source globs')
    rows = load_json(stage/'internal/official_input_hashes.json')['files']
    if len(rows) != 8 or {r['name']:r['sha256'] for r in rows} != canonical['input_sha256']:
        raise ValueError('Resume official input dictionary differs')
    for row in rows:
        if sha256(inside(stage/'inputs',row['name'])) != row['sha256']:
            raise ValueError('Resume official input bytes differ: ' + row['name'])
    prior = load_json(stage.parent/'complete_replay_audit.private.json')
    if (prior.get('status') != 'pass' or prior.get('differences') != [] or
            Path(prior.get('first_root','')).resolve() != origin or
            Path(prior.get('second_root','')).resolve() != scientific or
            prior.get('first_manifest_sha256') != sha256(origin/'run_manifest.json') or
            prior.get('second_manifest_sha256') != sha256(scientific/'run_manifest.json') or
            prior.get('source_sha256') != canonical['source_sha256'] or
            prior.get('input_sha256') != canonical['input_sha256']):
        raise ValueError('Previous complete scientific comparison receipt is missing/invalid')
    check_placeholders(stage/'paper')
    return stage,logs


def sync_resume_helpers(root, stage, scientific_sources):
    """Refresh only an explicitly enumerated non-scientific helper set."""
    root,stage = Path(root).resolve(),Path(stage).resolve()
    pending = []
    for name in HELPERS:
        relative = 'code/' + name
        if relative in scientific_sources or name.startswith(('unified_','test_unified_','retrain_','test_retrain_')):
            raise ValueError('Cannot refresh a sealed scientific source as a release helper: ' + relative)
        source,destination = inside(root,relative),inside(stage,relative)
        if not source.is_file() or source.is_symlink() or (destination.exists() and not destination.is_file()):
            raise ValueError('Unsafe/missing resume helper: ' + relative)
        pending.append((relative,source,destination))
    changes=[]
    # Preflight the whole list first: no partial source refresh on scope failure.
    for relative,source,destination in pending:
        before=sha256(destination) if destination.exists() else None
        after=sha256(source)
        if before != after:
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,destination)
        changes.append({'path':relative,'previous_sha256':before,'sha256':after})
    return changes


def ensure_delivery_cards(stage):
    """Reuse complete byte-bound cards; never overwrite a partial/changed set."""
    stage=Path(stage).resolve(); output=stage/'results/delivery'
    if not output.exists():
        return build_cards(stage)
    if not output.is_dir() or output.is_symlink():
        raise ValueError('Unsafe existing delivery-card directory')
    receipt=load_json(output/'card_receipt.json')
    expected={'Beer1-12_模型构造等级_官方模板.xlsx','all250_模型构造_processed区间_原始评分NA.xlsx'}
    rows=receipt.get('files',[])
    if (receipt.get('status') != 'pass' or receipt.get('construction') != 'ecdf_midrank' or
            len(rows) != 2 or {row.get('path') for row in rows} != expected or
            receipt.get('template_sha256_unchanged') != sha256(stage/'inputs/3.xlsx')):
        raise ValueError('Existing cards are not a complete valid byte-bound delivery')
    if receipt.get('training_manifest_sha256') not in (None,sha256(stage/'results/unified_v3/run_manifest.json')):
        raise ValueError('Existing cards bind a different scientific run')
    if {p.name for p in output.iterdir()} != expected | {'card_receipt.json'}:
        raise ValueError('Unregistered files in existing card directory')
    for row in rows:
        if sha256(inside(output,row['path'])) != row['sha256']:
            raise ValueError('Existing card bytes differ from receipt: ' + row['path'])
    return output


def run(command, stage, logs, name):
    logpath = Path(logs) / (name + '.log')
    suffix=0
    while logpath.exists():
        suffix+=1
        logpath=Path(logs)/('%s.resume%d.log'%(name,suffix))
    with logpath.open('x', encoding='utf-8') as handle:
        handle.write('COMMAND ' + json.dumps([str(x) for x in command], ensure_ascii=False) + '\n')
        handle.flush()
        completed = subprocess.run([str(x) for x in command], cwd=str(stage), stdout=handle,
                                   stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    if completed.returncode:
        raise RuntimeError('%s failed (exit %d); retained log: %s' % (name, completed.returncode, logpath))


def cell_grade(value):
    """Zero is real; missing OOD grades stay blank, never int(NaN)."""
    if value is None:
        return None
    number = float(value)
    if math.isnan(number):
        return None
    if not math.isfinite(number) or number != math.floor(number) or not 0 <= number <= 6:
        raise ValueError('Delivery grade must be NA or an integer from 0 to 6')
    return int(number)


def grade_frame(path, n_beers=250, n_targets=50):
    import pandas as pd
    frame = pd.read_csv(path, float_precision='round_trip')
    required = {'beer','target','construction','delivery_grade','delivery_status','accepted',
                'center','lower','upper','center_grade','lower_grade','upper_grade','fold'}
    if not required.issubset(frame.columns):
        raise ValueError('Incomplete constructed-grade table')
    frame = frame.loc[frame.construction == 'ecdf_midrank'].copy()
    if frame.duplicated(['beer','target']).any() or len(frame) != n_beers * n_targets:
        raise ValueError('Expected unique 250 x 50 ECDF beer-target keys')
    if set(frame.beer) != set(range(1, n_beers + 1)) or frame.target.nunique() != n_targets:
        raise ValueError('Unexpected beer/target identities')
    if not frame.groupby('beer').size().eq(n_targets).all():
        raise ValueError('Incomplete target rows')
    targets = set(frame.target)
    if not all(set(part.target) == targets for _, part in frame.groupby('beer')):
        raise ValueError('Targets differ by beer')
    for row in frame.itertuples():
        grade = cell_grade(row.delivery_grade)
        if row.delivery_status == 'withheld_ood':
            if grade is not None or bool(row.accepted):
                raise ValueError('OOD delivery must be missing and rejected')
        elif row.delivery_status == 'constructed_hypothesis':
            if grade is None or not bool(row.accepted):
                raise ValueError('Accepted constructed grade missing')
        else:
            raise ValueError('Unknown grade delivery status')
    return frame.sort_values(['beer','target']).reset_index(drop=True)


def build_cards(stage):
    import pandas as pd
    from openpyxl import Workbook, load_workbook
    from openpyxl.comments import Comment
    stage = Path(stage).resolve()
    q1, output = stage / 'results/unified_v3/q1', stage / 'results/delivery'
    output.mkdir(parents=True, exist_ok=False)
    frame = grade_frame(q1 / 'constructed_grades.csv.gz')
    targets = list(load_json(stage / 'code/retrain_schema.json')['targets'])
    if set(frame.target) != set(targets):
        raise ValueError('Grade targets do not match frozen response schema')
    indexed = frame.set_index(['beer','target'])
    template = stage / 'inputs/3.xlsx'
    template_hash = sha256(template)
    wb = load_workbook(template)
    aliases = {'A_ester_fruity':'A_esters_fruity','F_ester_fruity':'F_esters_fruity','4vg':'X4vg'}
    summary = wb['summary']
    for beer in range(1, 13):
        ws = wb['beer_%d' % beer]
        ws['S3'] = beer
        ws['B1'] = '模型假设构造等级；非原始评分；OOD拒判留空；未监督乙醛维留空'
        for row, left, right in CARD_ROWS:
            for col, target in ((17, left), (33, right)):
                if target is None:
                    continue
                supervised = target in targets and target not in ('A_acetaldehyde','F_acetaldehyde')
                record = indexed.loc[(beer,target)] if supervised else None
                value = cell_grade(record.delivery_grade) if supervised else None
                ws.cell(row,col).value = value
                note = ('未监督：无该目标原始训练响应；未补造标签或分值。' if not supervised else
                        'OOD拒判：训练支持域诊断未通过；保留诊断构造但不交付等级。' if value is None else
                        'proper训练响应ECDF假设构造等级；不是原始品评分；0是有效低等级。')
                ws.cell(row,col).comment = Comment(note, '联合模型v3')
                if row not in SUB_ROWS:
                    base = 3 if col == 17 else 19
                    for k in range(7):
                        ws.cell(row-1,base+2*k).value = 'x' if value is not None and k == value else None
                else:
                    ws.cell(row,3 if col == 17 else 19).value = 'x' if value is not None and value > 0 else None
        ws['AG62'] = None; ws['AG94'] = None
        for column in range(1,summary.max_column+1):
            name = summary.cell(1,column).value
            target = aliases.get(name,name)
            value = beer if target == 'Beer' else (cell_grade(indexed.loc[(beer,target)].delivery_grade)
                if target in targets and target not in ('A_acetaldehyde','F_acetaldehyde') else None)
            summary.cell(beer+1,column).value = value
            if target != 'Beer':
                summary.cell(beer+1,column).comment = Comment('模型构造而非原分；OOD或未监督留空；原始评分不可识别。', '联合模型v3')
    card = output / 'Beer1-12_模型构造等级_官方模板.xlsx'
    wb.save(card); wb.close()
    intervals = pd.read_csv(q1 / 'intervals.csv.gz', float_precision='round_trip')
    keys = ['fold','beer','target']
    if intervals.duplicated(keys).any():
        raise ValueError('Processed interval keys must be unique')
    processed = intervals[keys+['center','lower','upper','observed','accepted']].rename(columns={
        name: 'processed_' + name for name in ('center','lower','upper','observed','accepted')})
    long = frame.merge(processed,on=keys,how='left',validate='one_to_one',indicator=True)
    if not long['_merge'].eq('both').all():
        raise ValueError('Grades lack processed intervals')
    long = long.drop(columns='_merge')
    long['original_raw_0_6'] = None
    book = Workbook(); book.remove(book.active)
    def sheet(name, table):
        ws = book.create_sheet(name)
        ws.append(list(table.columns))
        for row in table.itertuples(index=False,name=None):
            ws.append([None if pd.isna(value) else value.item() if hasattr(value,'item') else value for value in row])
        ws.freeze_panes = 'B2'; ws.auto_filter.ref = ws.dimensions
    sheet('long_构造及processed区间',long)
    for column,name in (('delivery_grade','wide_交付等级'),('delivery_status','wide_拒判状态'),
                        ('processed_center','wide_processed中心'),('processed_lower','wide_processed下界'),
                        ('processed_upper','wide_processed上界'),('lower_grade','wide_构造等级下界'),
                        ('upper_grade','wide_构造等级上界')):
        table = long.pivot(index='beer',columns='target',values=column).reindex(columns=targets).reset_index()
        sheet(name,table)
    raw = book.create_sheet('原始评分全NA'); raw.append(['beer'] + targets)
    for beer in range(1,251):
        raw.append([beer]+[None]*50)
    notes = book.create_sheet('解释'); notes.append(['模型假设构造等级，不是原始0-6恢复；连续值和区间为processed尺度。'])
    notes.append(['withheld_ood是支持域拒判；未监督乙醛无标签，不等同OOD。外部样本未采集。'])
    all_path = output / 'all250_模型构造_processed区间_原始评分NA.xlsx'
    book.save(all_path); book.close()
    check = load_workbook(card, data_only=False)
    for beer in range(1,13):
        for row,left,right in CARD_ROWS:
            for col,target in ((17,left),(33,right)):
                expected = cell_grade(indexed.loc[(beer,target)].delivery_grade) if target in targets else None
                if target is not None and check['beer_%d'%beer].cell(row,col).value != expected:
                    raise ValueError('Saved score card does not match delivery grade')
        if check['beer_%d'%beer]['AG62'].value is not None or check['beer_%d'%beer]['AG94'].value is not None:
            raise ValueError('Non-dimension formula cells remain')
    check.close()
    if sha256(template) != template_hash:
        raise ValueError('Original official workbook was changed')
    save_json(output / 'card_receipt.json', {'status':'pass','construction':'ecdf_midrank',
        'beer_target_rows':len(frame),'unique_beers':250,'supervised_targets':50,
        'raw_0_6_recovered':False,'original_scores_all_NA':True,'external_validation':False,
        'withheld_ood_rows':int((frame.delivery_status=='withheld_ood').sum()),
        'template_sha256_unchanged':template_hash,
        'files':[{'path':p.name,'sha256':sha256(p)} for p in (card,all_path)]})
    return output


def disclosure_tex():
    # A factual summary, not a fabricated transcript or reuse of 2026-10-26 prose.
    return r'''\documentclass[12pt,a4paper,fontset=none]{ctexart}
\usepackage[margin=2.5cm]{geometry}
\usepackage{fontspec,hyperref}
\setCJKmainfont{Songti SC}\setCJKsansfont{Heiti SC}\setmonofont{Menlo}
\hypersetup{pdfauthor={},pdftitle={2026-10-27 AI工具使用详情}}
\begin{document}
\begin{center}\Large 2026-10-27 AI工具使用详情\end{center}
本说明记录联合版完整计划推进中的工具辅助范围，不是逐字对话轨迹，也不替代实际 Python 回执。
\section*{工具及分工}
使用 DeepSeek Harness 的 agent team 辅助代码实现、合成测试、独立审查、冻结协议整理与论文写作。本轮路由回执出现 gpt-6.1-sol 与 glm-5.3-flash，不声称每次使用同一模型，单次以平台日志为准。
数值环境为 Python 3.9.6，主要库的具体版本以 run\_manifest.environment 为准；PDF 编译工具为 Tectonic 0.17.0。
最终数值以附件中的完整运行清单、逐件哈希、独立检查及干净目录重训比对回执为准；AI文字输出不是实测证据。
\section*{主要输入、输出与采纳}
用户要求只推进联合版本并完成全计划。科研学习输入为官方附件 1、4 的原始观测、静态身份与冻结协议；其余官方附件用于哈希核验、模板和解释，不充当新增样本。
输出包括完整源码、OOF 预测、置换计数与流摘要、门校准、迁移产物及论文。采纳的具体更正包括数学 ties 比较容差、17 位保存及 round\_trip 解析、unknown 与精确原样回退的边界；不把这些摘要编造成逐字全轨迹。
\section*{本轮过程与人工要求}
用户要求推进联合版及完成全计划，不仅形成研究报告。先冻结科学代码版本 819e28f，随后从八件官方原始附件重新训练完整 Q1、Q2、Q3 与迁移链。
首跑暴露保存 CSV 的默认浮点解析末位改变 exact-threshold 核验判定，失败清单保留，不伪作完成。仅核验器与解析协议改为 round\_trip 后重新冻结为 f44fa2c，并重新完整运行；科学模型、阈值与固定预算未变。交付以最终 completed 清单中的实际逐件源码哈希为准。
浮点 ties 计数问题在独立合成审查中修正；未经真实运行的代码不被声称已通过。
门的 JointBA 指标与机械 copy 判别分列，避免把机械拦截等同风味门的科学表现。
本次支撑材料在仓库外干净目录重新训练、重新计算完整固定 null 流、核验保存产物，再与首跑科学结果逐件比对。
\section*{证据边界与待办状态}
外部新样本尚未采集；无外部验证或盲品成功记录。原始品评 0--6 分及其变换机制仍未识别。
评分卡是模型假设构造等级，不是恢复原始分数；OOD 拒判与未监督维均留空并区分原因。
未编造完整逐字轨迹、队伍编号、签名或上传动作。实际使用的真实队号如未提供，交付以待核审阅名保存。
本说明随真实回执一并提供，状态为 prepared\_not\_uploaded；承诺书和全员签名、匿名视觉复核及平台最终提交仍需人工完成。
\end{document}
'''


def source_list(stage):
    stage = Path(stage)
    paths = set()
    for folder in ('code','internal/external_validation','internal/chemical_sources'):
        for path in (stage / folder).rglob('*'):
            if path.is_file() and path.suffix in ('.py','.json','.csv','.md','.txt','.sh'):
                paths.add(path.relative_to(stage).as_posix())
    paths.update(('internal/official_input_hashes.json','metadata/AI工具使用详情_2026-10-27.tex'))
    save_json(stage / 'internal/source_list.json', {'sources':sorted(paths),
        'scope':'Actual clean-stage active sources/configurations only; no historical baseline results.'})
    return paths


def package_files(stage):
    """Positive whitelist, not a broad stage walk with blacklist exceptions."""
    stage = Path(stage).resolve()
    candidates = set()
    for folder in ('code','internal/external_validation','internal/chemical_sources'):
        for path in (stage / folder).rglob('*'):
            if path.is_file() and path.suffix in ('.py','.json','.csv','.md','.txt','.sh'):
                candidates.add(path)
    for folder,extensions in (('paper/sections',{'.tex','.bib'}),('paper/figures',{'.pdf','.png'}),
                              ('paper/tables',{'.tex','.csv'}),('results/delivery',{'.xlsx','.json'})):
        candidates.update(p for p in (stage / folder).rglob('*') if p.is_file() and p.suffix in extensions)
    science = stage / 'results/unified_v3'
    manifest = validate_run(science)
    for relative in set(manifest['artifacts_sha256']) | {'run_manifest.json','verification.json'}:
        path = inside(science, relative)
        if path.is_file():
            candidates.add(path)
    for relative in ('README.md','internal/source_list.json','internal/official_input_hashes.json',
                     'internal/complete_replay_audit.json','metadata/AI工具使用详情_2026-10-27.tex',
                     'metadata/AI工具使用详情_2026-10-27.pdf','metadata/release_status.json',
                     'paper/main.tex','paper/generated_appendix.tex','paper/source_manifest.json',
                     'paper/figure_table_manifest.json','paper/build/full/source_manifest.json',
                     'paper/build/full/verification.json','paper/build/body/verification.json'):
        path = inside(stage, relative)
        if not path.is_file():
            raise ValueError('Missing required package item: ' + relative)
        candidates.add(path)
    if (stage / 'code/audit_ks_statistic.py').is_file():
        ks_receipt = stage / 'internal/ks_statistic_audit.json'
        if not ks_receipt.is_file():
            raise ValueError('Missing clean-stage independent KS-statistic receipt')
        candidates.add(ks_receipt)
    return sorted(candidates, key=lambda p:p.relative_to(stage).as_posix())


def reject_raw_inputs(files, raw_hashes, root):
    root = Path(root).resolve()
    for path in files:
        path = Path(path)
        relative = path.relative_to(root)
        if any(part in FORBIDDEN_PARTS for part in relative.parts) or path.is_symlink():
            raise ValueError('Forbidden package path: ' + relative.as_posix())
        if path.suffix in ('.log','.pyc','.pyo','.aux','.toc','.xdv','.out'):
            raise ValueError('Temporary/cache file in package')
        if sha256(path) in raw_hashes:
            raise ValueError('Unchanged official raw input leaked into package: ' + relative.as_posix())


def write_archive(destination, files, stage, raw_hashes):
    stage, destination = Path(stage).resolve(), Path(destination)
    if destination.exists():
        raise FileExistsError('Archive already exists')
    reject_raw_inputs(files, raw_hashes, stage)
    with zipfile.ZipFile(destination,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in files:
            relative = path.relative_to(stage).as_posix()
            info = zipfile.ZipInfo(relative,date_time=(2026,10,27,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info,path.read_bytes())
    with zipfile.ZipFile(destination) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError('Archive CRC/unique-name check failed')
        for info in archive.infolist():
            if hashlib.sha256(archive.read(info)).hexdigest() in raw_hashes:
                raise ValueError('Archived raw input byte hash found')
    return sha256(destination)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',default='/tmp/mathorcup-unified-tools/tectonic')
    parser.add_argument('--team-id',help='Only a verified real registration ID; omitted uses review names')
    parser.add_argument('--delivery-dir',type=Path,default=ROOT / '交付_v3')
    parser.add_argument('--prepare-only',action='store_true',help='Stage only: no training, PDF, ZIP or final delivery')
    parser.add_argument('--resume-stage',type=Path,help='Explicit absolute private support path; reverify completed science, do not retrain')
    args = parser.parse_args(argv)
    if args.resume_stage is not None and args.prepare_only:
        raise ValueError('--resume-stage cannot be combined with --prepare-only')
    if args.team_id and (not re.fullmatch(r'MCB[A-Za-z0-9]+',args.team_id) or
                         args.team_id.upper() in {'MCB123','MCB123456','MCB000000','MCBEXAMPLE','MCBTEST'}):
        raise ValueError('Supply only the verified real MCB ID, never a sample or invented ID')
    delivery = check_delivery_dir(args.delivery_dir)
    origin, manifest = validate_origin()
    resume_token=None
    if args.resume_stage is None:
        stage, logs = create_stage(ROOT,manifest)
    else:
        stage,logs=validate_resume_stage(args.resume_stage,ROOT,origin,manifest)
        refreshed=sync_resume_helpers(ROOT,stage,manifest['source_sha256'])
        resume_token=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        save_json(stage.parent/('resume_helpers_'+resume_token+'.json'),{
            'mode':'post_training_resume','new_training_by_this_invocation':False,
            'clean_stage':str(stage),'scientific_manifest_sha256':sha256(stage/'results/unified_v3/run_manifest.json'),
            'refreshed_non_scientific_helpers':refreshed})
    print('Retained private clean stage: ' + str(stage),flush=True)
    print('Retained private logs: ' + str(logs),flush=True)
    if args.prepare_only:
        print('staged_not_replayed: no training/build/package/upload performed.',flush=True)
        return 0
    py = sys.executable
    # Default always retrains. Explicit resume reuses only a proven complete
    # prior raw-input training run, and still recomputes full saved verification.
    if args.resume_stage is None:
        run([py,'-B','code/run_unified.py'],stage,logs,'clean_replay')
    run([py,'-B','code/run_unified.py','--verify-only'],stage,logs,'clean_verify')
    run([py,'-B','code/audit_ks_statistic.py','--results','results/unified_v3',
         '--output','internal/ks_statistic_audit.json'],stage,logs,'ks_statistic_audit')
    ks_audit = load_json(stage / 'internal/ks_statistic_audit.json')
    if (ks_audit.get('status') != 'pass' or
            ks_audit.get('run_manifest_sha256') != sha256(stage / 'results/unified_v3/run_manifest.json') or
            ks_audit.get('source_sha256') != sha256(stage / 'code/audit_ks_statistic.py') or
            ks_audit.get('external_validation') is not False or
            ks_audit.get('uses_ks_p_values_for_inference') is not False or
            ks_audit.get('batches_independently_verified', 0) <= 0):
        raise ValueError('Independent KS-statistic receipt is invalid or not bound to this clean run')
    audit = compare(origin,stage / 'results/unified_v3')
    private_audit_name=('complete_replay_audit.private.json' if resume_token is None else
                        'complete_replay_audit.resume_'+resume_token+'.private.json')
    save_json(stage.parent / private_audit_name,audit)
    if audit['status'] != 'pass':
        raise ValueError('Clean replay scientific differences; see retained private audit receipt')
    # Package receipt uses logical roots, while private receipt retains absolute
    # traceability. Neither scientific comparisons nor original runs are edited.
    public_audit = dict(audit,first_root='origin/results/unified_v3',second_root='results/unified_v3')
    save_json(stage / 'internal/complete_replay_audit.json',public_audit)
    ensure_delivery_cards(stage)
    run([py,'-B','code/make_complete_figures.py','--paper','paper','--results','results/unified_v3'],
        stage,logs,'figures_tables')
    check_placeholders(stage / 'paper')
    (stage / 'metadata').mkdir(exist_ok=True)
    ai_tex = stage / 'metadata/AI工具使用详情_2026-10-27.tex'
    ai_tex.write_text(disclosure_tex(),encoding='utf-8')
    compiler = str(Path(args.compiler).expanduser().resolve()) if Path(args.compiler).expanduser().is_file() else shutil.which(args.compiler)
    if not compiler:
        raise ValueError('Tectonic unavailable; retained completed clean replay is not a formal release')
    run([compiler,'--keep-logs','--outdir','metadata',str(ai_tex.relative_to(stage))],stage,logs,'ai_disclosure')
    source_list(stage)
    base = [py,'-B','code/build_paper.py','--source-list','internal/source_list.json',
            '--compiler',compiler,'--reproduce-command','python -B code/run_unified.py','--title',TITLE]
    if args.team_id:
        base += ['--team-id',args.team_id]
    run(base,stage,logs,'full_paper')
    run(base+['--verify-only'],stage,logs,'full_paper_verify')
    run(base+['--body-only'],stage,logs,'body_review')
    run(base+['--body-only','--verify-only'],stage,logs,'body_review_verify')
    # The old builder writes a canonical manifest on every build; restore full.
    shutil.copyfile(stage / 'paper/build/full/source_manifest.json',stage / 'paper/source_manifest.json')
    source_manifest = load_json(stage / 'paper/source_manifest.json')
    covered = {r['path'] for r in source_manifest['sources']}
    packed_sources = {p.relative_to(stage).as_posix() for folder in ('code','internal/chemical_sources')
                      for p in (stage / folder).rglob('*.py')}
    active_configs = {p.relative_to(stage).as_posix() for p in (stage / 'code').glob('*.json')}
    if not (packed_sources | active_configs | {'metadata/AI工具使用详情_2026-10-27.tex'}).issubset(covered):
        raise ValueError('Full source appendix does not cover every packaged source/configuration')
    if not load_json(stage / 'paper/build/full/verification.json')['paper_mechanical_checks_passed']:
        raise ValueError('Formal paper mechanical checks failed; do not shrink fonts to mask overflow')
    status = {'status':'prepared_not_uploaded','team_id':args.team_id,'team_id_pending':args.team_id is None,
              'signature_supplied':False,'signature_pending':True,'uploaded':False,
              'external_validation':False,'new_external_samples_collected':False,
              'raw_0_6_recovered':False,'clean_retraining_and_full_saved_verification':True,
              'build_mode':'fresh_full_chain' if args.resume_stage is None else 'resume_completed_clean_training',
              'models_trained_by_this_invocation':args.resume_stage is None,
              'complete_training_run_reused':args.resume_stage is not None,
              'clean_replay_audit_status':audit['status'],'formal_pdf_includes_full_source_appendix':True,
              'independent_ks_statistic_audit_status':ks_audit['status'],
              'ks_batches_independently_verified':ks_audit['batches_independently_verified'],
              'ks_p_value_fallback_warnings_retained':ks_audit['ks_p_value_fallback_warnings_retained'],
              'uses_ks_p_values_for_inference':False,
              'body_review_is_formal_submission':False,
              'manual_pending':['真实队号与平台命名核验','承诺书及全员签名','匿名及页面视觉复核','平台赛道A和最终人工提交']}
    save_json(stage / 'metadata/release_status.json',status)
    (stage / 'README.md').write_text(
        '# 联合v3完整支撑材料\n\n状态：prepared_not_uploaded；未上传，未代签。\n'
        '八件官方原始附件因授权与隐私不入ZIP；请本地置于inputs/，按哈希核验后运行：\n'
        '```sh\npython -B code/run_unified.py\npython -B code/run_unified.py --verify-only\n```\n'
        '该命令要求全新results/unified_v3；重现时先将随包科学结果另存备查，不覆盖。\n'
        '运行清单与独立clean replay审计为真实Python回执，不是新外部验证。\n'
        'KS统计量经独立排序经验CDF核验通过；p值计算回退警告原样保留，未使用KS p值作推断，不声称零警告。\n'
        '对应本stage的独立回执为internal/ks_statistic_audit.json，不复制首跑回执冒作clean证据。\n'
        '评分卡是proper-ECDF假设构造，不是原始品评分；原分全NA，OOD和未监督留空。\n'
        '正文阅读PDF不含完整源码附录，非正式提交版；正式稿含全源附录。\n'
        '正文（含参考文献/声明）不超过30页以builder验收为准；不声称固定总页数。\n'
        '外部采集协议和化学source sidecar保留未知/未采集状态，不作成功实验。\n',encoding='utf-8')
    files = package_files(stage)
    raw_hashes = {r['sha256'] for r in load_json(stage / 'internal/official_input_hashes.json')['files']}
    reject_raw_inputs(files,raw_hashes,stage)
    inventory = {'status':'prepared_not_uploaded','official_raw_inputs_excluded':True,
        'files':[{'path':p.relative_to(stage).as_posix(),'bytes':p.stat().st_size,'sha256':sha256(p)} for p in files]}
    save_json(stage / 'metadata/package_inventory.json',inventory)
    files.append(stage / 'metadata/package_inventory.json')
    # Recheck destination after the long replay, before writing any final output.
    delivery = check_delivery_dir(delivery)
    delivery.mkdir(parents=True,exist_ok=True)
    stem = 'A' + args.team_id if args.team_id else '联合v3_队号待核_审阅'
    full_pdf, body_pdf = delivery / (stem+'.pdf'), delivery / (stem+'_正文阅读_非正式.pdf')
    copy_once(stage / 'paper/build/full/main.pdf',full_pdf)
    copy_once(stage / 'paper/build/body/main.pdf',body_pdf)
    archive = delivery / (stem+'附件.zip')
    write_archive(archive,files,stage,raw_hashes)
    copy_once(stage / 'metadata/AI工具使用详情_2026-10-27.pdf',delivery / 'AI工具使用详情_2026-10-27.pdf')
    receipt = dict(status,clean_stage=str(stage),logs=str(logs),
        first_manifest_sha256=sha256(origin / 'run_manifest.json'),
        clean_manifest_sha256=sha256(stage / 'results/unified_v3/run_manifest.json'),
        package_inventory_sha256=sha256(stage / 'metadata/package_inventory.json'),
        package_file_count=len(files),source_count=source_manifest['source_count'],
        artifacts=[{'path':p.name,'bytes':p.stat().st_size,'sha256':sha256(p)}
                   for p in sorted(delivery.iterdir()) if p.is_file()])
    save_json(delivery / '交付清单与回执.json',receipt)
    (delivery / '交付说明.md').write_text(
        '# 联合v3交付说明\n\n状态：prepared_not_uploaded。未上传、未代签。\n'
        + ('真实队号已由调用者提供，仍需人工核对平台命名。\n' if args.team_id else '真实队号未知，当前为队号待核审阅名，不得直接冒作正式上传名。\n')
        + '正式PDF含全源码附录；标注“正文阅读_非正式”的副本只供审阅。\n'
        '附件ZIP无八件原始附件、旧结果或日志；评分卡是构造等级而非原分恢复。\n'
        '外部新样本未采集、盲品未完成。签名、匿名视觉复核与最终提交仍待人工。\n'
        '逐件SHA256及正式PDF/ZIP最终哈希见交付清单与回执。\n'
        + '\n本地可追溯clean stage：`'+str(stage)+'`\n日志：`'+str(logs)+'`\n',encoding='utf-8')
    # Final non-self-referential checksum file covers all other final deliverables.
    final_hashes = [{'path':p.name,'bytes':p.stat().st_size,'sha256':sha256(p)}
                    for p in sorted(delivery.iterdir()) if p.is_file()]
    save_json(delivery / '最终文件SHA256.json',{'status':'prepared_not_uploaded','files':final_hashes,
        'note':'This checksum index excludes only itself; ZIP includes its own per-member inventory.'})
    save_json(stage.parent / 'release_receipt.private.json',receipt)
    print(json.dumps({'status':'prepared_not_uploaded','delivery_dir':str(delivery),
                      'clean_stage':str(stage),'formal_pdf_sha256':sha256(full_pdf),
                      'archive_sha256':sha256(archive)},ensure_ascii=False,indent=2),flush=True)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print('finalize_joint: ' + str(error),file=sys.stderr)
        raise SystemExit(1)
