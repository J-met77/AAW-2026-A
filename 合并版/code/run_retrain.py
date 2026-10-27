#!/usr/bin/env python3
"""Raw-input Q1/Q2 retraining, separate from historical replay and delivery.

Default run reserves a NEW output directory and never overwrites a previous run.
--verify-only checks original inputs/current sources/all saved bytes, then
independently recomputes OOF metrics, calibration quantiles and null statistics.
"""
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[_key]='1'
import argparse
import collections
import datetime as dt
import importlib
import json
import platform
import subprocess
import sys
import time
import warnings
from pathlib import Path

from retrain_common import (BASE, DEFAULT_OUTPUT, DEFAULT_PROTOCOL, load_protocol,
                            load_dataset, source_hashes, input_hashes, sha256,
                            save_json, save_csv, check_output_dir, role_records)
from retrain_verify import verify_outputs


def environment():
    import numpy, pandas, scipy, sklearn
    from threadpoolctl import threadpool_info
    return {'python':sys.version,'platform':platform.platform(),
            'numpy':numpy.__version__,'pandas':pandas.__version__,
            'scipy':scipy.__version__,'sklearn':sklearn.__version__,
            'threadpools':threadpool_info()}


def artifact_hashes(root):
    root=Path(root)
    excluded={'run_manifest.json','verification.json'}
    return {str(p.relative_to(root)):sha256(p) for p in sorted(root.rglob('*'))
            if p.is_file() and p.name not in excluded}


def validate_artifact_bytes(root, manifest):
    actual=artifact_hashes(root)
    if actual != manifest['artifacts_sha256']:
        missing=set(manifest['artifacts_sha256'])-set(actual)
        extra=set(actual)-set(manifest['artifacts_sha256'])
        changed={p for p in set(actual)&set(manifest['artifacts_sha256'])
                 if actual[p]!=manifest['artifacts_sha256'][p]}
        raise ValueError('Saved artifact mismatch: missing=%s extra=%s changed=%s' %
                         (sorted(missing),sorted(extra),sorted(changed)))


def verify_saved(root, data_dir=None):
    root=check_output_dir(root)
    manifest=json.loads((root/'run_manifest.json').read_text(encoding='utf-8'))
    if manifest.get('status') != 'completed':
        raise ValueError('Cannot certify an incomplete or failed training run')
    data, protocol=load_dataset(data_dir),load_protocol()
    if manifest['input_sha256'] != data['input_hashes'] or manifest['source_sha256'] != source_hashes():
        raise ValueError('Saved run does not match current raw inputs/scientific sources')
    validate_artifact_bytes(root,manifest)
    actual=verify_outputs(root,data,protocol,manifest['modules'])
    saved=json.loads((root/'independent_checks.json').read_text(encoding='utf-8'))
    if actual != saved:
        raise ValueError('Independent saved-output checks differ from the original receipt')
    if manifest['source_sha256'] != source_hashes() or data['input_hashes'] != input_hashes(data_dir):
        raise ValueError('Scientific sources or official inputs changed while verifying')
    validate_artifact_bytes(root,manifest)
    receipt={'status':'pass','mode':'independent_saved_output_verification',
             'scope':protocol['scope'],'modules':manifest['modules'],
             'input_sha256':data['input_hashes'],'source_sha256':source_hashes(),
             'checks':actual,'created_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
             'this_command_retrained_models':False,'external_validation':False}
    save_json(root/'verification.json',receipt)
    print('Verified all saved artifacts and independent numerical checks.',flush=True)
    return receipt


def run(root=DEFAULT_OUTPUT, data_dir=None, modules=('q1','q2'), run_tests=True):
    root=check_output_dir(root)
    if not modules or len(set(modules))!=len(modules) or not set(modules).issubset({'q1','q2'}):
        raise ValueError('Choose q1 and/or q2 exactly once')
    if root.exists():
        raise FileExistsError('Use a NEW output root; do not overwrite an earlier run: '+str(root))
    data,protocol=load_dataset(data_dir),load_protocol()
    before=source_hashes()
    root.mkdir(parents=True,exist_ok=False)
    save_json(root/'protocol_snapshot.json',protocol)
    save_csv(root/'roles.csv',role_records(data,protocol))
    started=time.monotonic()
    records,summary,warning_counts=[],{},collections.Counter()
    manifest={'status':'running','protocol_id':protocol['id'],'scope':protocol['scope'],
              'modules':list(modules),'input_sha256':data['input_hashes'],
              'source_sha256':before,'environment':environment(),
              'created_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
              'observed_missing_predictor_cells':data['observed_missing_cells'],
              'learning_observations':['inputs/1.csv','inputs/4.csv'],
              'historical_scientific_results_used':False,'external_validation':False,
              'overwrote_existing_delivery':False,'steps':records}
    save_json(root/'run_manifest.json',manifest)
    try:
        if run_tests:
            result=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(BASE/'code'),
                                   '-p','test_retrain*.py','-v'],cwd=str(BASE),
                                  text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            (root/'synthetic_tests.txt').write_text(result.stdout,encoding='utf-8')
            print(result.stdout,flush=True)
            records.append({'step':'synthetic_contract_tests','returncode':result.returncode})
            if result.returncode:
                raise RuntimeError('Synthetic contract tests failed before training')
        for name in modules:
            module=importlib.import_module('retrain_'+name)
            step_started=time.monotonic()
            print('Starting fresh '+name+' training from official raw inputs.',flush=True)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                summary[name]=module.run(data,protocol,root/name)
            for item in caught:
                key=(name,item.category.__name__,str(item.message),str(item.filename),int(item.lineno))
                warning_counts[key]+=1
            records.append({'step':name,'status':'completed','seconds':time.monotonic()-step_started})
            print('Completed '+name+'.',flush=True)
        save_json(root/'warning_summary.json',[
            {'module':k[0],'category':k[1],'message':k[2],'source':k[3],'line':k[4],'count':count}
            for k,count in sorted(warning_counts.items())])
        if warning_counts:
            print('Numerical warnings retained in warning_summary.json: '+str(sum(warning_counts.values())),file=sys.stderr,flush=True)
        if before!=source_hashes() or data['input_hashes']!=input_hashes(data_dir):
            raise RuntimeError('Scientific sources or official input bytes changed during training')
        print('Independently checking predictions, calibration and every saved null statistic.',flush=True)
        checks=verify_outputs(root,data,protocol,modules)
        save_json(root/'independent_checks.json',checks)
        save_json(root/'module_summaries.json',summary)
        final_artifacts=artifact_hashes(root)
        if before!=source_hashes() or data['input_hashes']!=input_hashes(data_dir):
            raise RuntimeError('Scientific sources or official inputs changed during independent verification')
        manifest.update(status='completed',seconds=time.monotonic()-started,
                        warning_count=sum(warning_counts.values()),artifacts_sha256=final_artifacts,
                        all_sources_and_official_inputs_unchanged=True)
        save_json(root/'run_manifest.json',manifest)
        print('Raw-input unified retraining completed and independently checked.',flush=True)
        return manifest
    except Exception as error:
        manifest.update(status='failed',seconds=time.monotonic()-started,
                        failure_type=type(error).__name__,failure_message=str(error),
                        artifacts_sha256=artifact_hashes(root),
                        all_sources_and_official_inputs_unchanged=(before==source_hashes() and data['input_hashes']==input_hashes(data_dir)))
        save_json(root/'run_manifest.json',manifest)
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--data-dir',type=Path,default=None)
    parser.add_argument('--modules',nargs='+',choices=('q1','q2'),default=['q1','q2'])
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    if args.verify_only:
        verify_saved(args.output_root,args.data_dir)
    else:
        run(args.output_root,args.data_dir,args.modules)


if __name__=='__main__':
    main()
