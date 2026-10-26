# GLOSSARY 术语·代号·同义轮换统一表（L12 定稿，2026-10-26）

- 服务对象：全部写作/改写/图表/审校智能体（L08 摘要、L13 事实核对、L14 评委模拟、Z1 降 AI、L15 排版、L10 图表中文化）。
- 维护规则：
  1. **专业术语一词到底**：同一概念全文只用一个叫法（§一）。已统一的历史混用见《L12_统一报告.md》消歧/统一清单，正文不再复现旧叫法。
  2. **代号不翻译进正文**：数据字段名/代码标识符在正文首次出现时可保留原名并括注中文（"列名沿用附件原字段名"），业务表述一律用 §二 的中文业务名；L10 图表中文化标签同此。
  3. **同义轮换仅限非术语**（§三）：结论动词、程度副词、衔接词等可按语境轮换，但**同一改法（同一变体、同一种句式调整）全文不超过 2 次**，第 3 次起必须换写法或改写句子结构；专业术语不轮换。
  4. 含义不明的新标识符登记 §四 [待确认] 上报 L01，禁止猜测翻译/展开。
  5. 本表变更需 L01 裁决；符号记号见 `symbols.json`（31 条终版）与 s3 表 tab:symbols。

---

## 一、专业术语表（一词到底）

| 中文术语 | 英文/记号 | 首次出现 | 口径注释 |
|---|---|---|---|
| 处理后面板响应（简称处理后响应） | processed panel response, $Y$ | 2.1.2 式(1) | 监督对象；逐品评员缩放中心化后跨参与者平均；单位"处理后响应"（无量纲量表）；不可逆推原始0—6，不称"原始分" |
| 原始0—6等级 | raw 0–6 scale | 2.1.2 | 不可识别，正式交付为不可识别表（保持未知）；区间连接号全文用长破折号"—" |
| 品评员 | panellist, $t\in\mathcal{R}_{id}$ | 2.1.2 | 人类评分者；与"品评器"严格区分 |
| 品评器 | frozen rater | 4.3.2 | 已冻结的首轮全250款ExtraTrees感官画像参照模型；仅问题三沿用，未反馈任何选择 |
| 评分卡／监督表 | score sheet／supervision table | 2.1.1 | 12张无评分选择卡缓存均0，不作真实零分或校准锚 |
| 啤酒编号 | `beer` | 2.1.1 | 唯一表间连接键；长数字 `beer_id`（213行）不用于连接 |
| 主表存储值／可配对校准值 | $x_{ij}$／$c_{ij}$ | 2.1.3 | 部分列 log10 存储；正校准配对支持见37列/33列口径 |
| 对数浓度差 | $\ell_{ab}$ | 2.1.3 式(2) | 仅两端已证 log10 且同单位时可解释 |
| 综合属性 | aggregate attributes | 2.1.1 表1 | 热量+总酯+总酒花香气+总酸+总硫共5项；引述原文标注时用"计算属性"，指被删列时用"综合量"（主稿同义词族，按语境保留） |
| 非聚合特征 | non-aggregate features | 4.3.2 | 226项，综合属性诊断带用 |
| 中位数插补 | median imputation | 2.1.1 表1 | 全文统一词（原"中位填补/中位插补"已统一）；只在训练分区内估计 |
| 复核队列 | review queue | 2.1.3 | 缺失、参考非正值、统计外栅栏，不统称错误数据 |
| 风格 | style, $s_i$ | 2.1.1 | 22个细分风格；全文 style 一律译"风格"（不写"样式"） |
| 风格哑变量 | style dummies, $S$ | 4.2.1 | 均值投影去除风格均值部分；风格只是已观测混杂之一（假设4） |
| 训练内选择器 | nested selector | 4.1.2 | 嵌套交叉验证（五外折×三内折）训练内选出的候选；统一叫"训练内选择器"（"嵌套"仅作过程/口径定语，如"嵌套折外口径"） |
| 六候选 | Mean/JointET/GroupedET/IndividualET/ChemET/NoAggregateET | 4.1.1 | 全称全文一致；不用主稿短名 Joint/Grouped/Individual/Chem/NoAggregate |
| 主指标 | primary metric, $M$ | 4.1.1 式(4) | 五外折×50目标等权归一化RMSE；分母为外训练目标总体标准差（ddof=0，总体口径）；分组语境称"主NRMSE" |
| 折外 | out-of-fold (OOF) | 4.1.2 | 未见过该外折的预测口径（$\widehat y^{(-k)}$）；正文一律"折外"，"OOF"只用于数据字段语境 |
| 外折／内折 | outer／inner fold ($k$／$h$) | 4.1.1 | 五外折×三内折 |
| 留出 | holdout | 2.2.1 | 真实留出（Q3 $\mathcal{C}$）、分组留出（GroupKFold5）；与"折外"严格区分 |
| 留一 | leave-one-out | 5.3 | 仅用于OOD规则"训练留一最近邻95%门限"，不用于交叉验证语境 |
| 折内校准区间（预测区间） | split-conformal interval, $I_d(x)$ | 4.1.1 | proper160/cal40、$k=37$；覆盖解释依赖交换性（假设3）；宽度单位为处理后响应 |
| proper／cal 子集 | proper／calibration subsets | 4.1.1 | 每外训练分区200样本固定二分160/40；校准子集记 $\mathcal{C}_{\mathrm{cal}}$（L12 消歧） |
| 覆盖／宽度 | coverage／width | 5.1 | 名义90%；逐目标边际覆盖非同时覆盖 |
| 薄弱目标 | weak targets | 5.1 | pooled $R^2$ 最低维度；"目标/维度"均指50维感官目标维度（近义词，见表末注） |
| 分布外 | OOD | 5.3 | 稳健z>5或训练留一最近邻95%门限；只标记不删除 |
| 完全随机／随机／非随机缺失 | MCAR／MAR／MNAR | 5.2 | 首次出现给全称+缩写；MNAR不涵盖并明示 |
| 分组留出 | GroupKFold5 | 5.3 | 按细分风格整体分组的五折留出（固定JointET叶3） |
| 共表达图 | co-expression graph, $A_{jk}$ | 1.2／4.2.1 | 有符号邻接矩阵，主阈值0.70；"主图"=主阈值0.70下图；不称完整风味调控网络 |
| 单分子 | single molecule | 4.2.1 | 主答案217个；排除5计算属性+8物化混合池+1内标 |
| 秩相关（Spearman） | rank correlation, $\rho_{jk}$ | 4.2.1 | 通称"秩相关"；确指算法时写 Spearman；Pearson 仅在对照语境出现 |
| 孤点／连通分量 | isolated nodes／components | 4.2.1 | 主阈值下148孤点/164分量；与替代组（182）不同名不同物 |
| 风格调整 | style adjustment | 2.2.1／4.2.1 | $M_S$ 均值投影+rank-z标准化后的一对一条件关联口径 |
| rank-z 标准化 | rank-z | 4.2.1 | 取平均秩后标准化，记 $R(\cdot)$ |
| 同时收缩（秩岭）回归 | shrinkage ridge regression, $\widehat B$ | 4.2.1 式(9) | 固定正则强度25（正文不引入 λ） |
| Top3候选集 | Top3 set, $\mathcal{T}_d$ | 4.2.1 | 两个名次平均最小的三项；第$b$次重采样记 $\mathcal{T}_d^{(b)}$ |
| 入选频率 | selection frequency, $\widehat\pi_{jd}$ | 4.2.1 式(10) | 200次风格分层重采样；单体频率用百分数、平均频率用小数（主稿口径） |
| 分层重采样 | stratified resampling | 4.2.1 | 主口径：风格内有放回抽原数量样本对×200；敏感性对照为"普通pairs bootstrap"（对级自助） |
| 替代组 | substitute groups | 4.2.1 | complete-link（完整链接）层次分组、距离 $1-\lvert\rho\rvert$；≠图连通分量 |
| 折外置换（置换影响） | out-of-fold permutation, $\Delta_{jd}$ | 5.3 式(18) | 各外测试集风格内部单列或整组同步置换一次；64棵树多输出森林 |
| 符号反转 | sign flip | 4.2.2 | 边际→风格调整相关的符号改变（2723对） |
| 化学先验 | chemical priors | 4.2.2 | 27个预定配对，只作描述级核对，不手改排名 |
| 代理（两义） | proxy | 4.2.2／4.3.2 | ①Q2"代理与直接作用"=统计代理作用；②Q3"感官代理"=品评器输出的缺陷维度代理值；按上下文，不混用 |
| 风格条件分布（风格条件生成） | style-conditional distribution | 1.2／4.3.1 | 假设5的低复杂度统计候选模型；适用性由留出诊断决定 |
| 工作坐标／工作变换 | working coordinates $z$ | 4.3.1 | $\log(1+\max(c,0)/a_j)$+𝒜内标准化；不把未知单位改称浓度 |
| 共享收缩协方差 | shared shrinkage covariance, $\widehat\Sigma$ | 4.3.1 | Ledoit–Wolf收缩+微小对角正则；Cholesky因子 $L$ |
| 生成温度 | generation temperature $t=0.65$ | 4.3.1 式(12) | 与式(1)品评员哑标 $t$ 局部区分（见 s3 备注） |
| 十配置 | ten configurations | 4.3.1 | 主模型/无均值收缩/强均值收缩/对角协方差/低温/全温/风格bootstrap/共享残差bootstrap/rank8因子/Gaussian copula；"共享残差、rank8、copula、主模型(main)"为同物短名 |
| A/B/C隔离（角色划分） | $\mathcal{A}$/$\mathcal{B}$/$\mathcal{C}$ roles | 4.3.1 | 九轮互斥：𝒜生成训练、ℬ独立评价、𝒞真实留出；ℬ角色称"评价"（"识别"仅用于识别率/识别器） |
| 能量距离 | energy distance, $\widehat{\mathcal E}$ | 4.3.1 式(13) | ℬ标准化空间，$\delta=\lVert\cdot\rVert_2/\sqrt{231}$，含对角项 |
| 样本数匹配距离（匹配距离） | sample-size matched (energy) distance | 4.3.1 | 三风格等权、每风格抽 $n_{\mathcal{A},s}$ 条、20次Monte Carlo；**"三风格"专指 Tripel/Kriek/Lambic**，勿写"三目标匹配距离"（与Pareto三目标冲突） |
| 多样性比／识别率／精确复制率 | diversity ratio／recognition／exact copy | 4.3.2 | 生成评价旁证；复制阳性对照=风格bootstrap（100%） |
| 迁移强度／残差保留 | $\alpha$／$\rho$ | 4.3.1 式(14) | $\alpha\in\{0,0.05,\ldots,1,1.25\}$，$\rho\in\{0,0.5,1\}$；每源64候选 |
| 缺陷保护集 | protected defect set, $\mathcal{D}$ | 4.3.1 | 九项；DMS/DES/H$_2$S/MeSH 为 µg/L、余为 mg/L（不得相加） |
| 缺陷约束（不增） | non-increase constraint | 1.2／4.3.1 | $c_j^{\mathrm{new}}\le c_j^{\mathrm{source}}$；"不增"不消除既有超阈 |
| 坐标上界／上界投影／协方差调整 | $b_{\mathcal{D}}$／$q_{\mathcal{D}}$／$\widetilde v$ | 4.3.1 式(15)(16) | 先投影后协方差调整，再训练支持域修复并复施缺陷上界 |
| 三目标（Pareto） | $d_T$/$d_{\mathrm{change}}$/$d_{\mathrm{ID}}$ | 4.3.1 式(17) | **"三目标"一词专指此三者**：目标距离、改动量、个体残差损失（简称"个体损失"） |
| 非支配候选／Pareto前沿 | non-dominated／Pareto front | 4.3.1 | 容差 $10^{-10}$；代表=固定预算代表（0.5档） |
| 预算（固定预算代表） | budget | 4.3.1／5.2 | 0.25/0.5/1三档；统计预算而非安全限值 |
| 原谱回退 | native fallback | 4.3.1 | 含缺失的精确原谱为显式回退例外，不计数值有限新谱 |
| 旧端点／新代表 | legacy endpoint／new representative | 4.3.2 表2 | 旧端点=同一主生成器 $\alpha=1,\rho=1$；同33次𝒞源出现与同一ℬ识别器下重算 |
| 感官代理 | sensory proxy | 4.3.2／图9 | 冻结品评器的缺陷维度预测变化；化学不增≠感官安全 |
| 冻结 | frozen | 2.2.3／4.3.2 | 冻结流程/冻结品评器：不重训、不重选、不回改主方案 |
| 经验带 | empirical band | 4.3.2 | 226非聚合特征+正则10岭+90%带；带内≠组成正确 |
| 独立计算审计 | independent computational audit | 5.3 | 1112项检查0失败，不调用原有校验程序 |
| 三后端交叉核对 | three-backend cross-check | 5.3／6.1 | 全文统一"三后端"（不写"多后端"） |
| 非收敛 | non-convergence | 5.3 | 3个非收敛候选/0被选代表/2进有限Pareto，如实保留 |
| 优先统计候选 | priority statistical candidates | 1.2／2.2.1 | "关键因素"的操作化界定；非唯一致味因子/清单 |
| 留出诊断 | holdout diagnostics | 假设5／4.3.1 | 模型适用性由留出诊断而非模型名称决定 |

> 注：**目标／维度**——50维感官响应的同一对象两种视角（"目标"$d$ 强调预测对象，"维度"强调响应空间与字段名，如"香气酒花总维度"），为论文既有用法，按语境使用不算混用；涉迁移目标风格时写"目标风格/目标中心/目标距离"。

---

## 二、代号对照表（数据字段／代码标识符 ↔ 中文业务名）

### 2.1 化合物/化学字段（正文保留原字段名，业务表述用中文名）

| 标识符（附件字段名） | 中文业务名 | 出现处 |
|---|---|---|
| ethyl_hexanoate | 己酸乙酯 | 2.1.3 |
| ethyl_octanoate | 辛酸乙酯 | 2.1.3／4.2.2 |
| ethyl_acetate | 乙酸乙酯 | 2.1.3／4.3.2 |
| isopentyl_acetate | 乙酸异戊酯 | 2.1.3 |
| isoamyl_alcohol | 异戊醇 | 2.1.3 |
| isobutanol | 异丁醇 | 2.1.3 |
| linalool | 芳樟醇 | 4.2.2 |
| phenethyl_acetate | 乙酸苯乙酯 | 4.2.2 |
| ethyl_decanoate | 癸酸乙酯 | 4.2.2 |
| eugenol | 丁香酚 | 4.2.2 |
| furfural | 糠醛 | 4.2.2 |
| glycerol | 甘油 | 4.2.2 |
| n.tetradecanol | 正十四烷醇 | 4.2.2 |
| n.octanol | 正辛醇 | 4.2.2 |
| ethanol..v.v. | 乙醇（字段名后缀 `v.v.` 为附件原名一部分，含义未明，见 §四） | 4.2.2 |
| CO2.PSI. | 二氧化碳（压强，字段名含单位 PSI） | 4.2.2 |
| MeSH | 甲硫醇（methyl mercaptan/methanethiol） | 4.2.2／4.3.1 |
| 4VG / X4vg（感官维度） | 4-乙烯基愈创木酚（化合物）；X4vg=其气味维度 | 4.2.2／4.3.1 |

### 2.2 缺陷/保护物质（𝒟 九项）

| 标识符 | 中文名 | 单位 |
|---|---|---|
| DMS | 二甲基硫醚（dimethyl sulfide） | µg/L |
| Diacetyl | 双乙酰 | mg/L |
| 4VG | 4-乙烯基愈创木酚 | mg/L |
| trans-2-nonenal | 反-2-壬烯醛（感官维度字段名 t2n） | mg/L；缺阈值 |
| Acetaldehyde | 乙醛 | mg/L |
| DES | **[待确认]** 全称（主稿未展开，疑为二乙基硫醚，正文保留缩写不展开） | µg/L |
| H2S | 硫化氢 | µg/L |
| MeSH | 甲硫醇 | µg/L |
| SO2 | 二氧化硫 | mg/L |

### 2.3 感官维度字段名（50 维；正文/图注中文化用左列中文名）

| 字段名 | 中文业务名 | 出现处 |
|---|---|---|
| A_hops_all | 香气·酒花总维度 | 4.2.2 |
| F_esters_ethac | 风味·酯类乙酸维度 | 4.2.2 |
| F_esters_flower | 风味·酯类花香维度 | 5.1 |
| F_esters_（族前缀） | 风味·酯类…维度（F_ 前缀=Flavour 组；A_ 前缀=Aroma 组） | 2.1.1 |
| F_malt_grain | 风味·麦芽谷物维度 | 5.1 |
| F_hops_woody | 风味·酒花木质维度 | 4.2.2 |
| diacetyl | 双乙酰气味（维度） | 4.2.2／5.1 |
| alcohol | 酒精感 | 4.2.2 |
| co2 | 二氧化碳感 | 4.2.2 |
| bitternes | 苦味维度（**字段名原文如此**，缺 e，引用时保留原拼写并括注） | 4.2.2 |
| acidity | 酸度 | 4.2.2／4.3.2 |
| lactic | 乳酸 | 4.2.2／4.3.2 |
| dms | DMS 气味 | 4.2.2 |
| t2n | 反-2-壬烯醛气味 | 4.2.2 |
| stale_hops | 陈酒花味 | 5.1／4.3.2 |
| barnyard | 谷仓异味（**统一译名**，不写"马厩味"） | 2.1.2／5.1 |
| X4vg | 4VG 气味维度 | 4.2.2 |
| Aroma／Flavour（组名） | 香气组／风味组（各15维，英式拼写 Flavour） | 1.1／2.1.1 |
| 口感/风格香辛/潜在缺陷 | —（20维三组中文名，无字段前缀） | 2.1.1 |

### 2.4 风格名（比利时啤酒风格，保留拉丁名）

| 标识符 | 说明 |
|---|---|
| Tripel | 生成/迁移目标风格（28款） |
| Kriek／Lambic | 生成风格（10/11款） |
| Pils/Lager | 迁移源风格 |
| Blond（31款）／Faro（3款） | 样本量最大/最小风格（不均衡表述用） |

### 2.5 模型/配置/超参代号

| 代号 | 中文业务名/含义 |
|---|---|
| ExtraTrees（极端随机树） | 基学习器，首现给全称+英文 |
| Mean／JointET／GroupedET／IndividualET／ChemET／NoAggregateET | 六候选（训练均值/联合/分组/逐维/化学/删综合量） |
| NestedSelector | 训练内选择器（数据字段语境） |
| main／rank8／copula 等 | 十配置短名（见 §一"十配置"） |
| 120棵树／max_features=0.7／叶节点{3,8}（逐维固定3） | 共同规格 |
| proper160/cal40 | proper/cal 二分子集 |
| 64棵树 | 折外置换森林 |
| seed 20261023 | 主随机种子 |
| ddof=0 | 总体标准差口径 |
| α网格/ρ三档/预算0.5 | 迁移搜索设置 |
| 九轮 | 互斥 A/B/C 角色划分数 |
| 40谱×22风格×十配置×九轮 | 每轮生成量与总量 79200 |
| frozen first-round rater | 冻结首轮品评器 |

### 2.6 结果数据列名（figures_data 数据契约；L10/P 审计对照用）

| 列名 | 中文业务名 |
|---|---|
| primary_fold_macro_nrmse | 主指标（折级宏NRMSE） |
| coverage／mean_width | 逐目标覆盖/平均宽度 |
| mechanism／rate／primary_mean／primary_sd_over_seeds | 缺失机制/档位/主指标均值/跨种子标准差 |
| matched_ED／matched_baseline | 匹配能量距离/真实A—C基线 |
| diversity_ratio／exact_copy | 多样性比/精确复制率 |
| dT／dChange／dID／pareto／selected | 三目标/非支配/代表标记 |
| consensus_stratified_frequency | 主分层重采样入选频率 |
| consensus_ordinary_frequency | 普通pairs bootstrap入选频率 |
| imputed_marginal_rank_correlation／style_adjusted_rank_correlation | 边际/风格调整秩相关 |
| marginal_adjusted_sign_flip | 符号反转标记 |
| nonlinear_mean_delta_MSE | 折外置换影响（Δ_jd 口径） |
| robust_max_abs_z／ood_flag | 稳健z/OOD标记 |
| mean_delta／max_delta | 感官代理平均/最大变化 |
| pooled33_C_source_occurrences／equal9_split_mean | 表2两权重口径（33次源出现合并/九轮等权） |
| legacy_alpha1_rho1／new_fixed_budget／source | 表2三方案（旧端点/新代表/原谱） |
| beer／beer_id | 啤酒编号/长数字ID（不用） |
| S1/S4/S7 | 作者公开工作簿三表（配对核验用） |
| *_sum | 四项综合量列（NoAggregateET 删除对象） |
| CSV/NPZ | 科学数据文件格式（104份一致性核对） |

### 2.7 缩写

| 缩写 | 全称/口径 |
|---|---|
| OOF | out-of-fold，正文作"折外" |
| RMSE／NRMSE／R² | 均方根误差/归一化(归一化均方根)误差/决定系数；宏=宏平均（50目标等权） |
| MCAR/MAR/MNAR | 完全随机/随机/非随机缺失 |
| OOD | 分布外 |
| ECDF | 经验分布函数（七档ECDF=首轮历史辅助） |
| NA | 缺失/未知（原始0—6保持NA） |
| SD | 标准差（seed SD=跨种子标准差、轮间SD=轮间标准差，两者不同） |
| PSI | 压强单位（CO2.PSI. 字段名内） |
| LOD/LOQ | 检出限/定量限（正文写"检出限"，感官阈值≠LOD/LOQ） |

---

## 三、同义轮换表（高频非术语表达；服务 Z1/L14，防机械化）

约束：同一变体或同一种句式调整**全文 ≤2 次**；专业术语（§一）不适用本表。

| 表达类 | 允许变体 | 语境说明 |
|---|---|---|
| 结论动词 | 表明／说明／显示／反映 | 强证据用"表明/说明"，图表数据用"显示"，间接证据用"反映/提示"；同段不连用同词 |
| 弱推断动词 | 提示／可能与…有关 | 仅用于相关性/旁证，不用于已核验结论 |
| 支持/佐证 | 支持／佐证／与…一致 | "支持将其视为…"为固定句式族（候选定位），保留 |
| 程度（正向） | 有限（收益）／小幅（改善）／略高于 | 数值差异小时用"略/小幅/有限"，不夸大 |
| 程度（负向） | 恶化／退化／更差 | 指标变坏：误差类用"恶化/退化"，折间比较用"更差" |
| 程度（大） | 明显／大幅 | **"显著"保留给统计显著性语境**；定性差异一律"明显"（L12 已改正1处） |
| 相近 | 几乎相同／大体同量级／接近 | 对比句按量级选词 |
| 衔接（并列） | 此外／同时／与之并行 | 相邻段落不重复用同一个 |
| 衔接（转折/对比） | 与之相对／而／但 | 对照论证用"与之相对"，句内让步用"但/而" |
| 衔接（因果） | 因此／因而／故 | 结论句轮换；"故"偏文言，每章 ≤2 次 |
| 列举引出 | 依次为／分别为 | 配合数字序列；同一节内两种交替用 |
| 评价（保守性） | 保守／审慎 | 方法特征用"保守"，解释边界用"审慎" |
| 保留负结果 | 如实保留／不作截断／不掩盖 | 已为固定句式族，轮换使用 |

---

## 四、[待确认] 清单（上报 L01，正文暂按现状处理）

| # | 项 | 现状处理 | 疑点 |
|---|---|---|---|
| 1 | DES（缺陷保护集成员） | 正文保留缩写 DES，不展开中文全称 | 主稿未给全称；疑为二乙基硫醚（diethyl sulfide），**未确证，禁止在正文展开** |
| 2 | ethanol..v.v. 后缀 `v.v.` | 字段名整体保留；业务名"乙醇"（4.2.2 有"乙醇—alcohol"先验配对佐证） | 后缀含义未明 |
| 3 | bitternes | 引用时保留原拼写并括注"字段名原文如此" | 附件字段缺 e（bitterness），系源数据拼写 |

---

*L12 2026-10-26 建立；随 P16/L14 反馈滚动更新（职责 6）。*
