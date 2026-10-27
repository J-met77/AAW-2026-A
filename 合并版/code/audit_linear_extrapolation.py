#!/usr/bin/env python3
"""Post-hoc saved-run audit, NOT a new model selection or validation run.

Reconstructs the worst saved Ridge_a1 outer fold using an independent SVD
solution (not retrain_q1). Does not change the frozen training sources/results.
"""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.linalg import svd
from scipy.linalg.blas import dgemm
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from retrain_common import BASE, DEFAULT_OUTPUT, load_dataset, load_protocol, build_outer_roles, save_json, sha256


def audit(root=DEFAULT_OUTPUT, data_dir=None):
    data,protocol=load_dataset(data_dir),load_protocol()
    oof=pd.read_csv(Path(root)/'q1/oof.csv.gz')
    lin=oof[oof.model=='Ridge_a1'].copy()
    lin['sqerr']=(lin.observed-lin.predicted)**2
    worst=lin.groupby(['beer','fold']).sqerr.mean().sort_values(ascending=False).head(5)
    beer,fold=worst.index[0]
    role=build_outer_roles(data,protocol)[int(fold)-1]
    tr,te=role['train'],role['test']
    with threadpool_limits(limits=1):
        imputer=SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)
        scaler=StandardScaler()
        z=scaler.fit_transform(imputer.fit_transform(data['x'].iloc[tr]))
        test_z=scaler.transform(imputer.transform(data['x'].iloc[te]))
        ym=data['y'][tr].mean(axis=0)
        ys=data['y'][tr].std(axis=0)
        ys=np.where(ys>0,ys,1.)
        target=(data['y'][tr]-ym)/ys
        zm,tm=z.mean(axis=0),target.mean(axis=0)
        u,s,vt=svd(z-zm,full_matrices=False)
        beta=dgemm(1.,vt,(s/(s*s+1.))[:,None]*dgemm(1.,u,target-tm,trans_a=True),trans_a=True)
        prediction=(dgemm(1.,test_z-zm,beta)+tm)*ys+ym
        saved=lin[lin.fold==fold].pivot(index='beer',columns='target',values='predicted').reindex(index=data['beer'][te],columns=data['targets'])
        difference=float(np.max(np.abs(saved.to_numpy()-prediction)))
        np.testing.assert_allclose(saved.to_numpy(),prediction,rtol=1e-8,atol=1e-8)
        row=int(np.flatnonzero(data['beer'][te]==beer)[0])
        col=int(np.argmax(np.abs(test_z[row,:len(data['features'])])))
    return {'status':'pass','scope':'Post-hoc diagnostic on already-explored data, not new validation or new selection.',
            'reference':'Independent SVD Ridge alpha=1; no training-module import; same training-only imputation/scaling contract.',
            'source_sha256':sha256(__file__),'original_oof_sha256':sha256(Path(root)/'q1/oof.csv.gz'),
            'input_sha256':data['input_hashes'],'audited_fold':int(fold),
            'max_abs_saved_vs_svd_prediction_difference':difference,
            'worst_saved_ridge_beer_rmse':[{'beer':int(b),'fold':int(f),'rmse':float(v**.5)} for (b,f),v in worst.items()],
            'worst_beer':int(beer),'largest_abs_train_scaled_feature':data['features'][col],
            'test_value':float(data['x'].iloc[te[row],col]),
            'training_feature_min':float(data['x'].iloc[tr,col].min()),
            'training_feature_max':float(data['x'].iloc[tr,col].max()),
            'abs_training_scaled_test_value':float(abs(test_z[row,col])),
            'interpretation':'Extreme predictor extrapolation is present; not a numerical Ridge-solver discrepancy. This is a diagnostic, not proof of a single causal source or permission to delete/clip the observation.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--data-dir',type=Path,default=None)
    args=parser.parse_args()
    receipt=audit(args.output_root,args.data_dir)
    destination=BASE/'internal/linear_extrapolation_audit.json'
    save_json(destination,receipt)
    print('Independent SVD matches saved predictions; diagnostic saved to '+str(destination))
