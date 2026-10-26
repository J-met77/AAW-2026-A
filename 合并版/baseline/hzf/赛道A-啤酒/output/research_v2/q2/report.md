# Q2 v2：风格混杂、共线替代集合与化学反例

**探索性再分析，不是新外部验证、机制识别或因果结论。** 同一250啤酒、217明确分子候选、50个原作者处理后的品评响应；原始0–6仍不可恢复。未使用官方GBM/SHAP或Q1预测作解释标签。

## 1. 冻结方法与可复现边界
- 冻结协议SHA256：`640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524`。主seed=20261023；Python3.9，线程数1。所有输入与代码哈希、实际命令/版本见[manifest](<run_manifest.json>)。
- 每次样本重采样内重新中位填补X、average秩转换和全样本rank-z，然后逐风格减均值。风格调整秩相关是残差Pearson相关；rank-ridge固定alpha25，在同一残差rank-z矩阵拟合，不二次标准化。前者为一对一条件关联，后者为全部217分子的同时收缩线性系数；都非因果调整，也不排除其他混杂。无零残差目标的证据才可计算相应关联，退化情况另记。
- 主Top3按这两方法的绝对效应在全部217候选内各自排名后平均名次最小三项；原列序打破平局。所有有符号效应/分歧保留。没有图岭充当独立方法。
- 主200次按风格分层pairs bootstrap保留每风格样本数，ordinary pairs200次为固定敏感性。每轮重算插补/秩/风格投影/岭/全候选Top3和分组，不是仅重算最终三项；原始抽样行序和全部选择存档。Wilson区间只描述固定经验分布与算法下B=200的Monte Carlo频率误差，不是效应量、因果或外部重现置信区间。
- 共线替代组只看X：插补后Spearman，距离1−|rho| complete-link，.70主、.60/.80敏感性，包含所有单例组。不是连通分量/生化通路。每轮重建分组，参考组按最大Jaccard方向匹配，记录并列、拆分/合并、互为最佳和完整成员一致性。方向匹配非一一最优，低Jaccard不能硬视为同一集合。
- 固定参考集合“任一成员入选”与每轮匹配集合入选频率并列；大组天然更易入选，绝非组效应置信。非线性整组置换另有含义，不能与选择频率互代。
- 非线性交叉核验：沿用旧五折，每折训练内中位插补、训练Y均值/SD缩放，多输出ExtraTrees64树/leaf3/max_features.7/seed20261023，风格不进模型。外测按风格单列或整组同步置换1次；每目标delta MSE=(置换损失−原损失)，以训练Y-SD²为分母，五折等权；保留负数。单例组复用对应单列置换，避免噪声差与重复计算。
- **参考分组是全X的描述性固定集合，包含外测X分布信息；不是折内估计的可部署分组算法。** 不看Y、不调预测器，结果仅是这个固定集合上的OOF预测依赖诊断，不能声称训练内组选择的无偏泛化。所有模型预处理和训练仅使用外训练行。
- 置换不强制derangement，不重试挑非零影响。折内单样本风格不能扰动，随机恒等和相同值也会降低有效扰动。保存每项/风格行映射、移动行数/值改变行数/单元数；0或负影响不证明无依赖。共线替代会稀释单列重要性，条件内置换也限制可见范围。

## 2. 实测摘要
- 150主Top3对：分层bootstrap平均频率0.329867，中位0.255000，≥.5为28/150；ordinary均频0.316400。
- 两主方法全样本Top3 Jaccard均值0.098000；主共识对边际Top3 0.166000，对非线性Top3 0.072000，对v1 Top3 0.282000。各方法是不同统计视角，不是独立样本复现。
- 全候选×目标边际→风格调整方向反转2723/10850，150主对中5；主对调整相关与岭方向不同0。符号可由共同风格/共线抑制效应改变，不能当成化学作用方向。
- .70参考组182个，其中多成员26个；.60/.80组数159/200。多成员组分层bootstrap完整成员重现均值0.762885、方向匹配平均Jaccard 0.889613。
- 宽候选（aggregate/物化池单列，内标仍排除）主Top3 Jaccard均值0.558000；非分子入选34/150。不能把此敏感性里的总量/颜色等叫单分子。
- 固定森林OOF宏R²=0.201251，训练均值基线=-0.007439，OOF RMSE=0.497992（原作者处理尺度）；这只是交叉方法诊断而非本轮优选性能。
- 单列10850对中负的五折平均置换影响5478；整组×目标负影响4591；250外测行里33处于折内单例风格，无法风格内置换。所有列/组置换合计分配移动行比例0.6066，实际值改变行比例0.5655。1次置换的小样本噪声不能解读为显著性。

## 3. 全部50维Top3

|目标|Top1（频率）|Top2（频率）|Top3（频率）|
|---|---|---|---|
|A_malt_all|Nerol oxide (10.5%)|Benzaldehyde (26.0%)|Furfural (37.0%)|
|A_malt_grain|Ethyl 2-methylbutyrate (29.0%)|Alpha-terpineol (24.0%)|Tau-cadinol (16.5%)|
|A_malt_bread|Carbon dioxide (42.0%)|Benzaldehyde (33.5%)|4-ethyl-guaiacol (39.5%)|
|A_malt_cara|2-ethyl-1-hexanol (62.0%)|Furfural (45.0%)|Hexyl acetate (11.0%)|
|A_malt_burn|Terpinen-4-ol acetate (18.5%)|Ethyl octanoate (13.5%)|2-acetylfuran (13.5%)|
|A_hops_all|Ethyl octanoate (45.0%)|Linalool (41.0%)|Phenethyl acetate (38.5%)|
|A_hops_citrus|Methyl heptenone (37.0%)|Ethyl tetradecanoate (19.0%)|Carbon dioxide (22.0%)|
|A_hops_tropical|Beta-phellandrene (72.0%)|E-β-ocimene (49.0%)|Hexyl acetate (25.5%)|
|A_hops_noble|α-calacorene (33.0%)|Ethyl octanoate (33.0%)|Phenethyl acetate (25.5%)|
|A_hops_woody|Phenethyl alcohol (62.0%)|E-dihydro-apofarnesal (32.5%)|E-ortho-methoxy cinnamaldehyde (18.0%)|
|A_esters_all|Isoamyl acetate (60.0%)|Acetaldehyde (60.0%)|Terpinen-4-ol acetate (21.5%)|
|A_esters_ethac|Ethyl phenylacetate (14.0%)|Ethyl furoate (22.0%)|Perillyl acetate (20.0%)|
|A_esters_isoaa|Isoamyl acetate (70.0%)|Tau-cadinol (26.5%)|E,Z-farnesal (20.0%)|
|A_esters_flower|Isoborneol (21.0%)|Terpinolene (24.5%)|Beta-phellandrene (17.5%)|
|A_esters_fruity|α-calacorene (14.5%)|E-ortho-methoxy cinnamaldehyde (18.0%)|2-phenyl ethyl butyrate (6.5%)|
|F_malt_all|Acetaldehyde (32.0%)|Perillyl acetate (19.0%)|2-acetylfuran (10.5%)|
|F_malt_grain|Nerol oxide (13.5%)|Octyl acetate (24.5%)|Ethyl propionate (12.5%)|
|F_malt_bread|Terpinen-4-ol acetate (22.0%)|2-acetylpyrrole (14.5%)|2-acetylfuran (16.0%)|
|F_malt_cara|Ethyl furoate (31.5%)|Diacetyl (19.5%)|Acetaldehyde (23.5%)|
|F_malt_burn|Phenethyl acetate (31.0%)|Car-3-en-2-one (12.5%)|Methyl hexadecanoate (12.5%)|
|F_hops_all|Phenethyl acetate (70.5%)|Linalool (17.0%)|Neryl propanoate (11.5%)|
|F_hops_citrus|Furfural (39.0%)|Lactic acid (22.5%)|4-methyl-1-pentanol (16.0%)|
|F_hops_tropical|Geraniol (31.0%)|Hexyl acetate (48.0%)|E-β-ocimene (34.0%)|
|F_hops_noble|Phenethyl acetate (50.0%)|Ethyl 2-hexenoate (22.0%)|Car-3-en-2-one (14.5%)|
|F_hops_woody|Ethyl tetradecanoate (36.5%)|Tau-muurolol (22.0%)|Ethyl propionate (14.0%)|
|F_esters_all|Acetaldehyde (60.0%)|N-hexanol (21.0%)|Phenethyl alcohol (25.5%)|
|F_esters_ethac|Ethyl acetate (50.5%)|N-tetradecanol (23.0%)|Methanethiol (20.5%)|
|F_esters_isoaa|Isoamyl acetate (29.0%)|Ethyl tetradecanoate (22.5%)|Acetaldehyde (18.0%)|
|F_esters_flower|Beta-phellandrene (23.5%)|E-dihydro-apofarnesal (22.0%)|Terpinolene (20.5%)|
|F_esters_fruity|Diethyl sulfide (53.0%)|Nerol (13.0%)|E-ortho-methoxy cinnamaldehyde (15.0%)|
|acidity|E-β-damascenone (69.0%)|N-hexanol (27.5%)|Glycerol (25.5%)|
|bitternes|Ethyl octanoate (84.5%)|Phenethyl acetate (49.0%)|Ethyl decanoate (37.5%)|
|sweetness|Ethyl decanoate (70.0%)|Ethyl pentadecanoate (18.5%)|β-cyclohomocitral (26.0%)|
|X4vg|4-vinylguaiacol (99.5%)|14-hydroxy-9-epi-(E)-caryophyllene (13.0%)|13-epi manool oxide (13.5%)|
|diacetyl|Eugenol (45.0%)|Ethyl octanoate (54.5%)|Ethyl decanoate (48.5%)|
|dms|Phenethyl alcohol (51.5%)|E-nerolidol (40.5%)|9-epi-E-caryophyllene (25.0%)|
|metallic|Lactic acid (40.5%)|α-calacorene (40.0%)|Gamma-eudesmol (23.0%)|
|stale_hops|2-undecanol (56.0%)|N-hexanol (44.5%)|E-ortho-methoxy cinnamaldehyde (25.5%)|
|t2n|Vinyl caprylate (29.5%)|Beta-phellandrene (19.5%)|Diethyl sulfide (14.5%)|
|orange|Camphor (81.0%)|Beta-phellandrene (42.5%)|Alpha-terpineol (18.0%)|
|coriander|Hexyl acetate (53.5%)|Isopentyl formate (17.5%)|α-phellandrene (25.0%)|
|clove|Limonene (65.0%)|Eucalyptol (25.5%)|Benzaldehyde (21.0%)|
|lactic|Isoamyl acetate (52.0%)|Ethyl hexanoate (36.5%)|Alpha-humulene (37.0%)|
|acetic|Isoamyl acetate (25.0%)|Ethyl tetradecanoate (11.0%)|N-nonanal (22.5%)|
|barnyard|2-undecanol (43.5%)|Linalool isovalerate (44.5%)|N-hexanol (35.0%)|
|alcohol|Ethanol (85.5%)|Carbon dioxide (46.0%)|N-octanol (18.5%)|
|aftertaste|Ethyl 3-methylbutyrate (50.5%)|Phenethyl acetate (51.0%)|Acetaldehyde (33.5%)|
|body|Ethanol (74.5%)|Ethyl octanoate (20.0%)|Ethyl 2-methylbutyrate (19.5%)|
|co2|Carbon dioxide (97.0%)|Ethyl octanoate (56.5%)|Furfural (45.5%)|
|overall|E,E-2,4-decadienal (17.5%)|Dimethyl sulfide (20.5%)|2,3-dihydro-farnesol (13.5%)|

## 4. 化学依据与不一致反例（不硬包装）

化学先验描述来自已读取的[2025年综述](https://www.mdpi.com/2304-8158/14/24/4287) §2.4/2.7/2.8/2.16/2.21等，仅用于气味描述级可解释性；浓度阈值受基质与测定方法影响，本任务不计算OAV，不从综述数值反推未知尺度。[原研究](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/#Sec5)中的乙醇/甘油—body等是同批数据背景，不是新外部支持。逐条URL、定位、访问日期与边界见[来源台账](<chemical_source_ledger.json>)。

|先验配对|主名次|调整rank相关|岭系数|分层Top3频率|非线性delta MSE|解读|
|---|---:|---:|---:|---:|---:|---|
|diacetyl / Diacetyl|31|-0.0698|-0.1334|0.0%|-0.000137|未入Top3，保留反例；方向不符简单正向直觉|
|dms / Dimethyl sulfide|79|0.0478|0.0801|2.0%|0.000607|未入Top3，保留反例|
|X4vg / 4-vinylguaiacol|1|0.4344|0.2551|99.5%|0.018506|统计上入选，仍非机制证明|
|clove / 4-vinylguaiacol|16|0.1903|0.0854|20.5%|-0.000787|未入Top3，保留反例|
|clove / Eugenol|21|-0.1237|-0.1153|4.0%|0.001388|未入Top3，保留反例；方向不符简单正向直觉|
|t2n / E-2-nonenal|185|-0.0421|0.0016|0.0%|0.000264|未入Top3，保留反例；方向不符简单正向直觉|
|A_esters_isoaa / Isoamyl acetate|1|0.2970|0.2125|70.0%|0.001205|统计上入选，仍非机制证明|
|F_esters_isoaa / Isoamyl acetate|1|0.2814|0.1392|29.0%|0.002710|统计上入选，仍非机制证明|
|A_esters_ethac / Ethyl acetate|11|0.1653|0.0985|5.5%|0.003353|未入Top3，保留反例|
|F_esters_ethac / Ethyl acetate|1|0.2911|0.1378|50.5%|0.005357|统计上入选，仍非机制证明|
|A_esters_flower / Phenethyl acetate|177|0.0373|0.0113|0.5%|0.001234|未入Top3，保留反例|
|F_esters_flower / Phenethyl acetate|213|0.0144|-0.0037|0.0%|0.000396|未入Top3，保留反例|
|A_esters_flower / Phenethyl alcohol|199|0.0083|-0.0242|0.0%|-0.001006|未入Top3，保留反例|
|F_esters_flower / Phenethyl alcohol|195|0.0091|0.0244|0.0%|-0.001632|未入Top3，保留反例|
|A_hops_all / Linalool|2|0.2783|0.1313|41.0%|-0.000721|统计上入选，仍非机制证明|
|F_hops_all / Linalool|2|0.2103|0.1211|17.0%|0.000901|统计上入选，仍非机制证明|
|A_hops_citrus / Linalool|7|0.2241|0.0977|9.5%|-0.000935|未入Top3，保留反例|
|F_hops_citrus / Linalool|13|0.0941|0.1267|2.5%|-0.002124|未入Top3，保留反例|
|A_hops_all / Geraniol|78|0.1031|0.0383|1.0%|-0.000375|未入Top3，保留反例|
|F_hops_all / Geraniol|177|-0.0439|0.0179|0.0%|-0.001841|未入Top3，保留反例；方向不符简单正向直觉|
|lactic / Lactic acid|197|-0.0028|0.0243|0.5%|0.027472|未入Top3，保留反例；方向不符简单正向直觉|
|acidity / Lactic acid|96|-0.0385|-0.0608|0.5%|0.031458|未入Top3，保留反例；方向不符简单正向直觉|
|acetic / Acetic acid|199|0.0188|-0.0083|0.0%|0.003818|未入Top3，保留反例|
|acidity / Acetic acid|8|0.1772|0.0772|9.0%|0.000994|未入Top3，保留反例|
|alcohol / Ethanol|1|0.5192|0.1220|85.5%|0.004454|统计上入选，仍非机制证明|
|body / Ethanol|1|0.3998|0.1611|74.5%|-0.001946|统计上入选，仍非机制证明|
|co2 / Carbon dioxide|1|0.3585|0.2728|97.0%|0.006010|统计上入选，仍非机制证明|

- “统计代理/未核实”标签不是已证实没有化学作用；只是本次有限来源没有支持该精确配对。化学先验未入Top3也不否定其已知气味，可能受样本覆盖、阈值平台、相互作用、测量误差、共线替代或品评噪声影响；本数据不能区分这些解释。
- 不能把DMS/diacetyl等排名错配改写成新机制；不能因来源写Hops或Malt就称单体直接致味。特别区分phenethyl acetate（乙酸苯乙酯）与ethyl phenylacetate（苯乙酸乙酯），二者不是同分子。
- 所有主Top3的符号反转、未核实配对、未入选先验及非线性负影响全部机器可读保留；没有按化学直觉强塞先验分子。

### 4.1 主Top3中全部方向反转

|目标 / 分子|边际rank相关|风格调整rank相关|分层频率|
|---|---:|---:|---:|
|A_malt_burn / Ethyl octanoate|0.1052|-0.1649|13.5%|
|F_malt_cara / Ethyl furoate|0.0435|-0.1594|31.5%|
|F_malt_burn / Phenethyl acetate|0.0987|-0.1805|31.0%|
|acidity / Glycerol|-0.0807|0.1860|25.5%|
|bitternes / Phenethyl acetate|0.0498|-0.2838|49.0%|

### 4.2 单体与替代集合的稳定性比较

以下是集合频率相对最频单体差值最大的5条**描述性示例**；全部1300条多成员组×目标留在[全组表](<all_group_target_evidence.csv>)，不按示例重新选择主Top3。集合更高是any-member定义的机械优势，不等于更可靠的组作用证据。匹配集合成员随bootstrap变化，须同时参照Jaccard与完整成员重现。

|目标 / 参考组|成员|最高单体频率|固定集合任一频率|重建匹配集合频率|整组置换delta MSE|
|---|---|---:|---:|---:|---:|
|diacetyl / G70_007|ethyl_decanoate, ethyl_octanoate|54.5%|77.5%|77.5%|0.012212|
|A_hops_noble / G70_007|ethyl_decanoate, ethyl_octanoate|33.0%|49.0%|49.0%|0.019450|
|F_hops_woody / G70_173|ethyl.tetradecanoate, ethyl.pentadecanoate, ethyl.hexadecanoate|36.5%|49.5%|49.5%|-0.001036|
|F_hops_noble / G70_007|ethyl_decanoate, ethyl_octanoate|18.0%|26.0%|26.0%|0.021831|
|A_hops_woody / G70_153|alloaromadendrene.epoxide, X1.10.di.epi.cubenol, caryophylla.4.12..8.13..dien.5.alpha.ol|9.5%|17.0%|11.5%|0.000367|

## 5. 采用、放弃与下一步

- 采用冻结的风格条件关联、同时收缩岭、共线替代集合与非线性OOF依赖并列展示，因为它们回答不同问题，不将一致性当独立验证。普通pairs和三阈值均完整保留，未按可观测结果改主方案。
- 不采用“岭与图岭一致就稳健”的论证：二者相近；不把汇总指标放入单分子主答案，不用官方GBM/SHAP当本队复现，不用化学先验手工改排名。
- 不采用“升级后关键分子更稳定”的强结论：本轮均频仍低、跨方法一致性有限、124/150主对未有精确配对的外部化学依据。v1与v2方法和重采样口径不同，不能只比较频率大小就声称优劣。
- 计算完成的是证据分层与失败边界，不是完整分子归因；下一步优先获取检测阈值/品评噪声资料、新批次样本及受控添加或盲品，而非事后增加复杂模型直到排名好看。

## 6. 文件与复跑

- [150 Top3](<top3_all_50_dimensions.csv>)、[10850全证据](<all_compound_target_evidence.csv>)、[全部组×目标](<all_group_target_evidence.csv>)、[50维所覆盖候选组](<top3_candidate_groups_all_50.csv>)。
- [抽样/选择/重建组NPZ](<bootstrap_arrays.npz>)、[完整bootstrap选择](<bootstrap_top3_selections.csv.gz>)、[重建组匹配](<bootstrap_group_matches.csv.gz>)、[组匹配不确定性](<group_matching_uncertainty.csv>)。
- [先验/反例](<chemical_prior_audit_and_counterexamples.csv>)、[全符号反转](<all_marginal_adjusted_sign_reversals.csv>)、[未核实Top3](<unverified_primary_top3_counterexamples.csv>)、[宽候选敏感性](<wide_candidate_sensitivity.csv>)。
- [置换实际扰动](<permutation_effective_counts.csv.gz>)、[置换行映射](<permutation_row_mappings.csv.gz>)、[单列折影响](<nonlinear_individual_fold_importance.csv.gz>)、[整组折影响](<nonlinear_group_fold_importance.csv.gz>)、[OOF预测](<nonlinear_oof_predictions.csv>)、[训练预处理](<nonlinear_train_preprocessing.json>)。
- [全部50维图](<top3_all_50_stability.png>)、[混杂与跨方法图](<stability_confounding_crosscheck.png>)、[集合与反例图](<replacement_sets_and_counterexamples.png>)。
- 完整运行：`/usr/bin/python3 赛道A-啤酒/code/research_v2/q2_research.py`；核验：`/usr/bin/python3 赛道A-啤酒/code/research_v2/q2_validate.py`。
- 新批次/新厂商样本、规范盲品与受控添加、完整LOD/LOQ及组成公式仍未取得，不能靠bootstrap/同批交叉方法解除这些现实门禁。
