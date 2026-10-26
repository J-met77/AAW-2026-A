#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Frozen Q2 v2 exploratory reanalysis. Python 3.9; local read-only inputs.

Only code/research_v2/q2* and output/research_v2/q2/ belong to this line.
No official GBM/SHAP sheets, Q1 predictions, network-based outcome screening,
external data uploads, package installs, or modifications of legacy artifacts.
"""
import os
for _key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[_key] = '1'

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy import linalg, stats
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform
import sklearn
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import r2_score
from threadpoolctl import threadpool_limits, threadpool_info
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[3]
TRACK = ROOT / '赛道A-啤酒'
CODE = TRACK / 'code' / 'research_v2'
OUT = TRACK / 'output' / 'research_v2' / 'q2'
OLD = TRACK / 'output' / 'q2'
EVIDENCE = TRACK / 'output' / 'research_v2' / 'evidence'
DATA = ROOT / '题目' / '初赛赛题' / '赛道A' / '附件'
PROTOCOL = CODE / 'protocol.json'
EXPECTED_PROTOCOL = '640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
SEED = 20261023
METHODS = ['style_rank_correlation', 'style_rank_ridge', 'consensus']
SCHEMES = ['style_stratified', 'ordinary_pairs']
THRESHOLDS = [0.6, 0.7, 0.8]
REVIEW_URL = 'https://www.mdpi.com/2304-8158/14/24/4287'
ARTICLE_URL = 'https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/'
PUBLIC_METADATA = 'https://zenodo.org/records/10653704'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(frame, filename):
    path = OUT / filename
    # Fixed gzip mtime avoids needless compression-only replay differences.
    comp = {'method': 'gzip', 'mtime': 0} if str(filename).endswith('.gz') else None
    frame.to_csv(path, index=False, encoding='utf-8-sig', compression=comp)


def dump(obj, filename):
    (OUT / filename).write_text(json.dumps(obj, ensure_ascii=False, indent=2,
                                         allow_nan=False) + '\n', encoding='utf-8')


def dot(a, b):
    # scipy BLAS avoids NumPy/Accelerate spurious FP-status warnings observed in v1.
    z = linalg.blas.dgemm(alpha=1.0, a=np.asarray(a, dtype=float),
                         b=np.asarray(b, dtype=float))
    assert np.isfinite(z).all()
    return z


def rankz(a):
    a = np.asarray(a, dtype=float)
    med = np.nanmedian(a, axis=0)
    assert np.isfinite(med).all(), 'All-missing resample column; stop, do not drop it'
    filled = np.where(np.isnan(a), med, a)
    z = stats.rankdata(filled, method='average', axis=0)
    z -= z.mean(axis=0)
    sd = np.sqrt(np.mean(z * z, axis=0))
    return z / np.where(sd > 1e-12, sd, 1.0)


def residualize(a, styles):
    z = a.copy()
    for style in np.unique(styles):
        ix = np.flatnonzero(styles == style)
        z[ix] -= z[ix].mean(axis=0)
    return z


def ranks_desc(a):
    return np.argsort(np.argsort(-a, axis=0, kind='stable'), axis=0,
                     kind='stable') + 1


def top3(a):
    return np.argsort(-a, axis=0, kind='stable')[:3]


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b)


def fit(X, Y, styles):
    """Full resample fit: median, ranks, style projection, ridge, all-p ranking.

    Ridge uses residuals of original rank-z variables without a second scaling:
    min ||M_style rankz(Y) - M_style rankz(X) B||^2 + 25 ||B||^2.
    Correlation additionally divides by residual L2 norms. Both signs retained.
    """
    x, y = rankz(X), rankz(Y)
    xr, yr = residualize(x, styles), residualize(y, styles)
    nx, ny = np.sqrt((xr * xr).sum(0)), np.sqrt((yr * yr).sum(0))
    denominator = nx[:, None] * ny[None, :]
    cross = dot(xr.T, yr)
    adjusted = np.divide(cross, denominator, out=np.zeros_like(cross),
                         where=denominator > 1e-12)
    beta = linalg.cho_solve(linalg.cho_factor(dot(xr.T, xr) + 25 * np.eye(X.shape[1])), cross)
    marginal = dot(x.T, y) / len(x)
    C = np.clip(dot(x.T, x) / len(x), -1, 1)
    np.fill_diagonal(C, 1)
    rank_corr, rank_ridge = ranks_desc(np.abs(adjusted)), ranks_desc(np.abs(beta))
    meanrank = (rank_corr + rank_ridge) / 2.0
    scores = [np.abs(adjusted), np.abs(beta), -meanrank]
    return dict(adjusted=adjusted, beta=beta, marginal=marginal, correlation=C,
                meanrank=meanrank, scores=scores, tops=np.asarray([top3(a) for a in scores]),
                ranks=np.asarray([ranks_desc(a) for a in scores]),
                zero_residual_X=(nx <= 1e-12), zero_residual_Y=(ny <= 1e-12),
                xr=xr, yr=yr)


def cluster(C, threshold):
    distance = np.clip(1.0 - np.abs(C), 0.0, 1.0)
    np.fill_diagonal(distance, 0)
    z = linkage(squareform(distance, checks=False), method='complete')
    raw_labels = fcluster(z, t=1.0-threshold, criterion='distance')
    # Deterministic reference IDs follow first feature position, not scipy labels.
    groups = [np.flatnonzero(raw_labels == k) for k in np.unique(raw_labels)]
    groups.sort(key=lambda g: int(g[0]))
    labels = np.zeros(len(C), dtype=np.int16)
    for g, indices in enumerate(groups):
        labels[indices] = g
        if len(indices) > 1:
            assert np.min(np.abs(C[np.ix_(indices, indices)])) >= threshold - 1e-10
    return labels, groups


def group_id(threshold, g):
    return 'G%02d_%03d' % (round(threshold*100), g+1)


def match_groups(reference, rebuilt):
    # Directional best Jaccard, all ties reported; not one-to-one matching.
    R = np.zeros((len(reference), sum(map(len, reference))), dtype=int)
    B = np.zeros((len(rebuilt), R.shape[1]), dtype=int)
    for k, members in enumerate(reference): R[k, members] = 1
    for k, members in enumerate(rebuilt): B[k, members] = 1
    overlap = R @ B.T
    union = R.sum(1)[:, None] + B.sum(1)[None, :] - overlap
    J = overlap / union
    best = np.argmax(J, axis=1)
    return best, J, overlap


def wilson(counts, B):
    phat = np.asarray(counts) / B
    den = 1 + 1.96**2 / B
    center = (phat + 1.96**2/(2*B)) / den
    half = 1.96 * np.sqrt(phat*(1-phat)/B + 1.96**2/(4*B*B)) / den
    return center-half, center+half


def load_inputs():
    assert sha(PROTOCOL) == EXPECTED_PROTOCOL, 'Frozen protocol fingerprint changed'
    protocol = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    score_gate = json.loads((EVIDENCE/'score_identification_gate.json').read_text(encoding='utf-8'))
    assert score_gate['original_0_6_identified'] is False
    raw, yraw = pd.read_csv(DATA/'1.csv'), pd.read_csv(DATA/'4.csv')
    mapping = pd.read_csv(OLD/'feature_mapping.csv').fillna('')
    assert mapping.feature.tolist() == raw.columns[3:].tolist()
    assert raw.beer.is_unique and yraw.beer.is_unique
    yraw = yraw.set_index('beer').loc[raw.beer].reset_index()
    assert (raw.tasting_category_fine == yraw.tasting_category_fine).all()
    candidates = mapping[mapping.feature_type == 'individual_compound'].copy().reset_index(drop=True)
    names, targets = candidates.feature.tolist(), yraw.columns[3:].tolist()
    assert len(names) == 217 and len(targets) == 50 and len(raw) == 250
    X, Y = raw[names].to_numpy(float), yraw[targets].to_numpy(float)
    assert np.isfinite(Y).all()
    styles = raw.tasting_category_fine.astype(str).to_numpy()
    folds = pd.read_csv(TRACK/'output'/'q1'/'cv_folds.csv')
    assert folds.beer.is_unique and len(folds) == len(raw)
    folds = folds.set_index('beer').loc[raw.beer].reset_index()
    assert sorted(folds.outer_fold.unique()) == [1, 2, 3, 4, 5]
    return protocol, raw, mapping, candidates, names, targets, X, Y, styles, folds


def chemical_sources():
    # Sources were fetched/read on 2026-10-23; numerical thresholds deliberately
    # not imported from this review, whose ranges differ by matrix and method.
    claims = [
        ('C01', 'X2.3.butanedione', ['diacetyl'], '2.4 Buttery',
         'Diacetyl (2,3-butanedione) imparts buttery or butterscotch aroma.'),
        ('C02', 'DMS', ['dms'], '2.7 Cooked Vegetable',
         'DMS is described as sweetcorn/cooked vegetable; style and matrix affect perception.'),
        ('C03', 'X4VG', ['X4vg', 'clove'], '2.21 Spicy, Clove',
         '4-vinylguaiacol can impart clove/spicy notes; it is style-dependent.'),
        ('C04', 'eugenol', ['clove'], '2.21 Spicy, Clove',
         'Eugenol has clove and other odour descriptors; it is not uniquely clove.'),
        ('C05', 'X.E..2.nonenal', ['t2n'], '2.16 Oxidised',
         'trans-2-nonenal is associated with cardboard/papery beer staling notes.'),
        ('C06', 'isopentyl_acetate', ['A_esters_isoaa', 'F_esters_isoaa'], '2.8 Estery, Fruity',
         'Isoamyl acetate has banana/fruity descriptors; interactions and thresholds matter.'),
        ('C07', 'ethyl_acetate', ['A_esters_ethac', 'F_esters_ethac'], '2.19 Solvent-like; 2.6 Cidery',
         'Ethyl acetate can have solvent-like character at high concentration and fruity notes at lower concentration.'),
        ('C08', 'phenethyl_acetate', ['A_esters_flower', 'F_esters_flower'], '2.8 Estery, Fruity',
         'Phenylethyl acetate imparts rose/floral/fruity notes; it is not the same molecule as ethyl phenylacetate.'),
        ('C09', 'phenethyl_alcohol', ['A_esters_flower', 'F_esters_flower'], '2.2 Alcoholic',
         '2-phenylethyl alcohol is described as sweet/rose-like; not an ester.'),
        ('C10', 'linalool', ['A_hops_all', 'F_hops_all', 'A_hops_citrus', 'F_hops_citrus'], '2.10 Hoppy',
         'Linalool is among hop aroma compounds with floral/citrus descriptors.'),
        ('C11', 'geraniol', ['A_hops_all', 'F_hops_all'], '2.10 Hoppy',
         'Geraniol is among hop aroma compounds with floral/rose descriptors.'),
        ('C12', 'lactic_acid.mg.L.', ['lactic', 'acidity'], '2.20 Sour Milk, Lactic, Acetic',
         'Lactic acid is associated with lactic/sour character; sour styles differ.'),
        ('C13', 'acetic_acid.g.L.', ['acetic', 'acidity'], '2.20 Sour Milk, Lactic, Acetic',
         'Acetic acid is associated with acetic/sour character; no universal defect designation.'),
        ('C14', 'ethanol..v.v.', ['alcohol'], '2.2 Alcoholic',
         'Ethanol and higher alcohols contribute alcoholic character.'),
    ]
    rows = [dict(source_id=i, feature=f, targets=ts, locator=loc, claim=claim,
                 source_url=REVIEW_URL, accessed='2026-10-23', evidence_type='external_review_not_this_dataset_validation',
                 boundary='Descriptor-level plausibility only; no concentration/OAV, sign, causality or unique-attribution claim.')
            for i, f, ts, loc, claim in claims]
    rows += [dict(source_id='C15', feature='ethanol..v.v.', targets=['body'], locator='Results / Tasting panel assessments of specific flavors correlate with chemical composition',
                  claim='The original study reports ethanol and glycerol associations with perceived body; this is the SAME dataset, not external replication.',
                  source_url=ARTICLE_URL+'#Sec5', accessed='2026-10-23', evidence_type='same_dataset_descriptive_context',
                  boundary='Not independent confirmation; ethanol need not uniquely explain body.'),
             dict(source_id='C16', feature='CO2.PSI.', targets=['co2'], locator='Chemical dataset / Sample preparation',
                  claim='The original assay measures pressure to calculate CO2; chemical identity matches carbonation but pressure is not sensory intensity.',
                  source_url=ARTICLE_URL+'#Sec14', accessed='2026-10-23', evidence_type='same_study_assay_identity',
                  boundary='Measurement identity, not an independent sensory validation or dose-response estimate.')]
    return rows


def chemistry_label(target, feature, sources, origin):
    matching = [s for s in sources if s['feature'] == feature and target in s['targets']]
    if matching:
        return ('descriptor_level_plausible_not_proven', ' | '.join(s['source_id'] for s in matching),
                ' | '.join(dict.fromkeys(s['source_url'] for s in matching)),
                ' | '.join(s['claim'] for s in matching))
    if 'hops' in target and origin == 'Hops':
        return ('origin_family_only_not_single_molecule_evidence', '', ARTICLE_URL+'#Sec3',
                'Hop origin is family-level context only; this molecule/descriptor attribution is unverified.')
    if 'malt' in target and origin == 'Malt':
        return ('origin_family_only_not_single_molecule_evidence', '', ARTICLE_URL+'#Sec3',
                'Malt origin is family-level context only; not evidence this molecule directly generates this attribute.')
    return ('proxy_or_unverified', '', '',
            'Statistical candidate only; no source-verified direct chemical explanation for this exact pair.')


def bootstrap(X, Y, styles, reference, targets, names, B):
    p, t = X.shape[1], Y.shape[1]
    counts = np.zeros((2, 3, p, t), dtype=np.int32)
    positive = np.zeros((2, 2, p, t), dtype=np.int32)
    indices = np.zeros((2, B, len(X)), dtype=np.int16)
    chosen = np.zeros((2, B, 3, 3, t), dtype=np.int16)
    boot_labels = np.zeros((2, B, 3, p), dtype=np.int16)
    fixed_group_counts, matched_group_counts = {}, {}
    for si in range(2):
        for hi, h in enumerate(THRESHOLDS):
            shape = (3, len(reference[h][1]), t)
            fixed_group_counts[si, hi] = np.zeros(shape, dtype=np.int32)
            matched_group_counts[si, hi] = np.zeros(shape, dtype=np.int32)
    selection_rows, match_rows, agreement = [], [], []
    base = fit(X, Y, styles)
    style_indices = [np.flatnonzero(styles == s) for s in np.unique(styles)]
    zero_diagnostics = []
    for si, scheme in enumerate(SCHEMES):
        # Independent deterministic streams; exact seed mapping recorded in manifest.
        rng = np.random.default_rng(SEED + si)
        for b in range(B):
            ix = np.concatenate([rng.choice(g, size=len(g), replace=True) for g in style_indices]) if si == 0 else rng.integers(0, len(X), size=len(X))
            indices[si, b] = ix
            model = fit(X[ix], Y[ix], styles[ix])
            chosen[si, b] = model['tops']
            positive[si, 0] += model['adjusted'] > 0
            positive[si, 1] += model['beta'] > 0
            zero_diagnostics.append((scheme, b, int(model['zero_residual_X'].sum()), int(model['zero_residual_Y'].sum()), len(np.unique(styles[ix]))))
            selected_masks = np.zeros((3, p, t), dtype=bool)
            for m, method in enumerate(METHODS):
                for ti, target in enumerate(targets):
                    ff = model['tops'][m, :, ti]
                    counts[si, m, ff, ti] += 1
                    selected_masks[m, ff, ti] = True
                    for rank, f in enumerate(ff, 1):
                        selection_rows.append((scheme, b, method, target, rank, names[f]))
            for ti, target in enumerate(targets):
                agreement.append((scheme, b, target,
                                  jaccard(model['tops'][0, :, ti], model['tops'][1, :, ti]),
                                  jaccard(model['tops'][2, :, ti], base['tops'][2, :, ti])))
            for hi, h in enumerate(THRESHOLDS):
                rebuilt_labels, rebuilt = cluster(model['correlation'], h)
                boot_labels[si, b, hi] = rebuilt_labels
                reference_groups = reference[h][1]
                best, J, overlaps = match_groups(reference_groups, rebuilt)
                reverse = np.argmax(J, axis=0)
                for g, members in enumerate(reference_groups):
                    bg = int(best[g]); local_members = rebuilt[bg]
                    fixed_group_counts[si, hi][:, g] += selected_masks[:, members].any(axis=1)
                    matched_group_counts[si, hi][:, g] += selected_masks[:, local_members].any(axis=1)
                    match_rows.append((scheme, b, h, group_id(h, g), bg,
                                       len(members), len(local_members), int(overlaps[g, bg]),
                                       float(J[g, bg]), int(np.isclose(J[g], J[g, bg], atol=1e-12).sum()),
                                       int((overlaps[g] > 0).sum()), int((overlaps[:, bg] > 0).sum()),
                                       bool(reverse[bg] == g), bool(J[g, bg] == 1.0)))
            if (b+1) % 25 == 0:
                print('%s bootstrap %d/%d' % (scheme, b+1, B), flush=True)
    save(pd.DataFrame(selection_rows, columns=['scheme','bootstrap','method','target','rank','feature']), 'bootstrap_top3_selections.csv.gz')
    matches = pd.DataFrame(match_rows, columns=['scheme','bootstrap','abs_rho_threshold','reference_group','rebuilt_group_index_0_based','reference_size','rebuilt_size','intersection','jaccard','best_tie_count','reference_split_count','rebuilt_merge_count','mutual_best','exact_membership'])
    save(matches, 'bootstrap_group_matches.csv.gz')
    agreement = pd.DataFrame(agreement, columns=['scheme','bootstrap','target','correlation_ridge_jaccard','consensus_vs_full_jaccard'])
    save(agreement, 'bootstrap_jaccard.csv')
    save(pd.DataFrame(zero_diagnostics, columns=['scheme','bootstrap','zero_residual_X','zero_residual_Y','observed_styles']), 'bootstrap_degeneracy.csv')
    np.savez_compressed(OUT/'bootstrap_arrays.npz', row_indices=indices, selections=chosen,
                        rebuilt_group_labels=boot_labels, counts=counts, positive_sign_counts=positive,
                        schemes=np.asarray(SCHEMES), methods=np.asarray(METHODS),
                        thresholds=np.asarray(THRESHOLDS), features=np.asarray(names), targets=np.asarray(targets))
    return counts, positive, fixed_group_counts, matched_group_counts, matches, agreement


def nonlinear_crosscheck(X, Y, styles, raw, folds, groups, names, targets):
    """Same legacy folds, 64-tree multi-output forest, one within-style permutation.

    Reference groups use full X only, not Y. They are deliberately transductive
    *descriptive sets*, not a train-only group-selection algorithm. No group
    construction or test outcomes tunes the trained forest. Singleton groups
    reuse the individual permutation, so they are numerically identical.
    """
    p, t = X.shape[1], Y.shape[1]
    col_effects, group_effects = np.zeros((5,p,t)), np.zeros((5,len(groups),t))
    oof, oof_mean = np.zeros_like(Y), np.zeros_like(Y)
    perm_rows, style_rows, mappings, loss_rows, preprocessing = [], [], [], [], []
    for fi, fold in enumerate(range(1,6)):
        tr = np.flatnonzero(folds.outer_fold.to_numpy() != fold)
        te = np.flatnonzero(folds.outer_fold.to_numpy() == fold)
        med = np.nanmedian(X[tr],axis=0)
        train, test = np.where(np.isnan(X[tr]),med,X[tr]), np.where(np.isnan(X[te]),med,X[te])
        mu, sd = Y[tr].mean(0), Y[tr].std(0,ddof=0)
        sd = np.where(sd > 1e-12, sd, 1)
        ytrain, ytest = (Y[tr]-mu)/sd, (Y[te]-mu)/sd
        model = ExtraTreesRegressor(n_estimators=64, min_samples_leaf=3,
                                    max_features=0.7, random_state=SEED, n_jobs=1)
        model.fit(train, ytrain)
        pred = model.predict(test)
        baseline = np.mean((pred-ytest)**2,axis=0)
        oof[te] = pred*sd+mu; oof_mean[te] = mu
        teststyles = styles[te]
        bystyle = [(s,np.flatnonzero(teststyles==s)) for s in np.unique(teststyles)]
        for s, ii in bystyle:
            style_rows.append((fold,s,len(ii),len(ii)>=2, len(ii) if len(ii)==1 else 0))
        for ti,target in enumerate(targets):
            loss_rows.append((fold,target,len(tr),len(te),sd[ti],baseline[ti],np.mean(ytest[:,ti]**2)))
        preprocessing.append(dict(fold=fold,training_beers=raw.beer.iloc[tr].tolist(),test_beers=raw.beer.iloc[te].tolist(),
                                  X_median=med.tolist(),Y_mean=mu.tolist(),Y_sd=sd.tolist()))
        rng = np.random.default_rng(SEED+10000+fold)
        individual_perms = []
        def make_permutation():
            perm = np.arange(len(te))
            for _, ii in bystyle: perm[ii] = rng.permutation(ii)
            return perm
        def audit_perm(kind, identity, members, perm):
            different = test[:,members] != test[perm][:,members]
            for s,ii in bystyle:
                perm_rows.append((fold,kind,identity,s,len(ii),len(members),int((perm[ii]!=ii).sum()),
                                  int(different[ii].any(axis=1).sum()),int(different[ii].sum()),len(ii)==1))
            for local, source in enumerate(perm):
                mappings.append((fold,kind,identity,int(raw.beer.iloc[te[local]]),int(raw.beer.iloc[te[source]]),
                                 teststyles[local],bool(local!=source)))
        for f, name in enumerate(names):
            perm = make_permutation(); individual_perms.append(perm)
            altered = test.copy(); altered[:,f] = test[perm,f]
            pp = model.predict(altered)
            col_effects[fi,f] = np.mean((pp-ytest)**2,axis=0)-baseline
            audit_perm('individual',name,[f],perm)
        for g,members in enumerate(groups):
            if len(members)==1:
                f=int(members[0]); perm=individual_perms[f]
                group_effects[fi,g] = col_effects[fi,f]
            else:
                perm=make_permutation(); altered=test.copy()
                altered[:,members] = test[perm][:,members]
                group_effects[fi,g] = np.mean((model.predict(altered)-ytest)**2,axis=0)-baseline
            audit_perm('reference_group',group_id(.7,g),members,perm)
        print('nonlinear fold %d/5 complete' % fold,flush=True)
    individual, grouped = [], []
    for fi,fold in enumerate(range(1,6)):
        for f,name in enumerate(names):
            for ti,target in enumerate(targets): individual.append((fold,target,name,col_effects[fi,f,ti]))
        for g,_ in enumerate(groups):
            for ti,target in enumerate(targets): grouped.append((fold,target,group_id(.7,g),group_effects[fi,g,ti]))
    save(pd.DataFrame(individual,columns=['fold','target','feature','delta_train_standardized_MSE']), 'nonlinear_individual_fold_importance.csv.gz')
    save(pd.DataFrame(grouped,columns=['fold','target','group','delta_train_standardized_MSE']), 'nonlinear_group_fold_importance.csv.gz')
    perm_audit = pd.DataFrame(perm_rows,columns=['fold','kind','id','style','style_n','n_columns','assigned_rows_moved','rows_with_changed_values','changed_cells','singleton_unperturbable'])
    save(perm_audit,'permutation_effective_counts.csv.gz')
    save(pd.DataFrame(mappings,columns=['fold','kind','id','destination_beer','source_beer','style','assigned_row_moved']), 'permutation_row_mappings.csv.gz')
    style_table=pd.DataFrame(style_rows,columns=['fold','style','held_out_n','can_shuffle','singleton_unperturbable_n'])
    save(style_table,'permutation_style_counts.csv')
    save(pd.DataFrame(loss_rows,columns=['fold','target','train_n','test_n','train_Y_sd','baseline_train_standardized_MSE','mean_train_standardized_MSE']), 'nonlinear_fold_losses.csv')
    predictions=[]
    for i,beer in enumerate(raw.beer):
        for ti,target in enumerate(targets): predictions.append((beer,int(folds.outer_fold.iloc[i]),target,Y[i,ti],oof[i,ti],oof_mean[i,ti]))
    save(pd.DataFrame(predictions,columns=['beer','fold','target','observed','forest_prediction','training_mean_prediction']), 'nonlinear_oof_predictions.csv')
    np.savez_compressed(OUT/'nonlinear_arrays.npz',individual=col_effects,groups=group_effects,
                        predictions=oof,mean_predictions=oof_mean)
    dump(preprocessing,'nonlinear_train_preprocessing.json')
    metrics=dict(forest_pooled_macro_R2=float(r2_score(Y,oof,multioutput='uniform_average')),
                 mean_pooled_macro_R2=float(r2_score(Y,oof_mean,multioutput='uniform_average')),
                 forest_pooled_RMSE=float(np.sqrt(np.mean((Y-oof)**2))),
                 unperturbable_rows_in_test_folds=int(style_table.singleton_unperturbable_n.sum()),
                 individual_negative_mean_impacts=int((col_effects.mean(0)<0).sum()),
                 individual_nonpositive_mean_impacts=int((col_effects.mean(0)<=0).sum()),
                 group_negative_mean_impacts=int((group_effects.mean(0)<0).sum()),
                 assigned_rows_moved_fraction=float(perm_audit.assigned_rows_moved.sum()/perm_audit.style_n.sum()),
                 changed_rows_fraction=float(perm_audit.rows_with_changed_values.sum()/perm_audit.style_n.sum()),
                 permutation_repeats=1)
    return col_effects,group_effects,metrics,style_table,perm_audit


def build_outputs(raw,mapping,candidates,names,targets,X,Y,styles,folds,base,reference,
                  counts,positive,fixed_counts,matched_counts,matches,agreement,
                  col_effects,group_effects,B,sources):
    save(mapping,'feature_mapping.csv')
    sample=raw[['beer','tasting_category_fine']].copy();sample['outer_fold']=folds.outer_fold
    save(sample,'sample_roles.csv')
    membership=[]
    for h in THRESHOLDS:
        labels,groups=reference[h]
        for g,members in enumerate(groups):
            for f in members:
                membership.append((h,group_id(h,g),len(members),names[f],int(f)))
    save(pd.DataFrame(membership,columns=['abs_rho_threshold','group','group_size','feature','candidate_index_0_based']), 'reference_group_membership.csv')
    dump(sources,'chemical_source_ledger.json')
    evidence=[]; cols_mean=col_effects.mean(0); cols_ranks=ranks_desc(cols_mean)
    rank_marginal=ranks_desc(np.abs(base['marginal']))
    lo,hi=wilson(counts[0,2],B)
    for ti,target in enumerate(targets):
        for f,name in enumerate(names):
            mr=candidates.iloc[f]
            chem,sourceids,urls,explain=chemistry_label(target,name,sources,mr.origin)
            r=dict(target=target,feature=name,network_name=mr.network_name,feature_type=mr.feature_type,
                   origin=mr.origin,unit=mr.unit,group=group_id(.7,int(reference[.7][0][f])),
                   group_size=len(reference[.7][1][int(reference[.7][0][f])]),
                   imputed_marginal_rank_correlation=base['marginal'][f,ti],
                   marginal_rank=int(rank_marginal[f,ti]), style_adjusted_rank_correlation=base['adjusted'][f,ti],
                   style_adjusted_rank_ridge_beta=base['beta'][f,ti],mean_rank=base['meanrank'][f,ti],
                   marginal_adjusted_sign_flip=bool(base['marginal'][f,ti]*base['adjusted'][f,ti]<0),
                   adjusted_ridge_sign_disagreement=bool(base['adjusted'][f,ti]*base['beta'][f,ti]<0),
                   frequency_wilson_low=lo[f,ti],frequency_wilson_high=hi[f,ti],
                   nonlinear_mean_delta_MSE=cols_mean[f,ti],nonlinear_delta_MSE_fold_sd=col_effects[:,f,ti].std(ddof=1),
                   nonlinear_positive_folds=int((col_effects[:,f,ti]>0).sum()),nonlinear_rank=int(cols_ranks[f,ti]),
                   chemistry_level=chem,source_ids=sourceids,source_urls=urls,chemical_boundary=explain,
                   missing_count=int(np.isnan(X[:,f]).sum()),n_available_pairs=int(np.isfinite(X[:,f]).sum()))
            for m,method in enumerate(METHODS):
                r[method+'_rank']=int(base['ranks'][m,f,ti])
                r[method+'_stratified_frequency']=counts[0,m,f,ti]/B
                r[method+'_ordinary_frequency']=counts[1,m,f,ti]/B
            for m,method in enumerate(METHODS[:2]):
                r[method+'_stratified_positive_sign_frequency']=positive[0,m,f,ti]/B
                r[method+'_ordinary_positive_sign_frequency']=positive[1,m,f,ti]/B
            evidence.append(r)
    evidence=pd.DataFrame(evidence)
    tops=[]
    for ti,target in enumerate(targets):
        for rank,f in enumerate(base['tops'][2,:,ti],1):
            r=evidence[(evidence.target==target)&(evidence.feature==names[f])].iloc[0].to_dict()
            r['rank']=rank; tops.append(r)
    tops=pd.DataFrame(tops)
    save(evidence,'all_compound_target_evidence.csv')
    save(tops,'top3_all_50_dimensions.csv')
    save(evidence[evidence.marginal_adjusted_sign_flip], 'all_marginal_adjusted_sign_reversals.csv')
    save(tops[tops.marginal_adjusted_sign_flip], 'top3_marginal_adjusted_sign_reversals.csv')
    summarymatches=matches.groupby(['scheme','abs_rho_threshold','reference_group'],sort=False).agg(
        mean_jaccard=('jaccard','mean'),sd_jaccard=('jaccard','std'),min_jaccard=('jaccard','min'),
        exact_membership_frequency=('exact_membership','mean'),mutual_best_frequency=('mutual_best','mean'),
        mean_rebuilt_size=('rebuilt_size','mean'),ambiguous_best_frequency=('best_tie_count',lambda s:float((s>1).mean())),
        split_frequency=('reference_split_count',lambda s:float((s>1).mean())),
        merge_frequency=('rebuilt_merge_count',lambda s:float((s>1).mean()))).reset_index()
    save(summarymatches,'group_matching_uncertainty.csv')
    grows=[]
    for hi,h in enumerate(THRESHOLDS):
        for g,members in enumerate(reference[h][1]):
            gid=group_id(h,g)
            for ti,target in enumerate(targets):
                memberbest=members[np.argmin(base['meanrank'][members,ti])]
                r=dict(abs_rho_threshold=h,group=gid,group_size=len(members),target=target,
                       members=' | '.join(names[f] for f in members),best_ranked_member=names[memberbest],
                       best_member_mean_rank=base['meanrank'][memberbest,ti],
                       best_member_stratified_frequency=float(np.max(counts[0,2,members,ti]/B)),
                       nonlinear_group_mean_delta_MSE=float(group_effects[:,g,ti].mean()) if h==.7 else np.nan,
                       nonlinear_group_fold_sd=float(group_effects[:,g,ti].std(ddof=1)) if h==.7 else np.nan)
                for si,scheme in enumerate(SCHEMES):
                    for m,method in enumerate(METHODS):
                        r[scheme+'_'+method+'_fixed_any_frequency']=fixed_counts[si,hi][m,g,ti]/B
                        r[scheme+'_'+method+'_rebuilt_matched_any_frequency']=matched_counts[si,hi][m,g,ti]/B
                grows.append(r)
    group_evidence=pd.DataFrame(grows)
    save(group_evidence,'all_group_target_evidence.csv')
    candidates_by_target=[]
    for ti,target in enumerate(targets):
        for g in sorted(set(reference[.7][0][base['tops'][2,:,ti]])):
            rr=group_evidence[(group_evidence.abs_rho_threshold==.7)&(group_evidence.group==group_id(.7,int(g)))&(group_evidence.target==target)].iloc[0].to_dict()
            rr['primary_top3_members']=' | '.join(names[f] for f in base['tops'][2,:,ti] if reference[.7][0][f]==g)
            candidates_by_target.append(rr)
    save(pd.DataFrame(candidates_by_target),'top3_candidate_groups_all_50.csv')
    # Every prior appears whether or not the ranking supports it; no post-hoc insertion.
    controls=[]
    for s in sources:
        for target in s['targets']:
            rr=evidence[(evidence.target==target)&(evidence.feature==s['feature'])].iloc[0].to_dict()
            rr.update(chemical_prior_id=s['source_id'],prior_claim=s['claim'],prior_url=s['source_url'],
                      selected_primary_top3=bool(rr['consensus_rank']<=3),
                      counterexample_not_top3=bool(rr['consensus_rank']>3),
                      counterexample_nonpositive_adjusted=bool(rr['style_adjusted_rank_correlation']<=0),
                      counterexample_nonlinear_nonpositive=bool(rr['nonlinear_mean_delta_MSE']<=0))
            controls.append(rr)
    controls=pd.DataFrame(controls)
    save(controls,'chemical_prior_audit_and_counterexamples.csv')
    save(tops[tops.chemistry_level=='proxy_or_unverified'], 'unverified_primary_top3_counterexamples.csv')
    broad=mapping[mapping.feature_type!='analytical_internal_standard']
    wide=fit(raw[broad.feature].to_numpy(float),Y,styles)
    wide_rows,wide_compare=[],[]
    for ti,target in enumerate(targets):
        wn=[]
        for rank,f in enumerate(wide['tops'][2,:,ti],1):
            mr=broad.iloc[f];wn.append(mr.feature)
            wide_rows.append((target,rank,mr.feature,mr.feature_type,wide['adjusted'][f,ti],wide['beta'][f,ti],wide['meanrank'][f,ti]))
        primary=[names[f] for f in base['tops'][2,:,ti]]
        wide_compare.append((target,' | '.join(primary),' | '.join(wn),jaccard(primary,wn),sum(f not in names for f in wn)))
    save(pd.DataFrame(wide_rows,columns=['target','rank','feature','feature_type','adjusted_correlation','ridge_beta','mean_rank']), 'wide_candidate_top3.csv')
    wide_compare=pd.DataFrame(wide_compare,columns=['target','compound_only','including_pools','jaccard','noncompound_count'])
    save(wide_compare,'wide_candidate_sensitivity.csv')
    # Retain v1 as a historical method comparison, not a fresh validation score.
    legacy=pd.read_csv(OLD/'top3_all_50_dimensions.csv')
    agree=[]
    for ti,target in enumerate(targets):
        bt=base['tops'][:,:,ti]
        marg=top3(np.abs(base['marginal']))[:,ti]
        nonlin=top3(cols_mean)[:,ti]
        agree.append(dict(target=target,adjusted_correlation_ridge_jaccard=jaccard(bt[0],bt[1]),
                          consensus_marginal_jaccard=jaccard(bt[2],marg),
                          consensus_nonlinear_jaccard=jaccard(bt[2],nonlin),
                          consensus_legacy_jaccard=jaccard([names[f] for f in bt[2]],legacy[legacy.target==target].feature),
                          stratified_bootstrap_mean_jaccard=agreement[(agreement.scheme==SCHEMES[0])&(agreement.target==target)].consensus_vs_full_jaccard.mean(),
                          ordinary_bootstrap_mean_jaccard=agreement[(agreement.scheme==SCHEMES[1])&(agreement.target==target)].consensus_vs_full_jaccard.mean()))
    agree=pd.DataFrame(agree);save(agree,'method_agreement.csv')
    return evidence,tops,group_evidence,controls,agree,wide_compare,summarymatches


def figures(tops,groups,controls,agreement):
    # English labels make figures portable without installing CJK fonts.
    targets=tops.target.unique().tolist()
    fig,ax=plt.subplots(figsize=(19,17))
    for ti,target in enumerate(targets):
        for rank,(_,r) in enumerate(tops[tops.target==target].iterrows()):
            v=r.consensus_stratified_frequency
            ax.scatter(rank,ti,s=60+180*v,c=[plt.cm.viridis(v)])
            ax.text(rank+.06,ti,'%s %.1f%%'%(r.network_name,100*v),fontsize=7,va='center')
    ax.set(xticks=[0,1,2],xticklabels=['Top 1','Top 2','Top 3'],xlim=(-.2,3.2),yticks=range(len(targets)))
    ax.set_yticklabels(targets,fontsize=8);ax.invert_yaxis();ax.grid(axis='y',alpha=.15)
    ax.set_title('All 50 targets: style-adjusted compound Top 3\n200 style-stratified bootstrap selection frequencies; not causal or external validation')
    fig.tight_layout();fig.savefig(OUT/'top3_all_50_stability.png',dpi=170);plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(16,4.5))
    axs[0].hist(tops.consensus_stratified_frequency,bins=np.linspace(0,1,11),alpha=.7,label='Stratified')
    axs[0].hist(tops.consensus_ordinary_frequency,bins=np.linspace(0,1,11),histtype='step',lw=2,label='Ordinary')
    axs[0].set(xlabel='Top-3 selection frequency',ylabel='Primary pairs',title='200 + 200 refitted bootstrap');axs[0].legend()
    axs[1].scatter(tops.imputed_marginal_rank_correlation,tops.style_adjusted_rank_correlation,c=np.where(tops.marginal_adjusted_sign_flip,'#cc6677','#4477aa'),s=15)
    axs[1].axhline(0,color='gray',lw=.6);axs[1].axvline(0,color='gray',lw=.6)
    axs[1].set(xlabel='Marginal rank correlation',ylabel='Style-adjusted rank correlation',title='Direction sensitivity (selected 150)')
    axs[2].scatter(tops.consensus_stratified_frequency,tops.nonlinear_mean_delta_MSE,s=15,c='#4477aa')
    axs[2].axhline(0,color='#cc6677',lw=1);axs[2].set(xlabel='Linear consensus selection frequency',ylabel='Within-style permutation delta MSE',title='Different evidence can disagree')
    fig.tight_layout();fig.savefig(OUT/'stability_confounding_crosscheck.png',dpi=180);plt.close(fig)
    primary=groups[groups.abs_rho_threshold==.7].copy()
    fig,axs=plt.subplots(1,2,figsize=(12,5))
    big=primary[primary.group_size>1]
    axs[0].scatter(big.best_member_stratified_frequency,big.style_stratified_consensus_fixed_any_frequency,s=12,alpha=.4)
    axs[0].plot([0,1],[0,1],color='gray',lw=1)
    axs[0].set(xlabel='Most frequent individual in reference set',ylabel='Any-member reference-set frequency',title='Replacement sets: size advantage, not effect CI')
    cs=controls[controls.target.isin(['diacetyl','dms','X4vg','t2n','clove','A_esters_isoaa'])]
    labels=(cs.target+' / '+cs.network_name).tolist()
    axs[1].barh(range(len(cs)),cs.consensus_rank,color='#4477aa')
    axs[1].set(yticks=range(len(cs)),xlabel='Consensus rank (1=highest)',title='Chemical priors retained even if not Top 3')
    axs[1].set_yticklabels(labels,fontsize=7);axs[1].invert_yaxis()
    fig.tight_layout();fig.savefig(OUT/'replacement_sets_and_counterexamples.png',dpi=180);plt.close(fig)


def make_report(summary,tops,controls,groups,agreement,wide,match_summary):
    # Reporting illustrations only: all sets and all negative results remain saved.
    big=groups[(groups.abs_rho_threshold==.7)&(groups.group_size>1)].copy()
    big['set_minus_best_member_frequency']=big.style_stratified_consensus_fixed_any_frequency-big.best_member_stratified_frequency
    illustrations=big.sort_values(['set_minus_best_member_frequency','group','target'],ascending=[False,True,True]).head(5)
    save(illustrations,'replacement_set_illustrations.csv')
    md=['# Q2 v2：风格混杂、共线替代集合与化学反例','',
        '**探索性再分析，不是新外部验证、机制识别或因果结论。** 同一250啤酒、217明确分子候选、50个原作者处理后的品评响应；原始0–6仍不可恢复。未使用官方GBM/SHAP或Q1预测作解释标签。','',
        '## 1. 冻结方法与可复现边界',
        '- 冻结协议SHA256：`'+EXPECTED_PROTOCOL+'`。主seed=20261023；Python3.9，线程数1。所有输入与代码哈希、实际命令/版本见[manifest](<run_manifest.json>)。',
        '- 每次样本重采样内重新中位填补X、average秩转换和全样本rank-z，然后逐风格减均值。风格调整秩相关是残差Pearson相关；rank-ridge固定alpha25，在同一残差rank-z矩阵拟合，不二次标准化。前者为一对一条件关联，后者为全部217分子的同时收缩线性系数；都非因果调整，也不排除其他混杂。无零残差目标的证据才可计算相应关联，退化情况另记。',
        '- 主Top3按这两方法的绝对效应在全部217候选内各自排名后平均名次最小三项；原列序打破平局。所有有符号效应/分歧保留。没有图岭充当独立方法。',
        '- 主200次按风格分层pairs bootstrap保留每风格样本数，ordinary pairs200次为固定敏感性。每轮重算插补/秩/风格投影/岭/全候选Top3和分组，不是仅重算最终三项；原始抽样行序和全部选择存档。Wilson区间只描述固定经验分布与算法下B=200的Monte Carlo频率误差，不是效应量、因果或外部重现置信区间。',
        '- 共线替代组只看X：插补后Spearman，距离1−|rho| complete-link，.70主、.60/.80敏感性，包含所有单例组。不是连通分量/生化通路。每轮重建分组，参考组按最大Jaccard方向匹配，记录并列、拆分/合并、互为最佳和完整成员一致性。方向匹配非一一最优，低Jaccard不能硬视为同一集合。',
        '- 固定参考集合“任一成员入选”与每轮匹配集合入选频率并列；大组天然更易入选，绝非组效应置信。非线性整组置换另有含义，不能与选择频率互代。',
        '- 非线性交叉核验：沿用旧五折，每折训练内中位插补、训练Y均值/SD缩放，多输出ExtraTrees64树/leaf3/max_features.7/seed20261023，风格不进模型。外测按风格单列或整组同步置换1次；每目标delta MSE=(置换损失−原损失)，以训练Y-SD²为分母，五折等权；保留负数。单例组复用对应单列置换，避免噪声差与重复计算。',
        '- **参考分组是全X的描述性固定集合，包含外测X分布信息；不是折内估计的可部署分组算法。** 不看Y、不调预测器，结果仅是这个固定集合上的OOF预测依赖诊断，不能声称训练内组选择的无偏泛化。所有模型预处理和训练仅使用外训练行。',
        '- 置换不强制derangement，不重试挑非零影响。折内单样本风格不能扰动，随机恒等和相同值也会降低有效扰动。保存每项/风格行映射、移动行数/值改变行数/单元数；0或负影响不证明无依赖。共线替代会稀释单列重要性，条件内置换也限制可见范围。','',
        '## 2. 实测摘要',
        '- 150主Top3对：分层bootstrap平均频率%.6f，中位%.6f，≥.5为%d/150；ordinary均频%.6f。'%(summary['primary_top3_mean_frequency'],summary['primary_top3_median_frequency'],summary['primary_top3_frequency_ge_half'],summary['ordinary_top3_mean_frequency']),
        '- 两主方法全样本Top3 Jaccard均值%.6f；主共识对边际Top3 %.6f，对非线性Top3 %.6f，对v1 Top3 %.6f。各方法是不同统计视角，不是独立样本复现。'%(summary['mean_method_jaccard'],summary['consensus_marginal_jaccard'],summary['consensus_nonlinear_jaccard'],summary['consensus_legacy_jaccard']),
        '- 全候选×目标边际→风格调整方向反转%d/10850，150主对中%d；主对调整相关与岭方向不同%d。符号可由共同风格/共线抑制效应改变，不能当成化学作用方向。'%(summary['all_sign_reversals'],summary['top3_sign_reversals'],summary['top3_adjusted_ridge_disagreements']),
        '- .70参考组%d个，其中多成员%d个；.60/.80组数%d/%d。多成员组分层bootstrap完整成员重现均值%.6f、方向匹配平均Jaccard %.6f。'%(summary['groups_070'],summary['multimember_groups_070'],summary['groups_060'],summary['groups_080'],summary['multi_group_exact_membership_mean'],summary['multi_group_matching_jaccard_mean']),
        '- 宽候选（aggregate/物化池单列，内标仍排除）主Top3 Jaccard均值%.6f；非分子入选%d/150。不能把此敏感性里的总量/颜色等叫单分子。'%(float(wide.jaccard.mean()),int(wide.noncompound_count.sum())),
        '- 固定森林OOF宏R²=%.6f，训练均值基线=%.6f，OOF RMSE=%.6f（原作者处理尺度）；这只是交叉方法诊断而非本轮优选性能。'%(summary['nonlinear']['forest_pooled_macro_R2'],summary['nonlinear']['mean_pooled_macro_R2'],summary['nonlinear']['forest_pooled_RMSE']),
        '- 单列10850对中负的五折平均置换影响%d；整组×目标负影响%d；250外测行里%d处于折内单例风格，无法风格内置换。所有列/组置换合计分配移动行比例%.4f，实际值改变行比例%.4f。1次置换的小样本噪声不能解读为显著性。'%(summary['nonlinear']['individual_negative_mean_impacts'],summary['nonlinear']['group_negative_mean_impacts'],summary['nonlinear']['unperturbable_rows_in_test_folds'],summary['nonlinear']['assigned_rows_moved_fraction'],summary['nonlinear']['changed_rows_fraction']),'',
        '## 3. 全部50维Top3','',
        '|目标|Top1（频率）|Top2（频率）|Top3（频率）|','|---|---|---|---|']
    for target in tops.target.unique():
        sub=tops[tops.target==target]
        md.append('|'+target+'|'+'|'.join('%s (%.1f%%)'%(r.network_name,100*r.consensus_stratified_frequency) for _,r in sub.iterrows())+'|')
    md += ['', '## 4. 化学依据与不一致反例（不硬包装）','',
           '化学先验描述来自已读取的[2025年综述](%s) §2.4/2.7/2.8/2.16/2.21等，仅用于气味描述级可解释性；浓度阈值受基质与测定方法影响，本任务不计算OAV，不从综述数值反推未知尺度。[原研究](%s#Sec5)中的乙醇/甘油—body等是同批数据背景，不是新外部支持。逐条URL、定位、访问日期与边界见[来源台账](<chemical_source_ledger.json>)。'%(REVIEW_URL,ARTICLE_URL),'',
           '|先验配对|主名次|调整rank相关|岭系数|分层Top3频率|非线性delta MSE|解读|',
           '|---|---:|---:|---:|---:|---:|---|']
    for _,r in controls.iterrows():
        decision='未入Top3，保留反例' if r.counterexample_not_top3 else '统计上入选，仍非机制证明'
        if r.counterexample_nonpositive_adjusted: decision+='；方向不符简单正向直觉'
        md.append('|%s / %s|%d|%.4f|%.4f|%.1f%%|%.6f|%s|'%(r.target,r.network_name,r.consensus_rank,r.style_adjusted_rank_correlation,r.style_adjusted_rank_ridge_beta,100*r.consensus_stratified_frequency,r.nonlinear_mean_delta_MSE,decision))
    md += ['', '- “统计代理/未核实”标签不是已证实没有化学作用；只是本次有限来源没有支持该精确配对。化学先验未入Top3也不否定其已知气味，可能受样本覆盖、阈值平台、相互作用、测量误差、共线替代或品评噪声影响；本数据不能区分这些解释。',
           '- 不能把DMS/diacetyl等排名错配改写成新机制；不能因来源写Hops或Malt就称单体直接致味。特别区分phenethyl acetate（乙酸苯乙酯）与ethyl phenylacetate（苯乙酸乙酯），二者不是同分子。',
           '- 所有主Top3的符号反转、未核实配对、未入选先验及非线性负影响全部机器可读保留；没有按化学直觉强塞先验分子。','',
           '### 4.1 主Top3中全部方向反转','',
           '|目标 / 分子|边际rank相关|风格调整rank相关|分层频率|','|---|---:|---:|---:|']
    for _,r in tops[tops.marginal_adjusted_sign_flip].iterrows():
        md.append('|%s / %s|%.4f|%.4f|%.1f%%|'%(r.target,r.network_name,r.imputed_marginal_rank_correlation,r.style_adjusted_rank_correlation,100*r.consensus_stratified_frequency))
    md += ['', '### 4.2 单体与替代集合的稳定性比较','',
           '以下是集合频率相对最频单体差值最大的5条**描述性示例**；全部1300条多成员组×目标留在[全组表](<all_group_target_evidence.csv>)，不按示例重新选择主Top3。集合更高是any-member定义的机械优势，不等于更可靠的组作用证据。匹配集合成员随bootstrap变化，须同时参照Jaccard与完整成员重现。','',
           '|目标 / 参考组|成员|最高单体频率|固定集合任一频率|重建匹配集合频率|整组置换delta MSE|',
           '|---|---|---:|---:|---:|---:|']
    for _,r in illustrations.iterrows():
        md.append('|%s / %s|%s|%.1f%%|%.1f%%|%.1f%%|%.6f|'%(r.target,r.group,r.members.replace(' | ', ', '),100*r.best_member_stratified_frequency,100*r.style_stratified_consensus_fixed_any_frequency,100*r.style_stratified_consensus_rebuilt_matched_any_frequency,r.nonlinear_group_mean_delta_MSE))
    md += ['', '## 5. 采用、放弃与下一步','',
           '- 采用冻结的风格条件关联、同时收缩岭、共线替代集合与非线性OOF依赖并列展示，因为它们回答不同问题，不将一致性当独立验证。普通pairs和三阈值均完整保留，未按可观测结果改主方案。',
           '- 不采用“岭与图岭一致就稳健”的论证：二者相近；不把汇总指标放入单分子主答案，不用官方GBM/SHAP当本队复现，不用化学先验手工改排名。',
           '- 不采用“升级后关键分子更稳定”的强结论：本轮均频仍低、跨方法一致性有限、124/150主对未有精确配对的外部化学依据。v1与v2方法和重采样口径不同，不能只比较频率大小就声称优劣。',
           '- 计算完成的是证据分层与失败边界，不是完整分子归因；下一步优先获取检测阈值/品评噪声资料、新批次样本及受控添加或盲品，而非事后增加复杂模型直到排名好看。','',
           '## 6. 文件与复跑','',
           '- [150 Top3](<top3_all_50_dimensions.csv>)、[10850全证据](<all_compound_target_evidence.csv>)、[全部组×目标](<all_group_target_evidence.csv>)、[50维所覆盖候选组](<top3_candidate_groups_all_50.csv>)。',
           '- [抽样/选择/重建组NPZ](<bootstrap_arrays.npz>)、[完整bootstrap选择](<bootstrap_top3_selections.csv.gz>)、[重建组匹配](<bootstrap_group_matches.csv.gz>)、[组匹配不确定性](<group_matching_uncertainty.csv>)。',
           '- [先验/反例](<chemical_prior_audit_and_counterexamples.csv>)、[全符号反转](<all_marginal_adjusted_sign_reversals.csv>)、[未核实Top3](<unverified_primary_top3_counterexamples.csv>)、[宽候选敏感性](<wide_candidate_sensitivity.csv>)。',
           '- [置换实际扰动](<permutation_effective_counts.csv.gz>)、[置换行映射](<permutation_row_mappings.csv.gz>)、[单列折影响](<nonlinear_individual_fold_importance.csv.gz>)、[整组折影响](<nonlinear_group_fold_importance.csv.gz>)、[OOF预测](<nonlinear_oof_predictions.csv>)、[训练预处理](<nonlinear_train_preprocessing.json>)。',
           '- [全部50维图](<top3_all_50_stability.png>)、[混杂与跨方法图](<stability_confounding_crosscheck.png>)、[集合与反例图](<replacement_sets_and_counterexamples.png>)。',
           '- 完整运行：`/usr/bin/python3 赛道A-啤酒/code/research_v2/q2_research.py`；核验：`/usr/bin/python3 赛道A-啤酒/code/research_v2/q2_validate.py`。',
           '- 新批次/新厂商样本、规范盲品与受控添加、完整LOD/LOQ及组成公式仍未取得，不能靠bootstrap/同批交叉方法解除这些现实门禁。']
    (OUT/'report.md').write_text('\n'.join(md)+'\n',encoding='utf-8')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.parse_args()
    start=time.time()
    OUT.mkdir(parents=True,exist_ok=True)
    protocol,raw,mapping,candidates,names,targets,X,Y,styles,folds=load_inputs()
    B=protocol['q2']['bootstrap']['primary_B']
    assert B==protocol['q2']['bootstrap']['sensitivity_B']==200
    inputs=[PROTOCOL,DATA/'1.csv',DATA/'2.csv',DATA/'4.csv',DATA/'8.xlsx',
            OLD/'feature_mapping.csv',OLD/'top3_all_50_dimensions.csv',
            TRACK/'output'/'q1'/'cv_folds.csv',EVIDENCE/'score_identification_gate.json',
            EVIDENCE/'chemical_dictionary_231.csv',EVIDENCE/'source_ledger.json']
    baseline_path=TRACK/'output'/'research_v2'/'baseline_manifest.json'
    baseline=json.loads(baseline_path.read_text(encoding='utf-8'))
    preserved_before={p:sha(ROOT/p) for p in baseline['files']}
    assert preserved_before==baseline['files'], 'A protected legacy/input file differs from freeze'
    inputs.append(baseline_path)
    before={str(p.relative_to(ROOT)):sha(p) for p in inputs}
    with threadpool_limits(limits=1):
        base=fit(X,Y,styles)
        reference={h:cluster(base['correlation'],h) for h in THRESHOLDS}
        counts,positive,fc,mc,matches,agreement=bootstrap(X,Y,styles,reference,targets,names,B)
        effects,geffects,nonlinear,style_table,perm_audit=nonlinear_crosscheck(X,Y,styles,raw,folds,reference[.7][1],names,targets)
        sources=chemical_sources()
        evidence,tops,groupev,controls,agree,wide,ms=build_outputs(raw,mapping,candidates,names,targets,X,Y,styles,folds,base,reference,counts,positive,fc,mc,matches,agreement,effects,geffects,B,sources)
    multigroups=[group_id(.7,g) for g,m in enumerate(reference[.7][1]) if len(m)>1]
    multi=ms[(ms.scheme==SCHEMES[0])&(ms.abs_rho_threshold==.7)&ms.reference_group.isin(multigroups)]
    summary=dict(n_samples=len(raw),n_candidates=len(names),n_targets=len(targets),primary_bootstrap=B,sensitivity_bootstrap=B,
                 primary_top3_mean_frequency=float(tops.consensus_stratified_frequency.mean()),
                 primary_top3_median_frequency=float(tops.consensus_stratified_frequency.median()),
                 primary_top3_frequency_ge_half=int((tops.consensus_stratified_frequency>=.5).sum()),
                 ordinary_top3_mean_frequency=float(tops.consensus_ordinary_frequency.mean()),
                 mean_method_jaccard=float(agree.adjusted_correlation_ridge_jaccard.mean()),
                 consensus_marginal_jaccard=float(agree.consensus_marginal_jaccard.mean()),
                 consensus_nonlinear_jaccard=float(agree.consensus_nonlinear_jaccard.mean()),
                 consensus_legacy_jaccard=float(agree.consensus_legacy_jaccard.mean()),
                 all_sign_reversals=int(evidence.marginal_adjusted_sign_flip.sum()),
                 top3_sign_reversals=int(tops.marginal_adjusted_sign_flip.sum()),
                 top3_adjusted_ridge_disagreements=int(tops.adjusted_ridge_sign_disagreement.sum()),
                 groups_060=len(reference[.6][1]),groups_070=len(reference[.7][1]),groups_080=len(reference[.8][1]),
                 multimember_groups_070=len(multigroups),multi_group_exact_membership_mean=float(multi.exact_membership_frequency.mean()),
                 multi_group_matching_jaccard_mean=float(multi.mean_jaccard.mean()),
                 chemical_priors_not_top3=int(controls.counterexample_not_top3.sum()),chemical_prior_rows=len(controls),
                 top3_unverified=int((tops.chemistry_level=='proxy_or_unverified').sum()),
                 nonlinear=nonlinear)
    figures(tops,groupev,controls,agree)
    make_report(summary,tops,controls,groupev,agree,wide,ms)
    after={str(p.relative_to(ROOT)):sha(p) for p in inputs}
    assert before==after, 'Read-only input changed during execution'
    preserved_after={p:sha(ROOT/p) for p in baseline['files']}
    assert preserved_after==preserved_before==baseline['files'], 'Protected legacy/input changed during Q2'
    dump(dict(status='PASS',protected_file_count=len(preserved_before),
              changed_before_run=[],changed_during_run=[],
              baseline_manifest_sha256=sha(baseline_path),
              boundary='Frozen legacy code/output/paper and official attachments, not another member v2 scope'),
         'preservation_checks.json')
    dump(summary,'summary.json')
    manifest=dict(protocol_id=protocol['protocol_id'],protocol_sha256=sha(PROTOCOL),
                  source_sha256={p.name:sha(p) for p in sorted(CODE.glob('q2*.py'))},
                  input_sha256=before,input_hashes_unchanged=True,seed=SEED,
                  bootstrap_seed_rule={'style_stratified':SEED,'ordinary_pairs':SEED+1},
                  nonlinear_seed_rule={'forest':SEED,'permutation':'20261023+10000+fold_1_based'},
                  threads=1,threadpool_info=threadpool_info(),
                  versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,sklearn=sklearn.__version__),
                  command='/usr/bin/python3 赛道A-啤酒/code/research_v2/q2_research.py',
                  argv=sys.argv,elapsed_seconds=time.time()-start,summary=summary,
                  scale='Original-author per-taster normalized and panel-averaged responses; original 0-6 unidentified',
                  group_X_policy='Full-X imputed Spearman descriptive fixed reference groups; not fold-local group selection. Every bootstrap rebuilds X groups.',
                  primary_formula='min_B ||M_style rankz(Y)-M_style rankz(X) B||_F^2 + 25||B||_F^2; rankz uses resample median imputation and no second residual scaling',
                  loaded_official_8_sheets=[],official_GBM_SHAP_used=False,
                  causal_claim=False,external_validation=False,
                  artifact_sha256={p.name:sha(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.suffix != '.log' and p.name not in ['run_manifest.json','validation.json','validation_arrays.json','replay_checks.json']})
    dump(manifest,'run_manifest.json')
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
    print('Elapsed %.2fs'%(time.time()-start),flush=True)


if __name__=='__main__':
    main()
