# v2 数据溯源、标尺与字段证据

**阶段一结论：可冻结评价协议；真实原始0–6仍不可识别。** 本调查只读原始研究及原作者公开材料，不读取竞赛现成解法，不上传私有附件，不实际联系主办方/作者。所有检索日期为 **2026-10-23**。

## 1. 最关键的新证据

1. **评分处理不是单一“每属性z-score→0–6”逆变换。** 原文明确：7点强度量表；先“per taster”按标准差缩放并中心化；并非每位品评员参加每次品评；结果跨品评员平均。见[原始论文 Methods / Trained panel](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/#Sec21)，以及同节后“results from different panelists were averaged”段。仅凭250×50聚合值、属性极值或整体均值/SD，不能识别逐品评员原始分、其标准化参数和参与权重。每个属性拟合一个仿射逆变换甚至未必符合原始聚合机制。
2. **作者公开工作簿不是新外部验证数据，也未解除原始分门禁。** [作者Zenodo工作簿](https://zenodo.org/api/records/10653704/files/Supplemental%20Files%20and%20Figure%20source%20files.xlsx/content) MD5=`52645e38d90aafda272532e19e2fea1c`，与公开清单一致；S1/S4/S7对齐唯一beer后，分别与竞赛化学/感官/论坛特征最大差为8.88e-16 / 1.11e-16 / 8.88e-16，缺失掩码完全一致。详见[公开—附件比对](<赛道A-啤酒/output/research_v2/evidence/public_attachment_alignment.csv>)。
3. **必须按beer连表，不能按beer_id连表或去重。** 附件感官/论坛表各有213行beer_id与化学表不同，250行只剩96个唯一beer_id；作者工作簿S4/S7的beer_id则有250个唯一值。数值形态与科学计数法精度损失相符，但造成环节未识别。例：beer10原ID为5410228202929，附件感官/论坛表为5410230000000，与其他样本碰撞。唯一beer、风格及全部特征对齐通过。见[逐样本对齐](<赛道A-啤酒/output/research_v2/evidence/sample_alignment_250.csv>)、[ID差异426条](<赛道A-啤酒/output/research_v2/evidence/identifier_disagreements.csv>)。
4. **226是原文测量属性数，不是样本数；231不等于231个直接测量分子。** 原文是250啤酒、226测量属性+5计算属性：热量以及四项总量。见[Results / chemical analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/#Sec3)。五项的精确组成、权重及一致单位公式，在本次有限材料内仍未找到，不能从数据拟合后称为已知恒等式。

## 2. 本次有限检索与未解决的原始锚

已检查：原文全文和关键Methods、[Zenodo 10653704清单](https://zenodo.org/api/records/10653704)、作者工作簿所有工作表/表头/文本单元格/公式、README，以及原作者两份绘图Rmd和一份感官重复样本质控Rmd。外部事实逐条保留URL/日期/定位于[来源台账](<赛道A-啤酒/output/research_v2/evidence/source_ledger.json>)；下载字节数、SHA256、MD5见[下载清单](<赛道A-啤酒/output/research_v2/evidence/public/download_manifest.json>)。

- 原作者[感官质控Rmd](https://zenodo.org/api/records/10653704/files/Sensory%20data%20quality%20control%20-%20ANOVA%20on%20repeated%20samples.Rmd/content)第22–26行引用 `Raw_Sensory_data_Trained_panel.csv` 和 `Mapping_ColumnNames_short.csv`；本次检查的Zenodo文件清单没有这两个文件名，工作簿也未提供可识别为完整250×50逐品评员原始记录的表。
- 工作簿确有 **Validation Results 1–3**，但它们是另次加标/验证实验的8个命名目标，不是全50维原始训练评分，不能未经样本/目标/标准化对应验证就作逆变换锚。派生结果不导出其中个人浏览器/IP等元数据。
- 工作簿 **Supplementary Table S2!B1:M1** 中12个重复品评beer为23、37、75、114、127、139、185、202、214、219、224、238；不能与空白评分卡beer_1至beer_12编号混淆，也不能把同样本重复记录当新外部样本。
- 这里的否定结论仅是**在上述有限材料内未定位**，不声称原始数据在任何公开来源均不存在。未穷尽出版社Source Data、所有历史作者仓库/版本，未联系作者或主办方。当前识别门禁无需等待无限检索。
- 原文[Data availability](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/)明确RateBeer**数值评分**受限制；论坛文本描述符不是训练品评员0–6强度评分。

## 3. 231字段字典、尺度与缺失

[231字段机器字典](<赛道A-啤酒/output/research_v2/evidence/chemical_dictionary_231.csv>)严格保持化学主表字段顺序，逐列给：语义/来源、声明单位、校准标记、检测方法的精确匹配证据、存储尺度、可用逆规则、缺失/分位数/重复值、阈值及来源工作簿行号。**未知单位、未知LOD/LOQ、未知公式不补造。** [50感官字典](<赛道A-啤酒/output/research_v2/evidence/sensory_dictionary_50.csv>)与现有50目标集合严格一致。

|范围|实测证据|允许解释/限制|
|---|---|---|
|前37列acetaldehyde至kcalperc|对校准值>0的配对支持log10；所有列最大绝对误差<5e-8，实际整体最大约2.93e-9|包含pH、ethanol、color、bitterness、CO2；不能因数值全正就称原量纲|
|另33个可校准字段|存储原生/校准单位规则；正值配对仍有126个超过5e-8的差异|不是“33列逐值完全恒等”；主数据固定化学表，不以参考表静默替换|
|其余161字段|保留原生存储数值，缺校准逆变换证据|不能统一指数化，不能一概称mg/L或原始浓度；部分可能是处理后的相对信号/综合量|
|化学缺失|73/57750=约0.1264%，9列有缺失|保持NA证据；插补只可在训练内拟合|

逐列配对统计见[70列变换证据](<赛道A-啤酒/output/research_v2/evidence/transform_evidence_70.csv>)；126条差异见[校准表不一致清单](<赛道A-啤酒/output/research_v2/evidence/calibration_disagreements.csv>)；[缺失率](<赛道A-啤酒/output/research_v2/evidence/missingness_231.csv>)不依赖任何模型。

校准0、负数和缺失必须与主表有限替代值区分。4VG校准0为168个；beta-glucan、unfermentables参考表含负数。`10**x`只能还原主表所用的正数表示，**不等于恢复仪器零值/检测下限**。原文仅说明测量为生物学双重复均值、GC-MS用4-fluorobenzaldehyde作批效应标准化，未在本次材料内识别各字段LOD/LOQ和完整零替代流程。见[Chemical dataset Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/#Sec13)。

[异常待核队列](<赛道A-啤酒/output/research_v2/evidence/anomaly_review_queue.csv>)共3392条**问题记录**，含73个缺失、参考非正/缺失和存储尺度3IQR外栅栏等；同一单元格可对应多种问题。统计外栅栏仅提醒复核，不代表化学无效或可删点；本调查没有删样本、截尾或修复值。

## 4. 三线可冻结边界

### Q1

- 训练目标是原作者处理后的50维感官指标；若展示0–6，仅可标“人为代理等级”，定义映射且在训练内估计；原始0–6输出维持NA。不得以其MAE/R²声称真实原始分精度。
- 三个预定差值均满足两端log10、同mg/L单位：ethyl_hexanoate−ethyl_octanoate、ethyl_acetate−isopentyl_acetate、isoamyl_alcohol−isobutanol。可解释为log10浓度比；遇零替代时仅为正替代浓度比。见[比值门禁](<赛道A-啤酒/output/research_v2/evidence/q1_log_ratio_gate.csv>)。
- 作者公共S4不是额外250样本，不能新增外部验证成绩。

### Q2

- 五计算属性单列，不把综合量或物化池当单分子；完整原文字典可作语义依据，不作全样本监督筛选。
- Spearman/风格控制/稳定性仍只是关联，不识别因果。官方/作者GBM、SHAP及其原始训练数据也不构成本队独立验证。

### Q3

[九项受保护化学端点](<赛道A-啤酒/output/research_v2/evidence/protected_defect_units_thresholds.csv>)逐项提供源表位置、单位、mean/median及零数。DMS/DES/H2S/MeSH为ug/L；acetaldehyde、diacetyl、4VG、nonenal、SO2为mg/L。DMS mean/median=17.25/19；Diacetyl=0.29925/0.09；4VG=0.206333333/0.2；SO2=15.33333333/11。**MeSH及nonenal阈值保持NA**；这些是感官阈值参考，不是分析LOD、健康安全限值或全风格普遍可接受上限。

- 源浓度缺测时，不能宣称已实测“不增加”。零输出若使用非负浓度假设，必须单列假设和unknown。
- Stale hops是感官属性；本次未确立一对一化学浓度或阈值，继续单列不可核验。Q1预测不增只是代理自洽。
- [五项组成门禁](<赛道A-啤酒/output/research_v2/evidence/aggregate_formula_gate.csv>)全部formula_verified=false：四sum及热量都是计算属性，但完整组分/权重/单位/构造尺度未识别。可报告无法核验一致性，不能强加猜测的物理恒等式。

## 5. 空白卡与评分识别门禁

12卡所有公式所引用的评分选择格均无选择；600个summary评分缓存均0。卡的子属性公式把“是否选中”乘/继承所属大类强度，不是50项独立原始连续测量。summary的barnyard仍错误指向stale_hops位置AG76，而卡的Barnyard为AG90；A/F fruity拼写与4VG字段别名需显式映射。见[卡选择核验](<赛道A-啤酒/output/research_v2/evidence/scoring_card_checks.csv>)与[600项公式引用](<赛道A-啤酒/output/research_v2/evidence/scoring_card_references.csv>)。

[机器识别门禁](<赛道A-啤酒/output/research_v2/evidence/score_identification_gate.json>)结论：

- `original_0_6_identified=false`；`processed_sensory_training_permitted=true`。
- 真正解除门禁需逐品评员原始分/有效配对锚、精确标准化范围与μ/σ/ddof、beer–session–taster对应和聚合权重，并核对字段/错误公式。每属性一个μ/σ通常不够。
- 不可用极值/ECDF、Excel缓存0、相同作者处理表或另次加标评分冒充原始锚。

## 6. 主办方待问（仅列问题，未联系）

1. 能否提供250啤酒逐品评员、逐session的原始0–6记录及对应表？目标究竟要求个人分、平均原始分、处理后指标还是代理等级？
2. 是否沿用原作者per-taster标准化？具体是否逐属性、按哪个样本范围、ddof、缺失/重复/权重规则是什么？能否给参数或足够非退化原始锚？
3. 12张空白卡是否只作模板？beer_1..12是否能映射到250样本？为何与原文12重复beer清单不同？
4. barnyard→AG76是否应更正为AG90？A/F acetaldehyde在评分卡出现但监督目标缺失是否为有意？
5. 字段拼写、A/F总维度、题面226样本/附件250等差异应采用何者？
6. 感官/论坛表beer_id精度丢失、96个唯一ID是否可确认为导出损失？可否明确以beer作为唯一连接键？
7. 前37字段含pH等均log10与题面保原量纲的冲突如何解释？其余字段完整变换、校准和批效应流程能否提供？
8. 每字段LOD/LOQ、非检出/零/负数/缺测的含义及替代值规则是什么？
9. 主表与校准表126条正值配对差异是否有勘误？究竟哪个表是评价时唯一主数据？异常高浓度能否凭实验复核而不是统计删点？
10. 五个计算属性的组分列表、权重、单位换算、顺序（先转换还是先求和）和热量公式是什么？
11. 九项受保护缺陷中mean/median阈值应如何用于题设？缺失nonenal/MeSH阈值以及Stale hops无对应化学字段如何评价？
12. 是否能提供新批次/新厂商独立样本、规范盲品或受控添加结果，用于解除外推/生成现实可行性门禁？

## 7. 可重跑与实测

联网只读获取原作者公共证据（仅GET已知原始来源，无任何私有数据作为请求参数）：

```bash
/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_fetch.py
```

离线重算字典/配对/门禁与清单：

```bash
/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_audit.py
```

脚本为[公共获取脚本](<赛道A-啤酒/code/research_v2/evidence_fetch.py>)及[离线核验脚本](<赛道A-啤酒/code/research_v2/evidence_audit.py>)；实际使用`/usr/bin/python3` 3.9.6，两次执行均exit=0。[11项checks全部通过](<赛道A-啤酒/output/research_v2/evidence/checks.json>)；[run_manifest](<赛道A-啤酒/output/research_v2/evidence/run_manifest.json>)保留包版本、命令、输入/源码指纹、公共来源和数值摘要。全部9份附件SHA256与既有审计一致；本核验脚本执行前后受保护v1、paper及附件指纹一致。此运行前后检查不冒充会话开始前的全仓库基线，由Lead另行核对。

最终又离线复跑一次exit=0：六个核心产物SHA256逐字节相同，261个参考字段键均唯一且非空；见[复跑检查](<赛道A-啤酒/output/research_v2/evidence/replay_checks.json>)。异常队列分解为2432条统计外栅栏、887条参考非正/缺失、73条主表缺失；字典156个字段的物理单位未声明，保持unknown。

**通过的是可重复的数据事实与边界检查，不是原始评分识别、外部泛化、因果或可酿造性证明。**
