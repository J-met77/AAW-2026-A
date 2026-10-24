# M5 · 算法规格（v1.0）

> 依据：M4_model_spec.md v1.0（冻结）+ 黑板口径定案增补。职责=把 M4 spec 转为 M6 可照抄实现的算法层文档。无新模型决策。
> 执行：M5（Z0 代执行，2026-10-24，派发接口限流期间）。

## 0. 求解器与版本矩阵（pin 死，requirements.txt 原样）

| 用途 | API | 版本（已装实测） |
|---|---|---|
| PLS 多输出回归（Q1 层0 主模型） | sklearn.cross_decomposition.PLSRegression | scikit-learn 1.9.1 |
| 岭/弹性网多任务（Q1 层0 消融；Q2 四法之一） | sklearn.linear_model.Ridge / MultiTaskElasticNet | 同上 |
| 重复 K 折 CV | sklearn.model_selection.RepeatedKFold(10×5, seed 派生) | 同上 |
| GBM（Q2 MDI/permutation/SHAP 载体） | sklearn.ensemble.GradientBoostingRegressor（multioutput 自 wrapping） | 同上 |
| permutation 重要性 | sklearn.inspection.permutation_importance(n_repeats=10) | 同上 |
| SHAP 采样近似 | shap.TreeExplainer(interventional, background=shap.sample(100))——**M4-S17/砍序：默认砍**（装包即启用，未装则记降级） | 未装（砍序首位） |
| 加权 kappa | sklearn.metrics.cohen_kappa_score(weights='quadratic') | 同上 |
| 约束 MLE（Q1 层1） | scipy.optimize.minimize(L-BFGS-B, 参数化见 §1.3) | scipy 1.18.1 |
| Spearman/置换检验/正态分位 | scipy.stats.spearmanr / permutation_test(1000) / norm.ppf | 同上 |
| 图与 Leiden（Q2） | igraph.Graph + leidenalg.find_partition(CPM, resolution=1.0, seed=…) | igraph 1.0.0 / leidenalg 0.12.0 |
| 图构建/度中心性 | networkx 3.7（构图）或 igraph 原生（统一用 igraph，避免双库） | igraph 原生 |
| copula 采样（Q3） | numpy rng.multivariate_normal(method='eigh') + 经验分位数反变换 | numpy 2.5.4 |

种子规则（M4-S27）：全局 42；派生 seed=42+1000×实验号+子序号；bootstrap 重复 r 用 seed=42+r。

## 1. 问题 1 算法包

### 1.0 数据准备（量纲字典驱动，common.py）
1. 读 1.csv（250×234）、4.csv（250×52 含元列）、量纲字典-正式版.csv；
2. 特征矩阵 X（250×231）：标识符排除；量纲转换——log10浓度列 `c=10^x`；原始浓度列 `c=x` 后统一 `log10(c+ε)`, ε=列最小正值/2（M4-S1 规范空间）；理化log10 列保持 x（本身就是 log10(物理量)，已是规范空间）；派生汇总列保留原值入 log10(c+ε)；
3. 缺失：风格组内中位数（7.csv 三列 palate 整列缺失政策=排除+披露，不在此管线）；
4. 目标 Z（250×50）：4.csv 对应列（经感官标签桥接表对齐列序）。

### 1.1 层0 重建（主交付口径，M4-S2/S3/S4）
- PLSRegression，n_components∈{2,3,5,8,10,15}：外层 RepeatedKFold(10×5) 内网格选（准则=50 维平均 CV R²），选定后全数据拟合；
- 输出 ẑ（250×50）；逐维 CV R² 与 Spearman → 对 zenodo Table S3 逐维基线表（Figures S1）；
- 消融：Ridge、MultiTaskElasticNet 同协议；7.csv 三段桥（1.csv→186 描述符→4.csv z：两段 PLS）。

### 1.2 层1 统计锚（每维独立）
- 模型：P(z)=ε₀·U(z_atom 附近) + (1−ε₀)·Beta(α,β 正部)；z_atom=左密集簇检测（直方图最小值谷或 −0.5 分位截断，取数据驱动+披露）；约束 μ=−σ·z_atom（0 分映到 z_atom）；
- 参数 (σ,α,β,ε₀) 约束 MLE（L-BFGS-B，σ∈[0.05,10]、α,β∈[0.5,50]、ε₀∈[0,0.6]）；
- 输出 (μ_d, σ_d) 全 50 维 → ŝ=clip(μ+σz, 0, 6)；
- 敏感性：正部族 lognormal 替代 Beta、原子比例固定 0.25、上界法（z_min/z_max 极值反解）三套并列。

### 1.3 层1' 化学锚（逐维分型处理）
- 一级锚维度（|ρ|≥0.30 实测表，M4 spec §5.5.3）：驱动化合物 OAV（浓度管线：列→量纲→[10^x 或直读]→阈值档位（官方>文献）→OAV）；
- 切点：ζ_ℓ 满足 OAV(ζ_ℓ)=o_ℓ=10^{(ℓ−1)/5}（OAV_ref=10 主锚，敏感性 [10,100]）——因 OAV 是 z 的单调函数（对数浓度线性于 x），ζ_ℓ=μ_c+(ln o_ℓ−ln T·k)/斜率，逐维由两参数线性拟合 z→ln OAV 得到；
- blend 维度：origin 类 OAV 成员取 max（M4-S9）；理化维度：真实 IBU/%vol/pH（log10 已还原）分位切点；断链维度清单（dms/diacetyl/t2n 感官维等）回退统计锚并披露。

### 1.4 层2 融合等级化
- 化学锚维度：g(ẑ)=分段线性（结点 (ζ_ℓ, ℓ−0.5)）→ L=round(clip(g,0,6))；
- 统计锚维度：L=round(clip(ŝ_stat,0,6))；两者重合维度化学优先、统计验证（|ζ−ζ^stat| 报告）；
- bootstrap：B=1000 对 4.csv z 重采样（成对行重采样→层0 refit 太贵→仅重采样标定层：z 行重采样→(μ,σ) 与 ζ 重估→等级分布→区间 [P2.5, P97.5]；层0 系数固定为全数据版，披露该近似）。

### 1.5 交付
`results\问题1_感官评分表.csv`：250 行×50 维×4 物理列（等级/s_hat/ci_lo/ci_hi）+ 附录 2 维（A/F_acetaldehyde 纯化学锚定，区间=OAV_ref 敏感性区间，M4-S30）。

## 2. 问题 2 算法包

1. 复现证明：用 1.csv（映射终版）重算 231×231 Spearman vs 2.csv → 偏差表（预期 0.0000）；
2. 建图：正边 ρ≥τ（τ=0.4 主，{0.3,0.5} 敏感性），igraph 无向加权；负强对清单披露；
3. Leiden CPM r=1.0 ×100 次（seed=1001..1100）→ 共簇频率矩阵 → 0.5 阈值化成图 → 终划 Leiden（seed=2026）；resolution 敏感性 {0.5,1,2,4} 附录曲线；
4. 簇代表=簇内加权度最大（平局→总度→字典序，M4-S16）；入模特征=代表集；
5. 四法×bootstrap 500（行重采样，seed=42+r）：
   - 弹性网：MultiTaskElasticNet(50 输出) → 逐维 |coef| 排序；
   - GBM MDI：逐目标 50 棵 GradientBoostingRegressor → feature_importances_；50×500 棵成本≈2.5 万棵——**实现按 M4 spec 允许的提速**：n_estimators=100、max_depth=3 固定（spec §6.3 已给默认）；预计单问 ≈1–2 小时内；
   - permutation：n_repeats=10（同一 GBM 载体）；
   - SHAP：**默认砍**（未装包；M4 砍序首位；若 P 首轮要求补装再启用）→ 三法版+披露；
6. Top-3 定档=全数据四（三）法重要性 Borda 前三；入选频率表按方法分列；
7. Jaccard 两版：bootstrap 内逐次 Top-3 集合 Jaccard 均值（去共线前=全 231 特征、后=代表集）；
8. 论证层：逐维 OAV 汇总（沿用 Q1 管线）+ origin 五分类计数（zenodo Table S1）+ 6.csv 逐（化合物,维度）Spearman 对照（44 行×50 列全表复算）+ MDI 全局对照（Top-3 汇总频次排名 vs MDI top-20 重叠与秩相关）。

## 3. 问题 3 算法包（D6 正式原型）

1. 全风格（22 个 tasting_category_fine）逐风格 copula（D6 原型函数升级）：秩→正态得分→收缩相关（λ 分档 {n≥15:0.5, 10–14:0.7, <10:0.85}，附录扫 {0.3,0.5,0.7,0.85,0.95}）→采样 n_g→clip 值域→拒绝重采（NN 比>3×真实中位、10 次上限、耗尽=末次+未达标标记）；
2. 质量门：NN 比中位数∈[0.45,2.0] + 化学有效性 100%（值域内、无 NaN）+ 逐列 KS p≥0.05 占比≥80% → 覆盖清单（点名 4 风格 Tripel/Kriek/Lambic/Pils/Lager 必须过；长尾先验混合 w=0.5 重试一次 λ=0.95）；
3. 四件套评估：NN 判别比（IQR 尺度，同原型）/MMD（RBF 中位带宽，置换 1000）/聚合 KS（中位数，配真实对真实对半分裂×100 基准）/化学有效检查（含缺陷 OAV 分布 vs 真实）；
4. 缺陷约束：4 化合物级（DMS 17.25 μg/L、diacetyl 0.299 mg/L→μg/L 统一、X4VG 0.206 mg/L、t2n 0.05 μg/L）双口径（严格 OAV≤源 主 / max(源,风格P95) 敏感性）+1 感官级（stale_hops：Q1 模型预测等级≤源等级）；
5. 迁移主实验：Pils/Lager 11 款逐款→Tripel（采样 1000→可行集（过缺陷约束）→等权欧氏最近；稳健性=Q2 重要性加权；消融=分位数 warping）；扩展对由 M7 提议走 DG-B 备案；
6. 画像：生成谱→Q1 层0→三锚标定→等级+区间（B=200）；区间中位宽度≤2 级验收+三级降级阶梯执行记录；
7. 交付 `results\问题3_生成与迁移结果.csv`（GEN/PROFILE/TRANSFER/DEFECT 四段长表）。

## 4. 复杂度与收敛性（论文素材）

- Q1：PLS 拟合 O(K·n·p·q)；bootstrap B=1000 仅标定层（O(B·n·q)）——层0 固定近似已披露；约束 MLE 每维 O(迭代×n)，50 维秒级；
- Q2：GBM 逐目标 500×50 棵为瓶颈（≈O(500·50·n_estimators·n·p·log p)）；Leiden 100 次 O(100·E·√V)；Jaccard O(B·q·3)；
- Q3：copula 特征分解 O(p³)（p=231，秒级/风格）；NN 比全配对 O(n²p)；MMD 置换 1000×O(n²)；
- 收敛/稳定性论证：PLS=凸（给定 K）；GBM 收敛由 shrinkage 保；copula 一致性=经验边际精确保形（秩反变换），相关阵收缩保证正定（λ>0 谱修正）；无留出集限制披露（D7）。

## 5. 工程结构（M6 直接落盘）

```
code\
  requirements.txt  run.sh
  src\
    common.py          # 路径/种子/加载/量纲转换/风格分组/OAV 管线（Q1Q3 共用）
    q1_pipeline.py     # §1 全部 → results\问题1_感官评分表.csv + figures_data\S1\S2\F4
    q2_pipeline.py     # §2 全部 → results\问题2_* + figures_data\F2\F3
    q3_pipeline.py     # §3 全部 → results\问题3_* + figures_data\F5\F6\S4\S5\S6
    figures_export.py  # L10 契约余量（F1 量纲全景等纯数据整理）
```
一键复现：run.sh 顺序执行三管线+figures_export，全程种子派生可复现（M4-S27）。

## 6. M5 上报（交 Z0）

1. SHAP 默认砍（未装包+M4 砍序首位+B1 授权）→ Q2 呈现三法版+披露；若 P 首轮 P05 判消融不足再装启用（决策记 DG-B）。
2. Q1 bootstrap 的层0 固定近似（refit 成本 O(B×PLS) 过高）——已按可辩护方式定稿并披露；如 P 首轮质疑，可对 B=200 子样本做全 refit 版敏感性附录。
3. GBM 500×50 棵为最大算力项：固定 n_estimators=100/max_depth=3（spec 默认）；预计 1–2 小时量级，若超时降 bootstrap 至 300 并披露（B1 内技术参数，不碰 DG-A 的 500 基线——如必须降则记 DG-B 上报）。
