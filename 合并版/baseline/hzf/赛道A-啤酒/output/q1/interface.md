# Q1模型接口（Python 3.9）

## 快速调用

从仓库根目录运行，必须使用本机已安装依赖的`/usr/bin/python3`：

```python
import sys
import pandas as pd
sys.path.insert(0, '赛道A-啤酒/code')
from q1_interface import predict_profiles, proxy_grades

profiles = pd.read_csv('题目/初赛赛题/赛道A/附件/1.csv')
standardized = predict_profiles(profiles)
assert standardized.shape == (250, 50)
# 可选：仅作相对等级展示，绝不是原始0-6分。
relative_grade = proxy_grades(standardized)
```

[接口实现](<赛道A-啤酒/code/q1_interface.py>)默认从其相对位置加载[模型包](<赛道A-啤酒/output/q1/model.joblib>)，与调用进程当前目录无关；也可显式传`model_path`。只对可信本地joblib调用反序列化。

## 输入协议

`predict_profiles(frame, model_path=None)`：

- `frame`为pandas DataFrame，必须含附件1所有231个化学列，名称完全一致，顺序可以不同。
- 化学列顺序清单位于[运行摘要](<赛道A-啤酒/output/q1/run_summary.json>)的`feature_columns`，也存于joblib字典`features`。
- 数值**保留附件1的原始存储标度**。不要统一当浓度，不要将全部列取log，不要先做全数据插补或标准化。前37列存在log10关系；已校准GCMS子集含原量纲值，具体见[标度审计](<赛道A-啤酒/output/q1/chemical_scale_audit.csv>)。
- `np.nan`允许，由模型内部训练中位数插补并给出训练时存在的缺失指示。模型未在额外缺失的每种机制上训练；分布外NA不保证稳健。
- ±inf会拒绝；无法转成数值的内容会拒绝；缺少任一应有化学列会抛ValueError。若整列化学量不可获得，应先明确其未测量语义再用NaN列，而不是悄悄漏列。
- 元数据列如`beer`、`beer_id`、`tasting_category_fine`、`sample_id`、`target_style`均忽略，不进入预测；返回结果不自动复制元数据，由调用方按原index拼接。
- API按输入index保持行对应，无任何按风格或ID重排序。对真实附件跨表连接必须使用唯一`beer`；不要用附件4/7失去精度的`beer_id`。

## 返回协议

`predict_profiles`返回与输入同index的50列DataFrame。列名精确采用附件4：15个A_、15个F_、20个其他维度，完整顺序见运行摘要`target_columns`或joblib`targets`。

- 单位是附件4的连续标准化/中心化标签标度，不是原始评分、浓度或概率。
- 部署模型ExtraTrees：120树、min_samples_leaf=3、max_features=0.7、seed=20261023；包内含中位数插补、缺失指示、X标准化、Y标准化及回归器。
- 感官A/F acetaldehyde两个卡片字段没有监督标签，**API不虚构这两列**，见[未观测目标](<赛道A-啤酒/output/q1/unobserved_card_targets.csv>)。
- 对训练250款啤酒，API给出的是全数据拟合预测，不应用来估计泛化；评估及论文展示应优先读取[OOF表](<赛道A-啤酒/output/q1/predictions_oof_standardized.csv>)。

`proxy_grades(standardized_predictions, model_path=None)`返回同index的50列整数0..6。使用全250标签的midrank经验分布作为**新化学谱的参考人群**；它只是七档相对秩，不是真实0–6标度。已保存OOF七档则按各外训练折建立参考分布，避免泄漏。函数不会也不能实现真实反标准化；原始0–6评分不可识别。

## Q3联用

生成/迁移化学谱只要保留附件1全部231化学列及其存储标度，即可直接调用API。可将返回index与`sample_id/target_style`拼接形成画像。对远离原250样本分布的合成化学谱，树模型输出并不是物理可实现性、感官安全或原始评分的保证；Q3应结合自己的支持域、阈值和缺陷锁定审计说明风险。禁止把API预测反过来当作Q2的真实品评标签。

## summary协议

[目标映射表](<赛道A-啤酒/output/q1/target_mapping.csv>)中`summary_name`是原工作簿列名，`target`是API列名；3处别名为A_ester_fruity/F_ester_fruity/4vg。原summary中barnyard错误引用stale_hops的单元格，输出按语义对应barnyard；源工作簿没有改动。

[Excel汇总](<赛道A-啤酒/output/q1/summary_outputs.xlsx>)和各CSV同时提供标准化预测、人为七档、原始分NA。完整说明见[Q1报告](<赛道A-啤酒/output/q1/report.md>)。

## 检验

[验证记录](<赛道A-啤酒/output/q1/validation.json>)已核验API与落盘拟合预测一致、缺列正确拒绝、全部OOF数值有限、50目标映射及原始NA保持。环境：Python3.9.6 / scikit-learn1.6.1；跨scikit-learn版本加载joblib可能不兼容，建议原环境重跑[训练脚本](<赛道A-啤酒/code/q1_train.py>)。
