# AI-assisted research implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
# Frozen exploratory protocol; no original 0-6 scores or brewing/sensory guarantees.
"""Q3 v2. /usr/bin/python3 .../q3_research.py [--verify-only] [--replay].
Writes only output/research_v2/q3. Does not call any legacy main/output function.
"""
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / '赛道A-啤酒/output/research_v2/q3'
OUT.mkdir(parents=True, exist_ok=True)
for _name in ['OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
              'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[_name] = '1'
os.environ['MPLCONFIGDIR'] = str(OUT / '.mplconfig')
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import platform
import time
import warnings
from collections import Counter
import numpy as np
import pandas as pd
import scipy
from scipy.spatial.distance import cdist, pdist
from scipy.special import ndtri
from scipy.stats import rankdata
from scipy.optimize import minimize
import sklearn
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

PROTOCOL = ROOT / '赛道A-啤酒/code/research_v2/protocol.json'
EXPECTED_PROTOCOL = '640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
EVIDENCE = ROOT / '赛道A-啤酒/output/research_v2/evidence'
LEGACY = ROOT / '赛道A-啤酒/output/q3'
DATA = ROOT / '题目/初赛赛题/赛道A/附件/1.csv'
SEED = 20261023
TARGETS = ['Tripel', 'Kriek', 'Lambic']
DEFECTS = ['DMS', 'X2.3.butanedione', 'X4VG', 'X.E..2.nonenal',
           'acetaldehyde', 'DES', 'H2S', 'MeSH', 'SO2.mg.L.']
AGGREGATES = ['kcalperc', 'esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum']
CONFIGS = ['main', 'no_mean_shrink', 'strong_shrink', 'diagonal',
           'low_temperature', 'full_temperature', 'style_bootstrap',
           'shared_residual_bootstrap', 'factor_gaussian_rank8', 'gaussian_copula']
LEGACY_CONFIG = {'main': (2., 'shared', .65), 'no_mean_shrink': (0., 'shared', .65),
                 'strong_shrink': (10., 'shared', .65), 'diagonal': (2., 'diagonal', .65),
                 'low_temperature': (2., 'shared', .35), 'full_temperature': (2., 'shared', 1.)}
ROLES = ['A_generator', 'B_recognizer', 'C_real_holdout']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(a):
    a = np.array(a, dtype='<f8', order='C', copy=True)
    a[np.isnan(a)] = np.nan
    return hashlib.sha256(a.tobytes()).hexdigest()


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2,
                                      allow_nan=False), encoding='utf-8')


def csv(name, rows):
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    if name.endswith('.gz'):
        frame.to_csv(OUT / name, index=False, compression={'method': 'gzip', 'mtime': 0})
    else:
        frame.to_csv(OUT / name, index=False)
    return frame


def baseline_check():
    manifest = json.loads((OUT.parent / 'baseline_manifest.json').read_text())
    bad = [p for p, h in manifest['files'].items() if not (ROOT / p).is_file() or sha(ROOT / p) != h]
    return {'file_count': len(manifest['files']), 'unchanged': not bad, 'changed': bad}


def load_inputs():
    assert sha(PROTOCOL) == EXPECTED_PROTOCOL, 'Frozen protocol changed'
    protocol = json.loads(PROTOCOL.read_text())
    assert protocol['q3']['configs'] == CONFIGS
    assert protocol['q3']['migration']['candidate_count_per_source'] == 64
    d = pd.read_csv(DATA)
    tab = pd.read_csv(LEGACY / 'scale_threshold_audit.csv')
    membership = pd.read_csv(LEGACY / 'split_membership.csv')
    defectmeta = pd.read_csv(EVIDENCE / 'protected_defect_units_thresholds.csv').set_index('field')
    gate = pd.read_csv(EVIDENCE / 'aggregate_formula_gate.csv')
    assert len(d) == 250 and d.beer.is_unique and len(d.columns[3:]) == 231
    assert len(membership) == 2250 and set(gate.field) == set(AGGREGATES)
    assert not gate.formula_verified.any(), 'Formula gate changed; do not invent an amendment'
    return d, tab, membership, defectmeta


class WorkingTransform:
    """Exact v1 train-local monotone working transformation; unknown native stays native."""
    def __init__(self, audit):
        self.audit = audit.set_index('feature') if 'feature' in audit.columns else audit

    def fit(self, x):
        self.columns = list(x.columns)
        a = x.to_numpy(float)
        self.median = np.nanmedian(a, axis=0)
        assert np.isfinite(self.median).all(), 'An all-NA training column cannot be silently repaired'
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
    # Explicit contractions avoid previously observed macOS BLAS matmul warnings.
    return np.einsum('ij,jk->ik', a, b, optimize=False)


class Generator(WorkingTransform):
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
            available = int(np.sum(singular > 1e-10))
            self.rank = min(8, available)
            self.loadings = vt[:self.rank].T * (singular[:self.rank] / np.sqrt(len(x) - 1))
            total_var = np.var(residuals, axis=0, ddof=1)
            self.noise_sd = np.sqrt(np.maximum(total_var - (self.loadings ** 2).sum(axis=1), 1e-6))
        if self.config == 'gaussian_copula':
            latent = np.column_stack([ndtri((rankdata(v, method='average') - .5) / len(x))
                                      for v in self.ztrain.T])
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
            # Preserve original missingness; exact empirical copy is the positive control.
            return self.native_train.iloc[ix].reset_index(drop=True), 0.
        if self.config == 'shared_residual_bootstrap':
            z = self.means[style] + self.residuals[rng.randint(len(self.residuals), size=n)]
        elif self.config == 'factor_gaussian_rank8':
            z = (self.means[style] + self.temp * (
                matmul(rng.normal(size=(n, self.rank)), self.loadings.T) +
                rng.normal(size=(n, p)) * self.noise_sd))
        elif self.config == 'gaussian_copula':
            q = self.copula_means[style] + self.temp * matmul(rng.normal(size=(n, p)), self.copula_chol.T)
            clipped = np.mean(np.column_stack([(q[:, j] < k[0]) | (q[:, j] > k[-1])
                                               for j, k in enumerate(self.copula_knots)]))
            z = np.column_stack([np.interp(q[:, j], self.copula_knots[j], self.copula_values[j])
                                 for j in range(p)])
            return self.inverse(z), float(clipped)
        else:
            z = self.means[style] + self.temp * matmul(rng.normal(size=(n, p)), self.chol.T)
        clipped = float(((z < self.low) | (z > self.high)).mean())
        return self.inverse(np.clip(z, self.low, self.high)), clipped


def distance(a, b):
    return cdist(a, b) / np.sqrt(a.shape[1])


def energy(a, b):
    return float(2 * distance(a, b).mean() - distance(a, a).mean() - distance(b, b).mean())


def correlation(a):
    r = a - a.mean(axis=0)
    cov = np.einsum('ij,ik->jk', r, r, optimize=False)
    den = np.sqrt(np.outer(np.diag(cov), np.diag(cov)))
    return np.divide(cov, den, out=np.full_like(cov, np.nan), where=den > 1e-15)


def get_roles(d, membership, split):
    bybeer = d.set_index('beer', drop=False)
    sub = membership[membership.split == split]
    assert len(sub) == 250 and sub.beer.is_unique
    result = [bybeer.loc[sub[sub.role == role].beer].reset_index(drop=True) for role in ROLES]
    assert set(result[0].beer).isdisjoint(result[1].beer)
    assert set(result[0].beer).isdisjoint(result[2].beer)
    assert set(result[1].beer).isdisjoint(result[2].beer)
    return result


class AggregateDiagnostic:
    """Statistical predictability only; all five physical identities remain unverified."""
    def __init__(self, a, audit, split):
        self.features = [f for f in a.columns[3:] if f not in AGGREGATES]
        self.foldrows = []
        oof = np.full((len(a), len(AGGREGATES)), np.nan)
        kfold = KFold(3, shuffle=True, random_state=SEED + 30000 + max(split, 0))
        for fold, (tr, te) in enumerate(kfold.split(a)):
            transform = WorkingTransform(audit).fit(a.iloc[tr][self.features])
            xt, xv = transform.transform(a.iloc[tr][self.features]), transform.transform(a.iloc[te][self.features])
            for j, f in enumerate(AGGREGATES):
                y = a.iloc[tr][f].to_numpy(float)
                observed = np.isfinite(y)
                center, scale = np.mean(y[observed]), np.std(y[observed], ddof=1)
                scale = scale if scale > 1e-10 else 1.
                reg = Ridge(alpha=10., solver='svd').fit(xt[observed], (y[observed] - center) / scale)
                oof[te, j] = reg.predict(xv) * scale + center
            self.foldrows.extend([dict(split=split, fold=fold, beer=int(a.iloc[k].beer), role='validation') for k in te])
        yall = a[AGGREGATES].to_numpy(float)
        self.band = np.nanquantile(np.abs(oof - yall), .9, axis=0)
        self.scale_y = np.nanstd(yall, axis=0, ddof=1)
        self.scale_y = np.where(self.scale_y > 1e-10, self.scale_y, 1.)
        self.oofrows = []
        for i in range(len(a)):
            for j, f in enumerate(AGGREGATES):
                self.oofrows.append(dict(split=split, beer=int(a.iloc[i].beer), feature=f,
                    observed=yall[i, j], prediction=oof[i, j], residual=yall[i, j] - oof[i, j],
                    abs_residual_band90=self.band[j], scale_y_train=self.scale_y[j]))
        self.transformer = WorkingTransform(audit).fit(a[self.features])
        x = self.transformer.transform(a[self.features])
        self.models, self.yparameters = [], []
        for f in AGGREGATES:
            y = a[f].to_numpy(float)
            observed = np.isfinite(y)
            center, scale = y[observed].mean(), y[observed].std(ddof=1)
            scale = scale if scale > 1e-10 else 1.
            self.models.append(Ridge(alpha=10., solver='svd').fit(x[observed], (y[observed] - center) / scale))
            self.yparameters.append((center, scale))

    def summarize(self, frame, split, role, config='', style='all'):
        x = self.transformer.transform(frame[self.features])
        predicted = np.column_stack([reg.predict(x) * par[1] + par[0]
                                     for reg, par in zip(self.models, self.yparameters)])
        observed = frame[AGGREGATES].to_numpy(float)
        rows = []
        for j, f in enumerate(AGGREGATES):
            mask = np.isfinite(observed[:, j])
            residual = observed[mask, j] - predicted[mask, j]
            rows.append(dict(split=split, role=role, config=config, style=style, feature=f,
                n_observed=int(mask.sum()), mean_abs_residual=float(np.abs(residual).mean()) if len(residual) else np.nan,
                mean_abs_standardized_residual=float(np.abs(residual).mean() / self.scale_y[j]) if len(residual) else np.nan,
                outside_A_inner90_fraction=float((np.abs(residual) > self.band[j]).mean()) if len(residual) else np.nan,
                A_inner_abs_residual_band90=float(self.band[j]), physical_identity_verified=False))
        return rows


def objective_values(m, original, final):
    z = m.transform(original)[0]
    v = m.transform(final)[0]
    delta = m.means['Tripel'] - m.means['Pils/Lager']
    difference = (v - m.means['Tripel']) - (z - m.means['Pils/Lager'])
    if np.linalg.norm(delta) > 1e-15:
        e = delta / np.linalg.norm(delta)
        difference = difference - np.dot(difference, e) * e
    p = len(z)
    return (float(np.linalg.norm(v - m.means['Tripel']) / np.sqrt(p)),
            float(np.linalg.norm(v - z) / np.sqrt(p)),
            float(np.linalg.norm(difference) / np.sqrt(p)))


def nondominated(vals, feasible, tol=1e-10):
    vals = np.asarray(vals)
    out = np.zeros(len(vals), dtype=bool)
    ids = np.flatnonzero(feasible)
    for i in ids:
        dominates = np.all(vals[ids] <= vals[i] + tol, axis=1) & np.any(vals[ids] < vals[i] - tol, axis=1)
        out[i] = not dominates.any()
    return out


def choose_candidate(rows, budget):
    base = rows[0]['dT']
    eligible = [r for r in rows if r['feasible'] and r['finite_native'] and
                r['dChange'] <= budget and r['dID'] <= budget and r['dT'] < base - 1e-12]
    if not eligible:
        return 0
    return int(min(eligible, key=lambda r: (r['dT'], r['dChange'], r['dID'], r['alpha'], r['rho']))['candidate_index'])


def physical(native, f, meta):
    return 10. ** native if meta.loc[f, 'stored_scale'] == 'log10' else native


def migration_group(m, source, split, evaluator, clf, defectmeta):
    features = m.columns
    idx = np.array([features.index(f) for f in DEFECTS])
    precision = np.linalg.inv(m.cov[np.ix_(idx, idx)])
    adjustment = matmul(m.cov[:, idx], precision)
    records, defects, profiles, budgets, selections = [], [], [], [], []
    for _, srow in source.iterrows():
        original = pd.DataFrame([srow[features].to_numpy(float)], columns=features)
        z = m.transform(original)[0]
        capframe = original.copy()
        unknown = []
        for f in DEFECTS:
            if pd.isna(original[f].iloc[0]):
                assert m.raw[features.index(f)], 'Missing non-raw defect cannot be certified'
                capframe[f] = 0.
                unknown.append(f)
        cap = m.transform(capframe)[0, idx]
        grid = [(0., 1.)] + [(a, r) for a in list(np.arange(1, 21) / 20.) + [1.25] for r in [0., .5, 1.]]
        local, local_profiles = [], []
        for ci, (alpha, rho) in enumerate(grid):
            if alpha == 0:
                unprojected = conditioned = final = original.copy()
                success, status, iterations, clipped = True, 'exact_source_fallback', 0, 0.
                solver_objective, projected_gradient, upper_violation = 0., 0., 0.
                support_conflict = int(((z < m.low - 1e-9) | (z > m.high + 1e-9)).sum())
            else:
                u = (1 - alpha) * z + alpha * (m.means['Tripel'] + rho * (z - m.means['Pils/Lager']))
                fun = lambda q: .5 * np.dot(q - u[idx], np.dot(precision, q - u[idx]))
                jac = lambda q: np.dot(precision, q - u[idx])
                opt = minimize(fun, np.minimum(u[idx], cap), jac=jac, method='L-BFGS-B',
                               bounds=[(None, b) for b in cap],
                               options={'ftol': 1e-12, 'gtol': 1e-9, 'maxiter': 1000})
                conditioned_z = u + np.einsum('ij,j->i', adjustment, opt.x - u[idx], optimize=False)
                v = np.clip(conditioned_z, m.low, m.high)
                clipped = float(np.mean(np.abs(v - conditioned_z) > 1e-12))
                v[idx] = np.minimum(v[idx], cap)
                unprojected, conditioned, final = m.inverse(u[None, :]), m.inverse(conditioned_z[None, :]), m.inverse(v[None, :])
                for f in unknown:
                    final[f] = 0.  # Assumption, not a recovered/observed source value.
                success, status, iterations = bool(opt.success), str(opt.message), int(opt.nit)
                solver_objective = float(opt.fun)
                gradient = jac(opt.x)
                projected_gradient = float(np.max(np.abs(opt.x - np.minimum(opt.x - gradient, cap))))
                upper_violation = float(np.maximum(opt.x - cap, 0).max())
                support_conflict = int(((v < m.low - 1e-9) | (v > m.high + 1e-9)).sum())
            finite = bool(np.isfinite(final.to_numpy(float)).all())
            observed_checks = []
            cid = '%s_%s_%02d' % (split, int(srow.beer), ci)
            for f in DEFECTS:
                x0 = float(original[f].iloc[0])
                x1 = float(final[f].iloc[0])
                a, b = physical(x0, f, defectmeta), physical(x1, f, defectmeta)
                known = bool(np.isfinite(a))
                passed = bool(np.isfinite(b) and b <= a + 1e-9) if known else None
                if known:
                    observed_checks.append(passed)
                dr = dict(split=split, source_beer=int(srow.beer), candidate_index=ci, candidate_id=cid,
                    feature=f, unit=defectmeta.loc[f, 'unit'], source=a, output=b, delta=b - a,
                    source_observed=known, concentration_nonincrease=passed,
                    missing_source_policy='observed' if known else ('exact_original_NA' if alpha == 0 else 'zero_nonnegative_assumption'),
                    threshold_mean=defectmeta.loc[f, 'threshold_mean'], threshold_median=defectmeta.loc[f, 'threshold_median'])
                for convention in ['mean', 'median']:
                    threshold = dr['threshold_' + convention]
                    dr['source_excess_' + convention] = max(a - threshold, 0) if np.isfinite(a) and np.isfinite(threshold) else np.nan
                    dr['output_excess_' + convention] = max(b - threshold, 0) if np.isfinite(b) and np.isfinite(threshold) else np.nan
                defects.append(dr)
            feasible = bool(all(observed_checks) and (finite or alpha == 0))
            dt, dc, di = objective_values(m, original, final)
            duplicate = next((j for j, prev in enumerate(local_profiles)
                              if np.allclose(prev[2], final.to_numpy(float), atol=1e-10, rtol=0, equal_nan=True)), None)
            row = dict(split=split, source_beer=int(srow.beer), candidate_index=ci, candidate_id=cid,
                alpha=float(alpha), rho=float(rho), dT=dt, dChange=dc, dID=di,
                feasible=feasible, finite_native=finite, observed_nonincrease=bool(all(observed_checks)),
                observed_defect_n=len(observed_checks), unknown_defect_n=len(unknown),
                fully_observed_certificate=(len(unknown) == 0), unknown_fields=';'.join(unknown),
                rejection_reason='' if feasible else ('nonfinite_output' if not finite else 'observed_defect_increase'),
                solver_success=success, solver_status=status, solver_iterations=iterations,
                solver_objective=solver_objective, solver_projected_gradient_inf=projected_gradient,
                solver_upper_violation_max=upper_violation,
                optimization_global_optimum_claim=False,
                repair_clipped_coordinate_fraction=clipped, final_support_conflict_n=support_conflict,
                duplicate_of=duplicate, fallback=(ci == 0))
            local.append(row)
            local_profiles.append((unprojected.to_numpy(float), conditioned.to_numpy(float), final.to_numpy(float)))
        vals = np.array([[r['dT'], r['dChange'], r['dID']] for r in local])
        pareto = nondominated(vals, [r['feasible'] for r in local])
        choice = choose_candidate(local, .5)
        for i, r in enumerate(local):
            r['pareto'] = bool(pareto[i])
            r['selected'] = i == choice
        for budget in [.25, .5, 1.]:
            chosen = choose_candidate(local, budget)
            budgets.append(dict(split=split, source_beer=int(srow.beer), budget=budget,
                candidate_index=chosen, alpha=local[chosen]['alpha'], rho=local[chosen]['rho'],
                dT=local[chosen]['dT'], dChange=local[chosen]['dChange'], dID=local[chosen]['dID'],
                fallback=chosen == 0))
        # External B scoring occurs strictly AFTER Pareto and representative selection.
        native_all = pd.DataFrame(np.vstack([p[2] for p in local_profiles]), columns=features)
        z_b = evaluator.transform(native_all)
        prediction, probabilities = clf.predict(z_b), clf.predict_proba(z_b)
        ti = list(clf.classes_).index('Tripel')
        for i, r in enumerate(local):
            r['B_prediction'] = str(prediction[i])
            r['B_target_probability'] = float(probabilities[i, ti])
            r['B_target_distance'] = float(np.linalg.norm(z_b[i] - evaluator.means['Tripel']) / np.sqrt(len(features)))
        selections.append(dict(local[choice], source_dT=local[0]['dT'],
            source_B_target_probability=local[0]['B_target_probability'],
            source_B_target_distance=local[0]['B_target_distance'],
            source_B_target_prediction=local[0]['B_prediction'],
            pareto_candidate_n=int(pareto.sum())))
        records.extend(local)
        profiles.extend(local_profiles)
    return records, defects, profiles, budgets, selections


def savefig(fig, name):
    for ext in ['png', 'pdf', 'svg']:
        fig.savefig(OUT / (name + '.' + ext), dpi=180, bbox_inches='tight')
    plt.close(fig)


def figures_and_report(style, splits, migrations, selected, aggregates, manifest):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'pdf.fonttype': 42, 'svg.fonttype': 'none'})
    target = style[style['style'].isin(TARGETS)]
    summary = splits.groupby('config', sort=False).agg(
        matched_ED=('primary_matched_ED', 'mean'), matched_ED_SD=('primary_matched_ED', 'std'),
        matched_baseline=('primary_matched_baseline', 'mean'), recognition=('generated_recognition', 'mean'),
        diversity_ratio=('diversity_ratio', 'mean'), correlation_MAE=('correlation_MAE', 'mean'),
        exact_copy=('exact_copy_rate', 'mean'), near_copy=('near_copy_rate', 'mean'))
    summary = summary.reindex(CONFIGS)
    csv('summary_metrics.csv', summary.reset_index())
    csv('target_styles_summary.csv', target.groupby(['config', 'style'], sort=False).mean(numeric_only=True).reset_index())
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6))
    for ax, col, title in zip(axes, ['matched_ED', 'diversity_ratio', 'exact_copy'],
                              ['Three-target matched ED (lower)', 'All-style diversity ratio', 'Numeric exact-copy rate']):
        ax.barh(CONFIGS, summary[col], color=['#cb7257' if c == 'style_bootstrap' else '#397b9c' for c in CONFIGS])
        ax.set_title(title)
    axes[0].axvline(summary.matched_baseline.iloc[0], color='black', ls='--', label='A vs C')
    axes[0].legend(frameon=False)
    axes[1].axvline(1, color='black', ls='--')
    fig.tight_layout()
    savefig(fig, 'generation_comparison')
    final = migrations[migrations.split == -1]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    colors = plt.cm.tab20(np.linspace(0, 1, final.source_beer.nunique()))
    for (beer, group), color in zip(final.groupby('source_beer'), colors):
        axes[0].scatter(group.dChange, group.dT, s=8, alpha=.13, color=color)
        p = group[group.pareto]
        axes[0].scatter(p.dChange, p.dT, s=17, alpha=.8, color=color)
        s = group[group.selected].iloc[0]
        axes[0].scatter([s.dChange], [s.dT], marker='*', s=85, color=color, edgecolor='black', linewidth=.5)
        axes[1].scatter([s.dChange], [s.dID], color=color, s=30, label=str(beer))
    axes[0].set(xlabel='Source displacement', ylabel='A target distance', title='All candidates, Pareto and fixed-budget choices')
    axes[1].set(xlabel='Source displacement', ylabel='Orthogonal identity loss', title='0.5 is a statistical budget, NOT safety')
    axes[1].axvline(.5, color='gray', ls='--'); axes[1].axhline(.5, color='gray', ls='--')
    fig.tight_layout(); savefig(fig, 'migration_pareto')
    external = selected[selected.split >= 0]
    source_rate = float((external.source_B_target_prediction == 'Tripel').mean())
    selected_rate = float((external.B_prediction == 'Tripel').mean())
    full = selected[selected.split == -1]
    main = summary.loc['main']
    lines = ['# Q3 v2：小样本生成对照与多目标迁移', '',
        '**这是同一250款啤酒、看过v1后的探索性再分析，不是新外部验证。**', '',
        '## 冻结规格与实测执行', '',
        '- 协议SHA256：`%s`。Python %s；单线程；旧9个A/B/C成员和顺序不变。' % (EXPECTED_PROTOCOL, platform.python_version()),
        '- 十个配置均计算、全部保留；每轮22风格各40谱，共79,200评估谱。最终三个目标每配置各200，共6,000谱。',
        '- 主指标是三个目标风格等权、20次固定无放回n_A样本匹配的经验ED；B独立拟合距离标度/识别器，C不选择配置或迁移参数。',
        '- 9轮共享原250啤酒，SD只是重划分敏感性；20次MC也不是新增实样本或置信区间。', '',
        '## 生成比较：完整候选而非只报获胜者', '',
        '|配置|三目标匹配ED↓|轮间SD|22风格多样性比|22风格精确复制率|',
        '|---|---:|---:|---:|---:|']
    for config, row in summary.iterrows():
        lines.append('|%s|%.6f|%.6f|%.4f|%.4f|' % (config, row.matched_ED, row.matched_ED_SD, row.diversity_ratio, row.exact_copy))
    lines.extend(['', '样本数匹配A实谱对C基线ED为%.6f；main为%.6f。' % (main.matched_baseline, main.matched_ED),
        '风格bootstrap是记忆阳性对照，保留被抽原行的NA；其复制率/缺失和重复不是新算法成功。共享残差bootstrap无额外温度；因子模型rank≤8，剩余方差对角噪声；copula只用A经验边际。',
        '所有配置的识别率、全40谱ED、匹配coverage、相关误差、裁剪和支持域计数保留于[逐风格指标](<evaluation_by_style.csv>)和[逐轮指标](<evaluation_splits.csv>)。识别率提高可能来自集中到风格中心，不能单凭该指标宣称真实。',
        '近复制阈值=.1×每轮C到全部A最近B空间距离的中位数，仅用于事后报告；退化阈值NA。距离和复制率不是隐私或无记忆保证。', '',
        '## 五项聚合：没有公式就不能伪造恒等', '',
        'kcalperc和四sum都是计算属性，但本轮证据未识别完整组分/权重/单位/构造次序。五项formula_verified均为false，未实施物理恒等投影。',
        '另用排除全部五聚合项的226维基础特征、A内3折Ridge(alpha=10)预测每项，目标仅用观测值拟合。90%绝对OOF残差带是描述性的经验一致性诊断，既不是严格预测区间，也不是质量守恒/正确公式。所有预处理在相应训练内。',
        'B/C及每配置每风格的经验带外率完整保留于[聚合经验诊断](<aggregate_diagnostics.csv.gz>)；带内不能解除公式unknown。', '',
        '## 多目标迁移、约束代价与回退', '',
        '主迁移生成器预定为main，不根据C选择。每源64候选：alpha=0唯一原NA谱，加alpha=.05…1/1.25、rho=0/.5/1。Gaussian条件投影后支持域repair，不声称含支持域约束的全局QP最优。',
        '三个最小化目标为A目标距离、源位移和正交风格主方向的残差损失；最后一项仅为统计个体性定义，不等于感官个体性。逐源Pareto保留重复标识和全部失败/拒绝原因。',
        '固定代表只在位移≤.5、残差损失≤.5内最小目标距离，须严格改善，否则精确回退。预算是统计尺度，不是物理安全阈值。',
        '- 外层C源共%d次出现：B独立Tripel识别率 %.4f → %.4f；概率 %.6f → %.6f。只在选择完成后打分，不进入Pareto/代表选择。' %
        (len(external), source_rate, selected_rate, external.source_B_target_probability.mean(), external.B_target_probability.mean()),
        '- 全量11源：非零迁移%d，原谱回退%d；平均A目标距离 %.6f → %.6f；平均改动 %.6f。全量拟合和全量B描述不是泛化证据。' %
        (int((~full.fallback).sum()), int(full.fallback.sum()), full.source_dT.mean(), full.dT.mean(), full.dChange.mean()),
        '- 全量源九缺陷97项观测、2项Diacetyl未知；九项完整可核验9/11。缺测正迁移零输出仅来自非负边界假设，证书仍NA；回退保留原NA。',
        '- DMS/DES/H2S/MeSH单位ug/L，其他保护项mg/L。mean/median感官参考阈值分别计算超阈负担；MeSH、nonenal阈值NA。阈值不是食品安全限值或全风格适宜上限，不增加也不等于低于阈值。',
        '- 留出源低于A下界时优先保留缺陷上界；支持域冲突原样报告，不伪称完全分布内。Stale hops无一对一化学字段/阈值，真实非恶化不可核验。', '',
        '## 模型闭环 ≠ 现实品评', '',
        'Q1 v1全数据部署模型只提供50维处理后感官画像与逐源代理冲突诊断，不用于本轮化学选择；它已见过原250啤酒，预测不是独立品评。原始0–6仍不可识别。',
        '化学不增加不能保证50维多变量感官预测单调；所有代理恶化也保留。未验证真实酿造可达性、反应/质量守恒、真实stale hops、真实口感安全。需要新批次、盲品、受控添加/酿造与主办方公式/LOD说明。', '',
        '## 复现与审计数据', '',
        '```bash', '/usr/bin/python3 赛道A-啤酒/code/research_v2/q3_research.py',
        '/usr/bin/python3 赛道A-啤酒/code/research_v2/q3_research.py --verify-only --replay', '```', '',
        '- [配置与哈希](<run_manifest.json>)、[复算检查](<checks.json>)、[警告](<warnings.json>)、[失败/solver日志](<failure_log.json>)。',
        '- [20次匹配子样本指标](<matched_mc.csv.gz>)、[块seed/完整数组哈希](<generation_blocks.csv>)和[评估复核谱](<evaluation_samples.npz>)；--replay逐块重建并核对全部79,200谱哈希。',
        '- [最终6000谱](<final_generated_profiles.npz>)、[全部迁移候选](<migration_candidates.csv.gz>)、[未投影/条件投影/repair后谱](<migration_profiles.npz>)、[逐源选择](<migration_selected.csv>)。',
        '- [逐候选逐缺陷原单位/双阈值/NA证书](<migration_defects.csv.gz>)、[预算敏感性](<migration_budget_sensitivity.csv>)。',
        '- [生成比较图](<generation_comparison.png>)、[Pareto图](<migration_pareto.png>)（另有SVG/PDF）。',
        '', '本报告由实际数值表自动生成；独立审计另行执行。'])
    (OUT / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def run():
    started = time.time()
    before = baseline_check()
    assert before['unchanged'], before
    d, audit, membership, defectmeta = load_inputs()
    features = list(d.columns[3:])
    csv('split_membership.csv', membership)
    csv('defect_units_thresholds.csv', defectmeta.reset_index())
    csv('aggregate_formula_gate.csv', pd.read_csv(EVIDENCE / 'aggregate_formula_gate.csv'))
    metrics, splitmetrics, mcrows, blocks, realpreds = [], [], [], [], []
    aggregate_rows, aggregate_oof, aggregate_folds = [], [], []
    migration_rows, defect_rows, migration_profiles, budget_rows, selected_rows = [], [], [], [], []
    verification_samples, verification_index = [], []
    eval_parameters = {}
    for split in range(9):
        a, b, c = get_roles(d, membership, split)
        evaluator = Generator(audit).fit(b[features], b.tasting_category_fine)
        zb, zc, za = evaluator.transform(b[features]), evaluator.transform(c[features]), evaluator.transform(a[features])
        clf = LogisticRegression(C=.03, class_weight='balanced', max_iter=2000, random_state=SEED).fit(zb, b.tasting_category_fine)
        realp = clf.predict(zc)
        realpreds.extend([dict(split=split, beer=int(row.beer), style=row.tasting_category_fine, prediction=str(realp[i])) for i, row in c.iterrows()])
        nearest_real = distance(zc, za).min(axis=1)
        near_threshold = .1 * float(np.median(nearest_real))
        valid_threshold = np.isfinite(near_threshold) and near_threshold > 0
        aggregate = AggregateDiagnostic(a, audit, split)
        aggregate_oof.extend(aggregate.oofrows); aggregate_folds.extend(aggregate.foldrows)
        aggregate_rows.extend(aggregate.summarize(b, split, 'B'))
        aggregate_rows.extend(aggregate.summarize(c, split, 'C'))
        eval_parameters['split%d_center' % split] = evaluator.center
        eval_parameters['split%d_scale' % split] = evaluator.scale
        eval_parameters['split%d_median' % split] = evaluator.median
        eval_parameters['split%d_raw_scale' % split] = evaluator.raw_scale
        realresid = np.vstack([zc[c.tasting_category_fine.to_numpy() == s] -
                              zc[c.tasting_category_fine.to_numpy() == s].mean(axis=0) for s in evaluator.classes])
        realcorr = correlation(realresid)
        for config in CONFIGS:
            m = Generator(audit, config).fit(a[features], a.tasting_category_fine)
            rng = np.random.RandomState(SEED + split)
            generated_residuals, localmetrics = [], []
            for si, s in enumerate(m.classes):
                g, clipped = m.sample(s, 40, rng)
                zg = evaluator.transform(g)
                a_s = za[a.tasting_category_fine.to_numpy() == s]
                c_s = zc[c.tasting_category_fine.to_numpy() == s]
                n_match = len(a_s)
                baseline = energy(a_s, c_s)
                refdist = distance(c_s, a_s).min(axis=1)
                matched_rng = np.random.RandomState(SEED + 200000 + split * 1000 + si)
                matches, coverages = [], []
                for draw in range(20):
                    ix = matched_rng.choice(40, n_match, replace=False)
                    ed = energy(zg[ix], c_s)
                    coverage = float((distance(c_s, zg[ix]).min(axis=1) <= refdist).mean())
                    matches.append(ed); coverages.append(coverage)
                    mcrows.append(dict(split=split, config=config, style=s, draw=draw, n_match=n_match,
                        matched_ED=ed, baseline_ED=baseline, matched_coverage=coverage, indices=';'.join(str(i) for i in ix)))
                nearest = distance(zg, za).min(axis=1)
                diversity = float(pdist(zg).mean() / np.sqrt(len(features)))
                realdiv = float(pdist(c_s).mean() / np.sqrt(len(features))) if len(c_s) > 1 else np.nan
                support = m.transform(g)
                row = dict(split=split, config=config, style=s, n_A=len(a_s), n_B=int((b.tasting_category_fine == s).sum()),
                    n_C=len(c_s), n_generated=40, matched_ED=float(np.mean(matches)),
                    matched_ED_mcSD=float(np.std(matches, ddof=1)), baseline_ED=baseline, all40_ED=energy(zg, c_s),
                    generated_recognition=float((clf.predict(zg) == s).mean()),
                    real_C_recognition=float((realp[c.tasting_category_fine.to_numpy() == s] == s).mean()),
                    diversity=diversity, real_diversity=realdiv, diversity_ratio=diversity / realdiv if realdiv > 0 else np.nan,
                    matched_coverage=float(np.mean(coverages)),
                    all40_coverage=float((distance(c_s, zg).min(axis=1) <= refdist).mean()),
                    G_to_A_nearest_mean=float(nearest.mean()), C_to_A_nearest_mean=float(nearest_real.mean()),
                    C_to_A_nearest_median=float(np.median(nearest_real)), near_copy_threshold=near_threshold,
                    exact_copy_rate=float((nearest < 1e-8).mean()),
                    near_copy_rate=float((nearest < near_threshold).mean()) if valid_threshold else np.nan,
                    clipping=clipped, finite_coordinate_fraction=float(np.isfinite(g.to_numpy(float)).mean()),
                    support_violation_fraction=float(((support < m.low - 1e-8) | (support > m.high + 1e-8)).mean()))
                metrics.append(row); localmetrics.append(row)
                generated_residuals.append(zg - zg.mean(axis=0))
                blocks.append(dict(split=split, config=config, style=s, seed=SEED + split, style_order=si,
                    n_generated=40, array_sha256=array_sha(g.to_numpy(float)), rng_rule='Reset once per config/split; consume styles in np.unique order'))
                aggregate_rows.extend(aggregate.summarize(g, split, 'G', config, str(s)))
                if s in TARGETS:
                    for j in range(5):
                        verification_index.append(dict(split=split, config=config, style=s, generated_index=j))
                        verification_samples.append(g.iloc[j].to_numpy(float))
            gen_corr = correlation(np.vstack(generated_residuals))
            mask = np.triu(np.ones_like(realcorr, dtype=bool), 1) & np.isfinite(realcorr) & np.isfinite(gen_corr)
            target_metrics = [r for r in localmetrics if r['style'] in TARGETS]
            sr = dict(split=split, config=config,
                primary_matched_ED=float(np.mean([r['matched_ED'] for r in target_metrics])),
                primary_matched_baseline=float(np.mean([r['baseline_ED'] for r in target_metrics])),
                correlation_MAE=float(np.mean(np.abs(realcorr[mask] - gen_corr[mask]))), correlation_pairs=int(mask.sum()))
            for key in ['generated_recognition', 'diversity_ratio', 'exact_copy_rate', 'near_copy_rate', 'matched_ED', 'baseline_ED', 'clipping']:
                sr[key] = float(np.nanmean([r[key] for r in localmetrics]))
            splitmetrics.append(sr)
            if config == 'main':
                source = c[c.tasting_category_fine == 'Pils/Lager']
                result = migration_group(m, source, split, evaluator, clf, defectmeta)
                migration_rows.extend(result[0]); defect_rows.extend(result[1]); migration_profiles.extend(result[2]); budget_rows.extend(result[3]); selected_rows.extend(result[4])
        print('Finished split', split, flush=True)
    # Full-data deliverables are descriptive, never appended to held-out metrics.
    generated_all, generated_index = [], []
    for config in CONFIGS:
        m = Generator(audit, config).fit(d[features], d.tasting_category_fine)
        rng = np.random.RandomState(SEED)
        for s in TARGETS:
            g, _ = m.sample(s, 200, rng)
            generated_all.extend(g.to_numpy(float))
            generated_index.extend([dict(config=config, style=s, sample_id='%s_%s_%03d' % (config, s, j)) for j in range(200)])
    full_m = Generator(audit).fit(d[features], d.tasting_category_fine)
    full_z = full_m.transform(d[features])
    full_clf = LogisticRegression(C=.03, class_weight='balanced', max_iter=2000, random_state=SEED).fit(full_z, d.tasting_category_fine)
    result = migration_group(full_m, d[d.tasting_category_fine == 'Pils/Lager'], -1, full_m, full_clf, defectmeta)
    migration_rows.extend(result[0]); defect_rows.extend(result[1]); migration_profiles.extend(result[2]); budget_rows.extend(result[3]); selected_rows.extend(result[4])
    csv('generation_blocks.csv', blocks)
    csv('evaluation_sample_index.csv', verification_index)
    np.savez_compressed(OUT / 'evaluation_samples.npz', native=np.asarray(verification_samples), columns=np.array(features))
    np.savez_compressed(OUT / 'evaluator_transforms.npz', **eval_parameters)
    csv('final_generated_index.csv', generated_index)
    np.savez_compressed(OUT / 'final_generated_profiles.npz', native=np.asarray(generated_all), columns=np.array(features))
    csv('matched_mc.csv.gz', mcrows)
    style = csv('evaluation_by_style.csv', metrics)
    splits = csv('evaluation_splits.csv', splitmetrics)
    csv('real_holdout_predictions.csv', realpreds)
    aggregates = csv('aggregate_diagnostics.csv.gz', aggregate_rows)
    csv('aggregate_A_inner_residuals.csv.gz', aggregate_oof)
    csv('aggregate_inner_membership.csv', aggregate_folds)
    migrations = csv('migration_candidates.csv.gz', migration_rows)
    csv('migration_defects.csv.gz', defect_rows)
    selected = csv('migration_selected.csv', selected_rows)
    csv('migration_budget_sensitivity.csv', budget_rows)
    np.savez_compressed(OUT / 'migration_profiles.npz',
        unprojected=np.vstack([p[0] for p in migration_profiles]),
        conditioned=np.vstack([p[1] for p in migration_profiles]),
        repaired=np.vstack([p[2] for p in migration_profiles]), columns=np.array(features))
    failures = [{'candidate_id': r['candidate_id'], 'solver_status': r['solver_status'],
                 'rejection_reason': r['rejection_reason'], 'retained': True}
                for r in migration_rows if not r['solver_success'] or not r['feasible']]
    dump('failure_log.json', {'failed_fit_blocks': [], 'solver_or_constraint_events': failures,
         'policy': 'Every candidate retained. A solver warning is not hidden, or automatically a chemical failure.'})
    # Diagnostic all-data sensory projections, NEVER fed to choose_candidate.
    import joblib
    bundle = joblib.load(ROOT / '赛道A-啤酒/output/q1/model.joblib')
    gpred = bundle['model'].predict(pd.DataFrame(np.asarray(generated_all), columns=features)[bundle['features']])
    native_selected = np.vstack([p[2] for p, r in zip(migration_profiles, migration_rows) if r['split'] == -1 and r['selected']])
    selected_full = selected[selected.split == -1]
    source_full = d.set_index('beer').loc[selected_full.source_beer, features].reset_index(drop=True)
    tpred = bundle['model'].predict(pd.DataFrame(native_selected, columns=features)[bundle['features']])
    spred = bundle['model'].predict(source_full[bundle['features']])
    np.savez_compressed(OUT / 'sensory_diagnostics.npz', generated=gpred, source=spred, transferred=tpred, targets=np.array(bundle['targets']))
    sensory_changes = []
    for i, beer in enumerate(selected_full.source_beer):
        for j, f in enumerate(bundle['targets']):
            sensory_changes.append(dict(source_beer=int(beer), target=f, source_prediction=spred[i, j],
                output_prediction=tpred[i, j], delta=tpred[i, j] - spred[i, j],
                proxy_nonincrease=bool(tpred[i, j] <= spred[i, j] + 1e-9), real_sensory_verified=False))
    csv('sensory_transfer_diagnostics.csv', sensory_changes)
    versions = {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__,
                'scipy': scipy.__version__, 'sklearn': sklearn.__version__, 'matplotlib': matplotlib.__version__}
    input_paths = [DATA, LEGACY / 'split_membership.csv', LEGACY / 'scale_threshold_audit.csv',
                   EVIDENCE / 'aggregate_formula_gate.csv', EVIDENCE / 'protected_defect_units_thresholds.csv',
                   ROOT / '赛道A-啤酒/output/q1/model.joblib']
    manifest = dict(protocol_sha256=sha(PROTOCOL), source_sha256=sha(__file__),
        source_path=str(Path(__file__).relative_to(ROOT)), input_sha256={str(p.relative_to(ROOT)): sha(p) for p in input_paths},
        versions=versions, threads=1, seed=SEED, generated_seed_rule='SEED+split, reset per config; final SEED; sequential style order',
        matched_seed_rule='SEED+200000+split*1000+np.unique_style_index; 20 draws/config',
        aggregate_fold_seed_rule='SEED+30000+split; KFold3 shuffled',
        command='/usr/bin/python3 赛道A-啤酒/code/research_v2/q3_research.py' + (' ' + ' '.join(sys.argv[1:]) if sys.argv[1:] else ''),
        baseline_before=before, baseline_after=baseline_check(), elapsed_seconds=time.time() - started,
        n_generation_blocks=len(blocks), n_evaluation_generated=79200, n_final_generated=len(generated_all),
        n_migration_candidates=len(migration_rows), n_migration_source_occurrences=len(selected_rows),
        migration_model='main, fixed before execution; all-data split=-1 descriptive only',
        sensory_status='Q1 v1 all250 deployment projections; diagnostic only, not independent sensory evaluation',
        retained_real_boundaries=['all five aggregate formulas unverified', 'stale hops chemical map unknown',
            'two Pils/Lager Diacetyl baselines unknown', 'nonenal/MeSH thresholds unknown',
            'original0-6 unidentified', 'no external validation or brewing experiment'])
    assert manifest['baseline_after']['unchanged'], manifest['baseline_after']
    dump('run_manifest.json', manifest)
    figures_and_report(style, splits, migrations, selected, aggregates, manifest)
    from q3_diagnostics import run_diagnostics
    run_diagnostics(ROOT, OUT)
    manifest['additional_source_sha256'] = {'q3_diagnostics.py': sha(Path(__file__).with_name('q3_diagnostics.py'))}
    manifest['elapsed_seconds'] = time.time() - started
    manifest['baseline_after'] = baseline_check()
    assert manifest['baseline_after']['unchanged']
    dump('run_manifest.json', manifest)
    print('Finished all outputs', json.dumps({k: manifest[k] for k in ['elapsed_seconds', 'n_final_generated', 'n_migration_candidates']}), flush=True)


def verify(replay=False):
    d, audit, membership, defectmeta = load_inputs()
    features = list(d.columns[3:])
    metrics = pd.read_csv(OUT / 'evaluation_by_style.csv')
    splits = pd.read_csv(OUT / 'evaluation_splits.csv')
    mc = pd.read_csv(OUT / 'matched_mc.csv.gz')
    blocks = pd.read_csv(OUT / 'generation_blocks.csv')
    cand = pd.read_csv(OUT / 'migration_candidates.csv.gz')
    defects = pd.read_csv(OUT / 'migration_defects.csv.gz')
    with np.load(OUT / 'migration_profiles.npz') as archive:
        profiles = {key: archive[key] for key in archive.files}  # Cache once without changing any numerical values.
    generated = np.load(OUT / 'final_generated_profiles.npz')
    selected = pd.read_csv(OUT / 'migration_selected.csv')
    checks = {}
    checks['protocol_hash'] = sha(PROTOCOL) == EXPECTED_PROTOCOL
    checks['baseline_206_unchanged'] = baseline_check()['unchanged']
    checks['split_partition_unique'] = all(len(x) == 250 and x.beer.is_unique for _, x in membership.groupby('split'))
    checks['each_beer_C_three'] = bool((membership[membership.role == 'C_real_holdout'].groupby('beer').size() == 3).all())
    checks['all_ten_configs_and_1980_style_rows'] = len(metrics) == 1980 and set(metrics.config) == set(CONFIGS)
    checks['all20_MC_per_block'] = len(mc) == 39600 and bool((mc.groupby(['split', 'config', 'style']).size() == 20).all())
    grouped = mc.groupby(['split', 'config', 'style']).matched_ED.mean()
    from_metrics = metrics.set_index(['split', 'config', 'style']).matched_ED
    checks['matched_ED_recomputed'] = bool(np.allclose(grouped.sort_index(), from_metrics.sort_index(), atol=1e-11, rtol=1e-9))
    primary = metrics[metrics['style'].isin(TARGETS)].groupby(['split', 'config']).matched_ED.mean()
    checks['primary_macro_recomputed'] = bool(np.allclose(primary.sort_index(), splits.set_index(['split', 'config']).primary_matched_ED.sort_index(), atol=1e-11, rtol=1e-9))
    checks['final6000_231'] = generated['native'].shape == (6000, 231)
    missing_n = (~np.isfinite(generated['native'])).sum(axis=1)
    index = pd.read_csv(OUT / 'final_generated_index.csv')
    checks['nonbootstrap_outputs_finite'] = bool((missing_n[index.config.to_numpy() != 'style_bootstrap'] == 0).all())
    checks['all2816_migration_rows_profiles'] = len(cand) == 2816 and profiles['repaired'].shape == (2816, 231)
    checks['all64_per_source'] = bool((cand.groupby(['split', 'source_beer']).size() == 64).all())
    observed = defects.source_observed
    checks['all_observed_candidate_defects_nonincrease'] = bool((defects.loc[observed, 'output'] <= defects.loc[observed, 'source'] + 1e-9).all())
    checks['unknown_certificate_stays_NA'] = bool(defects.loc[~observed, 'concentration_nonincrease'].isna().all())
    checks['unknown_positive_outputs_zero'] = bool((defects.loc[(~observed) & (defects.candidate_index > 0), 'output'] == 0).all())
    checks['unknown_thresholds_stay_NA'] = bool(defects.loc[defects.feature.isin(['MeSH', 'X.E..2.nonenal']), ['threshold_mean', 'threshold_median']].isna().all().all())
    pareto_ok, selected_ok, objective_ok, fallback_ok, profiledefect_ok = True, True, True, True, True
    models = {}
    max_objective_error = 0.
    for (split, beer), group in cand.groupby(['split', 'source_beer'], sort=False):
        split, beer = int(split), int(beer)
        if split not in models:
            a = d if split == -1 else get_roles(d, membership, split)[0]
            models[split] = Generator(audit).fit(a[features], a.tasting_category_fine)
        model = models[split]
        original = d.set_index('beer').loc[[beer], features].reset_index(drop=True)
        rows = group.to_dict('records')
        expected_pareto = nondominated(group[['dT', 'dChange', 'dID']].to_numpy(), group.feasible.to_numpy())
        pareto_ok &= np.array_equal(expected_pareto, group.pareto.to_numpy())
        choice = choose_candidate(rows, .5)
        selected_ok &= list(group[group.selected].candidate_index) == [choice]
        for global_index, row in group.iterrows():
            final = pd.DataFrame(profiles['repaired'][global_index:global_index + 1], columns=features)
            obj = np.array(objective_values(model, original, final))
            error = float(np.max(np.abs(obj - row[['dT', 'dChange', 'dID']].to_numpy(float))))
            max_objective_error = max(max_objective_error, error)
            objective_ok &= error < 1e-9
            if int(row.candidate_index) == 0 or (bool(row.selected) and bool(row.fallback)):
                fallback_ok &= np.allclose(final.to_numpy(), original.to_numpy(), rtol=0, atol=0, equal_nan=True)
            dr = defects[defects.candidate_id == row.candidate_id].set_index('feature')
            for f in DEFECTS:
                actual = physical(float(final[f].iloc[0]), f, defectmeta)
                recorded = dr.loc[f, 'output']
                profiledefect_ok &= (np.isnan(actual) and np.isnan(recorded)) or np.isclose(actual, recorded, rtol=1e-9, atol=1e-11)
    checks['all_objectives_recomputed_from_profiles'] = bool(objective_ok)
    checks['all_Pareto_recomputed'] = bool(pareto_ok)
    checks['all_fixed_budget_choices_recomputed'] = bool(selected_ok)
    checks['exact_source_fallback_including_NA'] = bool(fallback_ok)
    checks['physical_defect_logs_match_profiles'] = bool(profiledefect_ok)
    replay_ok = None
    if replay:
        replay_ok = True
        for split in range(9):
            a = get_roles(d, membership, split)[0]
            for config in CONFIGS:
                m = Generator(audit, config).fit(a[features], a.tasting_category_fine)
                rng = np.random.RandomState(SEED + split)
                for s in m.classes:
                    g, _ = m.sample(s, 40, rng)
                    expected = blocks[(blocks.split == split) & (blocks.config == config) & (blocks['style'] == s)].array_sha256.iloc[0]
                    replay_ok &= array_sha(g.to_numpy(float)) == expected
            print('Replay checked split', split, flush=True)
        checks['all79200_profiles_hash_replayed'] = bool(replay_ok)
    # A source's NA is never made into a full observed certificate.
    final_selected = selected[selected.split == -1]
    checks['final_unknown_sources_two'] = int((final_selected.unknown_defect_n > 0).sum()) == 2
    checks['final_full_observation_nine'] = int(final_selected.fully_observed_certificate.sum()) == 9
    byte_count = sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())
    result = {'checks': checks, 'all_passed': all(checks.values()), 'n_checks': len(checks),
        'max_objective_abs_error': max_objective_error, 'artifact_bytes_at_check': byte_count,
        'under50MB_target': byte_count < 50_000_000, 'replay_requested': replay,
        'boundary': 'Computational checks only; no real sensory/physical composition/brewing guarantee.'}
    dump('checks.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    assert result['all_passed'], result
    return result


def scientific_fingerprints():
    result = {}
    for filename in ['evaluation_by_style.csv', 'evaluation_splits.csv', 'generation_blocks.csv', 'matched_mc.csv.gz']:
        if (OUT / filename).is_file():
            result[filename] = sha(OUT / filename)
    for filename in ['final_generated_profiles.npz', 'migration_profiles.npz', 'evaluation_samples.npz']:
        if (OUT / filename).is_file():
            with np.load(OUT / filename) as data:
                for key in data.files:
                    if data[key].dtype.kind in 'fiu':
                        result[filename + ':' + key] = array_sha(data[key])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--replay', action='store_true')
    args = parser.parse_args()
    previous = scientific_fingerprints() if not args.verify_only else {}
    if previous and not (OUT / 'initial_run_receipt.json').exists():
        receipt = {'scientific_fingerprints': previous,
                   'note': 'Original successful execution retained before adding diagnostics. No scientific specification changed.'}
        for filename in ['run_manifest.json', 'warnings.json', 'failure_log.json', 'checks.json']:
            if (OUT / filename).exists():
                receipt[filename] = json.loads((OUT / filename).read_text())
        dump('initial_run_receipt.json', receipt)
    with threadpool_limits(limits=1), warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        if not args.verify_only:
            run()
        verify(replay=args.replay)
    counts = Counter((w.category.__name__, str(w.message), w.filename, w.lineno) for w in captured)
    name = 'verification_warnings.json' if args.verify_only else 'warnings.json'
    dump(name, {'total': len(captured), 'events': [{'category': cat, 'message': msg, 'filename': filename, 'line': line, 'count': n}
                                                for (cat, msg, filename, line), n in counts.items()]})
    if previous:
        current = scientific_fingerprints()
        same = {key: current.get(key) == value for key, value in previous.items()}
        dump('rerun_stability.json', {'unchanged_scientific_fingerprints': same,
             'all_unchanged': all(same.values()), 'previous': previous, 'current': current,
             'reason': 'Additional numeric/solver/report diagnostics only; no candidate, parameter, split, output-profile or selection change.'})
        assert all(same.values()), 'Unexpected change in original scientific arrays/metrics'


if __name__ == '__main__':
    main()
