# Q1 冻结协议内部重训

本轮仅使用原始数据和冻结协议；未读历史科学结果。它是同一批已探索样本的内部探索性重训，不是显著性检验或外部验证。

## 本轮同折基线比较

| 模型 | 五外折宏 NRMSE 均值 |
|---|---:|
| Mean | 1.001589883 |
| Ridge_a1 | 12.77711758 |
| Ridge_a10 | 6.269938127 |
| Ridge_a100 | 3.254347202 |
| JointET_leaf3 | 0.868127719 |
| JointET_leaf8 | 0.8782271997 |
| IndividualET_leaf3 | 0.8594345754 |
| StyleMean | 0.9081656164 |
| Selector | 0.8651964606 |

StyleMean 仅诊断，未进入 selector。各候选与 Selector 均在本轮相同五外折测试。
主指标先对目标取 RMSE/对应外训练集总体 SD 的宏均值，再等权平均五折；内层对应各 inner train SD，非验证集或全样本 SD。
训练内 median+缺失指示器、X/target StandardScaler；常数/近常数指标 SD 以 1e-12 截底。

## 冻结工程屏障

通过：**False**；本轮 Selector 相对本轮 JointET_leaf3 改善=0.003376528896327374，较好折数=2，最差折相对退化=0.004861842857556361。
仅为预先冻结的内部工程筛查，不表示显著，不替换现有交付。完整门槛和逐项判断见 summary.json。

## 区间与部署

每外折 proper 独立重新内选并拟合；cal 仅用于绝对残差的 ceil((n_cal+1)*(1-alpha)) 阶次统计量。区间中心来自该 proper 模型，而非全外训练 Selector。
逐目标边际区间，不声称 50 目标同时覆盖或风格条件覆盖；coverage 与宽度均保存为逐折逐目标/风格诊断。
全 250 行部署描述另做内选，选择 IndividualET_leaf3；全样本拟合输出不是泛化估计，未构造全样本部署区间。
部署学习参数审计与全样本拟合预测已保存；本里程碑不打包可加载模型，后续Q3接入另审。

## 审计与限制

roles/inner_roles 保存 beer ID、行索引及角色；tuning 保存每 inner fold/target 的训练 SD、RMSE、NRMSE 和宏分数；selection 保存种子及全部候选均分。
oof、fold/target/style_metrics、intervals/interval_metrics、fit_predictions、fit_parameters、warnings 保存预测、训练内拟合输出和学习参数。
fit/predict 警告按操作记录并重新发出，未全局吞掉；非有限输入响应、预测、分数和区间直接失败。本轮警告数：0。
proper 内选种子=outer_seed+inner_seed_offset+fold+100000；其他内选=outer_seed+inner_seed_offset+fold（全样本描述 fold=0）。
同批样本已被探索；随机酒样划分不等于跨生产商、时间或新风格验证；常数目标截底可能放大误差。

## Deferred

- new anchor/interval adaptation and OOD rejection
- Q3 gate recalibration and hierarchical generation
- risk-constrained migration
- new real samples and blind sensory/intervention validation
- replacement of manuscript/delivery after separate acceptance
- No new grade/anchor or new OOD method is introduced.
