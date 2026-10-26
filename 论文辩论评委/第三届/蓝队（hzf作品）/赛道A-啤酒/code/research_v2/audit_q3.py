#!/usr/bin/python3
"""Independent Q3 generators, distribution metrics, native constraints and Pareto.
Never imports q3_research/q3_diagnostics or their validation functions.
"""
import hashlib
import json
import warnings
from collections import Counter
import numpy as np
import pandas as pd
from scipy import linalg
from scipy.special import ndtri,softmax
from scipy.stats import rankdata
from scipy.spatial.distance import pdist
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.model_selection import KFold
from audit_common import OUT,SEED,PROTOCOL,inputs,verify_manifest,distance,energy,dump

CONFIGS=PROTOCOL['q3']['configs']
TARGETS=['Tripel','Kriek','Lambic']
DEFECTS=['DMS','X2.3.butanedione','X4VG','X.E..2.nonenal','acetaldehyde','DES','H2S','MeSH','SO2.mg.L.']
AGG=['kcalperc','esters_sum','aroma_hops_sum','acids_sum','sulfur_sum']
LEGACY={'main':(2.,False,.65),'no_mean_shrink':(0.,False,.65),'strong_shrink':(10.,False,.65),'diagonal':(2.,True,.65),'low_temperature':(2.,False,.35),'full_temperature':(2.,False,1.)}


class Numeric:
    def __init__(self):self.routes={};self.cov_error=0.;self.shrink_error=0.;self.ridge_coef_error=0.;self.ridge_prediction_error=0.
    def product(self,left,right,route):
        a,b=np.asarray(left,float),np.asarray(right,float);vector=b.ndim==1
        if vector:b=b[:,None]
        with warnings.catch_warnings(record=True) as events:
            warnings.simplefilter('always');native=a@b
        explicit=np.einsum('ij,jk->ik',a,b,optimize=False)
        blas=linalg.blas.dgemm(1.,a,b)
        r=self.routes.setdefault(route,dict(calls=0,warning_count=0,warning_messages={},max_numpy_einsum_error=0.,max_blas_einsum_error=0.,all_close=True,max_operand_product_bound=0.,trigger_examples=[]))
        r['calls']+=1;r['warning_count']+=len(events)
        for event in events:
            message=str(event.message);r['warning_messages'][message]=r['warning_messages'].get(message,0)+1
        r['max_numpy_einsum_error']=max(r['max_numpy_einsum_error'],float(np.max(abs(native-explicit))))
        r['max_blas_einsum_error']=max(r['max_blas_einsum_error'],float(np.max(abs(blas-explicit))))
        r['all_close'] &= bool(np.allclose(native,explicit,rtol=1e-9,atol=1e-11) and np.allclose(blas,explicit,rtol=1e-9,atol=1e-11))
        r['max_operand_product_bound']=max(r['max_operand_product_bound'],float(a.shape[1]*abs(a).max()*abs(b).max()))
        if events and len(r['trigger_examples'])<3:r['trigger_examples'].append(dict(left_shape=a.shape,right_shape=b.shape,max_abs_left=float(abs(a).max()),max_abs_right=float(abs(b).max()),messages=[str(w.message) for w in events]))
        return explicit[:,0] if vector else explicit
    def covariance(self,residual):
        lw=LedoitWolf().fit(residual);a=residual-residual.mean(0);n,p=a.shape
        cross=self.product(a.T,a,'LedoitWolf_XtX')/n
        cross2=self.product((a*a).T,a*a,'LedoitWolf_X2tX2')
        trace=np.diag(cross);mu=trace.mean();delta0=np.sum(cross*cross)
        beta=min((cross2.sum()/n-delta0)/(p*n),(delta0-2*mu*trace.sum()+p*mu*mu)/p)
        delta=(delta0-2*mu*trace.sum()+p*mu*mu)/p
        shrink=0. if beta==0 else beta/delta
        explicit=(1-shrink)*cross+shrink*mu*np.eye(p)
        self.cov_error=max(self.cov_error,float(abs(explicit-lw.covariance_).max()))
        self.shrink_error=max(self.shrink_error,float(abs(shrink-lw.shrinkage_)))
        return lw.covariance_
    def ridge_predict(self,reg,x):
        stable=self.product(x,reg.coef_,'Ridge_prediction')+reg.intercept_
        native=reg.predict(x);self.ridge_prediction_error=max(self.ridge_prediction_error,float(abs(native-stable).max()))
        return stable
    def classifier(self,clf,x):
        scores=self.product(x,clf.coef_.T,'Logistic_scores')+clf.intercept_
        return clf.classes_[scores.argmax(1)],softmax(scores,axis=1)


class Transform:
    def __init__(self,columns,audit):self.columns=list(columns);self.raw=audit.set_index('feature').loc[self.columns,'storage_transform'].eq('identity').to_numpy()
    def fit(self,x):
        a=np.asarray(x,float);self.median=np.nanmedian(a,axis=0)
        self.raw_scale=np.array([np.nanmedian(v[v>0]) if np.any(v>0) else 1. for v in a[:,self.raw].T])
        w=self.work(a);self.center=w.mean(0);self.scale=w.std(0,ddof=1);self.scale=np.where(self.scale>1e-8,self.scale,1.)
        z=(w-self.center)/self.scale;self.low=z.min(0);self.high=z.max(0)
        return self
    def work(self,x):
        a=np.asarray(x,float).copy();a=np.where(np.isfinite(a),a,self.median);a[:,self.raw]=np.log1p(np.maximum(a[:,self.raw],0)/self.raw_scale)
        return a
    def transform(self,x):return (self.work(x)-self.center)/self.scale
    def inverse(self,z):
        a=np.asarray(z)*self.scale+self.center;a[:,self.raw]=np.expm1(a[:,self.raw])*self.raw_scale
        return a


class Generator(Transform):
    def __init__(self,columns,audit,numeric,config='main'):
        super().__init__(columns,audit);self.numeric=numeric;self.config=config;self.kappa,self.diagonal,self.temp=LEGACY.get(config,(2.,False,.65))
    def fit(self,x,style):
        super().fit(x);self.native=np.asarray(x,float);self.style=np.asarray(style);self.classes=np.unique(self.style)
        self.z=self.transform(x);self.residual=self.z.copy();self.means={};self.counts={}
        for s in self.classes:
            ix=self.style==s;n=int(ix.sum());self.counts[s]=n;mu=self.z[ix].mean(0);self.means[s]=n/(n+self.kappa)*mu;self.residual[ix]-=mu
        cov=self.numeric.covariance(self.residual)
        if self.diagonal:cov=np.diag(np.diag(cov))
        self.cov=cov+1e-6*np.eye(len(self.columns));self.chol=np.linalg.cholesky(self.cov)
        if self.config=='factor_gaussian_rank8':
            _,singular,vt=np.linalg.svd(self.residual,full_matrices=False);self.rank=min(8,int((singular>1e-10).sum()))
            self.loadings=vt[:self.rank].T*(singular[:self.rank]/np.sqrt(len(x)-1));self.noise=np.sqrt(np.maximum(np.var(self.residual,axis=0,ddof=1)-(self.loadings**2).sum(1),1e-6))
        if self.config=='gaussian_copula':
            latent=np.column_stack([ndtri((rankdata(v,method='average')-.5)/len(x)) for v in self.z.T]);self.knots=[];self.values=[];r=latent.copy();self.latent_means={}
            for j in range(len(self.columns)):
                knots,ix=np.unique(latent[:,j],return_index=True);self.knots.append(knots);self.values.append(self.z[ix,j])
            for s in self.classes:
                ix=self.style==s;mu=latent[ix].mean(0);self.latent_means[s]=ix.sum()/(ix.sum()+2.)*mu;r[ix]-=mu
            self.latent_chol=np.linalg.cholesky(self.numeric.covariance(r)+1e-6*np.eye(len(self.columns)))
        return self
    def sample(self,s,n,rng):
        p=len(self.columns)
        if self.config=='style_bootstrap':return self.native[rng.choice(np.flatnonzero(self.style==s),n,replace=True)],0.
        if self.config=='shared_residual_bootstrap':z=self.means[s]+self.residual[rng.randint(len(self.residual),size=n)]
        elif self.config=='factor_gaussian_rank8':z=self.means[s]+self.temp*(self.numeric.product(rng.normal(size=(n,self.rank)),self.loadings.T,'Factor_generation')+rng.normal(size=(n,p))*self.noise)
        elif self.config=='gaussian_copula':
            q=self.latent_means[s]+self.temp*self.numeric.product(rng.normal(size=(n,p)),self.latent_chol.T,'Copula_generation')
            clipped=float(np.column_stack([(q[:,j]<k[0])|(q[:,j]>k[-1]) for j,k in enumerate(self.knots)]).mean())
            z=np.column_stack([np.interp(q[:,j],self.knots[j],self.values[j]) for j in range(p)])
            return self.inverse(z),clipped
        else:z=self.means[s]+self.temp*self.numeric.product(rng.normal(size=(n,p)),self.chol.T,'Gaussian_generation')
        clipped=float(((z<self.low)|(z>self.high)).mean());return self.inverse(np.clip(z,self.low,self.high)),clipped


def corr(a):
    a=a-a.mean(0);cov=np.einsum('ij,ik->jk',a,a,optimize=False);den=np.sqrt(np.outer(np.diag(cov),np.diag(cov)))
    return np.divide(cov,den,out=np.full_like(cov,np.nan),where=den>1e-15)


class Aggregate:
    def __init__(self,a,features,audit,split,numeric):
        self.predictors=[f for f in features if f not in AGG];self.numeric=numeric;self.oof=np.full((len(a),5),np.nan)
        for tr,te in KFold(3,shuffle=True,random_state=SEED+30000+split).split(a):
            trans=Transform(self.predictors,audit).fit(a.iloc[tr][self.predictors]);xt=trans.transform(a.iloc[tr][self.predictors]);xv=trans.transform(a.iloc[te][self.predictors])
            for j,f in enumerate(AGG):
                reg,mu,sd=self.fit_ridge(xt,a.iloc[tr][f].to_numpy(float));self.oof[te,j]=numeric.ridge_predict(reg,xv)*sd+mu
        truth=a[AGG].to_numpy(float);self.band=np.nanquantile(abs(self.oof-truth),.9,axis=0);self.sd=np.nanstd(truth,axis=0,ddof=1);self.sd=np.where(self.sd>1e-10,self.sd,1.)
        self.trans=Transform(self.predictors,audit).fit(a[self.predictors]);xt=self.trans.transform(a[self.predictors]);self.models=[self.fit_ridge(xt,a[f].to_numpy(float)) for f in AGG]
    def fit_ridge(self,xt,y):
        keep=np.isfinite(y);target=y[keep];mu=target.mean();sd=target.std(ddof=1);sd=sd if sd>1e-10 else 1.;target=(target-mu)/sd;xx=xt[keep]
        reg=Ridge(alpha=10.,solver='svd').fit(xx,target)
        mean=xx.mean(0);centered=xx-mean;gram=np.einsum('ij,kj->ik',centered,centered,optimize=False)
        dual=linalg.solve(gram+10*np.eye(len(xx)),target-target.mean(),assume_a='pos');coef=np.einsum('ij,i->j',centered,dual,optimize=False)
        self.numeric.ridge_coef_error=max(self.numeric.ridge_coef_error,float(abs(coef-reg.coef_).max()))
        return reg,mu,sd
    def summarize(self,frame,split,role,config='',style='all'):
        values=np.asarray(frame[AGG],float);xt=self.trans.transform(frame[self.predictors]);rows=[]
        for j,(reg,mu,sd) in enumerate(self.models):
            pred=self.numeric.ridge_predict(reg,xt)*sd+mu;keep=np.isfinite(values[:,j]);res=abs(values[keep,j]-pred[keep])
            rows.append(dict(split=split,role=role,config=config,style=style,feature=AGG[j],n_observed=int(keep.sum()),mean_abs_residual=float(res.mean()) if len(res) else np.nan,mean_abs_standardized_residual=float(res.mean()/self.sd[j]) if len(res) else np.nan,outside_A_inner90_fraction=float((res>self.band[j]).mean()) if len(res) else np.nan,A_inner_abs_residual_band90=self.band[j]))
        return rows


def run(c):
    from audit_q3_checks import run_impl
    return run_impl(c)
