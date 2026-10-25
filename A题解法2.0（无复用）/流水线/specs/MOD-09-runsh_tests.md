# MOD-09 · run.sh + requirements.txt + tests\ 模块规格（编排与测试底座）

> 状态：ready-for-agent。D7 包：D。上位：规格 §6.1/§6.2、契约 §6、开工 §五。

## 一、模块职责

**run.sh**：从零全序执行（阶段1 考据脚本→三问→图表→校验门），`set -e` 硬停语义。**requirements.txt**：环境版本锁定。**tests\**：D7 TDD 用每模块最小测试清单（红→绿），提交包随附。

## 二、run.sh 规格

```bash
#!/usr/bin/env bash
set -euo pipefail
# 工作目录：流水线\code\；PYTHONIOENCODING=utf-8；PYTHONPATH=src
# 阶段1（M3 已交付的考据脚本，幂等重跑）：
#   python ..\data_derived\scripts\s1_量纲字典.py
#   python ..\data_derived\scripts\s2_命名映射终版.py
#   python ..\data_derived\scripts\s3_感官桥接.py
#   python ..\data_derived\scripts\s4_nan报告.py
#   python ..\data_derived\scripts\s5_常量表.py
# 阶段2（三问主线）：
#   python src\q1_pipeline.py
#   python src\q1_delivery.py
#   python src\q1_card_delivery.py
#   python src\q1_deepen.py
#   python src\q2_pipeline.py
#   python src\q3_pipeline.py
# 阶段3（图表）：
#   python src\figures_export.py
#   python src\figures_render.py
#   python src\figures_flow.py
#   python src\figures_deepen.py
#   python src\m7_summary.py
# 阶段4（校验门）：
#   python src\p_first_round.py        # 退出码≠0 时 set -e 即断流，不进论文阶段
```

- 每步前后打印步骤名与耗时；长任务进度由各模块自打（bootstrap 每 200 次一报，开工 §五）。
- **Q2 检查点续跑说明**（脚本头注释+失败分支提示）：q2_pipeline 中断后重跑 run.sh，q2_pipeline 检测 `results\问题2_bootstrap检查点.pkl` 即续跑；如需全量重来，删除该 pkl。
- Windows Git Bash 兼容：路径含全角括号，命令整体加双引号（开工 §五）；不依赖 bash 专属特性。
- 可选 `--stage <n>` 参数分段执行（D3 允许项，便于 G 门分阶段验证；缺省全跑）。

## 三、requirements.txt（契约 §6 逐字锁定）

```
pandas==3.1.0
numpy==2.5.4
scipy==1.18.1
scikit-learn==1.9.1
openpyxl==3.1.5
networkx==3.7
igraph==1.0.0
leidenalg==0.12.0
joblib==1.6.0
matplotlib>=3.10,<3.11
```

（matplotlib 契约写 3.10.x，以段锁定表达；其余精确锁定。Python 3.12 运行时，不写进 requirements。）禁止升级任何包。

## 四、tests\ 最小测试清单（D7 TDD：每模块先红后绿；汇总见各 MOD §六）

| 测试文件 | 覆盖 | 最小集（详见对应 MOD） |
|---|---|---|
| test_common.py | MOD-01 | seed_of 值、feature_space 合成 5 行、三落档断言、oav_series 档序/单位、roster 闭合 |
| test_q1_pipeline.py | MOD-02 | z_atom、MLE 约束/退化、ζ 预检+反解+回退、融合/round、bootstrap B=20 冒烟、7csv 桥、schema |
| test_q1_delivery.py | MOD-03 | 机读/区间 schema 与标注值域、区间序 |
| test_q1_card_delivery.py | MOD-03 | 单卡黄金勾位、迷你簿公式镜像+缓存注入读回、自检失败路径 |
| test_q1_deepen.py | MOD-04 | D1 不变性=1.000、D2 上三角 903、D3 两轨、D6 总和=12500、六件 schema |
| test_q2_pipeline.py | MOD-05 | 复现证明格数、Leiden 玩具图+退化断言、代表平局链、Borda 平票、检查点续跑、回簇/论证、schema |
| test_q3_pipeline.py | MOD-06 | 正态得分/收缩/常数列防护、copula 端到端小样、NN 比与重采、派生重建 R²、质量门停机、迁移空集阶梯、13 件 schema |
| test_figures.py | MOD-07 | 契约验核停机、每渲染模块冒烟+双出+300dpi、m7 出处字段 |
| test_m7_summary.py | MOD-07 | 合成夹具→键齐+出处齐 |
| test_p_first_round.py | MOD-08 | 黄金好件 PASS、逐项坏件 FAIL、P04 扫描器、退出码 |
| test_run_sh.py | MOD-09 | run.sh 语法检查（bash -n）、requirements 与 import 版本一致性 |

约定：不读真实附件的快测试默认跑；`@pytest.mark.slow`（真实数据冒烟/锚点对账）单独 `pytest -m slow`，run.sh 不依赖测试。

## 五、预注册参数逐字表

| 参数 | 值 | 出处 |
|---|---|---|
| 执行序 | 阶段1 s1–s5→q1_pipeline→q1_delivery→q1_card_delivery→q1_deepen→q2_pipeline→q3_pipeline→figures_export→figures_render→figures_flow→figures_deepen→m7_summary→p_first_round | 规格 §6.2 / 任务书 |
| 失败语义 | set -euo pipefail；校验门退出码≠0 即断流 | 规格 §七 |
| 环境版本 | 契约 §6 逐字（见 §三） | 契约 §6 |
| 进度纪律 | bootstrap 每 200 次一报 | 开工 §五 |
| Q2 续跑 | 检查点 pkl 在位即续 | 规格 §6.2 / Z02 |
| 测试库位置 | code\tests\（与实现同库） | 规格 §6.4 产物纪律 |

## 六、测试 seam（D7 先写）

| seam | 抓得住什么 | 漏掉什么 |
|---|---|---|
| S-1 `bash -n run.sh` + dry 分段：语法/路径引号/阶段序 | 编排正确性 | 真实全量执行（G2 门） |
| S-2 requirements↔import 版本一致性（pip check 式断言） | 环境漂移 | — |
| S-3 全 tests\ 在干净环境收集通过（pytest --collect-only） | 命名/夹具错误 | 测试内容（各 MOD seam） |

## 七、边界与停机上报

- run.sh 任一步退出非零即整体失败（set -e）；日志保留最后一步名。
- 版本不一致（实装≠requirements）→ 测试 FAIL 上报，禁 pip 升级以外动作（开工 §一-3）。
- 阶段1 脚本失败属 M3 交付回归，上报 D0 而非 D 包自修。

## 八、实现自由度声明

- run.sh 的进度/计时实现（date 差/SECONDS）与日志重定向形式自由。
- `--stage` 参数与 `--skip-stage1`（考据已跑时）可选实现；缺省行为=全序。
- tests\ 的夹具共享形式（conftest.py）自由；slow 标记注册方式自由。
- 允许在 code\ 根加 `pytest.ini`/`pyproject.toml` 最小配置。
