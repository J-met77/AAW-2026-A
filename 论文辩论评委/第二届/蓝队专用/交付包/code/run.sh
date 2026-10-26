#!/usr/bin/env bash
# =============================================================================
# run.sh —— 从零全序执行（MOD-09 §二；规格 §6.2 执行序）
# 工作目录：流水线\code\；PYTHONIOENCODING=utf-8；PYTHONPATH=src
#
# 【Q2 检查点续跑说明】q2_pipeline 中断后重跑本脚本：q2_pipeline 检测
#   results\问题2_bootstrap检查点.pkl 即自动续跑（500 次 bootstrap 从断点接续，
#   rng 状态与已完成副本恢复，无重复副本）；如需全量重来，先删除该 pkl 再跑。
#
# 失败分支提示：任一步退出非零即断流（set -euo pipefail），不进论文阶段；
#   阶段1（s1–s5）失败属 M3 交付回归 → 上报 D0；阶段2/3 失败看各模块停机条款号；
#   阶段4 p_first_round 退出码≠0 = G4 门未过，按报告逐项回修后重跑。
#
# 用法：./run.sh [--stage <1-4>] [--skip-stage1]   （缺省全序执行）
# =============================================================================
set -euo pipefail

cd "$(dirname "$0")"
export PYTHONIOENCODING=utf-8
export PYTHONPATH=src

STAGE=""
SKIP_STAGE1=0
if [ "${1:-}" = "--stage" ]; then STAGE="${2:-}"; fi
for a in "$@"; do
  if [ "$a" = "--skip-stage1" ]; then SKIP_STAGE1=1; fi
done

run_step() {
  local name="$1"; shift
  echo ""
  echo "=============================================================="
  echo ">>> [$(date +%H:%M:%S)] 步骤：$name"
  local t0=$SECONDS
  "$@"
  echo "<<< [$(date +%H:%M:%S)] 完成：$name（耗时 $((SECONDS - t0)) 秒）"
}

stage1() {
  if [ "$SKIP_STAGE1" = "1" ]; then echo ">>> --skip-stage1：跳过阶段1（考据已跑）"; return 0; fi
  run_step "阶段1 数据考据 s1_量纲字典"   python "../data_derived/scripts/s1_量纲字典.py"
  run_step "阶段1 数据考据 s2_命名映射终版" python "../data_derived/scripts/s2_命名映射终版.py"
  run_step "阶段1 数据考据 s3_感官桥接"   python "../data_derived/scripts/s3_感官桥接.py"
  run_step "阶段1 数据考据 s4_nan报告"    python "../data_derived/scripts/s4_nan报告.py"
  run_step "阶段1 数据考据 s5_常量表"     python "../data_derived/scripts/s5_常量表.py"
}

stage2() {
  run_step "阶段2 问题1 主管线"      python "src/q1_pipeline.py"
  run_step "阶段2 问题1 机读/区间层" python "src/q1_delivery.py"
  run_step "阶段2 问题1 卡片版"      python "src/q1_card_delivery.py"
  run_step "阶段2 问题1 深化 D1-D6"  python "src/q1_deepen.py"
  run_step "阶段2 问题2 网络与重要性（支持检查点续跑）" python "src/q2_pipeline.py"
  run_step "阶段2 问题3 生成与迁移"  python "src/q3_pipeline.py"
}

stage3() {
  run_step "阶段3 图表 契约导出与对表" python "src/figures_export.py"
  run_step "阶段3 图表 数据图渲染"     python "src/figures_render.py"
  run_step "阶段3 图表 机制示意图"     python "src/figures_flow.py"
  run_step "阶段3 图表 深化图+15图收口" python "src/figures_deepen.py"
  run_step "阶段3 图表 m7 数字底表"    python "src/m7_summary.py"
}

stage4() {
  run_step "阶段4 校验门 P04/P06/P06b/P11（退出码≠0 即断流，不进论文阶段）" \
    python "src/p_first_round.py"
}

case "$STAGE" in
  1) stage1 ;;
  2) stage2 ;;
  3) stage3 ;;
  4) stage4 ;;
  "") stage1; stage2; stage3; stage4 ;;
  *) echo "用法: ./run.sh [--stage <1-4>] [--skip-stage1]"; exit 64 ;;
esac

echo ""
echo "=============================================================="
echo ">>> run.sh 全序完成（$(date +%H:%M:%S)）"
