#!/usr/bin/env python3
"""Independently verify saved marginal KS *statistics*, without p-value code.

SciPy may warn that an exact KS p-value computation switched to asymptotic.
The study uses only the empirical-CDF distance, never that p-value. This audit
retains warnings and reconstructs every defined saved mean KS by sorting and
right-continuous empirical CDFs, without scipy.stats.ks_2samp.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

BASE=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def empirical_ks(a,b):
    a,b=np.sort(np.asarray(a,float)),np.sort(np.asarray(b,float))
    if not len(a) or not len(b) or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError('Need two finite nonempty samples')
    knots=np.unique(np.concatenate([a,b]))
    return float(np.max(np.abs(np.searchsorted(a,knots,side='right')/len(a)-np.searchsorted(b,knots,side='right')/len(b))))


def audit(root):
    root=Path(root).resolve();q3=root/'q3'
    records=pd.read_csv(q3/'distribution_metrics.csv',float_precision='round_trip')
    index=pd.read_csv(q3/'sample_index.csv',float_precision='round_trip')
    native=np.load(q3/'samples_native.npz',allow_pickle=False)['x']
    metadata=json.loads((q3/'audit.json').read_text())
    maximum=0.;verified=0;unknown=0
    for row in records.itertuples():
        if not np.isfinite(row.mean_marginal_ks):unknown+=1;continue
        block=index[(index['split']==row.split)&(index['style']==row.style)]
        a=native[block[(block.kind==row.kind)&(block.config==row.config)].sample_row.astype(int)]
        b=native[block[block.kind=='c_real_positive'].sample_row.astype(int)]
        transform=metadata['splits'][int(row.split)]['gate']['scale']['common_transform']
        median,scale=np.asarray(transform['median']),np.asarray(transform['scale'])
        a=np.arcsinh((a-median)/scale);b=np.arcsinh((b-median)/scale)
        statistic=np.mean([empirical_ks(a[:,j],b[:,j]) for j in range(a.shape[1])])
        np.testing.assert_allclose(statistic,row.mean_marginal_ks,rtol=1e-9,atol=1e-10)
        maximum=max(maximum,float(abs(statistic-row.mean_marginal_ks)));verified+=1
    warnings=json.loads((root/'warning_summary.json').read_text())
    expected=[w for w in warnings if w['message']=='ks_2samp: Exact calculation unsuccessful. Switching to method=asymp.']
    return {'status':'pass','source_sha256':sha(__file__),'run_manifest_sha256':sha(root/'run_manifest.json'),
            'method':'Independent sorted right-continuous empirical CDF maximum distance; no KS p-value routine.',
            'batches_independently_verified':verified,'undefined_batches_left_unknown':unknown,
            'maximum_absolute_saved_statistic_difference':maximum,'ks_p_value_fallback_warnings_retained':len(expected),
            'all_other_warnings_count':len(warnings)-len(expected),'uses_ks_p_values_for_inference':False,
            'external_validation':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,default=BASE/'results/unified_v3')
    parser.add_argument('--output',type=Path,default=BASE/'internal/ks_statistic_audit.json')
    args=parser.parse_args();receipt=audit(args.results)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(receipt,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print('Verified %d saved KS batches with independent empirical CDFs; retained %d fallback warnings.'%
          (receipt['batches_independently_verified'],receipt['ks_p_value_fallback_warnings_retained']))
