# v2 独立代码审阅记录

审阅者：独立 AI 审计成员 audit；不是人工实验、盲品或人工审阅声明。仅在审计作用域写入，未修改作者模型、v1、附件或 paper。计算检查以本目录的实际逐项 JSON 和运行记录为准；此记录不取代执行。

## 已完整只读审阅的核心路径

- [冻结协议](/Users/b612-lp/Documents/mathorcup/2026初赛/赛道A-啤酒/code/research_v2/protocol.json)：六 Q1 候选、Q2 分层/普通各 200、十 Q3 配置、64 迁移候选及固定选择规则。
- [Q1 模型](/Users/b612-lp/Documents/mathorcup/2026初赛/赛道A-啤酒/code/research_v2/q1_models.py#L79-L107)、[实验](/Users/b612-lp/Documents/mathorcup/2026初赛/赛道A-啤酒/code/research_v2/q1_research.py)、[API](/Users/b612-lp/Documents/mathorcup/2026初赛/赛道A-啤酒/code/research_v2/q1_interface_v2.py)：列选择、训练内插补/指示、log 差、X/Y 缩放及分组森林；内选只接收传入训练索引；proper160 的模型不以 cal40 重拟合。全250点模型与区间中心分开；API 默认校准器1，没有按覆盖择优。OOD 与额外缺失遮蔽均不删除外测样本。
- [Q2 实验](/Users/b612-lp/Documents/mathorcup/2026初赛/赛道A-啤酒/code/research_v2/q2_research.py)：217 候选分类沿 v1；每重采样重新插补、秩、风格残差化、岭及分组。两方法平均名次用全候选及原列序 tie；普通 pairs 是敏感性。全 X 参考组是描述性/transductive 集合，并不是训练折内组选择算法。置换森林的插补与 Y 标度在训练内；单例组复用单列置换；未强制 derangement、重试或抹去负影响。
- [Q3 实验](/Users/b612-lp/Documents/mathorcup/2026初赛/赛道A-啤酒/code/research_v2/q3_research.py)、[附加诊断](/Users/b612-lp/Documents/mathorcup/2026初赛/赛道A-啤酒/code/research_v2/q3_diagnostics.py)：A 生成器与 B 评价变换/分类器分开，C 不择优。十配置与种子固定；匹配 ED 的自距离含对角项，20 MC 不是额外实样本。主迁移固定 main，先按 A 空间目标与预算选择，再在 B 打分；没有让 B 分类概率反馈到 Pareto/选择。源 NA/双阈值未知及支持域冲突保留。未把非收敛迭代点称全局最优；3 个 solver 事件未隐藏，2 个在有限候选 Pareto、0 个被选。
- [来源核验](/Users/b612-lp/Documents/mathorcup/2026初赛/赛道A-啤酒/code/research_v2/evidence_audit.py)、[有限补查](/Users/b612-lp/Documents/mathorcup/2026初赛/赛道A-啤酒/code/research_v2/evidence_extra_audit.py)：只读指定公共原研究，不执行原作者 Rmd；beer 是连接键；校准不一致和 unknown 不静默补造。原作者工作簿与出版社 Source Data 仍是同批数据。有限检索未找到原始分/公式，不声称公开来源中普遍不存在。

## 执行审计的独立性

Q1 使用可信本地保存模型重放全部已存预测，并从原数据重算拟合状态、角色、选择运算、37阶校准、90种遮蔽和 OOD。未调用作者评分或验证函数；未再次完整拟合全部330个嵌套候选，报告明确此范围。

Q2 独立实现秩/风格投影/岭/排序与聚类，重拟合全部400轮及五折森林，重建所有源行映射/列组影响。Q3 不导入作者生成器，独立拟合 A/B 变换、十配置与全部生成块；独立计算 ED/复制/相关、全部迁移目标/约束/Pareto/预算，另以 NumPy、einsum、scipy BLAS 三后端逐次核对乘法，并以显式收缩和 dual Ridge 核对数值。

不因计算门禁通过就解除原始评分、因果、外部泛化、缺源缺阈值、硬组成公式及酿造/真实感官可行性的现实门禁。此前独立审计器漏 import 与作者改源码期间的哈希不符已保留为失败历史，不归咎于模型或删除记录。
