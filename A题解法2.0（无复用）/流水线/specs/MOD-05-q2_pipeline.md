# MOD-05 · q2_pipeline.py 模块规格（问题 2 主管线）

> 状态：ready-for-agent。D7 包：C。上位：规格 §四（4.1–4.5）、裁定书 R16–R20/R29、Z01、D6-P3。

## 一、模块职责

复现证明（Spearman 口径实锤）→ 2.csv 建图（正边+负强对披露）→ Leiden CPM 共识聚类（Z01 参数包+防退化断言）→ 簇代表压缩 → 三法重要性（119 代表列）→ Borda Top-3+回簇展开 → bootstrap 500 检查点续跑 → 稳定性双口径+Jaccard 两版 → 论证层（origin 落盘计数+OAV 三档+6.csv 参照+官方 GBM 全局对照）→ 九件交付+pkl；τ 敏感性扫描；F2/F3 契约件导出。

## 二、函数级签名

```python
def run() -> None   # 全链条；进度打印（100 次 Leiden 每 20 次一报、bootstrap 每 200 次一报）

def replication_proof(d1, d2map, d6) -> dict
    # 1.csv 原始值重算 Spearman vs 2.csv 上三角 26565 格、vs 6.csv 2200 格（命名映射终版对齐）；
    # 偏差≤6.7e-16 断言（允许 ≤1e-15 浮点容差）；落 问题2_复现证明_原始值口径.json。
def build_graph(rho: pd.DataFrame, tau: float = 0.4) -> ig.Graph
    # 2.csv 唯一图源；正边 ρ≥tau（原始 ρ 权重）；节点三分标识（化合物/理化/Σ汇总列）；
    # 负强对 ρ≤−0.4 披露不入图（参考 91 条）；主 tau=0.4（参考 1569 边）。
def leiden_consensus(g: ig.Graph) -> dict
    # Z01 参数包逐字：100 次重跑种子 1001–1100 字面直传（R16，不套 seed_of，代码注释声明）；
    #   单次 partition_type=CPM、resolution=0.05、n_iterations=-1、weights=原始 ρ；
    # 共识图=共簇频率矩阵 ≥0.5 阈值化取二值边；终划分 Leiden 同参数 seed=1001。
    # 防退化断言（预注册）：终划分社区数∈[10,100] 且 singleton 占比<50%，违反即停机上报。
    # 不加"共识边数不增"类校验（D6-P3；实测 2349>1569 属正常）。
def cluster_representatives(g, partition) -> pd.DataFrame
    # 簇代表=簇内加权度中心性最大（平局→总度→列名字典序）；预期代表集 119 节点（参考，压缩 49%）。
def importance(X_rep: pd.DataFrame, z: pd.DataFrame) -> dict
    # R17：ENet 完全沿用 §3.2 配置与 StandardScaler 管线（逐维）；
    #   GBM=逐维 GradientBoostingRegressor(n_estimators=500, learning_rate=0.05, max_depth=3,
    #   random_state=seed_of(21,0))；permutation 基于逐维 GBM、scoring='r2'、n_repeats=10、
    #   random_state=seed_of(21,1)。SHAP 依预注册砍序砍除并如实披露（"四法设计、三法实现"）。
def borda_top3(imp: dict) -> pd.DataFrame
    # R18：全部在 119 代表列（p=119，Borda 分=120−rank，每法按 |·| 排名）；
    # 三法平均分平票→ENet |系数| 排名高者→再平→列名字典序；主 Top-3=去共线后；前版（231 列）仅 Jaccard 与披露。
def expand_to_cluster(top3: pd.DataFrame, partition, X, z) -> pd.DataFrame
    # R19：回簇展开=簇内 |Spearman ρ| 最高机制成员（与该感官维）。
def bootstrap500(X, z, resume: bool = True) -> dict
    # rng=单一 default_rng(seed_of(22,0))，ENet/GBM 共用、500 次、含检查点续跑：
    # 每 100 次落 results\问题2_bootstrap检查点.pkl（pickle；重启时从检查点恢复 rng 状态与已完成副本）。
    # 入选=该副本该方法重要性 Top-3；Top-1 频率=全数据 Top-1 在副本仍居 Top-1 的频率（逐法）。
def stability_and_jaccard(...) -> pd.DataFrame
    # 方法间 Jaccard=三法三配对（ENet-GBM/ENet-perm/GBM-perm）各自 Top-3 集 Jaccard 的算术平均，
    # 去共线前后两版（参考 0.172→0.238，绝对值低=预期，如实呈现）；Top-1 频率并表。
def argumentation_layer(top3_expanded) -> pd.DataFrame
    # R20：origin=中间档\origin映射_S1到1csv.csv 落盘计数（规格 §4.4 括号计数不可追溯，以落盘为准）；
    # OAV 三档口径标注（官方/文献/A.U.）；6.csv 逐格参照（同数据参照非独立验证）；
    # 官方 GBM 仅全局对照（top-20 重叠、共同化合物秩相关；"目标不同质"声明）。
def tau_sensitivity() -> pd.DataFrame   # τ∈{0.3,0.5} 同 Z01 参数包跑共识，社区计数如实报（D6 实测 25/83）。
def export_figures_data(...) -> None    # F2_网络节点/F2_网络边/F3_Jaccard/F3_稳定性频率（§四 schema）
```

## 三、输入文件（精确路径）

`附件\{1,2,4,6}.csv`、`附件\8.xlsx`（官方 GBM MDI 全局对照）；`zenodo\supplemental.xlsx`（Table S1 origin，经中间档）；`data_derived\{命名映射-终版.csv, 量纲字典-正式版.csv, 感官标签桥接表.csv, 文献阈值表.csv}`；`中间档\{origin映射_S1到1csv.csv(D5 补档), 官方阈值表_8xlsx.csv}`；`results\问题1_内部_三列组.csv` 不需要（Q2 直用 4.csv z 值）。

## 四、输出文件与 schema（全部 `results\`）

| 文件 | 行 | schema（列名逐字） |
|---|---|---|
| 问题2_复现证明_原始值口径.json | — | {vs2csv:{n_cells:26565,max_dev},vs6csv:{n_cells:2200,max_dev},口径:"Spearman 秩相关"} |
| 问题2_负强对披露.csv | 实测(参考 91) | node_a,node_b,rho |
| 问题2_Top3清单.csv | 50 | 维度,rank1,rank2,rank3,rank1_频率,rank2_频率,rank3_频率 |
| 问题2_稳定性表.csv | 50×3 或宽表 | 维度,方法,bootstrap_top3_频率,top1_保持频率 |
| 问题2_方法间Jaccard.csv | 2 | 版本(去共线前/去共线后),ENet_GBM,ENet_perm,GBM_perm,平均 |
| 问题2_Top3回簇展开.csv | 150 | 维度,rank,代表,簇内机制成员,abs_rho |
| 问题2_论证层_维度Top3与origin.csv | 150 | 维度,rank,因素,origin_main,阈值档,6csv参照 |
| 问题2_6csv复算对照.csv | 44×50 转置或长表 | 化合物,维度,rho_6csv,rho_复算,偏差 |
| 问题2_汇总.json | — | 社区数/代表数/τ 扫描/Jaccard 两版/Top-1 频率/SHAP 砍除声明/复现证明摘要 |
| 问题2_bootstrap检查点.pkl | 内部件 | 断点续跑用，不入九件对表（Z02） |
| figures_data\F2_网络节点.csv | 231 | node,node_type(化合物/理化/Σ汇总),community_id,is_representative,weighted_degree |
| figures_data\F2_网络边.csv | 主 τ 边数(参考 1569) | src,dst,rho |
| figures_data\F3_Jaccard.csv | 2 | 版本,配对,jaccard |
| figures_data\F3_稳定性频率.csv | 50 | 维度,ENet_top3_freq,GBM_top3_freq,perm_top3_freq,ENet_top1_keep,GBM_top1_keep,perm_top1_keep |

## 五、预注册参数逐字表

| 参数 | 值 | 出处 |
|---|---|---|
| τ 主值 | 0.4；敏感性 {0.3,0.5} | 规格 §4.2 |
| 负强对披露 | ρ≤−0.4（与主 τ 对称），披露不入图 | R16 |
| Leiden 种子 | 1001–1100 字面直传（不套 seed_of，注释声明） | R16 / 裁定书 §六 |
| Leiden 参数包 | CPM、resolution=0.05、n_iterations=-1、单次边权=原始 ρ、共识图≥0.5 二值边、终划分同参数 seed=1001 | Z01 / D6-P3 |
| 防退化断言 | 社区数∈[10,100] 且 singleton 占比<50%，违反停机 | Z01 |
| 簇代表 | 簇内加权度中心性最大；平局→总度→字典序；预期 119 节点 | 规格 §4.3 |
| ENet（Q2） | 完全沿用 §3.2 配置与 StandardScaler 管线 | R17 |
| GBM | 逐维 GBR(500, 0.05, depth3)，random_state=seed_of(21,0) | R17 |
| permutation | 基于逐维 GBM、scoring='r2'、n_repeats=10、random_state=seed_of(21,1) | R17 |
| SHAP | 依预注册砍序砍除，如实披露（四法设计三法实现） | 规格 §4.3 |
| Borda | p=119、分=120−rank、三法平均取前 3；平票→ENet 排名→字典序；主 Top-3=去共线后 | R18 |
| 回簇展开 | 簇内 \|ρ\| 最高机制成员 | R19 |
| bootstrap | 500 次、rng=seed_of(22,0) 单 rng 共用、检查点续跑、入选=副本 Top-3 | R19 / 裁定书 §六 |
| Jaccard | 三配对各自 Top-3 集 Jaccard 算术平均；去共线前后两版 | R19 |
| origin 计数 | 以落盘 origin映射_S1到1csv.csv 为准；规格括号数不复述（§1.6 口径澄清） | R20 / 裁定书 §四-4 |
| GBM 全局对照 | 仅 top-20 重叠+共同化合物秩相关；严禁逐维度冒用 | 规格 §1.3-6/§4.4 |

## 六、测试 seam（D7 先写）

| seam | 抓得住什么 | 漏掉什么 |
|---|---|---|
| S-1 `replication_proof` 用已知合成矩阵自证（自相关矩阵重算偏差=0）+真实档跑通 26565/2200 格数断言 | 口径+格数硬不变量 | 浮点 1e-16 级差异（容差断言） |
| S-2 `leiden_consensus` 玩具图（两 clique+桥点）：社区数=2、共识边=频次≥0.5、种子字面可重放；退化图（全孤立）触发断言停机 | Z01 全参数包+防退化 | 真实 2.csv 社区数（邻域 30–50 对账） |
| S-3 `cluster_representatives` 平局三连胜出序（加权度>总度>字典序） | 平局链 | — |
| S-4 `borda_top3` 合成三法得分含平票：120−rank、平票裁决、Top-3 前后版本隔离 | R18 全口径 | — |
| S-5 `bootstrap500` 降配 B=10：检查点写读续跑（杀进程重启后 rng 状态续接、无重复副本）、单 rng | 续跑机制（Z02 内部件要求） | 500 次真实频率值（参考 0.45/0.39 整数级） |
| S-6 `expand_to_cluster`/`argumentation_layer`：合成簇内已知最高 |ρ| 成员胜出；origin 档计数=落盘计数 | R19/R20 | 真实 origin 分布（如实报） |
| S-7 九件+pkl+F2/F3 schema 列名逐字断言 | 交付对表 | — |

测试库：`code\tests\test_q2_pipeline.py`（igraph/leidenalg 玩具图用 ig.Graph.Tree/numpy 构造）。

## 七、边界与停机上报

- **停机上报**：防退化断言违反；社区数出邻域 [30,50]（开工 §四，如实报不作失败性回调）；代表集出 [100,140] 邻域；复现证明偏差>1e-15；origin/S3 补档缺失；bootstrap 续跑检查点损坏且无法重建。
- τ 敏感性计数（D6 实测 25/46/83）与规格参考 35/46/34 偏离=整数级锚点，如实上报不作失败（Z01 明示）。
- 非停机：Jaccard 绝对值低、Top-1 频率<0.5=预期结果如实呈现。

## 八、实现自由度声明

- igraph 布局/邻接构造方式自由；加权度中心性可自算（sum of |ρ| over cluster edges）或用库函数，口径=簇内边权和。
- 共簇频率矩阵的实现（membership one-hot 内积）自由。
- 检查点 pkl 的内部结构自由（建议 {done_count, rng_state, results_acc}），验收只认 S-5 续跑判据。
- bootstrap 副本内是否重做共识聚类：**不重做**（R19 口径=重要性层 bootstrap，图结构冻结于主划分；D3 落位，见 Further Notes ②）。
- Top-1 频率参考值（ENet 0.45/GBM 0.39）为比例类锚点但开工 §四 未列邻域——按整数级对待如实报。
