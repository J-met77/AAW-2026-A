# 提交附件说明（2026 MathorCup 大数据挑战赛 赛道 A）

## 一、内容清单

```
code/            全部源代码：run.sh（全序执行入口）、requirements.txt（版本锁定）、src/ 14 个模块、tests/ 单元测试
                 核心模块：common.py（公共底座）/q1_pipeline.py（问题一主管线）/q1_delivery.py（机读+区间层）
                 /q1_card_delivery.py（卡片版）/q1_deepen.py（深化实验）/q2_pipeline.py/q3_pipeline.py
                 /figures_*（图表）/m7_summary.py（数字底表）/p_first_round.py（程序化校验门）
results/         三问全部交付物（CSV/JSON/XLSX）+ figures_data（图表数据契约件）
                 问题一三层交付：问题1_感官评分表.csv（机读层 250×51 整数）/ 问题1_连续分与区间.csv（区间层）
                 / 问题1_感官评分表_卡片版.xlsx（卡片式主交付，251 工作表）
data_derived/    数据考据产物六件（量纲字典/命名映射终版/感官标签桥接表/NaN 报告/文献阈值表/OAV_ref 锚点表）
                 + scripts/（考据重建脚本）+ 中间档（对账证据）
```

## 二、问题一三层交付说明

- **机读层** `问题1_感官评分表.csv`：250 款 × 50 维 0–6 整数宽表（beer + 50 维，4.csv 规范命名）。
- **区间层** `问题1_连续分与区间.csv`：每维连续分 ŝ 与 bootstrap 95% 区间（{dim}_s/{dim}_ci_lo/{dim}_ci_hi）；
  附录维 A/F_acetaldehyde 为纯化学锚定（OAV_ref∈{10,100} 两档非抽样区间），置信标注降级说明见 _note 列。
- **卡片式主交付** `问题1_感官评分表_卡片版.xlsx`：严格按官方 3.xlsx 品评协议模板逐格填写，251 个工作表
  （beer_1…beer_250 + summary）。填写规则：
  - **强度行（28 维）**：1–6 分在对应分数字正上方的勾选格打 `x`，**0 分整行留空**（模板公式约定全空=0 分）；
  - **子项行（24 维）**：首列出现标记格 `x`=该子项出现（等级≥1）、空=不出现；显示列为**协议投影**
    （出现时继承同族强度行等级，非独立 0–6 评分）；
  - **显示列（Q/AG）**：静态整数（强度=等级、子项=投影值）；summary 表为跨卡公式镜像，已注入缓存值，
    机读与 Excel 打开显示一致；
  - 唯一相对模板的修正：summary 表 barnyard 公式错线（模板指向 $AG$76=stale_hops 格）修正为 $AG$90。

## 三、复现说明

1. 环境：Python 3.12 + `pip install -r code/requirements.txt`（版本已锁定，勿升级）。
2. 数据放置：附件 9 件置于 `附件/`；zenodo 原文补充材料 `supplemental.xlsx` 置于 `zenodo/`；
   阶段 0 命名映射初版置于根目录（详见 code/src/common.py 的沙箱根解析与 run.sh 头注）。
3. 执行：`bash code/run.sh`（四阶段全序：数据考据→三问管线→图表→程序化校验门；约 2–2.5 小时，
   问题二 bootstrap 支持检查点续跑，中断重跑即接续）。
4. 确定性：全局种子 42（派生 42+1000×实验号+子序号）；问题二 Leiden 共识聚类使用预注册种子 1001–1100。
5. 校验：`code/src/p_first_round.py` 为程序化校验门（P04 数据红线/P06 机读与区间层/P06b 卡片版/P11 数字对账），
   全部 PASS 方为有效产物。

## 四、主要结果入口

问题一验证族 `results/问题1_验证族.json`；问题二汇总 `results/问题2_汇总.json`（含 Top-3 清单与稳定性双口径）；
问题三汇总 `results/问题3_汇总.json`（质量门覆盖/迁移/生成画像）；图表数据契约 `results/figures_data/`。
