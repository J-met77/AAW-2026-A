#!/usr/bin/env bash
# 解法2.0 从零全量运行序（接口契约 §6 / 规格 §6.2）
# 用法：bash 流水线/code/run.sh     （在沙箱内任意位置可执行；路径自解析）
set -e

CODE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIPE_DIR="$(dirname "$CODE_DIR")"
SB_DIR="$(dirname "$PIPE_DIR")"
PY="${PYTHON:-python}"
S1="$PIPE_DIR/data_derived/scripts"
SRC="$CODE_DIR/src"

echo "=== 沙箱根: $SB_DIR ==="
echo "=== 阶段0 环境自检 ==="
"$PY" - <<'EOF'
import pandas, numpy, scipy, sklearn, openpyxl, matplotlib
print(f"pandas {pandas.__version__} / numpy {numpy.__version__} / scipy {scipy.__version__} "
      f"/ sklearn {sklearn.__version__} / openpyxl {openpyxl.__version__} / matplotlib {matplotlib.__version__}")
EOF

echo "=== 阶段1 数据考据重建（六脚本 + 内联常量两表） ==="
"$PY" "$S1/task8_dimension_dict.py"       # 量纲字典-正式版.csv（234 行，校准集对账）
"$PY" "$S1/task8_finalize_dict.py"        # 字典终检 + 文献阈值表.csv + OAV_ref锚点表.csv
"$PY" "$S1/task3_spearman_verify.py"      # 初版 231 条映射全量 Spearman 复核
"$PY" "$S1/task3_finalize.py"             # 命名映射-终版.csv（231 条）
"$PY" "$S1/task4_bridge.py"               # 感官标签桥接表.csv（94 行）
"$PY" "$S1/task5_7csv_nan.py"             # 7csv_NaN处理报告.md

echo "=== 阶段2 三问主线 ==="
"$PY" "$SRC/q1_pipeline.py"               # 问题1：层0+层1+层2 → 内部件/机读层/区间层
"$PY" "$SRC/q1_card_delivery.py"          # 问题1：卡片式主交付（251 sheet xlsx）
"$PY" "$SRC/q1_deepen.py"                 # 问题1：验证族 + 深化实验 D1-D6
"$PY" "$SRC/q2_pipeline.py"               # 问题2：网络去共线+三法重要性（含断点检查点）
"$PY" "$SRC/q3_pipeline.py"               # 问题3：copula 生成+迁移+质量门

echo "=== 阶段2 图表与汇总 ==="
"$PY" "$SRC/figures_render.py"            # 图渲染（PDF+PNG 300dpi；图表数据契约由三问管线内联导出）
"$PY" "$SRC/figures_flow.py"              # 网络/流程图
"$PY" "$SRC/figures_deepen.py"            # 深化图（fig13-fig17）
"$PY" "$SRC/m7_summary.py"                # V1_validation 验证族汇总
"$PY" "$SRC/p_first_round.py"             # P 校验门（P04/P06/P06b/P11）

echo "=== run.sh 全链完成 ==="
