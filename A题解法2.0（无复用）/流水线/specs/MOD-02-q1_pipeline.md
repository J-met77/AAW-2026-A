# MOD-02 · q1_pipeline.py 模块规格（问题 1 主管线）

> 状态：ready-for-agent。D7 包：B。上位：规格 §3.1–3.8、裁定书 R01–R15/R29、Z03、D6-P1。

## 一、模块职责

实现 Q1 主交付轨全链条：特征空间（调 common）→ 层 0 化学重建（三候选 CV 择优）→ 层 1 统计锚 MLE → 层 1' 化学锚（语义直锚+类 OAV+ζ 反解+断链回退）→ 层 2 融合与 bootstrap 区间 → 验证族 V1/V1b/V2/V2b/V2c/V3/V5/V6 → 落盘内部件与 figures_data 三契约件；附带 S3 基线对表与 7.csv 路径消融。**本模块同时是算法库**：q1_deepen 与 q3_pipeline 以 import 方式复用本模块标定/融合函数（规格 §3.6/§5.3"复用管线函数保证一致"），故函数签名即内部契约，改名须经 D9。

## 二、函数级签名

```python
def run() -> None
    # 主入口：按 一、顺序执行并落盘全部输出（§四）。进度打印（bootstrap 每 200 副本一报）。

# --- 层 0（规格 §3.2，R02）---
def layer0_cv(X: pd.DataFrame, z: pd.DataFrame) -> dict
    # 三候选共享 RepeatedKFold(10 折×5 次, random_state=seed_of(1))：
    #   PLS 族内六候选 n_components∈{3,5,8,10,15,25} 以 CV 均值 R² 择优出代表；
    #   Ridge(alpha=100)；MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000)。
    # 全部 Pipeline(StandardScaler→模型)。R²=逐折 50 维 R² 算术均值再 50 折均值；Spearman ρ 仅报告。
    # -> {"cv_table": DataFrame(候选×[R2_mean,ρ_mean]), "best": 名称, "model": 全数据重训最优模型}
def layer0_predict(model, X) -> pd.DataFrame   # ẑ（250×50，列=4.csv 维序）

def baseline_vs_s3(cv_table_逐维: pd.DataFrame) -> pd.DataFrame
    # 逐维 50 行：本模型 CV R² vs 中间档\S3基线_GradientBoost.csv（F5 锁定 GradientBoost 列，
    # 经感官标签桥接表对齐 4.csv 维码）；输出对照表并导 S1（§四）。

def path_ablation_7csv(d1, d7) -> dict
    # R03：输入=7.csv 183 个非缺失描述符列；两段均 PLS(10)：
    #   段1 正态得分(183)→X̂_norm(231)，段2 X̂_norm→ẑ(50)；端到端样本内 R²=ẑ vs 4.csv z（逐维+均值），
    #   两段监督样本均 n=250 全量、无留出、如实标注。-> {"逐维R2": Series, "均值R2": float}

# --- 层 1 统计锚（规格 §3.3，R04/R05/R06）---
def z_atom_estimate(z: np.ndarray) -> float
    # [min(z),Q40(z)] 等宽 24 bin，计数最大 bin 中点；平局取 z 较小侧 bin（R05）。
def stat_anchor_mle(z: np.ndarray, starts: tuple = (0.5, 1.0, 2.0)) -> dict
    # 密度 f(s̃)=ε₀·N(s̃;0,0.35²)+(1−ε₀)·Beta(s̃/6;α,β)/6，似然计 f(s̃)/σ（雅可比）；
    # s̃=μ+σz 未截断、s̃∉[0,6] 按 clip 后位置取密度不重归一（R04）。约束 μ=−σ·z_atom。
    # L-BFGS-B 多起点(0.5/1/2)取 logL 最大；副初值 α=β=2、ε₀=0.2 固定；
    # bounds σ∈[0.05,10]、α,β∈[0.5,50]、ε₀∈[1e-3,0.6]。
    # 退化判据：clip 前线性值 μ+σz 的 250 款中位>4.5 → σ=6/(z_max−z_min) 闭式，
    # μ 以新 σ 按 μ=−σ·z_atom 重解（R06）。-> {sigma,mu,alpha,beta,eps0,degenerate,z_atom}
def stat_anchor_apply(z: np.ndarray, params: dict) -> np.ndarray   # ŝ=clip(μ+σz,0,6)

# --- 层 1' 化学锚（规格 §3.4，R07/R08/R09/Z03/D6-P1）---
DIRECT_ANCHOR: dict   # 12 维固定映射（R08/F2，禁 argmax）：
    # bitternes↔bitterness、X4vg↔X4VG、lactic↔lactic_acid.mg.L.、acetic↔acetic_acid.g.L.、
    # alcohol↔ethanol..v.v.（Z03 官方 1.757256 v/v 直锚）、coriander↔linalool、metallic↔iron、
    # orange↔limonene(R-200 文献档2-b)、clove↔limonene(备选 eugenol-40)、
    # dms↔DMS、diacetyl↔diacetyl、t2n↔X.E..2.nonenal（后三者预期断链，仍先算 ρ）
BLEND_MAP: dict       # 30 个 A_/F_ esters/hops/malt 族列 → origin 类固定映射：esters→Yeast、
    # hops→Hops、malt→Malt（R08）；类 OAV=该类内有官方阈值成员的 OAV 取 max 聚合；
    # 余 8 维（acidity/aftertaste/barnyard/body/co2/overall/sweetness/stale_hops）直接统计锚。
def anchor_rho(z: np.ndarray, oav: pd.Series) -> float
    # R07：ρ=Spearman(z_dim, 锚量 OAV)（lnOAV 单调等价；ζ 回归用 lnOAV）。
def anchoring_tiers() -> pd.DataFrame
    # 逐维 50 行锚定决策表：维度、锚型（语义直锚一级 ρ≥0.30 / 二级 0.10–0.29 / 断链 ρ<0.10 或负 /
    # 类OAV（ρ≥0.10 过）/ 类OAV回退 / 统计锚（余 8 维+断链+回退的最终路径））、锚对象、ρ。
    # D6-P1：25/25 为参考上界，实测分布如实落盘；论文措辞按"化学锚为通过校验的子集"。
def solve_zeta(z: np.ndarray, ln_oav: np.ndarray) -> dict
    # cheap-first 预检（D6-P1）：|β₁|≥ln10/6≈0.384 才继续；OLS lnOAV~z（含截距，250 样本，R09）；
    # ζ_ℓ=(ln o_ℓ−β₀)/β₁，o_ℓ=OAV_ref^((ℓ−1)/5)（OAV=1 锚 1 级下界、10 锚 6 级，Fechner 等比）；
    # 排序后校验（有限、跨度>0、域 ±3 内）；失效（含平凡退化、切点相等）→ {"ok": False} → 该维回退统计锚并披露。

# --- 层 2 融合与 bootstrap（规格 §3.5，R10/R11/R12）---
def fuse_chemical(z: np.ndarray, zeta: np.ndarray) -> np.ndarray
    # 分段线性 g，结点 (ζ_ℓ, ℓ−0.5)，ℓ=1..6；[ζ₁,ζ₆] 外按首/末段斜率线性外推再 clip[0,6]（R10）。
def to_grade(s_hat: np.ndarray) -> np.ndarray
    # 等级=round(ŝ)，numpy 默认 banker's；ℓ−0.5 边界按其归偶（R11）。区间端点同口径。
def bootstrap_intervals(X, z, B: int = 1000) -> dict
    # rng=单一 np.random.default_rng(seed_of(11,0)) 贯穿、维序=4.csv 列序（R12）。
    # 副本内全链条重算：行重采样→层 0 重训→锚定分级/断链/z_atom 依副本重判→化学切点全重算
    # →统计锚快拟合（单起点 σ=1，副初值同 R04；边界反解闭式重解）；
    # 副本内校验失效的化学锚维按统计锚路径出等级（保证 1000 次完整），回退发生率入验证族披露。
    # 区间=[2.5%,97.5%] 分位取整（R11）。-> {"ci_lo":DataFrame,"ci_hi":DataFrame,"fallback_rate":…}

# --- 附录维（规格 §3.7 层②）---
def appendix_dims(X_conc, thr, lit) -> pd.DataFrame
    # A/F_acetaldehyde：ŝ=clip(1+5·log10(OAV)/log10(OAV_ref),0,6)；等级=round(ŝ)；
    # 区间=OAV_ref∈{10,100} 两档非抽样区间（降置信）。

# --- 验证族（规格 §3.6，R13）---
def validation_family(...) -> dict
    # V1=化学锚维"化学机制等级 vs 同输入统计兜底等级"逐（维×酒）池化二次加权 κ，单值；
    # V2=12500 cell 副本等级≠点估计等级的副本比例全表平均；V2b=同口径|Δ|≥2；V2c=全局最大|Δ|；
    # V1b=化学锚维锚定 ρ（R07 口径）行 bootstrap 200 次 95% CI，rng=seed_of(12,0)；
    # V3=重建等级维度间相关 vs 5.csv（经桥接表对齐，上三角 Spearman，903 对）；
    # V5=5 风格×8 关键维（R13.6 名单）中位等级表面效度；V6=区间信息量（预注册线：中位宽≤2 级）。
```

## 三、输入文件（精确路径）

`附件\{1,4,5,7}.csv`、`附件\8.xlsx`（阈值经 common）、`zenodo\supplemental.xlsx`（S3，经中间档）、
`流水线\data_derived\{量纲字典-正式版.csv, 感官标签桥接表.csv, 文献阈值表.csv, OAV_ref锚点表.csv}`、
`流水线\data_derived\中间档\{官方阈值表_8xlsx.csv, S3基线_GradientBoost.csv(D5 补档), origin映射_S1到1csv.csv(D5 补档, 类OAV 成员用)}`。

类 OAV 成员定义依赖 origin 主类（R08 类=Origin_main；成员=该类 231 列中有官方阈值者）——origin 映射档缺失时停机上报。

## 四、输出文件与 schema

| 文件 | 行×列 | schema |
|---|---|---|
| `results\问题1_内部_三列组.csv` | 250×211 | beer + 50×{dim}_等级(int64)/_s_hat(float)/_ci_lo(int64)/_ci_hi(int64) + 2×{A,F}_acetaldehyde_等级/_s_hat/_ci_lo/_ci_hi/_note(str) |
| `results\问题1_验证族.json` | — | 键：V1,V1b,V2,V2b,V2c,V3,V5,V6 + 锚定分级分布 + 副本内回退发生率 + 各参考锚点值 |
| `results\figures_data\F4_锚定分级表.csv` | 50 | 维度,锚型,锚定对象,ρ,置信标注 |
| `results\figures_data\S1_层0逐维性能对S3.csv` | 50 | 维度,ENet_R2,PLS_R2,Ridge_R2,S3_GB_R2,主模型 |
| `results\figures_data\S2_区间信息量.csv` | 50 | 维度,中位区间宽,预注册线(2.0),置信标注 |

置信标注值域（R15 逐字）：主表维∈{"一级锚","二级锚","统计锚","断链-统计锚"}；附录维 _note="附录维：纯化学锚定降置信"。D3 落位澄清（Further Notes ①）：类 OAV 通过维按 R07 ρ 分档标"一级锚/二级锚"；类 OAV ρ<0.10 回退维标"统计锚"；"断链-统计锚"仅用于语义直锚断链维（GLOSSARY #28 口径）。

## 五、预注册参数逐字表

| 参数 | 值 | 出处 |
|---|---|---|
| PLS 候选 | n_components∈{3,5,8,10,15,25} 族内 CV 择优代表族 | 规格 §3.2 / R02 |
| Ridge | alpha=100 | 规格 §3.2 |
| ENet | MultiTaskElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=5000) | 规格 §3.2 |
| CV | RepeatedKFold(10 折×5 次, random_state=seed_of(1))；三候选共享折分；主模型按 CV 均值 R² 择优 | 规格 §3.2 / R02 |
| 层 0 种子 | seed_of(1)（字面） | 裁定书 §六 |
| 7.csv 桥 | 183 列；两段均 PLS(10)；n=250 全量标注 | R03 |
| z_atom | [min,Q40] 等宽 24 bin 峰中心；平局取小 z 侧 | R05 |
| 混合密度 | ε₀·N(·;0,0.35²)+(1−ε₀)·Beta(s̃/6;α,β)/6；雅可比 /σ；副初值 α=β=2、ε₀=0.2 | 规格 §3.3 / R04 |
| bounds | σ∈[0.05,10]、α,β∈[0.5,50]、ε₀∈[1e-3,0.6]；约束 μ=−σ·z_atom | 规格 §3.3 |
| 退化回退 | clip 前线性值中位>4.5 → σ=6/(z_max−z_min)，μ 随之重解 | R06 |
| 锚定分级 | ρ≥0.30 一级；0.10–0.29 二级；<0.10 或负=断链→统计锚兜底并披露 | 规格 §3.4 |
| blend 类映射 | esters→Yeast、hops→Hops、malt→Malt 固定（禁 argmax）；类 OAV=max 聚合；ρ<0.10 回退 | R08 / D6-P1 |
| ζ 预检 | |β₁|≥ln10/6≈0.384（cheap-first） | D6-P1 / 裁定书 §三-1 |
| ζ 反解 | OLS lnOAV~z 含截距 250 样本；ζ_ℓ=(ln o_ℓ−β₀)/β₁；校验有限/跨度>0/域±3 | 规格 §3.4 / R09 |
| 切点 | o_ℓ=OAV_ref^((ℓ−1)/5)，ℓ=1..6 | 规格 §3.4 |
| 融合 | 化学锚=分段线性 g 结点 (ζ_ℓ,ℓ−0.5) 外推+clip[0,6]；统计锚=ŝ 直接等级化；等级=round | 规格 §3.5 / R10 / R11 |
| bootstrap | B=1000；rng=seed_of(11,0) 单 rng 贯穿；维序=4.csv 列序；副本内全链条重算；区间 2.5%/97.5% 分位取整 | 规格 §3.5 / R12 |
| V1b | 200 次，rng=seed_of(12,0) | 裁定书 §六 |
| 主交付轨 | 重建轨（层0 ẑ→三锚标定→等级） | R13-1 |
| 附录维 | ŝ=clip(1+5·log10(OAV)/log10(OAV_ref),0,6)；区间={10,100} 两档非抽样 | 规格 §3.7 层② |

## 六、测试 seam（D7 先写）

| seam | 抓得住什么 | 漏掉什么 |
|---|---|---|
| S-1 合成小数据 `z_atom_estimate`（双峰、平局、单调）逐值断言 | R05 分箱/平局/峰中心口径 | 真实 50 维分布行为（锚点对账兜底） |
| S-2 合成 z `stat_anchor_mle`：可恢复 μ=−σz_atom 约束、退化触发闭式、bounds 不越 | R04/R06 全部 | 真实 MLE 数值稳定性（运行日志+锚点） |
| S-3 合成 (z,lnOAV) `solve_zeta`：|β₁|<0.384 拦截、良好数据 ζ 精确反解、外点域校验回退 | D6-P1 预检+R09 校验链 | 真实通过率（预期低，参考上界 25 维） |
| S-4 `fuse_chemical`+`to_grade`：结点线性、外推斜率、banker's round 边界（0.5/1.5/2.5） | R10/R11 | — |
| S-5 `anchoring_tiers` 真实数据：50 行闭合（12 直锚+30 blend+8 统计），ρ 分档与映射固定无 argmax；锚型分布落盘 | R07/R08 结构正确性 | 25/25 分布复现（整数级锚点，如实上报） |
| S-6 `bootstrap_intervals` 降配 B=20 合成冒烟：ci_lo≤ci_hi、值域 0–6、回退路径有产出、单 rng 消费可重放 | R12 结构 | B=1000 真实数值（进度打印+区间中位宽锚点） |
| S-7 `path_ablation_7csv`：183 列闭合、两段 PLS(10)、端到端 R² 有界 | R03 | 与层 0 的相对量级（参考值仅报告） |
| S-8 产物 schema 断言（211/50 行、列名逐字、dtype） | 交付 schema 硬不变量 | 内容正确性（由上游 seam 覆盖） |

测试库：`code\tests\test_q1_pipeline.py`（合成数据用固定 rng 构造，禁读真实附件的测试标 `@pytest.mark.slow` 单独跑）。

## 七、边界与停机上报

- **停机上报**（规格 §七/开工 §四）：V3<0.75；ENet CV R² 出 [0.10,0.25]；V2 翻转率>0.5；区间中位宽>2.5 级；任何比例类锚点超邻域——如实报条款号，不得改数凑锚。
- **非停机回退**（预期主路径，D6-P1）：直锚断链、类 OAV ρ<0.10、ζ 校验失效、bootstrap 副本内失效——全部回退统计锚并计数披露。
- origin/S3 补档件缺失 → 停机（前置环境）。
- 层 0 三候选任一训练发散（NaN/inf）→ 停机上报（非预期）。
- 整数级锚点（等级分布七计数之和=12500 为硬不变量必须精确；各计数本身允许偏离并上报）。

## 八、实现自由度声明

- scipy.optimize 具体调用形式、logL 并列起点择一规则（logL 完全相等时取起点序前者）自由。
- bootstrap 的行重采样实现（rng.integers 一次 250 个/B 次循环）自由——**rng 消费次序允许不同**，等级分布七计数、区间端点属整数级锚点，不要求逐位复现（开工 §四）。
- 验证族 JSON 的嵌套形态自由，但 §四 所列键名必须逐字在位（P06/P11 与 m7_summary 依赖）。
- S1/S2/F4 列名按 §四 逐字；附加披露列（如 ζ 表、断链明细）可并入 F4 或验证族 JSON，位置自由。
- 层 0 模型对象持久化（joblib）可选，非交付件。
