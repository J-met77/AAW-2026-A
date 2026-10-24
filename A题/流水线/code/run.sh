#!/usr/bin/env bash
# 一键复现（M4-S27 种子规则；产出 results\ 三问交付物 + figures_data\）
# 用法: cd code && bash run.sh   （Windows Git Bash / Linux 均可；Python 3.12）
set -e
cd "$(dirname "$0")"
python -m pip install -r requirements.txt -q
python src/q1_pipeline.py
python src/q2_pipeline.py
python src/q3_pipeline.py
python src/figures_export.py
echo "== ALL DONE: results/ 与 results/figures_data/ =="
