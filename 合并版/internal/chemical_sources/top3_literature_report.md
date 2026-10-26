# 正式Top3的文献注释旁表（原科学表不改）

输入Top3 SHA256: `b5042afe93fe9a5ddbf18334718f5a8309e12bbc95fed606e53c049b49c93f2f`。

150行全部保留：exact_descriptor 4、family_only 3、unknown 143。这是有限保守描述核对，不是新显著性、因果或感官验证。

逐target三候选及限制见[target_literature_summary.csv](<target_literature_summary.csv>)；全部150对见[top3_literature_sidecar.csv](<top3_literature_sidecar.csv>)。

|target|分子|确切文献词|support等级|本target限定|
|---|---|---|---|---|
|A_hops_all|linalool|citrusy; floral|family_only|Section-level hop-aroma context; broad hoppy is not a molecule-specific target measurement. Linalool is not an ester; citrusy does not certify orange/coriander identity or a specific sensory intensity.|
|A_esters_all|isopentyl_acetate|apple; banana; fresh; fruity; sweet|family_only|Specific acetate-ester descriptor supports only broad ester-family plausibility. Banana is characteristic of some wheat beers, but neither banana nor isoamyl acetate proves a selected target association, universal liking, or concentration sufficiency.|
|A_esters_isoaa|isopentyl_acetate|apple; banana; fresh; fruity; sweet|exact_descriptor|Audited isoamyl/isopentyl synonym or explicit fruity descriptor; identity reference S05. Banana is characteristic of some wheat beers, but neither banana nor isoamyl acetate proves a selected target association, universal liking, or concentration sufficiency.|
|F_hops_all|linalool|citrusy; floral|family_only|Section-level hop-aroma context; broad hoppy is not a molecule-specific target measurement. Linalool is not an ester; citrusy does not certify orange/coriander identity or a specific sensory intensity.|
|F_esters_ethac|ethyl_acetate|alcoholic; fruity; solvent|exact_descriptor|Explicit ethyl-acetate attribute or fruity descriptor; not proof of target response/modality. At high concentrations the same paper describes nail-polish character; predictive importance is not a monotone improvement rule.|
|F_esters_isoaa|isopentyl_acetate|apple; banana; fresh; fruity; sweet|exact_descriptor|Audited isoamyl/isopentyl synonym or explicit fruity descriptor; identity reference S05. Banana is characteristic of some wheat beers, but neither banana nor isoamyl acetate proves a selected target association, universal liking, or concentration sufficiency.|
|X4vg|X4VG|clove; spicy|exact_descriptor|Explicit 4-VG identity or clove descriptor; other clove odorants remain possible. The sentence names both 4-VG and 4-vinylphenol; eugenol also smells of clove. Desirable wheat/witbeer character is not automatically a defect.|

其余43个target的三候选全部unknown（不能因字典中出现该分子的其他描述而升级）：

A_malt_all, A_malt_grain, A_malt_bread, A_malt_cara, A_malt_burn, A_hops_citrus, A_hops_tropical, A_hops_noble, A_hops_woody, A_esters_ethac, A_esters_flower, A_esters_fruity, F_malt_all, F_malt_grain, F_malt_bread, F_malt_cara, F_malt_burn, F_hops_citrus, F_hops_tropical, F_hops_noble, F_hops_woody, F_esters_all, F_esters_flower, F_esters_fruity, acidity, bitternes, sweetness, diacetyl, dms, metallic, stale_hops, t2n, orange, coriander, clove, lactic, acetic, barnyard, alcohol, aftertaste, body, co2, overall

四条exact涉及isoamyl acetate、ethyl acetate、4VG三个明确命名化合物属性的身份对应，并非当前样本的强度或因果实验证明。A/F模态不被文献词典认证。

原研究：DOI [10.1038/s41467-024-46346-0](<https://doi.org/10.1038/s41467-024-46346-0>)；补充综述：DOI [10.3390/foods14244287](<https://doi.org/10.3390/foods14244287>)。

待lead最终canonical重算后核对输入SHA；一致即可复用，不一致须重新投射新文件，不覆盖此前旁表。
