#!/usr/bin/python3
"""Q1 v2 fold-local estimators; Python 3.9, single-threaded.
AI-assisted implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
"""
import os
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_k] = '1'
import numpy as np
from scipy.spatial.distance import cdist
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin
from sklearn.compose import TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


class Columns(BaseEstimator, TransformerMixin):
    def __init__(self, names):
        self.names = names

    def fit(self, x, y=None):
        self.n_features_in_ = len(self.names)
        return self

    def transform(self, x):
        return x.loc[:, list(self.names)].to_numpy(dtype=float)


class LogDifferences(BaseEstimator, TransformerMixin):
    """Append only frozen log differences AFTER training-only imputation."""
    def __init__(self, indices=()):
        self.indices = indices

    def fit(self, x, y=None):
        self.n_features_in_ = x.shape[1]
        return self

    def transform(self, x):
        if not self.indices:
            return x
        return np.column_stack([x] + [x[:, a] - x[:, b] for a, b in self.indices])


class PartitionedForest(RegressorMixin, BaseEstimator):
    """One shared hyperparameter across disjoint target groups."""
    def __init__(self, groups, min_samples_leaf=3, n_estimators=120,
                 max_features=0.7, random_state=20261023, n_jobs=1):
        self.groups = groups
        self.min_samples_leaf = min_samples_leaf
        self.n_estimators = n_estimators
        self.max_features = max_features
        self.random_state = random_state
        self.n_jobs = n_jobs

    def fit(self, x, y):
        self.n_features_in_ = x.shape[1]
        self.n_outputs_ = y.shape[1]
        self.estimators_ = []
        for group in self.groups:
            reg = ExtraTreesRegressor(
                n_estimators=self.n_estimators, min_samples_leaf=self.min_samples_leaf,
                max_features=self.max_features, random_state=self.random_state, n_jobs=1)
            target = y[:, list(group)]
            reg.fit(x, target[:, 0] if len(group) == 1 else target)
            self.estimators_.append(reg)
        return self

    def predict(self, x):
        out = np.empty((len(x), self.n_outputs_))
        for group, reg in zip(self.groups, self.estimators_):
            p = np.asarray(reg.predict(x)).reshape(len(x), len(group))
            out[:, list(group)] = p
        return out


def make_model(candidate, leaf, features, targets, protocol):
    spec = protocol['q1']
    names = tuple(f for f in features if candidate != 'NoAggregateET'
                  or f not in spec['drop_aggregates'])
    if candidate == 'Mean':
        reg = DummyRegressor(strategy='mean')
    elif candidate in ('GroupedET', 'IndividualET'):
        if candidate == 'GroupedET':
            groups = tuple(tuple(i for i, t in enumerate(targets) if test(t)) for test in (
                lambda t: t.startswith('A_'), lambda t: t.startswith('F_'),
                lambda t: not t.startswith(('A_', 'F_'))))
        else:
            groups = tuple((i,) for i in range(len(targets)))
        reg = PartitionedForest(groups=groups, min_samples_leaf=leaf, **spec['forest'])
    else:
        reg = ExtraTreesRegressor(min_samples_leaf=leaf, **spec['forest'])
    indices = tuple((names.index(a), names.index(b)) for a, b in spec['chemistry_pairs']) \
        if candidate == 'ChemET' else ()
    return Pipeline([
        ('columns', Columns(names)),
        ('imputer', SimpleImputer(strategy='median', add_indicator=True)),
        ('chemistry', LogDifferences(indices)),
        ('scaler', StandardScaler()),
        ('reg', TransformedTargetRegressor(regressor=reg, transformer=StandardScaler()))])


def selection_score(model, x, y):
    scale = model.named_steps['reg'].transformer_.scale_
    return -float(np.mean(((y - model.predict(x)) / scale) ** 2))


class OODDetector:
    """Unsupervised training-only robust-z and standardized nearest-neighbor rule.

    Robust z uses observed training median/IQR; IQR/1.349 <=1e-12 falls back to
    observed training population SD, then 1. Missing values use training median.
    NN uses a separate median+indicator+StandardScaler training-only pipeline.
    """
    def fit(self, x):
        self.features = list(x.columns)
        a = x.to_numpy(float)
        self.median = np.nanmedian(a, axis=0)
        self.median = np.where(np.isfinite(self.median), self.median, 0.)
        q = np.nanquantile(a, [.25, .75], axis=0)
        iqr_scale = (q[1] - q[0]) / 1.349
        sd = np.nanstd(a, axis=0, ddof=0)
        valid = np.isfinite(iqr_scale) & (iqr_scale > 1e-12)
        self.fallback_sd = ~valid & np.isfinite(sd) & (sd > 1e-12)
        self.fallback_one = ~valid & ~self.fallback_sd
        self.robust_scale = np.where(valid, iqr_scale,
                                     np.where(self.fallback_sd, sd, 1.))
        self.nn_pipeline = Pipeline([
            ('imputer', SimpleImputer(strategy='median', add_indicator=True)),
            ('scaler', StandardScaler())])
        self.train_z = self.nn_pipeline.fit_transform(x)
        distances = cdist(self.train_z, self.train_z)
        np.fill_diagonal(distances, np.inf)
        self.train_loo_nn = distances.min(axis=1)
        self.nn_threshold = float(np.quantile(self.train_loo_nn, .95))
        return self

    def diagnose(self, x):
        x = x.loc[:, self.features]
        a = x.to_numpy(float)
        filled = np.where(np.isnan(a), self.median, a)
        z = np.abs((filled - self.median) / self.robust_scale)
        max_z = z.max(axis=1)
        count_z = (z > 5.).sum(axis=1)
        nn = cdist(self.nn_pipeline.transform(x), self.train_z).min(axis=1)
        return {'robust_max_abs_z': max_z, 'robust_z_exceed_count': count_z,
                'nn_distance': nn, 'nn_threshold': np.repeat(self.nn_threshold, len(x)),
                'robust_flag': max_z > 5., 'nn_flag': nn > self.nn_threshold,
                'ood_flag': (max_z > 5.) | (nn > self.nn_threshold),
                'missing_count': np.isnan(a).sum(axis=1)}
