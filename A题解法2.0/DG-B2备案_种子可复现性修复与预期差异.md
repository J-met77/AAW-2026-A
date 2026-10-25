# DG-B2 备案：q3 种子可复现性修复（P0）与预期差异披露

> 备案时间：2026-10-24　备案人：流水线总控（解法 2.0 重跑会话）
> 触发依据：D9 双轴代码评审（Standards 轴 P0#1）+《解法2.0-问题1深化与两层交付.md》§3.1 重跑纪律、§四-4 DG-B2 条款。

## 一、缺陷

`q3_pipeline.py` 原两处以内建 `hash(st)`（风格名字符串哈希）派生随机种子：

- 评估段：`rng2 = np.random.default_rng(SEED + hash(st) % 1000)` → 仅影响《问题3_四件套评估.csv》的 `ks_real2real_median` 列（真实对真实基准，100 次随机对半分裂）；
- 画像段：`rng_big = np.random.default_rng(C.seed_of(14, hash(st) % 900))` → 影响《问题3_生成画像.csv》全部 grade/s_hat/ci_lo/ci_hi（生成谱采样）。

Python 3 字符串哈希默认按进程加盐（PYTHONHASHSEED 未固定），`hash('Tripel')` 两次进程取值不同（评审实测验证）。**基线（2026-10-24）产生于单次进程、未知随机盐，跨进程重跑这两个文件必然漂移**——且四件套其余列（nn_ratio/mmd_p/mmd_baseline_split/ks_median）与质量门、迁移、缺陷约束不受影响（ rng 主种子固定）。

## 二、修复

`q3_pipeline.py` 新增 `_style_ord(st)`：风格名 → 按附件 1.csv `tasting_category_fine` 排序序号（确定、跨进程稳定），两处 `hash(st)` 替换为 `_style_ord(st)`。除此之外**零改动**。

## 三、预期差异（修复引入，非回归）

重跑后以下落盘件相对基线为**预期差异**（基线数字产生于未知盐，本身跨进程不可复现）：

| 文件 | 受影响字段 | 不受影响字段 |
|---|---|---|
| 问题3_四件套评估.csv | ks_real2real_median（1 列） | nn_ratio、mmd_p、mmd_baseline_split、ks_median |
| 问题3_生成画像.csv | 全列（grade/s_hat/ci_lo/ci_hi） | —（1100 单元结构不变） |
| fig11 真实风格谱对比（如重渲染） | 由画像派生的渲染 | fig13–17 不受影响 |

论文 v4 涉及画像统计的数字（如区间非退化占比、P95 宽度）一律以**重跑后落盘文件**为准重取；表 8-2 的"真实对真实基准"列同。

## 四、对账豁免（非漂移，先例：解法2.0 §3.1 D1 schema 扩展）

基线中以下审计侧线增补件无产生脚本，重跑不产出，对账按 EXEMPT 记录：`问题2_复现证明_原始值口径.json`、`问题2_6csv复算_原始值口径.json`、`问题3_相关结构保真对照.csv`；`问题2_汇总.json` 的键 `spearman_repro_max_raw口径`（基线手工加入）。

## 五、结论

除上述预期差异外，重跑应与其余全部基线文件逐字节/逐值一致（P06+P06b 复验通过为前置）。若出现其他 DIFF/MISSING，按 DG-B2 停机上报。

## 六、执行结果备案（2026-10-24 重跑完成后回填）

**最终对账（51 件）**：IDENTICAL=44、VALUE-EQUAL=2（卡片版 xlsx 数值全同、Jaccard 表浮点序列化差）、DIFF=2、MISSING=0。两处 DIFF 均为已备案非漂移：

1. `问题3_生成画像.csv`——本备案 §三 的 P0 预期差异（grade 最大差 1、ŝ 最大差 0.484）。其传导：`V1_validation.json` 的 `Q3_画像区间中位宽度` 0→1.0；论文 v4 画像统计已按重跑落盘值更新（中位宽度 1.0 级、非退化 54.5%、P95 宽度 3.0，仍过验收线 ≤2）。`问题3_四件套评估.csv` 实测 IDENTICAL（ks_real2real 中位统计量对随机分裂不敏感），无需启用 §三 的四件套预期差异条款。

2. `V1_validation.json`——Q1 新增键（D1–D4/V1b/V2b/V2c）为解法 2.0 §3.1 已备案 schema 扩展；基线 Q2 的 `spearman_repro_max_raw口径` 为审计侧线手工键。对账器已按此豁免。

**追增修复（评审后补，均为代码-基线不同步的重建）**：

- `q3_pipeline.py` P0 种子修复如 §二（hash(st)→_style_ord）；
- `q2_pipeline.py` MDI 全局对照两处重建：① 8.xlsx《GBM importance MDI》表**无表头**（首行即数据），原解析把重要度当名字列→交集空；改 header=None 按列解析（第 1 列重要度、第 2 列 R 风格名直接对照）；② our_rank 构造按 Borda 终榜**名次列主序**展开（Top-1 全体→Top-2 全体→Top-3 全体）——逆向验证与基线 `mdi_overlap_top20=1、mdi_rankcorr=0.43427419354838714` 精确一致；summary 补 `mdi_note` 键；
- `review_fixes.py` stale_hops 段数据源从（两层化前的）`问题1_感官评分表.csv` 改为 `问题1_内部_三列组.csv`（_等级 列现居内部文件）；其产出（8/11、违规三款 96/185/90 及 pred_s）与基线逐值一致；
- 审计侧线 7 件经 `review_fixes.py`、`q2_subgraph_sens.py`、`m7_summary.py` 复现，全部与基线 IDENTICAL。

**校验结论**：P06 两层制校验 PASS、P06b 卡片校验 PASS（251 sheet/52 显示格/勾位/子项/summary 双层）、P 首轮程序化校验（P04/P06/P11）问题总数 0。重跑纪律达成：固定种子下全部可复现件与 2026-10-24 基线逐文件一致，仅存两处已备案非漂移差异。
