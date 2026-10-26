# Q1 v2：同批样本的冻结探索性再分析

## 主要实测结果

- 主结果为训练内选择器，不是按外测结果挑最好行。五外折选择：IndividualET, GroupedET, IndividualET, IndividualET, GroupedET。
- 选择器主指标（折均、外训练SD）=0.861376；旧全Y SD仅报告口径=0.863622；OOF RMSE=0.480869，宏R²=0.238311。
- 相对Mean主指标变化=-0.140214，相对JointET=-0.006752。全部正负结果均保留。
- 全250部署点模型：IndividualET，leaf=3。它的训练拟合不能作为泛化证据。

|Model|Primary fold macro-NRMSE|Legacy pooled macro-NRMSE|OOF RMSE|Macro R2|
|---|---:|---:|---:|---:|
|Mean|1.001590|1.003710|0.579396|-0.007439|
|JointET|0.868128|0.870516|0.486259|0.227657|
|GroupedET|0.864097|0.866579|0.483764|0.234867|
|IndividualET|0.859435|0.861355|0.479145|0.241369|
|ChemET|0.865410|0.867869|0.484783|0.232294|
|NoAggregateET|0.867963|0.870442|0.486306|0.228611|
|NestedSelector|0.861376|0.863622|0.480869|0.238311|
|LegacyExtraTrees|0.868128|0.870516|0.486259|0.227657|
|LegacyNestedSelector|0.868128|0.870516|0.486259|0.227657|

主指标为每外测目标RMSE/该外训练目标总体SD，再按50维及5折等权平均。旧全Y SD列只为对照，不参与选择。内层仍为内训练Y SD归一化负MSE；各外折3内折，候选、tie和leaf规则均按冻结协议。

## 目标分组、区间与角色

|Group|Primary macro-NRMSE|90% marginal coverage|Mean width|
|---|---:|---:|---:|
|Aroma|0.902971|0.8968|1.508501|
|Flavour|0.871606|0.8851|1.514210|
|taste_mouthfeel|0.717409|0.8825|1.493637|
|style_spice|0.922659|0.8930|1.300390|
|potential_defect|0.877531|0.8990|1.299451|

分组均精确保存于[target_groups.csv](<target_groups.csv>)，五组无重叠覆盖50维。potential_defect只是潜在、风格相关描述，不能解释成所有风格越低越好。区间模型与点模型分别内选，分组误差列为主200训练选择器而覆盖/宽度来自160proper/40cal校准器，二者中心不能混同。

90% split-conformal使用每外训练200中seed+1000+fold打乱的前160 proper和后40 cal；proper内重新选择六候选，不利用cal调参或重拟合。每目标k=ceil(41*.9)=37阶绝对残差，外测区间中心只来自该proper模型。总体单元边际覆盖=0.8910，并非50维同时覆盖，不能承诺每风格、缺失或OOD条件下90%。完整cal预测/残差/q及proper/cal/inner索引均落盘。

## 缺失、OOD与风格外推诊断

MCAR/MAR仅额外遮蔽原观测外测输入5/10/20%，三固定seed，不重训/重选。MAR保护ethanol锚，用外训练中位划分高低层，并以外训练高层比例校准3:1概率。实际率与每单元mask保存在CSV/NPZ中。跨seed误差条为固定seed的描述性SD，不是独立样本置信区间。

- MCAR 5%: 主指标 0.864678，seed SD 0.001346。
- MCAR 10%: 主指标 0.871136，seed SD 0.001111。
- MCAR 20%: 主指标 0.884713，seed SD 0.002654。
- MAR 5%: 主指标 0.863872，seed SD 0.000647。
- MAR 10%: 主指标 0.869668，seed SD 0.001557。
- MAR 20%: 主指标 0.878167，seed SD 0.003124。

OOD仅以外训练拟合median/IQR、标准化空间NN；IQR/1.349≤1e-12时回退训练SD，再为1。任一|robust-z|>5或NN距离大于训练LOO-NN95%即flag。不删除任何样本。此高维启发式不是支持域证明或概率，flag及未flag样本数量/误差均报告；若flag很多，说明该门限筛选能力有限，而非这些观测均化学无效。

- unflagged: n=5，折均宏NRMSE=0.650313。
- flagged: n=245，折均宏NRMSE=0.858166。

固定GroupKFold5按fine style整体留出，JointET leaf3：折均train-SD macroNRMSE=0.894281，pooled RMSE=0.502061，宏R²=0.185512。这是同批样本的新风格外推诊断，不是新生产商/批次外部独立验证，不加入主选择器。

## 化学特征与标尺边界

Chem只加3个预定义差：ethyl_hexanoate−ethyl_octanoate、ethyl_acetate−isopentyl_acetate、isoamyl_alcohol−isobutanol。两端经证据门禁均为log10且mg/L；正浓度时为log10浓度比，零替代处只能称正替代浓度比；不加交互、不猜aggregate恒等式。NoAggregate只去4个sum。所有中位数插补、缺失指示、X/Y缩放、组合特征及超参选择均在相关训练/proper训练分区内。

Y应称**原作者处理后感官响应**：逐品评员SD缩放和中心化再跨参与者平均，参与者不完全相同。内部Y StandardScaler仅为数值训练处理，不代表可以每属性μ/σ恢复原分。原始0–6仍不可识别，全部raw输出NA。不导出伪装原评分的代理等级。

来源：[原作者Trained panel方法](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/#Sec21)、[作者公开工作簿](https://zenodo.org/records/10653704)（2026-10-23证据调查）；公共S4与赛题同批，不是外部验证。

## API、复跑与审计

- 独立v2 API见[接口说明](<interface.md>)，不改v1。全250点模型和5个160/40校准器独立保存。interval API默认calibrator1，返回其自身中心，不把q套在full250中心。
- [role_membership.csv](<role_membership.csv>)记录原序、outer/inner/proper/cal/deployment角色；[tuning.csv](<tuning.csv>)保留全部内折分数；[selection.csv](<selection.csv>)保留所有候选选择。
- [predictions.npz](<predictions.npz>)、[fold_metrics.csv](<fold_metrics.csv>)、[per_target_metrics.csv](<per_target_metrics.csv>)与全部候选OOF CSV可机器重算。
- 协议SHA256=640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524，单线程/usr/bin/python3，主实验运行约512.53秒；源码/输入/环境/命令见[run_manifest.json](<run_manifest.json>)。

```bash
/usr/bin/python3 赛道A-啤酒/code/research_v2/q1_research.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/q1_validate.py
```

这是见过v1后对同250啤酒的本地冻结探索，不是注册确认性研究。不声称原分恢复、化学因果、所有维度高精度、规范盲品、新外部泛化或配方可酿造。
