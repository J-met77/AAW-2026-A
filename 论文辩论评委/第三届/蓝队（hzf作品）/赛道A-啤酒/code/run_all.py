#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""One-command sequential model reproduction; no web access and no raw-data edits.
Run from any directory: /usr/bin/python3 path/to/code/run_all.py
Requires the official attachment files in the repository's original data location.
PDF/DOCX rendering is separate (render_paper.py), with optional Pandoc/Typst tools.
"""
import os
import sys
import json
import hashlib
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
OUTPUT = HERE.parent / 'output'


def fingerprint():
    names = ['1.csv', '2.csv', '3.xlsx', '4.csv', '5.csv', '6.csv', '7.csv', '8.xlsx']
    return {name: hashlib.sha256((DATA/name).read_bytes()).hexdigest() for name in names}


def main():
    before = fingerprint()  # Fail early if official inputs have not been supplied.
    env = os.environ.copy()
    for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
        env[name] = '1'
    for filename in ['q1_train.py', 'q1_sensitivity.py', 'q1_validate.py',
                     'q2_network.py', 'q2_validate.py', 'q2_publication_figures.py',
                     'q3_model.py', 'q3_publication_figures.py', 'verify_outputs.py']:
        print('\n>>> ' + filename, flush=True)
        subprocess.run([sys.executable, str(HERE/filename)], check=True, env=env)
    after = fingerprint()
    if before != after:
        raise RuntimeError('An official input was changed during reproduction')
    (OUTPUT/'input_sha256.json').write_text(json.dumps(after, ensure_ascii=False, indent=2))
    print('\nAll model steps and integration checks passed; official inputs unchanged.')


if __name__ == '__main__':
    main()
