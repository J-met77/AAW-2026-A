#!/usr/bin/env python3
"""Full v3 internal research chain; does not replace papers or delivery silently."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import argparse
import datetime as dt
import importlib
import json
import platform
import subprocess
import sys
import time
import warnings
from pathlib import Path
from unified_common import (BASE,DEFAULT_OUTPUT,load_dataset,load_protocol,source_hashes,
                            input_hashes,prepare_output,save_json,save_csv,role_records,sha256)
from unified_verify import verify_outputs


def files(root):
    return {str(p.relative_to(root)):sha256(p) for p in sorted(Path(root).rglob('*'))
            if p.is_file() and p.name not in ('run_manifest.json','verification.json')}


def environment():
    import numpy,pandas,scipy,sklearn
    return {'python':sys.version,'platform':platform.platform(),'numpy':numpy.__version__,
            'pandas':pandas.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__}


def unchanged(sources,inputs,data_dir):
    if sources!=source_hashes() or inputs!=input_hashes(data_dir):
        raise RuntimeError('Frozen scientific sources or official inputs changed during this run')


def verify_saved(root,data_dir=None):
    root=Path(root).resolve()
    manifest=json.loads((root/'run_manifest.json').read_text())
    if manifest['status']!='completed':raise ValueError('Incomplete run')
    data,p=load_dataset(data_dir),load_protocol()
    unchanged(manifest['source_sha256'],manifest['input_sha256'],data_dir)
    if files(root)!=manifest['artifacts_sha256']:raise ValueError('Saved bytes changed')
    checks=verify_outputs(root,data,p)
    saved=json.loads((root/'independent_checks.json').read_text())
    if checks!=saved:raise ValueError('Independent numerical check differs')
    unchanged(manifest['source_sha256'],manifest['input_sha256'],data_dir)
    if files(root)!=manifest['artifacts_sha256']:raise ValueError('Artifacts changed while verifying')
    save_json(root/'verification.json',{'status':'pass','mode':'saved_byte_and_independent_numerical_verification',
        'checks':checks,'retrained_by_this_command':False,'external_validation':False,
        'created_utc':dt.datetime.now(dt.timezone.utc).isoformat()})
    print('Verified complete Q1/Q2/Q3/migration saved artifacts and numerical evidence.',flush=True)
    return checks


def run(output=DEFAULT_OUTPUT,data_dir=None,run_tests=True):
    output=Path(output).absolute()
    if output.exists():raise FileExistsError('Full runs require a brand-new output directory')
    data,p=load_dataset(data_dir),load_protocol()
    sources=source_hashes();root=prepare_output(output)
    started=time.monotonic()
    manifest={'status':'running','protocol_id':p['id'],'scope':p['scope'],
              'input_sha256':data['input_hashes'],'source_sha256':sources,'environment':environment(),
              'created_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'steps':[],
              'external_validation':False,'historical_scientific_results_used_for_learning':False,
              'old_delivery_replaced':False,'modules':['q1','q2','q3','migration']}
    save_json(root/'run_manifest.json',manifest)
    save_json(root/'protocol_snapshot.json',p)
    save_csv(root/'outer_roles.csv',role_records(data,p))
    try:
        if run_tests:
            test=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(BASE/'code'),
                '-p','test_unified*.py','-v'],cwd=str(BASE),text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            (root/'synthetic_tests.txt').write_text(test.stdout,encoding='utf-8')
            print(test.stdout,flush=True)
            if test.returncode:raise RuntimeError('Synthetic full-chain tests failed')
            manifest['steps'].append({'step':'synthetic_contract_tests','returncode':test.returncode})
        summaries={};all_warnings=[]
        for name in manifest['modules']:
            begin=time.monotonic()
            print('Starting frozen unified '+name+' from raw observations.',flush=True)
            module=importlib.import_module('unified_'+name)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                summaries[name]=module.run(data,p,root/name)
            all_warnings.extend({'module':name,'category':w.category.__name__,'message':str(w.message),
                'source':str(w.filename),'line':w.lineno} for w in caught)
            manifest['steps'].append({'step':name,'status':'completed','seconds':time.monotonic()-begin})
            print('Completed unified '+name+'.',flush=True)
        save_json(root/'warning_summary.json',all_warnings)
        save_json(root/'module_summaries.json',summaries)
        unchanged(sources,data['input_hashes'],data_dir)
        print('Independently replaying full 249999-null stream, calibration, gate geometry and migration.',flush=True)
        checks=verify_outputs(root,data,p)
        save_json(root/'independent_checks.json',checks)
        artifacts=files(root)
        unchanged(sources,data['input_hashes'],data_dir)
        manifest.update(status='completed',seconds=time.monotonic()-started,warning_count=len(all_warnings),
                        artifacts_sha256=artifacts,all_sources_and_inputs_unchanged=True)
        save_json(root/'run_manifest.json',manifest)
        print('Full frozen unified research chain completed and independently verified.',flush=True)
        return manifest
    except Exception as error:
        manifest.update(status='failed',seconds=time.monotonic()-started,error_type=type(error).__name__,
                        error=str(error),artifacts_sha256=files(root))
        save_json(root/'run_manifest.json',manifest)
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--data-dir',type=Path,default=None)
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    if args.verify_only:verify_saved(args.output_root,args.data_dir)
    else:run(args.output_root,args.data_dir)
