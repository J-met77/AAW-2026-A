# Q2：化合物共表达网络与50维关键因素

## 数据事实与接口
- 1.csv实际250样本×231特征，非题面226；2.csv为231×231。4.csv为同250样本的50维训练品评连续标准化标签。按唯一beer做one-to-one连接并核验风格；禁止用被截断的beer_id连接。
- 附件数据说明明确Spearman，而题面写Pearson。逐项实测：Spearman MAE=1.6e-16、最大误差=6.66e-16；Pearson MAE=0.087304、最大误差=1.123426。因此网络按真实Spearman解释，不错误称Pearson。
- 7.csv是论坛描述符，不是训练品评金标准，本任务不与4合并。3.xlsx评分卡summary与4的50维对应；别名A_ester_fruity→A_esters_fruity、F_ester_fruity→F_esters_fruity、4vg→X4vg，bitternes保留原拼写。卡片另外出现的A/F acetaldehyde无4中观测标签，不能补造Top3。无原始0–6锚点；标准化标签不影响秩关联。
- 名称映射不靠模糊字符串：用全部231×231 Spearman数值指纹验证1/2列顺序后建立精确crosswalk，再按8.xlsx field_name_R精确连元数据。化学名原始编码乱码只保留作审计，展示名称取2.csv。见feature_mapping.csv。8仅读threshold与sensory names，未使用现成GBM/SHAP。

## 方法（固定seed=20261023）
- 主候选为217个individual_compound；剔除5个计算聚合项、8个物化/混合池/元素总量指标以及1个分析内标，具体分类见feature_mapping.csv。Ethanol/CO2虽然属于酿造参数，仍是明确单分子，保留；bitterness是iso-alpha acids混合指标，不能冒称单一化合物；iron为总铁指标、分子形态不明，亦只放辅助指标结果。
- 描述网络使用2.csv给定相关，|rho|≥0.70无向有符号边；同时输出0.60/0.80敏感性。所有231指标的原图边保留于network_edges_all_parameters.csv，归因图仅保留候选分子；节点包含孤立点。社区为绝对边权的确定性贪心modularity，社区不是生化通路证据。
- 每列重新秩变换、居中除总体标准差（rank-z）；X缺失在本次样本内中位数填补。三方法：绝对Spearman、alpha=25秩岭、alpha=25且lambda=10有符号图拉普拉斯岭。L=D−A，D_ii=sum_j |A_ij|，A_ij=rho_ij I(|rho_ij|≥.70)。固定参数旨在可复现的探索排序，非最优预测参数或嵌套CV性能。
- 岭目标 ||Y−XB||²_F+25||B||²_F；图岭另加10 tr(BᵀLB)。按三法各自绝对效应在全部候选中排序，平均名次最小的3项作为主Top3（Borda consensus）；不是以网络中心性直接冒充感官效应。
- 200次普通样本对bootstrap，每轮重新抽样250行、重新填补/秩变换/标准化/建图/拟合，并从全部候选重选三方法及共识Top3；并非仅对最终三项计算误差。输出每轮选择与全候选频率，Wilson区间只表征有限bootstrap次数的Monte Carlo频率误差。没有标签填补、没有Q1预测作标签。
- 主方法spearman排序是填补后秩相关（导出imputed_spearman_rho）；表内spearman_rho/p是原始可用样本pairwise秩相关。缺失列两者可以不同，后者仅作边际检验，不能拿其绝对值重现前者排序。
- 跨方法Top3 Jaccard=|A∩B|/|A∪B|，并输出每轮跨方法及相对全样本共识的Jaccard。Spearman p值做全部候选×50检验BH校正；仅探索性，非经模型选择校正的确认性结论。

## 真实运行结果
- 主图节点217，|rho|≥.70边97，社区164，modularity=0.6795；原图边在单独表中。
- 150个Top3分子-维度对，平均bootstrap频率0.375，中位0.330，频率≥.5共33/150。
- 全样本三方法Jaccard均值：Spearman–ridge 0.068，Spearman–graph ridge 0.076，ridge–graph ridge 0.676；不能把后两种相近算法的一致性等同独立实验复现。
- 加回聚合/物化池候选后，Top3 Jaccard均值0.508；完整更换明细见aggregate_inclusion_sensitivity.csv。
- 按风格哑变量残差化秩变量后，150个主配对中2个边际相关方向翻转，详见top3_style_adjustment.csv。这是风格混杂敏感性，不是充分因果调整。

## 全部50维Top3（括号为bootstrap频率）

|感官维度|Top1|Top2|Top3|三法平均Jaccard|
|---|---|---|---|---|
|A_malt_all|Beta-phellandrene (32.0%)|Acetaldehyde (41.0%)|2-acetylpyrrole (34.5%)|0.167|
|A_malt_grain|Octyl acetate (38.0%)|E-β-ionone (28.0%)|Alpha-terpineol (14.0%)|0.333|
|A_malt_bread|Terpinen-4-ol acetate (39.5%)|Car-3-en-2-one (17.5%)|2-acetylpyrrole (23.5%)|0.167|
|A_malt_cara|2-ethyl-1-hexanol (61.0%)|2-acetylpyrrole (50.0%)|Furfural (48.0%)|0.467|
|A_malt_burn|Y-methyl-1-octanol (36.0%)|Isopropyl hexadecanoate (12.5%)|Beta-phellandrene (14.5%)|0.167|
|A_hops_all|Linalool (37.0%)|Ethyl octanoate (40.0%)|2,3-dihydro-farnesol (31.5%)|0.167|
|A_hops_citrus|Carbon dioxide (70.5%)|Methyl heptenone (46.0%)|Ethyl furoate (24.0%)|0.167|
|A_hops_tropical|Dimethyl sulfide (55.5%)|Hexyl acetate (47.0%)|2,3-dihydro-farnesol (24.5%)|0.333|
|A_hops_noble|Diethyl sulfide (32.0%)|2-undecanol (19.0%)|Furfural (22.5%)|0.167|
|A_hops_woody|E-ortho-methoxy cinnamaldehyde (38.0%)|Neryl propanoate (21.0%)|2-nonanol (9.5%)|0.333|
|A_esters_all|Lactic acid (64.0%)|Acetaldehyde (62.0%)|N-hexanol (43.0%)|0.167|
|A_esters_ethac|1-propanol (42.0%)|Cis-linalool oxide (36.0%)|E,Z-farnesal (28.0%)|0.333|
|A_esters_isoaa|N-hexanol (54.0%)|Tau-cadinol (32.0%)|E,Z-farnesal (22.5%)|0.233|
|A_esters_flower|Beta-phellandrene (23.5%)|Terpinolene (27.0%)|Carbon dioxide (12.5%)|0.167|
|A_esters_fruity|Beta-phellandrene (71.5%)|Neryl formate (26.0%)|Lactic acid (22.5%)|0.300|
|F_malt_all|Acetaldehyde (83.0%)|Methylpyrazine (40.5%)|Phenylacetaldehyde (27.5%)|0.467|
|F_malt_grain|Octyl acetate (31.5%)|Nerol oxide (8.0%)|Vanillin (21.5%)|0.333|
|F_malt_bread|Glycerol (49.5%)|2-acetylpyrrole (42.0%)|N-hexanol (25.0%)|0.333|
|F_malt_cara|Acetaldehyde (84.5%)|Methylpyrazine (31.0%)|2-ethyl-1-hexanol (11.5%)|0.300|
|F_malt_burn|Isomaltol (25.5%)|Ethyl decanoate (28.0%)|Ethanol (23.0%)|0.333|
|F_hops_all|N-hexanol (39.0%)|Linalool (35.5%)|Dimethyl sulfide (34.5%)|0.333|
|F_hops_citrus|Furfural (32.5%)|Linalool (5.0%)|Geosmin (19.5%)|0.167|
|F_hops_tropical|Dimethyl sulfide (63.0%)|E-β-ocimene (39.0%)|Geraniol (25.0%)|0.300|
|F_hops_noble|Furfural (17.0%)|2-ethyl-1-hexanol (14.5%)|Nerol oxide (2.0%)|0.167|
|F_hops_woody|Isobutanol (74.0%)|Tau-muurolol (34.0%)|9-epi-E-caryophyllene (26.0%)|0.067|
|F_esters_all|Acetaldehyde (70.5%)|N-hexanol (50.5%)|Lactic acid (57.0%)|0.400|
|F_esters_ethac|Ethyl acetate (58.5%)|Methanethiol (49.0%)|N-hexanol (17.5%)|0.167|
|F_esters_isoaa|Acetaldehyde (42.0%)|Lactic acid (57.0%)|N-hexanol (32.0%)|0.333|
|F_esters_flower|Beta-phellandrene (45.0%)|Terpinolene (30.5%)|Isopentyl butanoate (32.0%)|0.400|
|F_esters_fruity|Diethyl sulfide (87.0%)|Beta-phellandrene (29.5%)|Lactic acid (18.5%)|0.467|
|acidity|N-hexanol (72.0%)|Perillyl acetate (34.0%)|Prenyl isobutyrate (36.5%)|0.333|
|bitternes|Ethyl octanoate (73.5%)|Methanethiol (44.0%)|Ethyl decanoate (42.5%)|0.467|
|sweetness|Ethyl decanoate (75.5%)|2-undecanol (39.0%)|β-cyclohomocitral (30.5%)|0.233|
|X4vg|4-vinylguaiacol (99.0%)|Prenyl isobutyrate (30.0%)|2-ethyl-1-hexanol (13.5%)|0.467|
|diacetyl|Eugenol (75.0%)|Beta-phellandrene (23.0%)|Alpha-terpineol (12.5%)|0.467|
|dms|Phenethyl alcohol (24.5%)|9-epi-E-caryophyllene (17.5%)|E-nerolidol (20.0%)|0.167|
|metallic|α-calacorene (29.5%)|Caryophyllene (27.5%)|Ethyl 3-methylbutyrate (23.0%)|0.133|
|stale_hops|E-ortho-methoxy cinnamaldehyde (45.5%)|Neryl propanoate (37.5%)|2-undecanol (39.0%)|0.167|
|t2n|Diethyl succinate (27.0%)|N-hexanol (25.0%)|Glycerol (16.5%)|0.167|
|orange|Camphor (70.5%)|Isobutanol (28.0%)|Alpha-terpineol (10.5%)|0.200|
|coriander|Hexyl acetate (30.5%)|Ethyl linalool (6.0%)|Cumin aldehyde (37.0%)|0.333|
|clove|Limonene (60.0%)|Diacetyl (22.0%)|Cis-dihydro-β-terpineol (17.0%)|0.133|
|lactic|Isoamyl acetate (60.5%)|Acetic acid (38.0%)|Z-nerolidol (39.5%)|0.167|
|acetic|Ethyl 5-methylhexanoate (44.5%)|Isoamyl acetate (25.0%)|Z-nerolidol (24.5%)|0.167|
|barnyard|Neryl propanoate (40.5%)|2-undecanol (34.5%)|E-ortho-methoxy cinnamaldehyde (25.0%)|0.233|
|alcohol|Ethanol (98.5%)|Isobutanol (35.0%)|Carbon dioxide (50.0%)|0.467|
|aftertaste|Ethyl 3-methylbutyrate (53.0%)|Ethanol (56.0%)|Acetaldehyde (43.0%)|0.167|
|body|Ethanol (94.0%)|2-ethyl-1-hexanol (33.5%)|Isobutanol (29.0%)|0.467|
|co2|Carbon dioxide (98.0%)|Ethyl octanoate (55.5%)|Butyl acetate (19.0%)|0.333|
|overall|E,E-2,4-decadienal (16.0%)|Cis-linalool oxide (26.0%)|Ethyl acetate (30.5%)|0.167|

## 化学解释、共线性与边界
- 化学机制分三级：direct_chemical_hypothesis（如DMS→dms、Diacetyl→diacetyl、4VG→丁香、isoamyl acetate→香蕉）、class_level_plausible（来源/酯类家族吻合）、proxy_or_unverified。每个Top3的机制级别与解释逐条写入top3_all_50_dimensions.csv；不得把“代理/未核实”包装成直接风味来源。阈值元数据仅用于解释，不在混合变换尺度上直接比较原始浓度阈值。
- rank-z对严格单调log底数变化不变，避免混合量纲支配；但不恢复原始浓度，检测下限平台/缺失及量化误差仍影响秩和稳定性。任何OAV与浓度阈值结论需要先用校准数据确认每列变换和单位，本任务未进行不可靠反变换。
- 共表达只反映共变，可能来自共同酵母代谢、酒花添加、风格、测量批次或闭合/聚合构造；不是基因表达、不是反应方向、不是因果路径。相关图不能证明某物质的增加导致评分提升。
- mechanistic_candidate_audit.csv专门审核DMS、Diacetyl、4VG、t2n等先验直接候选，即使未入Top3也呈现其名次/相关/频率。没有硬把化学教科书候选塞进Top3；对二乙酰等不匹配结果，应明确视为统计代理，不能用模型替代感官机制。
- model_parameter_sensitivity.csv给出alpha=5/100、lambda=0/1/100、阈值.6/.8相对主结果的Top3变化；不据此反向挑选最好看的参数。
- 三项间相关见top3_collinearity.csv；强共线特征会互相替代，岭会分摊效应，Top3低频率意味着具体单体不唯一，社区/代谢家族可能比单体更可靠。图岭先验也可能人为提高邻近节点一致性，不把高Jaccard当成外部验证。
- 鉴于n=250、候选多、标准化感官标签，结果称“候选关键统计因素”。高频率不意味着大效应、化学阈值超标或因果；低频/不一致应明确降级解释。bootstrap不负责量化外部数据分布漂移，未宣称预测泛化精度。

## 交付与复现
- /usr/bin/python3 赛道A-啤酒/code/q2_network.py --bootstrap 200
- run_manifest.json：seed、依赖版本、输入SHA256、全部核心指标；所有产出都在output/q2。
- top3_all_50_dimensions.csv：150条最终结果（频率、区间、机制、方向、BH q、各法名次）；all_compound_target_evidence.csv：所有候选×50完整证据；bootstrap_top3_selections.csv：逐轮四方法完整Top3；method_jaccard.csv、bootstrap_jaccard.csv：一致性。
- feature_mapping.csv、sensory_metadata.csv：精确名称与类别；network_nodes.csv、network_edges_compounds.csv、network_edges_all_parameters.csv、network_threshold_sensitivity.csv：网络与边稳定性；aggregate_inclusion_sensitivity.csv、top3_including_pools.csv、top3_style_adjustment.csv、top3_collinearity.csv：敏感性与共线性。
- network.png：网络与社区；top3_stability.png：50维×Top3逐项频率；stability_summary.png：频率分布与跨方法一致性。
