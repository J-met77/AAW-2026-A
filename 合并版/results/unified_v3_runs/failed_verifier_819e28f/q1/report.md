# 统一 v3 Q1：内部稳健预测与分层构造

不是新数据、外部验证或显著性结论；不读取历史科学结果作为输入。外测分数不选择模型。

## 冻结候选，同折主指标

| 模型 | 宏 NRMSE |
|---|---:|
| Mean | 1.001589883 |
| JointET_leaf3 | 0.868127719 |
| IndividualET_leaf3 | 0.8594345754 |
| AsinhRidge_a10 | 1.161321547 |
| AsinhRidge_a100 | 0.9075143592 |
| AsinhRidge_a1000 | 0.8773978748 |
| WinsorRidge_a1000 | 0.8838649056 |
| AsinhJointET_leaf3 | 0.8674188181 |
| StyleMean | 0.9081656164 |
| Selector | 0.8649167624 |

每 inner train/outer train/proper 均独立重拟合稳健变换，再训练内median+indicator及X/Y StandardScaler。StyleMean仅诊断。
主指标使用各层训练角色总体SD，先逐目标RMSE/SD再宏平均；五外折等权平均。原尺度JointET_leaf3为本轮同折基线。
冻结内部工程屏障通过：False；不得称统计显著或替换已有科学验证。

## proper / cal 与 OOD
proper独立三折内选及拟合，区间中心来自它自身；cal仅用绝对残差精确阶次统计量定q。逐目标边际区间不保证同时/风格条件覆盖。
OODGuard仅拟合proper X。全测试逐行保留score/threshold/is_ood；all与accepted误差、coverage、acceptance_rate并列，不能因拒绝难样本宣称总体改善。
总体acceptance_rate=0.976。无监督支持筛查不是经新外部OOD样本验证的检测准确率。

## 等级是显式构造假设，不是原分恢复
监督层：processed连续预测/区间。构造层：仅用proper Y拟合midrank ECDF乘6，及训练quantile(.05,.5,.95)对应(0,3,6)的单调分段线性/尾部clip。重复knots合并并平均假设等级。
整数等级按floor(g+0.5)截到0–6。保存两构造的中心/端点/宽度/整数跨度、等级差和跳变率；OOD样本保留诊断构造，但delivery_grade为NA。
没有恢复原始0–6；未验证化学锚身份；旧14物理锚仅历史，不伪作本轮新验证。未监督A/F仍NA，单独模板说明缺失身份/监督，绝不补造标签。

## 审计与限制
roles/inner_roles/tuning/selection/fit_parameters完整记录角色、种子、训练内变换和学习参数；所有fit/predict警告局部审计并重发，非有限结果直接失败。
oof/intervals/fit_predictions保留原processed尺度与角色；构造等级表单独标明假设来源，不混入预测误差主表。
全样本部署内选只作描述，不建立无独立校准保留集的区间或新等级保证。
数据量/同源探索限制仍在；低支持/常数目标与选择性拒绝不可包装成新科学有效性。
