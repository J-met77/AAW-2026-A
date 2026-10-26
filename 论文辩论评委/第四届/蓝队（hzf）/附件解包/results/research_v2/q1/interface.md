# Q1 v2 独立接口

使用 `/usr/bin/python3` (3.9)，不要安装新包。模型只对可信本地 joblib 文件加载；自定义类型定义于[可导入模型模块](<../../../code/research_v2/q1_models.py>)，不是 `__main__` 临时类型。

```python
import sys
import pandas as pd
sys.path.insert(0, '赛道A-啤酒/code/research_v2')
from q1_interface_v2 import predict_profiles, predict_intervals, diagnose_ood
chem = pd.read_csv('题目/初赛赛题/赛道A/附件/1.csv')
point = predict_profiles(chem)             # 全250拟合模型；不是OOF
bands = predict_intervals(chem, calibrator_id=1)
center = bands['center']                    # 此proper160模型自己的中心
lower, upper = bands['lower'], bands['upper']
ood = bands['ood']
point_ood = diagnose_ood(chem)               # 全250点模型自己的训练参考
```

## 输入与返回

- `frame` 必须含附件1全部231个化学列，列顺序可变；保留附件1**存储标度**，不统一指数化或取log。可带任何元数据，但不会作为预测特征。
- `np.nan`允许，由对应模型自己的训练中位数和训练时缺失指示处理。缺列、非数值、±inf拒绝。NaN稳健性不等于任意缺失机制保证。
- 所有50维返回表保持输入index，列序与附件4完全相同；`beer`只用于外部连接，不能改用附件4舍入的`beer_id`。
- 单位是**原作者处理后感官响应**，不是原始0–6。逐品评员缩放/中心化再平均不能用每属性μ/σ反推原分。接口不虚构A/F acetaldehyde未观测标签，也不导出冒充原评分的七档等级。

## 不同角色绝不能混同

`predict_profiles(frame, model_path=None)` 默认加载[全250点模型](<point_model.joblib>)，用于新输入的点预测。训练250行的返回值是fitted，不能报作泛化。默认不带预测区间。

`predict_intervals(frame, calibrator_id=1, model_dir=None)`只允许1至5的固定校准器。每个校准器用其外训练200中的160 proper选择并拟合、40 cal只校准，另外50外测不用来选择/校准。默认1是固定接口约定，不按coverage挑。返回：

- `center/lower/upper`：此proper模型自己的点中心及90%每目标边际区间。
- `ood`：以此proper训练集拟合的稳健z/NN参考诊断。
- `metadata`：calibrator_id、alpha、candidate、leaf、proper/cal样本量、协议SHA256与标尺。

**绝不能用full250点模型中心替换返回center后仍沿用q。** 五个校准器不是五个独立数据集，不能平均区间后声称有相同覆盖保证。90%是交换性假设下单目标边际校准，不是50维同时覆盖，不自动覆盖OOD、风格变化或额外缺失。

`diagnose_ood(frame, model_path=None)`返回对应模型参考的max robust-z、越界列数、NN距离/门限、两种flag及union flag。它是描述性风险标志，不是化学有效性、安全性或预测可靠概率；不自动拒绝/删除样本。

## 数值复核

[完整实验入口](<../../../code/research_v2/q1_research.py>)、[独立数值复核](<../../../code/research_v2/q1_validate.py>)、[主报告](<report.md>)、[机器验证记录](<validation.json>)。

此v2不修改v1默认接口和模型；Q3不依赖此v2升级。输入范围、缺失/OOD标记与校准器角色必须在调用方报告中保留。
