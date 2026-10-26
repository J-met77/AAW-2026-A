#!/usr/bin/env python3
"""Conditional NORMAL-APPROXIMATION planning, not a claimed achieved power.

No pilot SD, signed boundary or independent alternative assumption means no N.
Inputs are never fabricated. Reads only; no recruitment/contact or output writes.
"""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]


def plan(rows, protocol, target_joint_power, attrition):
    if not rows:
        return {'status': 'not_estimable_no_pilot_data', 'confirmatory_sample_size': None,
                'claimed_power': None, 'reason': 'Header-only or missing input; real variance, signed boundaries and assumptions are not available.'}
    if target_joint_power is None or not 0 < target_joint_power < 1:
        raise ValueError('A preregistered target_joint_power in (0,1) is required, not achieved power')
    if attrition is None or not 0 <= attrition < 1:
        raise ValueError('A preregistered attrition in [0,1) is required')
    expected = list(protocol['defect_endpoints'])+[protocol['target_endpoint']]
    if len(rows) != len(expected) or sorted(r.get('attribute_id', '') for r in rows) != sorted(expected):
        raise ValueError('Exactly one approved row per each of six primary endpoints is required')
    alpha = protocol['family_one_sided_alpha']/len(expected)
    beta = (1-target_joint_power)/len(expected)
    z = NormalDist().inv_cdf(1-alpha)+NormalDist().inv_cdf(1-beta)
    output = []
    for row in rows:
        name = row['attribute_id']
        kind = 'improvement' if name == protocol['target_endpoint'] else 'noninferiority'
        if row.get('endpoint_type') != kind:
            raise ValueError('Wrong endpoint_type/direction for '+name)
        if row.get('independent_source_pairs', '').lower() != 'true':
            raise ValueError('Simple planning requires independent source pairs, not ratings or clustered lots')
        for field in ('pilot_lock_id', 'margin_signoff_id', 'assumptions_reference'):
            if not row.get(field, '').strip():
                raise ValueError('Missing real authorized evidence: '+field)
        try:
            sd, boundary, alternative, entered_alpha = [float(row[key]) for key in
                ('sigma_upper', 'boundary', 'anticipated_delta', 'one_sided_alpha')]
        except (KeyError, ValueError) as exc:
            raise ValueError('Missing/non-numeric pilot or boundary input for '+name) from exc
        if not all(math.isfinite(x) for x in (sd, boundary, alternative, entered_alpha)):
            raise ValueError('Non-finite planning input')
        if sd <= 0 or abs(entered_alpha-alpha) > 1e-12:
            raise ValueError('Need positive independent-pair SD upper bound and frozen alpha=.025/6')
        if not 0 <= boundary < 6 or not -6 <= alternative <= 6:
            raise ValueError('Boundary/alternative outside the signed new 0-6 score-difference design')
        gap = boundary-alternative if kind == 'noninferiority' else alternative-boundary
        if not math.isfinite(gap) or gap <= 0:
            raise ValueError('Alternative must be strictly inside the desired hypothesis, not pilot-selected')
        try:
            approximation = (z*sd/gap)**2
        except OverflowError as exc:
            raise ValueError('Planning magnitude is not numerically estimable') from exc
        if not math.isfinite(approximation):
            raise ValueError('Planning magnitude is not numerically estimable')
        n = max(2, math.ceil(approximation))
        output.append({'attribute_id': name, 'endpoint_type': kind,
                       'normal_approx_evaluable_independent_source_pairs': n,
                       'gap': gap, 'pilot_lock_id': row['pilot_lock_id']})
    evaluable = max(row['normal_approx_evaluable_independent_source_pairs'] for row in output)
    return {'status': 'conditional_approximation_requires_independent_statistical_signoff',
            'unit': protocol['primary_independence_unit'],
            'target_joint_power_assumption': target_joint_power, 'claimed_achieved_power': None,
            'normal_approx_evaluable_independent_source_pairs': evaluable,
            'normal_approx_pairs_to_enroll': math.ceil(evaluable/(1-attrition)),
            'attrition_assumption': attrition, 'per_endpoint_one_sided_alpha': alpha,
            'per_endpoint_beta_union_bound': beta, 'endpoints': output,
            'warning': 'Not final N or approval. Validate small-sample t/design simulation, fixed-panel estimand, missing bounds and feasibility; freeze N before confirmation. Never change margins after failure.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, help='Approved populated sample_size_inputs.csv; no default observations')
    parser.add_argument('--target-joint-power', type=float, default=None, help='Preregistered design goal, not a measured power')
    parser.add_argument('--attrition', type=float, default=None, help='Preregistered loss fraction, e.g. supplied by investigator; no guessed default')
    args = parser.parse_args(argv)
    protocol = json.loads((ROOT/'protocol.json').read_text(encoding='utf-8'))
    rows = []
    if args.inputs is not None:
        with args.inputs.open(encoding='utf-8', newline='') as handle:
            rows = list(csv.DictReader(handle))
    try:
        result = plan(rows, protocol, args.target_joint_power, args.attrition)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
