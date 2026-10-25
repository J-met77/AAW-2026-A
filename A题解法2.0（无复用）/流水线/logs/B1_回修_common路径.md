# logs / B1 回修报告：common.py 路径可移植性（P10/P15 高危项闭环）

- 时间：2026-10-25；执行：D7 tdd-implementer（回修票：common.py 路径可移植性，P10/P15）。
- 改动面：`code\src\common.py`（仅路径解析，零计算逻辑改动）+ `code\tests\test_common.py`（S-1 seam 增 4 测试）。
- 输入依据：P10 报告遗交事项、P15 报告 L3-①（import 不报错、错误延迟至首次 I/O）、P14 终审 S1 建议、回修票原文。

## 一、实现要点（common.py L20 区域）

`_SB` 由硬编码改为 `_resolve_sb_root()` 模块加载即解析，判据=候选根下 `附件\1.csv` 存在：

1. ① 环境变量 `MATHORCUP_SB_ROOT`——**显式配置即权威**：有效则接管；**无效立即 RuntimeError 停机，不静默回退**（设计裁定：显式指定若被忽略，P15 式探针/复跑会拿到错误根而无人察觉，与"配置错误即时暴露"直接矛盾；空串视为未设置）。
2. ② `__file__ 回溯 Path(__file__).resolve().parents[3]`（与 `data_derived\scripts` s1–s5 同款约定：`<沙箱根>\流水线\code\src\common.py`）。
3. ③ 原沙箱绝对路径最后回退（注释说明：保住既有部署原位行为）。
4. ②③ 皆败 → 模块加载即抛错并枚举全部候选（P15 闭环：错误不再延迟到首次读文件）。

本机回归零差分证明：新解析 `_SB` 与原硬编码字面量**逐字符相等**，ATT/PIPE/DERIVED/RESULTS/FIGDATA/ZEN 全部不变。

**提请 D9 注意**：票面"按优先级①②③"未明示"①无效时是否回退"；本实现取"①设即权威、无效即停"。若 D9 裁定应为"①无效回退②"，仅需改 `_resolve_sb_root` 一处（测试 `test_env_var_invalid_halts_at_import` 同步改期望），其余不受影响。

## 二、测试（红→绿，S-1 seam 扩展）

新增 `TestS1SbRootResolution`（子进程隔离驱动，模块常量 import 时定型故进程内不可重演；骨架 1.csv 仅存在性探针、模块加载不读内容）：

| 测试 | 红（修复前） | 绿（修复后） |
|---|---|---|
| ①有效环境变量接管（envroot 骨架根） | FAIL（仍指硬编码根） | ok |
| ①无效环境变量 import 即停（P15） | FAIL（exit 0 无停机） | ok |
| ②无环境变量 __file__ 回溯（复制代码树+fback 骨架根） | FAIL（仍指硬编码根） | ok |
| 真树默认解析守卫（parents 约定对真沙箱根） | ok（守卫） | ok |

- 红：3 失败 1 守卫，亲见（3 red 全为断言失败，非报错）。
- 绿：`MATHORCUP_SLOW=1 python -m unittest tests.test_common` → **24 例 OK**（原 20+新 4）。
- 全量快测：`python -m unittest discover -s tests` → 218 例，1 失败 13 跳过。**该失败为既有问题，与本票无关（A/B 铁证见 §四）**。套件基数 209→218 为其他 D7 并行新增测试所致。

## 三、smoke 验证（解析正确 + 计算不变）

`logs\_b1_tmp\smoke_driver.py`（P15 L3-② 同款手法）：断言 `_SB`==真实沙箱根 → 重定向 `common.RESULTS/FIGDATA` → `logs\_b1_tmp\sbx\` → `q1_pipeline.run(smoke=True)`，真件零触碰。日志：`logs\_b1_tmp\B1_smoke_run.log`。

- 锚点与 P15 记录逐位一致：ENet CV R²=0.1670（邻域 [0.10,0.25]）、V3=0.8251、V2=0.2345（B=20 披露）、中位宽 1.00、化学锚 7/50。
- 产物对比（smoke 输出 vs 真件基线 sha256）：
  - **F4_锚定分级表.csv：c316b94d919ff7d0 == c316b94d919ff7d0 逐位一致**
  - **S1_层0逐维性能对S3.csv：71c82ab3409fe345 == 71c82ab3409fe345 逐位一致**
  - S2/内部三列组/验证族.json 差异仅限 B 依赖项（三列组 211 列中 97 列 ci_lo/ci_hi 差异、114 列逐位一致，与 P15 记录同型同数；smoke B=20 vs 全量 B=1000，预期行为）。
- 真件不变性终验：五件（F4/S1/S2/三列组/验证族）sha256 **与 mtime 均未变**，全程未写入 `results\` 真件；测试现场自清洁（`tests\_tmp_pathres` 已移除）。

## 四、遗留与上报

1. **既有失败（非本票，请 D0 转交）**：`tests.test_p_first_round.T31Run.test_golden_run_exit0_and_report_schema` 失败（P11 措辞红线扫描命中 `论文\大纲契约.md`、`论文\表述规则核对单.md` 禁词"赛题错误/题目错误/不实"）。A/B 铁证：将 common.py 临时还原为旧硬编码版单跑该测试**同样失败**、恢复新版后仍同败，且新解析与旧字面量逐字符相等 → 与本回修零相关。归因：`p_first_round.py`（04:03 修改，D0 预检 209 例时代之后）并行改动引入。
2. 提交包 README 的"解压即跑"说明可补一句 `MATHORCUP_SB_ROOT` 用法（属 P00/Z0 装配票，未动）。
3. 工作证据留存：`logs\_b1_tmp\`（584K：基线/新 common 备份/smoke 驱动/日志/sbx 产物），供 D9 复核后可清。

## 五、请 D9 评审

diff 范围：`code\src\common.py`（头部长度 +40 行，路径解析函数化）、`code\tests\test_common.py`（+1 测试类 4 例）。重点核对：§一 的 ① 权威性裁定、错误消息停机条款风格、零计算逻辑改动声明。
