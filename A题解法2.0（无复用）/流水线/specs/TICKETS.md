# D4 · 任务票据（TICKETS.md）——D7 tracer-bullet 纵向切片拆解

> 状态：ready-for-agent（D0 派工输入）。上位：MOD-00…09 十份模块规格、《规格执行裁定书》（R01–R31+Z01/02/03+D6-P1/P2/P3+§六 种子表+§八 补裁-01/02）、《接口契约.md》、D3_报告.md。冲突时 MOD/裁定书原文为准。
> 拆解原则（每票硬约束）：
> 1. **tracer-bullet 纵向切片**：一票一刀贯穿"失败测试（红）→最小实现（绿）→落盘产物→schema 断言"，完成后单票可端到端演示（fixture 或真实数据二选一即可跑通并验证）；
> 2. **大小适配一个新鲜上下文窗口**（实现+测试合计约 150–480 行）；
> 3. **代码依赖 vs 数据依赖二分**：凡只需"产物 schema 承诺"的边（B2/C/D 对 B1 的内部件、D 对 B/C 的 results/figures_data），一律 fixture 并行开发、不阻塞；凡 import 边（common、q1_pipeline 算法库）为代码依赖，必须先有代码；
> 4. **风险前置**：XML 缓存注入、Leiden 防退化、bootstrap 检查点、copula 常数列防护四项排为各包首批 spike/风险票（预重构："先让改动变容易"）。
> 环境核验（D4 时点）：D5 补档三件（origin映射_S1到1csv.csv、派生列成员清单.csv、S3基线_GradientBoost.csv）**已在** `data_derived\中间档\` 在位；`code\src\`、`code\tests\` 为空骨架。各包开工首日仍按 MOD-00 §七.6 复验存在性，缺失即停机上报 D0。

---

## 一、票据总表（35 票）

> 列：T-ID｜包｜模块｜切片内容（tracer-bullet）｜Blocked by｜验收（MOD §六 seam + 产物 schema 断言）｜预估行数（实现+测试）。
> 包代号：B1=common+q1_pipeline+q1_deepen；B2=q1_delivery+q1_card_delivery；C=q2_pipeline+q3_pipeline；D=figures 四模块+m7_summary+p_first_round+run.sh+requirements；INT=跨包集成票（D0 直派）。
> 依赖票栏："（代码）"=必须先有对方代码；"（数据）"=仅需 MOD 固定 schema，可合成 fixture 并行；无标注=同包内既需代码也需其产物。

### B1 包（9 票）

| T-ID | 模块 | 切片内容 | Blocked by | 验收 | 行数 |
|---|---|---|---|---|---|
| T01 | common.py | **公共基座装载 tracer**：路径常量（ATT/PIPE/DERIVED/RESULTS/FIGDATA/ZEN）+`seed_of`+`load_raw`+`load_dict`+`load_thresholds`（含 8.xlsx 回退直读重建唯一例外）+`load_lit_thresholds`；`code\tests\test_common.py` 建库（红→绿） | 无（可立即开工） | MOD-01 S-1（seed_of(1,0)=1042 等）+S-3（234 行/五类计数/43 条/52 维真实档断言）+§七 缺档停机路径；CSV 读 utf-8 | 220 |
| T02 | common.py | **特征空间与 OAV tracer**：`feature_space`（R01 先插补后变换、ε=0.5×min 正值）+`oav_series`（官方档1→文献档2 优先序、μg/L 换算、逐值标注串）+`style_groups`+`sensory_dims`+`protocol_card_dims`（52=50+2 闭合） | T01（代码） | MOD-01 S-2（合成 5 行三量纲类逐值断言、无 NaN、250×231）+S-4（档序/单位/标注）+S-5（50 维、22 键、"Pils/Lager" 原值） | 320 |
| T03 | q1_pipeline.py | **统计锚 tracer**（纯 numpy，无 IO）：`z_atom_estimate`（24 bin 等宽、平局取小 z 侧）+`stat_anchor_mle`（混合密度+雅可比、μ=−σ·z_atom 约束、多起点、R06 退化闭式）+`stat_anchor_apply` | 无（可与 T01 并行） | MOD-02 S-1（双峰/平局/单调逐值）+S-2（约束可恢复、退化触发、bounds 不越）；全合成数据 | 220 |
| T04 | q1_pipeline.py | **层 0 重建 tracer**：`layer0_cv`（三候选共享 RepeatedKFold(10×5, seed_of(1))，PLS 族内六候选择优）+`layer0_predict`+`baseline_vs_s3`（S3 补档对表）+`path_ablation_7csv`（R03 两段 PLS(10)）+`run()` 骨架可跑 + `figures_data\S1_层0逐维性能对S3.csv` 落盘 | T02（代码：feature_space） | MOD-02 S-7（183 列闭合、端到端 R² 有界）+S1 契约件 50 行列名逐字（维度,ENet_R2,PLS_R2,Ridge_R2,S3_GB_R2,主模型）+seed_of(1) 可重放；真实数据冒烟标 `@pytest.mark.slow` | 320 |
| T05 | q1_pipeline.py | **化学锚分级 tracer**：`DIRECT_ANCHOR` 12 维固定映射+`BLEND_MAP` 30 族列+`anchor_rho`（Spearman）+`anchoring_tiers`（一级≥0.30/二级 0.10–0.29/断链/类OAV/统计锚 决策表）+`solve_zeta`（cheap-first \|β₁\|≥0.384 预检→OLS 反解→校验链→`{"ok":False}` 回退）+F4 导出函数 | T02（代码：oav_series/X_conc）、T03（代码：统计锚兜底路径标注） | MOD-02 S-3（预检拦截/精确反解/域校验回退）+S-5（真实数据 50 行闭合 12+30+8、映射固定无 argmax）+F4 契约件 schema（维度,锚型,锚定对象,ρ,置信标注；R15 四值域+类OAV 口径落位） | 380 |
| T06 | q1_pipeline.py | **融合与附录维 tracer**：`fuse_chemical`（分段线性结点+外推+clip[0,6]）+`to_grade`（banker's round）+`appendix_dims`（A/F_acetaldehyde 纯化学公式+两档非抽样区间） | T03、T05（代码：ζ 与统计锚输入） | MOD-02 S-4（结点线性、外推斜率、0.5/1.5/2.5 边界取整）+附录 _note 固定串 | 180 |
| T07 | q1_pipeline.py | **bootstrap+验证族+run 集成 tracer**：`bootstrap_intervals`（B=1000、单 rng seed_of(11,0) 贯穿、副本内全链条重算、回退计数披露、每 200 副本一报）+`validation_family`（V1/V1b(seed_of(12,0))/V2/V2b/V2c/V3/V5/V6）+`run()` 完整化 + 落盘 `问题1_内部_三列组.csv`(250×211)+`问题1_验证族.json`+F4/S2 契约件 + §七 停机条款接线（V3<0.75、ENet R² 邻域、翻转率、区间中位宽、12500 总和） | T04、T05、T06（代码：全链条） | MOD-02 S-6（B=20 冒烟：ci_lo≤ci_hi、值域 0–6、回退有产出、单 rng 可重放）+S-8（211/50 行、列名逐字、dtype）+验证族 JSON 键名逐字（P06/P11/m7 依赖）+进度打印纪律 | 480 |
| T08 | q1_deepen.py | **深化 D1/D3/D6 tracer**：`d1_oav_ref_sensitivity`（ref 10 vs 100、ŝ 排序不变性 Spearman=1.000 硬断言）+`d3_dual_track`（R13-2 直通轨 vs 重建轨）+`d6_grade_distribution`（锚型×等级七计数、总和=12500 硬断言）；import q1_pipeline 现算，禁复制实现 | T07（代码：q1_pipeline 函数 import+内部件/验证族数据） | MOD-04 S-1（差异率按维计分母 250、汇总行 `__均值__`）+S-3（两轨 ρ+锚型标注）+S-5（12500 失败路径）+D1/D3/D6 三件 schema 列名逐字 | 260 |
| T09 | q1_deepen.py | **深化 D2/D4/D5 tracer**：`d2_v3_scatter`（桥接对齐 43 维上三角 903 对、与 V3 同源对账）+`d4_broken_link_evidence`（断链维超阈占比 vs 43 化合物背景+中位）+`d5_surface_validity`（5 风格×8 关键维中位矩阵，"Pils/Lager" 拼写红线） | T07（同上） | MOD-04 S-2（上三角展开+gap 列）+S-4（超阈占比）+S-5（名单拼写）+S-6（六件 schema 收口：D2 903 行、D5 40 行、D4 断链数+44 行）+§七 43 维≠停机 | 260 |

### B2 包（4 票）

| T-ID | 模块 | 切片内容 | Blocked by | 验收 | 行数 |
|---|---|---|---|---|---|
| T10 | q1_card_delivery.py | **【风险 spike·B2 首票】XML 缓存注入可行性**：在 2 sheet 现场构造迷你簿上证明 `inject_xml_cache`+`verify_cache_post` 闭环——公式文本保留、`data_only=True` 读回=期望值、公式重算库代验恒等；交付可复用注入助手（zip 内 sheetN.xml `<v>` 节点改写或其他手段，验收只认判据） | 无（可立即开工，纯 openpyxl fixture） | MOD-03 S-3 两条核心判据（机读可读+重算恒等代验）先行立红；注入失败即本包路线升级上报 D0 | 160 |
| T11 | q1_delivery.py | **机读/区间双层交付 tracer**：`deliver_machine`（250×51 int64）+`deliver_interval`（250×161），以 5 行合成内部件（按 MOD-02 §四 211 列 schema 构造 fixture）驱动；utf-8-sig、index=False；输入 schema 不符停机 | T01（代码：common 路径）；内部件 schema（数据承诺，fixture 并行，不阻塞于 B1 执行） | MOD-03 S-1（列名逐字、区间序 ci_lo≤ci_hi、等级∈[0,6]、_note=R15 固定串）+§七 输入 211 列/250 行校验停机路径 | 200 |
| T12 | q1_card_delivery.py | **写卡黄金用例 tracer**：`CARD_MAP`/`SCALE_COLS`/`MARKER`+`write_card`（强度行 1–6 勾位 x、0 分整行留空、显示格静态整数；子项行 R14 出现标记+父维投影；附录维行 45 批注）+`self_check_pre` 写前自检 | T01（代码）；T10（注入助手与保存读回验证） | MOD-03 S-2（等级 0/3/6 三行勾位矩阵逐格断言、子项标记与显示格投影）+S-4（错一级勾位/漏批注→抛错停机） | 260 |
| T13 | q1_card_delivery.py | **卡片簿全流程 tracer**：`build_summary`（50 列跨表公式镜像+comments=$S$93+barnyard=$AG$90 唯一修正，其余 51 格与模板逐一核对）+`run()`（复制模板骨架→250 卡逐写→summary→自检→保存→缓存注入→保存后复核，每 50 卡一报） | T10、T12（代码） | MOD-03 S-3（3 卡迷你簿 roundtrip：公式文本镜像+注入后 data_only 读回=卡片显示值）+§四 卡片版 schema（251 sheet、约 3 MB、版式保留）+§七 三层任一失败即停 | 380 |

### C 包（9 票）

| T-ID | 模块 | 切片内容 | Blocked by | 验收 | 行数 |
|---|---|---|---|---|---|
| T14 | q2_pipeline.py | **复现证明 tracer**：`replication_proof`（1.csv 原始值重算 Spearman vs 2.csv 26565 格、vs 6.csv 2200 格，命名映射终版对齐）→`问题2_复现证明_原始值口径.json`；`run()` 骨架 | T01（代码：load_raw/路径） | MOD-05 S-1（合成自相关矩阵偏差=0+真实档 26565/2200 格数硬不变量+偏差≤1e-15）+JSON 键逐字（vs2csv/vs6csv/口径） | 160 |
| T15 | q2_pipeline.py | **【风险】Leiden 共识建图 tracer（Z01）**：`build_graph`（τ=0.4 正边原始 ρ 权重+节点三分标识+负强对 ρ≤−0.4 披露不入图）+`leiden_consensus`（100 次种子 1001–1100 字面直传注释声明、CPM res=0.05 n_iterations=-1、共识≥0.5 二值边、终划分 seed=1001、**防退化断言**社区数∈[10,100] 且 singleton<50% 违反停机）+`cluster_representatives`（加权度>总度>字典序平局链） | T01（代码：量纲字典/路径） | MOD-05 S-2（玩具图两 clique：社区数=2、共识边、种子可重放、全孤立图触发停机）+S-3（平局三连胜出序）+负强对披露 schema（node_a,node_b,rho）+真实 2.csv 社区数邻域 [30,50] slow 对账 | 320 |
| T16 | q2_pipeline.py | **三法重要性与 Borda tracer**：`importance`（ENet 沿用 §3.2 配置+GBM seed_of(21,0)+permutation seed_of(21,1)、SHAP 砍除如实披露）+`borda_top3`（p=119、分=120−rank、平票→ENet 排名→字典序、去共线前后两版）+`expand_to_cluster`（簇内 \|ρ\| 最高机制成员） | T15（代码：划分/代表列）、T02（代码：X_norm） | MOD-05 S-4（平票裁决、两版隔离）+S-6 部分（回簇合成已知胜出） | 320 |
| T17 | q2_pipeline.py | **【风险】bootstrap500 检查点续跑 tracer**：`bootstrap500`（单 rng seed_of(22,0) ENet/GBM 共用、500 次、每 100 次落 `问题2_bootstrap检查点.pkl`、重启恢复 rng 状态无重复副本）+`stability_and_jaccard`（三配对 Top-3 Jaccard 平均、两版、Top-1 保持频率） | T16（代码：importance） | MOD-05 S-5（降配 B=10：写读续跑、杀进程重启演练、单 rng）+Z02 内部件不入九件对表+进度每 200 一报 | 260 |
| T18 | q2_pipeline.py | **论证层与 Q2 集成 tracer**：`argumentation_layer`（origin 以落档 origin映射_S1到1csv.csv 计数、OAV 三档标注、6.csv 同数据参照、官方 GBM 仅全局对照）+`tau_sensitivity`（τ∈{0.3,0.5} 同参数包）+`export_figures_data`（F2_网络节点/F2_网络边/F3_Jaccard/F3_稳定性频率）+`run()` 完整化+九件+pkl 全落盘 | T14、T15、T16、T17（代码） | MOD-05 S-6（origin 落盘计数）+S-7（九件+pkl+F2/F3 列名逐字、50/2/150/44×50 行数）+τ 扫描计数整数级如实报+每 20 次 Leiden 一报 | 380 |
| T19 | q3_pipeline.py | **【风险】copula 生成核心 tracer（D6-P2）**：`normal_scores`（u=(r−0.5)/n 端点自洽）+`shrink_corr`（λ 分档、ε=1e-6→1e-4 升级披露→停机、**组内常数列防护** std=0 相关置 0/生成=常值）+`lam_tier`+`copula_generate`（rng=seed_of(31,风格排序序号)、经验分位反变换、值域裁剪）+`nn_ratio`（Schilling 1-NN 比）+`rejection_resample`（≤10 次耗尽标记） | T02（代码：X_norm/style_groups） | MOD-06 S-1（λ 分档/ε 升级/2 常数列不崩生成=常值）+S-2（n=10,p=5 端到端：值域内、KS 高 p、秩相关≈输入）+S-3（比≈1、远分布>3 触发、耗尽标记）+真实 Faro 冒烟 slow | 380 |
| T20 | q3_pipeline.py | **质量门与四件套 tracer**：`quality_gate`（NN 中位∈[0.45,2.0]+化学有效 100% 四谓词+KS 占比≥80%；MUST_PASS_STYLES 任一未过停机）+`four_eval`（MMD 置换 seed_of(33,0)、聚合 KS 对半零分布 seed_of(23,0)）+`corr_fidelity`（231×231 元素级 vs 两基线）+`baselines` → 质量门覆盖.json/四件套评估/相关保真对照/基线对照四件落盘 | T19（代码） | MOD-06 S-5（三判据各自 FAIL 合成用例+MUST_PASS 停机路径）+S-7（生成侧显著高于基线、基线≈0）+四件 schema（22 风格键/22 行/22×3/22×2）+区分力边界披露入件 | 320 |
| T21 | q3_pipeline.py | **迁移双口径 tracer（R26/R27）**：`rebuild_derived`（R24 语义前缀成员无截距 OLS；**补裁-01：R²≥0.98 降为报告+披露线**，四列全落盘、未达标归因 LOD 删失）+`transfer`（rng=seed_of(32,款序)、4 化合物级 OAV 约束+感官级 stale_hops 经 q1_pipeline 预测等级≤源、空集阶梯→投影精修钉源 OAV 等值+派生重算+复检）+`t2n_sensitivity`（0.035/0.05/0.1）→迁移结果/缺陷约束严格口径/迁移谱/t2n 敏感性/感官级补充件五件 | T19（代码：生成）、T07（代码：q1_pipeline 标定/融合函数 import+数据：内部件源等级——**唯一跨包硬边**，fixture 态可先行、真件在 T33 后） | MOD-06 S-4（合成线性 R²=1 精确重建、非线性触发披露线）+S-6（可行集非空/空两例：直接命中距源最近、空集走阶梯钉定 OAV 等值、stale_hops 复检路径）+五件 schema（11/44/11×231/11×3/11 行、列名逐字） | 420 |
| T22 | q3_pipeline.py | **画像链与 Q3 集成 tracer**：`profile`（R22：每风格每维 1000 样本经 Q1 管线等级中位+ŝ中位+[P2.5,P97.5]，取整同 R11，1100 行）+`run()` 完整化（22 风格逐风格打印名+λ+门结果）+`问题3_汇总.json`（门 22/22、44/44、8/11、区分力披露、内禀限制披露） | T20、T21（代码；经 T21 传递 T07 依赖） | MOD-06 S-8（九件+两补充件 13 件 schema/行数逐字：11/44/1100/22…）+汇总 JSON 键+画像链继承 Q1 不确定性口径 | 260 |

### D 包（10 票）

| T-ID | 模块 | 切片内容 | Blocked by | 验收 | 行数 |
|---|---|---|---|---|---|
| T23 | figures_render.py | **渲染基座 tracer**：figures_common 私有助手（OKABE_ITO 八色逐字、FIG_DIR、save_fig 双出 pdf+png、DPI=300、Microsoft YaHei、Agg 后端）+fig17 逐维区间信息量首图走通（合成 S2 契约件 fixture 驱动：中位宽条形+预注册线 2.0 虚线+置信标注着色） | T01（代码：PIPE 路径）；figures_data schema（数据承诺，fixture 并行） | MOD-07 S-2 首例（pdf/png 存在、dpi=300、matplotlib 无中文缺字告警捕获） | 200 |
| T24 | figures_render.py | **render 主组 tracer**：fig1 量纲全景+检出限指纹（实测 −1.817819 注记口径）+fig4 层0 对 S3（y=x、反超高亮）+fig6 共表达网络（社区着色/代表放大/三类形状/τ=0.4 注记）+fig7 Top-3 稳定性（两版 Jaccard+保持频率+预期注记） | T23（代码：基座） | MOD-07 S-2 各图"必含要素"逐项+fixture 契约件（F1a/F1b/S1/F2×2/F3×2）驱动 | 360 |
| T25 | figures_render.py | **render 补充组 tracer**：fig10 质量门面板（0.45/2.0 与 0.8 带线+四件套）+fig11 真实 vs 生成风格谱双联热图+fig12 迁移缺陷 OAV 成对 log 图（对角线不恶化边界+投影精修标记） | T23（代码） | MOD-07 S-2（S4/F5/F11/F12 fixture 驱动、要素齐全） | 260 |
| T26 | figures_deepen.py | **deepen 图组 tracer**：fig13 V3 散点（903 对+拟合线+V3 注记）+fig14 断链证据（箱线+中位线）+fig15 等级分布分锚堆叠+D1 敏感性双子图+fig16 表面效度热图 | T23（代码） | MOD-07 S-3（读 D1/D2/D4/D5/D6 合成件→图非空 artist 逐张数据绑定断言） | 300 |
| T27 | figures_flow.py | **示意图组 tracer**：fig0 技术路线泳道图+fig3 三锚定标定路线+fig8 copula 公式链与迁移阶梯（无数据源，patches 手绘或 graphviz 风格库，沙箱已装包范围内） | T23（代码） | MOD-07 S-2（三图要素齐全判据：泳道/三路汇入/公式链+阶梯） | 220 |
| T28 | figures_export.py | **契约导出与对表 tracer**：`export_dimension_panorama`/`export_calibration_check`（F1a/F1b 真源=中间档两件）+`export_network/stability/q3_gate/style_contrast/transfer_oav`（F2/F3/F5/S4/F11/F12，fixture 态先行）+`verify_contract`（17 契约件在位+行数列名对表，缺失/越界停机） | T01（代码）；Q2/Q3 results schema（数据承诺，fixture 并行） | MOD-07 S-1（缺件/错列名合成夹具→停机；全件在位→PASS）+F11（风格,维度,真实中位等级,生成等级中位）/F12（源啤酒,化合物,OAV_源,OAV_迁移,达标=44 行）schema 逐字+utf-8-sig | 320 |
| T29 | m7_summary.py | **数字底表 tracer**：`collect`+`to_markdown`，合成 results 夹具（按 MOD-02/05/06 §四 schema 构造）→`m7_关键数字底表.json`+`.md`（三问分组键；每数字附出处=文件名+字段名） | T01（代码）；results schema（数据承诺，fixture 并行） | MOD-07 S-4（JSON 键齐全、每数字带出处、MD 表列名=JSON 键——P11 上游契约） | 200 |
| T30 | p_first_round.py | **P06/P04 校验 tracer**：`check_p06`（机读 250×51/区间 250×161 schema、区间序、标注值域）+`check_p04`（代码扫描 drop/dropna/异常值模式+检出限/插补政策在场锚点+产物断言 250 行/无 NaN/三 palate 列不泄漏）；白名单注释锚点约定在 docstring 声明 | T01（代码）；Q1 产物 schema（数据承诺，fixture 并行） | MOD-08 S-2 部分（等级 7/区间倒序/漏标注→FAIL）+S-3（伪源文件含 `df.drop(...)`→FAIL、合规插补→PASS） | 320 |
| T31 | p_first_round.py | **P06b/P11 与退出码 tracer**：`check_p06b`（251 sheet 名序/S3=n/Date-Name 空/52 显示格/勾位规则/0 分全空/子项标记=CSV/summary 公式镜像含 barnyard=$AG$90+缓存值=data_only 读回/附录批注）+`check_p11`（m7 出处对账+论文不在位 PASS-带注+措辞禁词扫描）+`run()` 聚合（P04→P06→P06b→P11）+报告 JSON 四键+summary+退出码 0/1/2 | T29（数据：m7 JSON schema）、T30（代码） | MOD-08 S-1（迷你好件全 PASS 退出 0）+S-2 收口（勾错一格/0 分勾 0 格/子项标错/缓存错/缺 sheet/禁词/数字不匹配逐项 FAIL 退出 1）+S-4（报告 JSON schema） | 380 |
| T32 | run.sh+requirements.txt | **编排底座 tracer**：run.sh（set -euo pipefail、四阶段序、全角括号整体双引号、步骤名+耗时打印、Q2 检查点续跑头注释+失败分支提示、可选 --stage/--skip-stage1）+requirements.txt 契约 §6 逐字锁定+`test_run_sh.py` | 无（可立即开工；真实全跑在 T35） | MOD-09 S-1（bash -n+分段 dry 序核对）+S-2（requirements↔实装版本一致性）+S-3（pytest --collect-only 全库收集过） | 160 |

### INT 集成票（3 票，D0 直派）

| T-ID | 包 | 切片内容 | Blocked by | 验收 | 行数 |
|---|---|---|---|---|---|
| T33 | INT（B1+B2） | **Q1 全链真数据集成+B 包 D9 入口**：真实附件跑 T07→T11→T13→T08/T09 全链（三层交付+卡片 251 sheet+验证族+F4/S1/S2+D1–D6 真件落盘）+锚点自检（V3≥0.75、ENet CV R²∈[0.10,0.25]、区间中位宽≤2.5、12500 总和、进度打印核查）+`q1_*_D7报告.md` → 触发 D9 规格保真评审（B 轴） | T07、T08、T09、T11、T12、T13 | 开工 §四 邻域锚点全对账+硬不变量（schema/12500/251 sheet）+停机零误触；D9 问题清单回修闭环后放行 | 150 |
| T34 | INT（C） | **Q2/Q3 真数据集成+C 包 D9 入口**：q2.run() 真跑（bootstrap 500+**中断续跑演练一次**：杀进程重启验证 pkl 续接）+q3.run() 真跑（22 风格门、MUST_PASS 停机演练、迁移 44/44+感官级 8/11 披露、22 风格逐风格打印）+邻域对账（社区数 30–50、代表 100–140、门 22/22）+`q2/q3_D7报告.md` → D9 评审（C 轴） | T18、T22、T33（数据：q3 需 B1 真实内部件与 q1_pipeline import——代码边在 T21 已建） | MOD-05/06 §七 邻域+整数级锚点如实上报不作失败；九件+13 件对表全过；D9 闭环放行 | 150 |
| T35 | INT（D+全量） | **run.sh 首次全量跑+G4 校验门+D 包 D9 入口**：阶段1 s1–s5 幂等重跑→三问→figures（export 17 件真件对表→render/flow/deepen 15 图×2 真跑→m7 真跑）→p_first_round 真跑；**全 PASS=G4 门**，任一 FAIL 断流不进论文；落 `G4_阶段报告.md` | T23–T32（D 包全部）、T33、T34（数据：results/figures_data 真件执行序） | 17 契约件在位对表+15 图齐全（30 文件、300dpi）+m7 两件+p_first_round 退出码 0（P04/P06/P06b/P11 全 PASS）+Q2 续跑提示在脚本头在位；G4 报告落档 | 180 |

---

## 二、依赖图与阻塞边

### 2.1 代码依赖（必须先有代码，不可 fixture 绕过）

| 边 | 性质 | 说明 |
|---|---|---|
| T01 →（除 T03/T10/T32 外全部票） | import common | common 是唯一公共依赖（MOD-00 §一）：路径常量/装载 API/seed_of。T03（纯 numpy 统计锚）、T10（纯 openpyxl spike）、T32（bash 编排）三票例外，立即可开工 |
| T02 → T04/T05/T16/T19 | import common.feature_space/oav_series | 特征空间与 OAV 档序是四条算法链的输入 |
| T03+T05 → T06 → T07 | q1_pipeline 内部 | 统计锚/化学锚→融合取整→bootstrap 全链条重算 |
| T07 → T08/T09；T07 → T21/T22 | q1_pipeline 即算法库 | q1_deepen 与 q3_pipeline（感官级约束/画像链）import 其标定/融合函数，函数签名即内部契约（MOD-00 §一）；**T07→T21 是唯一跨包代码硬边（B1→C）** |
| T15 → T16 → T17 → T18 | q2 链 | 划分/代表列→重要性/Borda→bootstrap→论证层集成 |
| T19 → T20 → T21 → T22 | q3 链 | copula 生成→质量门→迁移→画像集成 |
| T10 → T13；T12 → T13 | B2 内部 | 注入助手+写卡→卡片簿全流程 |
| T23 → T24/T25/T26/T27 | 渲染基座 | save_fig/色板/字体共享助手 |
| T29+T30 → T31 | 校验器内部 | m7 JSON schema+P06/P04→P06b/P11 聚合 |

### 2.2 数据依赖（仅 MOD 固定 schema 承诺，合成 fixture 并行，不阻塞）

| schema 承诺 | 消费票 | fixture 态说明 |
|---|---|---|
| MOD-02 §四 `问题1_内部_三列组.csv`（250×211）+验证族 JSON 键 | T11/T12/T13（B2）、T08/T09、T21/T22（C）、T29/T30/T31（D） | B2/C/D 按 schema 造合成内部件先行；真件由 T33 产出 |
| MOD-05 §四 Q2 九件+pkl schema | T28/T29/T30（D） | figures_export/m7/校验器夹具 |
| MOD-06 §四 Q3 13 件 schema | T28/T29/T30/T31（D） | 同上 |
| MOD-00 §五 figures_data 17 契约件 schema | T23–T28（D 渲染/导出） | 渲染四模块只读 figures_data（合成契约件驱动） |
| MOD-03 §四 卡片版 xlsx schema（251 sheet/勾位/公式镜像） | T31（P06b 夹具） | 迷你簿现场构造 |
| MOD-07 §四 m7 底表 schema | T31（P11 对账） | T29 产出即承诺 |

### 2.3 执行序数据依赖（真件，不可 fixture）

```
T33（Q1 全链真跑：内部件+验证族+三层交付+卡片+D1–D6/F4/S1/S2 真件）
  └→ T34（Q2/Q3 真跑：九件+13 件+F2/F3 真件；q3 消费 T33 的真实内部件）
       └→ T35（figures_export 17 件对表→15 图真渲染→m7→p_first_round 全 PASS=G4）
```
- results → figures → p_first_round 的执行序由 run.sh 编排（T32 定义、T35 首跑兑现）；figures_data 单一写者原则（MOD-00 §五）保证真件汇聚无双产冲突。
- **Q2 检查点续跑链**：T17 机制（pkl 落盘/恢复）→ T32 脚本头注释+失败分支提示 → T34 中断续跑演练。

### 2.4 frontier 初值（可立即开工）

T01（B1）、T10（B2 spike）、T32（D 编排底座）。T01 完成即放出：T02（B1）、T11/T12（B2）、T14/T15（C）、T23/T28/T29/T30（D）——四包全速并行。T03 随时可插空（无阻塞）。

---

## 三、每包内部 TDD 序（红→绿→重构）

测试库 `code\tests\`（与实现同库，MOD-09 §四；命名 test_<模块名>.py，11 份覆盖 13 模块：figures 四模块共享 test_figures.py，run.sh/requirements 共享 test_run_sh.py）。快测不读真实附件默认跑；真实数据冒烟/锚点对账一律 `@pytest.mark.slow` 单独 `pytest -m slow`，run.sh 不依赖测试。每票内部次序固定：**先落该票 seam 的失败测试（红）→最小实现转绿→重构（命名/缓存/向量化），重构不得改变 seam 断言**。

- **B1**：test_common.py（T01：S-1/S-3 红→绿；T02：S-2/S-4/S-5 红→绿→缓存私有化重构）→ test_q1_pipeline.py（T03 纯函数先行快速绿→T04 层0+S1→T05 化学锚→T06 融合→T07 bootstrap/验证族/schema 收口；T04/T05 真数据项标 slow）→ test_q1_deepen.py（T08→T09）。推荐执行序=票号序。
- **B2**：T10 spike 以 S-3 两条判据先立红（注入闭环不通即上报）→ test_q1_delivery.py（T11：S-1 红→绿）→ test_q1_card_delivery.py（T12：S-2/S-4 单卡黄金→T13：S-3 迷你簿 roundtrip 收口）。
- **C**：风险票前置——T15（S-2 玩具图先红，Z01 参数包定型后再碰真实 2.csv）与 T19（S-1 常数列防护先红）优先于 T16/T20；test_q2_pipeline.py 按 T14→T15→T16→T17→T18，test_q3_pipeline.py 按 T19→T20→T21→T22。
- **D**：T23 基座（fig17 一图先红先绿）→ T24/T25/T26/T27 并行展开；T28 对表器（S-1 缺件停机先红）；T29/T30 可与渲染组并行；T31 收口校验器（S-2 坏件注入矩阵先红）；T32 编排底座随写随 bash -n。

---

## 四、集成与验收票（要点重述）

- **D9 评审入口**：T33（B 轴）、T34（C 轴）、T35（D 轴）各票尾部即入口——各包 D7 报告（`流水线\logs\<模块>_D7报告.md`：实现要点/规格偏离/测试结果/遗留）落档后触发 D9 规格保真评审，问题清单回修闭环才放行下游。
- **run.sh 首次全量跑**：T35（阶段1 幂等 s1–s5→三问→图表→校验门；`set -euo pipefail` 任一步非零即断流）。
- **G4 门**：p_first_round 全 PASS（P04/P06/P06b/P11，退出码 0）= G4；任一 FAIL 不进论文阶段。硬不变量（schema 行列数、12500、26565/2200、903、251 sheet、15 图）为断言；整数级锚点（等级七计数、NN 比小数、Jaccard 小数、τ 扫描计数、Top-1 频率）不作失败判定、如实上报（补裁-02）。

## 五、风险票（前置理由与缓解）

| 票 | 风险 | 缓解 |
|---|---|---|
| **T10（B2 首票·最大风险）** | openpyxl 不写公式缓存→251 sheet 卡片版机读不可读、Excel 重算不等；XML 注入手段在 zip/共享串场景失效 | spike 先行：2 sheet 迷你簿上以 S-3 两条判据（data_only 读回=期望+重算恒等代验）立红；手段自由（直改 sheetN.xml `<v>`/其他库），失败即升级上报 D0，不拖到 T13 才暴露 |
| T15（C） | Leiden 共识退化（D6-P3 实测 res=1.0 全 singleton）或参数包漂移 | Z01 参数包逐字+防退化断言（社区数∈[10,100]、singleton<50% 停机）先红；玩具图定型后真实 2.csv 邻域 [30,50] 对账 |
| T17（C） | 500 次 bootstrap 中断后 rng 状态/副本重复，续跑破坏可复现性 | 降配 B=10 写-杀-续演练入 seam；pkl 结构自由但验收只认续跑判据（Z02） |
| T19（C） | 组内常数列（实测 Faro 13 列/Kriek 2 列）致相关矩阵奇异、Cholesky 崩 | D6-P2 常数列防护为 S-1 首个红测试；ε 升级路径 1e-6→1e-4 披露→停机 |
| T21（C·次级关注） | 跨包依赖 q1_pipeline 函数+内部件；空集阶梯/投影精修链路长 | 唯一跨包代码硬边已在 T07→T21 显式声明；fixture 态先行、真件 T33 后；可行集非空/空两例合成用例锁行为 |

## 六、全局纪律（每票硬约束，摘 MOD-00 §七/开工 §五）

1. 种子：一律 `np.random.default_rng(seed_of(e,s))`，seed_of=42+1000e+s（裁定书 §六 种子表逐字；Leiden 1001–1100 字面特例）；禁 `hash()` 派生。
2. 编码：CSV 写 `utf-8-sig`、`index=False`；文本读显式 `utf-8`。
3. 进度打印：bootstrap 每 200 次一报；Leiden 每 20 次一报；250 卡每 50 卡一报；22 风格逐风格打印名+λ+门结果。
4. 停机上报：触发即抛异常非零退出并写明条款号，不得改数凑锚；回退类（断链/ζ 失效/副本内回退）计数披露不停机。
5. 读写仅限沙箱内；补档三件首日复验存在性；测试与实现同库 `code\tests\`，slow 标记单独跑。
