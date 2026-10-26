#!/usr/bin/python3
"""Independent Q1 v2 API. Processed sensory response, never raw 0–6.

AI-assisted implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
Only deserialize trusted local joblib bundles. Custom classes live in q1_models.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import q1_models  # importable class definitions for fresh-process joblib loads

DEFAULT_DIRECTORY = Path(__file__).resolve().parents[2] / 'output/research_v2/q1'


def _load_and_check(frame, path, expected_role):
    b = joblib.load(path)
    if b['role'] != expected_role:
        raise ValueError('Wrong prediction role: expected ' + expected_role)
    missing = sorted(set(b['features']) - set(frame.columns))
    if missing:
        raise ValueError('Missing chemical feature columns: ' + ', '.join(missing))
    x = frame.loc[:, b['features']].apply(pd.to_numeric, errors='raise')
    if np.isinf(x.to_numpy(float)).any():
        raise ValueError('Infinite chemical values are not supported')
    return b, x


def predict_profiles(frame, model_path=None):
    """Full-250 point predictor. Same input index and 50 response columns.

    Inputs retain attachment-1 stored scales; metadata ignored; NaNs permitted.
    Predictions on the 250 fitting beers are fitted values, not OOF evaluation.
    No calibrated uncertainty is attached to this full-data point model.
    """
    path = DEFAULT_DIRECTORY / 'point_model.joblib' if model_path is None else Path(model_path)
    b, x = _load_and_check(frame, path, 'full250_point_only')
    return pd.DataFrame(b['model'].predict(x), columns=b['targets'], index=frame.index)


def diagnose_ood(frame, model_path=None):
    """Training-only heuristic OOD flags; not validity/safety probabilities."""
    path = DEFAULT_DIRECTORY / 'point_model.joblib' if model_path is None else Path(model_path)
    b = joblib.load(path)
    b, x = _load_and_check(frame, path, b['role'])
    return pd.DataFrame(b['ood'].diagnose(x), index=frame.index)


def predict_intervals(frame, calibrator_id=1, model_dir=None):
    """90% marginal split-conformal intervals centered on THEIR proper model.

    Never replace returned center with predict_profiles(frame). These five
    persisted calibrators each use proper160/cal40 and leave their outer50
    unused in fitting/calibration. Default=1 is fixed, not chosen by coverage.
    Coverage requires exchangeability; not 50-dimensional simultaneous or
    automatic OOD/missingness/novel-style coverage. Units are processed response.
    """
    if not isinstance(calibrator_id, int) or not 1 <= calibrator_id <= 5:
        raise ValueError('calibrator_id must be an integer from 1 to 5')
    directory = DEFAULT_DIRECTORY if model_dir is None else Path(model_dir)
    b, x = _load_and_check(frame, directory / ('calibrator_%d.joblib' % calibrator_id),
                           'proper160_cal40_interval')
    center = np.asarray(b['model'].predict(x))
    return {'center': pd.DataFrame(center, columns=b['targets'], index=frame.index),
            'lower': pd.DataFrame(center-b['q'], columns=b['targets'], index=frame.index),
            'upper': pd.DataFrame(center+b['q'], columns=b['targets'], index=frame.index),
            'ood': pd.DataFrame(b['ood'].diagnose(x), index=frame.index),
            'metadata': {'calibrator_id': calibrator_id, 'alpha': b['alpha'],
                         'label_scale': b['label_scale'], 'raw_0_6_identified': False,
                         'candidate': b['candidate'], 'leaf': b['leaf'],
                         'n_proper': len(b['training_beer']),
                         'n_calibration': len(b['calibration_beer']),
                         'protocol_sha256': b['protocol_sha256']}}
