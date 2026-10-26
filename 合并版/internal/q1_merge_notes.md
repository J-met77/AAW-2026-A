# Q1 方法融合与执行记录

## 范围

本模块只拟合锚定映射，不重训连续预测器、不反序列化任何joblib。红队最新审阅基准为d4d76f6；不复制其旧MLE、全样本预处理或旧数值。固定连续结果来自本地hZF v2冻结快照。未改两条基线、官方附件或共享文件。

## 实现

- [q1_anchor.py](<联合研究/合并版/code/q1_anchor.py>)：独立接口`AnchorCalibrator.fit/transform/transform_intervals/serializable/from_serializable`；命令行主程序默认依赖项目相对目录`baseline/hzf`、`inputs`。
- [test_q1_anchor.py](<联合研究/合并版/code/test_q1_anchor.py>)：15项单测，包括锚点端值、单调有界、half-up、ECDF并列、常数回退、单位证据门、断链、区间自身中心、留出数据不进入拟锚、序列化无重拟合。
- [full_anchor.json](<联合研究/合并版/results/q1/full_anchor.json>)：部署用全250固定映射，单个payload可直接交给`AnchorCalibrator.from_serializable`。必须将待映射的50列连续预测按payload中的targets排序。
- [anchor_models.json](<联合研究/合并版/results/q1/anchor_models.json>)：同时保存chemical/ecdf变体、全250部署、五个outer200拟锚和五个proper160拟锚的参数、实际训练beer IDs和ECDF参照。

化学合同：`s=clip(1+5*(a+b*zhat)/ln(10),0,6)`；OAV=1和10锚连续分1和6。低于1仍按logOAV线性延拓，OAV达到`10**(-1/5)`时截为0；整数固定`floor(s+.5)`，不用banker's rounding。六条整数跃迁边界由s=.5,1.5,...,5.5导出，不能将它们与OAV1/10两个连续锚点混称。

统计回退是透明ECDF：`6*(#less+.5*#equal)/n_train`。并列不打散，常数训练响应在自身值处给3、两端外推0/6；这是相对位置的可视化代理，绝不声称零感知或主导强度已被识别。

本地原生单位证据来自冻结的scale/threshold audit，逐项与官方阈值工作表对账，未知stored scale、单位/阈值缺失或校准不一致的候选均不接化学锚。clove采用X4VG语义候选；不使用未知单位limonene或旧稿补阈。麦芽/酒花/酵母origin家族的max-OAV仅是工作代理，不是已验证的混合感知方程；回退可能很多，不能沿用旧25/25分配。

## 防泄漏与角色

1. 已保存的OOF连续预测仅与对应outer200拟合的锚映射配对；不重训、不拿本折真响应调整锚。
2. 保存的split-conformal区间中心来自各自proper模型；映射仅在同proper160拟合，不用cal40或outer-test50。逐折把区间上下端距与冻结校准q对账。
3. 全250拟合值的全250锚仅作部署/填表；与OOF表、proper区间表分别交付，不混称独立效度。
4. 源输入执行前后SHA256不变；不读取dirty calibrator4或其他joblib。

## 重算数字

- 全250：14维正向化学锚、36维ECDF回退；整数常数维1。
- outer200五折化学维数：14、14、13、15、14。
- proper160五折化学维数：14、15、13、15、15。
- 构造区间整数端点中位宽：5级；这是新结果，不能抄旧B的2级。
- 化学接入相对纯ECDF变体，fitted/OOF等级单元变动占比0.23280/0.22832，平均连续代理分绝对差0.546816/0.571999。它们是方案敏感性，不是改善率。

这些数字见[manifest.json](<联合研究/合并版/results/q1/manifest.json>)、[参数表](<联合研究/合并版/results/q1/anchor_parameters.csv>)和[敏感性表](<联合研究/合并版/results/q1/chemical_vs_ecdf_sensitivity.csv>)。

## 交付语义

- 五组processed-response表、代理连续分表、代理整数表分别保留fitted、OOF、interval_center/lower/upper角色。
- [全250构造等级机读表](<联合研究/合并版/results/q1/all250_fitted_constructed_grades.csv>)与[全250工作簿](<联合研究/合并版/results/q1/all250_构造等级_原始评分NA.xlsx>)是部署演示，不是评分真值。
- [Beer1–12官方模板覆盖层](<联合研究/合并版/results/q1/Beer1-12_模型等级_官方模板.xlsx>)按真实beer IDs 1–12而非原CSV前12行选样。50维为静态独立预测分；子项不冒充原协议“出现则继承父项强度”的勾选响应，已在卡头和显示格注释说明这个模型展示偏离。主表与卡片显示值逐格自检。
- 协议卡独有A/F_acetaldehyde两维没有训练目标，保持空白，不用纯浓度估计伪造感官标签；杂散格AG62和Comments格AG94不填。
- [原始0–6不可识别表](<联合研究/合并版/results/q1/original_raw_0_6_UNIDENTIFIABLE.csv>)保留NA；工作簿另有原始评分空白页。

## 测试与复现

从合并版目录执行：

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest discover -s code -p test_q1_anchor.py
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 code/q1_anchor.py
```

首轮明确指定本地官方附件：

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 code/q1_anchor.py \
  --baseline-root baseline/hzf \
  --data-dir /Users/b612-lp/Documents/mathorcup/2026初赛/题目/初赛赛题/赛道A/附件 \
  --output-dir results/q1
```

单测15/15通过；程序内保存物重读验证核验五组250×53表、固定round规则、10组fit/holdout互斥及样本数、原始NA及工作簿行数/空白。详见[validation.json](<联合研究/合并版/results/q1/validation.json>)和[自动报告](<联合研究/合并版/results/q1/report.md>)。

## 仍不能宣称

原始评分无真值，不能报告等级准确率或原始等级覆盖率；ECDF并非绝对强度标定。固定proper映射下对g_proper(Z)的区间解释不等于未知原始量表覆盖，且未自动包括所有锚定假设/选择不确定性。正替代值不等于实测检出，阈值不等于LOD/LOQ。全部250样本与重复划分已被研究，OOF不是新取得的独立数据。没有用跨协议R²换算43%改进。
