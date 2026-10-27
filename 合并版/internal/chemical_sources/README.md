# Q2公开文献描述台账（注释旁路，不改科学输出）

## 范围和已核验内容

本目录只读公开科研文献、静态身份schema；不搜索竞赛解法、不上传/外发赛题或原始数据、不联系作者、不导入任何历史模型结果。科学源码已冻结，原科学表的 `source_status=unknown` 保持原样。文献注释不参与选择、训练、BH或priority screen。

- [证据台账](<source_ledger.json>)：7个来源条目、20个带原文短引和章节定位的claim，另有身份与因果边界；不可获取来源单独标记，绝不算已核证。
- [217身份静态registry](<compound_registry.csv>)：完全保持原分子顺序；17个分子有exact_descriptor文本支持、4个仅family_only，196个没有本轮已读文本描述支持，仍unknown。这是有限检索覆盖，不是核证率目标。
- [保守投射脚本](<project_top3.py>)、[合成测试](<test_project_top3.py>)：只允许本目录内新文件写入；不覆盖已有文件；不修改输入Top3；无模糊匹配、无按排名/统计结果升级证据。实体归一化只用明确映射，例如isopentyl acetate=isoamyl acetate；phenethyl acetate≠ethyl phenylacetate，geraniol≠citronellol。

## 逐词、逐分子的等级

下表的等级只表示“文献明确出现的化合物—气味词”，**不是当前150对关系的因果/感官/来源认证**。当其投射到一个不匹配的目标时，旁表仍为unknown；例如DMS→overall、t2n→stale_hops、acetaldehyde→orange不因分子已有词典条目而升级。

|本地分子身份|已读文献中的描述词|分子描述等级|证据ID与定位|
|---|---|---|---|
|DMS|sweetcorn; cooked vegetable; baked bean; tinned tomato|exact_descriptor|L07，综述2.7|
|X2.3.butanedione（diacetyl）|buttery; butterscotch|exact_descriptor|L06，综述2.4，原文明确同义词|
|X4VG|clove; spicy|exact_descriptor|L08，综述2.21；NIST S07核对身份|
|X.E..2.nonenal（E/trans-2-nonenal）|cardboard; papery; cucumber|exact_descriptor|L09，综述2.16；NIST S06核对E/trans，不合并cis|
|acetaldehyde|green apple; unripe apple|exact_descriptor|L05，综述2.1；冻结50目标无此专名目标，不凭apple映射orange|
|ethyl_acetate|fruity; solvent; alcoholic|exact_descriptor|L01，原研究Results/Model dissection…|
|isopentyl_acetate（isoamyl acetate）|fruity; banana; sweet; fresh; apple|exact_descriptor|L10，综述2.8；NIST S05核对同义词|
|linalool|floral; citrusy|exact_descriptor|L11，综述2.10；是terpenoid而非ester|
|phenethyl_acetate|rose; floral; fruity; sweet; honey|exact_descriptor|L02原研究、L12综述2.8；原研究明确举其floral弱相关反例|
|geraniol|citrus; floral; rose|exact_descriptor|L03，原研究Results/Extensive analysis…；可能来自香辛料而非hops|
|citronellol|citrus; floral; rose|exact_descriptor|L03，同上；身份仍与geraniol分开|
|ethyl_hexanoate|apple; fruity; aniseed|exact_descriptor|L13，综述2.8|
|ethyl_octanoate|sweet; fruity; apple|exact_descriptor|L14，综述2.8；高水平可为solvent-like|
|phenethyl_alcohol|sweet; rose-like|exact_descriptor|L16，综述2.2；不是phenethyl acetate|
|eugenol|clove; sweet; floral; rose; fatty; smoky; fish|exact_descriptor（食物一般语境）|L17，综述2.21；啤酒基质强度未核验|
|acetic_acid.g.L.|sour; vinegary; pungent|exact_descriptor|L18，综述2.20|
|lactic_acid.mg.L.|tart|exact_descriptor|L04，原研究Results/Model dissection…|
|ethyl_decanoate|fruity（原研究为possibly措辞）|family_only|L19，原研究Results/Tasting panel…，保留其推测限定|
|isoamyl_alcohol; isobutanol; X1.propanol|higher-alcohol群组的alcoholic/solvent-like|family_only|L20，综述2.19，群组性而非逐分子效应|
|其余196身份|未取得本轮可核对的逐分子描述支持|unknown|全部保留；有化学身份不等于有当前目标证据|

## 原始研究/补充优先，访问失败不冒充读取

1. 已读[2024 Nature Communications原研究全文](<https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/>)，DOI [10.1038/s41467-024-46346-0](<https://doi.org/10.1038/s41467-024-46346-0>)。引用原文的具体Results/Discussion段落，不把其GBR/SHAP排名作为本研究学习输入。
2. 已读[Zenodo10653704记录](<https://zenodo.org/records/10653704>)及[文件元数据API](<https://zenodo.org/api/records/10653704>)，确认其补充工作簿名称/大小/仓库MD5。**工作簿内容未成功fetch**，因此不据其搜索摘要核证任何词。
3. 原研究Supplementary Table S1的[PMC补充PDF链接](<https://pmc.ncbi.nlm.nih.gov/articles/instance/10966102/bin/41467_2024_46346_MOESM1_ESM.pdf>)与出版商PDF fetch失败，直接只读下载也TLS失败；只有搜索片段，没有取得可用全文，不计证据。没有下载/使用任何公开模型pickle。
4. 指定分子的补充描述来自已读[2025综述全文](<https://www.mdpi.com/2304-8158/14/24/4287>)，DOI [10.3390/foods14244287](<https://doi.org/10.3390/foods14244287>)。明确标为综述而非原始干预证据，不搬用其阈值/浓度到本数据。
5. 身份核对仅用已读NIST页面：[isoamyl/isopentyl acetate](<https://webbook.nist.gov/cgi/cbook.cgi?ID=C123922&Units=SI>)、[E/trans-2-nonenal](<https://webbook.nist.gov/cgi/cbook.cgi?ID=C18829566&Units=SI>)、[4-vinylguaiacol](<https://webbook.nist.gov/cgi/cbook.cgi?ID=C7786610&Units=SI>)。NIST同义词不是风味实验证据。

访问日期：2026-10-27（Asia/Shanghai）。所有原文短引按来源控制在200词以内；精确URL、章节、支持等级、反例/限制均在台账。

## 等级与投射规则

- `exact_descriptor`：已读原文明确分子及描述词，或明确命名的单一化合物目标与审定身份相同。并不声称其模态（A/F）、当前啤酒中的强度、OAV、物理来源或因果已验证。
- `family_only`：只有更宽泛家族/群组支持；例如linalool的floral不升级成“酯类物质已核证”，citronellol的citrus不证明其为hops独有来源。
- `unknown`：没有显式、已读、逐对映射。不能由分子名后缀、排名、BH、共表达组或搜索摘要升级。不支持的overall/body/aftertaste/精细目标全部保留。

当前原数据研究本身明确说混合物加标实验不能验证单个化合物的效应；相关预测物可能不是真正因果物。DMS/diacetyl/4VG等在部分风格、浓度下可为所需特征；不称一律缺陷。所有 `sample_origin_verified`、`causal_evidence_for_current_pair`、`modality_intensity_verified` 都为false。

## 合成测试和正式旁表投射

```bash
python3 -B -m unittest discover -s 合并版/internal/chemical_sources -p 'test_project_top3.py' -v
```

静态registry已生成。2026-10-27收到lead明确可读通知后，已用 `pandas.read_csv(float_precision='round_trip')` 完整读取150行Top3，并产出[150行旁表](<top3_literature_sidecar.csv>)、[哈希manifest](<top3_literature_sidecar.manifest.json>)、[逐target限制](<target_literature_summary.csv>)和[7对支持明细报告](<top3_literature_report.md>)。输入SHA256为 `b5042afe93fe9a5ddbf18334718f5a8309e12bbc95fed606e53c049b49c93f2f`；4对exact_descriptor、3对family_only、143对unknown全部保留。lead后续canonical重算若SHA一致可复用；不同则另选新路径重新投射。执行说明：

```bash
python3 -B 合并版/internal/chemical_sources/project_top3.py \
  --top3 合并版/results/unified_v3/q2/top3.csv \
  --output 合并版/internal/chemical_sources/top3_literature_sidecar.csv
```

脚本强制保留150行原顺序与target/feature键；生成独立旁表和输入SHA256/ledger/script哈希manifest，原科学unknown列只读记录、不改写。若该输出已存在，须选择新的旁表路径，禁止覆盖。
