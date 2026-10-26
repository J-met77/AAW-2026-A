#!/usr/bin/env python3
"""Unified Q3 exploratory comparison. No import-time filesystem writes.

/usr/bin/python3 合并版/code/q3_compare.py --baseline-root /path/to/2026初赛 \
  --data-dir /path/to/附件
The default baseline mirror is 合并版/baseline/hzf. No source module is imported.
"""
import os
for _key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import platform
import time
import warnings
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
from scipy.spatial.distance import cdist, pdist
from scipy.special import ndtr, ndtri
from scipy.stats import rankdata, ks_2samp
import sklearn
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

BASE = Path(__file__).resolve().parents[1]
SEED = 20261023
TARGETS = ['Tripel', 'Kriek', 'Lambic']
ROLES = ['A_generator', 'B_recognizer', 'C_real_holdout']
NEW_CONFIGS = ['per_style_copula_gate', 'independent_marginal', 'mean_diagonal_noise']
OLD_CONFIGS = ['main', 'no_mean_shrink', 'strong_shrink', 'diagonal',
               'low_temperature', 'full_temperature', 'style_bootstrap',
               'shared_residual_bootstrap', 'factor_gaussian_rank8', 'gaussian_copula']
LEGACY_CONFIG = {'main': (2., 'shared', .65), 'no_mean_shrink': (0., 'shared', .65),
                 'strong_shrink': (10., 'shared', .65), 'diagonal': (2., 'diagonal', .65),
                 'low_temperature': (2., 'shared', .35), 'full_temperature': (2., 'shared', 1.)}
AGGREGATES = ['kcalperc', 'esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(a):
    a = np.array(a, dtype='<f8', order='C', copy=True)
    a[np.isnan(a)] = np.nan
    return hashlib.sha256(a.tobytes()).hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def write_csv(out, name, data):
    frame = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    frame.to_csv(out / name, index=False, compression={'method': 'gzip', 'mtime': 0} if name.endswith('.gz') else None)
    return frame


class WorkingTransform:
    """hzf v2 A/B-local transform, transcribed without its module-level mkdir."""
    def __init__(self, audit):
        self.audit = audit.set_index('feature') if 'feature' in audit.columns else audit

    def fit(self, x):
        self.columns = list(x.columns)
        a = x.to_numpy(float)
        self.median = np.nanmedian(a, axis=0)
        if not np.isfinite(self.median).all():
            raise ValueError('All-missing training feature: do not silently repair')
        self.raw = np.array([self.audit.loc[f, 'storage_transform'] == 'identity' for f in self.columns])
        r = a[:, self.raw]
        self.raw_scale = np.array([np.nanmedian(v[v > 0]) if np.any(v > 0) else 1. for v in r.T])
        w = self.native_to_work(a)
        self.center = w.mean(axis=0)
        self.scale = w.std(axis=0, ddof=1)
        self.scale = np.where(self.scale > 1e-8, self.scale, 1.)
        z = self.transform(a)
        self.low, self.high = z.min(axis=0), z.max(axis=0)
        return self

    def native_to_work(self, x):
        a = np.asarray(x, dtype=float).copy()
        a = np.where(np.isfinite(a), a, self.median)
        a[:, self.raw] = np.log1p(np.maximum(a[:, self.raw], 0) / self.raw_scale)
        return a

    def transform(self, x):
        return (self.native_to_work(x) - self.center) / self.scale

    def inverse(self, z):
        a = np.asarray(z) * self.scale + self.center
        a[:, self.raw] = np.expm1(a[:, self.raw]) * self.raw_scale
        return pd.DataFrame(a, columns=self.columns)


def matmul(a, b):
    return np.einsum('ij,jk->ik', a, b, optimize=False)


class BaselineGenerator(WorkingTransform):
    """Exact hzf v2 replay only, not a replacement or retuning of main."""
    def __init__(self, audit, config='main'):
        super().__init__(audit)
        self.config = config
        self.kappa, self.cov_kind, self.temp = LEGACY_CONFIG.get(config, (2., 'shared', .65))

    def fit(self, x, labels):
        super().fit(x)
        self.native_train = x.reset_index(drop=True).copy()
        self.labels = np.asarray(labels)
        self.classes = np.unique(labels)
        self.ztrain = self.transform(x)
        self.means, self.n = {}, {}
        residuals = self.ztrain.copy()
        for s in self.classes:
            idx = self.labels == s
            self.n[s] = int(idx.sum())
            empirical = self.ztrain[idx].mean(axis=0)
            self.means[s] = self.n[s] / (self.n[s] + self.kappa) * empirical
            residuals[idx] -= empirical
        self.residuals = residuals
        cov = LedoitWolf().fit(residuals).covariance_
        if self.cov_kind == 'diagonal':
            cov = np.diag(np.diag(cov))
        self.cov = cov + np.eye(len(self.columns)) * 1e-6
        self.chol = np.linalg.cholesky(self.cov)
        if self.config == 'factor_gaussian_rank8':
            _, singular, vt = np.linalg.svd(residuals, full_matrices=False)
            self.rank = min(8, int(np.sum(singular > 1e-10)))
            self.loadings = vt[:self.rank].T * (singular[:self.rank] / np.sqrt(len(x) - 1))
            total_var = np.var(residuals, axis=0, ddof=1)
            self.noise_sd = np.sqrt(np.maximum(total_var - (self.loadings ** 2).sum(axis=1), 1e-6))
        if self.config == 'gaussian_copula':
            latent = norm_scores(self.ztrain)
            self.copula_knots, self.copula_values = [], []
            for j in range(len(self.columns)):
                vals, first = np.unique(latent[:, j], return_index=True)
                self.copula_knots.append(vals)
                self.copula_values.append(self.ztrain[first, j])
            r = latent.copy()
            self.copula_means = {}
            for s in self.classes:
                idx = self.labels == s
                empirical = latent[idx].mean(axis=0)
                self.copula_means[s] = self.n[s] / (self.n[s] + 2.) * empirical
                r[idx] -= empirical
            self.copula_chol = np.linalg.cholesky(LedoitWolf().fit(r).covariance_ + np.eye(len(self.columns)) * 1e-6)
        return self

    def sample(self, style, n, rng):
        p = len(self.columns)
        if self.config == 'style_bootstrap':
            ix = rng.choice(np.flatnonzero(self.labels == style), n, replace=True)
            return self.native_train.iloc[ix].reset_index(drop=True), 0.
        if self.config == 'shared_residual_bootstrap':
            z = self.means[style] + self.residuals[rng.randint(len(self.residuals), size=n)]
        elif self.config == 'factor_gaussian_rank8':
            z = self.means[style] + self.temp * (matmul(rng.normal(size=(n, self.rank)), self.loadings.T) + rng.normal(size=(n, p)) * self.noise_sd)
        elif self.config == 'gaussian_copula':
            q = self.copula_means[style] + self.temp * matmul(rng.normal(size=(n, p)), self.copula_chol.T)
            clipped = np.mean(np.column_stack([(q[:, j] < k[0]) | (q[:, j] > k[-1]) for j, k in enumerate(self.copula_knots)]))
            z = np.column_stack([np.interp(q[:, j], self.copula_knots[j], self.copula_values[j]) for j in range(p)])
            return self.inverse(z), float(clipped)
        else:
            z = self.means[style] + self.temp * matmul(rng.normal(size=(n, p)), self.chol.T)
        clipped = float(((z < self.low) | (z > self.high)).mean())
        return self.inverse(np.clip(z, self.low, self.high)), clipped


def stable_linear(model, x):
    """Explicit contractions avoid macOS BLAS stale floating-point flags.

    Same fitted coefficients/intercept as sklearn; reject nonfinite results rather
    than ignoring numerical failures. No model refitting or label changes.
    """
    x = np.asarray(x, float)
    coef = np.asarray(model.coef_)
    result = (np.einsum('ij,j->i', x, coef, optimize=False) if coef.ndim == 1 else
              np.einsum('ij,kj->ik', x, coef, optimize=False)) + model.intercept_
    if not np.isfinite(result).all():
        raise FloatingPointError('Nonfinite final linear predictions')
    return result


def stable_predict(clf, x):
    return clf.classes_[np.argmax(stable_linear(clf, x), axis=1)]


def norm_scores(s):
    """Average ranks preserve ties; constants map identically to zero."""
    n = len(s)
    return np.column_stack([ndtri((rankdata(v, method='average') - .5) / n) for v in np.asarray(s).T])


def lam_for(n):
    return .5 if n >= 15 else (.7 if n >= 10 else .85)


def shrunk_correlation(s, lam):
    """Only active columns; normalize covariance BEFORE normal-CDF sampling."""
    active = np.ptp(s, axis=0) > 1e-12
    z = norm_scores(s[:, active]) if active.any() else np.empty((len(s), 0))
    if len(s) < 2 or not active.any():
        return active, np.empty((0, 0))
    cov = np.atleast_2d(np.cov(z, rowvar=False))
    sd = np.sqrt(np.diag(cov))
    corr = cov / np.outer(sd, sd)
    corr = (1 - lam) * corr + lam * np.eye(len(sd))
    np.fill_diagonal(corr, 1.)
    return active, corr


def distance(a, b):
    return cdist(a, b) / np.sqrt(a.shape[1])


def energy(a, b):
    return float(2 * distance(a, b).mean() - distance(a, a).mean() - distance(b, b).mean())


def correlation(a):
    r = a - a.mean(axis=0)
    cov = np.einsum('ij,ik->jk', r, r, optimize=False)
    den = np.sqrt(np.outer(np.diag(cov), np.diag(cov)))
    return np.divide(cov, den, out=np.full_like(cov, np.nan), where=den > 1e-15)


def correlation_error(a, b):
    if len(a) < 2 or len(b) < 2:
        return np.nan, 0
    ra, rb = correlation(a), correlation(b)
    mask = np.triu(np.ones_like(ra, dtype=bool), 1) & np.isfinite(ra) & np.isfinite(rb)
    return (float(np.abs(ra[mask] - rb[mask]).mean()) if mask.any() else np.nan, int(mask.sum()))


def get_roles(d, membership, split):
    bybeer = d.set_index('beer', drop=False)
    sub = membership[membership.split == split]
    if len(sub) != len(d) or not sub.beer.is_unique or set(sub.beer) != set(d.beer):
        raise ValueError('Membership must assign every beer exactly once')
    if set(sub.role) != set(ROLES):
        raise ValueError('Invalid A/B/C roles')
    result = [bybeer.loc[sub[sub.role == role].beer].reset_index(drop=True) for role in ROLES]
    for i in range(3):
        for j in range(i):
            if not set(result[i].beer).isdisjoint(result[j].beer):
                raise ValueError('A/B/C leakage')
    return result


def quality_gate(model, style, final):
    """A-only DESCRIPTIVE gate, always recomputed from the final native spectrum.

    No true chemical validity/identity or sensory certification is asserted.
    Singleton/zero-LOO cases are insufficient, never a pass.
    """
    s = model.ztrain[model.labels == style]
    raw = final.to_numpy(float)
    finite = np.isfinite(raw)
    z = model.transform(final)
    lo, hi = s.min(0), s.max(0)
    support = ((z < lo - 1e-8) | (z > hi + 1e-8))
    constant = np.ptp(s, axis=0) <= 1e-12
    fixed = bool(np.all(np.abs(z[:, constant] - s[0, constant]) <= 1e-8))
    ks_fraction = float(np.mean([ks_2samp(s[:, j], z[:, j], method='auto').pvalue >= .05 for j in range(z.shape[1])]))
    ratio = np.nan
    status = 'insufficient_n_A' if len(s) < 2 else 'insufficient_zero_LOO'
    if len(s) >= 2:
        scaled = s / model.gate_scale
        dd = distance(scaled, scaled)
        np.fill_diagonal(dd, np.inf)
        loo = float(np.median(dd.min(axis=1)))
        if np.isfinite(loo) and loo > 1e-12:
            ratio = float(np.median(distance(z / model.gate_scale, scaled).min(axis=1)) / loo)
            status = 'pass' if (.45 <= ratio <= 2. and finite.all() and not support.any() and fixed and ks_fraction >= .8) else 'fail'
    return dict(gate_status=status, gate_pass=(status == 'pass'), nn_ratio_A=ratio,
                ks_pass_fraction_A=ks_fraction, gate_n_A=len(s),
                finite_coordinate_fraction=float(finite.mean()),
                support_violation_fraction=float(support.mean()),
                constant_columns=int(constant.sum()), constant_columns_fixed=fixed,
                covariance_status='insufficient_n_A' if len(s) < 2 else 'estimated_on_active_columns',
                gate_evaluated_on='final_native_after_all_repairs')


def setup_gate(model):
    iqr = np.quantile(model.ztrain, .75, axis=0) - np.quantile(model.ztrain, .25, axis=0)
    positive = iqr[iqr > 1e-12]
    model.gate_scale = np.where(iqr > 1e-12, iqr, np.median(positive) if len(positive) else 1.)
    return model


class Generator(WorkingTransform):
    """New variants, entirely A-local. Not numerically equivalent to red/B."""
    def __init__(self, audit, config='per_style_copula_gate'):
        super().__init__(audit)
        if config not in NEW_CONFIGS:
            raise ValueError(config)
        self.config = config

    def fit(self, x, labels):
        super().fit(x)
        self.labels = np.asarray(labels)
        self.classes = np.unique(labels)
        self.ztrain = self.transform(x)
        self.style_parameters = {}
        for s in self.classes:
            local = self.ztrain[self.labels == s]
            active, corr = shrunk_correlation(local, lam_for(len(local)))
            self.style_parameters[s] = (active, np.linalg.cholesky(corr) if len(corr) else corr)
        return setup_gate(self)

    def _draw(self, style, n, rng):
        s = self.ztrain[self.labels == style]
        active, chol = self.style_parameters[style]
        z = np.tile(s[0], (n, 1))
        if active.any():
            if self.config == 'mean_diagonal_noise':
                z[:, active] = s[:, active].mean(0) + rng.normal(size=(n, active.sum())) * s[:, active].std(0, ddof=1)
            else:
                normal = rng.normal(size=(n, active.sum()))
                if self.config == 'per_style_copula_gate':
                    normal = matmul(normal, chol.T)
                u = np.clip(ndtr(normal), .5 / len(s), 1 - .5 / len(s))
                for k, j in enumerate(np.flatnonzero(active)):
                    z[:, j] = np.quantile(s[:, j], u[:, k])
        clipped = float(((z < s.min(0)) | (z > s.max(0))).mean())
        z = np.clip(z, s.min(0), s.max(0))
        final = self.inverse(z)
        # Explicitly fix empirical constants in native units, after inverse/repair.
        const = ~active
        constant_native = self.inverse(s[:1]).to_numpy(float)[0]
        final.iloc[:, const] = constant_native[const]
        return final, clipped

    def sample(self, style, n, rng):
        events = []
        attempts = 3 if self.config == 'per_style_copula_gate' else 1
        for attempt in range(attempts):
            final, clipped = self._draw(style, n, rng)
            gate = quality_gate(self, style, final)
            events.append(dict(attempt=attempt, clipping=clipped, **gate))
            if gate['gate_status'] != 'fail':
                break
        # No fallback to another distribution; retain failed final batch and all events.
        self.last_events = events
        self.last_quality = quality_gate(self, style, final)
        self.last_quality.update(lambda_used=lam_for(int((self.labels == style).sum())) if self.config == NEW_CONFIGS[0] else (1. if self.config == NEW_CONFIGS[1] else np.nan),
                                 attempts=len(events), clipping=clipped)
        return final, clipped


class AggregateDiagnostic:
    """A-inner-fold descriptive consistency, NOT a physical sum identity."""
    def __init__(self, a, audit, split):
        self.features = [f for f in a.columns[3:] if f not in AGGREGATES]
        oof = np.full((len(a), len(AGGREGATES)), np.nan)
        for tr, te in KFold(3, shuffle=True, random_state=SEED + 30000 + max(split, 0)).split(a):
            transform = WorkingTransform(audit).fit(a.iloc[tr][self.features])
            xt, xv = transform.transform(a.iloc[tr][self.features]), transform.transform(a.iloc[te][self.features])
            for j, f in enumerate(AGGREGATES):
                y = a.iloc[tr][f].to_numpy(float)
                observed = np.isfinite(y)
                center, scale = y[observed].mean(), y[observed].std(ddof=1)
                scale = scale if scale > 1e-10 else 1.
                reg = Ridge(alpha=10., solver='svd').fit(xt[observed], (y[observed] - center) / scale)
                oof[te, j] = stable_linear(reg, xv) * scale + center
        self.band = np.nanquantile(np.abs(oof - a[AGGREGATES].to_numpy(float)), .9, axis=0)
        self.transformer = WorkingTransform(audit).fit(a[self.features])
        x = self.transformer.transform(a[self.features])
        self.models = []
        for f in AGGREGATES:
            y = a[f].to_numpy(float)
            obs = np.isfinite(y)
            center, scale = y[obs].mean(), y[obs].std(ddof=1)
            scale = scale if scale > 1e-10 else 1.
            self.models.append((Ridge(alpha=10., solver='svd').fit(x[obs], (y[obs] - center) / scale), center, scale))

    def summarize(self, final, split, config, style):
        x = self.transformer.transform(final[self.features])
        rows = []
        for j, (f, (reg, center, scale)) in enumerate(zip(AGGREGATES, self.models)):
            observed = final[f].to_numpy(float)
            pred = stable_linear(reg, x) * scale + center
            mask = np.isfinite(observed)
            residual = np.abs(observed[mask] - pred[mask])
            rows.append(dict(split=split, config=config, style=style, feature=f,
                             n_observed=int(mask.sum()), mean_abs_residual=float(residual.mean()) if len(residual) else np.nan,
                             outside_A_inner90_fraction=float((residual > self.band[j]).mean()) if len(residual) else np.nan,
                             A_inner_abs_residual_band90=float(self.band[j]), physical_identity_verified=False,
                             evaluated_on='final_native_after_all_repairs'))
        return rows


def evaluate_style(final, model, evaluator, clf, a_s, c_s, za, nearest_real, real_accuracy, split, config, style, si, n_B, clipped):
    zg = evaluator.transform(final)
    baseline = energy(a_s, c_s)
    refdist = distance(c_s, a_s).min(axis=1)
    rng = np.random.RandomState(SEED + 200000 + split * 1000 + si)
    matches, coverages, mc = [], [], []
    for draw in range(20):
        ix = rng.choice(40, len(a_s), replace=False)
        ed = energy(zg[ix], c_s)
        coverage = float((distance(c_s, zg[ix]).min(axis=1) <= refdist).mean())
        matches.append(ed); coverages.append(coverage)
        mc.append(dict(split=split, config=config, style=style, draw=draw, n_match=len(a_s), matched_ED=ed,
                       baseline_ED=baseline, matched_coverage=coverage, indices=';'.join(str(i) for i in ix)))
    nearest = distance(zg, za).min(axis=1)
    threshold = .1 * float(np.median(nearest_real))
    diversity = float(pdist(zg).mean() / np.sqrt(zg.shape[1]))
    realdiv = float(pdist(c_s).mean() / np.sqrt(zg.shape[1])) if len(c_s) > 1 else np.nan
    corr, pairs = correlation_error(c_s, zg)
    row = dict(split=split, config=config, style=style, n_A=len(a_s), n_B=n_B, n_C=len(c_s), n_generated=40,
               matched_ED=float(np.mean(matches)), matched_ED_mcSD=float(np.std(matches, ddof=1)), baseline_ED=baseline,
               all40_ED=energy(zg, c_s), generated_recognition=float((stable_predict(clf, zg) == style).mean()), real_C_recognition=real_accuracy,
               diversity=diversity, real_diversity=realdiv, diversity_ratio=diversity / realdiv if realdiv > 0 else np.nan,
               matched_coverage=float(np.mean(coverages)), all40_coverage=float((distance(c_s, zg).min(axis=1) <= refdist).mean()),
               G_to_A_nearest_mean=float(nearest.mean()), C_to_A_nearest_mean=float(nearest_real.mean()),
               C_to_A_nearest_median=float(np.median(nearest_real)), near_copy_threshold=threshold,
               exact_copy_rate=float((nearest < 1e-8).mean()), near_copy_rate=float((nearest < threshold).mean()) if threshold > 0 else np.nan,
               clipping=clipped, finite_coordinate_fraction=float(np.isfinite(final.to_numpy(float)).mean()),
               support_violation_fraction=float(((model.transform(final) < model.low - 1e-8) | (model.transform(final) > model.high + 1e-8)).mean()),
               style_correlation_MAE=corr, style_correlation_pairs=pairs,
               style_correlation_status='insufficient_n_C' if len(c_s) < 2 else ('estimable_pairs_only' if pairs else 'no_variable_pairs'))
    return row, mc, zg


def source_paths(root, data_dir):
    q3 = root / '赛道A-啤酒/output/research_v2/q3'
    return dict(data=data_dir / '1.csv', audit=root / '赛道A-啤酒/output/q3/scale_threshold_audit.csv',
                membership=root / '赛道A-啤酒/output/q3/split_membership.csv',
                old_style=q3 / 'evaluation_by_style.csv', old_splits=q3 / 'evaluation_splits.csv',
                old_blocks=q3 / 'generation_blocks.csv', old_real=q3 / 'real_holdout_predictions.csv',
                source=root / '赛道A-啤酒/code/research_v2/q3_research.py')


def protocol():
    return dict(seed=SEED, configs=NEW_CONFIGS, targets=TARGETS, n_splits=9, n_styles=22,
                n_generated=40, matched_draws=20, sample_matching='n_A without replacement; original hzf seeds',
                main_configuration='unchanged legacy main; no posthoc winner promotion',
                lambda_rule='0.5 if n_A>=15; 0.7 if n_A>=10; 0.85 otherwise; no tuning',
                copula='per-style A working-space empirical marginal; average ranks; shrink correlation to identity, unit diagonal; constants fixed',
                gate='A-only final-native NN ratio [0.45,2], KS p>=.05 in >=80% columns, finite, style support, constants fixed',
                retries='copula: first A-gate pass of at most 3 same-lambda draws; otherwise retain last failure; controls one draw',
                insufficient='n_A<2 or zero real LOO: NA NN, never pass; n_C<2: NA style correlation',
                gate_warning='heuristic descriptive diagnostic, not chemistry/sensory validity; small-n KS low power; negative controls may pass',
                no_repair='No unknown 4sum/kcal physical identity reconstruction, no unnormalized red MMD',
                distinction='Corrected new method, NOT numeric replication of red B; old shared latent gaussian_copula distinct',
                full_data='new configs only, 200 spectra each target/config, descriptive deployment only; no Q1 prediction yet')


def run(args, observed_warnings):
    started = time.time()
    root, data_dir, out = args.baseline_root.resolve(), args.data_dir.resolve(), args.output_dir.resolve()
    if not out.is_relative_to((BASE / 'results/q3').resolve()):
        raise ValueError('Output must remain within 合并版/results/q3')
    out.mkdir(parents=True, exist_ok=True)
    paths = source_paths(root, data_dir)
    hashes = {k: sha(p) for k, p in paths.items()}
    d, audit, membership = pd.read_csv(paths['data']), pd.read_csv(paths['audit']), pd.read_csv(paths['membership'])
    features = list(d.columns[3:])
    assert len(d) == 250 and d.beer.is_unique and len(features) == 231
    assert len(membership) == 2250
    oldstyle, oldsplits = pd.read_csv(paths['old_style']), pd.read_csv(paths['old_splits'])
    oldblocks = pd.read_csv(paths['old_blocks']).set_index(['split', 'config', 'style'])
    assert len(oldstyle) == 1980 and len(oldsplits) == 90 and set(oldstyle.config) == set(OLD_CONFIGS)
    dump(out / 'protocol.json', protocol())  # Freeze operational choices BEFORE any evaluation.
    metrics, splits, mcrows, blocks, quality, events, aggregates, replay_checks = [], [], [], [], [], [], [], []
    spectra, spectrum_index = [], []
    split_ids = list(range(args.splits))
    for split in split_ids:
        a, b, c = get_roles(d, membership, split)
        evaluator = WorkingTransform(audit).fit(b[features])
        za, zb, zc = [evaluator.transform(x[features]) for x in (a, b, c)]
        clf = LogisticRegression(C=.03, class_weight='balanced', max_iter=2000, random_state=SEED).fit(zb, b.tasting_category_fine)
        realp = stable_predict(clf, zc)
        oldreal = pd.read_csv(paths['old_real'])
        expected_real = oldreal[oldreal.split == split].set_index('beer').loc[c.beer, 'prediction'].to_numpy()
        if not np.array_equal(realp, expected_real):
            raise AssertionError('B recognizer no longer reproduces frozen C predictions')
        nearest_real = distance(zc, za).min(axis=1)
        realresid = np.vstack([zc[c.tasting_category_fine.to_numpy() == s] - zc[c.tasting_category_fine.to_numpy() == s].mean(axis=0) for s in np.unique(a.tasting_category_fine)])
        aggregate = AggregateDiagnostic(a, audit, split)
        for config in OLD_CONFIGS + NEW_CONFIGS:
            is_new = config in NEW_CONFIGS
            model = (Generator(audit, config) if is_new else BaselineGenerator(audit, config)).fit(a[features], a.tasting_category_fine)
            setup_gate(model)
            rng = np.random.RandomState(SEED + split)
            local, residuals = [], []
            for si, style in enumerate(model.classes):
                final, clipped = model.sample(style, 40, rng)
                h = array_sha(final.to_numpy(float))
                block = dict(split=split, config=config, style=style, seed=SEED + split, style_order=si, n_generated=40, array_sha256=h)
                blocks.append(block)
                if not is_new:
                    expected = oldblocks.loc[(split, config, style), 'array_sha256']
                    same = bool(expected == h)
                    replay_checks.append(dict(split=split, config=config, style=style, expected_sha256=expected, actual_sha256=h, matches=same))
                    if not same:
                        raise AssertionError('Legacy replay differs; do not attach new final diagnostics to old metrics: ' + str(block))
                q = quality_gate(model, style, final)
                if is_new:
                    q.update(model.last_quality)
                    events.extend([dict(split=split, config=config, style=style, **e) for e in model.last_events])
                else:
                    q.update(lambda_used=np.nan, attempts=1, clipping=clipped)
                quality.append(dict(split=split, config=config, style=style, origin='new' if is_new else 'legacy_hash_verified_replay', **q))
                aggregates.extend(aggregate.summarize(final, split, config, str(style)))
                as_mask, cs_mask = a.tasting_category_fine.to_numpy() == style, c.tasting_category_fine.to_numpy() == style
                zg = evaluator.transform(final)
                # Correlation compared in B space, final states only. Singleton C -> NA.
                corr, pairs = correlation_error(zc[cs_mask], zg)
                quality[-1].update(style_correlation_MAE=corr, style_correlation_pairs=pairs,
                                   style_correlation_status='insufficient_n_C' if cs_mask.sum() < 2 else ('estimable_pairs_only' if pairs else 'no_variable_pairs'))
                if not is_new:
                    expected_accuracy = oldstyle[(oldstyle.split == split) & (oldstyle.config == config) & (oldstyle['style'] == style)].generated_recognition.iloc[0]
                    if abs(float((stable_predict(clf, zg) == style).mean()) - expected_accuracy) > 1e-12:
                        raise AssertionError('Stable contraction changes legacy generated recognition')
                if is_new:
                    row, mc, zg = evaluate_style(final, model, evaluator, clf, za[as_mask], zc[cs_mask], za, nearest_real,
                                                float((realp[cs_mask] == style).mean()), split, config, style, si,
                                                int((b.tasting_category_fine == style).sum()), clipped)
                    metrics.append(row); local.append(row); mcrows.extend(mc)
                    for gi, native in enumerate(final.to_numpy(float)):
                        spectra.append(native)
                        spectrum_index.append(dict(split=split, config=config, style=style, generated_index=gi))
                residuals.append(zg - zg.mean(axis=0))
            if is_new:
                corr, pairs = correlation_error(realresid, np.vstack(residuals))
                target = [r for r in local if r['style'] in TARGETS]
                sr = dict(split=split, config=config, primary_matched_ED=float(np.mean([r['matched_ED'] for r in target])),
                          primary_matched_baseline=float(np.mean([r['baseline_ED'] for r in target])), correlation_MAE=corr, correlation_pairs=pairs)
                for key in ['generated_recognition', 'diversity_ratio', 'exact_copy_rate', 'near_copy_rate', 'matched_ED', 'baseline_ED', 'clipping']:
                    sr[key] = float(np.nanmean([r[key] for r in local]))
                splits.append(sr)
        print('Completed split', split, 'legacy replay hashes verified; failures retained', flush=True)
    newstyle = write_csv(out, 'new_evaluation_by_style.csv', metrics)
    newsplits = write_csv(out, 'new_evaluation_splits.csv', splits)
    combinedstyle = pd.concat([oldstyle[oldstyle.split.isin(split_ids)].assign(origin='legacy_read_only'), newstyle.assign(origin='new')], ignore_index=True)
    combinedsplit = pd.concat([oldsplits[oldsplits.split.isin(split_ids)].assign(origin='legacy_read_only'), newsplits.assign(origin='new')], ignore_index=True)
    write_csv(out, 'evaluation_by_style.csv', combinedstyle)
    write_csv(out, 'evaluation_splits.csv', combinedsplit)
    qframe = write_csv(out, 'final_quality_by_style.csv', quality)
    write_csv(out, 'gate_attempts.csv', events)
    write_csv(out, 'final_aggregate_diagnostics.csv.gz', aggregates)
    write_csv(out, 'matched_mc.csv.gz', mcrows)
    write_csv(out, 'generation_blocks.csv', blocks)
    write_csv(out, 'legacy_replay_checks.csv', replay_checks)
    write_csv(out, 'evaluation_spectrum_index.csv', spectrum_index)
    np.savez_compressed(out / 'evaluation_spectra.npz', native=np.array(spectra), columns=np.array(features))
    summary = combinedsplit.groupby('config').agg(matched_ED=('primary_matched_ED', 'mean'), matched_ED_SD=('primary_matched_ED', 'std'),
                 matched_baseline=('primary_matched_baseline', 'mean'), correlation_MAE=('correlation_MAE', 'mean'), correlation_MAE_SD=('correlation_MAE', 'std'),
                 diversity_ratio=('diversity_ratio', 'mean'), exact_copy_rate=('exact_copy_rate', 'mean'), near_copy_rate=('near_copy_rate', 'mean')).reindex(OLD_CONFIGS + NEW_CONFIGS)
    gate_summary = qframe.groupby('config').agg(gate_pass_fraction=('gate_pass', 'mean'), gate_pass_n=('gate_pass', 'sum'),
                   gate_rows=('gate_pass', 'size'), finite_fraction=('finite_coordinate_fraction', 'mean'),
                   style_support_violation=('support_violation_fraction', 'mean'))
    gate_summary['insufficient_n'] = qframe.assign(insufficient=qframe.gate_status.str.startswith('insufficient')).groupby('config').insufficient.sum()
    summary = summary.join(gate_summary)
    write_csv(out, 'summary_metrics.csv', summary.reset_index())
    target_summary = combinedstyle[combinedstyle['style'].isin(TARGETS)].groupby(['config', 'style']).agg(matched_ED=('matched_ED', 'mean'), matched_ED_SD=('matched_ED', 'std'), baseline_ED=('baseline_ED', 'mean'), recognition=('generated_recognition', 'mean'))
    write_csv(out, 'target_styles_summary.csv', target_summary.reset_index())
    # Full-data products are separate from all held-out tables; never used to select config.
    generated, generated_index, full_quality, full_events = [], [], [], []
    for config in NEW_CONFIGS:
        m = Generator(audit, config).fit(d[features], d.tasting_category_fine)
        rng = np.random.RandomState(SEED)
        for style in TARGETS:
            g, _ = m.sample(style, 200, rng)
            generated.extend(g.to_numpy(float))
            generated_index.extend([dict(config=config, style=style, sample_id='%s_%s_%03d' % (config, style, j)) for j in range(200)])
            full_quality.append(dict(config=config, style=style, **m.last_quality))
            full_events.extend([dict(config=config, style=style, **e) for e in m.last_events])
    np.savez_compressed(out / 'final_generated_profiles.npz', native=np.asarray(generated), columns=np.array(features))
    write_csv(out, 'final_generated_index.csv', generated_index)
    write_csv(out, 'full_data_final_quality.csv', full_quality)
    write_csv(out, 'full_data_gate_attempts.csv', full_events)
    warning_counts = Counter((w.category.__name__, str(w.message), Path(w.filename).name, w.lineno) for w in observed_warnings)
    dump(out / 'warnings.json', [dict(category=k[0], message=k[1], filename=k[2], lineno=k[3], count=n) for k, n in warning_counts.items()])
    manifest = dict(protocol=protocol(), complete_nine_splits=(args.splits == 9), split_ids=split_ids,
                    input_sha256=hashes, input_locations={k: str(p) for k, p in paths.items()},
                    script_sha256=sha(Path(__file__)), versions=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, scipy=scipy.__version__, sklearn=sklearn.__version__),
                    elapsed_seconds=time.time() - started, single_thread=True, warning_count=sum(warning_counts.values()),
                    numerical_crosschecks='All frozen real C and all legacy generated recognition reproduce exactly; explicit einsum prediction and finite checks',
                    counts=dict(new_style=len(newstyle), new_splits=len(newsplits), combined_style=len(combinedstyle), combined_splits=len(combinedsplit),
                                matched_mc=len(mcrows), final_quality=len(quality), legacy_replayed=len(replay_checks), full_data_profiles=len(generated)),
                    q1_interface='not connected; chemical spectra only', baseline_unchanged=all(sha(p) == hashes[k] for k, p in paths.items()))
    assert manifest['baseline_unchanged']
    manifest['output_sha256'] = {p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file() and p.name not in ['manifest.json', 'report.md', 'verification.json', 'run.log']}
    dump(out / 'manifest.json', manifest)
    report(out, summary, manifest)
    print('Finished:', out, '; elapsed seconds:', round(time.time() - started, 2), flush=True)


def report(out, summary, manifest):
    lines = ['# Q3统一ABC探索比较', '', '**新copula是修正变体，不与旧B数字等价；旧main仍为预定基线，不按本表挑选冠军。**', '',
             '## 协议与边界', '',
             '- A生成/B训练尺度与识别器/C真实留出严格隔离；预处理、经验边际、λ、门与重试只见A。B的LogisticRegression与原hzf参数相同。',
             '- 逐风格40谱，ED用与原hzf完全相同seed的20次无放回n_A匹配；三个目标Tripel/Kriek/Lambic等权。不是只对保存的全量谱计算ED冒充留出。',
             '- 新逐风格copula用average ranks保留ties，收缩相关矩阵单位对角，常数列固定。λ按n_A分档(.5/.7/.85)，不调参；最多3次同λ批次在A最终状态门内取首个通过，否则保留末次失败。阴性对照仅一次，不针对门优化。',
             '- 训练内IQR尺度NN比[.45,2]、KS(p≥.05)列占比≥.8、有限值、风格支持域、常数固定构成启发式门。**它不是化学/品评认证，小样本KS低功效；阴性过门是局限而非程序出错。**',
             '- n_A<2或真实LOO为零时NN为NA，gate为insufficient，绝不算通过。逐style相关只在C≥2且双方可变的列对上计算，其余NA；汇总残差相关不是22风格均可估计。',
             '- 所有门/复制/相关/聚合诊断均针对最终native状态。未移植未知4sum/kcal物理恒等回归，也未移植旧B缺归一化MMD。聚合项仅A内3折Ridge的90%绝对残差带描述，不能解除physical_identity_verified=false。',
             '- 旧10配置ED/识别/复制等表只读复用；为共同最终状态门和聚合诊断，以自包含原算法重播每块40谱，全部哈希核对通过才附着诊断。旧style_bootstrap原NA保留。',
             '- 距离近复制阈值=.1×每轮C到全部A的B空间最近距离中位数，是事后指标，不参与门或重试。精确复制按B空间1e-8容差，非隐私证明。',
             '- 9轮复用原250款且数据已探索；SD是划分敏感性，不是独立批次置信区间；20次MC亦不是新增实样本。', '',
             '## 完整配置结果', '', '|配置|三目标匹配ED↓|轮间SD|相关MAE↓|精确复制率|最终A门通过/全部|不足|', '|---|---:|---:|---:|---:|---:|---:|']
    for name, row in summary.iterrows():
        lines.append('|%s|%.6f|%.6f|%.6f|%.4f|%d/%d|%d|' % (name, row.matched_ED, row.matched_ED_SD, row.correlation_MAE, row.exact_copy_rate, row.gate_pass_n, row.gate_rows, row.insufficient_n))
    baseline = summary.loc['main', 'matched_baseline']
    newstyle = pd.read_csv(out / 'new_evaluation_by_style.csv')
    collapsed = newstyle[(newstyle.config == NEW_CONFIGS[0]) & (newstyle.n_A == 1)]
    copy_n = int((collapsed.exact_copy_rate > 0).sum())
    warning_n = manifest['warning_count']
    lines.extend(['', '三目标A真实子样本对C匹配参照ED=%.6f。该参照不是必须击败的真理门槛；不隐藏未胜或门失败。' % baseline,
                  '', '## 负结果与诊断局限', '',
                  '- 新copula没有改善旧main的三目标匹配ED，且与独立边际近似；不能据此宣称加入相关结构带来生成质量提升。逐目标结果完整保留。',
                  '- 三个新配置在可判定风格块上同样通过A门：阴性也被接收，门不能单独辨别相关结构或总体真实性。旧配置的零通过主要来自更严格的逐style支持域/常数要求，不表示旧谱化学无效；该门偏向按A风格范围裁剪的构造。',
                  '- 新copula有%d个n_A=1块，全部为单点/插补点塌缩、门状态insufficient；其中%d块在B空间复制指标为100%%，另外块可能仅因缺失值A局部插补而未被标记精确复制，并非产生了可验证新颖性。' % (len(collapsed), copy_n),
                  '- 本轮记录%d条数值警告，见[warnings](<warnings.json>)（主要为本机sklearn训练内部matmul浮点标记）。没有全局吞掉警告：线性预测改用显式einsum并拒绝非有限输出；全部旧C识别和旧10配置生成识别率均严格复现，全部旧化学谱块哈希一致。警告不被包装成统计成功。' % warning_n,
                  '- 聚合带外率低不等于物理正确，近/精确复制低也不等于隐私或无记忆。重试预算copula最多3批、阴性1批不同，因此门通过差异亦不能作无偏算法排名。',
                  '', '## 机器表与全量部署', '',
                  '- [新配置逐style](<new_evaluation_by_style.csv>) / [逐split](<new_evaluation_splits.csv>)；[13配置同口径表](<evaluation_by_style.csv>) / [split](<evaluation_splits.csv>) / [摘要SD](<summary_metrics.csv>)。',
                  '- [全部最终质量门与逐style相关](<final_quality_by_style.csv>)、[重试全记录](<gate_attempts.csv>)、[最终聚合经验诊断](<final_aggregate_diagnostics.csv.gz>)。',
                  '- [20次匹配与索引](<matched_mc.csv.gz>)、[全部新评估化学谱](<evaluation_spectra.npz>)及[对应索引](<evaluation_spectrum_index.csv>)，可重算而不只保存获胜谱。',
                  '- [旧配置重播哈希](<legacy_replay_checks.csv>)、[全部块哈希](<generation_blocks.csv>)、[协议](<protocol.json>)、[输入输出/版本manifest](<manifest.json>)。',
                  '- [全量新配置1800谱](<final_generated_profiles.npz>)及[索引](<final_generated_index.csv>)：每个新配置×三个目标×200；是描述性部署，未混入留出。未连接Q1预测接口，没有宣称预测感官或可酿造保证。',
                  '', '## 复现', '', '```bash',
                  '/usr/bin/python3 合并版/code/q3_compare.py --data-dir /path/to/附件',
                  '/usr/bin/python3 合并版/code/q3_compare.py --data-dir /path/to/附件 --verify-only',
                  '/usr/bin/python3 -B 合并版/code/test_q3_compare.py', '```',
                  '', '默认baseline-root=合并版/baseline/hzf；首跑使用外部2026初赛，具体位置和哈希见manifest。可覆盖--baseline-root，但不写基线。',
                  '本次完整九轮状态：%s。' % manifest['complete_nine_splits']])
    (out / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def verify(args):
    out = args.output_dir.resolve()
    manifest = json.loads((out / 'manifest.json').read_text())
    paths = source_paths(args.baseline_root.resolve(), args.data_dir.resolve())
    checks = dict(inputs_match=all(sha(paths[k]) == h for k, h in manifest['input_sha256'].items()),
                  script_matches=sha(Path(__file__)) == manifest['script_sha256'],
                  outputs_match=all(sha(out / p) == h for p, h in manifest['output_sha256'].items()))
    style = pd.read_csv(out / 'new_evaluation_by_style.csv')
    quality = pd.read_csv(out / 'final_quality_by_style.csv')
    replay = pd.read_csv(out / 'legacy_replay_checks.csv')
    checks.update(new_style_rows=len(style) == 3 * 22 * len(manifest['split_ids']),
                  all_legacy_replays_match=bool(replay.matches.all()),
                  insufficient_never_pass=not quality.loc[quality.gate_status.str.startswith('insufficient'), 'gate_pass'].any(),
                  all_gates_final=bool((quality.gate_evaluated_on == 'final_native_after_all_repairs').all()),
                  all_n_match_A=bool((pd.read_csv(out / 'matched_mc.csv.gz').groupby(['split', 'config', 'style']).n_match.first().to_numpy() == style.set_index(['split', 'config', 'style']).sort_index().n_A.to_numpy()).all()))
    spectra = np.load(out / 'evaluation_spectra.npz')
    saved_native = spectra['native']
    index = pd.read_csv(out / 'evaluation_spectrum_index.csv')
    blocks = pd.read_csv(out / 'generation_blocks.csv')
    hashes_ok = True
    for (split, config, s), rows in index.groupby(['split', 'config', 'style'], sort=False):
        expected = blocks[(blocks.split == split) & (blocks.config == config) & (blocks['style'] == s)].array_sha256.iloc[0]
        hashes_ok &= array_sha(saved_native[rows.index]) == expected
    checks['saved_new_spectrum_hashes_match'] = bool(hashes_ok)
    # Independent recomputation from all SAVED final spectra, not rerun metrics.
    d, audit, membership = pd.read_csv(paths['data']), pd.read_csv(paths['audit']), pd.read_csv(paths['membership'])
    features = list(d.columns[3:])
    mc = pd.read_csv(out / 'matched_mc.csv.gz').set_index(['split', 'config', 'style']).sort_index()
    expected_style = style.set_index(['split', 'config', 'style'])
    expected_quality = quality.set_index(['split', 'config', 'style'])
    groups = index.groupby(['split', 'config', 'style'], sort=False).groups
    max_ed_error, max_copy_error, matched_count = 0., 0., 0
    without_replacement, gates_match = True, True
    for split in manifest['split_ids']:
        a, b, c = get_roles(d, membership, split)
        evaluator = WorkingTransform(audit).fit(b[features])
        za, zc = evaluator.transform(a[features]), evaluator.transform(c[features])
        for config in NEW_CONFIGS:
            model = Generator(audit, config).fit(a[features], a.tasting_category_fine)
            for s in model.classes:
                key = (split, config, s)
                native = pd.DataFrame(saved_native[groups[key]], columns=features)
                zg = evaluator.transform(native)
                cs = zc[c.tasting_category_fine.to_numpy() == s]
                expected = expected_style.loc[key]
                max_ed_error = max(max_ed_error, abs(energy(zg, cs) - expected.all40_ED))
                for _, draw in mc.loc[key].iterrows():
                    ix = [int(i) for i in draw['indices'].split(';')]
                    without_replacement &= len(ix) == len(set(ix)) == int(expected.n_A) and min(ix) >= 0 and max(ix) < 40
                    max_ed_error = max(max_ed_error, abs(energy(zg[ix], cs) - draw.matched_ED))
                    matched_count += 1
                exact = float((distance(zg, za).min(axis=1) < 1e-8).mean())
                max_copy_error = max(max_copy_error, abs(exact - expected.exact_copy_rate))
                actual_gate = quality_gate(model, s, native)
                eq = expected_quality.loc[key]
                gates_match &= (actual_gate['gate_status'] == eq.gate_status and actual_gate['gate_pass'] == eq.gate_pass and
                                abs(actual_gate['support_violation_fraction'] - eq.support_violation_fraction) < 1e-12)
    checks.update(saved_spectra_ED_recomputed=bool(max_ed_error < 1e-12), saved_spectra_copy_recomputed=bool(max_copy_error < 1e-12),
                  matched_sampling_without_replacement=bool(without_replacement), final_gates_independently_recomputed=bool(gates_match))
    full = np.load(out / 'final_generated_profiles.npz')['native']
    checks['full_deployment_finite_separate'] = full.shape == (1800, len(features)) and bool(np.isfinite(full).all())
    evidence = dict(**checks, independent_recompute=dict(matched_draws=matched_count, max_absolute_ED_error=max_ed_error, max_absolute_copy_error=max_copy_error))
    dump(out / 'verification.json', evidence)
    print(json.dumps(evidence, indent=2))
    if not all(checks.values()):
        raise AssertionError('Verification failed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-root', type=Path, default=BASE / 'baseline/hzf')
    parser.add_argument('--data-dir', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, default=BASE / 'results/q3')
    parser.add_argument('--splits', type=int, choices=range(1, 10), default=9, help='Smoke runs must use a separate subdirectory')
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.splits != 9 and args.output_dir.resolve() == (BASE / 'results/q3').resolve():
        parser.error('Use --output-dir 合并版/results/q3/smoke for a partial run')
    with threadpool_limits(limits=1):
        if args.verify_only:
            verify(args)
        else:
            with warnings.catch_warnings(record=True) as observed:
                warnings.simplefilter('always')
                run(args, observed)


if __name__ == '__main__':
    main()
