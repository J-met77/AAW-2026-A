#!/usr/bin/env bash
# 一键复现（解法 2.0 全量从零序；种子规则 M4-S27：全局 42，seed=42+1000*实验号+子序号）
# 阶段1 数据考据产物重建（data_derived/scripts，见解法2.0 全量规格 §二）需先执行一次：
#   python ../../data_derived/scripts/task8_dimension_dict.py
#   python ../../data_derived/scripts/task8_finalize_dict.py
#   python ../../data_derived/scripts/task3_spearman_verify.py
#   python ../../data_derived/scripts/task3_finalize.py
#   python ../../data_derived/scripts/task4_bridge.py
#   python ../../data_derived/scripts/task5_7csv_nan.py
# （文献阈值表.csv / OAV_ref锚点表.csv 为文献常量，按《解法2.0-全量规格》§1.5 内联表重建）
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
python src/figures_render.py
python src/figures_flow.py
python src/figures_deepen.py
python src/m7_summary.py
python src/p_first_round.py
echo "== ALL DONE: results/ 与 results/figures_data/ 全量从零产出 =="
