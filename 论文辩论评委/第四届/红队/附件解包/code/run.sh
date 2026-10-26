#!/usr/bin/env bash
# 一键复现（M4-S27 种子规则；产出 results\ 三问交付物 + figures_data\）
# 解法 2.0（交办单改法1 + 增补裁定 A1 + Q1 深化）：
#   q1_pipeline 末尾两层化交付（q1_delivery）→ q1_card_delivery 产出卡片式主交付 xlsx（A1）→
#   q1_deepen 验证族补强（D1-D6）→ figures_deepen 渲染 fig13-fig17。
# 用法: cd code && bash run.sh   （Windows Git Bash / Linux 均可；Python 3.12）
set -e
cd "$(dirname "$0")"
python -m pip install -r requirements.txt -q
python src/q1_pipeline.py
python src/q1_card_delivery.py
python src/q1_deepen.py
python src/q2_pipeline.py
python src/q3_pipeline.py
python src/figures_export.py
python src/figures_deepen.py
python ../论文v4_全流程/code/q2_repro_audit.py   # 审计再生：两件原始值口径证明（豁免清零，R9）
echo "== ALL DONE: results/ 与 results/figures_data/ =="
