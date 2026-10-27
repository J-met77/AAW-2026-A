#!/usr/bin/env python3
"""Compare two independently executed frozen Q1/Q2 research runs.

Execution timestamps, elapsed times and test-run timing text are not scientific
replication targets. All other registered artifacts must have identical bytes
or, for array/CSV containers only, identical structure and protocol-tolerance
numerical values. This command does not fit models or change saved results.
"""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from retrain_common import BASE, DEFAULT_OUTPUT, load_protocol, source_hashes, input_hashes, sha256, save_json
from run_retrain import validate_artifact_bytes


def compare(first, second):
    first,second=Path(first).resolve(),Path(second).resolve()
    if first==second or first in second.parents or second in first.parents:
        raise ValueError('Two different, non-nested output directories are required')
    protocol=load_protocol()
    manifests=[json.loads((root/'run_manifest.json').read_text()) for root in (first,second)]
    current_sources,current_inputs=source_hashes(),input_hashes()
    for root,manifest in zip((first,second),manifests):
        if manifest['status']!='completed':raise ValueError('Only completed training runs can replicate')
        if manifest['source_sha256']!=current_sources or manifest['input_sha256']!=current_inputs:
            raise ValueError('Inputs or scientific sources do not match the saved run')
        validate_artifact_bytes(root,manifest)
    if manifests[0]['modules']!=manifests[1]['modules']:raise ValueError('Different scientific modules')
    artifacts=[m['artifacts_sha256'] for m in manifests]
    if set(artifacts[0])!=set(artifacts[1]):raise ValueError('Different artifact structures')
    # The only registered non-scientific artifact is unittest execution text.
    excluded=['synthetic_tests.txt']
    exact, numerical=[],[]
    tolerance={'rtol':protocol['reproducibility']['numeric_rtol'],
               'atol':protocol['reproducibility']['numeric_atol']}
    for name in sorted(set(artifacts[0])-set(excluded)):
        if artifacts[0][name]==artifacts[1][name]:
            exact.append(name)
            continue
        paths=[root/name for root in (first,second)]
        if name.endswith('.npz'):
            with np.load(paths[0],allow_pickle=False) as a,np.load(paths[1],allow_pickle=False) as b:
                if a.files!=b.files:raise ValueError('Array names differ: '+name)
                for key in a.files:
                    if a[key].shape!=b[key].shape:raise ValueError('Array shape differs: '+name)
                    np.testing.assert_allclose(a[key],b[key],**tolerance)
        elif name.endswith(('.csv','.csv.gz')):
            a,b=[pd.read_csv(path) for path in paths]
            pd.testing.assert_frame_equal(a,b,check_exact=False,**tolerance)
        else:
            raise ValueError('Non-numerical artifact bytes differ: '+name)
        numerical.append(name)
    if source_hashes()!=current_sources or input_hashes()!=current_inputs:
        raise ValueError('Sources or official inputs changed during comparison')
    return {'status':'pass','meaning':'Independent complete training replay, not saved-output verification or new samples.',
            'protocol_id':protocol['id'],'modules':manifests[0]['modules'],
            'first_root':str(first.relative_to(BASE)),'second_root':str(second.relative_to(BASE)),
            'first_manifest_sha256':sha256(first/'run_manifest.json'),
            'second_manifest_sha256':sha256(second/'run_manifest.json'),
            'input_sha256':current_inputs,'source_sha256':current_sources,
            'comparison_source_sha256':sha256(__file__),'exact_byte_artifacts':exact,
            'numerically_equivalent_artifacts':numerical,'numeric_tolerance':tolerance,
            'excluded_registered_execution_metadata':excluded,
            'unregistered_execution_metadata_not_compared':['run_manifest.json','verification.json'],
            'external_validation':False,'first_seconds':manifests[0]['seconds'],'second_seconds':manifests[1]['seconds']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--first',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--second',type=Path,default=BASE/'results/retrain_v2_runs/run2')
    args=parser.parse_args()
    receipt=compare(args.first,args.second)
    destination=BASE/'internal/retrain_v2_replay_audit.json'
    save_json(destination,receipt)
    print('Independent training replay matches: %d byte-identical, %d numerical artifacts.' %
          (len(receipt['exact_byte_artifacts']),len(receipt['numerically_equivalent_artifacts'])))
