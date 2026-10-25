# C 包 D7 报告 · q2_pipeline.py + q3_pipeline.py（票据 T14–T22）

> 2026-10-24。实现者：D7-C。上位：MOD-05/06、裁定书（R16–R29/Z01/Z02/补裁-01）、TICKETS T14–T22、D6-P2/P3。
> 测试库：`code\tests\test_q2_pipeline.py`（20 测试）、`code\tests\test_q3_pipeline.py`（22 测试），unittest/纯 assert、合成数据（不读真实附件）。

## 一、实现要点（逐票）

- **T14 复现证明**：`replication_proof(d1,z,d2map,d6)` 纯函数（上三角 26565 格 + 44×50 逐格重算比对）；`run()` 内经命名映射-终版（2.csv 双轴）与桥接表（6.csv 双轴：44 条 6.csv 项=化合物行→1.csv 列、50 条 5.csv 项=感官长名→4.csv 维码）完成对齐。偏差>1e-15 停机。
- **T15【风险】Leiden 共识（Z01）**：`build_graph`（τ=0.4 正边原始 ρ 权重、231 全节点含孤立点、节点三分标识）+`negative_pairs`（ρ≤−0.4 披露不入图）+`leiden_consensus`（种子 1001–1100 字面直传·代码注释声明、CPM res=0.05/n_iterations=-1、共簇频率≥0.5 二值共识边、终划分同参数 seed=1001、防退化断言社区数∈[10,100] 且 singleton<50% 违反抛 RuntimeError）+`cluster_representatives`（簇内边权和>总度>字典序平局链）。
- **T16 三法重要性（R17/R18/R19）**：ENet=§3.2 管线一次多任务拟合逐维|系数|；GBM=逐维 GBR(500,0.05,3) seed_of(21,0)；perm=基于该 GBM r2×10 seed_of(21,1)；SHAP 砍除入汇总声明。`borda_top3`（p+1−rank、平票→ENet 排名→字典序）；`expand_to_cluster`（簇内|ρ|最高机制成员）；`top3_to_long` 宽转长。
- **T17【风险】bootstrap500（R19/Z02）**：单 rng default_rng(seed_of(22,0)) 行重采样贯穿，副本=ENet 多任务重拟合+逐维 GBM 重拟合+其 perm 提取（三法入选频率齐备，满足稳定性表 50×3 与 F3 七列 schema；"ENet/GBM"模型重拟合口径与裁定书一致）；检查点每 100 次 pkl {done,rng_state,acc,idx_acc}，重启恢复 rng 状态无重复副本、完成态幂等不重拟合；GBM/perm 预注册种子与执行序无关→joblib 并行确定性。
- **T18 论证层与集成（R20）**：origin 以中间档落盘计数（过滤 # 注释行/4 汇总行/4 内标=227 化合物口径）；OAV 三档标注（官方 43/文献档2/A.U./非化合物—）；6.csv 逐格参照；官方 GBM（8.xlsx MDI 表）仅全局对照（top-20 重叠+Spearman 秩相关+"目标不同质"声明）；τ 扫描 0.3/0.5 同 Z01 参数包；`produce_outputs` 十三件落盘（九件+pkl+F2/F3 四契约件）。
- **T19【风险】copula 核心（R21/R23/D6-P2）**：`normal_scores`（u=(r−0.5)/n 端点自洽）；`shrink_corr`（常数列防护：相关置 0/对角 1/生成=观测常值；ε=1e-6→1e-4 升级披露→停机）；`lam_tier`；`copula_draw`（Cholesky→Φ→clip→经验分位反变换→值域裁剪）；`nn_ratio`（Schilling 1-NN 比、IQR 等权欧氏）；`rejection_resample`（行级 >3×LOO 中位重采≤10 次、耗尽保留+计数披露）。
- **T20 质量门与四件套（R25/R28）**：`chemical_validity` 四谓词（①无 NaN/Inf ②原始列>0/log 有限 ③227 非派生列∈风格值域 ④派生列与 R24 映射恒等复核）；`quality_gate`（NN∈[0.45,2.0]+化学 100%+KS≥80%；MUST_PASS_STYLES 任一未过抛 RuntimeError）；`four_eval`（MMD 置换 seed_of(33,0) 核矩阵二次型三次 matvec/置换、聚合 KS Fisher 配对半分裂零分布 seed_of(23,0)）；`corr_fidelity`+`baselines`（列独立/均值噪声）。
- **T21 迁移双口径（R24/R26/R27/补裁-01）**：`fit_derived_map`（语义成员无截距 OLS、R² 落盘、<0.98 披露线不停机）+`rebuild_derived` 统一重写；`transfer_one`（可行=4 化合物级 OAV≤源+感官级 stale_hops≤源；IQR 等权欧氏最近；空集阶梯追加→投影精修：距源最近样本为基底、4 列钉源 OAV 等值=X_norm 源值逐字、派生列重算、stale_hops 复检仍超→披露入 8/11 口径）；有效性基准（距 Tripel 质心对比+缩短比）。
- **T22 画像链与集成（R22/Z02）**：`make_q1_adapter` 函数级复用 q1_pipeline（layer0_cv/layer0_predict/_decide_dim/anchor_oav_series/stat_anchor_mle/fuse_chemical/stat_anchor_apply/to_grade，与 B1 主轨同源）；`profile`（等级中位+ŝ中位+等级[P2.5,P97.5]、banker 取整同 R11、1100 行）；t2n 敏感性（每档同种子重置采样器隔离阈值效应）；λ 附录扫描 {0.3,0.5,0.7,0.85,0.95} NN 中位入汇总；`produce_q3_outputs` 十三件。

## 二、偏离与裁定登记（全部预登记口径内或如实上报项）

1. **seed_of fallback**：B1 落位前以契约 §2 字面（42+1000e+s）作模块内 fallback；B1 落位后自动 import common.seed_of（两实现字面一致，无分歧）。
2. **common 无 2.csv/8.xlsx GBM API**：run() 经 common.ATT 路径常量直读（路径纪律不绕过；契约 §2 无对应装载函数）。
3. **代表数 46≠119 预期**：Z01 裁定 res=0.05→46 社区（正中规格 §4.2 参考 46 与邻域 [30,50]），一簇一代表→46；119 锚点与 46 社区锚点在规格内互斥（119 对应原方案 res≈0.5 的 ~123 社区口径，D6-P3 实测 res=0.5→123）。按裁定书优先级取 Z01，代表数/邻域 [100,140] 如实上报不作失败；Borda p 随之为 46（p+1−rank 通式不变）。**建议 D9 复核此规格内部张力。**
4. **τ 扫描 25/84 vs D6 25/83**（τ=0.5 一社区差，5 种子冒烟口径）；整数级锚点如实报。
5. **bootstrap 副本含 perm 提取**：R19"ENet/GBM"读作模型重拟合集合；perm 为副本 GBM 上的重要性提取器（否则稳定性表 50×3 与 F3 perm 列无数据源）；种子固定→确定性不受影响。
6. **R25 谓词③豁免 4 派生列**：OLS 统一重写可合理越出风格观测值域（非化学无效），④以映射恒等复核接管；否则 R24 重写与 R25 ③结构性冲突、门必假失败。
7. **t2n 敏感性"不敏感"结果**：相对约束 OAV^迁移≤OAV^源 同除阈值不变→达标数恒 4、迁移谱变化=0（同种子隔离）；三档仅缩放 OAV 数值。如实呈现。
8. **列独立基线=逐列独立重抽（bootstrap 保边际）至 n_gen 行**（"置换"仅 n 行不可比 NN 口径）；基线 rng=seed_of(31,风格序) 独立实例。
9. **origin 计数 227**：过滤 # 注释、4 汇总行（L0_汇总行）、4 内标（非 1.csv 特征列）；Yeast89/Hops75/Spices26/Malt25/Wild flora5/Others7=227 与落盘汇总一致。
10. **2.csv 列序对齐**：rename 后重排至 X_norm 列序（划分/展开/F2 索引一致性）。
11. **聚合 KS 零分布 200 次对半分裂**（规格未定次数，预注册取 200；smoke 50）。
12. **稳定表 bootstrap_top3_频率**＝该方法全数据 Top-3 成员入选频率均值；Top3清单 rank_k_频率＝Borda 成员三法入选频率均值（schema 单列口径的取法定义，D7 报告登记）。

## 三、测试结果

- `python -m unittest tests.test_q2_pipeline tests.test_q3_pipeline`：**42/42 OK**（合成数据 seam：S-1…S-7/S-8 全落位；红→绿循环见会话记录）。
- q1 适配器一致性：`make_q1_adapter` 对 250×231 真实样本预测等级 vs `问题1_内部_三列组.csv` —— **12500 格 0 不一致**（函数级复用闭环实证）。

## 四、--smoke 真数据证据（日志：`流水线\logs\q2_smoke_run.log`/`q3_smoke_run.log`）

- **q2（Leiden 5 种子、bootstrap B=20）**：复现证明 vs2csv 26565 格 max_dev=6.661e-16、vs6csv 2200 格 6.661e-16（≤规格 6.7e-16，与 D1 复核值同）；正边 1569（参考 1569）、负强对披露 91（参考 91）；社区数 **46**（规格参考 46/邻域 [30,50] 命中）；代表数 46（见偏离 3）；τ 扫描 25/84（D6 25/83）；Jaccard 两版 0.335→0.413（参考 0.172→0.238，46 候选口径下偏高如实报）；Top-1 频率 0.55/0.53/0.54（B=20 冒烟值）；GBM 全局对照 top-20 重叠 11、秩相关 0.362（参考≈0.434 量级）；九件+pkl+F2/F3 全落盘 schema 逐字过。
- **q3（生成 100 样本/风格、MMD 100 置换、迁移扩展 3 轮）**：**质量门 22/22 全过**（点名 Tripel/Kriek/Lambic/Pils/Lager 全过；NN 0.61–1.99 带内、KS≥99%、化学有效 100%、重采耗尽 0）；派生列 R² 0.942/0.962/0.639/0.510 四列全披露（补裁-01 口径，X_norm 空间拟合）；相关保真生成侧中位 **0.751** vs 列独立 0.003/均值噪声 0.002（参考 0.23–0.57 上方、区分力强）；迁移 11 款：直接命中 2+投影精修 9（预期 4+7，smoke n_gen=100 整数级如实报）、化合物级 **44/44**、感官级 10/11（beer 124 超 1 级、继承误差内；预期 8/11）、缩短比中位≈0.40（参考 38%）、有效基准 11/11 成立；λ 附录扫描 NN 中位 0.873→0.995 单调全带内；画像 1100 行；九件+两补充件+F5/S4 schema/行数逐字全过（11/44/1100/22/66/44/33/11×232/11）。

## 五、遗留

1. 全量跑（B=500 bootstrap、n_gen=1000、MMD 1000 置换）为 T34 集成票口径：预计 q2 ~2h（joblib 32 核）、q3 ~40min；检查点续跑机制已就绪（S-5 判据+Z02 内部件）。
2. T34 需做：bootstrap 中断续跑演练一次（杀进程重启验证 pkl 续接）、MUST_PASS 停机演练（本包 S-5 已有合成路径）。
3. 代表数 46 vs 预期 119 的规格内部张力（偏离 3）：**补裁-04 已裁定**（Z01 参数包优先、代表集 46 如实落盘、张力进复盘），D9 认可。
4. Jaccard/Top-1 频率/直接命中款数为 B/smoke 降配值，全量跑后以落盘为准复核整数级锚点。

## 六、D9 评审修复回执（2026-10-24 二轮）

- **#1（致命）F3_Jaccard 口径**：produce_outputs 改落 2 行（版本,配对="三法平均",jaccard=三配对算术平均，与 D 契约 exact-2/列名一致）；三配对明细新增 `问题2_汇总.json["jaccard_detail"]` 键（{去共线前/后:{ENet_GBM,ENet_perm,GBM_perm}}，"Jaccard两版" 键保留供 m7 消费）。测试同步：两行断言+detail 均值一致性断言。
- **#7（重要）R24 R² 对账**：`问题3_汇总.json["派生列R²披露"]` 结构化为 {R2:四值, 计算空间:"X_norm log10 空间/250 行全数据/无截距 OLS/居中 TSS", D5基准对账说明（D9 两空间复算均不可复现、以本键为论文唯一落盘出处）, 未达0.98线列}——唯一落盘出处成立。
- **#10（建议）bootstrap 重复全量 importance**：bootstrap500 增 full_imp 参数（run() 传入复用 imp_post），新增等价性测试。
- **#11（建议）消重**：q2 提取共享 fitter `_fit_importances`（importance/_fit_replicate 同源委托）；q3 提取 `_transfer_predicates`（四谓词命名工厂）与 `_fixed_sampler_factory`（t2n 定种子采样器，替代双层 lambda）。q1_pipeline 共享标定入口一项属 B1 模块 API，不在本包职权，留 B1/集成处置（理由登记）。
- **#14（建议）敏感口径达标列**：不改——`问题3_缺陷约束严格口径.csv` 列名为 Z02/契约 §4 硬口径逐字，加列必破对表；敏感口径已以 `问题3_汇总.json["敏感口径并列"]`（"44/44"）并列呈现，满足"并列呈现"最低限。
- **t2n 表述/R25③豁免措辞**：新增汇总披露键 `t2n敏感性口径`（相对约束不变性论证+浓度空间钉定说明）与 `R25谓词③豁免披露`（④映射恒等复核接管理由），供论文引用。
- 回归：C 包 43/43 绿；全库 209 项 OK（一次 m7 防御测试瞬时失败经三次复跑+全库复跑均过，判定为 D 包并行修复期的瞬态读态）；--smoke 双链重跑通过（日志 q2/q3_smoke_run.log）。

## 七、M8 评审 F-1 回修（2026-10-24 三轮）

- 根因两层：①组内常数列（LOD 全组恒 −1.818/插补恒值）spearmanr 成对 NaN 传播；②更隐蔽——pandas std 的 E[x²]−E[x]² 消零尘埃使精确恒值列（nunique=1，如 Wheat 组 CS2）返回 std≈4.6e-16≠0，穿透 std>0 过滤（首轮修复即败于此）。
- 修复：corr_fidelity 常数判别改 **nunique 精确计数**（任一侧 ≤1 即剔除，真实/生成同列集），残余非有限对按裁定"成对计算"字面逐对剔除防御；不消费任何 rng（确定性红线满足）。
- 汇总新增键 `corr_fidelity_coverage: {"覆盖风格数": 22, "总风格数": 22}`（键名逐字）。
- 确定性核验：跑前 md5 清单（logs/q3_md5_before.json，13 件）→ 全量重跑 → 11/13 逐字节一致，仅 问题3_相关结构保真对照.csv 与 问题3_汇总.json（新增键）两件获准差异；门覆盖 21/22、直接命中 5/11 与原盘复现一致。
- M8 条件③：Blond 0.947885/Hoppy 0.952723/Saison 0.934104/Strong ale 0.951270/Tripel 0.941490 五原值逐位不变；新增 22/22 全有值，生成vs真实值域 [0.8466, 0.9527] 中位 0.9308，列独立/均值噪声基线中位 −0.0026/0.0025（区分力保持）。
- 回归：新增 TestM8CorrFidelityNaNSafety 3 用例（常数列合成组不 NaN、无常数列口径不变、覆盖键逐字），C 包 25/25 绿。
