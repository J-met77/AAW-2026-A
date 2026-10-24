# -*- coding: utf-8 -*-
# 问题3预验证：风格条件生成可行性原型（收缩协方差高斯 vs copula）+ 缺陷化合物 OAV 基线
import pandas as pd, numpy as np
from statistics import NormalDist

P = r'C:\Users\21732\Desktop\mathorcup正赛\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\2026年第七届MathorCup数学应用挑战赛—大数据竞赛初赛赛题\附件' + '\\'
df1 = pd.read_csv(P+'1.csv', encoding='utf-8', low_memory=False)
cal = pd.read_excel(P+'8.xlsx', sheet_name='Calibrated chemical dataset')

meta = ['beer','beer_id','tasting_category_fine']
feats = [c for c in df1.columns if c not in meta]
X = df1[feats].apply(pd.to_numeric, errors='coerce')
print('特征列:', len(feats), '| 含NaN列数:', (X.isna().sum()>0).sum(), '| NaN总数:', int(X.isna().sum().sum()))

# 全局中位数/IQR（用于距离尺度）
gmed = X.median(); gq = (X.quantile(0.75)-X.quantile(0.25)).replace(0, 1e-9)

def style_matrix(style):
    idx = df1['tasting_category_fine']==style
    S = X[idx].copy()
    smed = S.median()
    imp = smed.where(smed.notna(), gmed)
    return S.fillna(imp).values, S.columns.tolist()

def nn_metrics(real, synth, ref=None):
    """real: n×p, synth: m×p（同尺度）"""
    R = (real - gmed.values)/gq.values
    Sy = (synth - gmed.values)/gq.values
    ref = R if ref is None else ref
    d = lambda A,B: np.sqrt(((A[:,None,:]-B[None,:,:])**2).sum(-1))
    # 真实 LOO 最近邻
    dd = d(R,R)+np.eye(len(R))*1e9
    d_real = dd.min(1)
    d_syn = d(Sy, R).min(1)
    return np.median(d_syn)/np.median(d_real), np.percentile(d_syn,90)/np.median(d_real)

rng = np.random.default_rng(42)
ND = NormalDist()
def phi(z): return np.array([ND.cdf(v) for v in np.atleast_1d(z)])
def phi_inv(u): return np.array([ND.inv_cdf(v) for v in np.atleast_1d(z_)])

for style in ['Tripel','Lambic']:
    S, cols = style_matrix(style)
    n, p = S.shape
    mu = S.mean(0)
    C = np.cov(S, rowvar=False)
    ev = np.linalg.eigvalsh(C)
    print(f'\n===== {style}: n={n}, p={p} | 经验协方差秩={np.linalg.matrix_rank(C)} | top5特征值占比={np.round(ev[::-1][:5]/ev.sum(),3)}')
    for lam in [0.3, 0.5, 0.7]:
        Sig = (1-lam)*C + lam*np.diag(np.diag(C))
        synth = rng.multivariate_normal(mu, Sig, size=n, method='eigh')
        r50, r90 = nn_metrics(S, synth)
        # 边际检查：3个代表化合物
        j = [cols.index(c) for c in ['ethyl_acetate','linalool','DMS']]
        mq = []
        for c in ['ethyl_acetate','linalool','DMS']:
            k = cols.index(c)
            real_q = np.percentile(S[:,k],[10,50,90]); syn_q = np.percentile(synth[:,k],[10,50,90])
            mq.append(f'{c}: real{np.round(real_q,2)} syn{np.round(syn_q,2)}')
        print(f'λ={lam}: NN比(中位)={r50:.2f} (90分位)={r90:.2f} | ' + ' ; '.join(mq))
    # Gaussian copula（λ=0.5）：秩→正态得分→收缩相关→采样→经验CDF反变换
    lam = 0.5
    Rk = np.apply_along_axis(lambda v: pd.Series(v).rank().values, 0, S)
    Z = np.vectorize(ND.inv_cdf)((Rk-0.5)/n)
    Cz = np.cov(Z, rowvar=False)
    Czs = (1-lam)*Cz + lam*np.diag(np.diag(Cz))
    Zs = rng.multivariate_normal(np.zeros(p), Czs, size=n, method='eigh')
    U = np.clip(np.vectorize(ND.cdf)(Zs), 0.5/n, 1-0.5/n)
    synth_c = np.empty_like(U)
    for k in range(p):
        sorted_col = np.sort(S[:,k])
        synth_c[:,k] = np.quantile(sorted_col, U[:,k])
    r50, r90 = nn_metrics(S, synth_c)
    mq = []
    for c in ['ethyl_acetate','linalool','DMS']:
        k = cols.index(c)
        mq.append(f'{c}: real{np.round(np.percentile(S[:,k],[10,50,90]),2)} syn{np.round(np.percentile(synth_c[:,k],[10,50,90]),2)}')
    print(f'copula(λ=0.5): NN比(中位)={r50:.2f} (90分位)={r90:.2f} | ' + ' ; '.join(mq))

# ===== OAV 基线 =====
print('\n===== 缺陷/酸类 OAV 基线（按风格） =====')
style_of = df1['tasting_category_fine'].values
def oav_table(vals, thr, name):
    oav = vals/thr
    out = []
    for st in ['Tripel','Lambic','Kriek','Pils/Lager','Blond']:
        m = oav[style_of==st]
        out.append(f'{st}:{np.median(m):.2f}/{(m>1).mean()*100:.0f}%>1')
    print(f'{name:22s} ' + ' | '.join(out))

oav_table(pd.to_numeric(cal['DMS'],errors='coerce').values, 17.25, 'DMS(μg/L,/17.25)')
oav_table(pd.to_numeric(df1['X2.3.butanedione'],errors='coerce').values, 0.29925, 'diacetyl(mg/L解读)')
oav_table(pd.to_numeric(df1['X2.3.butanedione'],errors='coerce').values/1000, 0.29925, 'diacetyl(μg/L解读)')
oav_table(pd.to_numeric(cal['X4VG'],errors='coerce').values, 0.206, '4VG(mg/L,/0.206)')
oav_table(pd.to_numeric(df1['X.E..2.nonenal'],errors='coerce').values, 0.05, 't2n(μg/L,/0.05文献)')
oav_table(10**pd.to_numeric(df1['lactic_acid.mg.L.'],errors='coerce'), 416.67, 'lactic(mg/L,/416.7)')
oav_table(pd.to_numeric(df1['acetic_acid.g.L.'],errors='coerce').values*10**0 if False else 10**pd.to_numeric(df1['acetic_acid.g.L.'],errors='coerce'), 0.14025, 'acetic(g/L,/0.14)')
print('\nisovaleric 相关列:', [c for c in df1.columns if 'isovaleric' in c.lower() or 'butyric' in c.lower() or 'valeric' in c.lower()])
