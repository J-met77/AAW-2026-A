#!/usr/bin/env python3
"""Whitelist the support package, replay in a clean directory, and build PDF.

No upload or signature generation. Official data are temporarily copied into the
ignored clean test directory only and are NEVER archived. Original manuscripts,
internal debates, smoke runs, caches and old rendering scripts are not packaged.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import zipfile

BASE=Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_once(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    if dst.exists():
        raise FileExistsError('Clean staging destination already exists: '+str(dst))
    shutil.copyfile(str(src),str(dst))


def write_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def run(command,stage,logdir,name):
    with (logdir/(name+'.log')).open('w',encoding='utf-8') as log:
        result=subprocess.run([str(x) for x in command],cwd=str(stage),stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(name+' failed: '+str(logdir/(name+'.log')))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',default='/tmp/mathorcup-unified-tools/tectonic')
    parser.add_argument('--team-id',help='Verified real MCB registration ID; omitted means review filenames only')
    args=parser.parse_args()
    if args.team_id and not re.fullmatch(r'MCB[A-Za-z0-9]+',args.team_id):
        raise ValueError('Use the verified MCB registration ID, not a sample or invented number')
    stamp=time.strftime('%Y%m%d-%H%M%S')
    stage=BASE/'.build_submission'/stamp/'support'
    if stage.exists():
        raise FileExistsError('Use a fresh clean staging run')
    stage.mkdir(parents=True)
    logdir=stage.parent/'logs';logdir.mkdir()
    src_list=json.loads((BASE/'internal/source_list.json').read_text(encoding='utf-8'))
    allowed_baseline_code={x if isinstance(x,str) else x['path'] for x in src_list['sources']}
    # Current source code and exact paper inputs. No generated PDF duplicate in ZIP.
    for folder in ['code','paper/sections','paper/tables','paper/figures']:
        for src in sorted((BASE/folder).rglob('*')):
            if not src.is_file() or '__pycache__' in src.parts:
                continue
            if folder=='code' and src.suffix not in ('.py','.txt','.json','.sh'):
                continue
            if folder.startswith('paper') and src.suffix not in ('.tex','.pdf','.png'):
                continue
            copy_once(src,stage/src.relative_to(BASE))
    for name in ['README.md','paper/main.tex','internal/source_list.json','internal/official_input_hashes.json']:
        copy_once(BASE/name,stage/name)
    original=json.loads((BASE/'baseline/hzf/SOURCE_MANIFEST.json').read_text(encoding='utf-8'))
    kept=[]
    for row in original['files']:
        relative=Path('baseline/hzf')/row['path']
        src=BASE/relative
        if '/code/' in relative.as_posix() and relative.as_posix() not in allowed_baseline_code:
            continue
        if src.suffix=='.py' and relative.as_posix() not in allowed_baseline_code:
            continue
        if src.suffix=='.md' and not (relative.name=='report.md' and 'research_v2' in relative.parts):
            continue
        if sha(src)!=row['sha256']:
            raise RuntimeError('Frozen development source changed: '+str(relative))
        copy_once(src,stage/relative);kept.append(row)
    frozen={k:v for k,v in original.items() if k!='files'}
    frozen.update({'scope':'package_required_evidence','parent_manifest_sha':sha(BASE/'baseline/hzf/SOURCE_MANIFEST.json'),
                   'files':kept,'note':'Current computation sources and scientific evidence only; historical renderers and unrelated prose omitted.'})
    write_json(stage/'baseline/hzf/SOURCE_MANIFEST.json',frozen)
    # Numerical results are recomputed below. Historical scalar receipts are not
    # substituted for this clean replay. Inputs are supplied locally for the test.
    for row in json.loads((BASE/'internal/official_input_hashes.json').read_text())['files']:
        src=BASE/'inputs'/row['name']
        if sha(src)!=row['sha256']:
            raise RuntimeError('Official input mismatch: '+row['name'])
        copy_once(src,stage/'inputs'/row['name'])
    py=Path(sys.executable)
    run([py,'-B','code/run_all.py'],stage,logdir,'clean_replay')
    # Actual disclosure and both formal/review PDF are built from this same replay.
    run([py,'-B','code/make_ai_record.py','--compiler',args.compiler],stage,logdir,'disclosure')
    common=[py,'-B','code/build_paper.py','--compiler',args.compiler,
            '--source-list','internal/source_list.json']
    if args.team_id:common+=['--team-id',args.team_id]
    run(common,stage,logdir,'full_paper')
    run(common+['--verify-only'],stage,logdir,'paper_verify')
    run(common+['--body-only'],stage,logdir,'body_paper')
    # Keep the package's canonical manifest bound to the formal full PDF, not
    # the review-only build that happens to have run last.
    shutil.copyfile(str(stage/'paper/build/full/source_manifest.json'),str(stage/'paper/source_manifest.json'))
    full=stage/'paper/build/full/main.pdf'
    source_manifest=json.loads((stage/'paper/build/full/source_manifest.json').read_text())
    source_names={r['path'] for r in source_manifest['sources']}
    packed_sources={str(p.relative_to(stage)) for p in (stage/'code').rglob('*.py')}
    packed_sources|={r for r in allowed_baseline_code if r.endswith('.py')}
    if not packed_sources.issubset(source_names):
        raise RuntimeError('Source appendix does not cover packaged computation sources')
    # Whitelist final files, explicitly excluding the raw inputs and test logs.
    archive_files=[]
    for p in stage.rglob('*'):
        if not p.is_file():continue
        rel=p.relative_to(stage)
        if rel.parts[0]=='inputs' or '__pycache__' in rel.parts:continue
        if str(rel).startswith('paper/build/'):
            if str(rel) not in ('paper/build/full/source_manifest.json','paper/build/full/verification.json'):
                continue
        if p.suffix in ('.pyc','.log','.aux','.out','.toc','.xdv'):continue
        if 'smoke' in rel.parts:continue
        archive_files.append(p)
    metadata={'status':'prepared_not_uploaded','team_id':args.team_id,'signature_supplied':False,
              'clean_replay_passed':True,'main_pdf_sha256':sha(full),
              'source_count':source_manifest['source_count'],
              'files':[{'path':str(p.relative_to(stage)),'bytes':p.stat().st_size,'sha256':sha(p)}
                       for p in sorted(archive_files)]}
    write_json(stage/'支撑材料清单.json',metadata)
    archive_files.append(stage/'支撑材料清单.json')
    raw_hash={r['sha256'] for r in json.loads((BASE/'internal/official_input_hashes.json').read_text())['files']}
    if any(sha(p) in raw_hash for p in archive_files):
        raise RuntimeError('An unchanged official raw input leaked into archive whitelist')
    forbidden=('.git','__pycache__','smoke','论文辩论评委','交付包','paper_v2_source')
    for p in archive_files:
        if any(x in p.relative_to(stage).parts for x in forbidden):
            raise RuntimeError('Forbidden process/history material in archive')
    delivery=BASE/'交付';delivery.mkdir(exist_ok=True)
    stem='A'+args.team_id if args.team_id else '合并稿_队号待核'
    pdf=delivery/(stem+'.pdf');archive=delivery/(stem+'附件.zip')
    if pdf.exists() or archive.exists():
        raise FileExistsError('Refusing to overwrite existing delivery; review and choose a new destination')
    shutil.copyfile(str(full),str(pdf))
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(archive_files):
            info=zipfile.ZipInfo(str(p.relative_to(stage)),date_time=(2026,10,26,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,p.read_bytes())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise RuntimeError('Submission ZIP CRC failure')
        if len(z.namelist())!=len(set(z.namelist())):raise RuntimeError('Duplicate ZIP entries')
    receipt={'status':'prepared_not_uploaded','team_id':args.team_id,
             'signature_pending':True,'team_id_pending':args.team_id is None,
             'main_pdf':str(pdf.relative_to(BASE)),'main_pdf_sha256':sha(pdf),
             'archive':str(archive.relative_to(BASE)),'archive_sha256':sha(archive),
             'archive_files':len(archive_files),'baseline_assets':len(kept),
             'source_count':source_manifest['source_count'],
             'clean_stage':str(stage.relative_to(BASE)),
             'clean_replay':json.loads((stage/'results/integration/replay.json').read_text()),
             'paper_verification':json.loads((stage/'paper/build/full/verification.json').read_text())}
    write_json(BASE/'results/submission_receipt.json',receipt)
    print(json.dumps({k:v for k,v in receipt.items() if k not in ('clean_replay','paper_verification')},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
