# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Q1 sensory prediction API; Python 3.9. Inputs retain attachment-1 storage scale."""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd


def predict_profiles(frame, model_path=None):
    """Return 50 continuous standardized panel targets, never original 0-6 scores.

    frame: DataFrame with every chemical feature in attachment 1; metadata ignored.
    Model includes fold-trained (or final all-data-trained) imputation and scaling.
    """
    if model_path is None:
        model_path = Path(__file__).resolve().parents[1] / 'output/q1/model.joblib'
    bundle = joblib.load(model_path)
    missing = sorted(set(bundle['features']) - set(frame.columns))
    if missing:
        raise ValueError('Missing chemical feature columns: ' + ', '.join(missing))
    x = frame.loc[:, bundle['features']].apply(pd.to_numeric, errors='raise')
    if np.isinf(x.to_numpy()).any():
        raise ValueError('Infinite chemical values are not supported')
    return pd.DataFrame(bundle['model'].predict(x), columns=bundle['targets'], index=frame.index)


def proxy_grades(standardized_predictions, model_path=None):
    """Arbitrary ECDF seven-bin relative grades, NOT recovered panel scores."""
    if model_path is None:
        model_path = Path(__file__).resolve().parents[1] / 'output/q1/model.joblib'
    b = joblib.load(model_path)
    out = {}
    for name in b['targets']:
        ref = np.asarray(b['label_reference'][name])
        v = standardized_predictions[name].to_numpy()
        # Midrank ECDF deals symmetrically with tied labels; 7 equal probability bins.
        percentile = (np.searchsorted(ref, v, side='left') + np.searchsorted(ref, v, side='right')) / (2.0 * len(ref))
        out[name] = np.clip(np.floor(7 * percentile), 0, 6).astype(int)
    return pd.DataFrame(out, index=standardized_predictions.index)
