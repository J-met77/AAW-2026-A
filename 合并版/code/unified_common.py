#!/usr/bin/env python3
"""Outcome-free v3 contracts; frozen v2 sources and outputs are not modified."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import json
from pathlib import Path
import numpy as np
from retrain_common import (BASE, load_dataset, build_outer_roles, role_records,
                            validate_role_plan, save_json, save_csv, sha256,
                            input_hashes, source_hashes as v2_source_hashes)

DEFAULT_PROTOCOL=BASE/'code/unified_protocol.json'
DEFAULT_OUTPUT=BASE/'results/unified_v3'


def load_protocol(path=None):
    value=json.loads(Path(path or DEFAULT_PROTOCOL).read_text(encoding='utf-8'))
    if value['id']!='beer-unified-complete-v3-20261027':raise ValueError('Wrong unified protocol')
    return value


def source_hashes():
    paths=set((BASE/'code').glob('unified_*.py'))
    paths.update((BASE/'code').glob('test_unified_*.py'))
    paths.update([BASE/'code/run_unified.py',DEFAULT_PROTOCOL])
    hashes=v2_source_hashes()
    hashes.update({str(p.relative_to(BASE)):sha256(p) for p in sorted(paths) if p.is_file()})
    return hashes


def prepare_output(output):
    original=Path(output).absolute()
    if any(p.is_symlink() for p in [original]+list(original.parents)):
        raise ValueError('Output or an ancestor is a symlink')
    path=original.resolve()
    for protected in [BASE/p for p in ('inputs','baseline','paper','交付','code','internal')]:
        protected=protected.resolve()
        if path==protected or protected in path.parents or path in protected.parents:
            raise ValueError('Output overlaps protected source/input/delivery')
    result=BASE/'results'
    if path==result:raise ValueError('Cannot use scientific result ancestor')
    if result in path.parents and path.relative_to(result).parts[0] not in ('unified_v3','unified_v3_runs'):
        raise ValueError('Cannot touch frozen result namespaces')
    for parent in path.parents:
        manifest=parent/'run_manifest.json'
        if parent!=BASE and manifest.exists():
            state=json.loads(manifest.read_text(encoding='utf-8')).get('status')
            if state!='running':raise ValueError('Do not nest new outputs inside a sealed earlier run')
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise FileExistsError('A new or empty output directory is required')
    path.mkdir(parents=True,exist_ok=True)
    return path


def _array(x):
    a=np.asarray(x,dtype=float)
    if a.ndim!=2 or np.isinf(a).any():raise ValueError('Expected 2D finite-or-NaN predictors')
    return a


class RobustTransform:
    """Role-local stored-coordinate transforms; missingness is not imputed here.

    asinh is invertible in stored coordinates. This does not certify physical
    units. Winsorization is deliberately NOT given a spurious inverse.
    """
    def __init__(self,kind='asinh',lower=.005,upper=.995):
        if kind not in ('identity','asinh','winsor'):raise ValueError('Unknown transform')
        if not 0<=lower<upper<=1:raise ValueError('Bad clipping quantiles')
        self.kind,self.lower_quantile,self.upper_quantile=kind,lower,upper

    def fit(self,x):
        a=_array(x)
        if len(a)<2:raise ValueError('Need at least two fitting rows')
        self.n_features=a.shape[1]
        self.n_train=len(a)
        med,scale,lo,hi,missing=[],[],[],[],[]
        for column in a.T:
            observed=column[np.isfinite(column)]
            missing.append(len(observed)==0)
            if len(observed):
                med.append(float(np.median(observed)))
                iqr=float(np.quantile(observed,.75)-np.quantile(observed,.25))
                std=float(np.std(observed))
                scale.append(iqr if iqr>1e-12 else std if std>1e-12 else 1.)
                lo.append(float(np.quantile(observed,self.lower_quantile)))
                hi.append(float(np.quantile(observed,self.upper_quantile)))
            else:
                med.append(0.);scale.append(1.);lo.append(0.);hi.append(0.)
        self.median,self.scale,self.low,self.high=map(np.asarray,(med,scale,lo,hi))
        self.all_missing=np.asarray(missing)
        return self

    def transform(self,x):
        a=_array(x)
        if a.shape[1]!=self.n_features:raise ValueError('Feature count changed')
        if self.kind=='asinh':return np.arcsinh((a-self.median)/self.scale)
        if self.kind=='winsor':return np.clip(a,self.low,self.high)
        return a.copy()

    def inverse(self,z):
        z=_array(z)
        if z.shape[1]!=self.n_features:raise ValueError('Feature count changed')
        if self.kind=='winsor':raise ValueError('Clipping has no unique inverse')
        with np.errstate(over='raise',invalid='raise'):
            value=np.sinh(z)*self.scale+self.median if self.kind=='asinh' else z.copy()
        if not np.isfinite(value).all():raise ValueError('Inverse output must be finite')
        return value

    def audit(self):
        return {'kind':self.kind,'n_train':self.n_train,'median':self.median.tolist(),
                'scale':self.scale.tolist(),'low':self.low.tolist(),'high':self.high.tolist(),
                'all_missing_columns':np.flatnonzero(self.all_missing).tolist(),
                'scope':'Training-only stored-coordinate transform; no physical-unit guarantee.'}


class OODGuard:
    """Proper-X-only diagnostic abstention, not a calibrated probability."""
    def __init__(self,quantile=.99):
        if not 0<quantile<=1:raise ValueError('Invalid OOD quantile')
        self.quantile=quantile

    def fit(self,x):
        self.transformer=RobustTransform('asinh').fit(x)
        z=self.transformer.transform(x)
        z=np.where(np.isfinite(z),z,0.)
        self.center=z.mean(axis=0)
        sd=z.std(axis=0)
        self.scale=np.where(sd>1e-12,sd,1.)
        self.threshold=float(np.quantile(self._score_z(z),self.quantile))
        return self

    def _score_z(self,z):
        return np.max(np.abs((z-self.center)/self.scale),axis=1)

    def score(self,x):
        z=self.transformer.transform(x)
        return self._score_z(np.where(np.isfinite(z),z,0.))

    def is_ood(self,x):return self.score(x)>self.threshold

    def audit(self):
        return {'quantile':self.quantile,'threshold':self.threshold,
                'center':self.center.tolist(),'scale':self.scale.tolist(),
                'transform':self.transformer.audit(),'fit_scope':'proper X only',
                'probabilistic_coverage_guarantee':False}


def build_generation_roles(data,protocol):
    """Style-stratified role allocation, disjoint with sparse support visible."""
    styles=np.asarray(data['styles'],str)
    spec=protocol['q3']
    plan=[]
    for split in range(spec['splits']):
        role={'split':split,'afit':[],'acal':[],'b':[],'c':[]}
        for si,style in enumerate(np.unique(styles)):
            ix=np.flatnonzero(styles==style)
            ix=np.random.RandomState(spec['seed']+1000*split+si).permutation(ix)
            if len(ix)<4:
                for key,index in zip(('afit','acal','b','c'),ix):role[key].append(int(index))
            else:
                counts=[max(1,int(np.floor(len(ix)*spec[key]))) for key in
                        ('cal_fraction','recognizer_fraction','holdout_fraction')]
                na=len(ix)-sum(counts)
                bounds=np.cumsum([0,na]+counts)
                for k,a,b in zip(('afit','acal','b','c'),bounds[:-1],bounds[1:]):
                    role[k].extend(ix[a:b].tolist())
        for key in ('afit','acal','b','c'):role[key]=np.array(role[key],dtype=int)
        all_rows=np.concatenate([role[k] for k in ('afit','acal','b','c')])
        if sorted(all_rows.tolist())!=list(range(len(styles))):raise ValueError('Q3 role partition error')
        plan.append(role)
    return plan
