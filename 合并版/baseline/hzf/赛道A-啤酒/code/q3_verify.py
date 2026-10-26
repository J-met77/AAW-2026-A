# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Independent numerical and artifact checks for Q3, Python 3.9."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'赛道A-啤酒/output/q3'


def main():
    g=pd.read_csv(OUT/'generated_profiles.csv')
    t=pd.read_csv(OUT/'transferred_profiles.csv')
    a=pd.read_csv(OUT/'transfer_defect_audit.csv')
    params=np.load(OUT/'conditional_gaussian_parameters.npz')
    columns=params['columns'].tolist()
    assert g.shape[0]==600 and t.shape[0]==11 and len(columns)==231
    assert np.isfinite(g[columns].to_numpy()).all()
    assert np.isfinite(t[columns].to_numpy()).all()
    observed=a.source.notna()
    assert observed.sum()==97 and (~observed).sum()==2
    assert (a.loc[observed,'transferred']<=a.loc[observed,'source']+1e-9).all()
    assert np.max(abs(a.loc[~observed,'transferred']))<1e-9
    assert a.loc[~observed,'concentration_nonworsening'].isna().all()
    cov=params['covariance'];assert np.linalg.eigvalsh(cov).min()>0
    # macOS Accelerate may set floating-point flags spuriously; compare BLAS to
    # explicit non-BLAS contraction on the actual finite saved covariance.
    x=np.random.RandomState(20261023).normal(size=(40,len(columns)))
    with np.errstate(all='ignore'):
        blas=x@np.linalg.cholesky(cov).T
    direct=np.einsum('ij,kj->ik',x,np.linalg.cholesky(cov),optimize=False)
    maxerr=float(np.max(abs(blas-direct)))
    assert np.isfinite(blas).all() and maxerr<1e-10
    r=pd.read_csv(OUT/'evaluation_splits.csv')
    assert len(r)==54 and r.split.nunique()==9
    membership=pd.concat([pd.read_csv(OUT/('split_membership_%d.csv'%k)) for k in range(9)],ignore_index=True)
    for k,block in membership.groupby('split'):
        assert len(block)==250 and block.beer.nunique()==250
        A=set(block[block.role=='A_generator'].beer)
        B=set(block[block.role=='B_recognizer'].beer)
        C=set(block[block.role=='C_real_holdout'].beer)
        assert not (A&B or A&C or B&C)
    assert (membership[membership.role=='C_real_holdout'].groupby('beer').size()==3).all()
    membership.to_csv(OUT/'split_membership.csv',index=False)
    numeric=r.select_dtypes(include=[np.number])
    assert np.isfinite(numeric.drop(columns=['complete_case_feasibility'],errors='ignore').to_numpy()).all()
    # Unknown 161 fields stay in native units, never relabelled mg/L.
    for f in ['generated_calibrated_units.csv','transferred_calibrated_units.csv']:
        b=pd.read_csv(OUT/f)
        assert b.shape[1] in [72,73]
    audit=pd.read_csv(OUT/'scale_threshold_audit.csv')
    checks={'generated_rows':len(g),'transfer_rows':len(t),'chemical_features':len(columns),
            'generated_all_finite':True,'transfer_all_finite':True,
            'observed_constraint_pairs':int(observed.sum()),'observed_nonincrease_fraction':1.,
            'unknown_constraint_pairs':int((~observed).sum()),'unknown_output_zero':True,
            'unknown_certificate_remains_NA':True,'covariance_min_eigenvalue':float(np.linalg.eigvalsh(cov).min()),
            'blas_vs_explicit_contraction_max_abs_error':maxerr,
            'evaluation_rows':len(r),'evaluation_splits':int(r.split.nunique()),
            'generated_unique_rows':int(g[columns].drop_duplicates().shape[0]),
            'calibrated_columns':int(audit.calibrated.sum()),
            'calibration_disagreements_positive_pairs':int(audit.calibration_disagreement_n.sum()),
            'verification_passed':True}
    (OUT/'verification.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
    # Complete distribution summaries, not just selected published examples.
    for filename,metadata,output in [('generated_profiles.csv',['sample_id','target_style'],'generated_native_summary.csv'),
                                     ('generated_calibrated_units.csv',['sample_id','target_style'],'generated_physical_summary.csv')]:
        frame=pd.read_csv(OUT/filename);records=[]
        for style,group in frame.groupby('target_style'):
            for feature in [f for f in frame if f not in metadata]:
                v=group[feature]
                records.append(dict(style=style,feature=feature,n=len(v),mean=v.mean(),std=v.std(),
                                    min=v.min(),q05=v.quantile(.05),median=v.median(),q95=v.quantile(.95),max=v.max()))
        pd.DataFrame(records).to_csv(OUT/output,index=False)
    metrics=r.groupby('config').mean(numeric_only=True).drop(columns=['split'])
    metrics.to_csv(OUT/'metrics_summary.csv')
    metricstd=r.groupby('config').std(numeric_only=True).drop(columns=['split'])
    metricstd.to_csv(OUT/'metrics_split_std.csv')
    bystyle=pd.read_csv(OUT/'evaluation_by_style.csv')
    target=bystyle[(bystyle.config=='main') & bystyle['style'].isin(['Tripel','Kriek','Lambic'])].groupby('style').mean(numeric_only=True).drop(columns=['split'])
    target.to_csv(OUT/'target_styles_summary.csv')
    secondary=pd.read_csv(OUT/'secondary_surrogate_safe_audit.csv')
    report={'main':metrics.loc['main'].to_dict(),'main_split_std':metricstd.loc['main'].to_dict(),
            'target_styles':target.to_dict(orient='index'),
            'secondary':{'nonfallback_n':int((~secondary.fallback_to_source).sum()),
                         'fallback_n':int(secondary.fallback_to_source.sum()),
                         'predicted_stale_nonincrease_n':int((secondary.secondary_stale_delta<=1e-9).sum()),
                         'source_target_distance':float(secondary.source_target_distance.mean()),
                         'secondary_target_distance':float(secondary.secondary_target_distance.mean()),
                         'relative_distance_reduction':float(1-secondary.secondary_target_distance.mean()/secondary.source_target_distance.mean())},
            'uncertainty_note':'Split standard deviations are descriptive, not confidence intervals; repetitions reuse beers.'}
    (OUT/'metrics_summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(checks,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
