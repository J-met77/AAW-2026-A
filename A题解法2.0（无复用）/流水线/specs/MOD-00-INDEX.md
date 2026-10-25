# MOD-00 · 模块规格总索引（D3 · D7 直接输入）

> 状态：ready-for-agent。上位文件：《解法2.0-全量规格-从零重跑.md》（下称"规格"）、《接口契约.md》（下称"契约"）、《流水线\specs\规格执行裁定书.md》（下称"裁定书"，R01–R31+Z01/02/03+D6 决策全量生效）。本索引与其余 MOD-01…09 合称"模块规格"，与裁定书同等约束力；冲突时规格原文 > 裁定书 > 模块规格。

## 一、代码载体与依赖图

目录：`流水线\code\`（`run.sh`、`requirements.txt`、`src\`13 模块、`tests\`）。模块名规格 §6.1 固定，不得改名。

```
                    ┌─ q1_delivery ── q1_card_delivery ─┐
common ── q1_pipeline ── q1_deepen（复用 q1_pipeline 函数）│
   │        │                                            │
   │        └────────────（Q3 画像链复用 q1_pipeline 函数）─┴─→ q3_pipeline
   ├── q2_pipeline                                            │
   │                                                          ▼
   └── figures_export ──→ figures_render / figures_flow / figures_deepen ──→ m7_summary
                                                                    │
p_first_round（读 results 全部产物 + 卡片版 xlsx + code 扫描）←─────┘
run.sh：编排以上全部 + 阶段1 脚本 s1–s5（data_derived\scripts\，M3 已交付，不在 D7 范围）
```

依赖要点：
- **common 是唯一公共依赖**：任何模块禁止绕过 common 自行拼路径/读附件（阶段1 脚本除外）。
- **q1_pipeline 是 Q1/Q3 公共算法库**：q1_deepen 与 q3_pipeline 画像链以函数级复用（import）方式调用其标定/融合函数，保证口径一致（规格 §3.6/§5.3"复用管线函数"）。
- **figures_data 是图与渲染之间的唯一接口**：渲染四模块只读 `results\figures_data\`，不读 results 主产物、不读附件。
- **m7_summary / p_first_round 只读不写业务产物**（各自落自己的汇总/报告件）。

## 二、D7 分工包（三个并行代理）

| 包 | 模块 | 关键输入档 | 主 seam 数 |
|---|---|---|---|
| **B**（Q1 系） | common.py、q1_pipeline.py、q1_delivery.py、q1_card_delivery.py、q1_deepen.py | 量纲字典、官方阈值表_8xlsx.csv、文献阈值表、3xlsx_52维映射.csv、S3基线_GradientBoost.csv（D5 补档中） | 见 MOD-01…04 |
| **C**（Q2+Q3） | q2_pipeline.py、q3_pipeline.py | 命名映射-终版.csv、origin映射_S1到1csv.csv（D5 补档中）、派生列成员清单.csv（D5 补档中）、Q1 内部件 | 见 MOD-05/06 |
| **D**（图表+校验+编排） | figures_export/render/flow/deepen.py、m7_summary.py、p_first_round.py、run.sh、requirements.txt | figures_data 契约 CSV、results 产物 | 见 MOD-07/08/09 |

并行约束：C 依赖 B 的 `问题1_内部_三列组.csv` 与 q1_pipeline 可 import 函数（迁移感官级复检、Q3 画像）；D 依赖 B/C 的 figures_data 契约件。D4 拆票时按此排依赖序。

## 三、全局种子表（裁定书 §六 逐字抄录；seed_of(e,s)=42+1000e+s）

| 实验号 | 用途 | sub |
|---|---|---|
| 1 | 层 0 RepeatedKFold(10×5) | 0（字面 seed_of(1)） |
| 11 | Q1 bootstrap B=1000 | 0（字面 seed_of(11)，单 rng 贯穿） |
| 12 | V1b 锚定 ρ bootstrap 200 | 0 |
| 21 | Q2 GBM（sub0=MDI 训练 / sub1=permutation） | 0,1 |
| 22 | Q2 bootstrap 500（ENet/GBM 共用单 rng，含检查点） | 0 |
| 23 | Q2 对半分裂零分布 | 0 |
| 31 | Q3 copula 生成（sub=风格排序序号） | 风格序 |
| 32 | Q3 迁移采样（sub=逐款序号） | 款序 |
| 33 | Q3 MMD 置换 1000 | 0 |

Leiden 100 次种子 1001–1100 为规格 §4.2 字面特例（不套 seed_of，R16）。风格 sub 序号=该风格在 1.csv tasting_category_fine 列的排序序号。随机一律 `np.random.default_rng(seed_of(...))`；禁 `hash()` 派生（开工 §五）。

## 四、results 产物名登记（验收对表=契约 §4 + Z02）

**Q1（5 件 + 内部件）**：`问题1_感官评分表.csv`（250×51 整数）、`问题1_连续分与区间.csv`（250×161）、`问题1_感官评分表_卡片版.xlsx`（251 sheet）、`问题1_验证族.json`、`问题1_内部_三列组.csv`（内部件，Q3/深化用）。
**Q2（9 件 + 内部件）**：`问题2_Top3清单.csv`、`问题2_稳定性表.csv`、`问题2_方法间Jaccard.csv`（两版）、`问题2_Top3回簇展开.csv`、`问题2_论证层_维度Top3与origin.csv`、`问题2_6csv复算对照.csv`、`问题2_复现证明_原始值口径.json`、`问题2_负强对披露.csv`、`问题2_汇总.json`、`问题2_bootstrap检查点.pkl`（内部件，断点续跑）。
**Q3（九件硬口径 + 两补充件，Z02）**：九件=`问题3_迁移结果.csv`(11 行)、`问题3_缺陷约束严格口径.csv`(44 行)、`问题3_生成画像.csv`(1100 行)、`问题3_质量门覆盖.json`(22 风格)、`问题3_四件套评估.csv`、`问题3_相关结构保真对照.csv`、`问题3_基线对照.csv`、`问题3_t2n阈值敏感性.csv`、`问题3_汇总.json`；补充件（存在性检查，不入九件对表）=`问题3_迁移谱.csv`、`问题3_缺陷约束感官级stale_hops.csv`。

## 五、figures_data 契约件登记与单一写者

写者分配（单一写者原则，防双产冲突）：

| 契约件 | 写者 |
|---|---|
| F4_锚定分级表、S1_层0逐维性能对S3、S2_区间信息量 | q1_pipeline |
| D1_OAVref敏感性、D2_V3结构对比、D3_双轨对照、D4_断链OAV证据、D5_表面效度热图、D6_等级分布分锚 | q1_deepen |
| F1a_量纲全景、F1b_校准对账 | figures_export（源=data_derived\中间档） |
| F2_网络节点、F2_网络边、F3_Jaccard、F3_稳定性频率 | figures_export（源=Q2 results+检查点） |
| F5_四件套、S4_质量门覆盖 | figures_export（源=Q3 results） |
| F11_真实风格谱对比、F12_迁移缺陷OAV对照 | figures_export（源=问题3_生成画像/迁移结果/缺陷约束；契约 §5 尾注授权的补充导出，D3 命名登记） |

figures_export 另负责：对上表非自产件做**在位 schema 对表**（缺失/越界→停机），不重算。全部文件名带 `.csv` 前缀名逐字如上（中文段一字不改），落 `results\figures_data\`，`utf-8-sig`。

## 六、D3 命名登记（规格/契约未命名、由本索引定名）

| 产物 | 名字 | 写者 |
|---|---|---|
| M7 关键数字底表 | `results\m7_关键数字底表.json` + `results\m7_关键数字底表.md` | m7_summary |
| 校验门报告 | `results\P_first_round_校验报告.json`（+控制台摘要） | p_first_round |
| fig11/fig12 数据 | `F11_真实风格谱对比.csv`、`F12_迁移缺陷OAV对照.csv` | figures_export |
| 测试库 | `code\tests\test_<模块名>.py`（13 份） | D7 各包 |

## 七、全局工程纪律（全模块硬约束）

1. 读写仅限沙箱 `A题解法2.0（无复用）\` 内；输入白名单=规格 §1.1；`code\src` 只读白名单+data_derived+自身 results。
2. CSV 一律 `encoding="utf-8-sig"`、`index=False`；文本读显式 `encoding="utf-8"`。
3. 数据红线（P04 对象）：无行删除、无异常值删除、−1.824=检出限删失保留、缺失=风格组内中位数插补（兜底全列中位数）、7.csv 三 palate 列结构性排除不插补。
4. 进度打印：bootstrap 每 200 次一报（开工 §五）；长任务（Q1 bootstrap、Q2 bootstrap、Q3 22 风格生成、迁移 11 款）逐阶段打印。
5. 停机上报（规格 §七）触发即抛异常退出非零码并写明条款号，不得改数凑锚。
6. 待补档件（裁定书 §五，D5 执行，D7 开工前必须落位 `data_derived\中间档\`）：`origin映射_S1到1csv.csv`、`派生列成员清单.csv`、`S3基线_GradientBoost.csv`。本文撰写时点三件尚未在位——**B/C 包开工首日先验存在性，缺失即上报 D0**。

## 八、各 MOD 一览

| 文件 | 覆盖模块 | 包 |
|---|---|---|
| MOD-01-common.md | common.py | B |
| MOD-02-q1_pipeline.md | q1_pipeline.py | B |
| MOD-03-q1_delivery.md | q1_delivery.py + q1_card_delivery.py | B |
| MOD-04-q1_deepen.md | q1_deepen.py | B |
| MOD-05-q2_pipeline.md | q2_pipeline.py | C |
| MOD-06-q3_pipeline.md | q3_pipeline.py | C |
| MOD-07-figures_m7.md | figures_export/render/flow/deepen.py + m7_summary.py | D |
| MOD-08-p_first_round.md | p_first_round.py | D |
| MOD-09-runsh_tests.md | run.sh + requirements.txt + tests\ | D |
