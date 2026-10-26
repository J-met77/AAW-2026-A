# task10：出版社与原作者公开路径有限补查

日期：**2026-10-23**。结论：**本次新增范围仍未识别可恢复250×50原始0–6的逐taster数据/参数，也未识别五计算属性的完整公式；不要求改动已验收门禁或冻结协议。** 这是有限检索结论，不是“任何地方均不存在”。没有联系主办方/作者，没有上传私有数据，没有读取竞赛现成解法，没有执行作者代码或pickle。

## 一、补查的准确范围与发现

### 1. 出版社 Source Data：不是新训练样本或新原始评分锚

来源：[Nature原文](https://www.nature.com/articles/s41467-024-46346-0)的 Source Data 链接，[直接工作簿](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-024-46346-0/MediaObjects/41467_2024_46346_MOESM12_ESM.xlsx)，访问2026-10-23。

- 5,210,112字节，SHA256=`d883e83c862fd14b487375ddfbabd6260a4aafb6983460402d6f02f7be915d0e`；共23张sheet。原作者Zenodo工作簿为29张sheet，文件字节不同。
- S1、S4、S7、Calibrated chemical dataset与已检查作者版本逐beer数值、缺失掩码、字段、风格完全一致，最大数值差**0**。
- 相比作者工作簿，仅多 `Figure 5B data for plot`（27×8）和空白 `Sheet2`（0×0）。前者字段为SetName、CleanName、y_position、pval、annotation、Control、Spiked、Style，是加标实验图示的聚合比例/p值，**不是250×50逐品评员原始记录**。
- 已扫描所有sheet文本/公式，未建立新的逐taster参数或五项组成公式证据。详见[出版社—作者数值比对](<赛道A-啤酒/output/research_v2/evidence/additional_search/publisher_vs_author_source.json>)和[完整工作簿清单](<赛道A-啤酒/output/research_v2/evidence/additional_search/publisher_workbook_inventory.json>)。

### 2. 出版社原始评分卡：与竞赛空白模板逐字节相同

来源：[Supplementary Data 3](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-024-46346-0/MediaObjects/41467_2024_46346_MOESM6_ESM.xlsx)，访问2026-10-23；定位beer_1..beer_12及summary。

SHA256与官方评分卡完全相同；12卡公式引用的评分选择格均空，summary的600个评分缓存均0。这是公开模板而不是新增原始分锚。见[模板锚核验](<赛道A-啤酒/output/research_v2/evidence/additional_search/publisher_scorecard_anchor_check.json>)。

### 3. 出版社补充PDF：64页可提取文本的有限检查

均访问2026-10-23；逐页文本和关键词定位保存在本目录，原始URL及页数见[PDF清单](<赛道A-啤酒/output/research_v2/evidence/additional_search/pdf_inventory.json>)，定位上下文见[逐页检索证据](<赛道A-啤酒/output/research_v2/evidence/additional_search/pdf_processing_keyword_hits.json>)。

- [Supplementary Information](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-024-46346-0/MediaObjects/41467_2024_46346_MOESM1_ESM.pdf)：33页，包含补充图和表。第10页出现Caloric value的分类/检测方法标签，**不是热量组成公式或权重**；不能由表中GC-MS标签推翻正文“计算属性”定义，更不能当公式证据。其他formula命中是质谱软件参考文献，不是五项计算关系。
- [Peer Review File](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-024-46346-0/MediaObjects/41467_2024_46346_MOESM2_ESM.pdf)：26页；相关关键词命中属于评价/讨论语境，未定位出逐taster原分、其标准化参数或五项公式。未将原作者实验或评审表述当本队新增验证。
- [Description of Additional Supplementary Files](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-024-46346-0/MediaObjects/41467_2024_46346_MOESM3_ESM.pdf)：第1页，明确Data 3为tasting sheet、Data 4为250啤酒sensory analysis results，Data 7是文本挖掘结果；未列逐taster原始分文件。
- [Reporting Summary](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-024-46346-0/MediaObjects/41467_2024_46346_MOESM11_ESM.pdf)：4页；第2页再次明确不同panelist结果被平均、RateBeer数值评分受限。没有给各品评员标准化参数。

限制：用pypdf检查可提取文本并人工阅读关键命中；**未对每幅内嵌图片做穷尽OCR**。

### 4. 原作者全部公开文本代码：只发现已经处理的数据入口

来源：[Zenodo 10653704](https://zenodo.org/records/10653704)，访问2026-10-23；检查其公开提供的9个文本/代码文件（README、3个Rmd、2个py、3个ipynb），不下载/反序列化模型pickle，不执行任何作者代码。所有9文件MD5与作者清单一致，3份已取得的Rmd和README只读复用原缓存。

[Machine learning models transcript](https://zenodo.org/api/records/10653704/files/Machine%20learning%20models%20transcript.py/content)第73–79行只读取已处理S1/S4；第87–93行只对X用训练集StandardScaler，Y缩放语句是注释。**这些是建模尺度代码，不是原始per-taster标准化代码/参数，不能用于恢复原始分。** 其他脚本同样使用预处理表和本地导出CSV。

[原始感官QC脚本](https://zenodo.org/api/records/10653704/files/Sensory%20data%20quality%20control%20-%20ANOVA%20on%20repeated%20samples.Rmd/content)第22–26行引用的原始感官CSV与名称映射，仍不在这个公开文件列表内。全部文本代码共63条数据路径检索命中；五项名称的直接构造赋值候选为0。**0只是预定检索式的结果，不构成数学或全网不存在证明**，同时人工复核了入口及命中上下文，未认定新公式。见[作者数据路径](<赛道A-啤酒/output/research_v2/evidence/additional_search/author_data_paths.json>)、[处理线索](<赛道A-啤酒/output/research_v2/evidence/additional_search/author_processing_keyword_hits.json>)。

### 5. 同concept Zenodo版本：2条可见记录，旧版受限

来源：[版本API](https://zenodo.org/api/records/10653704/versions)，访问2026-10-23；定位hits.total=2及每记录access_right/files。

- **10653704**：open，12个公开文件条目；其中9文本代码已检查，1工作簿已在task1检查，2模型pickle不读取。
- **10441669**：restricted，当前公开API不提供文件条目。未申请权限，未尝试绕过，不能判断受限文件内容。

此“2条”是当前API可见记录数，不推断从未有其他未公开修订。见[版本范围](<赛道A-啤酒/output/research_v2/evidence/additional_search/zenodo_version_scope.json>)。额外两次限定检索（原始CSV确切文件名、论文题名+GitHub+data）的返回范围内未定位新原作者原始表仓库；未打开无关品评数据集或竞赛解法。见[检索与失败记录](<赛道A-啤酒/output/research_v2/evidence/additional_search/search_log.json>)。

## 二、保留的门禁与未解决事项

新增材料不改变：原始0–6、逐taster标准化参数/参与对应仍未识别；五计算属性组成/权重/单位/运算顺序仍未识别；已有数据不是外部新样本。当前研究仍只允许处理后感官指标和明确命名的代理等级，不以猜测公式施加硬恒等。

本结论不覆盖所有作者账号、未链接仓库、受限旧版或所有PDF图片的OCR。后续若得到可验证新锚，应另立证据变更与评价协议，不静默改动既冻结研究。

## 三、实测与复跑

```bash
/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_extra_fetch.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_extra_audit.py
```

[获取脚本](<赛道A-啤酒/code/research_v2/evidence_extra_fetch.py>)实跑exit=0，17条记录全部成功（含4条只读复用task1缓存）。[离线核验脚本](<赛道A-啤酒/code/research_v2/evidence_extra_audit.py>)首次因真正空白Sheet2触发openpyxl表头读取异常exit=1，已修为安全处理空sheet；随后重跑exit=0，**5/5检查通过**。这是解析兼容修复，没有改变科学判定。

[extra_run_manifest](<赛道A-啤酒/output/research_v2/evidence/additional_search/extra_run_manifest.json>)记录源码及原证据/协议指纹，确认全部既有task1根级产物与冻结protocol执行前后完全不变。未重跑task1。原始来源URL、日期、字节数、MD5、SHA256均在[新增下载清单](<赛道A-啤酒/output/research_v2/evidence/additional_search/download_manifest.json>)；所有本次写入仅位于additional_search或evidence_extra*作用域。
