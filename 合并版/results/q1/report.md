# Q1：冻结连续预测之上的训练内单调构造等级

**这是新映射结果，不是原始0–6评分反演，不是等级精度/覆盖率验证。**

## 协议
- 连续预测不重训：复用冻结嵌套选择器的全250拟合值、外折OOF值及proper模型各自中心区间。
- 化学锚只接单位/存储变换/阈值有本地审计证据且校准无不一致的候选；未知单位和旧文献补阈不硬接。
- 训练内相关ρ≥0.1且logOAV=a+bZ的b>0才接化学锚，否则按训练响应的中位秩ECDF回退。
- 连续分s=clip(1+5*(a+bZhat)/ln10,0,6)：OAV1/10分别锚连续分1/6；阈下按logOAV线性延拓，到10**(-1/5)截为0。
- 整数等级固定floor(s+0.5)。ECDF为6*(小于数+并列数/2)/n，仅为相对分位代理；其0和6绝不是感知不存在/主导的实证判定。
- 原始评分不可识别，机读NA及工作簿空白原样保留。

## 新算结果（不是旧B数字）

|拟锚角色|折|化学维数|
|---|---:|---:|
|fitted_full250|0|14|
|interval_proper160|1|14|
|interval_proper160|2|15|
|interval_proper160|3|13|
|interval_proper160|4|15|
|interval_proper160|5|15|
|oof_outer200|1|14|
|oof_outer200|2|14|
|oof_outer200|3|13|
|oof_outer200|4|15|
|oof_outer200|5|14|

- 全250构造等级的常数维数：1。
- proper中心映射区间的整数端点中位宽：5.0级；这是构造代理区间宽度，不称原始等级覆盖率。
- 化学接入相对于纯ECDF变体的等级变动单元占比：fitted 0.23280，OOF 0.22832；这是方案敏感性，不是改进率。

## 使用边界
- 外折映射仅拟合对应200训练样本；区间映射仅拟合proper160，不用cal40或test；区间中心始终是其自身proper模型中心。
- 只有固定映射g_proper(Z)在相关假设下可讨论继承的processed-response边际覆盖；不能变成未知原始量表的覆盖保证，亦未量化锚定假设/模型选择的全部不确定性。
- origin家族max-OAV是显式工作代理，不是已验证的混合感知方程。Clove采用X4VG语义候选，不使用未知单位的limonene。
- 阈值不等于分析检出限；10**x包含正替代值，不能把它重新命名为检出浓度。
- Beer1–12卡片按真实beer ID1–12取样，不是CSV前12行。子项显示独立模型分值，静态覆盖原始父强度继承公式，明确标注为模型展示覆盖层。
- 卡上乙醛A/F两维没有4.csv训练目标，保持空白；AG62/AG94杂散/Comments非维度不填。
- 未读取任何joblib，未读取dirty calibrator4。所有输入运行前后SHA256相同。

## 复现
```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s code -p test_q1_anchor.py
PYTHONDONTWRITEBYTECODE=1 python3 code/q1_anchor.py
```
默认依赖baseline/hzf和inputs目录；均相对项目位置解析。实际输入哈希和来源路径见manifest。
