#set page(paper: "a4", margin: (x: 23mm, y: 21mm), numbering: none)
#set text(font: ("Songti SC", "Times New Roman"), size: 10.5pt, lang: "zh")
#set par(justify: true, leading: 0.65em, spacing: 0.65em)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 17pt, weight: "bold")
#show heading.where(level: 2): set text(size: 13pt, weight: "bold")
#show heading.where(level: 3): set text(size: 11pt, weight: "bold")
#show heading: set block(above: 1.1em, below: 0.55em)
#set table(inset: 4pt, stroke: 0.35pt + rgb("bbbbbb"))
#show table: set text(size: 8pt)
#show figure: set block(breakable: false)
#show figure.where(kind: table): set block(breakable: true)
#set figure(gap: 0.5em, numbering: none)
#show raw.where(block: true): it => {
  set text(font: ("Menlo", "Songti SC"), size: 6.8pt)
  set par(justify: false, leading: 0.25em, spacing: 0pt)
  block(width: 100%, breakable: true)[
    #for row in it.text.split("\n") {
      text(row.clusters().chunks(100).map(part => part.join()).join("\u{200b}"))
      linebreak()
    }
  ]
}
#let horizontalrule = line(length: 100%, stroke: 0.5pt)
#let sect = sym.inter

#set heading(outlined: false)
= 化学谱驱动的啤酒感官预测与约束风味指纹生成
<化学谱驱动的啤酒感官预测与约束风味指纹生成>
== 摘要
<摘要>
针对化学数据缺失、感官标尺缺锚及风味迁移约束不完备的问题，建立“标尺识别---预测---因素筛选---条件生成”的统一分析框架。对250款啤酒的231项化学/理化特征和50项品评响应开展建模。溯源发现，响应由逐品评员缩放、中心化后汇总形成，不能用啤酒级逆z变换恢复原始0---6分。问题一采用五外折、三内折比较六种预测候选，训练内选择器的折均标准化误差为0.861376，折外RMSE为0.480869，宏平均R²为0.238311；90%边际区间实测覆盖89.104%，并识别出高维OOD规则近乎饱和的失效边界。问题二构建217单分子共表达图，以风格调整秩关联和岭回归筛选全部50维Top3，200次分层重采样的平均入选频率为0.329867，结合替代组、折外置换及化学反例解释名单不确定性。问题三比较十种条件生成配置，样本数匹配后均未优于真实谱基线；在逐源Pareto与统计预算下，为11款Pils/Lager生成Tripel迁移候选，97个可观测缺陷配对不增、2个未知。新代表更近目标均值，却弱于同源旧端点的风格识别，揭示了目标接近、个体保留与感官代理之间的权衡。模型为预测补全和实验候选筛选提供可复核结果，不将统计关联或约束满足等同于真实品评和酿造成功。

#strong[关键词：] 啤酒风味；感官预测；标尺识别；风格混杂；约束生成

#pagebreak()
#set heading(outlined: true)
#outline(title: [目录], depth: 2, indent: 1em)

#pagebreak()
#set page(numbering: "1", number-align: center)
#counter(page).update(1)
== 一、问题重述与研究思路
<一问题重述与研究思路>
=== 1.1 研究背景
<研究背景>
啤酒风味由原料、发酵和储存过程中形成的多种物质共同作用。单个化合物既可能直接产生特定气味，也可能标记某种酵母、麦芽处理或酒花工艺；相同物质在不同浓度和风格基质中的作用还可能不同。因此，化学浓度与感官响应的相关不能直接转化为调配配方，生成谱接近某个风格中心也不自动表示真实、好喝或可生产。如何在有限商业样本上建立有用模型，同时保留这些区别，是三问共同的关键。

题目首先要求在化学信息缺失条件下给出Aroma与Flavour的分级评分；其次要求构建化合物共表达图，为各感官维度确定三个关键因素并论证稳定性和化学合理性；最后要求学习风格条件分布，生成Tripel、Kriek、Lambic等风味指纹，并在Pils/Lager向Tripel迁移时保持指定缺陷不恶化。三项任务依次涉及预测、解释与设计，但评价对象并不相同，不能用同一个分类率回答全部问题。

=== 1.2 三问的操作化定义
<三问的操作化定义>
#strong[问题一：从不完整化学向量到可解释的感官输出。] 先核查评分卡与监督表的实际对应，确定哪些维度有标签、哪些量表可以识别。对有监督的50维响应输出连续预测、逐目标区间和输入诊断；对无法识别的原始0---6分保留未知。等级展示与真实原分分开，不以人为映射代替缺失的校准信息。

#strong[问题二：从共变结构到实验优先候选。] 共表达图描述化合物共同变化；风格条件关联、同时收缩回归和折外置换分别提供不同证据。本文将“关键因素”定义为按固定规则获得的优先统计候选，输出完整50维Top3及入选频率；同时研究共线分子的替代关系，避免把某次排名解释成唯一致味因子。

#strong[问题三：从条件分布到受约束候选谱。] 在生成、评价和真实留出样本相互隔离的条件下，比较分布距离、识别、多样性与复制风险。迁移不只最小化目标距离，还限制改动并保留部分个体残差；已观测化学端点逐源核验，缺源、缺阈值和缺化学映射的项目单列，提供候选、回退规则与感官画像。

=== 1.3 总体研究路线
<总体研究路线>
图1给出从数据证据到三问输出的流程。首先建立样本连接、单位和标尺的共同基础，再分别开展预测选择、因素稳定性和条件生成。用于预测和生成的样本分布变换只在相应训练分区拟合；问题二的全X图与参考组另作描述，不计作折内分组算法的泛化成绩。预测区间、解释频率、生成识别与化学保护分别检验，最后用独立计算复核和整链重现核对结果。

#figure(image("../output/manuscript_v2/研究路线.png"),
  caption: [
    图1　研究流程：语义核验先于建模，预测、关联与生成分别评价
  ]
)

本文的工作体现在三个层面：其一，将原作者处理链与字段级证据纳入目标和约束定义，区分可识别信息与未知量；其二，以相同划分比较任务共享程度和化学组合特征，量化预测收益、区间与失效域；其三，将风格调整、共线替代、样本数匹配和逐源多目标权衡结合，使正结果和反例都能直接服务方法选择。

== 二、数据核验、基本假设与符号
<二数据核验基本假设与符号>
=== 2.1 样本、表间角色与连接键
<样本表间角色与连接键>
数据的实际结构与题面概述存在差别，故以逐表核验而非概述数字建立建模对象。原研究包含250款商业比利时啤酒，测量226项化学/理化属性，另计算热量及四项总量，共形成231特征；面板响应为50维\[1\]。其中Aroma和Flavour各15维，另有20维口感、风格香辛和潜在缺陷属性。评分卡出现但监督表不存在的额外维度不能凭浓度补成品评分数。

附件中的化学相关矩阵、感官相关矩阵、化学---感官交叉矩阵分别承担结构描述作用，不是新增监督样本；论坛数据是评论文本派生描述符，也不是训练品评员的原始评分。表1汇总直接影响三问的事实。

表1　数据事实及其建模含义

#figure(
  align(center)[#table(
    columns: (33.33%, 33.33%, 33.33%),
    align: (auto,auto,auto,),
    table.header([核验项目], [实际结果], [建模处理],),
    table.hline(),
    [主矩阵与目标], [250×231化学特征；250×50响应], [按唯一啤酒配对，不按题面近似维数构造标签],
    [Aroma／Flavour], [各15个有监督维度], [全部30维给出预测，另20维同步保留],
    [连接键], [`beer`唯一；感官、论坛表的数值ID各仅96个唯一值], [只用`beer`连接，不用舍入ID去重],
    [化学缺失], [73/57750，约0.1264%，涉及9列], [保留样本，训练内中位填补及缺失指示],
    [评分模板], [12张卡无评分选择，600项缓存均0], [缓存0不作真实零分或校准锚],
    [已核验变换], [前37列正校准配对支持log10；另33列可校准但存在差异], [逐列处理，不统一指数化所有字段],
    [综合属性], [热量、总酯、酒花香气、总酸、总硫五项公式未齐], [经验诊断，不强加猜测的组成恒等式],
  )]
  , kind: table
  )

感官表和论坛表各有213行的长数字`beer_id`与化学表不同，其数值形态与科学计数法导出精度损失相符，但不能据此断定具体出错环节。唯一`beer`、样本集合和风格核对一致，故本文统一用`beer`建立关系，标识符和风格标签不进入问题一的化学预测器。

作者公开工作簿\[2\]的S1、S4、S7与附件逐`beer`配对，特征最大差依次为8.88×10⁻¹⁶、1.11×10⁻¹⁶、8.88×10⁻¹⁶，缺失掩码一致。出版社Source Data的相应表也未提供新样本。因此，公开材料用于确认来源和测量语义，不能作为第二批250样本的外部验证。22个细分风格还明显不均衡：Blond为31款、Tripel为28款，Kriek和Lambic分别10、11款，Faro仅3款，少数风格分布估计因而尤其不确定。

=== 2.2 评分处理链与原始量表的识别
<评分处理链与原始量表的识别>
原作者使用七点强度量表，但先按品评员缩放和中心化，再跨参与者平均，各次品评的参与集合并不完全相同\[1\]。以原始分$r_(i t d)$和参与样本$i$、目标$d$汇总的品评员集合$cal(T)_(i d)$表示，这一处理可以示意为

$ y_(i d) = frac(1, \| cal(T)_(i d) \|) sum_(t in cal(T)_(i d)) frac(r_(i t d) - mu_(t d), sigma_(t d)) . $

$mu_(t d) \, sigma_(t d)$只表示未知个人处理参数；现有材料不足以确定其精确标准化范围、是否逐属性、自由度及重复记录处理，不应把这些细节当成已知事实。该式的关键在于先个人处理、后求平均，而不是一个共同的啤酒级z变换。

当个人尺度或参与构成不同时，同一处理后值可以对应不同的原始平均分。聚合还丢失个人差异，仅以处理后列的均值、标准差或极值作反变换，不能补回这些信息；处理后响应甚至不保证保持原始平均强度的跨啤酒排序。本文因此明确以$Y$所表示的处理后面板响应为监督对象，而不将其单位称为原始分。

空白评分卡也不能解除该不确定性：没有已选分值，缓存均0且子属性依赖大类强度，另有barnyard汇总引用错位。对原论文、作者数据和代码、出版社工作簿及补充材料的有限检索，仍未取得250×50逐品评员原分、个人处理参数和完整参与对应。因而原始0---6输出保持NA；恢复它需要原分或有效配对锚及明确聚合规则，而不是更复杂的回归器。

=== 2.3 混合尺度与化学特征
<混合尺度与化学特征>
将主表存储值$x_(i j)$与可配对校准值$c_(i j)$比较，前37列在正校准配对上满足$x_(i j) approx log_10 c_(i j)$，最大误差约2.93×10⁻⁹；这也包括pH、乙醇、色度、苦度及CO₂。对pH撤销附件额外数值变换并不改变pH本身的定义。另33个可配对字段按原生尺度规则仍有126条正值差异，不能把参考表静默替换成主数据。其余字段保留原存储表示，不凭正负号猜测单位或变换。

只有两端均已证实为log10且单位相同，差值才可解释为

$ ell_(a b) = x_a - x_b = log_10 \( c_a \/ c_b \) . $

本文固定三个有mg/L单位证据的组合：ethyl\_hexanoate−ethyl\_octanoate、ethyl\_acetate−isopentyl\_acetate、isoamyl\_alcohol−isobutanol。遇到仪器零值被正数替代的位置，只能解释为替代浓度比。四项总量与热量虽被原文标为计算属性，但完整成员、权重、单位换算和运算次序未齐，故不按名称猜测求和关系。

缺失、参考非正值和统计外栅栏共同构成复核队列，不能统称为错误数据。本文不为提高指标事后删点、截尾或修复原始值；检测下限、零替代机制等未知量与训练用中位插补分开记录。

=== 2.4 基本假设与符号
<基本假设与符号>
本文采用以下工作假设：①经`beer`核验的记录对应同一研究样本；②处理后响应在其原测量定义下具有可比性，但不假定可逆或保序于原始平均分；③随机折测试与训练近似来自同一测量总体，交换性只作为区间校准的工作前提；④风格是重要已观测混杂之一，但不能代表全部厂家、配方和工艺因素；⑤低复杂度条件分布可以作为统计候选模型，其适用性由留出诊断而非模型名称决定。

记化学矩阵为$X in bb(R)^(250 times 231)$，响应为$Y in bb(R)^(250 times 50)$，风格标签为$s_i$。问题一中，$T_k \, V_k$为第$k$外训练及外测试集，$s_(T_k \, d)$为外训练目标总体标准差。问题二以$S$表示风格哑变量矩阵、$cal(T)_d$表示目标$d$的三个候选。问题三用$A \, B \, C$区分生成训练、独立评价和真实留出角色，$z$表示训练内变换后的231维工作坐标。

=== 2.5 共同评价原则
<共同评价原则>
在执行新模型前固定候选、划分、主指标、种子和选择规则，主seed为20261023。沿用已有划分是为了同折配对比较；由于已观察过初步分析，这仍是同批数据的探索性研究，不是新的确认性外部试验。所有候选及负结果保留，测试集不调参。完整的训练角色和固定规格见#link("../../docs/研究升级v2-评价协议.md")[评价协议]；正文只报告与相应评价对象一致的数字。

== 三、问题一：缺失条件下的感官预测与区间
<三问题一缺失条件下的感官预测与区间>
=== 3.1 训练内预处理与任务结构
<训练内预处理与任务结构>
对每个训练分区，独立估计化学中位数、训练时缺失指示及输入和目标缩放。测试部分只应用已有变换，不参与估计。样本编号与风格标签被排除，避免把样本身份或已知风格答案当成化学预测能力。ExtraTrees通过随机特征和切分建立非线性集成\[3\]，在小样本、高维和混合化学关系中不要求指定线性交互形式。

共同规格为120棵树、`max_features=0.7`、单线程及固定seed。比较六个候选：训练均值Mean、原生50输出JointET、Aroma15／Flavour15／其余20三组共享参数的GroupedET、50个逐维森林IndividualET、增加三个固定log差的ChemET，以及删除四项`*_sum`的NoAggregateET。逐维模型固定叶节点3；其余树候选在{3,8}内选择，避免给予每个目标额外调参自由度。

联合模型可利用响应相关性，却可能在互不相容的任务间折中；分组和逐维模型减少共享，也可能增加估计方差。ChemET检验相对化学组成的额外信息，NoAggregateET则检验对构造未知综合量的依赖。六者是有明确问题的对照，而非依据外测表现不断扩展算法清单。

=== 3.2 五外折、三内折及误差口径
<五外折三内折及误差口径>
对某外训练集内的三折验证，使用各内训练目标总体标准差归一化均方误差：

$ L_(upright(i n)) = 1 / 3 sum_(h = 1)^3 1 / 50 sum_(d = 1)^50 frac(\| V_h^(upright(i n)) \|^(- 1) sum_(i in V_h^(upright(i n))) \( y_(i d) - hat(y)_(i d) \)^2, \( s_(T_h^(upright(i n)) \, d) \)^2) . $

候选及叶节点由该损失选择，然后在全部外训练样本上拟合并预测该外测试集。同分规则和参数顺序在执行前固定，不由外层结果决定。主指标是五折等权、50目标等权的归一化均方根误差：

$ M = 1 / 5 sum_(k = 1)^5 1 / 50 sum_(d = 1)^50 sqrt(\| V_k \|^(- 1) sum_(i in V_k) \( y_(i d) - hat(y)_(i d)^(\( - k \)) \)^2) / s_(T_k \, d) . $

其分母只使用该外训练目标的总体SD（ddof=0）。另外报告合并折外预测的RMSE、MAE及逐目标R²等，但不将使用全数据SD的旧汇总口径与上述主指标混减。主评价对象始终是内层选择器，不是结果表中事后最小的一行。

=== 3.3 预测结果与采用理由
<预测结果与采用理由>
图2显示全部候选。Mean、Joint、Grouped、Individual、Chem、NoAggregate的主指标分别为1.001590、0.868128、0.864097、0.859435、0.865410、0.867963；训练内选择器为#strong[0.861376]，OOF RMSE为#strong[0.480869]，宏平均R²为#strong[0.238311]。五外折依次选择Individual、Grouped、Individual、Individual、Grouped。

#figure(image("../output/research_v2/q1/comparison.png"),
  caption: [
    图2　六种任务结构与特征候选的折外误差，主结论对应训练内选择器
  ]
)

JointET与历史同折ExtraTrees预测一致，是明确的基线对照。相同主口径下，选择器相对其0.868128减少0.006752，约0.78%。五折配对差为−0.007264、−0.002817、−0.011586、+0.004194、−0.016285，第四折反而更差。故结论是小幅平均改善，不是每折获益或显著稳定胜出。仅作报告的旧pooled全Y-SD口径，基线为0.870516、选择器为0.863622，二者与主指标分别列明。

Individual单行更低也不取代主选择器；全250部署点模型由另一轮固定三内折选择IndividualET、叶节点3，而非看完外测表后指定。Chem有有限增益，却没有赢得五个主外折内选，不证明化学比值的协同或因果作用。NoAggregate与Joint几乎相同，且RMSE为0.486306，略高于Joint的0.486259，不支持明确的性能提升，也不意味着综合量在化学上无意义。

目标组之间差异明显：Aroma、Flavour、口感、风格香辛、潜在缺陷的主NRMSE依次为0.902971、0.871606、0.717409、0.922659、0.877531。选择器50维pooled R²虽均为正，F\_malt\_grain仅0.000511、diacetyl仅0.003726、F\_esters\_flower仅0.007317；barnyard与stale\_hops也仅0.024275、0.027281。平均值不能为薄弱目标提供个体精度保证。

=== 3.4 折内校准的预测区间
<折内校准的预测区间>
点误差以200个外训练样本拟合；区间另将每个外训练固定分为proper160与cal40，所有候选选择仅在proper内三折完成。对目标$d$的校准绝对残差

$ a_(i d) = \| y_(i d) - hat(f)_(d \, upright(p r o p e r)) \( x_i \) \| \, #h(2em) i in cal(C) \, $

取第$k = ceil.l \( 40 + 1 \) times 0.9 ceil.r = 37$个次序统计量$q_d$，构造

$ I_d \( x \) = \[ hat(f)_(d \, upright(p r o p e r)) \( x \) - q_d \, hat(f)_(d \, upright(p r o p e r)) \( x \) + q_d \] . $

这是一种逐目标split-conformal区间，其覆盖解释依赖校准与新样本交换性\[4\]。cal不调参、不用于重新拟合中心；返回区间必须使用同一proper模型的中心，不能接到全250点模型上。五套校准器也不是五个独立数据集，平均区间不自动保留相同保证。

名义90%的区间，实际总体单元边际覆盖为#strong[89.104%]，平均宽度#strong[1.457738]，单位为处理后响应。50目标覆盖范围84%---94%，29/50低于90%。五组覆盖分别为89.680%、88.507%、88.250%、89.300%、89.900%；这些是逐目标边际结果，不是50维同时覆盖或任意风格的条件覆盖。12500个样本---目标单元存在依赖，也不能按独立二项试验计算简单置信区间。

=== 3.5 缺失机制与适用域
<缺失机制与适用域>
在外测原已观测输入上额外施加5%、10%、20%的MCAR和乙醇锚MAR，各取三个固定seed，不重训、不重选。MAR保留乙醇，以外训练中位数划分高低层，设置3:1遮蔽倾向，并保存实际遮蔽数。MCAR三率的主指标为0.864678、0.871136、0.884713，MAR为0.863872、0.869668、0.878167，均随所试缺失率增加而恶化。该设计只检验指定扰动，不能代表低于检出限造成的MNAR，也没有为扰动后的区间新增覆盖保证。

OOD参考只由训练数据估计：任一绝对稳健z\>5，或最近邻距离超过训练留一最近邻95%门限，即标记，但不删除样本。该规则标记245/250（98%）；最近邻规则的18个样本均已包含在前者中。因此这个高维启发式几乎饱和，不能当作有用的自动拒绝器或化学有效概率。未标记仅5行、仅三折非空，分层误差不足以形成稳定的风险排序。

固定JointET叶3另按细分风格整体GroupKFold5留出，主NRMSE为0.894281、宏R²为0.185512，较随机折更难。它回答同批样本中新风格的外推诊断，而不是新厂家或新批次的外部验证，不据其结果修改主选择器。

=== 3.6 面向评分卡的实际输出
<面向评分卡的实际输出>
对新输入，预测接口要求提供全部231个化学列并保持附件存储表示，允许NaN并按训练规则插补，拒绝缺列、不可转换的非数值及±inf；返回50列且保留输入索引。点模型、区间校准器和OOD参考各有独立角色。训练250行的全数据模型输出是拟合画像，泛化能力由上述折外结果评价。

问题一的正式交付包括全部50维连续预测、原始分不可识别表，以及校准器自身中心的区间。对题目要求的0---6等级，不以连续值四舍五入或啤酒级逆z变换作答。首轮曾导出的七档ECDF相对画像仅保留为历史辅助：它由首轮模型和参考群体定义，既不是本次选择器的新输出，也不是原始分答案。若后续取得原始锚，应另用独立校准集确定等级映射，再评价真实等级误差。现有输出路径和完整逐维结果见附录A。

== 四、问题二：共表达结构、风格条件关联与候选稳定性
<四问题二共表达结构风格条件关联与候选稳定性>
=== 4.1 化合物映射与描述性共表达图
<化合物映射与描述性共表达图>
附件2的名称先与主表231列进行精确映射，再结合化学元数据区分单分子、计算量、物化混合池和内标。主答案保留217个明确单分子，排除五项计算属性、八项物化或混合池指标及一个内标。乙醇和二氧化碳虽是常见酿造参数，仍是明确分子，故保留；苦度、总铁和总量属性则不能直接冒充一个致味分子。

附件2按主表重算Spearman的平均绝对差为1.60×10⁻¹⁶，而Pearson为0.0873，支持其实际为秩相关。以单分子为节点，构造有符号邻接矩阵

$ A_(j k) = rho_(j k) upright(bold(1)) \( \| rho_(j k) \| gt.eq 0.70 \) \, #h(2em) A_(j j) = 0 . $

主图含217节点、97边、164连通分量和148孤点，图3为便于阅读只显示69个非孤立节点。它沿用同一冻结主数据既有、已核验的边与社区构图结构，以等大节点重新呈现，不含历史Top3大小编码；不构成新实验，也不进入预测折内特征筛选或下述监督主排名。大量孤点说明强相关图是稀疏摘要，不能称为完整风味调控网络。阈值0.60、0.70、0.80时边数为244、97、34，结构依赖阈值，未按感官结果挑选最顺眼的图。

#figure(image("../output/manuscript_v2/共表达结构.png"),
  caption: [
    图3　既有边与社区结构以等大节点重新呈现，不含历史Top3大小编码；显示69连接节点、97边，另148孤点留表，不参与监督筛选或主排名
  ]
)

=== 4.2 风格调整的两种主证据
<风格调整的两种主证据>
商业样本的共同风格可能同时影响化学谱和品评。例如，某类啤酒整体更酸、某些挥发物也更丰富，边际相关未必反映同风格内的直接联系。本文先在当次样本内中位插补、取average秩并作rank-z标准化，记为$R \( X \) \, R \( Y \)$，再去除风格哑变量的均值部分。设

$ M_S = I - S \( S^(sans(T)) S \)^(+) S^(sans(T)) \, #h(2em) tilde(X) = M_S R \( X \) \, quad tilde(Y) = M_S R \( Y \) . $

第一种证据为$tilde(X)_j$与$tilde(Y)_d$的残差Pearson相关，刻画一对一条件关联；第二种证据使用全部候选共同拟合的秩岭回归，固定正则化强度25：

$ hat(B) = arg min_B {parallel tilde(Y) - tilde(X) B parallel_F^2 + 25 parallel B parallel_F^2} . $

残差矩阵不再二次标准化。两方法分别按绝对相关和绝对系数在全部217候选内排序，以两个名次平均最小的三项为目标$d$的Top3，保留有符号效应；平局按原列序处理。排名没有引入图中心性，也不把与岭高度相近的图正则回归当作第三种独立验证。

风格调整后仍可能有厂家、原料、发酵和储存混杂；两种方法也共享同一批观测。其一致性仅为不同统计视角的交叉信息，不能转述为因果识别或独立人群复现。

=== 4.3 重采样与共线替代集合
<重采样与共线替代集合>
主分析在每个风格内有放回抽取原数量的样本对，共200次；另做200次普通pairs bootstrap作为固定敏感性。每次重算插补、秩、风格投影、岭、全候选排序及分组，而不是只对最终三项算标准误。单体入选频率为

$ hat(pi)_(j d) = 1 / 200 sum_(b = 1)^200 upright(bold(1)) { j in cal(T)_d^(\( b \)) } . $

该频率描述本数据和算法下的选择稳定性，不是该分子真实重要的概率。不同方法的Top3一致性用$J \( U \, V \) = \| U sect V \| \/ \| U union V \|$量化。全样本共识名次与频率承担不同角色，附表不按频率重新排序。

强共线变量可以互相替代，使单体名单不稳而一组相关分子反复出现。为此，另以距离$1 - \| rho \|$进行complete-link分组，主阈值0.70，0.60/0.80作敏感性。完整链接要求组内所有成对相关达到阈值，而图连通分量允许链式连接，两者不能同名。相关矩阵的预处理也不同：旧图取附件2的原始可用配对Spearman，替代组取当次中位插补后秩变量相关，故不是同一矩阵的纯分组算法对照。0.70下替代组为182个、其中26个多成员，并非图3的164个连通分量。0.60/0.80下组数为159/200。

每次重采样重建组，并与参考组作Jaccard方向匹配，记录成员重现、拆分及匹配不确定性。任一组员入选频率天然受组大小影响，不是组效应置信区间。参考组来自全X，仅是固定描述性集合；对该集合的折外依赖诊断不等于折内学习分组算法的无偏泛化评估。

=== 4.4 折外置换提供的不同证据
<折外置换提供的不同证据>
固定五折、64树的多输出森林仅用外训练中位数插补X，并以外训练均值/SD缩放Y，不将风格作为预测输入。在各外测试集的风格内部，分别对单列或整组同步置换一次。以外训练目标SD平方归一化，计算

$ Delta_(j d) = 1 / 5 sum_(k = 1)^5 frac(L_(k d) \( "perm" j \) - L_(k d) \( "original" \), s_(T_k \, d)^2) \, $

其中$L_(k d)$为第$k$折目标$d$的均方误差。正值表示该预测器依赖被扰动信息，负值表示本次置换反而降低损失，不能截断为0。

250个外测行中33处于折内单样本风格，无法进行风格内扰动；分配移动比例0.6066，实际数值改变比例0.5655。单次置换、随机恒等、并列值和共线替代都会降低检验力。因此负或零影响不能证明无依赖，条件内置换也不观察被保留的风格间差异。

=== 4.5 全维候选与稳定性结果
<全维候选与稳定性结果>
完整50维、150个主配对及频率见附表A1。典型结果包括：

- `A_hops_all`：ethyl\_octanoate、linalool、phenethyl\_acetate，频率45.0%、41.0%、38.5%；
- `F_esters_ethac`：ethyl\_acetate、n.tetradecanol、MeSH，频率50.5%、23.0%、20.5%；
- `diacetyl`：eugenol、ethyl\_octanoate、ethyl\_decanoate，频率45.0%、54.5%、48.5%；
- `alcohol`：ethanol..v.v.、CO2.PSI.、n.octanol，频率85.5%、46.0%、18.5%；
- `co2`：CO2.PSI.、ethyl\_octanoate、furfural，频率97.0%、56.5%、45.5%。

150配对的主分层频率平均为#strong[0.329867]，中位0.255000，仅28/150达到0.5；普通pairs均值0.316400。两主方法Top3平均Jaccard为0.098，主共识与非线性Top3仅0.072。历史首轮频率约0.3751来自不同方法和重采样定义，不能据大小直接宣称本次更稳定或退步。图4显示了选择频率、方向和预测依赖之间的不一致。

#figure(image("../output/research_v2/q2/stability_confounding_crosscheck.png"),
  caption: [
    图4　候选稳定性、风格调整方向与折外置换；负影响和方向反转不予删除
  ]
)

全部217×50配对中2723对发生边际到风格调整的符号反转，主Top3中有5对。例如bitternes---phenethyl\_acetate由0.0498变为−0.2838，acidity---glycerol由−0.0807变为0.1860；符号改变不能当成增减分子的真实化学作用方向。扩大到含综合量和物化池的候选后，34/150位置选入非分子，Jaccard为0.558，说明候选定义也会改变答案。

多成员组完整成员重现均值0.762885、方向匹配Jaccard0.889613，显示部分协变结构可重复。以diacetyl的两酯替代组为例，最高单体频率54.5%，任一组员频率77.5%，整组置换影响0.012212；这支持将其视为可替代的统计候选，却不说明两种酯直接产生双乙酰气味。F\_hops\_woody的三酯组任一频率49.5%，高于最高单体36.5%，但整组置换为−0.001036，进一步说明组频率不能代替预测依赖。

=== 4.6 化学合理性与失败案例
<化学合理性与失败案例>
化学先验只作描述级核对，不按熟悉的气味名称手工修改排名\[5\]。4VG---X4vg名次1、频率99.5%，乙醇---alcohol名次1、频率85.5%，CO₂---co2名次1、频率97.0%，支持将这些配对列为优先核验对象，但仍不是剂量---反应或干预结论。

反例同样重要。Diacetyl---diacetyl共识名次31、频率0，调整相关−0.0698；DMS---dms名次79、频率2%；nonenal---t2n名次185、频率0。27个预定化学先验中18个未入Top3，150个主配对中124个缺少本次有限来源支持的精确化学配对。先验落选不否定已知气味，可能涉及样本覆盖、阈值平台、基质、测量误差、共线替代或品评噪声，现有观测不能区分这些解释。

乳酸---lactic的边际秩相关为0.4475，调整后约−0.0028、主名次197，而非线性置换影响为正0.027472。这是条件线性关联与多变量预测依赖不等价的具体例子，而不是应当被修成正向故事的异常。全部列的5478/10850和主0.70阈值组的4591/9100个平均置换影响为负，均保留在支撑材料。

因此，问题二的解答是带方向、频率、替代组和化学依据等级的完整候选清单，不是普遍稳定的直接致味名单。后续实验优先考虑高频且有清晰化学假说的配对，同时对典型先验失败开展重复测量和加标，以区分代理与直接作用。

== 五、问题三：风格条件生成与保守迁移
<五问题三风格条件生成与保守迁移>
=== 5.1 小样本条件分布与主生成器
<小样本条件分布与主生成器>
231维化学谱的维数接近样本总量，而单个风格仅有数款至数十款酒，独立估计每类完整协方差容易退化。本文以共享收缩协方差作为固定主生成器，并用结构不同的小样本模型检验其不足，不预设复杂模型必然更真实。

所有变换在生成训练集$A$内估计。缺失按A中位数填补；已标记的原生浓度列作$log \( 1 + max \( c \, 0 \) \/ a_j \)$工作变换，其中$a_j$为A正值中位数，其他列保留存储表示；再按A均值和样本标准差缩放得到$z$。工作变换用于统计建模，不把未知单位改称浓度。

对风格$s$的中心作收缩：

$ tilde(mu)_s = frac(n_s, n_s + kappa) overline(z)_s \, #h(2em) kappa = 2 . $

A的总体中心为零，样本少的风格因而更向总体收缩。以$e_i = z_i - overline(z)_(s_i)$计算共享残差经验协方差，再用Ledoit---Wolf收缩\[6\]和微小对角正则获得正定矩阵$hat(Sigma)$。设$L L^(sans(T)) = hat(Sigma)$，主模型生成

$ z^(*) divides s = tilde(mu)_s + t L epsilon \, #h(2em) epsilon tilde.op N \( 0 \, I_231 \) \, quad t = 0.65 . $

生成值经A坐标范围修复、逆工作变换返回主表表示。坐标范围内并不保证联合组成或工艺可行，修复比例也作为结果报告。

共比较十配置：主模型、无均值收缩、强均值收缩、对角协方差、低温、全温，以及风格bootstrap、共享残差bootstrap、rank8因子高斯、Gaussian copula。风格bootstrap保留抽中原谱及其NA，是复制阳性对照；共享残差法重抽经验残差；因子模型采用不超过8维的残差低秩结构及对角噪声；copula在A的经验边缘和正态秩空间中估计依赖。主模型仍在231维工作空间，不把rank8候选或PCA当成所有生成器的共同前提。

=== 5.2 A/B/C隔离与样本数匹配评价
<abc隔离与样本数匹配评价>
沿用九轮互斥划分：A只拟合生成器及全部变换、边界和经验关系；B独立拟合距离标度和类别平衡逻辑回归识别器；C为真实留出，不选择配置、迁移强度或预算。每轮每配置对22风格各生成40谱，共79200评估谱。九轮共享原250啤酒，其SD仅描述划分敏感性，不是九组独立人群的置信区间。

在B标准化空间定义$delta \( a \, b \) = parallel a - b parallel_2 \/ sqrt(231)$，经验能量距离为

$ hat(cal(E)) \( G \, H \) = frac(2, \| G \| \| H \|) sum_(g \, h) delta \( g \, h \) - frac(1, \| G \|^2) sum_(g \, g') delta \( g \, g' \) - frac(1, \| H \|^2) sum_(h \, h') delta \( h \, h' \) . $

自距离含对角项。主指标为Tripel、Kriek、Lambic三风格等权距离：从每风格40生成谱中无放回取$n_(A \, s)$个，与同一$C_s$比较，重复20次固定Monte Carlo；真实$A_s$对$C_s$也用相同样本数。否则，40生成谱可能仅凭集合规模获得较小距离或较高覆盖。20次抽取不增加真实样本，样本很少时该经验距离仍有有限样本影响。

识别率、多样性比、残差相关误差、匹配覆盖、裁剪和复制是必要旁证。近复制门限为每轮C到全部A最近距离中位数的0.1倍，退化时记NA，仅作事后诊断，不用于选配置或证明隐私安全。

=== 5.3 生成结果：没有全面获胜的配置
<生成结果没有全面获胜的配置>
三目标、同n真实A---C基线为#strong[0.565849]。主模型匹配ED为#strong[0.645666]，轮间SD为0.058249；十配置全部高于基线。图5同时显示距离、多样性和复制对照，避免只展示识别率。

#figure(image("../output/research_v2/q3/generation_comparison.png"),
  caption: [
    图5　十配置的样本数匹配距离、多样性和复制风险；虚线为真实A---C基线
  ]
)

全部主距离依次为：main 0.645666、无均值收缩0.682844、强收缩0.713681、对角0.641567、低温0.706321、全温0.667506、风格bootstrap 0.784063、共享残差0.657136、rank8因子0.641233、copula 0.684633。表内最小的rank8仍未胜过真实谱，不据C把它替换为主方案。

各模型的代价不同。主模型22风格多样性比为0.5955；无收缩虽把识别率提高到0.4926，却恶化匹配距离；强收缩识别仅0.1500；低温将多样性压至0.3318。全温多样性升至0.8651，但识别降至0.3247，平均坐标裁剪约0.1029，高于主模型约0.0439。对角与rank8距离略低于main，但前者相关误差0.171380高于main的0.146039，后者多样性仍约0.60。共享残差多样性0.8418，却识别较低且有约1.10%近复制；copula相关误差较低0.142574，多样性却仅0.4831。复制对照精确复制率100%，不能被当成新增候选创造能力。

识别率与分布也可能分歧。main的Tripel生成识别率0.5972高于真实C的0.3556，匹配ED却为0.364973，高于真实基线0.290933；Kriek和Lambic分别为0.872449\>0.785398、0.699575\>0.621218。更容易被分类器识别可能来自向类别中心集中，不能单独称为更真实的分布。

五项综合属性没有完整公式，故未实施物理恒等投影。仅以A内226个非聚合特征、alpha10 Ridge及A内三折残差形成描述性90%经验带。main的部分综合量更常落在带内，也可能来自生成收缩；带内不等于组成正确，带外也不直接证明物理错误。生成方法在此数据规模下的价值是提供有诊断的统计候选，而非替代真实分布。

=== 5.4 三风格指纹及感官画像交付
<三风格指纹及感官画像交付>
最终每配置对Tripel、Kriek、Lambic各生成200谱，共6000谱；固定main子集为600谱。索引给出配置、风格和样本号，谱矩阵保持231列顺序，因而可逐谱追溯与复核，而非仅交付风格均值。

对main各200谱先逐谱还原已核验的原单位，再计算中位数：Tripel、Kriek、Lambic的乳酸分别为172.28、1428.62、1514.42 mg/L，pH分别约4.083、3.976、3.820，乙酸乙酯分别为37.60、27.13、31.57 mg/L。这些是既有生成谱的描述，不是新测量；它们展示模型如何产生风格差异，也不解除分布距离和多样性的失败结果。

生成实验为保持预定诊断参照，沿用已冻结的首轮全250 ExtraTrees品评器，而非第三节更新的选择器；它已见过原250啤酒，只作50维处理后响应画像，未反馈选生成配置或迁移点。该参照下，三个风格的acidity平均预测依次为−0.242898、1.222240、1.234444，与酸性风格的统计方向相符，但不是原始0---6分、独立盲品或第三节新模型的验证。完整6000×50画像及原谱、迁移后逐源画像均保留，读者可以同时检查期望特征与代理冲突。

=== 5.5 跨风格迁移的候选与约束
<跨风格迁移的候选与约束>
以Pils/Lager为源、Tripel为目标。设源谱工作坐标为$z$，源/目标中心为$mu_S \, mu_T$，构造未约束候选

$ u \( alpha \, rho \) = \( 1 - alpha \) z + alpha \[ mu_T + rho \( z - mu_S \) \] . $

$alpha in { 0 \, 0.05 \, dots.h \, 1 \, 1.25 }$，$rho in { 0 \, 0.5 \, 1 }$。$rho = 0$向目标中心收缩，$rho = 1$保留源相对源中心的残差；$alpha = 0$单独保留一次原生精确原谱及NA，故每源64候选，而非三份重复零迁移。

对九项受保护集合$D$（DMS、Diacetyl、4VG、trans-2-nonenal、Acetaldehyde、DES、H₂S、MeSH、SO₂），把源浓度不增转换为工作坐标上界$b_D$。先近似求解协方差加权上界投影

$ q_D = arg min_(q lt.eq b_D) 1 / 2 \( q - u_D \)^(sans(T)) hat(Sigma)_(D D)^(- 1) \( q - u_D \) \, $

再以共享协方差调整全谱：

$ tilde(v) = u + hat(Sigma)_(dot.op D) hat(Sigma)_(D D)^(- 1) \( q_D - u_D \) . $

其后作训练支持域修复并重新施加缺陷上界。若两者冲突，优先保留缺陷上界并记录越界，不声称整个组合过程已求得带支持域约束的全局最优。

对源浓度可观测且单位已核验的端点，要求$c_j^(upright(n e w)) lt.eq c_j^(upright(s o u r c e))$。DMS/DES/H₂S/MeSH为µg/L，其余保护物质为mg/L；感官阈值不是分析LOD/LOQ或食品安全限值。缺源双乙酰输出零仅为非负边界假设，观测证书仍未知。MeSH、nonenal缺阈值，Stale hops没有已证一对一化学浓度映射，均不补造。

=== 5.6 三目标Pareto与固定预算选择
<三目标pareto与固定预算选择>
令$e = \( mu_T - mu_S \) \/ parallel mu_T - mu_S parallel$、$P = I - e e^(sans(T))$，中心差为零时取$P = I$。对修复后的候选$v$，最小化

$ d_T \( v \) = frac(parallel v - mu_T parallel, sqrt(231)) \, #h(2em) d_(upright(c h a n g e)) \( v \) = frac(parallel v - z parallel, sqrt(231)) \, $

$ d_(upright(I D)) \( v \) = frac(parallel P \[ \( v - mu_T \) - \( z - mu_S \) \] parallel, sqrt(231)) . $

三者分别衡量目标中心接近、改动量及垂直风格中心差方向的个体残差损失。逐源保留非支配候选，容差1e−10，不把重复、拒绝或回退点计作成功。代表选择固定为：先取化学可行且数值有限的候选，再在$d_(upright(c h a n g e)) lt.eq 0.5$且$d_(upright(I D)) lt.eq 0.5$内取最小$d_T$，必须严格优于原谱，否则原谱含NA精确回退。含NA的精确原谱是显式回退例外，不计作数值有限的新迁移谱。0.25和1预算仅作描述性敏感性；这些是统计预算，不是安全限值。B识别只在选择完成后计算，不参与目标或预算调优。

全量11源均有非零代表、回退0，平均A目标距离从0.947945降至0.524522，改动0.474300、个体损失0.364045。预算0.25、0.5、1时，平均目标距离为0.736703、0.524522、0.295661，改动为0.234602、0.474300、0.844777，个体损失为0.173152、0.364045、0.664934。更靠近目标明显需要更大改动和个体代价。代表中9款rho=0、2款rho=0.5，也不能称全部保留了原有个性。

#figure(image("../output/research_v2/q3/migration_pareto.png"),
  caption: [
    图6　逐源候选、Pareto前沿与固定预算代表：目标接近需要改动和个体残差代价
  ]
)

=== 5.7 同源对照、缺陷与感官冲突
<同源对照缺陷与感官冲突>
旧固定约束端点对应同一main生成器的$alpha = 1 \, rho = 1$。表2在同一九轮A/B/C、同33次C源出现和同B识别器下重算原谱、旧端点与新代表，不拼接不同报告中的数值。33次只是11款原酒各三次，不是33款新外部啤酒。

表2　原谱、旧约束端点与新代表的同源评价

#figure(
  align(center)[#table(
    columns: 5,
    align: (auto,auto,right,right,right,),
    table.header([权重], [方案], [Tripel识别率], [目标概率], [B目标距离↓],),
    table.hline(),
    [33次源出现合并], [原谱], [3.0303%], [0.047262], [0.996738],
    [33次源出现合并], [旧端点], [18.1818%], [0.093405], [0.887009],
    [33次源出现合并], [新代表], [9.0909%], [0.078646], [0.628064],
    [九轮等权], [原谱], [2.7778%], [0.046772], [1.000834],
    [九轮等权], [旧端点], [19.4444%], [0.092535], [0.889169],
    [九轮等权], [新代表], [9.2593%], [0.078036], [0.630591],
  )]
  , kind: table
  )

新代表虽更近B目标中心，识别率和概率却均弱于旧端点。同33源合并的个体损失也从旧端点0.207156增至新代表0.400840，改动由0.470926增至0.476090。因此保留新代表是执行预定A目标及预算规则，不能声称其识别更成功或更好保留个体；全量11源拟合描述也不与这两种留出权重混比。

全量11×9共99个源---端点配对中，97项有观测且在数值容差内全部不增，2项为Beer119与Beer28的双乙酰未知；九项全可观测源仅9/11。75个源值和阈值均已知的配对，mean阈值下超阈15个、迁移后仍15个，median下17个仍17个。不增并没有消除既有缺陷，超阈负担还必须按每物质原单位计算，不能直接相加mg/L和µg/L。

固定首轮品评器的诊断进一步发现，Stale hops有5/11代理增加，4VG有11/11增加；其平均变化分别−0.095814、+0.304987，说明平均下降也不能保证个体不增。双乙酰、DMS和nonenal代理分别有4、2、1个源增加。本文不使用历史次级感官回溯结果代替本次主分支，也不宣称全部题设感官缺陷已获保证。问题三交付的是带化学已知证书、未知项、代价和感官诊断的候选谱，不是已验证配方。

实际优化有3个非收敛候选，0个被选代表、2个进入有限候选Pareto，均保留而不称全局最优。数值告警通过不同计算表达和三后端交叉核对，受检结果一致，但底层根因未宣称消除。上述事件和所有失败/修复前候选随输出保存，不以运行完成代替科学可行性。

== 六、模型评价、可复核性与应用边界
<六模型评价可复核性与应用边界>
=== 6.1 从数字一致到适用范围
<从数字一致到适用范围>
本文以相同样本和明确角色建立可比较证据：问题一的主数字来自嵌套选择器而非外测最佳候选，问题二的频率来自完整重采样流程，问题三的分布评价匹配样本数并隔离生成、识别和留出角色。这样的设计使改进与代价可以配对说明，但反复使用同批商业样本仍不能消除已有探索的研究者选择。

独立计算审计使用原附件和保存的角色、模型、抽样映射重新核算，不调用作者validate程序，共1112项检查、0失败。Q1审计重放预测、训练状态、校准与选择运算，不冒充第二次完整嵌套重训；Q2独立重拟合400次bootstrap及五折森林；Q3独立重建1980块79200评估谱及全部迁移目标和约束。另一次完整重训重算中，104份科学CSV/NPZ全部语义一致且本次字节一致，协议、输入与历史结果指纹保持不变。上述核验约束本文的数字和角色陈述，不作为新外部或实物实验的证据。

=== 6.2 模型的优势与未解决问题
<模型的优势与未解决问题>
首先，数据处理决定了答案的含义。明确逐品评员处理后聚合与混合化学尺度，避免输出看似完整却无法校准的原分，也避免把统计总量假定为已知质量守恒。代价是原始0---6和若干化学约束仍无法给出实测保证；这些未知不能由换回归器或扩大生成数量填补。

其次，六候选预测使平均误差略降，并给出逐目标不确定性，但共享与独立任务并无普遍胜者。近零R²目标、覆盖不足、缺失敏感性及OOD饱和提示，部署时应同时读取目标误差、校准角色和输入情况，而不按一个总体分数接受全部维度。不同厂家、批次及近配方的依赖尚缺信息，随机折泛化不能自动推广。

再次，条件关联和替代组提高的是解释的可分层性，不是把观测数据变成因果实验。风格只是一个混杂维度，低频的单体名单、先验落选和负置换均限制了操作建议。对高频候选可以安排更明确的加标或重复测量，对语义反例则应先查检测阈值、基质和品评噪声，而不是事后增加模型直到名单符合直觉。

最后，生成和迁移同时暴露多种权衡。收缩有助于估计，却可能抹除多样性；接近目标中心可能提高某些风格信号，也可能降低分类器识别或个体残差保留。既有缺陷可以在“不增”约束下继续超阈，未知源值和真实Stale hops也未获保证。因此生成谱适合作为受约束的后续筛选空间，不是可直接投产的酿造配方。

=== 6.3 后续验证与实现说明
<后续验证与实现说明>
证据升级应按不同缺口安排：先取得逐品评员原分、处理参数与场次对应，建立独立量表校准；再取得五项综合属性的完整公式、LOD/LOQ和零替代说明；随后增加带厂家和批次标记的外部样本，检验预测与稀少风格分布；对少数候选开展单体及组合加标和规范盲品，最后用小试酿造及储存实验检验工艺可达性。原作者已做的干预属于背景文献，不能列为本队完成的验证。

实现采用Python3.9和固定随机种子，实际模型、分割、预测、生成谱及数值证据均保留。DeepSeek Harness 0.2.1-rc.2用于数据核验、程序、图表及文字整理等辅助环节\[7\]，具体交互和采纳范围见#link("AI工具使用详情说明_主稿v2.md")[本稿工具使用说明]。计算与文档核验不写作参赛队员的实物品评或人工签审。

== 七、结论
<七结论>
本文在同一250款商业啤酒上，形成了从化学特征到感官预测、因素候选和约束风味指纹的完整解答，结论如下。

+ #strong[目标与尺度必须先识别。] 数据为231特征、50响应，按唯一`beer`对齐。处理后面板响应来源于逐品评员缩放和中心化后聚合，现有材料不足以恢复原始0---6，也不保证其与原始平均分全局保序。本次交付连续预测及原分NA；七档只保留为首轮历史辅助，不冒充更新模型的新等级。
+ #strong[预测有有限收益，可靠性因目标和输入而异。] 六候选的训练内选择器主NRMSE为0.861376、OOF RMSE为0.480869、宏R²为0.238311，相对同折基线主指标约改善0.78%；区间实测边际覆盖89.104%、平均宽度1.457738。薄弱目标、单折恶化及98%的OOD标记饱和限制了统一部署保证。
+ #strong[全部Top3可用于实验排序，不是确定致味清单。] 217单分子共表达图与两种风格调整证据共同组织50维候选，主平均入选频率0.329867，仅28/150达到0.5。组替代、2723个全候选方向反转及化学先验失败说明，应同时读取频率、符号与化学证据，而非只看排名。
+ #strong[生成与迁移的价值在于候选和权衡。] 十配置三目标匹配ED均未胜过真实基线；6000条配置谱及固定main的600谱仍提供可追溯指纹和画像。11源迁移的97项已观测化学配对不增、2项未知；新代表更近目标均值，却较同源旧端点识别更差、个体损失更大且存在感官代理冲突，不能宣称全面升级或真实缺陷已消除。

总体上，本文不以更复杂的算法替代缺失证据，而以可识别输出、明确对照和逐源证书，将预测补全、因素核验与风格设计转化为可重复、可继续实验的决策过程。

== 参考文献
<参考文献>
\[1\] Schreurs M. 等. Predicting and improving complex beer flavor through machine learning\[J\]. Nature Communications, 2024, 15:2368. #link("https://doi.org/10.1038/s41467-024-46346-0")[DOI:10.1038/s41467-024-46346-0].

\[2\] Schreurs M. 等. Data from: Predicting and improving complex beer flavor through machine learning\[DS\]. Zenodo, 2024\[2026-10-23\]. #link("https://doi.org/10.5281/zenodo.10653704")[DOI:10.5281/zenodo.10653704].

\[3\] Geurts P., Ernst D., Wehenkel L. Extremely randomized trees\[J\]. Machine Learning, 2006, 63(1):3--42. #link("https://doi.org/10.1007/s10994-006-6226-1")[DOI:10.1007/s10994-006-6226-1].

\[4\] Angelopoulos A. N., Bates S. A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification\[EB/OL\]. arXiv:2107.07511v6, 2022\[2026-10-23\]. #link("https://arxiv.org/abs/2107.07511v6")[原文].

\[5\] Șutea C. M., Mudura E., Pop C. R., 等. Beer Aroma Compounds: Key Odorants, Off-Flavour Compounds and Improvement Proposals\[J\]. Foods, 2025, 14(24):4287. #link("https://doi.org/10.3390/foods14244287")[DOI:10.3390/foods14244287].

\[6\] Ledoit O., Wolf M. A well-conditioned estimator for large-dimensional covariance matrices\[J\]. Journal of Multivariate Analysis, 2004, 88(2):365--411. #link("https://doi.org/10.1016/S0047-259X(03)00096-4")[DOI:10.1016/S0047-259X(03)00096-4].

\[7\] DeepSeek Harness. 版本0.2.1-rc.2\[软件\], 2026. 本地多成员会话与实际采纳记录见#link("AI工具使用详情说明_主稿v2.md")[AI工具使用详情说明]。

== 附录A：完整候选与复现索引
<附录a完整候选与复现索引>
=== A.1 全部50维Top3
<a.1-全部50维top3>
附表A1按真实150行结果生成，保留原目标顺序、共识名次与精确字段名，括号内为200次风格分层bootstrap入选频率。低频项仍保留，频率不是因果概率；名称与化学类别可通过#link("../output/research_v2/q2/feature_mapping.csv")[字段映射]核对。此表整体替换首轮候选，不混入历史Top3。

#figure(
  align(center)[#table(
    columns: (25%, 25%, 25%, 25%),
    align: (auto,auto,auto,auto,),
    table.header([目标], [Top-1（频率）], [Top-2（频率）], [Top-3（频率）],),
    table.hline(),
    [A\_malt\_all], [nerol.oxide (10.5%)], [benzaldehyde (26.0%)], [furfural (37.0%)],
    [A\_malt\_grain], [ethyl\_2.methyl\_butyrate (29.0%)], [X1.alpha.terpineol (24.0%)], [tau.cadinol (16.5%)],
    [A\_malt\_bread], [CO2.PSI. (42.0%)], [benzaldehyde (33.5%)], [X4.ethyl.guaiacol (39.5%)],
    [A\_malt\_cara], [X2.ethyl.1.hexanol (62.0%)], [furfural (45.0%)], [hexyl.acetate (11.0%)],
    [A\_malt\_burn], [terpinen.4.ol.acetate (18.5%)], [ethyl\_octanoate (13.5%)], [X2.acetylfuran (13.5%)],
    [A\_hops\_all], [ethyl\_octanoate (45.0%)], [linalool (41.0%)], [phenethyl\_acetate (38.5%)],
    [A\_hops\_citrus], [X6.methyl.5.hepten.2.one (37.0%)], [ethyl.tetradecanoate (19.0%)], [CO2.PSI. (22.0%)],
    [A\_hops\_tropical], [beta.phellandrene (72.0%)], [X.E..beta.ocimene (49.0%)], [hexyl.acetate (25.5%)],
    [A\_hops\_noble], [alpha.calacorene (33.0%)], [ethyl\_octanoate (33.0%)], [phenethyl\_acetate (25.5%)],
    [A\_hops\_woody], [phenethyl\_alcohol (62.0%)], [X.E..dihydro.apofarnesal (32.5%)], [X.E..ortho.methoxy.cinnamaldehyde (18.0%)],
    [A\_esters\_all], [isopentyl\_acetate (60.0%)], [acetaldehyde (60.0%)], [terpinen.4.ol.acetate (21.5%)],
    [A\_esters\_ethac], [ethyl.phenylacetate (14.0%)], [ethyl.furoate (22.0%)], [perillyl.acetate (20.0%)],
    [A\_esters\_isoaa], [isopentyl\_acetate (70.0%)], [tau.cadinol (26.5%)], [X2E.6Z.farnesal (20.0%)],
    [A\_esters\_flower], [isoborneol (21.0%)], [terpinolene (24.5%)], [beta.phellandrene (17.5%)],
    [A\_esters\_fruity], [alpha.calacorene (14.5%)], [X.E..ortho.methoxy.cinnamaldehyde (18.0%)], [X2.phenyl.ethyl.butyrate (6.5%)],
    [F\_malt\_all], [acetaldehyde (32.0%)], [perillyl.acetate (19.0%)], [X2.acetylfuran (10.5%)],
    [F\_malt\_grain], [nerol.oxide (13.5%)], [octyl\_acetate (24.5%)], [ethyl\_propionate (12.5%)],
    [F\_malt\_bread], [terpinen.4.ol.acetate (22.0%)], [X2.acetylpyrrole (14.5%)], [X2.acetylfuran (16.0%)],
    [F\_malt\_cara], [ethyl.furoate (31.5%)], [X2.3.butanedione (19.5%)], [acetaldehyde (23.5%)],
    [F\_malt\_burn], [phenethyl\_acetate (31.0%)], [car.3.en.2.one (12.5%)], [methyl.hexadecanoate (12.5%)],
    [F\_hops\_all], [phenethyl\_acetate (70.5%)], [linalool (17.0%)], [neryl.propanoate (11.5%)],
    [F\_hops\_citrus], [furfural (39.0%)], [lactic\_acid.mg.L. (22.5%)], [X4.methyl.1.pentanol (16.0%)],
    [F\_hops\_tropical], [geraniol (31.0%)], [hexyl.acetate (48.0%)], [X.E..beta.ocimene (34.0%)],
    [F\_hops\_noble], [phenethyl\_acetate (50.0%)], [ethyl.hex..2E..enoate (22.0%)], [car.3.en.2.one (14.5%)],
    [F\_hops\_woody], [ethyl.tetradecanoate (36.5%)], [tau.muurolol (22.0%)], [ethyl\_propionate (14.0%)],
    [F\_esters\_all], [acetaldehyde (60.0%)], [n.hexanol (21.0%)], [phenethyl\_alcohol (25.5%)],
    [F\_esters\_ethac], [ethyl\_acetate (50.5%)], [n.tetradecanol (23.0%)], [MeSH (20.5%)],
    [F\_esters\_isoaa], [isopentyl\_acetate (29.0%)], [ethyl.tetradecanoate (22.5%)], [acetaldehyde (18.0%)],
    [F\_esters\_flower], [beta.phellandrene (23.5%)], [X.E..dihydro.apofarnesal (22.0%)], [terpinolene (20.5%)],
    [F\_esters\_fruity], [DES (53.0%)], [nerol (13.0%)], [X.E..ortho.methoxy.cinnamaldehyde (15.0%)],
    [acidity], [X.E..beta.damascenone (69.0%)], [n.hexanol (27.5%)], [glycerol (25.5%)],
    [bitternes], [ethyl\_octanoate (84.5%)], [phenethyl\_acetate (49.0%)], [ethyl\_decanoate (37.5%)],
    [sweetness], [ethyl\_decanoate (70.0%)], [ethyl.pentadecanoate (18.5%)], [beta.cyclohomocitral (26.0%)],
    [X4vg], [X4VG (99.5%)], [X14.hydroxy.9.epi..E..caryophyllene (13.0%)], [X13.epi.manool.oxide (13.5%)],
    [diacetyl], [eugenol (45.0%)], [ethyl\_octanoate (54.5%)], [ethyl\_decanoate (48.5%)],
    [dms], [phenethyl\_alcohol (51.5%)], [E.nerolidol (40.5%)], [X9.epi..E..caryophyllene (25.0%)],
    [metallic], [lactic\_acid.mg.L. (40.5%)], [alpha.calacorene (40.0%)], [gamma.eudesmol (23.0%)],
    [stale\_hops], [X2.undecanol (56.0%)], [n.hexanol (44.5%)], [X.E..ortho.methoxy.cinnamaldehyde (25.5%)],
    [t2n], [vinyl.caprylate (29.5%)], [beta.phellandrene (19.5%)], [DES (14.5%)],
    [orange], [camphor (81.0%)], [beta.phellandrene (42.5%)], [X1.alpha.terpineol (18.0%)],
    [coriander], [hexyl.acetate (53.5%)], [isopentyl.formate (17.5%)], [alpha.phellandrene (25.0%)],
    [clove], [limonene (65.0%)], [eucalyptol (25.5%)], [benzaldehyde (21.0%)],
    [lactic], [isopentyl\_acetate (52.0%)], [ethyl\_hexanoate (36.5%)], [alpha.humulene (37.0%)],
    [acetic], [isopentyl\_acetate (25.0%)], [ethyl.tetradecanoate (11.0%)], [n.nonanal (22.5%)],
    [barnyard], [X2.undecanol (43.5%)], [linalool.isovalerate (44.5%)], [n.hexanol (35.0%)],
    [alcohol], [ethanol..v.v. (85.5%)], [CO2.PSI. (46.0%)], [n.octanol (18.5%)],
    [aftertaste], [ethyl\_isovalerate (50.5%)], [phenethyl\_acetate (51.0%)], [acetaldehyde (33.5%)],
    [body], [ethanol..v.v. (74.5%)], [ethyl\_octanoate (20.0%)], [ethyl\_2.methyl\_butyrate (19.5%)],
    [co2], [CO2.PSI. (97.0%)], [ethyl\_octanoate (56.5%)], [furfural (45.5%)],
    [overall], [X.E.E..2.4.decadienal (17.5%)], [DMS (20.5%)], [X2.3.dihydro.farnesol (13.5%)],
  )]
  , kind: table
  )

全部有符号关联、回归、频率及置换证据见#link("../output/research_v2/q2/all_compound_target_evidence.csv")[217×50完整证据]，候选原表见#link("../output/research_v2/q2/top3_all_50_dimensions.csv")[完整150配对]，组重建不确定性见#link("../output/research_v2/q2/group_matching_uncertainty.csv")[组匹配表]。

=== A.2 三问结果与复现入口
<a.2-三问结果与复现入口>
问题一：#link("../output/research_v2/q1/oof_NestedSelector.csv")[训练内选择器的250×50折外预测]、#link("../output/research_v2/q1/predictions_fitted_processed.csv")[全250点模型拟合画像]、#link("../output/research_v2/q1/original_raw_0_6_UNIDENTIFIABLE.csv")[原始0---6未知表]、#link("../output/research_v2/q1/per_target_metrics.csv")[逐目标误差]及#link("../output/research_v2/q1/interval_per_target.csv")[区间目标表]。新输入的点预测、校准器区间和索引约定见#link("../output/research_v2/q1/interface.md")[接口说明]；首轮#link("../output/q1/predictions_oof_proxy_0_6.csv")[七档相对画像]仅为明确的历史辅助，不是更新模型预测或原始分。

问题二：附表A1提供离线完整答案；#link("../output/q2/network_nodes.csv")[节点]与#link("../output/q2/network_edges_compounds.csv")[边]是同一主数据既有描述图的记录。当前两法排名、重采样、全部反例及组证据均位于#link("../output/research_v2/q2/report.md")[问题二报告]对应的新产物中，不能以旧网络清单替换。

问题三：#link("../output/research_v2/q3/final_generated_profiles.npz")[6000谱矩阵]与#link("../output/research_v2/q3/final_generated_index.csv")[同序索引]用config与style选择各200谱；#link("../output/research_v2/q3/sensory_diagnostics.npz")[感官画像数组]保留generated、source、transferred和targets。以`migration_selected`的split=-1选全量11源代表，split=0至8对应33次C源出现，见#link("../output/research_v2/q3/migration_selected.csv")[逐源选择]、#link("../output/research_v2/q3/migration_candidates.csv.gz")[完整候选]、#link("../output/research_v2/q3/migration_profiles.npz")[候选谱数组]及#link("../output/research_v2/q3/migration_defects.csv.gz")[原单位缺陷证书]。同源双权重的完整对照见#link("../output/research_v2/q3/migration_point_comparison_summary.csv")[汇总表]。

数值环境为Python3.9.6，主seed为20261023，实际依赖和输入/代码指纹随各运行清单保存。从比赛仓库根目录执行：

```
/usr/bin/python3 赛道A-啤酒/code/research_v2/run_all.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/run_all.py --verify-only
```

完整重训与只读核验分别见#link("../output/research_v2/reproduction_checks.json")[104产物重现收据]和#link("../output/research_v2/verification_checks.json")[最终核验]；#link("../output/research_v2/audit/report.md")[独立审计]保留检查范围，协议与模型二进制不能脱离相应输入和环境单独解释。全部实际使用源码另附，本文不以精简公式代替可执行实现。

#if sys.inputs.at("body-only", default: "false") != "true" [

#pagebreak()
#set heading(outlined: false)
== 附录B 全部实际使用程序
<附录b-全部实际使用程序>
以下保留本研究所用计算、审计及呈现程序的完整文本，含历史对照与新主稿入口。源程序按版面自动折行；可执行原文件、环境及输入指纹另随私有支撑材料保存。原始赛题数据与公开来源原始缓存不重复收入论文。

=== B.1 code/01\_eda.py
<b.1-code01_eda.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
01_eda.py · 赛道A 啤酒风味数据集 探索性分析（D0 首发）
产出（论文第 2 章"数据分析与预处理"素材）：
  tables/eda_01_缺失率Top20.csv      化合物缺失情况
  tables/eda_02_风格分布.csv         tasting_category_fine 计数
  tables/eda_03_log底数核查.csv      负值列 vs 校准浓度 反推 log10/ln（题目点名的自证任务）
  tables/eda_04_缺陷阈值.csv         8.xlsx 关键缺陷化合物阈值（Q3 约束依据）
  figures/fig01_缺失率Top20.png
  figures/fig02_风格分布.png
  figures/fig03_交叉相关热力图.png    6.csv 化学×感官 44×50
  figures/fig04_感官标准化分布.png   4.csv A_*/F_* 取值分布（0-6 反变换的依据）
运行：/usr/bin/python3 01_eda.py
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---- 路径与全局样式 ----
HERE = Path(__file__).resolve().parent          # .../2026初赛/赛道A-啤酒/code
REPO = HERE.parents[0]                          # .../2026初赛/赛道A-啤酒
DATA = HERE.parents[1] / "题目" / "初赛赛题" / "赛道A" / "附件"
FIG = REPO / "output" / "figures"
TAB = REPO / "output" / "tables"
FIG.mkdir(parents=True, exist_ok=True)
TAB.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "STHeiti"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 150

def norm(s: str) -> str:
    """列名归一：小写、去非字母数字、去常见单位后缀，用于跨表字段匹配。"""
    t = re.sub(r"[^a-z0-9]", "", str(s).lower())
    for suf in ("gl", "mgl", "mgl", "vvg", "psi", "ebc", "ibu"):
        if t.endswith(suf) and len(t) > len(suf) + 2:
            t = t[: -len(suf)]
    return t

# ---- 读取 ----
df1 = pd.read_csv(DATA / "1.csv")            # 化合物丰度（250×234，含 id/风格列）
df4 = pd.read_csv(DATA / "4.csv")            # 感官标准化结果（250×53）
df6 = pd.read_csv(DATA / "6.csv")            # 化学×感官交叉相关（44×51）
thr = pd.read_excel(DATA / "8.xlsx", sheet_name="Sensory thresholds")
cal = pd.read_excel(DATA / "8.xlsx", sheet_name="Calibrated chemical dataset")

num1 = df1.select_dtypes(include=[np.number])
meta1 = [c for c in ("beer", "beer_id", "tasting_category_fine") if c in df1.columns]
comp1 = [c for c in num1.columns if c not in meta1]

# ---- 1. 缺失率 ----
miss = (num1[comp1].isna().mean() * 100).sort_values(ascending=False)
miss.round(2).to_csv(TAB / "eda_01_缺失率Top20.csv", encoding="utf-8-sig")

fig, ax = plt.subplots(figsize=(7, 4))
top = miss.head(20)[::-1]
ax.barh(top.index, top.values, color="#4C72B0")
ax.set_xlabel("缺失率 (%)")
ax.set_title("化合物缺失率 Top-20（其余 214 列缺失率≈0）")
fig.tight_layout()
fig.savefig(FIG / "fig01_缺失率Top20.png")
plt.close(fig)

# ---- 2. 风格分布 ----
style = df1["tasting_category_fine"].value_counts()
style.rename_axis("风格").rename("样本数").to_csv(TAB / "eda_02_风格分布.csv", encoding="utf-8-sig")

fig, ax = plt.subplots(figsize=(7, 4))
style.plot.bar(ax=ax, color="#55A868")
ax.set_ylabel("样本数")
ax.set_title(f"风格标签分布（{df1['tasting_category_fine'].nunique()} 类，N={len(df1)}）")
fig.tight_layout()
fig.savefig(FIG / "fig02_风格分布.png")
plt.close(fig)

# ---- 3. log 底数核查（负值列 × 8.xlsx 校准浓度）----
cal_num = cal.select_dtypes(include=[np.number])
cal_map = {}
for c in cal_num.columns:
    cal_map.setdefault(norm(c), c)

rows = []
for c in comp1:
    col = num1[c]
    if col.min() >= 0 or col.isna().all():
        continue
    cc = cal_map.get(norm(c))
    if cc is None:
        rows.append({"化合物": c, "匹配": 0})
        continue
    m = pd.concat([col, cal[cc]], axis=1, keys=["x", "y"]).dropna()
    m = m[m["y"] > 0]
    if len(m) < 30:
        rows.append({"化合物": c, "匹配": len(m)})
        continue
    x, y = m["x"].values, m["y"].values
    r2 = {}
    for base, tag in ((10, "log10"), (np.e, "ln")):
        yhat = base ** x
        ss_res = np.sum((y - yhat) ** 2)
        ss_tot = np.sum((y - y.mean()) ** 2)
        r2[tag] = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
    best = max(r2, key=lambda k: (r2[k] if not np.isnan(r2[k]) else -9))
    rows.append({"化合物": c, "匹配": len(m), "R2_log10": round(r2["log10"], 4),
                 "R2_ln": round(r2["ln"], 4), "判定": best if max(r2.values()) > 0.9 else " inconclusive"})
logchk = pd.DataFrame(rows)
logchk.to_csv(TAB / "eda_03_log底数核查.csv", index=False, encoding="utf-8-sig")
ok = logchk[logchk["判定"].isin(["log10", "ln"])] if "判定" in logchk else pd.DataFrame()
verdict = "无匹配对，需人工对齐字段名" if ok.empty else (
    f"{len(ok)} 列可判定；{(ok['判定']=='log10').sum()} 列支持 log10、{(ok['判定']=='ln').sum()} 列支持 ln")
print(f"[log 底数] 负值列 {len(logchk)}，{verdict}")

# ---- 4. 缺陷化合物阈值表（Q3 约束）----
keys = ("DMS", "diacetyl", "butanedione", "4VG", "vinylguaiacol", "nonenal", "stale", "hops")
mask = thr.apply(lambda r: r.astype(str).str.contains("|".join(keys), case=False, na=False).any(), axis=1)
defect = thr[mask]
defect_cols = [c for c in ["chemical_name", "field_name_R", "unit", "off_flavors",
                           "threshold_mean", "threshold_median"] if c in thr.columns]
defect[defect_cols].to_csv(TAB / "eda_04_缺陷阈值.csv", index=False, encoding="utf-8-sig")
print(f"[缺陷阈值] 命中 {len(defect)} 行 → eda_04_缺陷阈值.csv")

# ---- 5. 交叉相关热力图（6.csv）----
mat = df6.set_index(df6.columns[0])
mat = mat.apply(pd.to_numeric, errors="coerce")
fig, ax = plt.subplots(figsize=(11, 7))
im = ax.imshow(mat.values, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
ax.set_xticks(range(mat.shape[1]))
ax.set_xticklabels(mat.columns, rotation=90, fontsize=6)
ax.set_yticks(range(mat.shape[0]))
ax.set_yticklabels(mat.index, fontsize=6)
ax.set_title(f"化学/理化指标 × 感官属性 交叉相关（{mat.shape[0]}×{mat.shape[1]}，官方 6.csv）")
fig.colorbar(im, ax=ax, shrink=0.8, label="Spearman ρ")
fig.tight_layout()
fig.savefig(FIG / "fig03_交叉相关热力图.png")
plt.close(fig)

# ---- 6. 感官标准化分布（4.csv）----
a_cols = [c for c in df4.columns if c.startswith("A_")]
f_cols = [c for c in df4.columns if c.startswith("F_")]
fig, ax = plt.subplots(figsize=(7, 4))
ax.hist(df4[a_cols].values.ravel(), bins=60, alpha=0.6, label=f"Aroma {len(a_cols)} 维")
ax.hist(df4[f_cols].values.ravel(), bins=60, alpha=0.6, label=f"Flavour {len(f_cols)} 维")
ax.set_xlabel("标准化评分（4.csv，非原始 0-6）")
ax.set_ylabel("频数")
ax.set_title("感官评分标准化分布（Q1 反变换回 0-6 的依据）")
ax.legend()
fig.tight_layout()
fig.savefig(FIG / "fig04_感官标准化分布.png")
plt.close(fig)

# ---- 控制台小结 ----
print(f"[形状] 1.csv {df1.shape} | 4.csv {df4.shape} | 6.csv {mat.shape} | 风格 {df1['tasting_category_fine'].nunique()} 类")
print(f"[缺失] 均值 {num1[comp1].isna().mean().mean()*100:.2f}% | 最重 {miss.index[0]} {miss.iloc[0]:.1f}%")
print(f"[负值列] {(num1[comp1].min() < 0).sum()} / {len(comp1)}")
print("产出：figures 4 张 + tables 4 份")
```

=== B.2 code/check\_main\_v2.py
<b.2-codecheck_main_v2.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check manuscript provenance and unchanged evidence, without rerunning models.

Stdlib only. Run after render_main_v2.py. This is document/integrity validation,
not an additional run of the 1112-check independent scientific audit.
AI-assisted development: DeepSeek Harness, gpt-6.1-sol, 2026-10-24.
"""
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
PAPER = ROOT / 'paper'
OUT = ROOT / 'output/manuscript_v2'
RESEARCH = ROOT / 'output/research_v2'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    checks = []

    def check(name, condition, details=None):
        checks.append({'check': name, 'status': 'pass' if condition else 'fail', 'details': details})

    snapshot = load(OUT / 'input_snapshot.json')
    changed = [p for p, expected in snapshot['files'].items()
               if not (REPO / p).is_file() or sha256(REPO / p) != expected]
    check('preexisting_paper_code_and_research_files_unchanged', not changed,
          {'count': len(snapshot['files']), 'changed': changed})

    frozen = load(RESEARCH / 'baseline_manifest.json')
    changed = [p for p, expected in frozen['files'].items()
               if not (REPO / p).is_file() or sha256(REPO / p) != expected]
    check('frozen_206_files_unchanged', not changed, {'count': len(frozen['files']), 'changed': changed})
    check('protocol_unchanged', sha256(ROOT / 'code/research_v2/protocol.json') == frozen['protocol_sha256'])
    gate_changed = [p for p, expected in frozen['stage_one_gate_hashes'].items()
                    if sha256(RESEARCH / 'evidence' / p) != expected]
    check('frozen_four_evidence_gates_unchanged', not gate_changed, gate_changed)

    replay = load(RESEARCH / 'reproduction_checks.json')
    audit = load(RESEARCH / 'audit/checks.json')
    check('existing_scientific_audit_receipt_passed', audit['complete_audit'] and
          audit['status'] == 'passed' and audit['check_count'] == 1112 and audit['failure_count'] == 0,
          'Existing scientific audit receipt; not a new scientific audit.')
    artifacts = replay['scientific_replay']['artifacts']
    changed = [a['artifact'] for a in artifacts
               if sha256(RESEARCH / a['artifact']) != a['sha256_after']]
    check('104_scientific_artifacts_still_match_replay', len(artifacts) == 104 and not changed, changed)
    changed = [p for p, expected in replay['source_tree_sha256'].items()
               if sha256(ROOT / 'code/research_v2' / p) != expected]
    check('v2_scientific_source_tree_unchanged', not changed,
          {'count': len(replay['source_tree_sha256']), 'changed': changed})

    render = load(PAPER / '主稿_v2排版检查.json')
    check('renderer_used_current_source', sha256(ROOT / render['source']) == render['source_sha256'])
    check('renderer_fingerprint_current', sha256(ROOT / 'code/render_main_v2.py') == render['renderer_sha256'])
    changed = [p for p, expected in render['source_appendix_hashes'].items()
               if sha256(REPO / p) != expected]
    check('all_printed_programs_match_executable_sources', not changed,
          {'programs': render['source_appendix_program_count'], 'changed': changed})
    changed = [p for p, expected in render['deliverable_sha256'].items()
               if sha256(ROOT / p) != expected]
    check('delivered_docx_and_pdfs_match_render_receipt', not changed, changed)
    check('body_with_references_and_short_appendix_within_30_pages',
          0 < render['main_plus_reference_and_short_appendix_pages'] <= 30,
          render['main_plus_reference_and_short_appendix_pages'])
    check('docx_has_native_equations_and_images', render['docx_native_math_elements'] > 10
          and render['docx_embedded_images'] >= 5,
          {'math': render['docx_native_math_elements'], 'images': render['docx_embedded_images']})

    source = (PAPER / '主稿_v2.md').read_text(encoding='utf-8')
    body_pdf = (OUT / '正文PDF提取.txt').read_text(encoding='utf-8')
    for label, pattern in [('Q1_RMSE', r'0\.480(?:869|9)'),
                           ('Q1_primary', r'0\.861(?:376|4)'),
                           ('Q1_coverage', r'89\.104'),
                           ('Q2_frequency', r'0\.329(?:867|9)'),
                           ('Q3_real_baseline', r'0\.565(?:849|8)'),
                           ('Q3_main_distance', r'0\.645(?:666|7)')]:
        check('core_result_present_in_source_and_pdf/' + label,
              bool(re.search(pattern, source)) and bool(re.search(pattern, body_pdf)))
    check('no_local_identity_in_visible_body', not re.search(r'b612-lp|/Users/|B612-LP', body_pdf))
    for forbidden in ['核心须人工完成', 'AI受限']:
        check('no_unrequested_restriction_boilerplate/' + forbidden, forbidden not in source)

    with zipfile.ZipFile(ROOT / render['docx']) as archive:
        check('docx_crc_and_xml_valid', archive.testzip() is None)
        xml = archive.read('word/document.xml').decode('utf-8')
        check('docx_page_number_restart_and_toc', 'TOC ' in xml and 'w:start="1"' in xml)
        metadata = archive.read('docProps/core.xml').decode('utf-8')
        check('docx_metadata_anonymous', not re.search(r'b612-lp|B612-LP', metadata))
    notice = render['ai_notice']
    check('ai_disclosure_matches_rendered_source', sha256(ROOT / notice['source']) == notice['source_sha256']
          and sha256(ROOT / notice['pdf']) == notice['pdf_sha256'])
    figure = load(OUT / 'figure_checks.json')
    check('workflow_figure_source_current', sha256(ROOT / 'code/plot_main_v2.py') == figure['source_sha256'])

    failures = [item for item in checks if item['status'] == 'fail']
    report = {'status': 'fail' if failures else 'pass',
              'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'scope': 'Document rendering/provenance and preservation checks only; no model fitting or new external validation.',
              'check_count': len(checks), 'failure_count': len(failures), 'checks': checks,
              'manuscript_sha256': sha256(PAPER / '主稿_v2.md'), 'checker_sha256': sha256(Path(__file__))}
    (OUT / 'integration_checks.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'checks'}, ensure_ascii=False, indent=2))
    if failures:
        raise AssertionError(json.dumps(failures, ensure_ascii=False))


if __name__ == '__main__':
    main()
```

=== B.3 code/package\_draft.py
<b.3-codepackage_draft.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Package the private draft and derived results, never official raw attachments.
Run after model reproduction and document rendering. Requires only stdlib.
"""
import json
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
PAPER = ROOT / 'paper'


def main():
    files = []
    files += [p for p in (ROOT/'code').glob('*')
              if p.is_file() and p.suffix in ['.py', '.txt'] and p.name != '01_eda.py']
    for folder in ['q1', 'q2', 'q3', 'audit']:
        files += [p for p in (ROOT/'output'/folder).rglob('*')
                  if p.is_file() and '__pycache__' not in p.parts
                  and p.suffix not in ['.pyc', '.log'] and p.name != '.DS_Store']
    for name in ['integration_checks.json', 'input_sha256.json', 'reproduce.log',
                 'reproduction_consistency.json', 'ai_annotation_checks.json']:
        p = ROOT/'output'/name
        if p.exists():
            files.append(p)
    for name in ['初稿_v1.md', '初稿_v1_含源码.md', '初稿_v1_排版.typ',
                 '论文证据映射.md', '初稿交付说明.md', '排版检查.json',
                 'AI工具使用详情说明.md', 'AI工具使用详情说明.pdf', 'AI工具使用详情说明_排版.typ',
                 '啤酒风味建模论文_初稿_v1.pdf', '啤酒风味建模论文_初稿_v1.docx']:
        p = PAPER/name
        if not p.is_file():
            raise FileNotFoundError(p)
        files.append(p)
    files = sorted(set(files))
    entries = []
    for p in files:
        rel = p.relative_to(REPO).as_posix()
        if '/附件/' in rel:
            raise AssertionError('Refusing to package official raw input: ' + rel)
        entries.append({'path': rel, 'bytes': p.stat().st_size,
                        'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    manifest = {'type': 'private draft supporting materials',
                'official_raw_attachments_included': False,
                'files': entries}
    manifest_path = PAPER/'支撑材料清单.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    destination = PAPER/'啤酒风味建模_初稿支撑材料.zip'
    with zipfile.ZipFile(destination, 'w', compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as archive:
        for p in files + [manifest_path]:
            archive.write(p, p.relative_to(REPO).as_posix())
        archive.writestr('题目/初赛赛题/赛道A/附件/放置官方附件.txt',
                         '请在本目录放置官方1.csv、2.csv、3.xlsx、4.csv、5.csv、6.csv、7.csv、8.xlsx。\n'
                         '包中不重复分发官方原始数据。\n')
        archive.writestr('README.txt',
                         '先阅读赛道A-啤酒/paper/初稿交付说明.md。\n'
                         '放入官方附件后运行：python3 赛道A-啤酒/code/run_all.py\n'
                         '原始0–6评分不可识别；七档表是明确标注的相对等级。\n'
                         '本包仅供本队私有使用，不是已提交版本。\n')
    with zipfile.ZipFile(destination) as archive:
        if archive.testzip() is not None:
            raise AssertionError('ZIP CRC check failed')
        for item in entries:
            if hashlib.sha256(archive.read(item['path'])).hexdigest() != item['sha256']:
                raise AssertionError('Archive checksum mismatch: ' + item['path'])
        raw_names = {'1.csv','2.csv','3.xlsx','4.csv','5.csv','6.csv','7.csv','8.xlsx'}
        if any(Path(n).name in raw_names and '/附件/' in n for n in archive.namelist()):
            raise AssertionError('Raw attachment unexpectedly packaged')
    print(json.dumps({'archive': str(destination.relative_to(REPO)),
                      'files': len(entries), 'bytes': destination.stat().st_size,
                      'crc_and_sha256': 'passed', 'official_raw_data': 'excluded'},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
```

=== B.4 code/plot\_main\_v2.py
<b.4-codeplot_main_v2.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Draw the main-manuscript research route; does not fit or change any model.

Run with the native model environment: /usr/bin/python3 code/plot_main_v2.py
AI-assisted presentation: DeepSeek Harness, gpt-6.1-sol, 2026-10-24.
"""
from pathlib import Path
import json
import hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/manuscript_v2'


def draw_network():
    """Re-present frozen edges/communities with constant, non-supervised sizes."""
    import importlib.util
    import pandas as pd
    path = ROOT / 'code/q2_publication_figures.py'
    spec = importlib.util.spec_from_file_location('legacy_q2_presentation', str(path))
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    original = ROOT / 'output/q2'
    inputs = [original / name for name in ['network_nodes.csv', 'network_edges_compounds.csv',
                                           'run_manifest.json']]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    nodes = pd.read_csv(inputs[0], usecols=['feature', 'network_name', 'degree',
                                          'weighted_degree', 'community'])
    edges = pd.read_csv(inputs[1])
    manifest = json.loads(inputs[2].read_text(encoding='utf-8'))
    display_nodes = nodes.copy()
    display_nodes['top3_dimension_count'] = 0  # Visual size only; source table unchanged.
    legacy.OUT = OUT
    generated = []
    linked = nodes.loc[nodes['degree'].gt(0)].copy()
    groups = linked.groupby('community', sort=True).size().sort_values(ascending=False, kind='stable').index[:6]
    representatives = [linked.loc[linked['community'].eq(group)].sort_values(
        ['degree', 'weighted_degree', 'feature'], ascending=[False, False, True]).iloc[0]
        for group in groups]

    def save_uniform_network(fig, unused_stem):
        import re
        ax = fig.axes[0]
        for item in list(ax.texts):
            if isinstance(item, matplotlib.text.Annotation):
                item.remove()
        for item in list(fig.texts):
            if re.match(r'^[1-6]  ', item.get_text()):
                item.remove()
            elif 'size: Top-3 usage' in item.get_text():
                item.set_text('Color: community; equal node sizes; labels: X-only degree representatives.')
        offsets = ax.collections[0].get_offsets()
        assert len(offsets) == len(linked) == 69
        positions = dict(zip(linked['feature'], offsets))
        for i, row in enumerate(representatives):
            ax.annotate(str(i + 1), positions[row['feature']], xytext=(7, 7),
                        textcoords='offset points', fontsize=9, ha='center', va='center',
                        bbox=dict(boxstyle='circle,pad=.12', fc='white', ec='#333333', lw=.6),
                        arrowprops=dict(arrowstyle='-', color='#555555', lw=.5), zorder=4)
            fig.text(.075 + .49 * (i // 3), .182 - .040 * (i % 3),
                     '%d  %s' % (i + 1, row['network_name']), fontsize=9)
        for item in fig.findobj(matplotlib.text.Text):
            assert item.get_fontsize() >= 9
        for suffix in ['png', 'pdf']:
            dest = OUT / ('共表达结构.' + suffix)
            fig.savefig(dest, dpi=320, facecolor='white')
            generated.append(dest.name)
        plt.close(fig)

    legacy.write_formats = save_uniform_network
    legacy.network(display_nodes, edges, manifest)
    assert hashes == {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    return {'input_sha256': hashes, 'files': generated, 'nodes': len(nodes), 'edges': len(edges),
            'node_size': 'constant; no historical Top3 or target information used for size',
            'label_rule': 'highest-degree member in each of six largest non-isolated X-only communities; ties weighted degree then field name',
            'label_features': [str(row['feature']) for row in representatives],
            'layout': 'same frozen graph and community layout; presentation only'}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'Arial Unicode MS', 'axes.unicode_minus': False,
                         'pdf.fonttype': 42, 'font.size': 11})
    fig, ax = plt.subplots(figsize=(13.4, 7.5))
    fig.patch.set_facecolor('white')
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    dark, accent, soft = '#1C2C3C', '#325E80', '#F1F5F8'

    def box(x, y, w, h, title, text, fill=soft):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.008,rounding_size=0.012',
                                   linewidth=1.15, edgecolor=accent, facecolor=fill))
        ax.text(x + w / 2, y + h - 0.037, title, ha='center', va='top', color=dark,
                fontsize=18, weight='bold')
        ax.text(x + w / 2, y + h / 2 - 0.018, text, ha='center', va='center', color=dark,
                fontsize=16, linespacing=1.5)

    def arrow(start, end):
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle='-|>', mutation_scale=13,
                                     linewidth=1.1, color=accent, shrinkA=3, shrinkB=3))

    box(0.015, 0.66, 0.27, 0.25, '附件核验与来源对应',
        '250款 × 231特征，50响应\n唯一 beer 对齐\n同批公开表仅用于溯源')
    box(0.015, 0.26, 0.27, 0.28, '语义与评价门禁',
        '逐品评员处理后聚合的 Y\n变换、单位、未知公式分开\n沿用 split；训练内拟合')
    arrow((0.15, 0.66), (0.15, 0.54))

    methods = [
        (0.69, 'Q1 预测与校准', '5外折 × 3内折；六候选内选\nproper160 / cal40 独立校准'),
        (0.405, 'Q2 条件关联与稳定性', '217单分子；风格残差化\n分层重采样＋组/单列置换'),
        (0.12, 'Q3 生成与受限迁移', 'A生成 / B识别 / C真实留出\n同样本数距离；64候选/Pareto'),
    ]
    outputs = [
        ('响应预测与边际区间', '原始0—6保持 NA\n薄弱维度与OOD失败保留'),
        ('全部50维候选与频率', '共表达图＋共线替代组\n统计候选，不作因果清单'),
        ('三风格谱与11源迁移', '已观测化学端点不增；NA单列\n近中心不等于更真实或转换成功'),
    ]
    for (y, title, text), (otitle, otext) in zip(methods, outputs):
        box(0.36, y, 0.285, 0.22, title, text)
        box(0.715, y, 0.27, 0.22, otitle, otext, fill='#FAFAFA')
        arrow((0.285, 0.40), (0.36, y + 0.11))
        arrow((0.645, y + 0.11), (0.715, y + 0.11))

    ax.text(0.5, 0.038, '独立核算与保存重放贯穿三问；新批次、原始评分、盲品与酿造属于后续现实验证。',
            ha='center', va='center', color=dark, fontsize=14)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.99)
    for suffix in ['png', 'pdf']:
        fig.savefig(OUT / ('研究路线.' + suffix), dpi=260, facecolor='white', bbox_inches='tight')
    plt.close(fig)
    network = draw_network()
    report = {'scope': 'Presentation only; no experimental values or scientific outputs changed.',
              'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'files': ['研究路线.png', '研究路线.pdf'] + network['files'], 'network': network}
    (OUT / 'figure_checks.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
```

=== B.5 code/q1\_interface.py
<b.5-codeq1_interface.py>
```
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Q1 sensory prediction API; Python 3.9. Inputs retain attachment-1 storage scale."""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd


def predict_profiles(frame, model_path=None):
    """Return 50 continuous standardized panel targets, never original 0-6 scores.

    frame: DataFrame with every chemical feature in attachment 1; metadata ignored.
    Model includes fold-trained (or final all-data-trained) imputation and scaling.
    """
    if model_path is None:
        model_path = Path(__file__).resolve().parents[1] / 'output/q1/model.joblib'
    bundle = joblib.load(model_path)
    missing = sorted(set(bundle['features']) - set(frame.columns))
    if missing:
        raise ValueError('Missing chemical feature columns: ' + ', '.join(missing))
    x = frame.loc[:, bundle['features']].apply(pd.to_numeric, errors='raise')
    if np.isinf(x.to_numpy()).any():
        raise ValueError('Infinite chemical values are not supported')
    return pd.DataFrame(bundle['model'].predict(x), columns=bundle['targets'], index=frame.index)


def proxy_grades(standardized_predictions, model_path=None):
    """Arbitrary ECDF seven-bin relative grades, NOT recovered panel scores."""
    if model_path is None:
        model_path = Path(__file__).resolve().parents[1] / 'output/q1/model.joblib'
    b = joblib.load(model_path)
    out = {}
    for name in b['targets']:
        ref = np.asarray(b['label_reference'][name])
        v = standardized_predictions[name].to_numpy()
        # Midrank ECDF deals symmetrically with tied labels; 7 equal probability bins.
        percentile = (np.searchsorted(ref, v, side='left') + np.searchsorted(ref, v, side='right')) / (2.0 * len(ref))
        out[name] = np.clip(np.floor(7 * percentile), 0, 6).astype(int)
    return pd.DataFrame(out, index=standardized_predictions.index)
```

=== B.6 code/q1\_sensitivity.py
<b.6-codeq1_sensitivity.py>
```
#!/usr/bin/python3
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Supplemental fixed-specification diagnostics; does not overwrite primary nested-CV results."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
    os.environ[k]='1'
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import KFold
from q1_train import metrics, SEED

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'赛道A-啤酒/output/q1'
DATA=ROOT/'题目/初赛赛题/赛道A/附件'

def main():
    b=joblib.load(OUT/'model.joblib');raw=pd.read_csv(DATA/'1.csv');panel=pd.read_csv(DATA/'4.csv').set_index('beer').loc[raw.beer]
    x=raw[b['features']];y=panel[b['targets']].to_numpy();scale=y.std(0)
    folds=list(KFold(5,shuffle=True,random_state=SEED).split(x))
    masked={r:np.empty_like(y) for r in [.05,.10,.20]}
    permuted=np.empty_like(y);yp=y[np.random.RandomState(SEED+2).permutation(len(y))]
    grades_affine=np.empty_like(y,dtype=int)
    # ExtraTrees fixed final specification; repeat downstream after selection, not new nested evidence.
    for fold,(tr,te) in enumerate(folds):
        model=clone(b['model']).fit(x.iloc[tr],y[tr])
        for r in masked:
            xt=x.iloc[te].copy();rng=np.random.RandomState(SEED+1000+fold)
            mask=rng.rand(*xt.shape)<r;xt=xt.mask(mask)
            masked[r][te]=model.predict(xt)
        null=clone(b['model']).fit(x.iloc[tr],yp[tr]);permuted[te]=null.predict(x.iloc[te])
        oof=pd.read_csv(OUT/'predictions_oof_standardized.csv')[b['targets']].to_numpy()[te]
        low=y[tr].min(0);high=y[tr].max(0)
        grades_affine[te]=np.clip(np.floor(6*(oof-low)/(high-low)+.5),0,6).astype(int)
    rows=[]
    for r,pred in masked.items():
        rows.append(dict(scenario='additional_test_only_MCAR_mask_%d_percent'%round(r*100),**metrics(y,pred,scale)))
    rows.append(dict(scenario='permuted_label_rows_final_ExtraTrees_negative_control',**metrics(yp,permuted,scale)))
    pd.DataFrame(rows).to_csv(OUT/'supplemental_sensitivity.csv',index=False)
    ecdf=pd.read_csv(OUT/'predictions_oof_proxy_0_6.csv')[b['targets']].to_numpy()
    agree=[]
    for j,t in enumerate(b['targets']):
        agree.append({'target':t,'exact_grade_agreement':float(np.mean(ecdf[:,j]==grades_affine[:,j])),'mean_absolute_grade_difference':float(np.mean(abs(ecdf[:,j]-grades_affine[:,j]))),'status':'both arbitrary; neither is a recovered raw panel scale'})
    pd.DataFrame(agree).to_csv(OUT/'proxy_anchor_sensitivity.csv',index=False)
    pd.concat([raw[['beer']],pd.DataFrame(grades_affine,columns=b['targets'])],axis=1).to_csv(OUT/'predictions_oof_proxy_minmax_NOT_RAW.csv',index=False)
    ridge=pd.read_csv(OUT/'oof_Ridge.csv')[b['targets']].to_numpy()
    rowerr=np.mean((ridge-y)**2,axis=1)
    diagnostic=raw[['beer','tasting_category_fine']].copy();diagnostic['ridge_row_mse']=rowerr
    diagnostic['max_abs_stored_chemical']=np.nanmax(abs(x.to_numpy()),axis=1)
    diagnostic.sort_values('ridge_row_mse',ascending=False).to_csv(OUT/'ridge_outlier_diagnostic.csv',index=False)
    result={'ecdf_vs_affine_grade_exact_agreement':float(np.mean(ecdf==grades_affine)),
            'ecdf_vs_affine_grade_mean_abs_difference':float(np.mean(abs(ecdf-grades_affine))),
            'largest_ridge_error_beer':int(raw.beer.iloc[np.argmax(rowerr)]),
            'largest_ridge_error_mse_share':float(rowerr.max()/rowerr.sum()),
            'all_primary_predictions_finite':bool(np.isfinite(ridge).all())}
    (OUT/'supplemental_summary.json').write_text(json.dumps(result,indent=2))
    print(pd.DataFrame(rows).to_string(index=False));print(result)

if __name__=='__main__':main()
```

=== B.7 code/q1\_train.py
<b.7-codeq1_train.py>
```
#!/usr/bin/python3
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Reproducible Q1 audit, nested CV, predictions, scorecard interface (Python 3.9)."""
import os
for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[key] = '1'
import json
import re
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import openpyxl
import sklearn
from scipy.stats import spearmanr
from sklearn.base import clone
from sklearn.compose import TransformedTargetRegressor
from sklearn.cross_decomposition import PLSRegression
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from q1_interface import proxy_grades

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
OUT = ROOT / '赛道A-啤酒/output/q1'
OUT.mkdir(parents=True, exist_ok=True)
SEED = 20261023

def pipeline(est):
    return Pipeline([('imputer', SimpleImputer(strategy='median', add_indicator=True)),
                     ('scaler', StandardScaler()),
                     ('reg', TransformedTargetRegressor(regressor=est, transformer=StandardScaler()))])

def candidates():
    return {
      'Mean': (pipeline(DummyRegressor(strategy='mean')), {}),
      'Ridge': (pipeline(Ridge()), {'reg__regressor__alpha':[1., 10., 100., 1000.]}),
      'PLS': (pipeline(PLSRegression(scale=False, max_iter=500)), {'reg__regressor__n_components':[2, 5, 10]}),
      'ExtraTrees': (pipeline(ExtraTreesRegressor(n_estimators=120, min_samples_leaf=3, max_features=0.7, random_state=SEED, n_jobs=1)), {'reg__regressor__min_samples_leaf':[3, 8]})
    }

def score(est, x, y):
    # Denominator is fitted only to this training fold's labels, never validation labels.
    pred = est.predict(x)
    scale = est.named_steps['reg'].transformer_.scale_
    return -float(np.mean(((np.asarray(y)-pred)/scale)**2))

def metrics(y, pred, scale):
    return {'rmse':float(np.sqrt(mean_squared_error(y,pred))),
            'mae':float(mean_absolute_error(y,pred)),
            'macro_r2':float(r2_score(y,pred,multioutput='uniform_average')),
            'macro_spearman':float(np.nanmean([spearmanr(y[:,j],pred[:,j]).statistic if np.std(pred[:,j])>1e-12 else 0. for j in range(y.shape[1])])),
            'macro_nrmse':float(np.mean(np.sqrt(np.mean((y-pred)**2,axis=0))/scale))}

def main():
    start=time.time()
    # Read every cell of every attachment; metadata 2/5/6/7/8 is audit-only.
    csv={k:pd.read_csv(DATA/('%d.csv'%k)) for k in [1,2,4,5,6,7]}
    wb3=openpyxl.load_workbook(DATA/'3.xlsx',data_only=False)
    wb8=pd.read_excel(DATA/'8.xlsx',sheet_name=None)
    chem=csv[1]; panel=csv[4]
    assert chem.beer.is_unique and panel.beer.is_unique
    assert set(chem.beer)==set(panel.beer)==set(csv[7].beer)
    panel=panel.set_index('beer').loc[chem.beer].reset_index()
    assert chem.tasting_category_fine.equals(panel.tasting_category_fine)
    features=chem.columns[3:].tolist(); targets=panel.columns[3:].tolist()
    x=chem[features]; y=panel[targets].to_numpy(float)
    assert np.isfinite(y).all()
    scale=y.std(axis=0,ddof=0)
    summary_headers=[c.value for c in wb3['summary'][1]]
    aliases={'A_ester_fruity':'A_esters_fruity','F_ester_fruity':'F_esters_fruity','4vg':'X4vg'}
    mapping=[]
    for i,h in enumerate(summary_headers[1:-1],start=2):
        source=aliases.get(h,h); assert source in targets
        formula=wb3['summary'].cell(2,i).value
        intended=formula.replace('$AG$76','$AG$90') if h=='barnyard' else formula
        mapping.append({'summary_name':h,'target':source,'formula_as_supplied':formula,'intended_formula':intended})
    pd.DataFrame(mapping).to_csv(OUT/'target_mapping.csv',index=False)
    # Card-level acetaldehyde fields are absent from summary and trained panel data.
    card_missing=pd.DataFrame([{'card_field':'A_acetaldehyde','cell':'Q45','status':'unobserved_panel_label'}, {'card_field':'F_acetaldehyde','cell':'AG45','status':'unobserved_panel_label'}])
    card_missing.to_csv(OUT/'unobserved_card_targets.csv',index=False)
    # Exhaustively inspect mark-selection cells, not the printed numerical legends.
    marks={}
    for ws in wb3.worksheets[:-1]:
        marks[ws.title]=[(ws.cell(r,c).coordinate,str(ws.cell(r,c).value)) for r in [7,20,33,45,50,54,58,62,68,72,76,82,86,90,94] for c in [3,5,7,9,11,13,15,19,21,23,25,27,29,31] if ws.cell(r,c).value is not None]
    calibrated=wb8['Calibrated chemical dataset'].set_index('beer').loc[chem.beer]
    transform_rows=[]
    for f in calibrated.columns:
        if f not in features:continue
        raw=pd.to_numeric(calibrated[f],errors='coerce').to_numpy(); stored=x[f].to_numpy(); ok=(raw>0)&np.isfinite(raw)&np.isfinite(stored)
        logerr=np.median(np.abs(np.log10(raw[ok])-stored[ok])) if ok.any() else None
        ident=np.median(np.abs(raw[ok]-stored[ok])) if ok.any() else None
        transform_rows.append({'feature':f,'n_positive_pairs':int(ok.sum()),'median_abs_error_log10':logerr,'median_abs_error_identity':ident})
    pd.DataFrame(transform_rows).to_csv(OUT/'chemical_scale_audit.csv',index=False)
    audit={'seed':SEED,'python':os.sys.version,'sklearn':sklearn.__version__,
      'csv_shapes':{str(k):list(d.shape) for k,d in csv.items()},
      'xlsx8_sheets':{k:list(d.shape) for k,d in wb8.items()},
      'workbook3_sheets':wb3.sheetnames,'card_actual_marks':marks,
      'sample_key':'beer','all_ids_unique':bool(chem.beer.is_unique and panel.beer.is_unique),
      'rowwise_beer_alignment':bool(chem.beer.equals(csv[4].beer) and chem.beer.equals(csv[7].beer)),
      'beer_id_duplicate_counts':{str(k):int(csv[k].beer_id.duplicated().sum()) for k in [1,4,7]},
      'chemical_duplicate_rows':int(x.duplicated().sum()),'target_duplicate_rows':int(panel[targets].duplicated().sum()),
      'label_missing':int(panel[targets].isna().sum().sum()),'chemical_missing':int(x.isna().sum().sum()),
      'chemical_missing_by_column':{k:int(v) for k,v in x.isna().sum().items() if v},
      'forum_all_missing':csv[7].columns[csv[7].isna().all()].tolist(),
      'panel_target_mean_range':[float(y.mean(0).min()),float(y.mean(0).max())],
      'panel_target_sd_range':[float(scale.min()),float(scale.max())],
      'raw_scale_identifiable':False,'no_external_models_used':True}
    (OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    pd.DataFrame({'target':targets,'mean':y.mean(0),'sd_population':scale,'min':y.min(0),'max':y.max(0),'unique':panel[targets].nunique().values}).to_csv(OUT/'target_distribution.csv',index=False)
    outer=list(KFold(5,shuffle=True,random_state=SEED).split(x))
    models=candidates(); oofs={k:np.zeros_like(y) for k in models}; selected=np.zeros_like(y)
    folds=[]; tuning=[]; winners=[]; fold_id=np.zeros(len(x),dtype=int)
    for fold,(tr,te) in enumerate(outer,1):
        fold_id[te]=fold
        choices={}
        for name,(base,grid) in models.items():
            search=GridSearchCV(base,grid,scoring=score,cv=KFold(3,shuffle=True,random_state=SEED+fold),n_jobs=1,refit=True,error_score='raise')
            search.fit(x.iloc[tr],y[tr]); pred=search.predict(x.iloc[te]);oofs[name][te]=pred
            choices[name]=search
            met=metrics(y[te],pred,y[tr].std(0))
            folds.append(dict(model=name,fold=fold,n_train=len(tr),n_test=len(te),**met))
            tuning.append({'fold':fold,'model':name,'best_params':search.best_params_,'inner_neg_standardized_mse':search.best_score_})
            print('fold',fold,name,met,'params',search.best_params_,flush=True)
        name=max(choices,key=lambda n:choices[n].best_score_)
        selected[te]=oofs[name][te];winners.append(name)
    oofs['NestedSelector']=selected
    pd.DataFrame(folds).to_csv(OUT/'fold_metrics.csv',index=False)
    (OUT/'tuning.json').write_text(json.dumps(tuning,indent=2))
    pd.DataFrame({'beer':chem.beer,'outer_fold':fold_id}).to_csv(OUT/'cv_folds.csv',index=False)
    allmetrics=[]
    rng=np.random.RandomState(SEED)
    for name,pred in oofs.items():
        m=metrics(y,pred,scale)
        boot=[]
        for b in range(500):
            idx=rng.randint(0,len(y),len(y));boot.append(np.mean(np.sqrt(np.mean((y[idx]-pred[idx])**2,axis=0))/scale))
        m.update(nrmse_ci_low=float(np.quantile(boot,.025)),nrmse_ci_high=float(np.quantile(boot,.975)),model=name,evaluation='outer_5fold_oof')
        allmetrics.append(m)
        pd.concat([chem[['beer','beer_id','tasting_category_fine']],pd.DataFrame(pred,columns=targets)],axis=1).to_csv(OUT/('oof_%s.csv'%name),index=False)
    pd.DataFrame(allmetrics).to_csv(OUT/'metrics.csv',index=False)
    per=[]
    for name,pred in oofs.items():
        for j,t in enumerate(targets):
            per.append({'model':name,'target':t,'rmse':float(np.sqrt(mean_squared_error(y[:,j],pred[:,j]))),'mae':float(mean_absolute_error(y[:,j],pred[:,j])),'r2':float(r2_score(y[:,j],pred[:,j])),'spearman':float(spearmanr(y[:,j],pred[:,j]).statistic) if np.std(pred[:,j])>1e-12 else 0.,'nrmse':float(np.sqrt(mean_squared_error(y[:,j],pred[:,j]))/scale[j])})
    pd.DataFrame(per).to_csv(OUT/'per_target_metrics.csv',index=False)
    # Full-data inner CV chooses final deployment estimator; its training predictions are not CV results.
    final_searches={}
    for name,(base,grid) in models.items():
        search=GridSearchCV(base,grid,scoring=score,cv=KFold(3,shuffle=True,random_state=SEED+100),n_jobs=1,refit=True,error_score='raise').fit(x,y)
        final_searches[name]=search
    final_name=max(final_searches,key=lambda n:final_searches[n].best_score_)
    final=final_searches[final_name].best_estimator_
    bundle={'model':final,'features':features,'targets':targets,'seed':SEED,'model_name':final_name,'label_scale':'attachment4_continuous_standardized_not_raw_0_6','label_reference':{t:np.sort(y[:,j]) for j,t in enumerate(targets)},'summary_mapping':mapping}
    joblib.dump(bundle,OUT/'model.joblib',compress=3)
    fitted=final.predict(x)
    metadata=chem[['beer','beer_id','tasting_category_fine']]
    pd.concat([metadata,pd.DataFrame(fitted,columns=targets)],axis=1).to_csv(OUT/'predictions_fitted_standardized.csv',index=False)
    # OOF model selector predictions are preferred for the known 250 beers.
    pd.concat([metadata,pd.DataFrame(selected,columns=targets)],axis=1).to_csv(OUT/'predictions_oof_standardized.csv',index=False)
    # Bin thresholds in OOF outputs learned ONLY from outer training labels.
    oof_proxy=np.empty_like(selected,dtype=int)
    for tr,te in outer:
        for j in range(len(targets)):
            ref=np.sort(y[tr,j]);v=selected[te,j]
            p=(np.searchsorted(ref,v,'left')+np.searchsorted(ref,v,'right'))/(2.*len(ref))
            oof_proxy[te,j]=np.clip(np.floor(7*p),0,6)
    pd.concat([metadata,pd.DataFrame(oof_proxy,columns=targets)],axis=1).to_csv(OUT/'predictions_oof_proxy_0_6.csv',index=False)
    # Single repeat perturbation of the final specification (not a new unbiased selector).
    sensitive=[]
    repeatcv=list(KFold(5,shuffle=True,random_state=SEED+1).split(x))
    repeatpred=cross_val_predict(clone(final),x,y,cv=repeatcv,n_jobs=1)
    sensitive.append(dict(scenario='second_seed_fixed_final_specification',**metrics(y,repeatpred,scale)))
    noagg=[f for f in features if f not in ['esters_sum','aroma_hops_sum','acids_sum','sulfur_sum']]
    pred_noagg=cross_val_predict(clone(final),x[noagg],y,cv=outer,n_jobs=1)
    sensitive.append(dict(scenario='drop_four_chemical_aggregates_fixed_final_specification',**metrics(y,pred_noagg,scale)))
    # Joint label-row permutation keeps multivariate target dependence; negative control only.
    yp=y[np.random.RandomState(SEED+2).permutation(len(y))]
    nullpred=cross_val_predict(pipeline(Ridge(alpha=100.)),x,yp,cv=outer,n_jobs=1)
    sensitive.append(dict(scenario='permuted_label_rows_ridge_alpha100_negative_control',**metrics(yp,nullpred,scale)))
    # Hold all template beers out together; no example contributes to fitting/tuning.
    example_ids=[int(s.split('_')[1]) for s in wb3.sheetnames if s.startswith('beer_')]
    te=np.flatnonzero(chem.beer.isin(example_ids));tr=np.flatnonzero(~chem.beer.isin(example_ids))
    searches={}
    for name,(base,grid) in models.items():
        searches[name]=GridSearchCV(base,grid,scoring=score,cv=KFold(3,shuffle=True,random_state=SEED+200),n_jobs=1,refit=True,error_score='raise').fit(x.iloc[tr],y[tr])
    held_name=max(searches,key=lambda n:searches[n].best_score_); held=searches[held_name].predict(x.iloc[te])
    sensitive.append(dict(scenario='all_12_template_beers_held_out_together',**metrics(y[te],held,y[tr].std(0))))
    pd.concat([metadata.iloc[te].reset_index(drop=True),pd.DataFrame(held,columns=targets)],axis=1).sort_values('beer').to_csv(OUT/'examples12_holdout_standardized.csv',index=False)
    pd.DataFrame(sensitive).to_csv(OUT/'sensitivity.csv',index=False)
    # Export exact supplied summary schema but never copy its erroneous barnyard formula.
    std_summary=pd.DataFrame({'Beer':chem.beer})
    proxy_summary=pd.DataFrame({'Beer':chem.beer})
    raw_summary=pd.DataFrame({'Beer':chem.beer})
    for row in mapping:
        j=targets.index(row['target']);h=row['summary_name']
        std_summary[h]=selected[:,j];proxy_summary[h]=oof_proxy[:,j];raw_summary[h]=np.nan
    std_summary['comments']='OUTER-FOLD prediction; standardized units, not raw 0-6'
    proxy_summary['comments']='ASSUMPTION ONLY: train-fold ECDF seven-bin rank grade; NOT original score'
    raw_summary['comments']='NA: original 0-6 scale unidentifiable from supplied blank cards and standardized labels'
    for label,df in [('standardized',std_summary),('proxy_0_6',proxy_summary),('raw_0_6_unidentifiable',raw_summary)]:
        df.sort_values('Beer').to_csv(OUT/('summary_%s_all250.csv'%label),index=False)
        df[df.Beer.isin(example_ids)].sort_values('Beer').to_csv(OUT/('summary_%s_examples12.csv'%label),index=False)
    with pd.ExcelWriter(OUT/'summary_outputs.xlsx',engine='openpyxl') as writer:
        std_summary[std_summary.Beer.isin(example_ids)].sort_values('Beer').to_excel(writer,sheet_name='summary_standardized',index=False)
        proxy_summary[proxy_summary.Beer.isin(example_ids)].sort_values('Beer').to_excel(writer,sheet_name='summary_proxy_NOT_RAW',index=False)
        raw_summary[raw_summary.Beer.isin(example_ids)].sort_values('Beer').to_excel(writer,sheet_name='summary_raw_unidentifiable',index=False)
        pd.DataFrame(mapping).to_excel(writer,sheet_name='column_mapping',index=False)
        card_missing.to_excel(writer,sheet_name='unobserved_card_targets',index=False)
    # Training-fold residual quantiles: descriptive marginal OOF errors, NOT calibrated confidence bands.
    intervals=[]
    for j,t in enumerate(targets):
        err=np.abs(y[:,j]-selected[:,j]);intervals.append({'target':t,'oof_abs_error_q90':float(np.quantile(err,.9)),'interpretation':'descriptive OOF error; not independently calibrated conformal guarantee'})
    pd.DataFrame(intervals).to_csv(OUT/'uncertainty_descriptive.csv',index=False)
    # Population differences and correlated labels do not constitute independent repetitions.
    result={'final_model':final_name,'final_params':final_searches[final_name].best_params_,'final_inner_cv_scores':{n:float(s.best_score_) for n,s in final_searches.items()},'outer_winners':winners,'example_holdout_model':held_name,'n_examples':len(te),'runtime_seconds':time.time()-start,'features':len(features),'targets':len(targets),'feature_columns':features,'target_columns':targets}
    (OUT/'run_summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    mm=pd.DataFrame(allmetrics)
    fig,ax=plt.subplots(figsize=(7,4));ax.bar(mm.model,mm.macro_nrmse,color=['#94a3b8','#2563eb','#0891b2','#059669','#7c3aed']);ax.axhline(1,color='black',ls='--',lw=.8);ax.set_ylabel('Macro normalized RMSE (OOF)');ax.tick_params(axis='x',rotation=15);fig.tight_layout();fig.savefig(OUT/'cv_comparison.png',dpi=180);plt.close(fig)
    p=pd.DataFrame(per);p=p[p.model=='NestedSelector'].sort_values('r2')
    fig,ax=plt.subplots(figsize=(8,11));ax.barh(p.target,p.r2,color='#2563eb');ax.axvline(0,color='black',lw=.8);ax.set_xlabel('Nested selector outer-fold R2');ax.tick_params(axis='y',labelsize=7);fig.tight_layout();fig.savefig(OUT/'target_r2.png',dpi=180);plt.close(fig)
    print('DONE',json.dumps({k:v for k,v in result.items() if k not in ['feature_columns','target_columns']},ensure_ascii=False),flush=True)

if __name__=='__main__':
    main()
```

=== B.8 code/q1\_validate.py
<b.8-codeq1_validate.py>
```
#!/usr/bin/python3
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Independent metric, artifact and Ridge-solver checks for Q1."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
    os.environ[k]='1'
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from q1_train import pipeline, metrics, SEED
from q1_interface import predict_profiles, proxy_grades

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'赛道A-啤酒/output/q1'
DATA=ROOT/'题目/初赛赛题/赛道A/附件'

def main():
    b=joblib.load(OUT/'model.joblib');x=pd.read_csv(DATA/'1.csv');panel=pd.read_csv(DATA/'4.csv').set_index('beer').loc[x.beer];y=panel[b['targets']].to_numpy()
    result={}
    m=pd.read_csv(OUT/'metrics.csv');folds=pd.read_csv(OUT/'cv_folds.csv')
    assert len(folds)==250 and folds.beer.is_unique
    for name in m.model:
        p=pd.read_csv(OUT/('oof_%s.csv'%name))
        assert p.beer.equals(x.beer) and np.isfinite(p[b['targets']].to_numpy()).all()
        mm=metrics(y,p[b['targets']].to_numpy(),y.std(0))
        rr=m[m.model==name].iloc[0]
        for k,v in mm.items(): assert np.isclose(v,rr[k],atol=1e-12)
    result['oof_metrics_independently_recomputed']=True
    result['all_primary_oof_predictions_finite']=True
    api=predict_profiles(x.head(4));fitted=pd.read_csv(OUT/'predictions_fitted_standardized.csv')
    assert np.allclose(api,fitted[b['targets']].head(4),rtol=1e-12,atol=1e-12)
    assert proxy_grades(api).isin(range(7)).all().all()
    result['api_matches_saved_final_predictions']=True
    try:predict_profiles(x.drop(columns=b['features'][0]))
    except ValueError: result['api_missing_column_rejected']=True
    else:raise AssertionError('missing column not rejected')
    mapping=pd.read_csv(OUT/'target_mapping.csv')
    summary=pd.read_csv(OUT/'summary_standardized_all250.csv').set_index('Beer')
    oof=pd.read_csv(OUT/'predictions_oof_standardized.csv').set_index('beer')
    for _,r in mapping.iterrows():assert np.allclose(summary.loc[oof.index,r.summary_name],oof[r.target])
    assert pd.read_csv(OUT/'summary_standardized_examples12.csv').Beer.tolist()==list(range(1,13))
    assert pd.read_csv(OUT/'summary_raw_0_6_unidentifiable_all250.csv').iloc[:,1:-1].isna().all().all()
    result['summary_all50_column_mapping_correct']=True
    result['summary12_ids_exactly_1_through_12']=True
    result['raw_0_6_unknowns_preserved']=True
    tuning=json.loads((OUT/'tuning.json').read_text());svd=np.empty_like(y)
    for fold,(tr,te) in enumerate(KFold(5,shuffle=True,random_state=SEED).split(x),1):
        alpha=[r['best_params']['reg__regressor__alpha'] for r in tuning if r['fold']==fold and r['model']=='Ridge'][0]
        est=pipeline(Ridge(alpha=alpha,solver='svd')).fit(x[b['features']].iloc[tr],y[tr]);svd[te]=est.predict(x[b['features']].iloc[te])
    saved=pd.read_csv(OUT/'oof_Ridge.csv')[b['targets']].to_numpy()
    result['ridge_svd_vs_default_max_abs_difference']=float(np.max(abs(svd-saved)))
    result['ridge_svd_rmse']=float(np.sqrt(np.mean((svd-y)**2)))
    result['n_chemical_columns']=len(b['features']);result['n_targets']=len(b['targets'])
    (OUT/'validation.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
```

=== B.9 code/q2\_network.py
<b.9-codeq2_network.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Q2: locally reproducible compound network + trained-panel feature stability.
Run from anywhere: /usr/bin/python3 .../code/q2_network.py --bootstrap 200
No network access; Python 3.9. Inputs remain read-only. Only output/q2 is written.
"""
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy import stats, linalg
from scipy.sparse.csgraph import connected_components
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / '题目' / '初赛赛题' / '赛道A' / '附件'
OUT = ROOT / '赛道A-啤酒' / 'output' / 'q2'
SEED = 20261023
METHODS = ['spearman', 'ridge', 'graph_ridge', 'consensus']
AGG = {'kcalperc', 'esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum'}
POOLS = {'color.EBC.', 'betaglucan.mg.L.', 'pH', 'protein.g.L.', 'bitterness', 'GFS', 'unfermentables', 'iron'}


def dot(a, b):
    # Avoid spurious NumPy 2/Apple Accelerate FP-status warnings.
    # All products are checked finite and tested against scalar einsum.
    z = linalg.blas.dgemm(alpha=1., a=np.asarray(a, dtype=float), b=np.asarray(b, dtype=float))
    assert np.isfinite(z).all(), 'Nonfinite matrix product'
    return z


def save(df, name):
    df.to_csv(OUT / name, index=False, encoding='utf-8-sig')


def ranks_scaled(a):
    a = np.array(a, dtype=float, copy=True)
    med = np.nanmedian(a, axis=0)
    a = np.where(np.isnan(a), med, a)
    a = stats.rankdata(a, axis=0, method='average')
    a -= a.mean(axis=0)
    sd = np.sqrt(np.mean(a * a, axis=0))
    return a / np.where(sd > 1e-12, sd, 1)


def rank_scores(a):
    # Stable ordering: descending evidence, ties resolved by original column order.
    return np.argsort(np.argsort(-a, axis=0, kind='stable'), axis=0, kind='stable') + 1


def bh(p):
    a = np.asarray(p).ravel(); order = np.argsort(a)
    q = np.minimum.accumulate((a[order] * len(a) / np.arange(1, len(a)+1))[::-1])[::-1]
    z = np.empty_like(q); z[order] = np.minimum(q, 1)
    return z.reshape(np.shape(p))


def fit(X, Y, threshold=.7, alpha=25., graph_lambda=10.):
    x = ranks_scaled(X); y = ranks_scaled(Y); n = len(x)
    cross = dot(x.T, y) / n
    C = np.clip(dot(x.T, x) / n, -1, 1)
    A = np.where(np.abs(C) >= threshold, C, 0.)
    np.fill_diagonal(A, 0)
    # Signed Laplacian: sum_edges |rho| (beta_i-sign(rho)*beta_j)^2.
    L = np.diag(np.abs(A).sum(axis=1)) - A
    gram = dot(x.T, x)
    rhs = dot(x.T, y)
    ridge = linalg.cho_solve(linalg.cho_factor(gram + alpha*np.eye(x.shape[1])), rhs)
    graph = linalg.cho_solve(linalg.cho_factor(gram + alpha*np.eye(x.shape[1]) + graph_lambda*L), rhs)
    scores = [np.abs(cross), np.abs(ridge), np.abs(graph)]
    consensus = -np.mean([rank_scores(s) for s in scores], axis=0)
    scores.append(consensus)
    return scores, (cross, ridge, graph), C


def top_idx(score):
    return np.argsort(-score, axis=0, kind='stable')[:3]


def jaccard(a, b):
    return len(set(a) & set(b)) / len(set(a) | set(b))


def communities(A):
    # Deterministic weighted greedy modularity; isolates remain singleton groups.
    W = np.abs(A).copy(); np.fill_diagonal(W, 0)
    total = W.sum()
    groups = [{i} for i in range(len(W))]
    if total == 0: return np.arange(len(W)), 0.
    e = W / total; a = e.sum(axis=1)
    active = np.ones(len(W), dtype=bool)
    while True:
        gain = 2*(e - np.outer(a, a))
        gain[~active, :] = -np.inf; gain[:, ~active] = -np.inf
        np.fill_diagonal(gain, -np.inf)
        i, j = np.unravel_index(np.argmax(gain), gain.shape)
        if gain[i, j] <= 1e-12: break
        groups[i] |= groups[j]; groups[j] = set()
        e[i, :] += e[j, :]; e[:, i] += e[:, j]
        e[j, :] = 0; e[:, j] = 0
        a[i] += a[j]; a[j] = 0; active[j] = False
    labels = np.zeros(len(W), dtype=int)
    for label, g in enumerate(sorted([g for g in groups if g], key=lambda v: (-len(v), min(v)))):
        labels[list(g)] = label
    modularity = sum(W[np.ix_(list(g), list(g))].sum()/total - (W[list(g)].sum()/total)**2 for g in groups if g)
    return labels, float(modularity)


def rationale(target, feature, origin):
    t = target.lower()
    direct = {
        'diacetyl': {'X2.3.butanedione'}, 'dms': {'DMS'}, 'x4vg': {'X4VG'},
        't2n': {'X.E..2.nonenal'}, 'acetic': {'acetic_acid.g.L.'},
        'lactic': {'lactic_acid.mg.L.'}, 'alcohol': {'ethanol..v.v.', 'isoamyl_alcohol', 'isobutanol'},
        'co2': {'CO2.PSI.'}, 'acidity': {'acetic_acid.g.L.', 'lactic_acid.mg.L.'},
        'clove': {'X4VG', 'eugenol'}, 'a_esters_isoaa': {'isopentyl_acetate'},
        'f_esters_isoaa': {'isopentyl_acetate'}, 'a_esters_ethac': {'ethyl_acetate'},
        'f_esters_ethac': {'ethyl_acetate'}, 'a_esters_flower': {'phenethyl_acetate', 'phenethyl_alcohol'},
        'f_esters_flower': {'phenethyl_acetate', 'phenethyl_alcohol'},
        'barnyard': {'X4.ethyl.phenol', 'X4.ethyl.guaiacol'},
    }
    if feature in direct.get(t, set()):
        return 'direct_chemical_hypothesis', '名称/已知感官机制相符；仍需浓度阈值与干预验证，非因果证明'
    if ('hops' in t or t in {'orange', 'coriander'}) and origin == 'Hops':
        return 'class_level_plausible', '酒花来源与香气家族一致；单体感官贡献不能由共表达唯一识别'
    if 'esters' in t and ('ethyl' in feature or 'acetate' in feature or 'lactate' in feature):
        return 'class_level_plausible', '酯类与果香/花香家族一致；可能是共同发酵代谢标记'
    if 'malt' in t and origin == 'Malt':
        return 'class_level_plausible', '麦芽来源与麦芽/烘焙家族相符；允许风格混杂与共线替代'
    return 'proxy_or_unverified', '统计代理或待核实单体；不能解释为该分子直接产生此感官，不作机制强断言'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--bootstrap', type=int, default=200)
    args = ap.parse_args(); B = args.bootstrap
    assert B >= 100
    OUT.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(DATA/'1.csv'); given = pd.read_csv(DATA/'2.csv', index_col=0)
    labels = pd.read_csv(DATA/'4.csv')
    # Only metadata sheets: existing GBM MDI/SHAP sheets are NOT loaded or used.
    meta = pd.read_excel(DATA/'8.xlsx', sheet_name='Sensory thresholds')
    sensory_meta = pd.read_excel(DATA/'8.xlsx', sheet_name='Sensory names')
    assert raw.beer.is_unique and labels.beer.is_unique
    ids = raw[['beer', 'tasting_category_fine']].merge(labels[['beer', 'tasting_category_fine']], on='beer', validate='one_to_one', suffixes=('_x','_y'))
    assert len(ids)==len(raw) and (ids.tasting_category_fine_x == ids.tasting_category_fine_y).all()
    labels = labels.set_index('beer').loc[raw.beer].reset_index()
    cols = list(raw.columns[3:]); targets = list(labels.columns[3:])
    assert len(cols)==len(given) and given.index.tolist()==given.columns.tolist()
    R = raw[cols].corr(method='spearman').to_numpy()
    P = raw[cols].corr(method='pearson').to_numpy()
    # Positional crosswalk is accepted ONLY after the complete numerical fingerprint matches.
    assert np.nanmax(np.abs(R-given.to_numpy())) < 1e-12
    byname = meta.drop_duplicates('field_name_R').set_index('field_name_R')
    maps = []
    for i,c in enumerate(cols):
        m = byname.loc[c]
        origin = '' if pd.isna(m.origin_paper) else str(m.origin_paper)
        kind = ('aggregate' if c in AGG else 'physicochemical_or_pool' if c in POOLS else
                'analytical_internal_standard' if origin=='Internal standard solution' else 'individual_compound')
        maps.append(dict(column_index=i,feature=c,network_name=given.columns[i],metadata_name=m.chemical_name,
                         feature_type=kind,origin=origin,unit=m.unit,calibrated=m.calibrated,
                         threshold_median=m.threshold_median,row_fingerprint_max_error=float(np.nanmax(np.abs(R[i]-given.iloc[i].values)))))
    mapping = pd.DataFrame(maps); save(mapping,'feature_mapping.csv')
    save(sensory_meta[sensory_meta.R_name.isin(targets)], 'sensory_metadata.csv')
    eligible = mapping.feature_type.eq('individual_compound').to_numpy()
    ci = np.where(eligible)[0]; names = np.array(cols)[ci]; display=np.array(given.columns)[ci]
    X = raw[names].to_numpy(float); Y = labels[targets].to_numpy(float)
    assert np.isfinite(Y).all()
    refx=ranks_scaled(X); refy=ranks_scaled(Y)
    reference_error=float(np.max(np.abs(dot(refx.T,refy)-np.einsum('ki,kj->ij',refx,refy,optimize=False))))
    assert reference_error < 1e-9
    full_scores, full_coeff, C = fit(X,Y)
    tops = [top_idx(s) for s in full_scores]
    counts = np.zeros((4, len(names), len(targets)), dtype=int)
    selections = []; boot_j = []; edge_freq = np.zeros((len(names),len(names)),dtype=int)
    Rchem = given.to_numpy()[np.ix_(ci,ci)]
    edge_base = np.abs(Rchem)>=.7; np.fill_diagonal(edge_base,False)
    rng = np.random.default_rng(SEED)
    # Ordinary pairs bootstrap, rebuilding preprocessing and graph on EACH resample.
    for b in range(B):
        idx = rng.integers(0,len(X),size=len(X))
        scores, coeff, rb = fit(X[idx],Y[idx])
        btops = [top_idx(s) for s in scores]
        edge_freq += np.abs(rb)>=.7
        for m,ti in enumerate(btops):
            for t,target in enumerate(targets):
                counts[m,ti[:,t],t] += 1
                for rank,f in enumerate(ti[:,t],1):
                    selections.append((b,METHODS[m],target,rank,names[f]))
        for t,target in enumerate(targets):
            boot_j.append((b,target,jaccard(btops[0][:,t],btops[1][:,t]),jaccard(btops[0][:,t],btops[2][:,t]),jaccard(btops[1][:,t],btops[2][:,t]),jaccard(tops[3][:,t],btops[3][:,t])))
        if (b+1)%25==0: print('bootstrap',b+1,'/',B,flush=True)
    save(pd.DataFrame(selections,columns=['bootstrap','method','target','rank','feature']),'bootstrap_top3_selections.csv')
    bj=pd.DataFrame(boot_j,columns=['bootstrap','target','spearman_ridge','spearman_graph_ridge','ridge_graph_ridge','consensus_vs_original'])
    save(bj,'bootstrap_jaccard.csv')
    # Pairwise true marginal Spearman, with full-family BH across all compound x target tests.
    rho=np.empty((len(names),len(targets))); pval=rho.copy()
    for i in range(len(names)):
        for j in range(len(targets)):
            valid=np.isfinite(X[:,i]) & np.isfinite(Y[:,j]); result=stats.spearmanr(X[valid,i],Y[valid,j])
            rho[i,j],pval[i,j]=result.statistic,result.pvalue
    qval=bh(pval)
    rows=[];toprows=[];jm=[]
    for t,target in enumerate(targets):
        jm.append(dict(target=target,spearman_ridge=jaccard(tops[0][:,t],tops[1][:,t]),spearman_graph_ridge=jaccard(tops[0][:,t],tops[2][:,t]),ridge_graph_ridge=jaccard(tops[1][:,t],tops[2][:,t]),
                       bootstrap_mean_jaccard=bj.loc[bj.target==target,'consensus_vs_original'].mean(),bootstrap_mean_crossmethod_jaccard=bj.loc[bj.target==target,['spearman_ridge','spearman_graph_ridge','ridge_graph_ridge']].to_numpy().mean()))
        rankings=[rank_scores(s)[:,t] for s in full_scores]
        for f,name in enumerate(names):
            mr=mapping.iloc[ci[f]]; plaus,why=rationale(target,name,mr.origin)
            r=dict(target=target,feature=name,network_name=display[f],feature_type=mr.feature_type,origin=mr.origin,
                   spearman_rho=rho[f,t],imputed_spearman_rho=full_coeff[0][f,t],spearman_p=pval[f,t],bh_q_all_tests=qval[f,t],ridge_beta=full_coeff[1][f,t],graph_ridge_beta=full_coeff[2][f,t],
                   consensus_mean_rank=-full_scores[3][f,t],chemistry_level=plaus,chemical_interpretation=why)
            for k,m in enumerate(METHODS):
                r[m+'_rank']=int(rankings[k][f]);r[m+'_top3_frequency']=counts[k,f,t]/B
            # Wilson interval quantifies Monte Carlo selection-probability uncertainty, NOT causal certainty.
            phat=counts[3,f,t]/B; den=1+1.96**2/B
            center=(phat+1.96**2/(2*B))/den
            half=1.96*np.sqrt(phat*(1-phat)/B+1.96**2/(4*B*B))/den
            r['frequency_wilson_low']=center-half;r['frequency_wilson_high']=center+half
            r['n_pairs']=int((np.isfinite(X[:,f]) & np.isfinite(Y[:,t])).sum())
            rows.append(r)
            if f in tops[3][:,t]:
                r2=r.copy();r2['rank']=int(np.where(tops[3][:,t]==f)[0][0]+1);toprows.append(r2)
    evidence=pd.DataFrame(rows);top=pd.DataFrame(toprows).sort_values(['target','rank']); jtable=pd.DataFrame(jm)
    save(evidence,'all_compound_target_evidence.csv');save(top,'top3_all_50_dimensions.csv');save(jtable,'method_jaccard.csv')
    # Fixed-parameter sensitivity; no data-driven cherry-picking of primary configuration.
    param_rows=[]
    for alpha,lam,thr in [(5.,10.,.7),(100.,10.,.7),(25.,0.,.7),(25.,1.,.7),(25.,100.,.7),(25.,10.,.6),(25.,10.,.8)]:
        ps,_,_=fit(X,Y,threshold=thr,alpha=alpha,graph_lambda=lam);pt=top_idx(ps[3])
        for t,target in enumerate(targets):
            param_rows.append(dict(target=target,alpha=alpha,graph_lambda=lam,edge_threshold=thr,jaccard_vs_primary=jaccard(tops[3][:,t],pt[:,t]),top3=' | '.join(names[pt[:,t]])))
    save(pd.DataFrame(param_rows),'model_parameter_sensitivity.csv')
    # Mechanistic positive controls are audited even if NOT selected by the statistical method.
    controls={'X4vg':['X4VG'],'diacetyl':['X2.3.butanedione'],'dms':['DMS'],'t2n':['X.E..2.nonenal'],
              'alcohol':['ethanol..v.v.'],'co2':['CO2.PSI.'],'A_esters_isoaa':['isopentyl_acetate'],
              'F_esters_isoaa':['isopentyl_acetate'],'A_esters_ethac':['ethyl_acetate'],'F_esters_ethac':['ethyl_acetate'],
              'lactic':['lactic_acid.mg.L.'],'acetic':['acetic_acid.g.L.'],'clove':['X4VG','eugenol']}
    control_frames=[evidence[(evidence.target==t)&evidence.feature.isin(fs)] for t,fs in controls.items()]
    save(pd.concat(control_frames,ignore_index=True),'mechanistic_candidate_audit.csv')
    # Sensitivity to allowing aggregates and physicochemical pools in the candidate set.
    broad_idx=np.where(~mapping.feature_type.eq('analytical_internal_standard'))[0]
    broad_names=np.array(cols)[broad_idx]
    broad_s,_,_=fit(raw[broad_names].values,Y);btop=top_idx(broad_s[3]);sens=[];brows=[]
    for t,target in enumerate(targets):
        bs=list(broad_names[btop[:,t]]); primary=list(names[tops[3][:,t]])
        sens.append(dict(target=target,compound_only=' | '.join(primary),including_pools=' | '.join(bs),jaccard=jaccard(primary,bs),noncompound_count=sum(f in AGG|POOLS for f in bs)))
        for rank,f in enumerate(bs,1):brows.append(dict(target=target,rank=rank,feature=f,feature_type=mapping.set_index('feature').loc[f,'feature_type']))
    save(pd.DataFrame(sens),'aggregate_inclusion_sensitivity.csv');save(pd.DataFrame(brows),'top3_including_pools.csv')
    # Style-adjusted rank associations: sensitivity, not causal adjustment proof.
    x=ranks_scaled(X);y=ranks_scaled(Y);s=pd.get_dummies(raw.tasting_category_fine,dtype=float).values
    xr=x-dot(s,linalg.lstsq(s,x)[0]);yr=y-dot(s,linalg.lstsq(s,y)[0])
    denom=np.sqrt((xr*xr).sum(axis=0)[:,None]*(yr*yr).sum(axis=0)[None,:])
    adjusted=dot(xr.T,yr)/denom
    adjrows=[]
    for _,r in top.iterrows():
        f=np.where(names==r.feature)[0][0];t=targets.index(r.target)
        adjrows.append(dict(target=r.target,feature=r.feature,rank=r['rank'],marginal_rho=r.spearman_rho,style_residual_rank_corr=adjusted[f,t],sign_flip=bool(r.spearman_rho*adjusted[f,t]<0)))
    save(pd.DataFrame(adjrows),'top3_style_adjustment.csv')
    # All supplied network nodes retained, while candidate-only graph is used for attribution.
    netrows=[]
    for threshold in [.6,.7,.8]:
        A=np.where(np.abs(Rchem)>=threshold,Rchem,0);np.fill_diagonal(A,0)
        ncomp,cc=connected_components(np.abs(A)>0,directed=False)
        netrows.append(dict(abs_rho_threshold=threshold,nodes=len(names),edges=int(np.count_nonzero(A)/2),components=int(ncomp),isolates=int((A==0).all(axis=1).sum())))
    save(pd.DataFrame(netrows),'network_threshold_sensitivity.csv')
    A=np.where(edge_base,Rchem,0);comm,mod=communities(A)
    node_rows=[]
    for f,name in enumerate(names):
        mr=mapping.iloc[ci[f]]
        node_rows.append(dict(feature=name,network_name=display[f],origin=mr.origin,degree=int(np.count_nonzero(A[f])),weighted_degree=float(np.abs(A[f]).sum()),community=int(comm[f]),top3_dimension_count=int(top.feature.eq(name).sum())))
    nodes=pd.DataFrame(node_rows);save(nodes,'network_nodes.csv')
    edges=[]
    for i,j in zip(*np.triu_indices(len(cols),1)):
        if abs(given.iloc[i,j])>=.7:
            edges.append(dict(source=cols[i],target=cols[j],source_name=given.columns[i],target_name=given.columns[j],spearman_rho=given.iloc[i,j],source_type=mapping.iloc[i].feature_type,target_type=mapping.iloc[j].feature_type))
    save(pd.DataFrame(edges),'network_edges_all_parameters.csv')
    edges=[]
    for i,j in zip(*np.where(np.triu(edge_base,1))):
        edges.append(dict(source=names[i],target=names[j],spearman_rho=Rchem[i,j],bootstrap_edge_frequency=edge_freq[i,j]/B,same_community=bool(comm[i]==comm[j])))
    save(pd.DataFrame(edges),'network_edges_compounds.csv')
    # Deterministic spring layout of non-isolates, with isolates explicitly separate.
    linked=np.where(nodes.degree.values>0)[0]; isolated=np.where(nodes.degree.values==0)[0]
    rng_layout=np.random.default_rng(SEED+1);xy=rng_layout.normal(size=(len(linked),2))
    weights=np.abs(A[np.ix_(linked,linked)]);k=1/np.sqrt(len(linked))
    for it in range(400):
        delta=xy[:,None,:]-xy[None,:,:];dist=np.maximum(np.sqrt((delta*delta).sum(axis=2)),1e-5)
        force=(delta*(k*k/(dist*dist))[:,:,None]).sum(axis=1)
        force-=(delta*(weights*dist/k)[:,:,None]).sum(axis=1)
        temperature=.12*(1-it/400)+.002
        xy+=force/np.maximum(np.sqrt((force*force).sum(axis=1))[:,None],1e-10)*temperature
        xy-=xy.mean(axis=0)
    # Pack disconnected components separately so repulsion cannot squash internal edges.
    ncc,cc=connected_components(weights>0,directed=False)
    component_order=sorted(range(ncc),key=lambda g:-int((cc==g).sum()))
    for cell,g in enumerate(component_order):
        ii=np.where(cc==g)[0];local=xy[ii]-xy[ii].mean(axis=0)
        local/=max(np.max(np.sqrt((local*local).sum(axis=1))),1e-9)
        xy[ii]=local+.0+np.array([3.5*(cell%4),-3.5*(cell//4)])
    fig,(ax,axi)=plt.subplots(1,2,figsize=(14,10),gridspec_kw={'width_ratios':[3,1]})
    for i,j in zip(*np.where(np.triu(weights>0,1))):
        sign=A[linked[i],linked[j]]
        ax.plot(xy[[i,j],0],xy[[i,j],1],color='#4477aa' if sign>0 else '#cc6677',alpha=.65,lw=.6+abs(sign))
    ax.scatter(xy[:,0],xy[:,1],s=25+7*nodes.top3_dimension_count.values[linked],c=comm[linked],cmap='tab20',edgecolors='white',linewidths=.4)
    mark=[]
    for g in component_order:
        members=linked[cc==g]
        mark.extend(members[np.argsort(nodes.top3_dimension_count.values[members])[-2:]])
    for f in mark:
        i=np.where(linked==f)[0][0];ax.annotate(display[f],xy[i],xytext=(4,4),textcoords='offset points',fontsize=7)
    ax.set_title('%d connected nodes, %d edges | |Spearman rho| >= .70\nBlue/red edges: positive/negative; node size: Top-3 usage'%(len(linked),len(edges)))
    ax.axis('off')
    gx=np.arange(len(isolated))%8;gy=-(np.arange(len(isolated))//8)
    axi.scatter(gx,gy,s=12+3*nodes.top3_dimension_count.values[isolated],c='#aaaaaa',alpha=.7)
    axi.set_title('%d isolated compounds\n(all retained, no invented edges)'%len(isolated),fontsize=10)
    frequent=isolated[np.argsort(nodes.top3_dimension_count.values[isolated])[-6:]][::-1]
    txt='Selected isolated examples:\n'+'\n'.join(str(display[f]) for f in frequent)
    axi.text(0,-24,txt,fontsize=8,va='top');axi.set_ylim(-33,2);axi.axis('off')
    fig.suptitle('Compound co-expression: topology is sparse, not a causal pathway',fontsize=14)
    fig.tight_layout();fig.savefig(OUT/'network.png',dpi=180);plt.close(fig)
    # Full Top3 figure: each of 50 dimensions has its three candidate labels and stability.
    fig,ax=plt.subplots(figsize=(17,17));order=targets
    for t,target in enumerate(order):
        sub=top[top.target==target].sort_values('rank')
        for k,(_,r) in enumerate(sub.iterrows()):
            val=r.consensus_top3_frequency
            ax.scatter(k,t,s=80+250*val,c=[plt.cm.viridis(val)])
            ax.text(k+.08,t,str(r.network_name)+'  '+format(val,'.0%'),fontsize=7,va='center')
    ax.set_yticks(range(len(order)));ax.set_yticklabels(order,fontsize=8);ax.invert_yaxis();ax.set_xticks([0,1,2]);ax.set_xticklabels(['Top 1','Top 2','Top 3']);ax.set_xlim(-.2,3.1)
    ax.set_title('All 50 trained-panel dimensions: compound-only consensus Top 3\nNumbers: 200-pairs-bootstrap selection frequency (not prediction accuracy)')
    ax.grid(axis='y',alpha=.15);fig.tight_layout();fig.savefig(OUT/'top3_stability.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    axes[0].hist(top.consensus_top3_frequency,bins=np.linspace(0,1,11),color='#4477aa');axes[0].set(xlabel='Top-3 bootstrap frequency',ylabel='Number of selected compound/dimension pairs',title='Selection stability (150 primary pairs)')
    for m in ['spearman_ridge','spearman_graph_ridge','ridge_graph_ridge']:
        axes[1].plot(range(50),jtable[m],'.',label=m,alpha=.7)
    axes[1].set(xlabel='Trained-panel dimension index',ylabel='Jaccard',title='Cross-method Top-3 agreement');axes[1].legend(fontsize=7)
    fig.tight_layout();fig.savefig(OUT/'stability_summary.png',dpi=180);plt.close(fig)
    # Collinearity within each dimension's selected three.
    colrows=[]
    for t,target in enumerate(targets):
        ti=tops[3][:,t]
        for a,b in [(0,1),(0,2),(1,2)]:colrows.append(dict(target=target,feature_1=names[ti[a]],feature_2=names[ti[b]],rho=Rchem[ti[a],ti[b]],strong_collinearity=bool(abs(Rchem[ti[a],ti[b]])>=.7)))
    save(pd.DataFrame(colrows),'top3_collinearity.csv')
    audit=dict(seed=SEED,bootstrap=B,n_samples=len(raw),n_features=len(cols),n_compound_candidates=len(names),n_targets=len(targets),
               pearson_mae=float(np.nanmean(np.abs(P-given.values))),pearson_max_error=float(np.nanmax(np.abs(P-given.values))),
               spearman_mae=float(np.nanmean(np.abs(R-given.values))),spearman_max_error=float(np.nanmax(np.abs(R-given.values))),
               primary_top3_mean_frequency=float(top.consensus_top3_frequency.mean()),primary_top3_median_frequency=float(top.consensus_top3_frequency.median()),
               primary_top3_frequency_ge_half=int((top.consensus_top3_frequency>=.5).sum()),mean_jaccard=jtable.drop(columns='target').mean().to_dict(),
               network=netrows,network_modularity=mod,communities=int(comm.max()+1),
               aggregate_sensitivity_mean_jaccard=float(pd.DataFrame(sens).jaccard.mean()),
               bootstrap_edge_mean_frequency=float(pd.DataFrame(edges).bootstrap_edge_frequency.mean()),
               within_style_sign_flips=int(pd.DataFrame(adjrows).sign_flip.sum()),
               versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__),
               input_sha256={f:hashlib.sha256((DATA/f).read_bytes()).hexdigest() for f in ['1.csv','2.csv','3.xlsx','4.csv','8.xlsx']},
               blas_vs_scalar_einsum_max_error=reference_error,missing_X=int(np.isnan(X).sum()),excluded_feature_types=mapping.feature_type.value_counts().to_dict(),
               formula='argmin_B ||rankz(Y)-rankz(X) B||_F^2 + 25||B||_F^2 + 10 tr(B^T L_signed B)',
               files_read_sheets_8=['Sensory thresholds','Sensory names'])
    (OUT/'run_manifest.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    md=['# Q2：化合物共表达网络与50维关键因素','',
        '## 数据事实与接口',
        '- 1.csv实际250样本×231特征，非题面226；2.csv为231×231。4.csv为同250样本的50维训练品评连续标准化标签。按唯一beer做one-to-one连接并核验风格；禁止用被截断的beer_id连接。',
        '- 附件数据说明明确Spearman，而题面写Pearson。逐项实测：Spearman MAE=%.3g、最大误差=%.3g；Pearson MAE=%.6f、最大误差=%.6f。因此网络按真实Spearman解释，不错误称Pearson。'%(audit['spearman_mae'],audit['spearman_max_error'],audit['pearson_mae'],audit['pearson_max_error']),
        '- 7.csv是论坛描述符，不是训练品评金标准，本任务不与4合并。3.xlsx评分卡summary与4的50维对应；别名A_ester_fruity→A_esters_fruity、F_ester_fruity→F_esters_fruity、4vg→X4vg，bitternes保留原拼写。卡片另外出现的A/F acetaldehyde无4中观测标签，不能补造Top3。无原始0–6锚点；标准化标签不影响秩关联。',
        '- 名称映射不靠模糊字符串：用全部231×231 Spearman数值指纹验证1/2列顺序后建立精确crosswalk，再按8.xlsx field_name_R精确连元数据。化学名原始编码乱码只保留作审计，展示名称取2.csv。见feature_mapping.csv。8仅读threshold与sensory names，未使用现成GBM/SHAP。',
        '','## 方法（固定seed=%d）'%SEED,
        '- 主候选为%d个individual_compound；剔除5个计算聚合项、8个物化/混合池/元素总量指标以及1个分析内标，具体分类见feature_mapping.csv。Ethanol/CO2虽然属于酿造参数，仍是明确单分子，保留；bitterness是iso-alpha acids混合指标，不能冒称单一化合物；iron为总铁指标、分子形态不明，亦只放辅助指标结果。'%len(names),
        '- 描述网络使用2.csv给定相关，|rho|≥0.70无向有符号边；同时输出0.60/0.80敏感性。所有231指标的原图边保留于network_edges_all_parameters.csv，归因图仅保留候选分子；节点包含孤立点。社区为绝对边权的确定性贪心modularity，社区不是生化通路证据。',
        '- 每列重新秩变换、居中除总体标准差（rank-z）；X缺失在本次样本内中位数填补。三方法：绝对Spearman、alpha=25秩岭、alpha=25且lambda=10有符号图拉普拉斯岭。L=D−A，D_ii=sum_j |A_ij|，A_ij=rho_ij I(|rho_ij|≥.70)。固定参数旨在可复现的探索排序，非最优预测参数或嵌套CV性能。',
        '- 岭目标 ||Y−XB||²_F+25||B||²_F；图岭另加10 tr(BᵀLB)。按三法各自绝对效应在全部候选中排序，平均名次最小的3项作为主Top3（Borda consensus）；不是以网络中心性直接冒充感官效应。',
        '- %d次普通样本对bootstrap，每轮重新抽样250行、重新填补/秩变换/标准化/建图/拟合，并从全部候选重选三方法及共识Top3；并非仅对最终三项计算误差。输出每轮选择与全候选频率，Wilson区间只表征有限bootstrap次数的Monte Carlo频率误差。没有标签填补、没有Q1预测作标签。'%B,
        '- 主方法spearman排序是填补后秩相关（导出imputed_spearman_rho）；表内spearman_rho/p是原始可用样本pairwise秩相关。缺失列两者可以不同，后者仅作边际检验，不能拿其绝对值重现前者排序。',
        '- 跨方法Top3 Jaccard=|A∩B|/|A∪B|，并输出每轮跨方法及相对全样本共识的Jaccard。Spearman p值做全部候选×50检验BH校正；仅探索性，非经模型选择校正的确认性结论。',
        '','## 真实运行结果',
        '- 主图节点%d，|rho|≥.70边%d，社区%d，modularity=%.4f；原图边在单独表中。'%(len(names),netrows[1]['edges'],audit['communities'],mod),
        '- 150个Top3分子-维度对，平均bootstrap频率%.3f，中位%.3f，频率≥.5共%d/150。'%(audit['primary_top3_mean_frequency'],audit['primary_top3_median_frequency'],audit['primary_top3_frequency_ge_half']),
        '- 全样本三方法Jaccard均值：Spearman–ridge %.3f，Spearman–graph ridge %.3f，ridge–graph ridge %.3f；不能把后两种相近算法的一致性等同独立实验复现。'%(jtable.spearman_ridge.mean(),jtable.spearman_graph_ridge.mean(),jtable.ridge_graph_ridge.mean()),
        '- 加回聚合/物化池候选后，Top3 Jaccard均值%.3f；完整更换明细见aggregate_inclusion_sensitivity.csv。'%audit['aggregate_sensitivity_mean_jaccard'],
        '- 按风格哑变量残差化秩变量后，150个主配对中%d个边际相关方向翻转，详见top3_style_adjustment.csv。这是风格混杂敏感性，不是充分因果调整。'%audit['within_style_sign_flips'],
        '','## 全部50维Top3（括号为bootstrap频率）','',
        '|感官维度|Top1|Top2|Top3|三法平均Jaccard|','|---|---|---|---|---|']
    for target in targets:
        sub=top[top.target==target].sort_values('rank');row=['%s (%.1f%%)'%(r.network_name,100*r.consensus_top3_frequency) for _,r in sub.iterrows()]
        jj=jtable[jtable.target==target][['spearman_ridge','spearman_graph_ridge','ridge_graph_ridge']].values.mean()
        md.append('|'+target+'|'+'|'.join(row)+'|%.3f|'%jj)
    md += ['', '## 化学解释、共线性与边界',
           '- 化学机制分三级：direct_chemical_hypothesis（如DMS→dms、Diacetyl→diacetyl、4VG→丁香、isoamyl acetate→香蕉）、class_level_plausible（来源/酯类家族吻合）、proxy_or_unverified。每个Top3的机制级别与解释逐条写入top3_all_50_dimensions.csv；不得把“代理/未核实”包装成直接风味来源。阈值元数据仅用于解释，不在混合变换尺度上直接比较原始浓度阈值。',
           '- rank-z对严格单调log底数变化不变，避免混合量纲支配；但不恢复原始浓度，检测下限平台/缺失及量化误差仍影响秩和稳定性。任何OAV与浓度阈值结论需要先用校准数据确认每列变换和单位，本任务未进行不可靠反变换。',
           '- 共表达只反映共变，可能来自共同酵母代谢、酒花添加、风格、测量批次或闭合/聚合构造；不是基因表达、不是反应方向、不是因果路径。相关图不能证明某物质的增加导致评分提升。',
           '- mechanistic_candidate_audit.csv专门审核DMS、Diacetyl、4VG、t2n等先验直接候选，即使未入Top3也呈现其名次/相关/频率。没有硬把化学教科书候选塞进Top3；对二乙酰等不匹配结果，应明确视为统计代理，不能用模型替代感官机制。',
           '- model_parameter_sensitivity.csv给出alpha=5/100、lambda=0/1/100、阈值.6/.8相对主结果的Top3变化；不据此反向挑选最好看的参数。',
           '- 三项间相关见top3_collinearity.csv；强共线特征会互相替代，岭会分摊效应，Top3低频率意味着具体单体不唯一，社区/代谢家族可能比单体更可靠。图岭先验也可能人为提高邻近节点一致性，不把高Jaccard当成外部验证。',
           '- 鉴于n=250、候选多、标准化感官标签，结果称“候选关键统计因素”。高频率不意味着大效应、化学阈值超标或因果；低频/不一致应明确降级解释。bootstrap不负责量化外部数据分布漂移，未宣称预测泛化精度。',
           '', '## 交付与复现',
           '- /usr/bin/python3 赛道A-啤酒/code/q2_network.py --bootstrap 200',
           '- run_manifest.json：seed、依赖版本、输入SHA256、全部核心指标；所有产出都在output/q2。',
           '- top3_all_50_dimensions.csv：150条最终结果（频率、区间、机制、方向、BH q、各法名次）；all_compound_target_evidence.csv：所有候选×50完整证据；bootstrap_top3_selections.csv：逐轮四方法完整Top3；method_jaccard.csv、bootstrap_jaccard.csv：一致性。',
           '- feature_mapping.csv、sensory_metadata.csv：精确名称与类别；network_nodes.csv、network_edges_compounds.csv、network_edges_all_parameters.csv、network_threshold_sensitivity.csv：网络与边稳定性；aggregate_inclusion_sensitivity.csv、top3_including_pools.csv、top3_style_adjustment.csv、top3_collinearity.csv：敏感性与共线性。',
           '- network.png：网络与社区；top3_stability.png：50维×Top3逐项频率；stability_summary.png：频率分布与跨方法一致性。']
    (OUT/'report.md').write_text('\n'.join(md)+'\n',encoding='utf-8')
    print(json.dumps(audit,ensure_ascii=False,indent=2),flush=True)


if __name__ == '__main__':
    main()
```

=== B.10 code/q2\_publication\_figures.py
<b.10-codeq2_publication_figures.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Publication figures ONLY: read frozen Q2 tables, never refit/rewrite results.
/usr/bin/python3 赛道A-啤酒/code/q2_publication_figures.py
Final physical width 6.6 inches, all text >=9 pt. PNG/PDF/SVG share layout.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).resolve().parents[1]/'output'/'q2'
INPUTS=['network_nodes.csv','network_edges_compounds.csv','top3_all_50_dimensions.csv','method_jaccard.csv','run_manifest.json']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.labelsize':9,
                     'axes.titlesize':10,'xtick.labelsize':9,'ytick.labelsize':9,
                     'legend.fontsize':9,'pdf.fonttype':42,'ps.fonttype':42,
                     'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})


def write_formats(fig,stem):
    for text in fig.findobj(matplotlib.text.Text):
        assert text.get_fontsize()>=9, (text.get_text(),text.get_fontsize())
    assert fig.get_size_inches()[0]==6.6
    for suffix in ['png','pdf','svg']:
        fig.savefig(OUT/(stem+'.'+suffix),dpi=320,facecolor='white')
    plt.close(fig)


def network(nodes,edges,manifest):
    names=list(nodes.feature);lookup={n:i for i,n in enumerate(names)}
    A=np.zeros((len(names),len(names)))
    for _,r in edges.iterrows():
        i=lookup[r.source];j=lookup[r.target];A[i,j]=A[j,i]=r.spearman_rho
    linked=np.where(np.any(A!=0,axis=1))[0]
    n_isolates=len(names)-len(linked)
    W=np.abs(A[np.ix_(linked,linked)])
    ncc,cc=connected_components(W>0,directed=False)
    order=sorted(range(ncc),key=lambda g:(-int((cc==g).sum()),int(np.where(cc==g)[0][0])))
    pos=np.zeros((len(linked),2));rng=np.random.default_rng(int(manifest['seed'])+12)
    # Local layout of each actual connected component, then compact 4x4 packing.
    for cell,g in enumerate(order):
        ii=np.where(cc==g)[0];m=len(ii);xy=rng.normal(size=(m,2));w=W[np.ix_(ii,ii)]
        for it in range(160):
            delta=xy[:,None,:]-xy[None,:,:]
            dist=np.maximum(np.sqrt((delta*delta).sum(axis=2)),1e-5)
            force=(delta/(dist*dist)[:,:,None]).sum(axis=1)
            force-=(delta*(w*dist)[:,:,None]).sum(axis=1)
            xy+=force/np.maximum(np.sqrt((force*force).sum(axis=1))[:,None],1e-10)*(.08*(1-it/160)+.003)
            xy-=xy.mean(axis=0)
        xy/=max(np.max(np.abs(xy)),1e-9)
        xy[:,0]*=.40;xy[:,1]*=.32
        pos[ii]=xy+np.array([1.12*(cell%4),-1.0*(cell//4)])
    fig=plt.figure(figsize=(6.6,4.25))
    ax=fig.add_axes([.025,.235,.95,.59])
    for i,j in zip(*np.where(np.triu(W>0,1))):
        color='#4477AA' if A[linked[i],linked[j]]>0 else '#CC6677'
        ax.plot(pos[[i,j],0],pos[[i,j],1],color=color,lw=.8,alpha=.75,zorder=1)
    # Communities from the frozen inference output; layout does not infer new groups.
    ax.scatter(pos[:,0],pos[:,1],s=12+2*nodes.iloc[linked].top3_dimension_count.to_numpy(),
               c=nodes.iloc[linked].community,cmap='tab20',edgecolors='white',linewidths=.35,zorder=2)
    key=['ethanol..v.v.','isobutanol','isopentyl_acetate','ethyl_octanoate','X2.undecanol','neryl.propanoate']
    legend=['Ethanol','Isobutanol','Isoamyl acetate','Ethyl octanoate','2-undecanol','Neryl propanoate']
    for number,name in enumerate(key,1):
        ix=np.where(linked==lookup[name])[0][0]
        # White numbered annotation, offset in physical points, not tiny compound names.
        offset=(7,7) if number!=4 else (-8,-9)
        ax.annotate(str(number),pos[ix],xytext=offset,textcoords='offset points',fontsize=9,
                    ha='center',va='center',bbox=dict(boxstyle='circle,pad=.12',fc='white',ec='#333333',lw=.6),
                    arrowprops=dict(arrowstyle='-',color='#555555',lw=.5),zorder=4)
    ax.set_xlim(-.57,3.98);ax.set_ylim(-3.5,.5);ax.axis('off')
    fig.text(.5,.965,'Compound co-expression network',ha='center',fontsize=11,weight='bold')
    fig.text(.5,.905,'%d connected nodes; %d edges; |Spearman rho| >= 0.70'%(len(linked),len(edges)),ha='center',fontsize=9)
    fig.text(.5,.855,'%d isolated compounds retained in tables, omitted from layout'%n_isolates,ha='center',fontsize=9,color='#444444')
    for i,label in enumerate(legend):
        fig.text(.075+.49*(i//3),.182-.040*(i%3),'%d  %s'%(i+1,label),fontsize=9)
    fig.text(.5,.025,'Color: community; size: Top-3 usage; blue/red: positive/negative edge.',ha='center',fontsize=9)
    write_formats(fig,'network_publication')


def stability(top,jaccard,manifest):
    fig=plt.figure(figsize=(6.6,3.3))
    ax=fig.add_axes([.09,.29,.36,.53]);bx=fig.add_axes([.65,.29,.30,.53])
    freq=top.consensus_top3_frequency.to_numpy()
    ax.hist(freq,bins=np.linspace(0,1,11),color='#4477AA',edgecolor='white',linewidth=.6)
    ax.axvline(.5,color='#CC6677',lw=1.1,ls='--')
    ax.set_xlim(0,1);ax.set_xticks([0,.5,1]);ax.set_xlabel('Bootstrap selection frequency')
    ax.set_ylabel('Compound-dimension pairs')
    ax.set_title('(a) Top-3 stability',loc='left',fontsize=10)
    labels=['S - R','S - G','R - G']
    means=jaccard[['spearman_ridge','spearman_graph_ridge','ridge_graph_ridge']].mean().to_numpy()
    bars=bx.barh(np.arange(3),means,color=['#BBBBBB','#88CCEE','#228833'],height=.56)
    bx.set_yticks(np.arange(3));bx.set_yticklabels(labels);bx.invert_yaxis()
    bx.set_xlim(0,1);bx.set_xticks([0,.5,1]);bx.set_xlabel('Mean Top-3 Jaccard')
    bx.set_title('(b) Method agreement',loc='left',fontsize=10)
    for bar,value in zip(bars,means):
        bx.text(value+.025,bar.get_y()+bar.get_height()/2,'%.3f'%value,va='center',fontsize=9)
    fig.text(.5,.95,'%d bootstrap resamples; %d/150 selected pairs have frequency >= 0.50'%(manifest['bootstrap'],int((freq>=.5).sum())),ha='center',fontsize=9)
    fig.text(.5,.105,'S: Spearman; R: ridge; G: graph ridge. Agreement is not causal evidence.',ha='center',fontsize=9)
    fig.text(.5,.035,'Related ridge methods are not independent replications.',ha='center',fontsize=9,color='#555555')
    write_formats(fig,'stability_publication')


def main():
    hashes={f:hashlib.sha256((OUT/f).read_bytes()).hexdigest() for f in INPUTS}
    nodes=pd.read_csv(OUT/INPUTS[0]);edges=pd.read_csv(OUT/INPUTS[1]);top=pd.read_csv(OUT/INPUTS[2]);j=pd.read_csv(OUT/INPUTS[3])
    manifest=json.loads((OUT/INPUTS[4]).read_text())
    network(nodes,edges,manifest);stability(top,j,manifest)
    assert hashes=={f:hashlib.sha256((OUT/f).read_bytes()).hexdigest() for f in INPUTS}
    print('PASS: six publication graphics generated at width=6.6in; all text >=9pt; frozen tables unchanged.')


if __name__=='__main__':main()
```

=== B.11 code/q2\_validate.py
<b.11-codeq2_validate.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Read-only numerical/output validation. Writes only output/q2/validation.json."""
import importlib.util
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import linalg

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('q2_network',str(HERE/'q2_network.py'))
q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)

def main():
    out=q.OUT
    mapping=pd.read_csv(out/'feature_mapping.csv')
    top=pd.read_csv(out/'top3_all_50_dimensions.csv')
    evidence=pd.read_csv(out/'all_compound_target_evidence.csv')
    selection=pd.read_csv(out/'bootstrap_top3_selections.csv')
    manifest=json.loads((out/'run_manifest.json').read_text())
    B=manifest['bootstrap'];n=manifest['n_compound_candidates']
    assert len(top)==150 and top.target.nunique()==50
    assert top.groupby('target').size().eq(3).all()
    assert top.groupby('target')['rank'].apply(lambda a:set(a)=={1,2,3}).all()
    assert top.groupby('target').feature.nunique().eq(3).all()
    assert set(top.feature).issubset(set(mapping.loc[mapping.feature_type=='individual_compound','feature']))
    assert 'iron' not in set(top.feature)
    assert len(evidence)==n*50
    assert len(selection)==B*4*50*3
    assert selection.groupby(['bootstrap','method','target']).size().eq(3).all()
    assert selection.groupby(['bootstrap','method','target']).feature.nunique().eq(3).all()
    for method in q.METHODS:
        sel=selection[selection.method==method]
        freq=sel.groupby(['target','feature']).size().div(B)
        values=evidence.set_index(['target','feature'])[method+'_top3_frequency']
        expected=freq.reindex(values.index).fillna(0)
        assert np.max(np.abs(values-expected))<1e-12
        assert np.max(np.abs(values.groupby('target').sum()-3))<1e-12
    for field in ['spearman_rho','imputed_spearman_rho','spearman_p','bh_q_all_tests','ridge_beta','graph_ridge_beta','consensus_mean_rank']:
        assert np.isfinite(evidence[field]).all(),field
    assert evidence.bh_q_all_tests.between(0,1).all()
    assert top.consensus_top3_frequency.between(0,1).all()
    # Independently recover the consensus directly from the three exported base ranks.
    for target,g in evidence.groupby('target',sort=False):
        g=g.copy();g['mean_rank']=g[['spearman_rank','ridge_rank','graph_ridge_rank']].mean(axis=1)
        expected=list(g.sort_values('mean_rank',kind='stable').head(3).feature)
        actual=list(top[top.target==target].sort_values('rank').feature)
        assert expected==actual,(target,expected,actual)
    # Check actual re-execution for the original fit and first three bootstrap resamples.
    raw=pd.read_csv(q.DATA/'1.csv');y=pd.read_csv(q.DATA/'4.csv').set_index('beer').loc[raw.beer].reset_index()
    names=list(mapping.loc[mapping.feature_type=='individual_compound','feature']);targets=list(y.columns[3:])
    X=raw[names].values;Y=y[targets].values
    scores,coeff,C=q.fit(X,Y);tops=[q.top_idx(s) for s in scores]
    j=pd.read_csv(out/'method_jaccard.csv')
    for t,target in enumerate(targets):
        r=j[j.target==target].iloc[0]
        assert r.spearman_ridge==q.jaccard(tops[0][:,t],tops[1][:,t])
        assert r.spearman_graph_ridge==q.jaccard(tops[0][:,t],tops[2][:,t])
        assert r.ridge_graph_ridge==q.jaccard(tops[1][:,t],tops[2][:,t])
    rng=np.random.default_rng(q.SEED)
    for b in range(3):
        idx=rng.integers(0,len(X),size=len(X));bs,_,_=q.fit(X[idx],Y[idx])
        for m,method in enumerate(q.METHODS):
            ti=q.top_idx(bs[m])
            for t,target in enumerate(targets):
                actual=list(selection[(selection.bootstrap==b)&(selection.method==method)&(selection.target==target)].sort_values('rank').feature)
                assert actual==list(np.array(names)[ti[:,t]])
    # Cholesky estimates agree with an independently evaluated signed-Laplacian normal equation.
    x=q.ranks_scaled(X);yr=q.ranks_scaled(Y)
    A=np.where(np.abs(C)>=.7,C,0.);np.fill_diagonal(A,0)
    L=np.diag(np.abs(A).sum(axis=1))-A
    assert linalg.eigvalsh(L).min()>-1e-10
    rhs=np.einsum('ki,kj->ij',x,yr,optimize=False)
    gram=np.einsum('ki,kj->ij',x,x,optimize=False)
    residual=np.einsum('ij,jk->ik',gram+25*np.eye(n)+10*L,coeff[2],optimize=False)-rhs
    assert np.max(np.abs(residual))<1e-8
    edges=pd.read_csv(out/'network_edges_compounds.csv')
    assert len(edges)==97 and edges.bootstrap_edge_frequency.between(0,1).all()
    assert edges.spearman_rho.abs().ge(.7).all()
    report=dict(status='PASS',n_dimensions=50,top3_pairs=150,n_candidates=n,bootstrap=B,
                bootstrap_selection_rows=len(selection),evidence_rows=len(evidence),checked_replay_bootstraps=3,
                normal_equation_max_residual=float(np.max(np.abs(residual))),
                checks=['coverage','compound_only','all_bootstrap_frequencies_recounted','rank_consensus_recovered',
                        'full_sample_jaccards_recomputed','first_3_bootstraps_exactly_replayed','finite_effects',
                        'signed_laplacian_PSD','independent_normal_equation','network_edges'])
    (out/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
```

=== B.12 code/q3\_model.py
<b.12-codeq3_model.py>
```
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Q3 reproducible conditional Gaussian generation; Python 3.9; seed 20261023.
Run: /usr/bin/python3 赛道A-啤酒/code/q3_model.py
All transformations, scalers and support bounds are fit on generator training data only.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.spatial.distance import cdist, pdist
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import accuracy_score, balanced_accuracy_score
from sklearn.decomposition import PCA

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
OUT = ROOT / '赛道A-啤酒/output/q3'
SEED = 20261023
TARGETS = ['Tripel', 'Kriek', 'Lambic']
CORE = ['DMS', 'X2.3.butanedione', 'X4VG', 'X.E..2.nonenal']
# All measured off-flavour annotated chemicals, plus explicit task's 4VG/nonenal.
DEFECTS = CORE + ['acetaldehyde', 'DES', 'H2S', 'MeSH', 'SO2.mg.L.']
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'pdf.fonttype': 42, 'svg.fonttype': 'none'})


def audit(d, cal, meta):
    rows = []
    for f in d.columns[3:]:
        m = meta[meta.field_name_R == f]
        r = {'feature': f, 'unit': m.unit.iloc[0] if len(m) else None,
             'threshold_mean': m.threshold_mean.iloc[0] if len(m) else None,
             'threshold_median': m.threshold_median.iloc[0] if len(m) else None,
             'calibrated': f in cal.columns, 'storage_transform': 'unknown_native',
             'missing_n': int(d[f].isna().sum())}
        if f in cal:
            b = cal.set_index('beer')[f].reindex(d.beer).to_numpy(float)
            a = d[f].to_numpy(float)
            ok = np.isfinite(a) & np.isfinite(b) & (b > 0)
            errors = [np.median(np.abs(a[ok] - g(b[ok]))) for g in
                      [lambda x: x, np.log10, np.log]]
            r.update({'calibration_pairs_positive': int(ok.sum()),
                      'identity_MAE_median': errors[0], 'log10_MAE_median': errors[1],
                      'ln_MAE_median': errors[2],
                      'storage_transform': ['identity', 'log10', 'ln'][np.argmin(errors)],
                      'zero_calibration_n': int(np.sum(b == 0)),
                      'calibration_disagreement_n': int(np.sum(np.abs(a[ok]-[lambda x:x, np.log10, np.log][np.argmin(errors)](b[ok]))>1e-6)),
                      'calibration_max_abs_error': float(np.max(np.abs(a[ok]-[lambda x:x, np.log10, np.log][np.argmin(errors)](b[ok]))))})
            if errors[np.argmin(errors)] > 1e-6:
                raise ValueError('Unresolved transform for ' + f)
        rows.append(r)
    tab = pd.DataFrame(rows)
    tab.to_csv(OUT / 'scale_threshold_audit.csv', index=False)
    return tab


class ConditionalGaussian:
    def __init__(self, audit_table, kappa=2.0, covariance='shared'):
        self.audit_table = audit_table
        self.kappa = kappa
        self.covariance = covariance

    def native_to_work(self, x):
        v = np.asarray(x, dtype=float).copy()
        v = np.where(np.isfinite(v), v, self.median)
        v[:, self.raw] = np.log1p(np.maximum(v[:, self.raw], 0) / self.raw_scale)
        return v

    def fit(self, x, labels):
        self.columns = list(x.columns)
        self.median = np.nanmedian(x.to_numpy(float), axis=0)
        self.raw = np.array([self.audit_table.set_index('feature').loc[f, 'storage_transform'] == 'identity'
                             for f in self.columns])
        # Positive median stabilises calibrated raw concentrations without arbitrary units.
        r = x.to_numpy(float)[:, self.raw]
        self.raw_scale = np.array([np.nanmedian(v[v > 0]) if np.any(v > 0) else 1.
                                   for v in r.T])
        w = self.native_to_work(x)
        self.center = w.mean(axis=0)
        self.scale = w.std(axis=0, ddof=1)
        self.scale = np.where(self.scale > 1e-8, self.scale, 1.)
        z = (w - self.center) / self.scale
        self.low = z.min(axis=0)
        self.high = z.max(axis=0)
        self.classes = np.unique(labels)
        self.means, self.n = {}, {}
        residuals = z.copy()
        for s in self.classes:
            idx = np.asarray(labels) == s
            self.n[s] = int(idx.sum())
            empirical = z[idx].mean(axis=0)
            self.means[s] = idx.sum() / (idx.sum() + self.kappa) * empirical
            residuals[idx] -= empirical
        cov = LedoitWolf().fit(residuals).covariance_
        if self.covariance == 'diagonal':
            cov = np.diag(np.diag(cov))
        self.cov = cov + np.eye(z.shape[1]) * 1e-6
        self.chol = np.linalg.cholesky(self.cov)
        self.ztrain = z
        self.labels = np.asarray(labels)
        return self

    def transform(self, x):
        return (self.native_to_work(x) - self.center) / self.scale

    def inverse(self, z):
        v = np.asarray(z) * self.scale + self.center
        v[:, self.raw] = np.expm1(v[:, self.raw]) * self.raw_scale
        return pd.DataFrame(v, columns=self.columns)

    def sample(self, style, n, rng, temperature=0.65):
        z = self.means[style] + temperature * rng.normal(size=(n, len(self.columns))).dot(self.chol.T)
        clipped = ((z < self.low) | (z > self.high)).mean()
        return self.inverse(np.clip(z, self.low, self.high)), float(clipped)

    def constrained_shift(self, x, source='Pils/Lager', target='Tripel', alpha=1.):
        z = self.transform(x)
        uncon = z + alpha * (self.means[target] - self.means[source])
        # Exact convex QP over nine constrained coordinates, then Gaussian conditional adjustment.
        ix = np.array([self.columns.index(f) for f in DEFECTS])
        subcov = self.cov[np.ix_(ix, ix)]
        precision = np.linalg.inv(subcov)
        results = []
        # Missing baseline is NOT imputed to a potentially harmful median cap.
        # For calibrated nonnegative raw defects set the output to zero instead.
        capframe = x.copy()
        for f in DEFECTS:
            if capframe[f].isna().any():
                j = self.columns.index(f)
                if not self.raw[j]:
                    raise ValueError('Cannot certify missing non-raw defect: '+f)
                capframe[f] = capframe[f].fillna(0.)
        caps = self.transform(capframe)[:, ix]
        for row, u, cap in zip(z, uncon, caps):
            objective = lambda a: .5 * (a-u[ix]).dot(precision).dot(a-u[ix])
            gradient = lambda a: precision.dot(a-u[ix])
            opt = minimize(objective, np.minimum(u[ix], cap), jac=gradient,
                           bounds=[(None, b) for b in cap], method='L-BFGS-B',
                           options={'ftol': 1e-12, 'gtol': 1e-9, 'maxiter': 1000})
            if not opt.success and np.max(opt.x-cap) > 1e-8:
                raise RuntimeError(opt.message)
            v = u + self.cov[:, ix].dot(precision).dot(opt.x-u[ix])
            # Intersection with training support is conservative repair, not the QP optimum.
            v = np.clip(v, self.low, self.high)
            v[ix] = np.minimum(v[ix], cap)
            results.append(v)
        return self.inverse(np.array(results)), self.inverse(np.clip(uncon, self.low, self.high))


def energy(a, b):
    # Biased empirical energy distance, non-negative, no asymptotic p-value asserted.
    return float(2*cdist(a, b).mean()-cdist(a, a).mean()-cdist(b, b).mean())


def evaluate(d, features, tab):
    labels = d.tasting_category_fine.to_numpy()
    records, perstyle, predrows = [], [], []
    configs = [('main', 2., 'shared', .65), ('no_mean_shrink', 0., 'shared', .65),
               ('strong_shrink', 10., 'shared', .65), ('diagonal', 2., 'diagonal', .65),
               ('low_temperature', 2., 'shared', .35), ('full_temperature', 2., 'shared', 1.)]
    # Three genuinely disjoint partitions: generator A, recogniser B, held-out real C.
    for repeat in range(3):
        folds = list(StratifiedKFold(3, shuffle=True, random_state=SEED+repeat).split(d, labels))
        groups = [te for tr, te in folds]
        for rot in range(3):
            A, B, C = groups[rot], groups[(rot+1)%3], groups[(rot+2)%3]
            split = repeat*3+rot
            membership=[]
            for role, indices in [('A_generator',A),('B_recognizer',B),('C_real_holdout',C)]:
                for idx in indices:
                    membership.append(dict(split=split,repeat=repeat,rotation=rot,role=role,
                                           beer=int(d.iloc[idx].beer),style=labels[idx]))
            pd.DataFrame(membership).to_csv(OUT/('split_membership_%d.csv'%split),index=False)
            evaluator_model = ConditionalGaussian(tab).fit(d.iloc[B][features], labels[B])
            zb = evaluator_model.transform(d.iloc[B][features])
            zc = evaluator_model.transform(d.iloc[C][features])
            clf = LogisticRegression(C=0.03, class_weight='balanced', max_iter=2000,
                                     random_state=SEED).fit(zb, labels[B])
            realpred = clf.predict(zc)
            for j, idx in enumerate(C):
                predrows.append({'split': split, 'beer': int(d.iloc[idx].beer),
                                 'true_style': labels[idx], 'prediction': realpred[j]})
            for name, kappa, cov, temp in configs:
                m = ConditionalGaussian(tab, kappa, cov).fit(d.iloc[A][features], labels[A])
                rng = np.random.RandomState(SEED+split)
                metricrows = []
                for s in m.classes:
                    g, clipped = m.sample(s, 40, rng, temp)
                    zg = evaluator_model.transform(g)
                    hold = zc[labels[C] == s]
                    # Recogniser never sees generator A or generated samples during fitting.
                    recognized = np.mean(clf.predict(zg) == s)
                    diversity = pdist(zg).mean()/np.sqrt(len(features))
                    realdiv = pdist(hold).mean()/np.sqrt(len(features)) if len(hold)>1 else np.nan
                    nearest = cdist(zg, evaluator_model.transform(d.iloc[A][features])).min(axis=1)
                    ed = energy(zg/np.sqrt(len(features)), hold/np.sqrt(len(features)))
                    # Compare independent real C to generator A, not train-set accuracy.
                    atrain = evaluator_model.transform(d.iloc[A][features])[labels[A] == s]
                    baseline_ed = energy(atrain/np.sqrt(len(features)), hold/np.sqrt(len(features)))
                    refdist = cdist(hold, atrain).min(axis=1)
                    gen_dist = cdist(hold, zg).min(axis=1)
                    r = dict(split=split, config=name, style=s,
                             n_generator=int(sum(labels[A]==s)), n_evaluator=int(sum(labels[B]==s)),
                             n_real_holdout=len(hold), generated_recognition=recognized,
                             real_holdout_recognition=float(np.mean(realpred[labels[C]==s] == s)),
                             energy_distance=ed, empirical_baseline_energy=baseline_ed,
                             diversity=diversity, real_diversity=realdiv,
                             diversity_ratio=diversity/realdiv if realdiv > 0 else np.nan,
                             holdout_to_generated_distance=float(gen_dist.mean()/np.sqrt(len(features))),
                             coverage_vs_training=float(np.mean(gen_dist<=refdist)),
                             nearest_training_distance=float(nearest.mean()/np.sqrt(len(features))),
                             exact_copy_rate=float(np.mean(nearest<1e-8)), clipped_coordinate_rate=clipped)
                    perstyle.append(r)
                    metricrows.append(r)
                zsrc = d.iloc[C][d.iloc[C].tasting_category_fine == 'Pils/Lager'][features]
                trans, uncon = m.constrained_shift(zsrc)
                zs = m.transform(zsrc)
                zt, zu = m.transform(trans), m.transform(uncon)
                mt = m.means['Tripel']
                coreidx = [features.index(f) for f in DEFECTS]
                valid = np.all(zt[:, coreidx] <= zs[:, coreidx]+1e-8, axis=1)
                unvalid = np.all(zu[:, coreidx] <= zs[:, coreidx]+1e-8, axis=1)
                ezs=evaluator_model.transform(zsrc)
                ezt=evaluator_model.transform(trans)
                ezu=evaluator_model.transform(uncon)
                tripel_index=list(clf.classes_).index('Tripel')
                residual_real=np.vstack([zc[labels[C]==s]-zc[labels[C]==s].mean(axis=0) for s in m.classes])
                gc=[]
                for s in m.classes:
                    gg,_=m.sample(s,40,rng,temp)
                    zz=evaluator_model.transform(gg)
                    gc.append(zz-zz.mean(axis=0))
                corr_real=np.corrcoef(residual_real,rowvar=False)
                corr_gen=np.corrcoef(np.vstack(gc),rowvar=False)
                offdiag=np.triu(np.ones(corr_real.shape,dtype=bool),1)
                correlation_mae=float(np.nanmean(np.abs(corr_real[offdiag]-corr_gen[offdiag])))
                complete=zsrc[DEFECTS].notna().all(axis=1).to_numpy()
                observed=zsrc[DEFECTS].notna().to_numpy()
                observedpass=(trans[DEFECTS].to_numpy()<=zsrc[DEFECTS].to_numpy()+1e-9)
                records.append(dict(split=split, config=name,
                    source_tripel_rate=float(np.mean(clf.predict(ezs)=='Tripel')),
                    transfer_tripel_rate=float(np.mean(clf.predict(ezt)=='Tripel')),
                    unconstrained_tripel_rate=float(np.mean(clf.predict(ezu)=='Tripel')),
                    source_tripel_probability=float(clf.predict_proba(ezs)[:,tripel_index].mean()),
                    transfer_tripel_probability=float(clf.predict_proba(ezt)[:,tripel_index].mean()),
                    unconstrained_tripel_probability=float(clf.predict_proba(ezu)[:,tripel_index].mean()),
                    heldout_correlation_MAE=correlation_mae,
                    observed_pair_feasibility=float(observedpass[observed].mean()),
                    complete_case_feasibility=float(valid[complete].mean()) if complete.any() else np.nan,
                    all_defects_verifiable_fraction=float(complete.mean()),
                    missing_source_pair_n=int((~observed).sum()),
                    real_accuracy=accuracy_score(labels[C], realpred),
                    real_balanced_accuracy=balanced_accuracy_score(labels[C], realpred),
                    generated_recognition=np.mean([r['generated_recognition'] for r in metricrows]),
                    energy_distance=np.mean([r['energy_distance'] for r in metricrows]),
                    empirical_baseline_energy=np.mean([r['empirical_baseline_energy'] for r in metricrows]),
                    diversity=np.mean([r['diversity'] for r in metricrows]),
                    diversity_ratio=np.nanmean([r['diversity_ratio'] for r in metricrows]),
                    holdout_coverage=np.mean([r['coverage_vs_training'] for r in metricrows]),
                    clipping=np.mean([r['clipped_coordinate_rate'] for r in metricrows]),
                    imputed_reference_feasibility=valid.mean(), unconstrained_imputed_reference_feasibility=unvalid.mean(),
                    source_target_distance=float(np.linalg.norm(zs-mt,axis=1).mean()/np.sqrt(len(features))),
                    transfer_target_distance=float(np.linalg.norm(zt-mt,axis=1).mean()/np.sqrt(len(features))),
                    unconstrained_target_distance=float(np.linalg.norm(zu-mt,axis=1).mean()/np.sqrt(len(features)))))
            print('Finished split', split, flush=True)
    records = pd.DataFrame(records)
    perstyle = pd.DataFrame(perstyle)
    records.to_csv(OUT/'evaluation_splits.csv', index=False)
    perstyle.to_csv(OUT/'evaluation_by_style.csv', index=False)
    pd.DataFrame(predrows).to_csv(OUT/'real_holdout_predictions.csv', index=False)
    records.groupby('config').agg(['mean','std']).to_csv(OUT/'ablation_summary.csv')
    return records, perstyle


def figures(m, generated, d, features, records, perstyle, physical):
    pca = PCA(2).fit(m.ztrain)
    fig, ax = plt.subplots(figsize=(7.2,5.2))
    colors = dict(Tripel='#d58600', Kriek='#c94863', Lambic='#367ba5')
    for s in TARGETS:
        real = pca.transform(m.ztrain[d.tasting_category_fine == s])
        fake = pca.transform(m.transform(generated[generated.target_style == s][features]))
        ax.scatter(fake[:,0],fake[:,1],s=12,alpha=.22,color=colors[s])
        ax.scatter(real[:,0],real[:,1],s=45,edgecolor='black',lw=.5,color=colors[s],label=s+' real')
    ax.set(xlabel='PC1 (%.1f%%)'%(100*pca.explained_variance_ratio_[0]),
           ylabel='PC2 (%.1f%%)'%(100*pca.explained_variance_ratio_[1]),
           title='Style-conditioned chemical fingerprints (full-data descriptive PCA)')
    ax.legend(frameon=False);fig.tight_layout();save(fig,'chemical_pca')
    summ=records.groupby('config').mean(numeric_only=True)
    fig,axs=plt.subplots(1,3,figsize=(12,4.2))
    for ax,col,title in zip(axs,['generated_recognition','energy_distance','diversity_ratio'],
                            ['Disjoint recogniser target rate','Held-out energy distance (lower better)','Generated / real diversity']):
        vals=summ[col];ax.barh(vals.index,vals.values,color='#367ba5');ax.set_title(title,fontsize=10)
        if col=='diversity_ratio':ax.axvline(1,color='black',ls='--',lw=1)
    fig.tight_layout();save(fig,'heldout_ablation')
    sub=perstyle[(perstyle.config=='main') & perstyle['style'].isin(TARGETS)]
    ag=sub.groupby('style')[['generated_recognition','real_holdout_recognition']].mean().reindex(TARGETS)
    fig,ax=plt.subplots(figsize=(6,4));ag.plot.bar(ax=ax,color=['#367ba5','#d58600'],rot=0)
    ax.set(ylabel='Target recognition rate',ylim=(0,1),title='Disjoint generator / evaluator / held-out real partitions')
    ax.legend(['Generated','Real held out'],frameon=False);fig.tight_layout();save(fig,'target_recognition')
    fig,axs=plt.subplots(2,2,figsize=(9,6))
    labels=['DMS (ug/L)','Diacetyl (mg/L)','4VG (mg/L)','trans-2-nonenal (mg/L)']
    for ax,f,label in zip(axs.flat,CORE,labels):
        ss=physical[physical.feature==f].sort_values('beer')
        ax.plot(ss.beer,ss.source,'o-',label='Pils/Lager source',color='#d58600')
        ax.plot(ss.beer,ss.transferred,'x--',label='Constrained Tripel',color='#367ba5')
        if ss.threshold_median.notna().any(): ax.axhline(ss.threshold_median.iloc[0],color='gray',ls=':',label='Median threshold')
        ax.set(xlabel='Beer ID (integer sample key)',ylabel=label)
    axs[0,0].legend(frameon=False,fontsize=8);fig.tight_layout();save(fig,'defect_constraints')


def save(fig,name):
    for ext in ['png','pdf','svg']:fig.savefig(OUT/(name+'.'+ext),dpi=300,bbox_inches='tight')
    plt.close(fig)


def physical_table(frame, tab):
    v=frame.copy()
    for f in frame.columns:
        row=tab.set_index('feature').loc[f]
        if row.storage_transform=='log10':v[f]=10**v[f]
    return v


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    d=pd.read_csv(DATA/'1.csv')
    cal=pd.read_excel(DATA/'8.xlsx',sheet_name='Calibrated chemical dataset')
    meta=pd.read_excel(DATA/'8.xlsx',sheet_name='Sensory thresholds')
    features=list(d.columns[3:]);tab=audit(d,cal,meta)
    d.groupby('tasting_category_fine').size().rename('n').to_csv(OUT/'style_counts.csv')
    records,perstyle=evaluate(d,features,tab)
    m=ConditionalGaussian(tab).fit(d[features],d.tasting_category_fine)
    rng=np.random.RandomState(SEED);parts=[]
    for s in TARGETS:
        g,rate=m.sample(s,200,rng);g.insert(0,'target_style',s)
        g.insert(0,'sample_id',[s+'_%03d'%i for i in range(200)])
        parts.append(g)
    generated=pd.concat(parts,ignore_index=True)
    generated.to_csv(OUT/'generated_profiles.csv',index=False)
    calibrated_features=tab[tab.calibrated].feature.tolist()
    genphysical=physical_table(generated[calibrated_features],tab)
    pd.concat([generated[['sample_id','target_style']],genphysical],axis=1).to_csv(OUT/'generated_calibrated_units.csv',index=False)
    src=d[d.tasting_category_fine=='Pils/Lager'].copy()
    transfer,uncon=m.constrained_shift(src[features]);transfer.insert(0,'source_beer',src.beer.to_numpy())
    transfer.insert(0,'target_style','Tripel');transfer.insert(0,'sample_id',['transfer_%s'%i for i in src.beer])
    transfer.to_csv(OUT/'transferred_profiles.csv',index=False)
    uncon.insert(0,'source_beer',src.beer.to_numpy());uncon.to_csv(OUT/'unconstrained_transfers.csv',index=False)
    phys=physical_table(transfer[calibrated_features],tab)
    pd.concat([transfer[['sample_id','target_style','source_beer']],phys],axis=1).to_csv(OUT/'transferred_calibrated_units.csv',index=False)
    sourcephys=physical_table(src[calibrated_features].reset_index(drop=True),tab)
    rows=[]
    for i,beer in enumerate(src.beer):
        for f in DEFECTS:
            md=tab.set_index('feature').loc[f]
            a=sourcephys.loc[i,f];b=phys.loc[i,f]
            rows.append(dict(beer=int(beer),feature=f,unit=md.unit,source=a,transferred=b,
                             delta=b-a,threshold_mean=md.threshold_mean,threshold_median=md.threshold_median,
                             source_observed=bool(pd.notna(a)),
                             missing_source_policy='none' if pd.notna(a) else 'output_zero_nonnegative_assumption',
                             source_excess_median=max(a-md.threshold_median,0) if pd.notna(md.threshold_median) and pd.notna(a) else np.nan,
                             transfer_excess_median=max(b-md.threshold_median,0) if pd.notna(md.threshold_median) else np.nan,
                             concentration_nonworsening=bool(b<=a+1e-9) if pd.notna(a) else np.nan))
    physical=pd.DataFrame(rows);physical.to_csv(OUT/'transfer_defect_audit.csv',index=False)
    zs=m.transform(src[features]);zt=m.transform(transfer[features]);zu=m.transform(uncon[features]);mu=m.means['Tripel'];p=len(features)
    distances=pd.DataFrame({'source_beer':src.beer.to_numpy(),'source_distance':np.linalg.norm(zs-mu,axis=1)/np.sqrt(p),
                            'constrained_distance':np.linalg.norm(zt-mu,axis=1)/np.sqrt(p),
                            'unconstrained_distance':np.linalg.norm(zu-mu,axis=1)/np.sqrt(p)})
    distances.to_csv(OUT/'transfer_distances.csv',index=False)
    sens=[]
    for alpha in [.25,.5,.75,1.,1.25]:
        tt,uu=m.constrained_shift(src[features],alpha=alpha);zz=m.transform(tt)
        observed=src[DEFECTS].notna().to_numpy()
        passed=tt[DEFECTS].to_numpy()<=src[DEFECTS].to_numpy()+1e-9
        sens.append(dict(alpha=alpha,mean_target_distance=np.linalg.norm(zz-mu,axis=1).mean()/np.sqrt(p),
                         mean_source_displacement=np.linalg.norm(zz-zs,axis=1).mean()/np.sqrt(p),
                         observed_pair_feasibility=float(passed[observed].mean()),
                         all_defects_verifiable_fraction=float(observed.all(axis=1).mean())))
    pd.DataFrame(sens).to_csv(OUT/'transfer_strength_sensitivity.csv',index=False)
    thresholds=[]
    for convention in ['threshold_mean','threshold_median']:
        for factor in [.5,1.,2.]:
            known=physical[physical[convention].notna() & physical.source_observed].copy();th=known[convention]*factor
            thresholds.append(dict(convention=convention,factor=factor,observed_pairs=len(known),
                 source_exceedances=int((known.source>th).sum()),transfer_exceedances=int((known.transferred>th).sum()),
                 excess_nonworsening_rate=float(np.mean(np.maximum(known.transferred-th,0)<=np.maximum(known.source-th,0)+1e-9))))
    pd.DataFrame(thresholds).to_csv(OUT/'threshold_sensitivity.csv',index=False)
    # Save transparent model arrays; not used to assert independent validity.
    np.savez_compressed(OUT/'conditional_gaussian_parameters.npz',columns=features,center=m.center,scale=m.scale,
                        covariance=m.cov,means=np.array([m.means[s] for s in m.classes]),classes=m.classes,
                        low=m.low,high=m.high,median=m.median,raw=m.raw,raw_scale=m.raw_scale)
    figures(m,generated,d,features,records,perstyle,physical)
    info={'seed':SEED,'n_samples':len(d),'n_features':p,'generated_per_target':200,
          'style_counts':d.tasting_category_fine.value_counts().to_dict(),
          'full_transfer_source_distance':distances.source_distance.mean(),
          'full_transfer_target_distance':distances.constrained_distance.mean(),
          'full_transfer_distance_reduction_fraction':1-distances.constrained_distance.mean()/distances.source_distance.mean(),
          'observed_pair_feasibility':float(physical.loc[physical.source_observed,'concentration_nonworsening'].astype(bool).mean()),
          'observed_pair_n':int(physical.source_observed.sum()),
          'unknown_pair_n':int((~physical.source_observed).sum()),
          'all_defects_verifiable_fraction':float(physical.groupby('beer').source_observed.all().mean()),
          'fully_observed_verified_sample_n':int(physical.groupby('beer').source_observed.all().sum()),
          'unidentifiable_constraints':['Stale hops: sensory attribute, no specific chemical threshold','trans-2-nonenal threshold absent; direct concentration nonincrease used'],
          'validation_design':'3 repeats x 3 rotations; generator/evaluator/real holdout mutually disjoint; all preprocessing fold-local; configs prespecified, no best-model selection on holdout',
          'model_kappa':2.,'temperature':.65}
    (OUT/'run_metadata.json').write_text(json.dumps(info,indent=2,ensure_ascii=False))
    print(json.dumps(info,ensure_ascii=False,indent=2))
    from q3_sensory import main as sensory_main
    from q3_verify import main as verify_main
    sensory_main()
    verify_main()


if __name__=='__main__':main()
```

=== B.13 code/q3\_publication\_figures.py
<b.13-codeq3_publication_figures.py>
```
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Publication-size Q3 figures, reading frozen CSVs only. Python 3.9.
No models are imported, trained, or run; no source data tables are modified.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parents[1] / 'output/q3'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'axes.titlesize': 11, 'axes.labelsize': 10,
                     'xtick.labelsize': 10, 'ytick.labelsize': 10,
                     'legend.fontsize': 9, 'pdf.fonttype': 42,
                     'svg.fonttype': 'none', 'axes.spines.top': False,
                     'axes.spines.right': False})


def save(fig, name):
    # Keep exact physical canvas size, not bbox_inches='tight' enlargement.
    for ext in ['png', 'pdf', 'svg']:
        fig.savefig(OUT / (name + '.' + ext), dpi=300)
    plt.close(fig)


def main():
    summary = pd.read_csv(OUT / 'generated_sensory_summary.csv')
    dimensions = ['A_malt_all', 'A_hops_all', 'A_esters_all', 'acidity',
                  'bitternes', 'sweetness', 'X4vg', 'diacetyl', 'dms',
                  'stale_hops', 't2n', 'lactic', 'acetic', 'barnyard',
                  'alcohol', 'body']
    labels = ['Malt aroma', 'Hop aroma', 'Ester aroma', 'Acidity', 'Bitterness',
              'Sweetness', '4VG', 'Diacetyl', 'DMS', 'Stale hops',
              'trans-2-nonenal', 'Lactic', 'Acetic', 'Barnyard', 'Alcohol', 'Body']
    values = summary.pivot(index='sensory_dimension', columns='style', values='mean').loc[
        dimensions, ['Tripel', 'Kriek', 'Lambic']]
    limit = max(.5, abs(values.to_numpy()).max())
    fig, ax = plt.subplots(figsize=(6.4, 5.0))
    fig.subplots_adjust(left=.28, right=.80, top=.88, bottom=.10)
    image = ax.imshow(values.to_numpy(), cmap='RdBu_r', vmin=-limit, vmax=limit,
                      aspect='auto', interpolation='nearest')
    ax.set_xticks(np.arange(3)); ax.set_xticklabels(values.columns)
    ax.set_yticks(np.arange(16)); ax.set_yticklabels(labels)
    ax.tick_params(axis='both', length=0, pad=6)
    fig.suptitle('Generated sensory fingerprints', y=.98, fontsize=11)
    # Subtitle is not allowed to imply an identifiable raw scoring scale.
    fig.text(.53, .925, 'Model predictions: standardized, not raw 0–6',
             ha='center', fontsize=9)
    cax = fig.add_axes([.84, .16, .025, .64])
    colorbar = fig.colorbar(image, cax=cax)
    colorbar.set_label('Predicted centered value', fontsize=9, labelpad=8)
    colorbar.ax.tick_params(labelsize=9)
    save(fig, 'sensory_fingerprints_publication')

    changes = pd.read_csv(OUT / 'transfer_sensory_changes.csv').set_index('dimension')
    picks = ['A_esters_all', 'acidity', 'sweetness', 'alcohol', 'body',
             'X4vg', 'diacetyl', 'dms', 'stale_hops', 't2n']
    short = ['Ester aroma', 'Acidity', 'Sweetness', 'Alcohol', 'Body',
             '4VG', 'Diacetyl', 'DMS', 'Stale hops', 'trans-2-nonenal']
    selected = changes.loc[picks]
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    fig.subplots_adjust(left=.25, right=.97, top=.80, bottom=.15)
    y = np.arange(len(picks))
    ax.barh(y-.18, selected.source_mean, .36, label='Source Pils/Lager', color='#d58600')
    ax.barh(y+.18, selected.transfer_mean, .36, label='Chemical-constrained transfer', color='#367ba5')
    ax.set_yticks(y); ax.set_yticklabels(short); ax.invert_yaxis()
    ax.axvline(0, color='gray', linewidth=.7)
    ax.set_xlabel('Model-predicted centered value (not raw 0–6)', fontsize=9)
    ax.legend(loc='lower center', bbox_to_anchor=(.50, 1.01), frameon=False, fontsize=9)
    fig.suptitle('Main transfer: mean sensory predictions', y=.96, fontsize=11)
    fig.text(.61, .035, 'Chemical nonincrease does not imply sensory-proxy monotonicity.',
             ha='center', fontsize=9)
    save(fig, 'transfer_sensory_publication')
    print('Created 2 publication figure sets; frozen tables and models unchanged.')


if __name__ == '__main__':
    main()
```

=== B.14 code/q3\_sensory.py
<b.14-codeq3_sensory.py>
```
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Q3 sensory interface closure: standardized model predictions, never panel scores."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from q1_interface import predict_profiles

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'赛道A-啤酒/output/q3'
DATA=ROOT/'题目/初赛赛题/赛道A/附件'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none'})


def save(fig,name):
    for ext in ['png','pdf','svg']:fig.savefig(OUT/(name+'.'+ext),dpi=300,bbox_inches='tight')
    plt.close(fig)


def main():
    d=pd.read_csv(DATA/'1.csv')
    g=pd.read_csv(OUT/'generated_profiles.csv')
    t=pd.read_csv(OUT/'transferred_profiles.csv')
    gp=predict_profiles(g)
    tp=predict_profiles(t)
    source=d.set_index('beer').loc[t.source_beer].reset_index()
    sp=predict_profiles(source)
    pd.concat([g[['sample_id','target_style']],gp],axis=1).to_csv(OUT/'generated_sensory_standardized.csv',index=False)
    pd.concat([t[['sample_id','target_style','source_beer']],tp],axis=1).to_csv(OUT/'transferred_sensory_standardized.csv',index=False)
    pd.concat([t[['source_beer']],sp],axis=1).to_csv(OUT/'source_sensory_standardized.csv',index=False)
    long=[]
    for s in ['Tripel','Kriek','Lambic']:
        pred=gp[g.target_style==s]
        for f in gp:
            long.append({'style':s,'sensory_dimension':f,'mean':pred[f].mean(),
                         'std':pred[f].std(),'q05':pred[f].quantile(.05),'q95':pred[f].quantile(.95)})
    summary=pd.DataFrame(long)
    summary.to_csv(OUT/'generated_sensory_summary.csv',index=False)
    selected=['A_malt_all','A_hops_all','A_esters_all','acidity','bitternes','sweetness',
              'X4vg','diacetyl','dms','stale_hops','t2n','lactic','acetic','barnyard','alcohol','body']
    means=summary.pivot(index='style',columns='sensory_dimension',values='mean').loc[['Tripel','Kriek','Lambic'],selected]
    fig,ax=plt.subplots(figsize=(11,3.8))
    limit=max(.5,abs(means.to_numpy()).max())
    im=ax.imshow(means.to_numpy(),cmap='RdBu_r',vmin=-limit,vmax=limit,aspect='auto')
    ax.set_xticks(range(len(selected)));ax.set_xticklabels(selected,rotation=45,ha='right')
    ax.set_yticks(range(3));ax.set_yticklabels(means.index)
    ax.set_title('Generated sensory fingerprints: model-predicted standardized scale (not 0–6)')
    fig.colorbar(im,ax=ax,label='Predicted centered panel value',shrink=.8)
    fig.tight_layout();save(fig,'sensory_fingerprints')
    changes=[]
    for f in sp:
        delta=tp[f].to_numpy()-sp[f].to_numpy()
        changes.append({'dimension':f,'source_mean':sp[f].mean(),'transfer_mean':tp[f].mean(),
                        'mean_delta':delta.mean(),'min_delta':delta.min(),'max_delta':delta.max(),
                        'predicted_nonincrease_n':int(sum(delta<=1e-9)), 'n_sources':len(delta)})
    changes=pd.DataFrame(changes)
    changes.to_csv(OUT/'transfer_sensory_changes.csv',index=False)
    fig,ax=plt.subplots(figsize=(9,4.2))
    picks=['A_esters_all','acidity','sweetness','alcohol','body','X4vg','diacetyl','dms','stale_hops','t2n']
    sub=changes.set_index('dimension').loc[picks]
    x=np.arange(len(picks));ax.bar(x-.18,sub.source_mean,.36,label='Source Pils/Lager',color='#d58600')
    ax.bar(x+.18,sub.transfer_mean,.36,label='Constrained Tripel transfer',color='#367ba5')
    ax.set_xticks(x);ax.set_xticklabels(picks,rotation=35,ha='right')
    ax.set(ylabel='Model-predicted centered panel value',title='Chemical constraints do not guarantee sensory-proxy monotonicity')
    ax.legend(frameon=False);fig.tight_layout();save(fig,'transfer_sensory')
    # Secondary, explicitly labelled surrogate-safe diagnostic. Main experiment untouched.
    from q3_model import ConditionalGaussian, DEFECTS
    audit=pd.read_csv(OUT/'scale_threshold_audit.csv')
    features=list(d.columns[3:])
    m=ConditionalGaussian(audit).fit(d[features],d.tasting_category_fine)
    median=d[features].median()
    selected_rows=[];selections=[]
    for i in range(len(t)):
        original=source.iloc[[i]][features].reset_index(drop=True)
        base=original.fillna(median)
        candidates=[]
        grid=np.linspace(0.,1.,21)
        for alpha in grid:
            if alpha==0:
                candidate=original.copy()
            else:
                candidate=base*(1-alpha)+t.iloc[[i]][features].reset_index(drop=True)*alpha
                for f in DEFECTS:
                    if original[f].isna().iloc[0]:candidate[f]=0.
            candidates.append(candidate)
        candidates=pd.concat(candidates,ignore_index=True)
        preds=predict_profiles(candidates)
        distance=np.linalg.norm(m.transform(candidates)-m.means['Tripel'],axis=1)/np.sqrt(len(features))
        feasible=preds.stale_hops.to_numpy()<=sp.stale_hops.iloc[i]+1e-9
        feasible[0]=True
        choice=int(np.argmin(np.where(feasible,distance,np.inf)))
        if distance[choice]>=distance[0]-1e-12:choice=0
        selected_rows.append(candidates.iloc[[choice]])
        selections.append(dict(source_beer=int(t.source_beer.iloc[i]),alpha=float(grid[choice]),
            fallback_to_source=bool(choice==0),source_target_distance=float(distance[0]),
            secondary_target_distance=float(distance[choice]),source_stale_hops=float(sp.stale_hops.iloc[i]),
            main_stale_hops=float(tp.stale_hops.iloc[i]),secondary_stale_hops=float(preds.stale_hops.iloc[choice]),
            secondary_stale_delta=float(preds.stale_hops.iloc[choice]-sp.stale_hops.iloc[i]),
            feasible_grid_points=int(feasible.sum())))
    secondary=pd.concat(selected_rows,ignore_index=True)
    secondary.insert(0,'source_beer',t.source_beer.to_numpy())
    secondary.to_csv(OUT/'secondary_surrogate_safe_transfers.csv',index=False)
    secondary_sens=predict_profiles(secondary)
    pd.concat([secondary[['source_beer']],secondary_sens],axis=1).to_csv(OUT/'secondary_surrogate_safe_sensory.csv',index=False)
    selection=pd.DataFrame(selections)
    selection.to_csv(OUT/'secondary_surrogate_safe_audit.csv',index=False)
    fig,axs=plt.subplots(1,2,figsize=(10,4))
    x=np.arange(len(selection))
    axs[0].bar(x-.18,selection.main_stale_hops-selection.source_stale_hops,.36,label='Main chemical projection',color='#d58600')
    axs[0].bar(x+.18,selection.secondary_stale_delta,.36,label='Secondary surrogate screen',color='#367ba5')
    axs[0].axhline(0,color='black',lw=.8);axs[0].set_xticks(x);axs[0].set_xticklabels(selection.source_beer,rotation=45)
    axs[0].set(xlabel='Source Beer integer ID',ylabel='Predicted stale_hops change',title='Proxy constraint only, not measured sensory safety')
    axs[0].legend(frameon=False,fontsize=8)
    axs[1].bar(x,selection.alpha,color='#367ba5');axs[1].set_xticks(x);axs[1].set_xticklabels(selection.source_beer,rotation=45)
    axs[1].set(xlabel='Source Beer integer ID',ylabel='Selected interpolation strength',ylim=(0,1.05),title='Zero means original-spectrum fallback')
    fig.tight_layout();save(fig,'secondary_surrogate_screen')
    print('SECONDARY',selection.to_string(index=False))
    info={'interface':'q1_interface.predict_profiles','n_generated':len(g),'n_transferred':len(t),
          'sensory_dimensions':len(gp.columns),'scale':'50 centered/standardized attachment-4 target dimensions, not raw 0–6',
          'validation_status':'Q1 predictor is separately cross-validated; Q3 images are model projections, not independent sensory measurements.',
          'stale_hops_policy':'No measured chemical/threshold mapping exists. Predicted stale_hops deltas are diagnostic only, not a chemical guarantee.'}
    (OUT/'sensory_interface_metadata.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
    print(changes[changes.dimension.isin(['X4vg','diacetyl','dms','stale_hops','t2n'])].to_string(index=False))


if __name__=='__main__':main()
```

=== B.15 code/q3\_verify.py
<b.15-codeq3_verify.py>
```
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Independent numerical and artifact checks for Q3, Python 3.9."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'赛道A-啤酒/output/q3'


def main():
    g=pd.read_csv(OUT/'generated_profiles.csv')
    t=pd.read_csv(OUT/'transferred_profiles.csv')
    a=pd.read_csv(OUT/'transfer_defect_audit.csv')
    params=np.load(OUT/'conditional_gaussian_parameters.npz')
    columns=params['columns'].tolist()
    assert g.shape[0]==600 and t.shape[0]==11 and len(columns)==231
    assert np.isfinite(g[columns].to_numpy()).all()
    assert np.isfinite(t[columns].to_numpy()).all()
    observed=a.source.notna()
    assert observed.sum()==97 and (~observed).sum()==2
    assert (a.loc[observed,'transferred']<=a.loc[observed,'source']+1e-9).all()
    assert np.max(abs(a.loc[~observed,'transferred']))<1e-9
    assert a.loc[~observed,'concentration_nonworsening'].isna().all()
    cov=params['covariance'];assert np.linalg.eigvalsh(cov).min()>0
    # macOS Accelerate may set floating-point flags spuriously; compare BLAS to
    # explicit non-BLAS contraction on the actual finite saved covariance.
    x=np.random.RandomState(20261023).normal(size=(40,len(columns)))
    with np.errstate(all='ignore'):
        blas=x@np.linalg.cholesky(cov).T
    direct=np.einsum('ij,kj->ik',x,np.linalg.cholesky(cov),optimize=False)
    maxerr=float(np.max(abs(blas-direct)))
    assert np.isfinite(blas).all() and maxerr<1e-10
    r=pd.read_csv(OUT/'evaluation_splits.csv')
    assert len(r)==54 and r.split.nunique()==9
    membership=pd.concat([pd.read_csv(OUT/('split_membership_%d.csv'%k)) for k in range(9)],ignore_index=True)
    for k,block in membership.groupby('split'):
        assert len(block)==250 and block.beer.nunique()==250
        A=set(block[block.role=='A_generator'].beer)
        B=set(block[block.role=='B_recognizer'].beer)
        C=set(block[block.role=='C_real_holdout'].beer)
        assert not (A&B or A&C or B&C)
    assert (membership[membership.role=='C_real_holdout'].groupby('beer').size()==3).all()
    membership.to_csv(OUT/'split_membership.csv',index=False)
    numeric=r.select_dtypes(include=[np.number])
    assert np.isfinite(numeric.drop(columns=['complete_case_feasibility'],errors='ignore').to_numpy()).all()
    # Unknown 161 fields stay in native units, never relabelled mg/L.
    for f in ['generated_calibrated_units.csv','transferred_calibrated_units.csv']:
        b=pd.read_csv(OUT/f)
        assert b.shape[1] in [72,73]
    audit=pd.read_csv(OUT/'scale_threshold_audit.csv')
    checks={'generated_rows':len(g),'transfer_rows':len(t),'chemical_features':len(columns),
            'generated_all_finite':True,'transfer_all_finite':True,
            'observed_constraint_pairs':int(observed.sum()),'observed_nonincrease_fraction':1.,
            'unknown_constraint_pairs':int((~observed).sum()),'unknown_output_zero':True,
            'unknown_certificate_remains_NA':True,'covariance_min_eigenvalue':float(np.linalg.eigvalsh(cov).min()),
            'blas_vs_explicit_contraction_max_abs_error':maxerr,
            'evaluation_rows':len(r),'evaluation_splits':int(r.split.nunique()),
            'generated_unique_rows':int(g[columns].drop_duplicates().shape[0]),
            'calibrated_columns':int(audit.calibrated.sum()),
            'calibration_disagreements_positive_pairs':int(audit.calibration_disagreement_n.sum()),
            'verification_passed':True}
    (OUT/'verification.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
    # Complete distribution summaries, not just selected published examples.
    for filename,metadata,output in [('generated_profiles.csv',['sample_id','target_style'],'generated_native_summary.csv'),
                                     ('generated_calibrated_units.csv',['sample_id','target_style'],'generated_physical_summary.csv')]:
        frame=pd.read_csv(OUT/filename);records=[]
        for style,group in frame.groupby('target_style'):
            for feature in [f for f in frame if f not in metadata]:
                v=group[feature]
                records.append(dict(style=style,feature=feature,n=len(v),mean=v.mean(),std=v.std(),
                                    min=v.min(),q05=v.quantile(.05),median=v.median(),q95=v.quantile(.95),max=v.max()))
        pd.DataFrame(records).to_csv(OUT/output,index=False)
    metrics=r.groupby('config').mean(numeric_only=True).drop(columns=['split'])
    metrics.to_csv(OUT/'metrics_summary.csv')
    metricstd=r.groupby('config').std(numeric_only=True).drop(columns=['split'])
    metricstd.to_csv(OUT/'metrics_split_std.csv')
    bystyle=pd.read_csv(OUT/'evaluation_by_style.csv')
    target=bystyle[(bystyle.config=='main') & bystyle['style'].isin(['Tripel','Kriek','Lambic'])].groupby('style').mean(numeric_only=True).drop(columns=['split'])
    target.to_csv(OUT/'target_styles_summary.csv')
    secondary=pd.read_csv(OUT/'secondary_surrogate_safe_audit.csv')
    report={'main':metrics.loc['main'].to_dict(),'main_split_std':metricstd.loc['main'].to_dict(),
            'target_styles':target.to_dict(orient='index'),
            'secondary':{'nonfallback_n':int((~secondary.fallback_to_source).sum()),
                         'fallback_n':int(secondary.fallback_to_source.sum()),
                         'predicted_stale_nonincrease_n':int((secondary.secondary_stale_delta<=1e-9).sum()),
                         'source_target_distance':float(secondary.source_target_distance.mean()),
                         'secondary_target_distance':float(secondary.secondary_target_distance.mean()),
                         'relative_distance_reduction':float(1-secondary.secondary_target_distance.mean()/secondary.source_target_distance.mean())},
            'uncertainty_note':'Split standard deviations are descriptive, not confidence intervals; repetitions reuse beers.'}
    (OUT/'metrics_summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(checks,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
```

=== B.16 code/render\_ai\_record.py
<b.16-coderender_ai_record.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Render the factual tool-use record; no model estimation or result changes."""
from pathlib import Path
import typst
from render_paper import pandoc

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / 'paper'


def main():
    source = PAPER / 'AI工具使用详情说明.md'
    content = pandoc(source.read_text(), 'typst')
    prefix = r'''#set page(paper: "a4", margin: (x: 23mm, y: 21mm), numbering: "1", number-align: center)
#set text(font: ("Songti SC", "Times New Roman"), size: 10.5pt, lang: "zh")
#set par(justify: true, leading: 0.65em, spacing: 0.65em)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 17pt, weight: "bold")
#show heading.where(level: 2): set text(size: 13pt, weight: "bold")
#set table(inset: 4pt, stroke: 0.35pt + rgb("bbbbbb"))
#show table: set text(size: 8.5pt)
#set figure(numbering: none)
#let sect = sym.inter
'''
    target = PAPER / 'AI工具使用详情说明_排版.typ'
    target.write_text(prefix + content)
    typst.compile(str(target), output=str(PAPER / 'AI工具使用详情说明.pdf'),
                  root=str(ROOT), font_paths=['/System/Library/Fonts'])
    print('AI use record PDF created')


if __name__ == '__main__':
    main()
```

=== B.17 code/render\_main\_v2.py
<b.17-coderender_main_v2.py>
`````````
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render the integrated v2 main manuscript without changing v1 or experiments.

Use the DSH bundled Python (python-docx/lxml). The already installed native
Python/Typst renders the PDF. PANDOC may override the executable location.
AI-assisted presentation: DeepSeek Harness, gpt-6.1-sol, 2026-10-24.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
PAPER = ROOT / 'paper'
OUT = ROOT / 'output/manuscript_v2'
SOURCE = PAPER / '主稿_v2.md'
STEM = PAPER / '啤酒风味建模论文_主稿_v2'
DEFAULT_PANDOC = '/tmp/mathorcup-pandoc-arm/pandoc-3.8.3-arm64/bin/pandoc'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_text(path, text):
    path.write_text(text, encoding='utf-8')


def pandoc(text, target, args, extra=None):
    command = [args.pandoc, '-f', 'markdown+tex_math_dollars', '-t', target,
               '--resource-path=' + str(PAPER), '--wrap=none',
               '--syntax-highlighting=none'] + (extra or [])
    result = subprocess.run(command, input=text, text=True, capture_output=True,
                            cwd=str(PAPER), check=True)
    if 'Could not convert TeX math' in result.stderr or 'Could not fetch resource' in result.stderr:
        raise RuntimeError('Refusing a math/resource fallback from Pandoc:\n' + result.stderr)
    if result.stderr.strip():
        print(result.stderr.strip())
    return result.stdout


def split_source(text):
    title = re.search(r'^#\s+(.+)$', text, re.M)
    if title is None:
        raise ValueError('Missing title')
    rest = text[title.end():].lstrip()
    headings = list(re.finditer(r'^##\s+(.+)$', rest, re.M))
    first = next((h for h in headings if '摘要' not in h.group(1)), None)
    if first is None:
        raise ValueError('Missing main body')
    return title.group(1), rest[:first.start()].strip(), rest[first.start():].strip()


def source_appendix():
    programs = sorted((ROOT / 'code').rglob('*.py'))
    programs += sorted((ROOT / 'output/audit').glob('*.py'))
    chunks = ['## 附录B 全部实际使用程序\n',
              '以下保留本研究所用计算、审计及呈现程序的完整文本，含历史对照与新主稿入口。'
              '源程序按版面自动折行；可执行原文件、环境及输入指纹另随私有支撑材料保存。'
              '原始赛题数据与公开来源原始缓存不重复收入论文。\n']
    hashes = {}
    for i, path in enumerate(programs, 1):
        relative = path.relative_to(ROOT).as_posix()
        code = path.read_text(encoding='utf-8')
        hashes[str(path.relative_to(REPO))] = digest(path)
        chunks += ['### B.%d %s\n' % (i, relative),
                   '````````python\n' + code.rstrip('\n') + '\n````````\n']
    config = ROOT / 'code/research_v2/protocol.json'
    chunks += ['### B.%d 冻结机器评价协议\n' % (len(programs) + 1),
               '````````json\n' + config.read_text(encoding='utf-8').rstrip('\n') + '\n````````\n']
    hashes[str(config.relative_to(REPO))] = digest(config)
    return '\n'.join(chunks), hashes


def build_reference():
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.oxml.ns import qn
    from docx.enum.style import WD_STYLE_TYPE
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(2.1)
    section.left_margin = section.right_margin = Cm(2.3)
    for name in ['Normal', 'Body Text', 'First Paragraph', 'Compact']:
        try:
            style = document.styles[name]
        except KeyError:
            style = document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            style.base_style = document.styles['Normal']
        style.font.name, style.font.size = 'Times New Roman', Pt(10.5)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '宋体')
        style.paragraph_format.line_spacing = 1.22
        style.paragraph_format.space_after = Pt(5)
    for name, size in [('Title', 18), ('Subtitle', 13), ('Heading 1', 15),
                       ('Heading 2', 13), ('Heading 3', 11)]:
        style = document.styles[name]
        style.font.name, style.font.size = 'Times New Roman', Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '黑体')
        style.paragraph_format.keep_with_next = True
    for name, kind in [('Source Code', WD_STYLE_TYPE.PARAGRAPH),
                       ('Verbatim Char', WD_STYLE_TYPE.CHARACTER)]:
        try:
            style = document.styles[name]
        except KeyError:
            style = document.styles.add_style(name, kind)
        style.font.name, style.font.size = 'Menlo', Pt(7)
    reference = PAPER / '主稿_v2排版参考.docx'
    document.save(str(reference))
    return reference


def finish_docx(path, title):
    from docx import Document
    from docx.enum.section import WD_SECTION_START
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt
    document = Document(str(path))
    for paragraph in document.paragraphs:
        if paragraph.text == title:
            paragraph.style = 'Title'
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif paragraph.text.strip() == '摘要':
            paragraph.style = 'Subtitle'
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    first = next(p for p in document.paragraphs
                 if p.style.name.startswith('Heading') and p.text not in ['摘要', title])
    toc_title = first.insert_paragraph_before('目录')
    toc_title.style = 'Title'
    toc_title.paragraph_format.page_break_before = True
    toc = first.insert_paragraph_before()
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'TOC \\o "1-2" \\h \\z \\u')
    run, text = OxmlElement('w:r'), OxmlElement('w:t')
    text.text = '在 Word 中更新目录域；PDF 已含完整目录。编辑后需重新核对分页。'
    run.append(text)
    field.append(run)
    toc._p.append(field)
    document.add_section(WD_SECTION_START.NEW_PAGE)
    section_paragraph = next(p for p in reversed(document.paragraphs)
                             if p._p.pPr is not None and p._p.pPr.find(qn('w:sectPr')) is not None)
    first._p.addprevious(section_paragraph._p)
    main = document.sections[-1]
    main.footer.is_linked_to_previous = False
    footer = main.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    page_field = OxmlElement('w:fldSimple')
    page_field.set(qn('w:instr'), 'PAGE')
    footer._p.append(page_field)
    start = OxmlElement('w:pgNumType')
    start.set(qn('w:start'), '1')
    main._sectPr.append(start)
    update = OxmlElement('w:updateFields')
    update.set(qn('w:val'), 'true')
    document.settings.element.append(update)
    for table in document.tables:
        table.autofit = True
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(8)
        if table.rows:
            repeat = OxmlElement('w:tblHeader')
            table.rows[0]._tr.get_or_add_trPr().append(repeat)
    for paragraph in document.paragraphs:
        if paragraph.text.startswith('附录B 全部实际使用程序'):
            paragraph.paragraph_format.page_break_before = True
        if paragraph.style.name == 'Source Code':
            paragraph.paragraph_format.line_spacing = 1
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.keep_with_next = False
    document.core_properties.title = title
    document.core_properties.author = ''
    document.core_properties.last_modified_by = ''
    document.save(str(path))


PREFIX = r'''#set page(paper: "a4", margin: (x: 23mm, y: 21mm), numbering: none)
#set text(font: ("Songti SC", "Times New Roman"), size: 10.5pt, lang: "zh")
#set par(justify: true, leading: 0.65em, spacing: 0.65em)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 17pt, weight: "bold")
#show heading.where(level: 2): set text(size: 13pt, weight: "bold")
#show heading.where(level: 3): set text(size: 11pt, weight: "bold")
#show heading: set block(above: 1.1em, below: 0.55em)
#set table(inset: 4pt, stroke: 0.35pt + rgb("bbbbbb"))
#show table: set text(size: 8pt)
#show figure: set block(breakable: false)
#show figure.where(kind: table): set block(breakable: true)
#set figure(gap: 0.5em, numbering: none)
#show raw.where(block: true): it => {
  set text(font: ("Menlo", "Songti SC"), size: 6.8pt)
  set par(justify: false, leading: 0.25em, spacing: 0pt)
  block(width: 100%, breakable: true)[
    #for row in it.text.split("\n") {
      text(row.clusters().chunks(100).map(part => part.join()).join("\u{200b}"))
      linebreak()
    }
  ]
}
#let horizontalrule = line(length: 100%, stroke: 0.5pt)
#let sect = sym.inter
'''


def compile_pdf(typfile, destination, args):
    env = os.environ.copy()
    env['PYTHONPATH'] = args.typst_packages
    program = ('import typst,sys; typst.compile(sys.argv[1],output=sys.argv[2],'
               'root=sys.argv[3],font_paths=["/System/Library/Fonts",'
               '"/System/Library/Fonts/Supplemental"])')
    result = subprocess.run([args.typst_python, '-c', program, str(typfile), str(destination), str(ROOT)],
                            env=env, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError('Typst compilation failed:\n' + result.stderr)
    if result.stderr.strip():
        print(result.stderr.strip())


def render_notice(args):
    source = PAPER / 'AI工具使用详情说明_主稿v2.md'
    text = source.read_text(encoding='utf-8')
    typfile = PAPER / 'AI工具使用详情说明_主稿v2_排版.typ'
    pdf = PAPER / 'AI工具使用详情说明_主稿v2.pdf'
    prefix = PREFIX.replace('numbering: none)', 'numbering: "1", number-align: center)', 1)
    write_text(typfile, prefix + '\n' + pandoc(text, 'typst', args))
    compile_pdf(typfile, pdf, args)
    return {'source': str(source.relative_to(ROOT)), 'source_sha256': digest(source),
            'pdf': str(pdf.relative_to(ROOT)), 'pdf_sha256': digest(pdf)}


def check_links(text):
    outside_code = re.sub(r'(?ms)^(`{3,})[^\n]*\n.*?^\1\s*$', '', text)
    paths = []
    for target in re.findall(r'\]\(<?([^\s)>]+)>?\)', outside_code):
        if re.match(r'^(?:https?://|mailto:|#)', target):
            continue
        local = target.split('#', 1)[0]
        path = (PAPER / local).resolve()
        if not path.exists():
            raise AssertionError('Broken manuscript link: ' + target)
        paths.append(str(path.relative_to(REPO)))
    return sorted(set(paths))


def check_pdf_and_docx(pdf, docx, args):
    env = os.environ.copy()
    env['PYTHONPATH'] = args.typst_packages
    program = r'''import json,re,sys
from pypdf import PdfReader,PdfWriter
pdf,reading,extracted=sys.argv[1:]
reader=PdfReader(pdf)
pages=[p.extract_text() or '' for p in reader.pages]
starts=[i for i,p in enumerate(pages) if i>1 and re.sub(r'\s+','',p).startswith('附录B全部实际使用程序')]
if len(starts)!=1: raise AssertionError('Cannot uniquely locate source appendix: '+str(starts))
start=starts[0]
if not 0<start-2<=30: raise AssertionError('Body/reference/short appendix exceeds 30 pages')
if '关键词' not in pages[0] or '目录' not in pages[1]: raise AssertionError('Invalid cover/TOC layout')
if any(not re.sub(r'\s+','',p) for p in pages): raise AssertionError('Empty PDF page')
if not re.sub(r'\s+','',pages[2]).endswith('1'): raise AssertionError('Body page numbering does not start at 1')
writer=PdfWriter()
for p in reader.pages[:start]: writer.add_page(p)
writer.add_metadata({'/Title':'啤酒风味建模论文 主稿v2 正文阅读版','/Author':''})
with open(reading,'wb') as output: writer.write(output)
with open(extracted,'w',encoding='utf-8') as output: output.write('\n\n'.join('【PDF第%d页】\n%s'%(i+1,p) for i,p in enumerate(pages[:start])))
print(json.dumps({'pdf_pages':len(pages),'reading_pdf_pages':start,'front_matter_pages':2,'main_plus_reference_and_short_appendix_pages':start-2,'source_appendix_start_pdf_page':start+1,'source_appendix_pages':len(pages)-start,'nonempty_pages':len(pages)},ensure_ascii=False))
'''
    reading = STEM.with_name(STEM.name + '_正文.pdf')
    extracted = OUT / '正文PDF提取.txt'
    result = subprocess.run([args.typst_python, '-c', program, str(pdf), str(reading), str(extracted)],
                            env=env, text=True, capture_output=True, check=True)
    checks = json.loads(result.stdout)
    with zipfile.ZipFile(docx) as archive:
        if archive.testzip() is not None:
            raise AssertionError('DOCX CRC failure')
        xml = archive.read('word/document.xml').decode('utf-8')
        checks['docx_native_math_elements'] = xml.count('<m:oMath>')
        checks['docx_embedded_images'] = sum(n.startswith('word/media/') for n in archive.namelist())
        checks['docx_tables'] = xml.count('<w:tbl>')
        checks['docx_sections'] = xml.count('<w:sectPr')
        if checks['docx_native_math_elements'] < 10 or checks['docx_sections'] != 2:
            raise AssertionError('Missing native math or document sections')
        if 'b612-lp' in archive.read('docProps/core.xml').decode('utf-8'):
            raise AssertionError('Author metadata is not anonymous')
    return checks, reading


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pandoc', default=os.environ.get('PANDOC', DEFAULT_PANDOC))
    parser.add_argument('--typst-python', default='/usr/bin/python3')
    parser.add_argument('--typst-packages', default='/tmp/mathorcup-render-deps')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    ai_notice = render_notice(args)
    text = SOURCE.read_text(encoding='utf-8')
    source_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()
    links = check_links(text)
    title, abstract, body = split_source(text)
    appendix, program_hashes = source_appendix()
    full = text + '\n\n' + appendix
    write_text(PAPER / '主稿_v2_含源码.md', full)
    reference = build_reference()
    docx, pdf = STEM.with_suffix('.docx'), STEM.with_suffix('.pdf')
    pandoc(full, 'docx', args, ['-o', str(docx), '--reference-doc=' + str(reference)])
    finish_docx(docx, title)
    document = PREFIX + '\n#set heading(outlined: false)\n'
    document += pandoc('# ' + title + '\n\n' + abstract, 'typst', args)
    document += '\n#pagebreak()\n#set heading(outlined: true)\n#outline(title: [目录], depth: 2, indent: 1em)\n'
    document += '\n#pagebreak()\n#set page(numbering: "1", number-align: center)\n#counter(page).update(1)\n'
    document += pandoc(body, 'typst', args)
    document += '\n#if sys.inputs.at("body-only", default: "false") != "true" [\n'
    document += '\n#pagebreak()\n#set heading(outlined: false)\n'
    document += pandoc(appendix, 'typst', args)
    document += '\n]\n'
    typfile = PAPER / '主稿_v2_排版.typ'
    write_text(typfile, document)
    compile_pdf(typfile, pdf, args)
    checks, reading = check_pdf_and_docx(pdf, docx, args)
    if digest(SOURCE) != source_hash:
        raise AssertionError('Writer changed source during rendering; rerender the final snapshot')
    for relative, expected in program_hashes.items():
        if digest(REPO / relative) != expected:
            raise AssertionError('Program changed while rendering: ' + relative)
    checks.update(status='pass', source=str(SOURCE.relative_to(ROOT)), source_sha256=source_hash,
                  renderer_sha256=digest(Path(__file__)), source_appendix_program_count=len(program_hashes) - 1,
                  source_appendix_hashes=program_hashes, local_link_count=len(links), local_links=links,
                  ai_notice=ai_notice, docx=str(docx.relative_to(ROOT)), pdf=str(pdf.relative_to(ROOT)),
                  reading_pdf=str(reading.relative_to(ROOT)), official_submission=False,
                  scope='Integrated main manuscript; presentation only; not new experiments or external validation.',
                  note='DOCX is editable; Word pagination can differ and its TOC field needs updating after edits.')
    checks['deliverable_sha256'] = {str(p.relative_to(ROOT)): digest(p) for p in [docx, pdf, reading]}
    write_text(PAPER / '主稿_v2排版检查.json', json.dumps(checks, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in checks.items() if k not in ['source_appendix_hashes', 'local_links']},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
`````````

=== B.18 code/render\_paper.py
<b.18-coderender_paper.py>
````
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Render the evidence-based Markdown draft to editable DOCX and typeset PDF.

Run with system Python (native extension compatible):
  PYTHONPATH=/tmp/mathorcup-render-deps /usr/bin/python3 code/render_paper.py
Dependencies: python-docx, pypdf, typst; ARM pandoc executable (PANDOC env).
This is presentation only: it never modifies experiment results or input data.
"""
import os
import re
import json
import subprocess
from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / 'paper'
PANDOC = os.environ.get('PANDOC', '/tmp/mathorcup-pandoc-arm/pandoc-3.8.3-arm64/bin/pandoc')
SOURCE = PAPER / '初稿_v1.md'
STEM = PAPER / '啤酒风味建模论文_初稿_v1'


def pandoc(text, target, extra=None):
    proc = subprocess.run([PANDOC, '-f', 'markdown+tex_math_dollars', '-t', target,
                           '--resource-path=' + str(PAPER), '--wrap=none'] + (extra or []),
                          input=text, text=True, capture_output=True, cwd=str(PAPER))
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    if proc.stderr:
        print(proc.stderr)
    return proc.stdout


def split_source(text):
    title = re.search(r'^#\s+(.+)$', text, re.M)
    if not title:
        raise ValueError('Missing top-level title')
    rest = text[title.end():].lstrip()
    headings = list(re.finditer(r'^##\s+(.+)$', rest, re.M))
    first_main = next((h for h in headings if '摘要' not in h.group(1)), None)
    if first_main is None:
        raise ValueError('Missing main body')
    abstract = rest[:first_main.start()].strip()
    body = rest[first_main.start():].strip()
    return title.group(1), abstract, body


def source_appendix():
    chunks = ['## 附录B 完整可复现程序\n',
              '以下程序随初稿冻结；实验数据为官方附件，不随支撑材料重复分发。'
              '渲染程序只改变呈现形式，不参与模型估计。\n']
    programs = sorted((ROOT / 'code').glob('*.py'))
    programs += sorted((ROOT / 'output/audit').glob('*.py'))
    for path in programs:
        if path.name == '01_eda.py':
            continue  # Superseded exploratory script, not relied on by this draft.
        chunks += ['### ' + str(path.relative_to(ROOT)) + '\n',
                   '```python\n' + path.read_text() + '\n```\n']
    return '\n'.join(chunks)


def build_reference():
    from docx import Document
    from docx.shared import Cm, Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.2)
    sec.left_margin, sec.right_margin = Cm(2.3), Cm(2.3)
    for name in ['Normal', 'Body Text', 'First Paragraph', 'Compact']:
        try:
            s = doc.styles[name]
        except KeyError:
            continue
        s.font.name = 'Times New Roman'
        s.font.size = Pt(10.5)
        s.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '宋体')
        s.paragraph_format.line_spacing = 1.22
        s.paragraph_format.space_after = Pt(5)
    for name, size in [('Title', 18), ('Heading 1', 15), ('Heading 2', 13), ('Heading 3', 11)]:
        s = doc.styles[name]
        s.font.name = 'Times New Roman'
        s.font.size = Pt(size)
        s.font.color.rgb = __import__('docx').shared.RGBColor(0, 0, 0)
        s.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '黑体')
        s.paragraph_format.keep_with_next = True
    for name in ['Source Code', 'Verbatim Char']:
        try:
            doc.styles[name].font.name = 'Menlo'
            doc.styles[name].font.size = Pt(7)
        except KeyError:
            pass
    path = PAPER / '排版参考.docx'
    doc.save(str(path))
    return path


def finish_docx(path, title):
    from docx import Document
    from docx.enum.section import WD_SECTION_START
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, Cm
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc = Document(str(path))
    for paragraph in doc.paragraphs:
        if paragraph.text == title:
            paragraph.style = 'Title'
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif paragraph.text.strip() == '摘要':
            paragraph.style = 'Subtitle'
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    main = next(p for p in doc.paragraphs if p.style.name.startswith('Heading')
                and '摘要' not in p.text and p.text != title)
    # Two unnumbered front-matter pages, then a new page-numbered section.
    toc_title = main.insert_paragraph_before('目录')
    toc_title.style = 'Title'
    toc_title.paragraph_format.page_break_before = True
    toc = main.insert_paragraph_before()
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'TOC \\o "1-2" \\h \\z \\u')
    r = OxmlElement('w:r')
    t = OxmlElement('w:t')
    t.text = '（在 Word 中更新目录域以显示页码；PDF 已生成完整目录）'
    r.append(t)
    field.append(r)
    toc._p.append(field)
    doc.add_section(WD_SECTION_START.NEW_PAGE)
    paras = doc.paragraphs
    section_paragraph = next(p for p in reversed(paras) if p._p.pPr is not None
                             and p._p.pPr.find(qn('w:sectPr')) is not None)
    main._p.addprevious(section_paragraph._p)
    main_sec = doc.sections[-1]
    main_sec.footer.is_linked_to_previous = False
    foot = main_sec.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = OxmlElement('w:fldSimple')
    pf.set(qn('w:instr'), 'PAGE')
    foot._p.append(pf)
    pn = OxmlElement('w:pgNumType')
    pn.set(qn('w:start'), '1')
    main_sec._sectPr.append(pn)
    settings = doc.settings.element
    update = OxmlElement('w:updateFields')
    update.set(qn('w:val'), 'true')
    settings.append(update)
    for table in doc.tables:
        table.autofit = True
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(8)
        if table.rows:
            header = OxmlElement('w:tblHeader')
            table.rows[0]._tr.get_or_add_trPr().append(header)
    for p in doc.paragraphs:
        if p.text.startswith('附录B 完整可复现程序'):
            p.paragraph_format.page_break_before = True
        if p.style.name == 'Source Code':
            p.paragraph_format.line_spacing = 1
            p.paragraph_format.space_after = Pt(0)
    doc.core_properties.title = title
    doc.core_properties.author = ''
    doc.core_properties.last_modified_by = ''
    doc.save(str(path))


def render_pdf(title, abstract, body, appendix):
    import typst
    # Pandoc emits mathematical Typst, preserving editable formula semantics in DOCX.
    cover = pandoc('# ' + title + '\n\n' + abstract, 'typst')
    content = pandoc(body, 'typst')
    source = pandoc(appendix, 'typst', ['--syntax-highlighting=none'])
    prefix = r'''#set page(paper: "a4", margin: (x: 23mm, y: 21mm), numbering: none)
#set text(font: ("Songti SC", "Times New Roman"), size: 10.5pt, lang: "zh")
#set par(justify: true, leading: 0.65em, spacing: 0.65em)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 17pt, weight: "bold")
#show heading.where(level: 2): set text(size: 13pt, weight: "bold")
#show heading.where(level: 3): set text(size: 11pt, weight: "bold")
#show heading: set block(above: 1.2em, below: 0.6em)
#set table(inset: 4pt, stroke: 0.35pt + rgb("bbbbbb"))
#show table: set text(size: 8pt)
#show figure: set block(breakable: false)
#set figure(gap: 0.5em, numbering: none)
#show raw.where(block: true): it => {
  set text(font: ("Menlo", "Songti SC"), size: 6.8pt)
  set par(justify: false, leading: 0.25em, spacing: 0pt)
  block(width: 100%, breakable: true)[
    #for row in it.text.split("\n") {
      text(row)
      linebreak()
    }
  ]
}
#let horizontalrule = line(length: 100%, stroke: 0.5pt)
// Pandoc 3.8 emits the older name for the intersection math symbol.
#let sect = sym.inter
'''
    document = prefix + '\n#set heading(outlined: false)\n' + cover
    document += '\n#pagebreak()\n#set heading(outlined: true)\n#outline(title: [目录], depth: 2, indent: 1em)\n'
    document += '\n#pagebreak()\n#set page(numbering: "1", number-align: center)\n#counter(page).update(1)\n'
    document += content
    document += '\n#pagebreak()\n' + source
    typfile = PAPER / '初稿_v1_排版.typ'
    typfile.write_text(document)
    typst.compile(str(typfile), output=str(STEM.with_suffix('.pdf')), root=str(ROOT),
                  font_paths=['/System/Library/Fonts', '/System/Library/Fonts/Supplemental'])


def main():
    text = SOURCE.read_text()
    title, abstract, body = split_source(text)
    appendix = source_appendix()
    reference = build_reference()
    full = text + '\n\n' + appendix
    (PAPER / '初稿_v1_含源码.md').write_text(full)
    dest = STEM.with_suffix('.docx')
    pandoc(full, 'docx', ['-o', str(dest), '--reference-doc=' + str(reference)])
    finish_docx(dest, title)
    render_pdf(title, abstract, body, appendix)
    from pypdf import PdfReader
    reader = PdfReader(str(STEM.with_suffix('.pdf')))
    pages = [(p.extract_text() or '') for p in reader.pages]
    starts = [i for i, p in enumerate(pages)
              if re.sub(r'\s+', '', p).startswith('附录B完整可复现程序') and i > 1]
    if not starts:
        raise AssertionError('Cannot locate the standalone source appendix page')
    start = starts[0]
    report = {'pdf_pages': len(pages), 'source_appendix_start_pdf_page': start + 1,
              'main_plus_reference_pages': start - 2,
              'docx_native_math_elements': None}
    if report['main_plus_reference_pages'] > 30:
        raise AssertionError('Main manuscript exceeds the 30-page limit')
    import zipfile
    with zipfile.ZipFile(dest) as z:
        xml = z.read('word/document.xml').decode()
        report['docx_native_math_elements'] = xml.count('<m:oMath>')
    (PAPER / '排版检查.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
````

=== B.19 code/research\_v2/audit\_common.py
<b.19-coderesearch_v2audit_common.py>
```
#!/usr/bin/python3
"""Independent audit primitives. Never writes outside the v2 audit directory."""
import os
import sys
sys.dont_write_bytecode = True
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_k] = '1'
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[3]
TRACK = ROOT / '赛道A-啤酒'
CODE = TRACK / 'code/research_v2'
OUT = TRACK / 'output/research_v2'
AUDIT = OUT / 'audit'
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
EXPECTED_PROTOCOL = '640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
PROTOCOL = json.loads((CODE / 'protocol.json').read_text(encoding='utf-8'))
SEED = 20261023


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return clean(x.tolist())
    if isinstance(x, np.generic):
        return clean(x.item())
    if isinstance(x, float) and not np.isfinite(x):
        return None
    if isinstance(x, Path):
        return str(x)
    return x


def dump(name, value):
    path = (AUDIT / name).resolve()
    if AUDIT.resolve() not in path.parents:
        raise RuntimeError('Audit write escaped its permitted directory')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clean(value), ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


class Checks:
    def __init__(self, section):
        self.section = section
        self.rows = []
        self.numbers = {}

    def check(self, name, condition, details=None):
        passed = bool(condition)
        self.rows.append(dict(check=name, status='passed' if passed else 'failed', details=clean(details)))
        if not passed:
            print('FAIL', self.section, name, clean(details), flush=True)
        return passed

    def equal(self, name, actual, expected, rtol=1e-9, atol=1e-11):
        a, b = np.asarray(actual), np.asarray(expected)
        ok = a.shape == b.shape
        err = None
        if ok and a.dtype.kind in 'biufc' and b.dtype.kind in 'biufc':
            ok = bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=True))
            finite = np.isfinite(a) & np.isfinite(b)
            err = float(np.max(np.abs(a[finite].astype(float) - b[finite].astype(float)))) if finite.any() else 0.
        elif ok:
            ok = bool(np.array_equal(a, b))
        return self.check(name, ok, dict(actual_shape=a.shape, expected_shape=b.shape, max_abs_error=err, rtol=rtol, atol=atol))

    def table(self, name, actual, expected, keys, columns):
        a, b = actual.set_index(keys), expected.set_index(keys)
        unique = a.index.is_unique and b.index.is_unique
        self.check(name + '_keys', unique and set(a.index) == set(b.index), dict(actual=len(a), expected=len(b)))
        if unique and set(a.index) == set(b.index):
            a = a.reindex(b.index)
            for col in columns:
                self.equal(name + '/' + col, a[col].to_numpy(), b[col].to_numpy())

    def result(self):
        return dict(section=self.section, status='passed' if all(r['status'] == 'passed' for r in self.rows) else 'failed',
                    checks=self.rows, check_count=len(self.rows), independent_numbers=self.numbers)


def inputs():
    x = pd.read_csv(DATA / '1.csv')
    y = pd.read_csv(DATA / '4.csv').set_index('beer').loc[x.beer].reset_index()
    return x, y, list(x.columns[3:]), list(y.columns[3:])


def nrmse(y, p, sd):
    return float(np.mean(np.sqrt(np.mean((y - p) ** 2, axis=0)) / sd))


def metrics(y, p, sd):
    from scipy.stats import spearmanr
    error = y - p
    total = np.sum((y - y.mean(0)) ** 2, axis=0)
    squared = np.sum(error ** 2, axis=0)
    r2 = np.where(total > 0, 1 - squared / np.maximum(total, 1e-300), np.where(squared == 0, 1., 0.))
    corr = [spearmanr(y[:, j], p[:, j]).statistic if np.std(p[:, j]) > 1e-12 and np.std(y[:, j]) > 1e-12 else 0. for j in range(y.shape[1])]
    return dict(rmse=float(np.sqrt(np.mean(error ** 2))), mae=float(np.mean(np.abs(error))),
                macro_r2=float(np.mean(r2)), macro_spearman=float(np.mean(corr)), macro_nrmse=nrmse(y, p, sd))


def distance(a, b):
    return cdist(a, b) / np.sqrt(a.shape[1])


def energy(a, b):
    return float(2 * distance(a, b).mean() - distance(a, a).mean() - distance(b, b).mean())


def verify_manifest(c, section):
    path = OUT / section / 'run_manifest.json'
    manifest = json.loads(path.read_text(encoding='utf-8'))
    c.check('manifest_protocol_hash', manifest.get('protocol_sha256') == EXPECTED_PROTOCOL)
    for group in ('input_sha256', 'source_sha256', 'code_sha256', 'additional_source_sha256'):
        value = manifest.get(group, {})
        if isinstance(value, str):
            value = {manifest['source_path']: value}
        bad = []
        for relative, expected in value.items():
            p = ROOT / relative if '/' in relative else CODE / relative
            if not p.is_file() or sha(p) != expected:
                bad.append(str(relative))
        c.check('manifest_' + group, not bad, bad)
    for group in ('artifact_sha256', 'scientific_artifact_sha256'):
        bad = []
        for relative, expected in manifest.get(group, {}).items():
            p = OUT / section / relative
            if not p.is_file() or sha(p) != expected:
                bad.append(str(relative))
        c.check('manifest_' + group, not bad, bad)
    return manifest
```

=== B.20 code/research\_v2/audit\_evidence.py
<b.20-coderesearch_v2audit_evidence.py>
```
#!/usr/bin/python3
"""Independent frozen-input and source-evidence recomputation, no author validators."""
import json
import re
import numpy as np
import pandas as pd
from openpyxl import load_workbook
from lxml import html
from audit_common import ROOT, TRACK, CODE, DATA, OUT, EXPECTED_PROTOCOL, sha, inputs


def integrity(c):
    manifest = json.loads((OUT / 'baseline_manifest.json').read_text(encoding='utf-8'))
    c.check('protocol_hash_matches_external_freeze', sha(CODE / 'protocol.json') == EXPECTED_PROTOCOL == manifest['protocol_sha256'])
    records = []
    for relative, expected in manifest['files'].items():
        path = ROOT / relative
        records.append(dict(path=relative, exists=path.is_file(), matches=path.is_file() and sha(path) == expected))
    c.check('baseline_exact_198_plus_8_count', len(records) == 206 and manifest['legacy_file_count'] == 198 and len(manifest['official_inputs']) == 8)
    c.check('baseline_all_206_sha256', all(r['matches'] for r in records), [r for r in records if not r['matches']])
    c.check('official_input_set', set(manifest['official_inputs']) == {'题目/初赛赛题/赛道A/附件/' + n for n in ['1.csv','2.csv','3.xlsx','4.csv','5.csv','6.csv','7.csv','8.xlsx']})
    for name, expected in manifest['stage_one_gate_hashes'].items():
        c.check('frozen_evidence_gate/' + name, sha(OUT / 'evidence' / name) == expected)
    c.numbers.update(baseline_files=len(records), protocol_sha256=EXPECTED_PROTOCOL, baseline_manifest_sha256=sha(OUT / 'baseline_manifest.json'))


def evidence(c):
    x, y, features, targets = inputs()
    base = OUT / 'evidence'
    forum = pd.read_csv(DATA / '7.csv').set_index('beer').loc[x.beer].reset_index()
    c.check('sample_schema', len(x) == len(y) == len(forum) == 250 and len(features) == 231 and len(targets) == 50)
    c.check('unique_beer_style_alignment', x.beer.is_unique and y.beer.is_unique and forum.beer.is_unique and x.tasting_category_fine.equals(y.tasting_category_fine) and x.tasting_category_fine.equals(forum.tasting_category_fine))
    dictionary = pd.read_csv(base / 'chemical_dictionary_231.csv')
    c.equal('dictionary_exact_feature_order', dictionary.field.to_numpy(), np.asarray(features))
    c.equal('dictionary_missing_counts', dictionary.missing_count, x[features].isna().sum().to_numpy())
    public = base / 'public/Supplemental Files and Figure source files.xlsx'
    public_errors = {}
    for label, frame in [(1,x),(4,y),(7,forum)]:
        original = pd.read_excel(public, sheet_name='Supplementary File S%d' % label).set_index('beer').loc[frame.beer]
        cols = list(frame.columns[3:])
        c.equal('public_same_feature_values_%d' % label, frame[cols].to_numpy(), original[cols].to_numpy(), atol=5e-8)
        c.equal('public_same_missing_mask_%d' % label, frame[cols].isna(), original[cols].isna())
        c.equal('public_same_style_%d' % label, frame.tasting_category_fine.to_numpy(), original.tasting_category_fine.to_numpy())
        public_errors[str(label)] = float(np.nanmax(np.abs(frame[cols].to_numpy() - original[cols].to_numpy())))
    download = json.loads((base / 'public/download_manifest.json').read_text())
    bad = []
    import hashlib
    for row in download:
        path = TRACK / row['local_file']
        content = path.read_bytes()
        if sha(path) != row['sha256'] or len(content) != row['bytes'] or hashlib.md5(content).hexdigest() != row['md5']:
            bad.append(row['local_file'])
        if row.get('zenodo_md5_expected') and row['zenodo_md5_expected'].replace('md5:','') != hashlib.md5(content).hexdigest():
            bad.append(row['local_file'] + '/publisher_md5')
    c.check('public_download_byte_hash_checks', not bad, bad)
    extra = json.loads((base / 'additional_search/download_manifest.json').read_text())
    source_receipts = []
    for row in extra:
        path = ROOT / row['file'] if row.get('file') else None
        exists = path is not None and path.is_file()
        required = exists or row.get('success', False)
        ok = exists
        if exists:
            content = path.read_bytes()
            actual_sha = hashlib.sha256(content).hexdigest()
            actual_md5 = hashlib.md5(content).hexdigest()
            ok = actual_sha == row.get('sha256') and actual_md5 == row.get('md5') and len(content) == row.get('bytes')
            if row.get('expected_md5'):
                ok = ok and actual_md5 == row['expected_md5'].replace('md5:', '')
        if required:
            c.check('additional_source_byte_hash/' + str(row.get('file')), ok, dict(exists=exists, url=row['url']))
        source_receipts.append(dict(url=row['url'], file=row.get('file'), exists=exists, checked=required, matches=bool(ok)))
    c.numbers['additional_source_files_byte_checked'] = sum(r['checked'] for r in source_receipts)
    c.numbers['public_source_files_byte_checked'] = len(download)
    calibrated = pd.read_excel(DATA / '8.xlsx', sheet_name='Calibrated chemical dataset').set_index('beer').loc[x.beer]
    metadata = pd.read_excel(DATA / '8.xlsx', sheet_name='Sensory thresholds').set_index('field_name_R')
    log_errors = []
    for feature in features[:37]:
        a, b = x[feature].to_numpy(), calibrated[feature].to_numpy()
        valid = np.isfinite(a) & np.isfinite(b) & (b > 0)
        log_errors.append(np.max(np.abs(a[valid] - np.log10(b[valid]))))
    c.check('all37_log10_positive_pair_gate', max(log_errors) < 5e-8, dict(max_abs_error=max(log_errors)))
    ratios = pd.read_csv(base / 'q1_log_ratio_gate.csv')
    expected_pairs = [('ethyl_hexanoate','ethyl_octanoate'),('ethyl_acetate','isopentyl_acetate'),('isoamyl_alcohol','isobutanol')]
    c.check('ratio_membership_units_and_scale', list(zip(ratios.left,ratios.right)) == expected_pairs and all(a in features[:37] and b in features[:37] and metadata.loc[a,'unit'] == metadata.loc[b,'unit'] == 'mg/L' for a,b in expected_pairs))
    defect = pd.read_csv(base / 'protected_defect_units_thresholds.csv').set_index('field')
    for f in defect.index:
        c.equal('thresholds/' + f, defect.loc[f,['threshold_mean','threshold_median']].to_numpy(float), metadata.loc[f,['threshold_mean','threshold_median']].to_numpy(float))
        c.check('unit/' + f, defect.loc[f,'unit'] == metadata.loc[f,'unit'])
    c.check('unknown_MeSH_nonenal_thresholds', defect.loc[['MeSH','X.E..2.nonenal'],['threshold_mean','threshold_median']].isna().all().all())
    aggregate = pd.read_csv(base / 'aggregate_formula_gate.csv')
    c.check('unknown_composition_formula_not_invented', set(aggregate.field) == {'kcalperc','esters_sum','aroma_hops_sum','acids_sum','sulfur_sum'} and not aggregate.formula_verified.any() and aggregate[['components','weights','composition_unit']].isna().all().all())
    w, cached = load_workbook(DATA / '3.xlsx', data_only=False), load_workbook(DATA / '3.xlsx', data_only=True)
    marks = []
    for sheet in w:
        if sheet.title == 'summary':
            continue
        occupied = set()
        for row in sheet:
            for cell in row:
                if cell.data_type == 'f':
                    for coordinate in re.findall(r'ISBLANK\(([A-Z]+\d+)\)', cell.value):
                        if sheet[coordinate].value is not None:
                            occupied.add(coordinate)
        marks.append(len(occupied))
    scores = [cell.value for row in cached['summary'].iter_rows(min_row=2) for cell in row[1:51]]
    c.check('12_cards_blank_and_600_zero_caches_not_truth', len(marks) == 12 and sum(marks) == 0 and len(scores) == 600 and all(v == 0 for v in scores))
    tree = html.fromstring((base / 'public/article_PMC10966102.html').read_bytes())
    text = ' '.join(tree.text_content().split())
    c.check('original_paper_per_taster_seven_point_evidence', all(s in text for s in ['7-point scale', 'Not all panelists were present at every tasting', 'Scores were scaled by standard deviation and mean-centered per taster']))
    gate = json.loads((base / 'score_identification_gate.json').read_text())
    c.check('score_and_external_validation_gate_remains_closed', gate['original_0_6_identified'] is False and gate['original_score_output'] is None and gate['external_validation_new_sample_claim_permitted'] is False and gate['aggregate_hard_equalities_permitted'] is False and gate['stale_hops_chemical_nonincrease_verifiable'] is False)
    c.numbers.update(public_max_abs_difference=public_errors, maximum_log10_error=max(log_errors), chemical_missing_cells=int(x[features].isna().sum().sum()), panel_beer_id_unique=int(y.beer_id.nunique()))
```

=== B.21 code/research\_v2/audit\_q1.py
<b.21-coderesearch_v2audit_q1.py>
```
#!/usr/bin/python3
"""Independent Q1 arithmetic, trained-state replay and isolation audit.
Does not call q1_research, make_model, selection_score or author validate.
"""
import math
import json
import numpy as np
import pandas as pd
import joblib
from scipy.spatial.distance import cdist
from sklearn.model_selection import KFold, GroupKFold
from audit_common import OUT, CODE, SEED, PROTOCOL, EXPECTED_PROTOCOL, inputs, metrics, nrmse, verify_manifest


def trained_state(c, b, x, y, tr, beer, label):
    model = b['model']
    c.equal(label + '/training_beer', b['training_beer'], beer[tr])
    c.check(label + '/protocol_and_features', b['protocol_sha256'] == EXPECTED_PROTOCOL and not set(b['features']) & {'beer','beer_id','tasting_category_fine'})
    names = list(model.named_steps['columns'].names)
    expected_names = [f for f in x.columns if b['candidate'] != 'NoAggregateET' or f not in PROTOCOL['q1']['drop_aggregates']]
    c.equal(label + '/predictor_set', names, expected_names)
    raw = x.loc[:, names].to_numpy(float)[tr]
    median = np.nanmedian(raw, axis=0)
    imputer = model.named_steps['imputer']
    c.equal(label + '/train_only_median', imputer.statistics_, median)
    indicator = np.flatnonzero(np.isnan(raw).any(axis=0))
    c.equal(label + '/train_only_indicator_columns', imputer.indicator_.features_, indicator)
    filled = np.where(np.isnan(raw), median, raw)
    transformed = np.column_stack([filled, np.isnan(raw)[:,indicator]])
    if b['candidate'] == 'ChemET':
        transformed = np.column_stack([transformed] + [filled[:,names.index(a)]-filled[:,names.index(d)] for a,d in PROTOCOL['q1']['chemistry_pairs']])
    c.equal(label + '/train_only_X_center', model.named_steps['scaler'].mean_, transformed.mean(0))
    c.equal(label + '/train_only_X_variance', model.named_steps['scaler'].var_, transformed.var(0))
    target_scaler = model.named_steps['reg'].transformer_
    c.equal(label + '/train_only_Y_center', target_scaler.mean_, y[tr].mean(0))
    c.equal(label + '/train_only_Y_variance', target_scaler.var_, y[tr].var(0))
    reg = model.named_steps['reg'].regressor_
    forests = reg.estimators_ if b['candidate'] in ['GroupedET','IndividualET'] else [reg]
    if b['candidate'] != 'Mean':
        c.check(label + '/frozen_forest_settings', all(f.n_estimators == 120 and f.min_samples_leaf == b['leaf'] and f.max_features == .7 and f.random_state == SEED and f.n_jobs == 1 for f in forests))


def ood(xtrain, xtest):
    a, test = xtrain.to_numpy(float), xtest.to_numpy(float)
    median = np.nanmedian(a, axis=0)
    q = np.nanquantile(a, [.25,.75], axis=0)
    scale = (q[1]-q[0])/1.349
    sd = np.nanstd(a, axis=0)
    bad = ~np.isfinite(scale) | (scale <= 1e-12)
    scale = np.where(bad, np.where(np.isfinite(sd) & (sd > 1e-12),sd,1.),scale)
    z = np.abs((np.where(np.isnan(test),median,test)-median)/scale)
    indicator = np.flatnonzero(np.isnan(a).any(axis=0))
    trainfilled = np.column_stack([np.where(np.isnan(a),median,a),np.isnan(a)[:,indicator]])
    testfilled = np.column_stack([np.where(np.isnan(test),median,test),np.isnan(test)[:,indicator]])
    center, std = trainfilled.mean(0), trainfilled.std(0)
    std = np.where(std > 0,std,1.)
    zz, tt = (trainfilled-center)/std,(testfilled-center)/std
    dd = cdist(zz,zz);np.fill_diagonal(dd,np.inf)
    threshold = np.quantile(dd.min(1),.95)
    nn = cdist(tt,zz).min(1)
    return dict(robust_max_abs_z=z.max(1),robust_z_exceed_count=(z>5).sum(1),nn_distance=nn,
                nn_threshold=np.repeat(threshold,len(test)),robust_flag=z.max(1)>5,nn_flag=nn>threshold,
                ood_flag=(z.max(1)>5)|(nn>threshold),missing_count=np.isnan(test).sum(1)),median,scale


def run(c):
    verify_manifest(c,'q1')
    chem,panel,features,targets = inputs()
    x,y,beer = chem[features],panel[targets].to_numpy(float),chem.beer.to_numpy()
    base=OUT/'q1'; spec=PROTOCOL['q1']
    z=np.load(base/'predictions.npz',allow_pickle=False)
    fold=pd.read_csv(OUT.parent/'q1/cv_folds.csv').set_index('beer').loc[beer].outer_fold.to_numpy(int)
    c.equal('legacy_exact_outer_membership',z['fold_id'],fold)
    c.equal('artifact_true_Y_and_order',z['y'],y)
    c.equal('artifact_beer_order',z['beer'],beer)
    c.equal('artifact_target_order',z['targets'],targets)
    names=z['model_names'].tolist(); pp=dict(zip(names,z['predictions']))
    expected_names=[r['id'] for r in spec['candidates']]+['NestedSelector','LegacyExtraTrees','LegacyNestedSelector']
    c.equal('all_frozen_candidates_and_controls_present',names,expected_names)
    expected_roles=[]
    def roles(context,f,role,ix,inner=0):
        for position,k in enumerate(ix):
            expected_roles.append(dict(context=context,outer_fold=f,inner_fold=inner,role=role,position=position,row_index=int(k),beer=int(beer[k])))
    contexts=[]
    models={}; folds=[]; target_folds=[]; group_folds=[]
    groups={}
    for name,fields in spec['report_groups'].items():
        if isinstance(fields,str): fields=[t for t in targets if t.startswith('A_' if name=='Aroma' else 'F_')]
        groups[name]=[targets.index(t) for t in fields]
    c.check('report_groups_partition50',sorted(j for ix in groups.values() for j in ix)==list(range(50)))
    cal_expected=[];quant_expected=[];ood_expected=[];scales=[]
    coverage=(y>=z['interval_lower'])&(y<=z['interval_upper']);width=z['interval_upper']-z['interval_lower']
    for f in range(1,6):
        tr,te=np.flatnonzero(fold!=f),np.flatnonzero(fold==f)
        sd=y[tr].std(0);scales.append(sd)
        roles('main',f,'outer_train',tr);roles('main',f,'outer_test',te)
        contexts.append(('main',f,tr,SEED+f))
        b=joblib.load(base/('outer_model_%d.joblib'%f));models[f]=b['model']
        trained_state(c,b,x,y,tr,beer,'outer%d'%f)
        c.equal('outer%d/saved_model_OOF_replay'%f,b['model'].predict(x.iloc[te]),pp['NestedSelector'][te])
        c.equal('outer%d/winner_candidate_predictions'%f,pp[b['candidate']][te],pp['NestedSelector'][te])
        c.equal('outer%d/training_mean_baseline'%f,pp['Mean'][te],np.tile(y[tr].mean(0),(len(te),1)))
        order=np.random.RandomState(SEED+1000+f).permutation(tr);proper,cal=order[:160],order[160:]
        roles('calibration',f,'proper_train',proper);roles('calibration',f,'calibration',cal);roles('calibration',f,'outer_test',te)
        contexts.append(('calibration',f,proper,SEED+f))
        bcal=joblib.load(base/('calibrator_%d.joblib'%f))
        trained_state(c,bcal,x,y,proper,beer,'calibrator%d'%f)
        c.equal('calibrator%d/calibration_beer'%f,bcal['calibration_beer'],beer[cal])
        c.check('calibrator%d/three_roles_disjoint'%f,set(beer[proper]).isdisjoint(beer[cal]) and set(beer[te]).isdisjoint(beer[tr]) and len(proper)==160 and len(cal)==40)
        cp=bcal['model'].predict(x.iloc[cal]);residual=np.abs(y[cal]-cp)
        k=int(math.ceil((len(cal)+1)*.9));q=np.sort(residual,axis=0)[k-1]
        c.equal('calibrator%d/calibration_predictions'%f,bcal['calibration_predictions'],cp)
        c.equal('calibrator%d/calibration_residuals'%f,bcal['calibration_abs_residual'],residual)
        c.equal('calibrator%d/finite_sample_order37'%f,bcal['q'],q)
        center=bcal['model'].predict(x.iloc[te])
        for name,expected in [('interval_center',center),('interval_lower',center-q),('interval_upper',center+q)]:
            c.equal('calibrator%d/'%f+name,z[name][te],expected)
        for pos,i in enumerate(cal):
            for j,t in enumerate(targets):cal_expected.append(dict(outer_fold=f,beer=int(beer[i]),target=t,prediction=cp[pos,j],observed=y[i,j],abs_residual=residual[pos,j],cal_position=pos))
        for j,t in enumerate(targets):quant_expected.append(dict(outer_fold=f,target=t,n_cal=40,order_k=k,q=q[j],alpha=.1))
        diagnosis,median,rscale=ood(x.iloc[tr],x.iloc[te])
        for pos,i in enumerate(te):ood_expected.append(dict(beer=int(beer[i]),outer_fold=f,**{key:v[pos] for key,v in diagnosis.items()}))
        c.equal('outer%d/OOD_train_median'%f,b['ood'].median,median)
        c.equal('outer%d/OOD_train_robust_scale'%f,b['ood'].robust_scale,rscale)
    c.equal('all_outer_training_Y_SD',z['train_sd'],np.asarray(scales))
    contexts.append(('deployment',0,np.arange(250),SEED+100));roles('deployment',0,'full_train',np.arange(250))
    for context,f,ix,seed in contexts:
        for inner,(tr,va) in enumerate(KFold(3,shuffle=True,random_state=seed).split(ix),1):
            roles(context,f,'inner_train',ix[tr],inner);roles(context,f,'inner_validation',ix[va],inner)
    for f,(tr,te) in enumerate(GroupKFold(5).split(x,y,chem.tasting_category_fine),1):
        roles('style_extrapolation',f,'train',tr);roles('style_extrapolation',f,'test',te)
        c.check('style%d/no_style_overlap'%f,set(chem.tasting_category_fine.iloc[tr]).isdisjoint(chem.tasting_category_fine.iloc[te]))
    c.table('all_outer_inner_proper_cal_deployment_style_roles',pd.read_csv(base/'role_membership.csv'),pd.DataFrame(expected_roles),['context','outer_fold','inner_fold','role','position'],['row_index','beer'])
    tuning=pd.read_csv(base/'tuning.csv');selected=pd.read_csv(base/'selection.csv');selection_expected=[]
    for context,f,ix,seed in contexts:
        records=[]
        for candidate in spec['candidates']:
            leafrows=[]
            for leaf in candidate.get('leaf_grid',[0]):
                subset=tuning[(tuning.context==context)&(tuning.outer_fold==f)&(tuning.candidate==candidate['id'])&(tuning.leaf==leaf)]
                c.check('inner_complete/%s/%s/%s/%s'%(context,f,candidate['id'],leaf),len(subset)==3 and set(subset.inner_fold)=={1,2,3} and (subset.inner_seed==seed).all() and np.isfinite(subset.score).all())
                leafrows.append(dict(candidate=candidate['id'],leaf=leaf,score=float(subset.score.mean())))
            best=max(r['score'] for r in leafrows)
            records.append(min([r for r in leafrows if best-r['score']<=1e-12],key=lambda r:(r['leaf']!=8,-r['leaf'])))
        best=max(r['score'] for r in records)
        winner=min([r for r in records if best-r['score']<=1e-12],key=lambda r:spec['tie_order'].index(r['candidate']))
        for r in records:selection_expected.append(dict(context=context,outer_fold=f,selected=r['candidate']==winner['candidate'],**r))
    c.check('inner_tuning_exact_row_count',len(tuning)==sum(len(row.get('leaf_grid',[0])) for row in spec['candidates'])*3*len(contexts))
    c.table('inner_selection_recomputed',selected,pd.DataFrame(selection_expected),['context','outer_fold','candidate'],['leaf','score','selected'])
    for name,p in pp.items():
        c.equal('OOF_CSV/'+name,pd.read_csv(base/('oof_%s.csv'%name)).set_index('beer').loc[beer,targets],p)
        if name.startswith('Legacy'):
            legacy=pd.read_csv(OUT.parent/('q1/oof_%s.csv'%name.replace('Legacy',''))).set_index('beer').loc[beer,targets]
            c.equal('legacy_unchanged_OOF/'+name,p,legacy)
        for f in range(1,6):
            te=fold==f;sd=scales[f-1]
            folds.append(dict(model=name,outer_fold=f,**metrics(y[te],p[te],sd)))
            for j,t in enumerate(targets):target_folds.append(dict(model=name,outer_fold=f,target=t,train_sd=sd[j],rmse=float(np.sqrt(np.mean((y[te,j]-p[te,j])**2))),nrmse=float(np.sqrt(np.mean((y[te,j]-p[te,j])**2))/sd[j])))
            for group,js in groups.items():group_folds.append(dict(model=name,outer_fold=f,group=group,**metrics(y[te][:,js],p[te][:,js],sd[js])))
    folds=pd.DataFrame(folds);summary=[]
    for name,p in pp.items():
        m=metrics(y,p,y.std(0));m['legacy_pooled_macro_nrmse']=m.pop('macro_nrmse')
        summary.append(dict(model=name,primary_fold_macro_nrmse=float(folds[folds.model==name].macro_nrmse.mean()),**m))
    c.table('all_pooled_primary_metrics',pd.read_csv(base/'metrics.csv'),pd.DataFrame(summary),['model'],list(summary[0].keys())[1:])
    c.table('all_fold_metrics',pd.read_csv(base/'fold_metrics.csv'),folds,['model','outer_fold'],['rmse','mae','macro_r2','macro_spearman','macro_nrmse'])
    c.table('all_target_fold_metrics',pd.read_csv(base/'per_target_fold_metrics.csv'),pd.DataFrame(target_folds),['model','outer_fold','target'],['train_sd','rmse','nrmse'])
    c.table('all_group_fold_metrics',pd.read_csv(base/'group_fold_metrics.csv'),pd.DataFrame(group_folds),['model','outer_fold','group'],['macro_nrmse','rmse','mae','macro_r2'])
    c.table('all_calibration_residuals',pd.read_csv(base/'calibration_residuals.csv'),pd.DataFrame(cal_expected),['outer_fold','beer','target'],['prediction','observed','abs_residual','cal_position'])
    c.table('all_calibration_order_statistics',pd.read_csv(base/'calibration_quantiles.csv'),pd.DataFrame(quant_expected),['outer_fold','target'],['q','order_k','n_cal','alpha'])
    c.table('marginal_coverage_width',pd.read_csv(base/'interval_per_target.csv'),pd.DataFrame(dict(target=targets,coverage=coverage.mean(0),mean_width=width.mean(0))),['target'],['coverage','mean_width'])
    c.table('OOF_OOD_diagnostics',pd.read_csv(base/'ood_diagnostics.csv'),pd.DataFrame(ood_expected),['beer','outer_fold'],list(ood_expected[0].keys())[2:])
    missing=np.load(base/'missingness.npz',allow_pickle=False);mask_ok=pred_ok=True;missing_expected=[];spec_expected=[]
    for f in range(1,6):
        tr,te=np.flatnonzero(fold!=f),np.flatnonzero(fold==f)
        threshold=float(x.iloc[tr]['ethanol..v.v.'].median());fraction=float((x.iloc[tr]['ethanol..v.v.']>threshold).mean())
        for mi,mech in enumerate(['MCAR','MAR']):
            for ri,rate in enumerate([.05,.1,.2]):
                for seed in [20261024,20261025,20261026]:
                    derived=seed+100*f+10000*(mi*3+ri);a=x.iloc[te].to_numpy(float).copy();observed=np.isfinite(a)
                    low=rate if mi==0 else rate/(1+2*fraction);high=low if mi==0 else 3*low
                    prob=np.full((50,1),rate) if mi==0 else np.where(x.iloc[te]['ethanol..v.v.'].to_numpy()>threshold,high,low)[:,None]
                    mask=(np.random.RandomState(derived).uniform(size=a.shape)<prob)&observed
                    if mi==1:mask[:,features.index('ethanol..v.v.')]=False
                    k=len(spec_expected);spec_expected.append((f,mi,ri,seed,derived));mask_ok &= np.array_equal(mask,missing['masks'][k]);a[mask]=np.nan
                    pred=models[f].predict(pd.DataFrame(a,columns=features,index=x.index[te]));pred_ok &= np.allclose(pred,missing['predictions'][k],rtol=1e-9,atol=1e-11)
                    missing_expected.append(dict(outer_fold=f,mechanism=mech,rate=rate,base_seed=seed,derived_seed=derived,masked_cells=int(mask.sum()),**metrics(y[te],pred,scales[f-1])))
    c.equal('all90_missingness_specs',missing['specs'],np.asarray(spec_expected))
    c.check('all90_exact_test_only_masks_MCAR_MAR',mask_ok)
    c.check('all90_masked_predictions_model_replay',pred_ok)
    c.table('all90_missingness_metrics',pd.read_csv(base/'missingness_fold.csv'),pd.DataFrame(missing_expected),['outer_fold','mechanism','rate','base_seed'],['derived_seed','masked_cells','macro_nrmse','rmse','mae'])
    full=joblib.load(base/'point_model.joblib');trained_state(c,full,x,y,np.arange(250),beer,'deployment')
    c.equal('deployment_saved_prediction_replay',pd.read_csv(base/'predictions_fitted_processed.csv')[targets],full['model'].predict(x))
    c.check('raw0_6_all_NA_not_fabricated',pd.read_csv(base/'original_raw_0_6_UNIDENTIFIABLE.csv')[targets].isna().all().all())
    from q1_interface_v2 import predict_profiles,predict_intervals
    test=x.iloc[:3].copy();test.index=['audit_a','audit_b','audit_c'];api=predict_intervals(test)
    expected=joblib.load(base/'calibrator_1.joblib')
    c.equal('API_interval_own_proper_center',api['center'],expected['model'].predict(test))
    c.equal('API_interval_own_q',api['upper']-api['center'],np.tile(expected['q'],(3,1)))
    c.check('API_index_and_default_calibrator1',api['center'].index.equals(test.index) and api['metadata']['calibrator_id']==1)
    for name,frame in [('missing_column',test.drop(columns=[features[0]])),('infinite',test.assign(**{features[0]:np.inf}))]:
        rejected=False
        try:predict_profiles(frame)
        except (ValueError,TypeError):rejected=True
        c.check('API_rejects_'+name,rejected)
    c.numbers.update(primary_selector_nrmse=float(pd.DataFrame(summary).set_index('model').loc['NestedSelector','primary_fold_macro_nrmse']),marginal_coverage=float(coverage.mean()),mean_interval_width=float(width.mean()),n_ood=int(pd.DataFrame(ood_expected).ood_flag.sum()),calibration_order_k=37,independent_scope='All saved predictions, training-state statistics, roles, tuning arithmetic, 90 masks and APIs; not a second full 330-fit model-selection experiment.')
```

=== B.22 code/research\_v2/audit\_q2.py
<b.22-coderesearch_v2audit_q2.py>
```
#!/usr/bin/python3
"""Independent full 400-bootstrap and five-fold/permutation Q2 recomputation."""
import json
import numpy as np
import pandas as pd
from scipy import stats,linalg
from scipy.cluster.hierarchy import linkage,fcluster
from scipy.spatial.distance import squareform
from sklearn.ensemble import ExtraTreesRegressor
from audit_common import OUT,SEED,inputs,verify_manifest,metrics

METHODS=['style_rank_correlation','style_rank_ridge','consensus']
SCHEMES=['style_stratified','ordinary_pairs']
THRESHOLDS=[.6,.7,.8]


def fit_independent(X,Y,style):
    def ranks(a):
        filled=np.where(np.isnan(a),np.nanmedian(a,axis=0),a)
        r=stats.rankdata(filled,axis=0,method='average');r=r-r.mean(0)
        scale=np.sqrt((r*r).mean(0))
        return r/np.where(scale>1e-12,scale,1.)
    x,y=ranks(X),ranks(Y)
    style_levels,ix=np.unique(style,return_inverse=True)
    S=np.eye(len(style_levels))[ix]
    mx=np.einsum('ni,nj->ij',S,x,optimize=False)/S.sum(0)[:,None]
    my=np.einsum('ni,nj->ij',S,y,optimize=False)/S.sum(0)[:,None]
    xr=x-mx[ix];yr=y-my[ix]
    cross=linalg.blas.dgemm(1.,xr.T,yr)
    den=np.sqrt((xr*xr).sum(0))[:,None]*np.sqrt((yr*yr).sum(0))[None,:]
    rho=np.divide(cross,den,out=np.zeros_like(cross),where=den>1e-12)
    beta=linalg.solve(linalg.blas.dgemm(1.,xr.T,xr)+25*np.eye(X.shape[1]),cross,assume_a='pos')
    marginal=linalg.blas.dgemm(1.,x.T,y)/len(x)
    C=np.clip(linalg.blas.dgemm(1.,x.T,x)/len(x),-1,1);np.fill_diagonal(C,1.)
    def order(score):
        return np.stack([np.lexsort((np.arange(len(score)),-score[:,j])) for j in range(score.shape[1])],axis=1)
    o1,o2=order(abs(rho)),order(abs(beta));r1=np.empty_like(o1);r2=np.empty_like(o2)
    for j in range(Y.shape[1]):r1[o1[:,j],j]=np.arange(1,len(X[0])+1);r2[o2[:,j],j]=np.arange(1,len(X[0])+1)
    meanrank=(r1+r2)/2.;o3=order(-meanrank)
    return dict(rho=rho,beta=beta,marginal=marginal,C=C,meanrank=meanrank,tops=np.array([o1[:3],o2[:3],o3[:3]]))


def cluster(C,h):
    d=np.clip(1-abs(C),0,1);np.fill_diagonal(d,0)
    labels=fcluster(linkage(squareform(d,checks=False),method='complete'),t=1-h,criterion='distance')
    groups=sorted([np.flatnonzero(labels==k) for k in np.unique(labels)],key=lambda g:int(g[0]))
    canonical=np.zeros(len(C),dtype=int)
    for k,g in enumerate(groups):canonical[g]=k
    return canonical,groups


def gid(h,k):return 'G%02d_%03d'%(round(100*h),k+1)


def run(c):
    verify_manifest(c,'q2');raw,panel,features,targets=inputs();base=OUT/'q2'
    mapping=pd.read_csv(OUT.parent/'q2/feature_mapping.csv').fillna('')
    names=mapping.loc[mapping.feature_type=='individual_compound','feature'].tolist()
    X,Y=raw[names].to_numpy(float),panel[targets].to_numpy(float);style=raw.tasting_category_fine.to_numpy(str)
    c.check('217_compounds_not_metadata_or_aggregate',len(names)==217 and not set(names)&{'beer','beer_id','tasting_category_fine','kcalperc','esters_sum','aroma_hops_sum','acids_sum','sulfur_sum'})
    model=fit_independent(X,Y,style);refs={h:cluster(model['C'],h) for h in THRESHOLDS}
    evidence=pd.read_csv(base/'all_compound_target_evidence.csv');top=pd.read_csv(base/'top3_all_50_dimensions.csv')
    expected=[];expected_top=[]
    for j,t in enumerate(targets):
        for k,f in enumerate(names):expected.append(dict(target=t,feature=f,style_adjusted_rank_correlation=model['rho'][k,j],style_adjusted_rank_ridge_beta=model['beta'][k,j],imputed_marginal_rank_correlation=model['marginal'][k,j],mean_rank=model['meanrank'][k,j]))
        for rank,k in enumerate(model['tops'][2,:,j],1):expected_top.append(dict(target=t,rank=rank,feature=names[k]))
    c.table('all10850_signed_effects_and_consensus',evidence,pd.DataFrame(expected),['target','feature'],list(expected[0].keys())[2:])
    c.table('150_full_candidate_Top3',top,pd.DataFrame(expected_top),['target','rank'],['feature'])
    arr=np.load(base/'bootstrap_arrays.npz',allow_pickle=False);counts=np.zeros((2,3,217,50),int);positive=np.zeros((2,2,217,50),int)
    fixed={};matched={};matches=[];selection_rows=[];selection_ok=True;cluster_ok=True;draw_ok=True
    for si in range(2):
        for hi,h in enumerate(THRESHOLDS):fixed[si,hi]=np.zeros((3,len(refs[h][1]),50),int);matched[si,hi]=np.zeros_like(fixed[si,hi])
    for si,scheme in enumerate(SCHEMES):
        rng=np.random.default_rng(SEED+si);stylegroups=[np.flatnonzero(style==s) for s in np.unique(style)]
        for b in range(200):
            draw=np.concatenate([rng.choice(g,size=len(g),replace=True) for g in stylegroups]) if si==0 else rng.integers(0,len(X),size=len(X))
            draw_ok &= np.array_equal(draw,arr['row_indices'][si,b])
            m=fit_independent(X[draw],Y[draw],style[draw]);selection_ok &= np.array_equal(m['tops'],arr['selections'][si,b])
            positive[si,0] += m['rho']>0;positive[si,1] += m['beta']>0
            mask=np.zeros((3,217,50),bool)
            for method in range(3):
                for j,t in enumerate(targets):
                    kk=m['tops'][method,:,j];counts[si,method,kk,j]+=1;mask[method,kk,j]=True
                    for rank,k in enumerate(kk,1):selection_rows.append((scheme,b,METHODS[method],t,rank,names[k]))
            for hi,h in enumerate(THRESHOLDS):
                labs,rebuilt=cluster(m['C'],h);cluster_ok &= np.array_equal(labs,arr['rebuilt_group_labels'][si,b,hi])
                ref=refs[h][1]
                R=np.zeros((len(ref),217),int);B=np.zeros((len(rebuilt),217),int)
                for g,ii in enumerate(ref):R[g,ii]=1
                for g,ii in enumerate(rebuilt):B[g,ii]=1
                overlap=R@B.T;J=overlap/(R.sum(1)[:,None]+B.sum(1)[None,:]-overlap)
                best=J.argmax(1);reverse=J.argmax(0)
                for g,ii in enumerate(ref):
                    bg=int(best[g]);fixed[si,hi][:,g]+=mask[:,ii].any(1);matched[si,hi][:,g]+=mask[:,rebuilt[bg]].any(1)
                    matches.append((scheme,b,h,gid(h,g),bg,len(ii),len(rebuilt[bg]),int(overlap[g,bg]),J[g,bg],int(np.isclose(J[g],J[g,bg],atol=1e-12).sum()),int((overlap[g]>0).sum()),int((overlap[:,bg]>0).sum()),bool(reverse[bg]==g),bool(J[g,bg]==1.)))
        print('Independent Q2 200 fits:',scheme,flush=True)
    c.check('all400_seeded_draws_and_stratification',draw_ok)
    c.check('all400_resampled_refits_all_candidate_selections',selection_ok)
    c.check('all1200_rebuilt_complete_link_groupings',cluster_ok)
    c.equal('all217x50x3x2_selection_counts',arr['counts'],counts)
    c.equal('all217x50x2x2_signed_frequencies',arr['positive_sign_counts'],positive)
    logexpected=pd.DataFrame(selection_rows,columns=['scheme','bootstrap','method','target','rank','feature'])
    c.table('all180000_selection_log_rows',pd.read_csv(base/'bootstrap_top3_selections.csv.gz'),logexpected,['scheme','bootstrap','method','target','rank'],['feature'])
    matchcolumns=['scheme','bootstrap','abs_rho_threshold','reference_group','rebuilt_group_index_0_based','reference_size','rebuilt_size','intersection','jaccard','best_tie_count','reference_split_count','rebuilt_merge_count','mutual_best','exact_membership']
    c.table('all_bootstrap_group_match_logs',pd.read_csv(base/'bootstrap_group_matches.csv.gz'),pd.DataFrame(matches,columns=matchcolumns),matchcolumns[:4],matchcolumns[4:])
    index=evidence.set_index(['feature','target']).reindex(pd.MultiIndex.from_product([names,targets]))
    for si,scheme in enumerate(['stratified','ordinary']):
        for mi,method in enumerate(METHODS):c.equal('complete_exported_frequency/'+scheme+'/'+method,index[method+'_'+scheme+'_frequency'].to_numpy().reshape(217,50),counts[si,mi]/200.)
    groupev=pd.read_csv(base/'all_group_target_evidence.csv').set_index(['abs_rho_threshold','group','target'])
    for hi,h in enumerate(THRESHOLDS):
        ix=pd.MultiIndex.from_product([[h],[gid(h,k) for k in range(len(refs[h][1]))],targets]);g=groupev.reindex(ix)
        for si,scheme in enumerate(SCHEMES):
            for mi,method in enumerate(METHODS):
                prefix=scheme+'_'+method
                c.equal('group_frequency/%s/%s/fixed'%(h,prefix),g[prefix+'_fixed_any_frequency'].to_numpy().reshape(len(refs[h][1]),50),fixed[si,hi][mi]/200.)
                c.equal('group_frequency/%s/%s/matched'%(h,prefix),g[prefix+'_rebuilt_matched_any_frequency'].to_numpy().reshape(len(refs[h][1]),50),matched[si,hi][mi]/200.)
    fold=pd.read_csv(OUT.parent/'q1/cv_folds.csv').set_index('beer').loc[raw.beer].outer_fold.to_numpy(int)
    arrnl=np.load(base/'nonlinear_arrays.npz',allow_pickle=False);effects=np.zeros((5,217,50));geffects=np.zeros((5,len(refs[.7][1]),50));oof=np.zeros_like(Y)
    mappingrows=[];effective=[];losses=[];preprocessing=json.loads((base/'nonlinear_train_preprocessing.json').read_text())
    groups=refs[.7][1]
    for f in range(1,6):
        tr,te=np.flatnonzero(fold!=f),np.flatnonzero(fold==f)
        median=np.nanmedian(X[tr],axis=0);train=np.where(np.isnan(X[tr]),median,X[tr]);test=np.where(np.isnan(X[te]),median,X[te])
        mu,sd=Y[tr].mean(0),Y[tr].std(0);sd=np.where(sd>1e-12,sd,1.)
        reg=ExtraTreesRegressor(n_estimators=64,min_samples_leaf=3,max_features=.7,random_state=SEED,n_jobs=1).fit(train,(Y[tr]-mu)/sd)
        pred=reg.predict(test);truth=(Y[te]-mu)/sd;baseline=np.mean((pred-truth)**2,axis=0);oof[te]=pred*sd+mu
        c.equal('nonlinear%d/train_only_X_median'%f,preprocessing[f-1]['X_median'],median)
        c.equal('nonlinear%d/train_only_Y_sd'%f,preprocessing[f-1]['Y_sd'],sd)
        c.equal('nonlinear%d/train_only_Y_mean'%f,preprocessing[f-1]['Y_mean'],mu)
        c.equal('nonlinear%d/train_beer_roles'%f,preprocessing[f-1]['training_beers'],raw.beer.to_numpy()[tr])
        rng=np.random.default_rng(SEED+10000+f);strata=[(s,np.flatnonzero(style[te]==s)) for s in np.unique(style[te])];perms=[]
        def permute():
            perm=np.arange(len(te))
            for s,ii in strata:perm[ii]=rng.permutation(ii)
            return perm
        def record(kind,identity,members,perm):
            changed=test[:,members]!=test[perm][:,members]
            for s,ii in strata:effective.append((f,kind,identity,s,len(ii),len(members),int((perm[ii]!=ii).sum()),int(changed[ii].any(1).sum()),int(changed[ii].sum()),len(ii)==1))
            for k,source in enumerate(perm):mappingrows.append((f,kind,identity,int(raw.beer.iloc[te[k]]),int(raw.beer.iloc[te[source]]),style[te[k]],bool(k!=source)))
        for k,name in enumerate(names):
            perm=permute();perms.append(perm);changed=test.copy();changed[:,k]=test[perm,k]
            effects[f-1,k]=np.mean((reg.predict(changed)-truth)**2,axis=0)-baseline
            record('individual',name,[k],perm)
        for g,ii in enumerate(groups):
            if len(ii)==1:perm=perms[ii[0]];geffects[f-1,g]=effects[f-1,ii[0]]
            else:
                perm=permute();changed=test.copy();changed[:,ii]=test[perm][:,ii]
                geffects[f-1,g]=np.mean((reg.predict(changed)-truth)**2,axis=0)-baseline
            record('reference_group',gid(.7,g),ii,perm)
        for j,t in enumerate(targets):losses.append(dict(fold=f,target=t,baseline_train_standardized_MSE=baseline[j],mean_train_standardized_MSE=np.mean(truth[:,j]**2)))
    c.equal('all_five_forest_OOF_predictions',arrnl['predictions'],oof)
    c.equal('all54250_individual_permutation_losses',arrnl['individual'],effects)
    c.equal('all45500_group_permutation_losses',arrnl['groups'],geffects)
    c.table('all_permutation_row_mappings',pd.read_csv(base/'permutation_row_mappings.csv.gz'),pd.DataFrame(mappingrows,columns=['fold','kind','id','destination_beer','source_beer','style','assigned_row_moved']),['fold','kind','id','destination_beer'],['source_beer','style','assigned_row_moved'])
    ec=['fold','kind','id','style','style_n','n_columns','assigned_rows_moved','rows_with_changed_values','changed_cells','singleton_unperturbable']
    c.table('all_effective_perturbation_counts',pd.read_csv(base/'permutation_effective_counts.csv.gz'),pd.DataFrame(effective,columns=ec),ec[:4],ec[4:])
    c.table('all_forest_baseline_fold_losses',pd.read_csv(base/'nonlinear_fold_losses.csv'),pd.DataFrame(losses),['fold','target'],['baseline_train_standardized_MSE','mean_train_standardized_MSE'])
    summary=json.loads((base/'summary.json').read_text());selectedfreq=np.array([counts[0,2,k,j]/200. for j in range(50) for k in model['tops'][2,:,j]])
    recomputed=dict(primary_top3_mean_frequency=float(selectedfreq.mean()),primary_top3_median_frequency=float(np.median(selectedfreq)),primary_top3_frequency_ge_half=int((selectedfreq>=.5).sum()),all_sign_reversals=int((model['marginal']*model['rho']<0).sum()))
    for key,value in recomputed.items():c.equal('reported_summary/'+key,summary[key],value)
    c.equal('negative_permutation_impacts_retained',summary['nonlinear']['individual_negative_mean_impacts'],int((effects.mean(0)<0).sum()))
    c.equal('forest_RMSE',summary['nonlinear']['forest_pooled_RMSE'],float(np.sqrt(np.mean((Y-oof)**2))))
    c.numbers.update(recomputed,negative_mean_individual_impacts=int((effects.mean(0)<0).sum()),independent_bootstrap_refits=400,independent_nonlinear_refits=5,independent_permutation_replays=5*(217+len(groups)))
```

=== B.23 code/research\_v2/audit\_q3.py
<b.23-coderesearch_v2audit_q3.py>
```
#!/usr/bin/python3
"""Independent Q3 generators, distribution metrics, native constraints and Pareto.
Never imports q3_research/q3_diagnostics or their validation functions.
"""
import hashlib
import json
import warnings
from collections import Counter
import numpy as np
import pandas as pd
from scipy import linalg
from scipy.special import ndtri,softmax
from scipy.stats import rankdata
from scipy.spatial.distance import pdist
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.model_selection import KFold
from audit_common import OUT,SEED,PROTOCOL,inputs,verify_manifest,distance,energy,dump

CONFIGS=PROTOCOL['q3']['configs']
TARGETS=['Tripel','Kriek','Lambic']
DEFECTS=['DMS','X2.3.butanedione','X4VG','X.E..2.nonenal','acetaldehyde','DES','H2S','MeSH','SO2.mg.L.']
AGG=['kcalperc','esters_sum','aroma_hops_sum','acids_sum','sulfur_sum']
LEGACY={'main':(2.,False,.65),'no_mean_shrink':(0.,False,.65),'strong_shrink':(10.,False,.65),'diagonal':(2.,True,.65),'low_temperature':(2.,False,.35),'full_temperature':(2.,False,1.)}


class Numeric:
    def __init__(self):self.routes={};self.cov_error=0.;self.shrink_error=0.;self.ridge_coef_error=0.;self.ridge_prediction_error=0.
    def product(self,left,right,route):
        a,b=np.asarray(left,float),np.asarray(right,float);vector=b.ndim==1
        if vector:b=b[:,None]
        with warnings.catch_warnings(record=True) as events:
            warnings.simplefilter('always');native=a@b
        explicit=np.einsum('ij,jk->ik',a,b,optimize=False)
        blas=linalg.blas.dgemm(1.,a,b)
        r=self.routes.setdefault(route,dict(calls=0,warning_count=0,warning_messages={},max_numpy_einsum_error=0.,max_blas_einsum_error=0.,all_close=True,max_operand_product_bound=0.,trigger_examples=[]))
        r['calls']+=1;r['warning_count']+=len(events)
        for event in events:
            message=str(event.message);r['warning_messages'][message]=r['warning_messages'].get(message,0)+1
        r['max_numpy_einsum_error']=max(r['max_numpy_einsum_error'],float(np.max(abs(native-explicit))))
        r['max_blas_einsum_error']=max(r['max_blas_einsum_error'],float(np.max(abs(blas-explicit))))
        r['all_close'] &= bool(np.allclose(native,explicit,rtol=1e-9,atol=1e-11) and np.allclose(blas,explicit,rtol=1e-9,atol=1e-11))
        r['max_operand_product_bound']=max(r['max_operand_product_bound'],float(a.shape[1]*abs(a).max()*abs(b).max()))
        if events and len(r['trigger_examples'])<3:r['trigger_examples'].append(dict(left_shape=a.shape,right_shape=b.shape,max_abs_left=float(abs(a).max()),max_abs_right=float(abs(b).max()),messages=[str(w.message) for w in events]))
        return explicit[:,0] if vector else explicit
    def covariance(self,residual):
        lw=LedoitWolf().fit(residual);a=residual-residual.mean(0);n,p=a.shape
        cross=self.product(a.T,a,'LedoitWolf_XtX')/n
        cross2=self.product((a*a).T,a*a,'LedoitWolf_X2tX2')
        trace=np.diag(cross);mu=trace.mean();delta0=np.sum(cross*cross)
        beta=min((cross2.sum()/n-delta0)/(p*n),(delta0-2*mu*trace.sum()+p*mu*mu)/p)
        delta=(delta0-2*mu*trace.sum()+p*mu*mu)/p
        shrink=0. if beta==0 else beta/delta
        explicit=(1-shrink)*cross+shrink*mu*np.eye(p)
        self.cov_error=max(self.cov_error,float(abs(explicit-lw.covariance_).max()))
        self.shrink_error=max(self.shrink_error,float(abs(shrink-lw.shrinkage_)))
        return lw.covariance_
    def ridge_predict(self,reg,x):
        stable=self.product(x,reg.coef_,'Ridge_prediction')+reg.intercept_
        native=reg.predict(x);self.ridge_prediction_error=max(self.ridge_prediction_error,float(abs(native-stable).max()))
        return stable
    def classifier(self,clf,x):
        scores=self.product(x,clf.coef_.T,'Logistic_scores')+clf.intercept_
        return clf.classes_[scores.argmax(1)],softmax(scores,axis=1)


class Transform:
    def __init__(self,columns,audit):self.columns=list(columns);self.raw=audit.set_index('feature').loc[self.columns,'storage_transform'].eq('identity').to_numpy()
    def fit(self,x):
        a=np.asarray(x,float);self.median=np.nanmedian(a,axis=0)
        self.raw_scale=np.array([np.nanmedian(v[v>0]) if np.any(v>0) else 1. for v in a[:,self.raw].T])
        w=self.work(a);self.center=w.mean(0);self.scale=w.std(0,ddof=1);self.scale=np.where(self.scale>1e-8,self.scale,1.)
        z=(w-self.center)/self.scale;self.low=z.min(0);self.high=z.max(0)
        return self
    def work(self,x):
        a=np.asarray(x,float).copy();a=np.where(np.isfinite(a),a,self.median);a[:,self.raw]=np.log1p(np.maximum(a[:,self.raw],0)/self.raw_scale)
        return a
    def transform(self,x):return (self.work(x)-self.center)/self.scale
    def inverse(self,z):
        a=np.asarray(z)*self.scale+self.center;a[:,self.raw]=np.expm1(a[:,self.raw])*self.raw_scale
        return a


class Generator(Transform):
    def __init__(self,columns,audit,numeric,config='main'):
        super().__init__(columns,audit);self.numeric=numeric;self.config=config;self.kappa,self.diagonal,self.temp=LEGACY.get(config,(2.,False,.65))
    def fit(self,x,style):
        super().fit(x);self.native=np.asarray(x,float);self.style=np.asarray(style);self.classes=np.unique(self.style)
        self.z=self.transform(x);self.residual=self.z.copy();self.means={};self.counts={}
        for s in self.classes:
            ix=self.style==s;n=int(ix.sum());self.counts[s]=n;mu=self.z[ix].mean(0);self.means[s]=n/(n+self.kappa)*mu;self.residual[ix]-=mu
        cov=self.numeric.covariance(self.residual)
        if self.diagonal:cov=np.diag(np.diag(cov))
        self.cov=cov+1e-6*np.eye(len(self.columns));self.chol=np.linalg.cholesky(self.cov)
        if self.config=='factor_gaussian_rank8':
            _,singular,vt=np.linalg.svd(self.residual,full_matrices=False);self.rank=min(8,int((singular>1e-10).sum()))
            self.loadings=vt[:self.rank].T*(singular[:self.rank]/np.sqrt(len(x)-1));self.noise=np.sqrt(np.maximum(np.var(self.residual,axis=0,ddof=1)-(self.loadings**2).sum(1),1e-6))
        if self.config=='gaussian_copula':
            latent=np.column_stack([ndtri((rankdata(v,method='average')-.5)/len(x)) for v in self.z.T]);self.knots=[];self.values=[];r=latent.copy();self.latent_means={}
            for j in range(len(self.columns)):
                knots,ix=np.unique(latent[:,j],return_index=True);self.knots.append(knots);self.values.append(self.z[ix,j])
            for s in self.classes:
                ix=self.style==s;mu=latent[ix].mean(0);self.latent_means[s]=ix.sum()/(ix.sum()+2.)*mu;r[ix]-=mu
            self.latent_chol=np.linalg.cholesky(self.numeric.covariance(r)+1e-6*np.eye(len(self.columns)))
        return self
    def sample(self,s,n,rng):
        p=len(self.columns)
        if self.config=='style_bootstrap':return self.native[rng.choice(np.flatnonzero(self.style==s),n,replace=True)],0.
        if self.config=='shared_residual_bootstrap':z=self.means[s]+self.residual[rng.randint(len(self.residual),size=n)]
        elif self.config=='factor_gaussian_rank8':z=self.means[s]+self.temp*(self.numeric.product(rng.normal(size=(n,self.rank)),self.loadings.T,'Factor_generation')+rng.normal(size=(n,p))*self.noise)
        elif self.config=='gaussian_copula':
            q=self.latent_means[s]+self.temp*self.numeric.product(rng.normal(size=(n,p)),self.latent_chol.T,'Copula_generation')
            clipped=float(np.column_stack([(q[:,j]<k[0])|(q[:,j]>k[-1]) for j,k in enumerate(self.knots)]).mean())
            z=np.column_stack([np.interp(q[:,j],self.knots[j],self.values[j]) for j in range(p)])
            return self.inverse(z),clipped
        else:z=self.means[s]+self.temp*self.numeric.product(rng.normal(size=(n,p)),self.chol.T,'Gaussian_generation')
        clipped=float(((z<self.low)|(z>self.high)).mean());return self.inverse(np.clip(z,self.low,self.high)),clipped


def corr(a):
    a=a-a.mean(0);cov=np.einsum('ij,ik->jk',a,a,optimize=False);den=np.sqrt(np.outer(np.diag(cov),np.diag(cov)))
    return np.divide(cov,den,out=np.full_like(cov,np.nan),where=den>1e-15)


class Aggregate:
    def __init__(self,a,features,audit,split,numeric):
        self.predictors=[f for f in features if f not in AGG];self.numeric=numeric;self.oof=np.full((len(a),5),np.nan)
        for tr,te in KFold(3,shuffle=True,random_state=SEED+30000+split).split(a):
            trans=Transform(self.predictors,audit).fit(a.iloc[tr][self.predictors]);xt=trans.transform(a.iloc[tr][self.predictors]);xv=trans.transform(a.iloc[te][self.predictors])
            for j,f in enumerate(AGG):
                reg,mu,sd=self.fit_ridge(xt,a.iloc[tr][f].to_numpy(float));self.oof[te,j]=numeric.ridge_predict(reg,xv)*sd+mu
        truth=a[AGG].to_numpy(float);self.band=np.nanquantile(abs(self.oof-truth),.9,axis=0);self.sd=np.nanstd(truth,axis=0,ddof=1);self.sd=np.where(self.sd>1e-10,self.sd,1.)
        self.trans=Transform(self.predictors,audit).fit(a[self.predictors]);xt=self.trans.transform(a[self.predictors]);self.models=[self.fit_ridge(xt,a[f].to_numpy(float)) for f in AGG]
    def fit_ridge(self,xt,y):
        keep=np.isfinite(y);target=y[keep];mu=target.mean();sd=target.std(ddof=1);sd=sd if sd>1e-10 else 1.;target=(target-mu)/sd;xx=xt[keep]
        reg=Ridge(alpha=10.,solver='svd').fit(xx,target)
        mean=xx.mean(0);centered=xx-mean;gram=np.einsum('ij,kj->ik',centered,centered,optimize=False)
        dual=linalg.solve(gram+10*np.eye(len(xx)),target-target.mean(),assume_a='pos');coef=np.einsum('ij,i->j',centered,dual,optimize=False)
        self.numeric.ridge_coef_error=max(self.numeric.ridge_coef_error,float(abs(coef-reg.coef_).max()))
        return reg,mu,sd
    def summarize(self,frame,split,role,config='',style='all'):
        values=np.asarray(frame[AGG],float);xt=self.trans.transform(frame[self.predictors]);rows=[]
        for j,(reg,mu,sd) in enumerate(self.models):
            pred=self.numeric.ridge_predict(reg,xt)*sd+mu;keep=np.isfinite(values[:,j]);res=abs(values[keep,j]-pred[keep])
            rows.append(dict(split=split,role=role,config=config,style=style,feature=AGG[j],n_observed=int(keep.sum()),mean_abs_residual=float(res.mean()) if len(res) else np.nan,mean_abs_standardized_residual=float(res.mean()/self.sd[j]) if len(res) else np.nan,outside_A_inner90_fraction=float((res>self.band[j]).mean()) if len(res) else np.nan,A_inner_abs_residual_band90=self.band[j]))
        return rows


def run(c):
    from audit_q3_checks import run_impl
    return run_impl(c)
```

=== B.24 code/research\_v2/audit\_q3\_checks.py
<b.24-coderesearch_v2audit_q3_checks.py>
```
#!/usr/bin/python3
"""Full Q3 independent replay driver, with no author-module imports."""
import hashlib
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from scipy.spatial.distance import pdist
from audit_common import OUT,SEED,inputs,verify_manifest,distance,energy,dump
from audit_q3 import Generator,Aggregate,Numeric,CONFIGS,TARGETS,DEFECTS,AGG,corr


def run_impl(c):
    verify_manifest(c,'q3');raw,panel,features,targets=inputs();base=OUT/'q3';numeric=Numeric()
    audit=pd.read_csv(OUT.parent/'q3/scale_threshold_audit.csv');membership=pd.read_csv(base/'split_membership.csv');legacy=pd.read_csv(OUT.parent/'q3/split_membership.csv')
    c.check('all_exact_legacy_2250_role_rows_and_order',membership.equals(legacy))
    c.check('all9_partitions_unique_and_complete',membership.split.nunique()==9 and all(len(g)==250 and g.beer.is_unique and set(g.beer)==set(raw.beer) and set(g.role)=={'A_generator','B_recognizer','C_real_holdout'} for _,g in membership.groupby('split')))
    counts=membership[membership.role=='C_real_holdout'].groupby('beer').size();c.check('all250_beers_C_exactly3',len(counts)==250 and counts.eq(3).all())
    index=raw.set_index('beer',drop=False)
    def roles(split):return [index.loc[membership[(membership.split==split)&(membership.role==r)].beer].reset_index(drop=True) for r in ['A_generator','B_recognizer','C_real_holdout']]
    actualmetrics=pd.read_csv(base/'evaluation_by_style.csv');actualsplit=pd.read_csv(base/'evaluation_splits.csv');blocks=pd.read_csv(base/'generation_blocks.csv').set_index(['split','config','style'])
    mclog=pd.read_csv(base/'matched_mc.csv.gz');sampleindex=pd.read_csv(base/'evaluation_sample_index.csv');samples=np.load(base/'evaluation_samples.npz',allow_pickle=False)['native'];savedtrans=np.load(base/'evaluator_transforms.npz',allow_pickle=False)
    metricrows=[];splitrows=[];mcrows=[];aggregates=[];aggres=[];realrows=[];models={};evaluators={};classifiers={};sample_errors=[];hashmatches=0
    for split in range(9):
        a,b,real=roles(split);evaluator=Generator(features,audit,numeric).fit(b[features],b.tasting_category_fine)
        evaluators[split]=evaluator;zb,zc,za=[evaluator.transform(g[features]) for g in [b,real,a]]
        clf=LogisticRegression(C=.03,class_weight='balanced',max_iter=2000,random_state=SEED).fit(zb,b.tasting_category_fine);classifiers[split]=clf
        realpred,_=numeric.classifier(clf,zc)
        for i,row in real.iterrows():realrows.append(dict(split=split,beer=int(row.beer),style=row.tasting_category_fine,prediction=str(realpred[i])))
        for attr in ['center','scale','median','raw_scale']:c.equal('B_only_transform/%d/%s'%(split,attr),savedtrans['split%d_%s'%(split,attr)],getattr(evaluator,attr))
        nearestreal=distance(zc,za).min(1);threshold=.1*np.median(nearestreal)
        aggregate=Aggregate(a,features,audit,split,numeric);aggregates.extend(aggregate.summarize(b,split,'B'));aggregates.extend(aggregate.summarize(real,split,'C'))
        for i,beer in enumerate(a.beer):
            for j,f in enumerate(AGG):aggres.append(dict(split=split,beer=int(beer),feature=f,prediction=aggregate.oof[i,j],observed=a[f].iloc[i],abs_residual_band90=aggregate.band[j]))
        realres=np.vstack([zc[real.tasting_category_fine.to_numpy()==s]-zc[real.tasting_category_fine.to_numpy()==s].mean(0) for s in evaluator.classes]);realcorr=corr(realres)
        for config in CONFIGS:
            gen=Generator(features,audit,numeric,config).fit(a[features],a.tasting_category_fine);rng=np.random.RandomState(SEED+split);local=[];genres=[]
            if config=='main':models[split]=gen
            for si,s in enumerate(gen.classes):
                native,clipped=gen.sample(s,40,rng);g=pd.DataFrame(native,columns=features);zg=evaluator.transform(native)
                aa=za[a.tasting_category_fine.to_numpy()==s];cc=zc[real.tasting_category_fine.to_numpy()==s];nm=len(aa);baseline=energy(aa,cc);refdist=distance(cc,aa).min(1)
                mcseed=np.random.RandomState(SEED+200000+split*1000+si);eds=[];cover=[]
                for draw in range(20):
                    ix=mcseed.choice(40,nm,replace=False);ed=energy(zg[ix],cc);cov=float((distance(cc,zg[ix]).min(1)<=refdist).mean());eds.append(ed);cover.append(cov)
                    mcrows.append(dict(split=split,config=config,style=s,draw=draw,n_match=nm,matched_ED=ed,baseline_ED=baseline,matched_coverage=cov,indices=';'.join(str(k) for k in ix)))
                pred,_=numeric.classifier(clf,zg);nearest=distance(zg,za).min(1);div=pdist(zg).mean()/np.sqrt(231);realdiv=pdist(cc).mean()/np.sqrt(231) if len(cc)>1 else np.nan;support=gen.transform(native)
                row=dict(split=split,config=config,style=s,n_A=nm,n_B=int((b.tasting_category_fine==s).sum()),n_C=len(cc),n_generated=40,matched_ED=np.mean(eds),matched_ED_mcSD=np.std(eds,ddof=1),baseline_ED=baseline,all40_ED=energy(zg,cc),generated_recognition=float((pred==s).mean()),real_C_recognition=float((realpred[real.tasting_category_fine.to_numpy()==s]==s).mean()),diversity=div,real_diversity=realdiv,diversity_ratio=div/realdiv if realdiv>0 else np.nan,matched_coverage=np.mean(cover),all40_coverage=float((distance(cc,zg).min(1)<=refdist).mean()),G_to_A_nearest_mean=nearest.mean(),C_to_A_nearest_mean=nearestreal.mean(),C_to_A_nearest_median=np.median(nearestreal),near_copy_threshold=threshold,exact_copy_rate=float((nearest<1e-8).mean()),near_copy_rate=float((nearest<threshold).mean()) if threshold>0 and np.isfinite(threshold) else np.nan,clipping=clipped,finite_coordinate_fraction=np.isfinite(native).mean(),support_violation_fraction=((support<gen.low-1e-8)|(support>gen.high+1e-8)).mean())
                metricrows.append(row);local.append(row);genres.append(zg-zg.mean(0));aggregates.extend(aggregate.summarize(g,split,'G',config,s))
                nativehash=np.array(native,dtype='<f8',order='C',copy=True);nativehash[np.isnan(nativehash)]=np.nan
                hashmatches += hashlib.sha256(nativehash.tobytes()).hexdigest()==blocks.loc[(split,config,s),'array_sha256']
                if s in TARGETS:
                    ids=sampleindex.index[(sampleindex.split==split)&(sampleindex.config==config)&(sampleindex['style']==s)].to_numpy()
                    c.equal('retained_target_profiles/%d/%s/%s'%(split,config,s),samples[ids],native[:5])
            gcorr=corr(np.vstack(genres));mask=np.triu(np.ones((231,231),bool),1)&np.isfinite(realcorr)&np.isfinite(gcorr)
            primary=[r for r in local if r['style'] in TARGETS]
            sr=dict(split=split,config=config,primary_matched_ED=np.mean([r['matched_ED'] for r in primary]),primary_matched_baseline=np.mean([r['baseline_ED'] for r in primary]),correlation_MAE=np.mean(abs(realcorr[mask]-gcorr[mask])),correlation_pairs=mask.sum())
            for key in ['generated_recognition','diversity_ratio','exact_copy_rate','near_copy_rate','matched_ED','baseline_ED','clipping']:sr[key]=np.nanmean([r[key] for r in local])
            splitrows.append(sr)
        print('Independent Q3 generated all10 configs, split',split,flush=True)
    expectedmetrics=pd.DataFrame(metricrows);expectedsplit=pd.DataFrame(splitrows)
    c.table('all1980_style_distribution_recognition_copy_support_metrics',actualmetrics,expectedmetrics,['split','config','style'],list(expectedmetrics.columns[3:]))
    c.table('all90_split_primary_macro_and_structure_metrics',actualsplit,expectedsplit,['split','config'],list(expectedsplit.columns[2:]))
    c.table('all39600_matched_MC_draws',mclog,pd.DataFrame(mcrows),['split','config','style','draw'],['n_match','matched_ED','baseline_ED','matched_coverage','indices'])
    c.table('independent_real_C_classifier_predictions',pd.read_csv(base/'real_holdout_predictions.csv'),pd.DataFrame(realrows),['split','beer'],['style','prediction'])
    c.table('all_A_inner_aggregate_residuals',pd.read_csv(base/'aggregate_A_inner_residuals.csv.gz'),pd.DataFrame(aggres),['split','beer','feature'],['prediction','observed','abs_residual_band90'])
    aa=pd.read_csv(base/'aggregate_diagnostics.csv.gz').fillna({'config':'','style':'all'})
    c.table('all_empirical_aggregate_diagnostics',aa,pd.DataFrame(aggregates),['split','role','config','style','feature'],['n_observed','mean_abs_residual','mean_abs_standardized_residual','outside_A_inner90_fraction','A_inner_abs_residual_band90'])
    c.check('all_generation_block_hash_rows_accounted',len(blocks)==1980 and len(expectedmetrics)==1980)
    c.check('all79200_independently_rebuilt_profile_hashes_exact',hashmatches==1980,dict(matching_blocks=int(hashmatches),expected_blocks=1980))
    c.numbers['independently_bit_identical_generation_blocks']=int(hashmatches)
    fullprofiles=np.load(base/'final_generated_profiles.npz',allow_pickle=False)['native'];fullindex=pd.read_csv(base/'final_generated_index.csv');full_expected=[]
    for config in CONFIGS:
        gen=Generator(features,audit,numeric,config).fit(raw[features],raw.tasting_category_fine);rng=np.random.RandomState(SEED)
        for s in TARGETS:full_expected.extend(gen.sample(s,200,rng)[0])
    c.equal('all6000_full_data_profiles_replayed',fullprofiles,np.asarray(full_expected))
    c.check('nonbootstrap_final_profiles_finite',np.isfinite(fullprofiles[fullindex.config!='style_bootstrap']).all())
    c.equal('empirical_bootstrap_copy_positive_control',expectedmetrics.loc[expectedmetrics.config=='style_bootstrap','exact_copy_rate'],np.ones(198))
    full=Generator(features,audit,numeric).fit(raw[features],raw.tasting_category_fine);models[-1]=full;evaluators[-1]=full
    classifiers[-1]=LogisticRegression(C=.03,class_weight='balanced',max_iter=2000,random_state=SEED).fit(full.transform(raw[features]),raw.tasting_category_fine)
    cand=pd.read_csv(base/'migration_candidates.csv.gz')
    with np.load(base/'migration_profiles.npz',allow_pickle=False) as compressed:
        profiles={key:compressed[key] for key in ['unprojected','conditioned','repaired']}
    defects=pd.read_csv(base/'migration_defects.csv.gz');meta=pd.read_csv(OUT/'evidence/protected_defect_units_thresholds.csv').set_index('field')
    c.check('all2816_candidates_44_source_occurrences_64_each',len(cand)==2816 and cand.groupby(['split','source_beer']).size().eq(64).all() and cand.groupby(['split','source_beer']).ngroups==44)
    c.check('all_migration_array_shapes',all(profiles[k].shape==(2816,231) for k in ['unprojected','conditioned','repaired']))
    expected_sources={(-1,int(beer)) for beer in raw.loc[raw.tasting_category_fine=='Pils/Lager','beer']}
    for split in range(9):
        cc=roles(split)[2]
        expected_sources.update((split,int(beer)) for beer in cc.loc[cc.tasting_category_fine=='Pils/Lager','beer'])
    c.check('migration_evaluation_sources_only_C_plus_descriptive_full11',set(cand.groupby(['split','source_beer']).groups)==expected_sources)
    expectedcand=[];expecteddef=[];budgetrows=[];selectedrows=[];solver_rows=[];objectives_error=0.;condition_error=0.;repair_error=0.;unprojected_error=0.
    grid=[(0.,1.)]+[(float(a),r) for a in list(np.arange(1,21)/20.)+[1.25] for r in [0.,.5,1.]]
    for (split,beer),group in cand.groupby(['split','source_beer'],sort=False):
        split,beer=int(split),int(beer);m=models[split];original=index.loc[[beer],features].to_numpy(float);z=m.transform(original)[0];mt,ms=m.means['Tripel'],m.means['Pils/Lager'];direction=mt-ms;dn=np.linalg.norm(direction)
        ix=np.array([features.index(f) for f in DEFECTS]);capnative=original.copy();unknown=np.isnan(original[0,ix]);capnative[0,ix[unknown]]=0.;cap=m.transform(capnative)[0,ix]
        precision=np.linalg.inv(m.cov[np.ix_(ix,ix)]);adjustment=numeric.product(m.cov[:,ix],precision,'Migration_conditional_adjustment')
        local=[];allobj=[];feasible=[];native_rows=[]
        c.equal('candidate_grid/%d/%d'%(split,beer),group[['alpha','rho']].to_numpy(),np.asarray(grid))
        for gi,row in group.iterrows():
            ci=int(row.candidate_index);native=profiles['repaired'][gi];u_native=profiles['unprojected'][gi];conditioned=profiles['conditioned'][gi];v=m.transform(native[None,:])[0]
            diff=(v-mt)-(z-ms)
            if dn>1e-15:diff=diff-(diff@direction)/(dn*dn)*direction
            obj=np.array([np.linalg.norm(v-mt),np.linalg.norm(v-z),np.linalg.norm(diff)])/np.sqrt(231)
            objectives_error=max(objectives_error,float(abs(obj-row[['dT','dChange','dID']].to_numpy(float)).max()))
            if ci==0:
                c.equal('exact_NA_source_fallback/%d/%d'%(split,beer),native,original[0],rtol=0,atol=0)
            else:
                u=(1-row.alpha)*z+row.alpha*(mt+row.rho*(z-ms));expectedu=m.inverse(u[None,:])[0]
                unprojected_error=max(unprojected_error,float(np.nanmax(abs(expectedu-u_native))))
                # Algebraically undo inverse(), WITHOUT the forward nonnegative clamp.
                # Intermediate pre-support spectra can have negative raw coordinates.
                working=conditioned.copy();working[m.raw]=np.log1p(working[m.raw]/m.raw_scale)
                q=((working-m.center)/m.scale)[ix];cond=u+np.einsum('ij,j->i',adjustment,q-u[ix],optimize=False)
                condition_error=max(condition_error,float(np.max(abs(m.inverse(cond[None,:])[0]-conditioned))))
                repaired=np.clip(cond,m.low,m.high);repaired[ix]=np.minimum(repaired[ix],cap);expectedfinal=m.inverse(repaired[None,:])[0];expectedfinal[ix[unknown]]=0.
                repair_error=max(repair_error,float(np.max(abs(expectedfinal-native))))
                gradient=np.einsum('ij,j->i',precision,q-u[ix],optimize=False);pg=np.max(abs(q-np.minimum(q-gradient,cap)))
                if not row.solver_success:solver_rows.append(dict(candidate_id=row.candidate_id,selected=bool(row.selected),pareto=bool(row.pareto),status=row.solver_status,projected_gradient_inf=float(pg),upper_violation_max=float(np.maximum(q-cap,0).max()),global_optimality_certified=False))
            observed_checks=[]
            for j,f in enumerate(DEFECTS):
                source=original[0,ix[j]];output=native[ix[j]]
                if meta.loc[f,'stored_scale']=='log10':source=10.**source;output=10.**output
                known=np.isfinite(source);passed=bool(np.isfinite(output) and output<=source+1e-9) if known else None
                if known:observed_checks.append(passed)
                dr=dict(candidate_id=row.candidate_id,feature=f,source=source,output=output,delta=output-source,source_observed=bool(known),concentration_nonincrease=passed)
                for convention in ['mean','median']:
                    threshold=meta.loc[f,'threshold_'+convention];dr['threshold_'+convention]=threshold
                    dr['source_excess_'+convention]=max(source-threshold,0.) if known and np.isfinite(threshold) else np.nan
                    dr['output_excess_'+convention]=max(output-threshold,0.) if np.isfinite(output) and np.isfinite(threshold) else np.nan
                expecteddef.append(dr)
            finite=np.isfinite(native).all();ff=bool(all(observed_checks) and (finite or ci==0));allobj.append(obj);feasible.append(ff)
            duplicate=next((j for j,prev in enumerate(native_rows) if np.allclose(prev,native,rtol=0,atol=1e-10,equal_nan=True)),np.nan)
            native_rows.append(native);local.append(dict(candidate_id=row.candidate_id,candidate_index=ci,alpha=row.alpha,rho=row.rho,dT=obj[0],dChange=obj[1],dID=obj[2],feasible=ff,finite_native=bool(finite),duplicate_of=duplicate,observed_nonincrease=bool(all(observed_checks)),observed_defect_n=len(observed_checks),unknown_defect_n=int(unknown.sum()),fully_observed_certificate=bool(not unknown.any())))
        vals=np.asarray(allobj);eligible=np.flatnonzero(feasible)
        for i,r in enumerate(local):
            dominates=(vals[eligible]<=vals[i]+1e-10).all(1)&(vals[eligible]<vals[i]-1e-10).any(1)
            r['pareto']=bool(feasible[i] and not dominates.any())
        for budget in [.25,.5,1.]:
            good=[r for r in local if r['feasible'] and r['finite_native'] and r['dChange']<=budget and r['dID']<=budget and r['dT']<local[0]['dT']-1e-12]
            chosen=min(good,key=lambda r:(r['dT'],r['dChange'],r['dID'],r['alpha'],r['rho']))['candidate_index'] if good else 0
            rr=local[chosen];budgetrows.append(dict(split=split,source_beer=beer,budget=budget,candidate_index=chosen,dT=rr['dT'],dChange=rr['dChange'],dID=rr['dID'],fallback=chosen==0))
            if budget==.5:
                for r in local:r['selected']=r['candidate_index']==chosen
                selectedrows.append(dict(split=split,source_beer=beer,candidate_index=chosen))
        eb=evaluators[split];clf=classifiers[split];z_b=eb.transform(np.asarray(native_rows));pred,prob=numeric.classifier(clf,z_b);ti=list(clf.classes_).index('Tripel')
        for i,r in enumerate(local):r.update(B_prediction=str(pred[i]),B_target_probability=prob[i,ti],B_target_distance=np.linalg.norm(z_b[i]-eb.means['Tripel'])/np.sqrt(231))
        expectedcand.extend(local)
    ec=pd.DataFrame(expectedcand);c.table('all_candidate_objectives_Pareto_duplicates_selection_B_scores',cand,ec,['candidate_id'],['dT','dChange','dID','feasible','finite_native','duplicate_of','pareto','selected','B_prediction','B_target_probability','B_target_distance','observed_nonincrease','observed_defect_n','unknown_defect_n','fully_observed_certificate'])
    c.table('all_original_unit_defect_threshold_NA_records',defects,pd.DataFrame(expecteddef),['candidate_id','feature'],['source','output','delta','source_observed','threshold_mean','threshold_median','source_excess_mean','output_excess_mean','source_excess_median','output_excess_median'])
    c.table('all132_fixed_budget_decisions',pd.read_csv(base/'migration_budget_sensitivity.csv'),pd.DataFrame(budgetrows),['split','source_beer','budget'],['candidate_index','dT','dChange','dID','fallback'])
    c.table('all44_selected_representatives',pd.read_csv(base/'migration_selected.csv'),pd.DataFrame(selectedrows),['split','source_beer'],['candidate_index'])
    c.check('all_observed_native_chemical_constraints',all(r['concentration_nonincrease'] for r in expecteddef if r['source_observed']))
    c.check('all_observed_exported_certificates_true',defects.loc[defects.source_observed,'concentration_nonincrease'].eq(True).all())
    c.check('unobserved_source_certificates_stay_null',defects.loc[~defects.source_observed,'concentration_nonincrease'].isna().all())
    c.check('unknown_positive_transfer_is_zero_assumption',defects.loc[(~defects.source_observed)&(defects.candidate_index>0),'output'].eq(0).all())
    c.check('missing_MeSH_nonenal_thresholds_stay_null',defects.loc[defects.feature.isin(['MeSH','X.E..2.nonenal']),['threshold_mean','threshold_median']].isna().all().all())
    c.check('all_unprojected_grid_spectra_recomputed',unprojected_error<1e-9,dict(max_abs_error=unprojected_error))
    c.check('all_conditional_adjustments_recomputed',condition_error<1e-9,dict(max_abs_error=condition_error))
    c.check('all_support_repairs_and_zero_assumptions_recomputed',repair_error<1e-9,dict(max_abs_error=repair_error))
    c.check('all_numeric_multiplication_paths_three_backends',all(r['all_close'] for r in numeric.routes.values()),numeric.routes)
    c.check('LedoitWolf_shrinkage_and_covariance_explicit',numeric.cov_error<1e-9 and numeric.shrink_error<1e-9,dict(max_cov_error=numeric.cov_error,max_shrinkage_error=numeric.shrink_error))
    c.check('all180_ridge_SVD_coefficients_vs_independent_dual',numeric.ridge_coef_error<1e-9,dict(max_abs_error=numeric.ridge_coef_error))
    c.check('all_ridge_prediction_products_vs_explicit',numeric.ridge_prediction_error<1e-9,dict(max_abs_error=numeric.ridge_prediction_error))
    log=json.loads((base/'failure_log.json').read_text());c.check('solver_failure_ids_not_hidden',set(r['candidate_id'] for r in solver_rows)==set(r['candidate_id'] for r in log['solver_or_constraint_events']))
    dump('q3_numeric_products.json',dict(routes=numeric.routes,covariance_error=numeric.cov_error,shrinkage_error=numeric.shrink_error,ridge_coefficient_error=numeric.ridge_coef_error,ridge_prediction_error=numeric.ridge_prediction_error))
    dump('q3_solver_events.json',solver_rows)
    from audit_q3_summaries import run as check_summaries
    check_summaries(c,cand,ec,profiles,raw,features)
    means=expectedsplit.groupby('config')[['primary_matched_ED','primary_matched_baseline']].mean()
    c.numbers.update(n_eval_generated=79200,n_final_generated=6000,n_migration_candidates=2816,n_source_occurrences=44,max_objective_abs_error=objectives_error,all_ten_matched_ED_worse_than_real_baseline=bool((means.primary_matched_ED>means.primary_matched_baseline).all()),main_matched_ED=float(means.loc['main','primary_matched_ED']),real_matched_ED=float(means.loc['main','primary_matched_baseline']),solver_failure_events=solver_rows,independent_numeric_routes=numeric.routes)
```

=== B.25 code/research\_v2/audit\_q3\_summaries.py
<b.25-coderesearch_v2audit_q3_summaries.py>
```
#!/usr/bin/python3
"""Independent fixed same-C-source summaries and Q1 proxy replay (no reselection)."""
import numpy as np
import pandas as pd
import joblib
from audit_common import OUT,dump


def run(c,candidates,independent,profiles,raw,features):
    base=OUT/'q3'
    extra=candidates[['candidate_id','split','source_beer']]
    rows=independent.merge(extra,on='candidate_id',validate='one_to_one')
    points=[]
    for label,mask in [('source',rows.candidate_index==0),('legacy_alpha1_rho1',np.isclose(rows.alpha,1.)&np.isclose(rows.rho,1.)),('new_fixed_budget',rows.selected)]:
        f=rows[mask].copy();f['point']=label;points.append(f)
    points=pd.concat(points,ignore_index=True);by=[]
    for (split,point),g in points.groupby(['split','point']):
        by.append(dict(split=int(split),point=point,n_sources=len(g),B_target_recognition=float((g.B_prediction=='Tripel').mean()),B_target_probability=g.B_target_probability.mean(),B_target_distance=g.B_target_distance.mean(),A_target_distance=g.dT.mean(),dChange=g.dChange.mean(),dID=g.dID.mean(),n_fallback=int((g.candidate_index==0).sum()),n_unknown_sources=int((g.unknown_defect_n>0).sum())))
    by=pd.DataFrame(by);columns=['n_sources','B_target_recognition','B_target_probability','B_target_distance','A_target_distance','dChange','dID','n_fallback','n_unknown_sources']
    c.table('fixed_source_legacy_new_same_C_by_split',pd.read_csv(base/'migration_point_comparison_by_split.csv'),by,['split','point'],columns)
    summary=[];keys=['B_target_recognition','B_target_probability','B_target_distance','A_target_distance','dChange','dID']
    for point in ['source','legacy_alpha1_rho1','new_fixed_budget']:
        g=points[(points.split>=0)&(points.point==point)];ss=by[(by.split>=0)&(by.point==point)]
        c.check('same33_source_occurrences/'+point,len(g)==33 and g.source_beer.nunique()==11 and g.groupby('source_beer').size().eq(3).all())
        summary.append(dict(point=point,weighting='pooled33_C_source_occurrences',B_target_recognition=float((g.B_prediction=='Tripel').mean()),B_target_probability=g.B_target_probability.mean(),B_target_distance=g.B_target_distance.mean(),A_target_distance=g.dT.mean(),dChange=g.dChange.mean(),dID=g.dID.mean()))
        summary.append(dict(point=point,weighting='equal9_split_mean',**{k:float(ss[k].mean()) for k in keys}))
        full=by[(by.split==-1)&(by.point==point)].iloc[0]
        summary.append(dict(point=point,weighting='all250_fit_descriptive',**{k:full[k] for k in keys}))
    c.table('fixed_C_pooled33_equal9_and_full11_weighting',pd.read_csv(base/'migration_point_comparison_summary.csv'),pd.DataFrame(summary),['point','weighting'],keys)
    dump('q3_same_source_comparison.json',summary)
    b=joblib.load(OUT.parent/'q1/model.joblib');saved=np.load(base/'sensory_diagnostics.npz',allow_pickle=False)
    generated=np.load(base/'final_generated_profiles.npz',allow_pickle=False)['native']
    selected=candidates[(candidates.split==-1)&candidates.selected]
    native=profiles['repaired'][selected.index];source=raw.set_index('beer').loc[selected.source_beer,features].reset_index(drop=True)
    generated_prediction=b['model'].predict(pd.DataFrame(generated,columns=features)[b['features']]);source_prediction=b['model'].predict(source[b['features']]);transferred=b['model'].predict(pd.DataFrame(native,columns=features)[b['features']])
    for name,expected in [('generated',generated_prediction),('source',source_prediction),('transferred',transferred)]:c.equal('v1_Q1_proxy_replay_diagnostic_only/'+name,saved[name],expected)
    diagnostics=[]
    for i,beer in enumerate(selected.source_beer):
        for j,t in enumerate(b['targets']):diagnostics.append(dict(source_beer=int(beer),target=t,source_prediction=source_prediction[i,j],output_prediction=transferred[i,j],delta=transferred[i,j]-source_prediction[i,j]))
    c.table('all550_sensory_proxy_deltas_not_real_sensory',pd.read_csv(base/'sensory_transfer_diagnostics.csv'),pd.DataFrame(diagnostics),['source_beer','target'],['source_prediction','output_prediction','delta'])
    c.check('sensory_proxy_not_mislabelled_real',pd.read_csv(base/'sensory_transfer_diagnostics.csv').real_sensory_verified.eq(False).all())
    c.numbers['same_C_source_comparison']=summary
```

=== B.26 code/research\_v2/audit\_verify.py
<b.26-coderesearch_v2audit_verify.py>
````
#!/usr/bin/python3
"""Independent v2 audit entrypoint. Python3.9, offline, writes only audit/.
Default performs every section. --sections integrity,evidence,q1,q2 allows an
explicitly PARTIAL interim run while another author is still working.
A partial/failed run is never a release certificate. Historical runs are kept.
No author validation receipts are used as numerical evidence.
"""
import sys
sys.dont_write_bytecode = True
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
import datetime as dt
import json
import platform
import time
import traceback
import warnings
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
import sklearn
from threadpoolctl import threadpool_limits
from audit_common import ROOT,CODE,OUT,AUDIT,EXPECTED_PROTOCOL,Checks,sha,dump,clean

SECTIONS=['integrity','evidence','q1','q2','q3']
BOUNDARIES=[
    'Same 250 beers after inspecting v1: exploratory reanalysis, not new external/confirmatory validation.',
    'Original per-taster 0–6 ratings and normalization/attendance parameters are not identified; raw output remains NA.',
    'Q1 intervals are marginal processed-response intervals under exchangeability; not joint50 or automatic OOD/missingness guarantees.',
    'Q2 bootstrap frequency is empirical algorithm stability, not causal confidence; full-X reference groups are descriptive/transductive.',
    'Single within-style permutation has limited power; zero/negative loss changes do not prove no dependence.',
    'All five aggregate formulas are unverified; statistical residual bands are not physical identities.',
    'Missing Diacetyl baselines and missing MeSH/nonenal thresholds stay unknown; zero-bound assumptions are not observed certificates.',
    'Chemical feasibility and Pareto membership do not establish optimal brewing, true target style, real stale-hops nonincrease or sensory safety.',
    'New batches/producers, organizer answers, raw individual ratings, blinded tasting and brewing experiments remain unavailable.'
]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sections',default=','.join(SECTIONS))
    args=ap.parse_args();requested=args.sections.split(',')
    if len(requested)!=len(set(requested)) or set(requested)-set(SECTIONS):raise ValueError('Unknown/duplicate section')
    start=time.monotonic();stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    AUDIT.mkdir(parents=True,exist_ok=True)
    selected_sources=set(CODE.glob('audit*.py'))|{CODE/'protocol.json'}
    for section in requested:
        if section in ['q1','q2','q3','evidence']:selected_sources.update(CODE.glob(section+'*.py'))
    before={str(p.relative_to(ROOT)):sha(p) for p in sorted(selected_sources)}
    results={}
    dispatch={}
    from audit_evidence import integrity,evidence
    dispatch.update(integrity=integrity,evidence=evidence)
    if 'q1' in requested:
        from audit_q1 import run
        dispatch['q1']=run
    if 'q2' in requested:
        from audit_q2 import run
        dispatch['q2']=run
    if 'q3' in requested:
        from audit_q3 import run
        dispatch['q3']=run
    captured=[]
    with threadpool_limits(limits=1),warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        for section in requested:
            print('Independent audit section:',section,flush=True)
            checks=Checks(section)
            try:dispatch[section](checks)
            except Exception as error:
                checks.check('section_completed_without_exception',False,dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()[-5000:]))
            results[section]=checks.result()
            dump(section+'_checks.json',results[section])
    stable=Checks('audit_runtime')
    stable.check('python39',sys.version_info[:2]==(3,9),sys.version)
    after={str(p.relative_to(ROOT)):sha(p) for p in sorted(selected_sources)}
    stable.check('audited_source_files_unchanged_during_run',before==after,[p for p in before if before[p]!=after.get(p)])
    baseline=json.loads((OUT/'baseline_manifest.json').read_text())
    bad=[p for p,h in baseline['files'].items() if not (ROOT/p).is_file() or sha(ROOT/p)!=h]
    stable.check('all206_preserved_files_unchanged_after_audit',not bad,bad)
    results['audit_runtime']=stable.result()
    warncounts=Counter((w.category.__name__,str(w.message),Path(w.filename).name,w.lineno) for w in captured)
    warning_events=[dict(category=k[0],message=k[1],file=k[2],line=k[3],count=n) for k,n in warncounts.items()]
    failed=[dict(section=s,**row) for s,r in results.items() for row in r['checks'] if row['status']!='passed']
    full=set(requested)==set(SECTIONS)
    status='failed' if failed else ('passed' if full else 'partial')
    result=dict(status=status,complete_audit=full,requested_sections=requested,protocol_sha256=EXPECTED_PROTOCOL,
                scope='Independent arithmetic/replay/code-isolation audit; not independent physical/scientific validation.',
                timestamp_utc=stamp,command=[sys.executable]+sys.argv,seconds=time.monotonic()-start,
                check_count=sum(r['check_count'] for r in results.values()),failure_count=len(failed),failures=failed,
                sections=results,unresolved_real_world_gates=BOUNDARIES,source_sha256=before,
                versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,sklearn=sklearn.__version__),
                independent_runtime_warnings=warning_events,authors_validation_receipts_used=False)
    dump('runs/'+stamp+'.json',result);dump('checks.json',result)
    report=['# v2 独立审计','', '**状态：%s。** %s'%(status.upper(),'全部五部分实测完成。' if full else '仅显式选定部分；不是最终准出。'),
            '', '- 协议 SHA256：`'+EXPECTED_PROTOCOL+'`。',
            '- 检查数 %d；失败 %d；耗时 %.2f 秒。'%(result['check_count'],len(failed),result['seconds']),
            '- 不调用或照抄作者 validate；独立使用原附件、保存预测/模型/抽样映射、重新拟合及数学复算。',
            '- [逐项检查](<checks.json>)保留所有实测失败；[历史运行](<runs/'+stamp+'.json>)不覆盖旧失败。',
            '', '|部分|状态|逐项数|','|---|---|---:|']
    for section,r in results.items():report.append('|%s|%s|%d|'%(section,r['status'],r['check_count']))
    report.extend(['','## 独立重算主数字',''])
    for section,r in results.items():
        if r['independent_numbers']:report.extend(['### '+section,'','```json',json.dumps(clean(r['independent_numbers']),ensure_ascii=False,indent=2),'```',''])
    report.extend(['## 失败登记',''])
    if failed:
        for r in failed:report.append('- `%s / %s`：%s'%(r['section'],r['check'],json.dumps(clean(r['details']),ensure_ascii=False)))
    else:report.append('本次已执行检查无失败；不代表下列现实门禁解除。')
    report.extend(['','## 仍不可解除的结论边界','']+['- '+b for b in BOUNDARIES]+['','## 范围与限制','',
        '- Q1：复核全部已存OOF/区间/缺失预测、训练状态、内外角色和选择运算；不是第二次完整330次嵌套训练。',
        '- Q2：独立400次bootstrap全候选重拟合、全部重建组及匹配、五折森林与全部列/组置换。',
        '- Q3：独立A/B变换、十配置生成与分布指标、原单位缺陷和全部目标/Pareto/预算选择；不调用作者生成器/核验函数。',
        '- 独立只读核对来源：[原论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/)、[作者资料](https://zenodo.org/records/10653704)、[气味综述](https://www.mdpi.com/2304-8158/14/24/4287)。原始来源缓存不复制进审计或公开上传。'])
    (AUDIT/'report.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    dump('run_manifest.json',{k:v for k,v in result.items() if k not in ['sections','failures']})
    print(json.dumps(dict(status=status,complete_audit=full,checks=result['check_count'],failed=len(failed),seconds=result['seconds']),ensure_ascii=False),flush=True)
    if failed:raise SystemExit(1)


if __name__=='__main__':main()
````

=== B.27 code/research\_v2/build\_report.py
<b.27-coderesearch_v2build_report.py>
```
#!/usr/bin/env python3
"""Render v2 Markdown handoffs without touching paper/ or scientific outputs.

Run with the bundled Python (python-docx/lxml). PDF rendering uses the already
available system-Python Typst installation, not a replacement application server.
Paths may be overridden with --pandoc / --typst-python / --typst-packages.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
OUT = WORK / 'output/research_v2'
DEFAULT_PANDOC = '/tmp/mathorcup-pandoc-arm/pandoc-3.8.3-arm64/bin/pandoc'


def reference_docx(path):
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.oxml.ns import qn
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.1)
    sec.left_margin = sec.right_margin = Cm(2.2)
    for name in ['Normal', 'Body Text', 'First Paragraph', 'Compact']:
        try:
            style = doc.styles[name]
        except KeyError:
            continue
        style.font.name = 'Times New Roman'
        style.font.size = Pt(10.5)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '宋体')
        style.paragraph_format.line_spacing = 1.2
        style.paragraph_format.space_after = Pt(5)
    for name, size in [('Title', 18), ('Heading 1', 15), ('Heading 2', 13), ('Heading 3', 11)]:
        style = doc.styles[name]
        style.font.name = 'Times New Roman'
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '黑体')
        style.paragraph_format.keep_with_next = True
    doc.save(str(path))


def finish_docx(path, title):
    from docx import Document
    from docx.shared import Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    doc = Document(str(path))
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(8)
        if table.rows:
            repeat = OxmlElement('w:tblHeader')
            table.rows[0]._tr.get_or_add_trPr().append(repeat)
    footer = doc.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    footer._p.append(field)
    doc.core_properties.title = title
    doc.core_properties.author = ''
    doc.core_properties.last_modified_by = ''
    doc.save(str(path))


def render(source, args):
    source = source.resolve()
    if not source.is_file() or OUT.resolve() not in source.parents:
        raise ValueError('Only Markdown handoffs inside output/research_v2 may be rendered')
    text = source.read_text(encoding='utf-8')
    title = next((s[2:].strip() for s in text.splitlines() if s.startswith('# ')), source.stem)
    stem = source.with_name(source.stem + '_v2')
    reference = OUT / '报告排版参考.docx'
    reference_docx(reference)
    # Both formats consume the same in-memory source snapshot, even if a writer
    # updates the Markdown later. Final rendering is checked against its hash.
    command = [args.pandoc, '-f', 'markdown+tex_math_dollars',
               '--resource-path=' + str(source.parent), '--wrap=none']
    docx_path = stem.with_suffix('.docx')
    subprocess.run(command + ['-o', str(docx_path), '--reference-doc=' + str(reference)],
                   input=text, text=True, cwd=str(source.parent), check=True)
    finish_docx(docx_path, title)
    typst_body = subprocess.run(command + ['-t', 'typst'], cwd=str(source.parent),
                                input=text, text=True, capture_output=True, check=True).stdout
    prefix = r'''#set page(paper: "a4", margin: (x: 22mm, y: 20mm), numbering: "1", number-align: center)
#set text(font: ("Songti SC", "Times New Roman"), size: 10.5pt, lang: "zh")
#set par(justify: true, leading: 0.6em, spacing: 0.6em)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 18pt, weight: "bold")
#show heading.where(level: 2): set text(size: 14pt, weight: "bold")
#show heading.where(level: 3): set text(size: 11.5pt, weight: "bold")
#show heading: set block(above: 1.1em, below: 0.6em)
#set table(inset: 4pt, stroke: 0.35pt + rgb("bbbbbb"))
#show table: set text(size: 8pt)
#show figure: set block(breakable: false)
#set figure(gap: 0.5em, numbering: none)
#show raw.where(block: true): set text(font: ("Menlo", "Songti SC"), size: 7pt)
#let horizontalrule = line(length: 100%, stroke: 0.5pt)
#let sect = sym.inter
'''
    typfile = stem.with_suffix('.typ')
    typfile.write_text(prefix + '\n' + typst_body, encoding='utf-8')
    pdf = stem.with_suffix('.pdf')
    code = ('import json,sys,typst; from pypdf import PdfReader; '
            'typst.compile(sys.argv[1],output=sys.argv[2],root=sys.argv[3],'
            'font_paths=["/System/Library/Fonts","/System/Library/Fonts/Supplemental"]); '
            'r=PdfReader(sys.argv[2]); '
            'print(json.dumps({"pdf_pages":len(r.pages),"nonempty_pages":sum(bool(p.extract_text()) for p in r.pages)}))')
    env = os.environ.copy()
    env['PYTHONPATH'] = args.typst_packages
    result = subprocess.run([args.typst_python, '-c', code, str(typfile), str(pdf), str(WORK.parent)],
                            env=env, text=True, capture_output=True, check=True)
    checks = json.loads(result.stdout.strip().splitlines()[-1])
    checks.update(source=str(source.relative_to(WORK)),
                  source_sha256=__import__('hashlib').sha256(text.encode('utf-8')).hexdigest(),
                  renderer_sha256=__import__('hashlib').sha256(Path(__file__).read_bytes()).hexdigest(),
                  docx=str(docx_path.relative_to(WORK)),
                  pdf=str(pdf.relative_to(WORK)), official_submission=False,
                  note='Research handoff, not the teammate manuscript or a signed/submitted competition paper.')
    stem.with_suffix('.render_checks.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(checks, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', nargs='*')
    parser.add_argument('--pandoc', default=os.environ.get('PANDOC', DEFAULT_PANDOC))
    parser.add_argument('--typst-python', default='/usr/bin/python3')
    parser.add_argument('--typst-packages', default='/tmp/mathorcup-render-deps')
    args = parser.parse_args()
    sources = [Path(p) for p in args.sources] or [OUT / '研究升级报告.md', OUT / '论文增补稿.md']
    for source in sources:
        render(source, args)


if __name__ == '__main__':
    main()
```

=== B.28 code/research\_v2/evidence\_audit.py
<b.28-coderesearch_v2evidence_audit.py>
```
#!/usr/bin/python3
"""Reproducible read-only source/attachment audit (Python 3.9).
AI-assisted: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
Run: /usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_audit.py
Network: none. Public sources are acquired separately by evidence_fetch.py.
Only output/research_v2/evidence/ is written. Nothing is imputed or repaired.
"""
import datetime as dt
import hashlib
import json
import platform
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import openpyxl
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from lxml import html

TRACK = Path(__file__).resolve().parents[2]
ROOT = TRACK.parent
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
OUT = TRACK / 'output/research_v2/evidence'
PUBLIC = OUT / 'public'
PUB_XLSX = PUBLIC / 'Supplemental Files and Figure source files.xlsx'
ARTICLE = 'https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/'
ZENODO = 'https://zenodo.org/records/10653704'
PUB_URL = 'https://zenodo.org/api/records/10653704/files/Supplemental%20Files%20and%20Figure%20source%20files.xlsx/content'
DATE = '2026-10-23'
META = ['beer', 'beer_id', 'tasting_category_fine']
SUMS = ['esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum']
DEFECTS = ['DMS', 'X2.3.butanedione', 'X4VG', 'X.E..2.nonenal', 'acetaldehyde', 'DES', 'H2S', 'MeSH', 'SO2.mg.L.']
TOL = 5e-8  # stricter than published decimal precision; not a calibration tolerance


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return clean(obj.tolist())
    if isinstance(obj, np.generic):
        return clean(obj.item())
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    if isinstance(obj, Path):
        return str(obj.relative_to(ROOT))
    return obj


def js(name, obj):
    (OUT / name).write_text(json.dumps(clean(obj), ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def csv(name, rows, columns=None):
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows, columns=columns)
    frame.to_csv(OUT / name, index=False)
    return frame


def protected():
    # Input and v1/paper fingerprints are checked before/after THIS script run.
    # This is not a substitute for the Lead's pre-session baseline manifest.
    files = list(DATA.glob('*'))
    for base in [TRACK / 'paper', TRACK / 'code', TRACK / 'output']:
        for p in base.rglob('*'):
            if not p.is_file() or 'research_v2' in p.parts or '__pycache__' in p.parts:
                continue
            files.append(p)
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(files) if p.is_file()}


def inspect_public(a, y, forum, cal):
    wb = load_workbook(PUB_XLSX, read_only=True, data_only=False)
    inventory = []
    keyword_hits = []
    needles = re.compile(r'raw.sensory|taster|standard.deviation|mean.center|limit.of.detection|\bLOD\b|\bLOQ\b', re.I)
    for sheet in wb:
        formulas = []
        hits = []
        for row in sheet:
            for cell in row:
                value = cell.value
                if cell.data_type == 'f':
                    formulas.append({'cell': cell.coordinate, 'formula': value})
                if isinstance(value, str) and needles.search(value):
                    hits.append({'sheet': sheet.title, 'cell': cell.coordinate, 'text': value})
        # Only counts for public validation subjects; no personal/browser/IP values exported.
        inventory.append({'sheet': sheet.title, 'rows_including_header': sheet.max_row, 'columns': sheet.max_column,
                          'formula_count': len(formulas), 'header': [str(c.value) if c.value is not None else '' for c in sheet[1]],
                          'matching_keyword_cells': len(hits)})
        keyword_hits.extend(h for h in hits if not h['sheet'].startswith('Validation Results'))
    csv('public_workbook_inventory.csv', inventory)
    js('public_raw_anchor_search.json', {'scope': 'Every sheet/header/text cell/formula in the downloaded author workbook, selected author data-handling Rmd files, article Methods. Not a universal nonexistence claim.',
                                       'date': DATE, 'keyword_hits_excluding_validation_person_metadata': keyword_hits,
                                       'raw_250_panel_file_located': False,
                                       'referenced_but_not_in_zenodo_file_list': ['Raw_Sensory_data_Trained_panel.csv', 'Mapping_ColumnNames_short.csv'],
                                       'raw_reference_locator': 'Sensory data quality control - ANOVA on repeated samples.Rmd:22-26',
                                       'validation_results_boundary': 'Validation Results 1-3 are separate spiking/validation experiments with 8 named targets, not an identified 250 x 50 original panel-score table.'})
    align = []
    id_rows = []
    for i, local in [(1, a), (4, y), (7, forum)]:
        source = pd.read_excel(PUB_XLSX, sheet_name='Supplementary File S%d' % i)
        values = local.columns[3:]
        xx = local.set_index('beer'); yy = source.set_index('beer').reindex(xx.index)
        err = np.abs(xx[values].to_numpy(float) - yy[values].to_numpy(float))
        ids = xx.beer_id != yy.beer_id
        align.append({'local': '%d.csv' % i, 'public_sheet': 'Supplementary File S%d' % i, 'rows': len(local),
                      'same_columns': list(local.columns) == list(source.columns), 'same_beer_order': local.beer.tolist() == source.beer.tolist(),
                      'style_equal': bool((xx.tasting_category_fine == yy.tasting_category_fine).all()),
                      'feature_max_abs_difference': float(np.nanmax(err)), 'same_feature_missing_mask': bool(xx[values].isna().equals(yy[values].isna())),
                      'beer_id_mismatches': int(ids.sum()), 'local_beer_id_unique': int(local.beer_id.nunique()),
                      'public_beer_id_unique': int(source.beer_id.nunique()), 'is_new_external_dataset': False,
                      'source_url': PUB_URL, 'retrieval_date': DATE})
        for beer in xx.index[ids]:
            id_rows.append({'local': '%d.csv' % i, 'beer': int(beer), 'local_beer_id': format(xx.loc[beer, 'beer_id'], '.0f'),
                            'public_beer_id': format(yy.loc[beer, 'beer_id'], '.0f'), 'join_policy': 'beer_only; beer_id is metadata, not a safe key'})
    csv('public_attachment_alignment.csv', align)
    csv('identifier_disagreements.csv', id_rows)
    # Existing 8.xlsx is also a subset of the author source, not an independent measurement.
    public_cal = pd.read_excel(PUB_XLSX, sheet_name='Calibrated chemical dataset').set_index('beer').reindex(cal.index)
    ce = np.abs(cal.iloc[:, 2:].to_numpy(float) - public_cal.iloc[:, 2:].to_numpy(float))
    js('calibration_public_alignment.json', {'same_columns': list(cal.columns) == list(public_cal.columns),
                                           'same_numeric_missing_mask': bool(cal.iloc[:, 2:].isna().equals(public_cal.iloc[:, 2:].isna())),
                                           'max_abs_difference': float(np.nanmax(ce)), 'new_external_dataset': False})
    return align


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    before = protected()
    original = {p.name: sha(p) for p in DATA.glob('*') if p.is_file()}
    audit_old = json.loads((TRACK / 'output/audit/attachment_evidence.json').read_text(encoding='utf-8'))
    legacy_equal = {k: original[k] == v['sha256'] for k, v in audit_old.items() if k in original}
    a = pd.read_csv(DATA / '1.csv')
    y = pd.read_csv(DATA / '4.csv')
    forum = pd.read_csv(DATA / '7.csv')
    features = list(a.columns[3:]); targets = list(y.columns[3:])
    aa = a.set_index('beer')
    cal = pd.read_excel(DATA / '8.xlsx', sheet_name='Calibrated chemical dataset').set_index('beer').reindex(aa.index)
    ref = pd.read_excel(DATA / '8.xlsx', sheet_name='Sensory thresholds')
    ref['source_excel_row'] = np.arange(2, len(ref) + 2)
    assert ref.field_name_R.is_unique
    ref_index = ref.set_index('field_name_R')
    names = pd.read_excel(DATA / '8.xlsx', sheet_name='Sensory names')
    names['source_excel_row'] = np.arange(2, len(names) + 2)
    names = names[names.dataset == 'Trained panel']
    csv('sensory_dictionary_50.csv', names)
    public_align = inspect_public(a, y, forum, cal)
    raw_table = pd.read_excel(PUB_XLSX, sheet_name='Supplementary Table S1').fillna('')
    raw_table.columns = [str(c).strip() for c in raw_table.columns]
    raw_table['name_key'] = raw_table['Compound'].astype(str).str.strip().str.lower()
    assay = raw_table.drop_duplicates('name_key').set_index('name_key')
    dictionary = []; transforms = []; anomalies = []; cal_mismatch = []
    log_cols = features[:37]
    assert len(log_cols) == 37 and log_cols[-1] == 'kcalperc'
    for pos, c in enumerate(features, 1):
        x = aa[c].astype(float)
        meta = ref_index.loc[c]
        unit = meta['unit'] if pd.notna(meta['unit']) else 'unknown/not stated'
        role = 'calculated_attribute' if c in SUMS + ['kcalperc'] else 'measured_chemical_or_physicochemical_property'
        mode = 'log10_calibrated_positive_pairs' if c in log_cols else ('calibrated_native_with_pairwise_disagreements' if c in cal else 'native_stored_scale_unresolved')
        d = {'feature_index_1_based': pos, 'csv_column_1_based': pos + 3, 'field': c,
             'chemical_name': meta['chemical_name'], 'field_name_python': meta['field_name_python'], 'role': role,
             'origin': meta['origin_paper'], 'calibrated_flag': meta['calibrated'], 'declared_physical_unit': unit,
             'stored_scale': mode, 'physical_conversion_rule': '10**x; positive substitute at censored/nonpositive source values' if c in log_cols else ('identity on primary 1.csv; do not replace with 8.xlsx' if c in cal else 'no physical-unit inverse certified'),
             'missing_count': int(x.isna().sum()), 'missing_fraction': float(x.isna().mean()), 'finite_count': int(np.isfinite(x).sum()),
             'stored_min': float(x.min()), 'stored_q1': float(x.quantile(.25)), 'stored_median': float(x.median()), 'stored_q3': float(x.quantile(.75)), 'stored_max': float(x.max()),
             'stored_unique_count': int(x.nunique()), 'stored_mode': float(x.mode().iloc[0]), 'stored_mode_count': int(x.value_counts().iloc[0]),
             'threshold_mean': meta['threshold_mean'], 'threshold_median': meta['threshold_median'],
             'threshold_is_safety_limit': False, 'lod_or_loq': 'unknown; threshold != analytical LOD/LOQ',
             'metadata_locator': '8.xlsx / Sensory thresholds / row %d' % int(meta.source_excel_row),
             'public_metadata_locator': 'Sensory thresholds!A%d:K%d' % (meta.source_excel_row, meta.source_excel_row),
             'public_url': PUB_URL, 'retrieval_date': DATE}
        name_key = str(meta['chemical_name']).strip().lower()
        if name_key in assay.index:
            r = assay.loc[name_key]
            d.update(compound_class=r['Compound class'], detection_method=r['Method of detection'],
                     detection_method_evidence='Public workbook / Supplementary Table S1 / exact stripped compound-name match')
        else:
            d.update(compound_class='unknown/unmatched', detection_method='unknown/unmatched', detection_method_evidence='No fuzzy-name inference')
        for beer in x.index[x.isna()]:
            anomalies.append({'issue': 'missing_primary', 'beer': int(beer), 'field': c, 'primary_value': None, 'reference_value': None,
                              'action': 'retain; train-fold-only imputation; source truth unknown'})
        q1, q3 = x.quantile([.25, .75]); iqr = q3 - q1
        if iqr > 0:
            for beer in x.index[(x < q1 - 3 * iqr) | (x > q3 + 3 * iqr)]:
                anomalies.append({'issue': 'stored_scale_outer_fence_3IQR_descriptive', 'beer': int(beer), 'field': c,
                                  'primary_value': float(x.loc[beer]), 'reference_value': None,
                                  'action': 'review only; not a chemical validity test; do not delete to improve metrics'})
        if c in cal:
            z = cal[c].astype(float)
            valid = x.notna() & z.notna(); positive = valid & (z > 0)
            logerr = np.abs(x[positive] - np.log10(z[positive]))
            rawerr = np.abs(x[valid] - z[valid])
            expected = np.log10(z.where(z > 0)) if c in log_cols else z
            discrepancy = valid & z.gt(0) & ((x - expected).abs() > TOL)
            row = {'field': c, 'scale_policy': mode, 'valid_pairs': int(valid.sum()), 'positive_pairs': int(positive.sum()),
                   'positive_log10_max_abs_error': float(logerr.max()), 'native_max_abs_error': float(rawerr.max()),
                   'native_close_fraction': float((rawerr <= TOL).mean()), 'calibrated_zero_count': int(z.eq(0).sum()),
                   'calibrated_negative_count': int(z.lt(0).sum()), 'calibrated_missing_count': int(z.isna().sum()),
                   'positive_pair_disagreements_under_policy': int(discrepancy.sum()), 'tolerance': TOL,
                   'source': '1.csv joined to 8.xlsx / Calibrated chemical dataset by beer'}
            transforms.append(row)
            d.update({k: row[k] for k in ['positive_pairs', 'calibrated_zero_count', 'calibrated_negative_count', 'positive_pair_disagreements_under_policy']})
            for beer in z.index[z.le(0) | (z.isna() & x.notna())]:
                anomalies.append({'issue': 'calibration_nonpositive_or_missing', 'beer': int(beer), 'field': c,
                                  'primary_value': float(x.loc[beer]) if pd.notna(x.loc[beer]) else None,
                                  'reference_value': float(z.loc[beer]) if pd.notna(z.loc[beer]) else None,
                                  'action': 'not a measured positive concentration; do not infer analytical LOD or reverse censoring'})
            for beer in x.index[discrepancy]:
                cal_mismatch.append({'beer': int(beer), 'field': c, 'primary_value': x.loc[beer], 'reference_value': z.loc[beer],
                                     'policy': mode, 'action': 'use immutable 1.csv as primary; retain discrepancy; no silent correction'})
        dictionary.append(d)
    dictionary = csv('chemical_dictionary_231.csv', dictionary)
    tf = csv('transform_evidence_70.csv', transforms)
    af = csv('anomaly_review_queue.csv', anomalies)
    cm = csv('calibration_disagreements.csv', cal_mismatch)
    csv('missingness_231.csv', dictionary[['field', 'missing_count', 'missing_fraction']])
    # Explicit local sample alignment and collision audit, independent of row order.
    sample = aa[META[1:]].copy()
    local_checks = []
    for label, frame in [('4.csv', y), ('7.csv', forum), ('8.xlsx / calibrated', cal.reset_index())]:
        x = frame.set_index('beer').reindex(aa.index)
        local_checks.append({'table': label, 'rows': len(frame), 'beer_unique': bool(frame.beer.is_unique),
                             'same_beer_set': set(frame.beer) == set(a.beer), 'same_beer_order': frame.beer.tolist() == a.beer.tolist(),
                             'style_mismatches': int((x.tasting_category_fine != aa.tasting_category_fine).sum()),
                             'beer_id_mismatches_against_1': int((x.beer_id != aa.beer_id).sum()), 'beer_id_unique': int(frame.beer_id.nunique())})
        sample[label + '_beer_id'] = x.beer_id.map(lambda v: format(v, '.0f'))
        sample[label + '_style'] = x.tasting_category_fine
    sample['beer_id'] = sample.beer_id.map(lambda v: format(v, '.0f'))
    csv('sample_alignment_250.csv', sample.reset_index())
    csv('sample_alignment_summary.csv', local_checks)
    csv('style_counts.csv', a.groupby('tasting_category_fine').size().rename('count').reset_index())
    # No score recalculation: examine cached values and all referenced selection cells.
    w = load_workbook(DATA / '3.xlsx', data_only=False)
    wc = load_workbook(DATA / '3.xlsx', data_only=True)
    card_rows = []; card_references = []
    for s in w.sheetnames:
        if s == 'summary':
            continue
        marked = set()
        for row in w[s]:
            for cell in row:
                if cell.data_type != 'f':
                    continue
                for coordinate in re.findall(r'ISBLANK\(([A-Z]+\d+)\)', cell.value):
                    if w[s][coordinate].value is not None:
                        marked.add(coordinate)
        card_rows.append({'sheet': s, 'displayed_beer_number': w[s]['S3'].value, 'nonempty_score_selections': len(marked),
                          'original_250_sample_mapping': 'unverified; displayed form number is not proof of original sample identity'})
    for row in w['summary'].iter_rows(min_row=2):
        for cell in row[1:51]:
            card_references.append({'cell': cell.coordinate, 'target_card_label': w['summary'].cell(1, cell.column).value,
                                    'formula': cell.value, 'cached_value': wc['summary'][cell.coordinate].value})
    csv('scoring_card_checks.csv', card_rows)
    cardrefs = csv('scoring_card_references.csv', card_references)
    yd = y[targets]
    csv('target_distribution_50.csv', [{'target': c, 'mean': yd[c].mean(), 'sd_population': yd[c].std(ddof=0), 'min': yd[c].min(), 'max': yd[c].max(), 'missing': int(yd[c].isna().sum())} for c in targets])
    # Nine pre-existing protected chemical endpoints: explicit units, missing threshold stays NA.
    defects = []
    for c in DEFECTS:
        r = ref_index.loc[c]
        defects.append({'field': c, 'unit': r.unit, 'stored_scale': 'log10' if c in log_cols else 'identity_native',
                        'concentration_rule': '10**x (positive substitute possible)' if c in log_cols else 'x; source missing remains unknown',
                        'threshold_mean': r.threshold_mean, 'threshold_median': r.threshold_median,
                        'missing_primary': int(aa[c].isna().sum()), 'calibration_zero_count': int(cal[c].eq(0).sum()),
                        'threshold_interpretation': 'sensory detection literature reference, not universal acceptability or safety limit',
                        'source_url': PUB_URL, 'locator': 'Sensory thresholds!A%d:K%d' % (r.source_excel_row, r.source_excel_row), 'date': DATE})
    csv('protected_defect_units_thresholds.csv', defects)
    ratio_rows = []
    for left, right in [('ethyl_hexanoate', 'ethyl_octanoate'), ('ethyl_acetate', 'isopentyl_acetate'), ('isoamyl_alcohol', 'isobutanol')]:
        ratio_rows.append({'left': left, 'right': right, 'left_unit': ref_index.loc[left, 'unit'], 'right_unit': ref_index.loc[right, 'unit'],
                           'both_log10': left in log_cols and right in log_cols,
                           'same_declared_unit': ref_index.loc[left, 'unit'] == ref_index.loc[right, 'unit'],
                           'feature_definition': left + ' - ' + right, 'interpretation': 'log10 concentration ratio on positive calibrated pairs; censored values use substitutes',
                           'source_url': PUB_URL, 'locator': 'Sensory thresholds + calibrated dataset; empirical paired log10 audit', 'date': DATE})
    csv('q1_log_ratio_gate.csv', ratio_rows)
    # Source-backed calculated-property label is not a verified numerical composition identity.
    aggregates = []
    for c in ['kcalperc'] + SUMS:
        aggregates.append({'field': c, 'is_calculated_attribute': True, 'formula_verified': False,
                           'components': None, 'weights': None, 'composition_unit': None,
                           'stored_scale_evidence': 'log10_calibrated_positive_pairs' if c == 'kcalperc' else 'native_stored_scale_unresolved',
                           'source_url': ARTICLE + '#Sec3', 'locator': 'Results: five attributes calculated from individually measured compounds', 'date': DATE,
                           'search_scope': 'Article Methods/Results, all author workbook formulas/text, two figure Rmd files and sensory QC Rmd, Zenodo manifest',
                           'permitted_claim': 'calculated/composite label only; no hard composition equality, no fitted weights called known formula'})
    csv('aggregate_formula_gate.csv', aggregates)
    # Preserve article text with section identifiers for precise, locally auditable quotations.
    tree = html.fromstring((PUBLIC / 'article_PMC10966102.html').read_bytes())
    sections = []
    for elem in tree.xpath('//section[@id]'):
        sid = elem.get('id')
        if sid and re.match(r'^Sec\d+$', sid):
            title = ' '.join(elem.xpath('./h2/text()|./h3/text()|./h4/text()|./h5/text()'))
            sections.append({'id': sid, 'heading': title, 'text': ' '.join(elem.text_content().split())})
    js('article_sections.json', sections)
    checks = {
        'python_3_9_compatible_runtime': sys.version_info[:2] == (3, 9),
        'dictionary_exact_231_unique_fields': len(dictionary) == 231 and dictionary.field.is_unique and dictionary.field.tolist() == features,
        '50_trained_panel_semantic_targets': len(names) == 50 and set(names.R_name) == set(targets),
        'all_input_hashes_match_v1_audit': all(legacy_equal.values()),
        'all_37_positive_pair_log10_errors_below_tolerance': bool((tf.iloc[:37].positive_log10_max_abs_error < TOL).all()),
        'all_public_feature_tables_match_to_tolerance': all(v['feature_max_abs_difference'] < TOL and v['same_feature_missing_mask'] for v in public_align),
        'all_local_tables_join_by_unique_beer_and_matching_style': all(v['beer_unique'] and v['same_beer_set'] and v['style_mismatches'] == 0 for v in local_checks),
        'all_12_cards_have_no_score_selection': len(card_rows) == 12 and all(r['nonempty_score_selections'] == 0 for r in card_rows),
        'all_600_cached_card_scores_are_zero_not_raw_truth': len(cardrefs) == 600 and cardrefs.cached_value.eq(0).all(),
        'q1_ratio_units_verified': all(r['same_declared_unit'] and r['both_log10'] for r in ratio_rows),
    }
    gate = {
        'original_0_6_identified': False, 'original_score_output': None,
        'processed_sensory_training_permitted': True, 'proxy_0_6_permitted_if_explicit': True,
        'external_validation_new_sample_claim_permitted': False,
        'original_data_processing': 'Original paper: mean-center and SD-scale per taster; average across panelists; participation varies. Not a single beer-level/attribute-level z inverse.',
        'necessary_missing_information': ['per-taster original scores or identified raw anchors', 'taster/attribute normalization domain and ddof/parameters', 'beer-session-taster mapping, exclusions and aggregation weights', 'confirmed 50 target spelling/formula corrections'],
        'raw_score_search_result': 'Not located within the finite sources inspected; not a claim that no public raw scores exist anywhere.',
        'aggregate_hard_equalities_permitted': False,
        'stale_hops_chemical_nonincrease_verifiable': False,
        'stale_hops_reason': 'Sensory attribute; no one-to-one chemical concentration/threshold established in the inspected sources.',
        'all_unknown_lod_and_thresholds_remain_null': True,
        'checks': clean(checks)}
    js('score_identification_gate.json', gate)
    after = protected()
    assert before == after, 'Protected v1/paper/attachments changed during audit execution'
    checks['protected_files_unchanged_during_run'] = before == after
    js('checks.json', checks)
    source_manifest = json.loads((PUBLIC / 'download_manifest.json').read_text(encoding='utf-8'))
    manifest = {'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'python_executable': sys.executable,
                'python_version': platform.python_version(), 'platform': platform.platform(),
                'packages': {'numpy': np.__version__, 'pandas': pd.__version__, 'openpyxl': openpyxl.__version__},
                'command': '/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_audit.py',
                'network_in_audit': 'none', 'fetch_network': 'known public GET URLs only, no attachment upload',
                'source_files': source_manifest, 'attachment_hashes': original, 'legacy_attachment_hash_checks': legacy_equal,
                'protected_files_before': before, 'protected_files_unchanged_during_run': before == after,
                'code_sha256': {str(p.relative_to(ROOT)): sha(p) for p in Path(__file__).parent.glob('evidence*.py')},
                'summary': {'n': len(a), 'p': len(features), 'q': len(targets), 'chemical_missing_cells': int(aa[features].isna().sum().sum()),
                            'transform_groups': {'verified_log10_positive_pairs': 37, 'additional_calibrated_native_with_disagreements': len(tf) - 37, 'remaining_native_unresolved': len(features) - len(tf)},
                            'calibration_pair_disagreements': len(cm), 'anomaly_review_rows': len(af), 'checks_all_passed': all(bool(v) for v in checks.values())}}
    js('run_manifest.json', manifest)
    print(json.dumps(clean({'checks': checks, 'summary': manifest['summary'], 'public_alignment': public_align, 'local_alignment': local_checks}), ensure_ascii=False, indent=2))
    assert all(bool(v) for v in checks.values()), 'One or more evidence checks failed'


if __name__ == '__main__':
    main()
```

=== B.29 code/research\_v2/evidence\_extra\_audit.py
<b.29-coderesearch_v2evidence_extra_audit.py>
```
#!/usr/bin/python3
"""Offline finite follow-up source audit, Python 3.9.
Writes only evidence/additional_search/. Never executes original-author programs.
No updates to accepted scoring/ratio/aggregate gates or the frozen protocol.
"""
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from pypdf import PdfReader

TRACK = Path(__file__).resolve().parents[2]
ROOT = TRACK.parent
BASE = TRACK / 'output/research_v2/evidence'
OUT = BASE / 'additional_search'
PUBLIC = OUT / 'public'
DATE = '2026-10-23'
SUMS = ['esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum', 'kcalperc']


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def js(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')


def frozen_hashes():
    files = [TRACK / 'code/research_v2/protocol.json'] + [p for p in BASE.iterdir() if p.is_file()]
    return {str(p.relative_to(ROOT)): sha(p) for p in files}


def scan_workbook(path):
    wb = load_workbook(path, read_only=True, data_only=False)
    inventory = []
    formulas = []
    for sheet in wb:
        score_parameter_hits = []
        aggregate_mentions = []
        formula_count = 0
        for row in sheet:
            for cell in row:
                v = cell.value
                if cell.data_type == 'f':
                    formula_count += 1
                    formulas.append({'sheet': sheet.title, 'cell': cell.coordinate, 'formula': v})
                if isinstance(v, str):
                    if re.search(r'Raw_Sensory|standard.deviation|mean.center|normalization|per.taster|scale.factor', v, re.I):
                        score_parameter_hits.append({'cell': cell.coordinate, 'text': v})
                    if v in SUMS:
                        aggregate_mentions.append(cell.coordinate)
        inventory.append({'file': path.name, 'sheet': sheet.title, 'rows_including_header': sheet.max_row, 'columns': sheet.max_column,
                          'formula_count': formula_count,
                          'header': [str(v) if v is not None else '' for v in next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), ())],
                          'score_parameter_keyword_hits': score_parameter_hits, 'aggregate_name_cells': aggregate_mentions,
                          'date': DATE})
    return inventory, formulas


def main():
    before = frozen_hashes()
    downloads = json.loads((OUT / 'download_manifest.json').read_text(encoding='utf-8'))
    source_by_path = {str(ROOT / r['file']): r['url'] for r in downloads if r.get('success') and r.get('file')}
    source = PUBLIC / '41467_2024_46346_MOESM12_ESM.xlsx'
    card = PUBLIC / '41467_2024_46346_MOESM6_ESM.xlsx'
    inventories = []; formula_groups = {}
    for path in [source, card]:
        inventory, formulas = scan_workbook(path)
        inventories.extend(inventory); formula_groups[path.name] = formulas
    js('publisher_workbook_inventory.json', inventories)
    js('publisher_workbook_formulas.json', formula_groups)
    # Core numerical sheets: compare publisher Source Data to task1 author source.
    previous = BASE / 'public/Supplemental Files and Figure source files.xlsx'
    sw = load_workbook(source, read_only=True); pw = load_workbook(previous, read_only=True)
    source_sheets, previous_sheets = set(sw.sheetnames), set(pw.sheetnames)
    comparisons = []
    for name in ['Supplementary File S1', 'Supplementary File S4', 'Supplementary File S7', 'Calibrated chemical dataset']:
        left = pd.read_excel(source, sheet_name=name).set_index('beer')
        right = pd.read_excel(previous, sheet_name=name).set_index('beer').reindex(left.index)
        nums = list(left.select_dtypes('number').columns)
        err = np.abs(left[nums].to_numpy(float) - right[nums].to_numpy(float))
        comparisons.append({'sheet': name, 'shape_without_beer_key': list(left.shape), 'same_columns': list(left.columns) == list(right.columns),
                            'same_numeric_missing_mask': left[nums].isna().equals(right[nums].isna()),
                            'max_numeric_abs_difference': float(np.nanmax(err)),
                            'same_styles': bool((left.tasting_category_fine == right.tasting_category_fine).all()),
                            'source_url': source_by_path[str(source)], 'date': DATE})
    new_sheets = sorted(source_sheets - previous_sheets)
    novel_schema = {}
    for name in new_sheets:
        frame = pd.read_excel(source, sheet_name=name)
        novel_schema[name] = {'shape': list(frame.shape), 'columns': list(frame.columns),
                              'interpretation': 'Figure 5B aggregated plot proportions/p-values; not individual 250-beer x 50-target original scores' if name == 'Figure 5B data for plot' else 'manual review required'}
    js('publisher_vs_author_source.json', {'publisher_source_sha256': sha(source), 'author_source_sha256': sha(previous),
                                         'same_file_bytes': sha(source) == sha(previous), 'publisher_sheets': len(source_sheets), 'author_sheets': len(previous_sheets),
                                         'new_publisher_sheets': new_sheets, 'new_sheet_schemas': novel_schema,
                                         'author_only_sheets': sorted(previous_sheets - source_sheets), 'core_comparisons': comparisons})
    # Scorecard is checked only to test for a new anchor; no reinterpretation of task1 gates.
    w = load_workbook(card, data_only=False)
    cached = load_workbook(card, data_only=True)
    selections = []
    for name in w.sheetnames:
        if name == 'summary':
            continue
        marked = set()
        for row in w[name]:
            for cell in row:
                if cell.data_type == 'f':
                    for coordinate in re.findall(r'ISBLANK\(([A-Z]+\d+)\)', cell.value):
                        if w[name][coordinate].value is not None:
                            marked.add(coordinate)
        selections.append({'sheet': name, 'nonempty_formula_referenced_score_choices': len(marked)})
    cached_scores = [cell.value for row in cached['summary'].iter_rows(min_row=2) for cell in row[1:51]]
    js('publisher_scorecard_anchor_check.json', {'source_url': source_by_path[str(card)], 'date': DATE, 'same_bytes_as_official_3': sha(card) == sha(ROOT / '题目/初赛赛题/赛道A/附件/3.xlsx'),
                                               'sheets': selections, 'cached_score_count': len(cached_scores), 'all_cached_scores_zero': all(v == 0 for v in cached_scores),
                                               'new_raw_anchor': False})
    # Only original-author data paths and relevant expressions are extracted.
    code_hits = []; data_paths = []; assign_hits = []
    for r in downloads:
        if not r.get('success') or not r.get('file'):
            continue
        path = ROOT / r['file']
        if path.suffix not in ['.Rmd', '.py', '.ipynb', '.txt']:
            continue
        text = path.read_text(encoding='utf-8-sig')
        if path.suffix == '.ipynb':
            notebook = json.loads(text)
            blocks = [('cell %d' % i, ''.join(c.get('source', []))) for i, c in enumerate(notebook.get('cells', []), 1)]
        else:
            blocks = [('file', text)]
        for block, content in blocks:
            for line_number, line in enumerate(content.splitlines(), 1):
                locator = '%s / %s / line %d' % (path.name, block, line_number)
                if re.search(r'read[_.](csv|excel|xlsx)|read_csv|Raw_Sensory|setwd\(|os.chdir|StandardScaler|scaler_Y|taster|esters_sum|acids_sum|sulfur_sum|aroma_hops_sum|kcalperc', line, re.I):
                    code_hits.append({'locator': locator, 'line': line, 'source_url': r['url'], 'date': DATE})
                if re.search(r'read[_.](csv|excel|xlsx)|read_csv|Raw_Sensory', line, re.I):
                    data_paths.append({'locator': locator, 'line': line, 'source_url': r['url'], 'date': DATE})
                if re.search(r'(?:' + '|'.join(SUMS) + r')\s*[\"\']?\s*(?:<-|=)(?!=)', line):
                    assign_hits.append({'locator': locator, 'line': line, 'source_url': r['url'], 'date': DATE})
    js('author_data_paths.json', data_paths)
    js('author_processing_keyword_hits.json', code_hits)
    js('author_aggregate_assignment_candidates.json', assign_hits)
    pdf_inventory = []; pdf_hits = []
    terms = re.compile(r'taster|standardiz|normali[sz]|raw data|caloric|total est|total acid|sulfur_sum|kcalperc|formula|log.trans|z.score|scal(?:e|ed|ing)', re.I)
    for path in sorted(PUBLIC.glob('*.pdf')):
        page_file = PUBLIC / (path.stem + '_pages.json')
        if page_file.is_file():
            pages = json.loads(page_file.read_text(encoding='utf-8'))
        else:
            pages = [{'page': i, 'text': p.extract_text() or ''} for i, p in enumerate(PdfReader(path).pages, 1)]
            page_file.write_text(json.dumps(pages, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        pdf_inventory.append({'file': path.name, 'pages': len(pages), 'extracted_text_characters': sum(len(p['text']) for p in pages), 'source_url': source_by_path[str(path)], 'date': DATE})
        for page in pages:
            for match in terms.finditer(page['text']):
                pdf_hits.append({'file': path.name, 'page': page['page'], 'term': match.group(),
                                 'context': page['text'][max(0, match.start() - 150):min(len(page['text']), match.end() + 300)],
                                 'source_url': source_by_path[str(path)], 'date': DATE})
    js('pdf_inventory.json', pdf_inventory)
    js('pdf_processing_keyword_hits.json', pdf_hits)
    after = frozen_hashes()
    checks = {'offline_audit_no_network': True, 'accepted_task1_artifacts_and_protocol_unchanged': before == after,
              'all_bounded_source_assets_readable': all(r['success'] for r in downloads),
              'publisher_four_core_sheets_match_author_data': all(r['same_columns'] and r['same_numeric_missing_mask'] and r['same_styles'] and r['max_numeric_abs_difference'] < 5e-8 for r in comparisons),
              'publisher_scorecard_has_12_blank_cards_and_600_zero_caches': len(selections) == 12 and all(r['nonempty_formula_referenced_score_choices'] == 0 for r in selections) and len(cached_scores) == 600 and all(v == 0 for v in cached_scores)}
    result = {'date': DATE, 'command': '/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_extra_audit.py', 'python_executable': sys.executable, 'python_version': sys.version,
              'new_original_score_anchor_identified': False, 'new_taster_normalization_parameters_identified': False, 'new_verified_aggregate_formula_identified': False,
              'gate_update_required': False, 'conclusion_scope': 'Finite publisher Source Data + six selected supplement/source assets, all public original-author text/code, and two records returned by linked Zenodo version API. Not a universal nonexistence claim.',
              'checks': checks, 'protected_hashes_before': before, 'protected_hashes_after': after,
              'download_count': len(downloads), 'code_sha256': {str(p.relative_to(ROOT)): sha(p) for p in Path(__file__).parent.glob('evidence_extra*.py')}}
    js('extra_run_manifest.json', result)
    print(json.dumps({'checks': checks, 'new_publisher_sheets': new_sheets, 'core_comparisons': comparisons,
                      'pdf_pages': {p['file']: p['pages'] for p in pdf_inventory}, 'author_data_path_hits': len(data_paths), 'aggregate_assignment_candidates': assign_hits}, ensure_ascii=False, indent=2))
    assert all(checks.values())


if __name__ == '__main__':
    main()
```

=== B.30 code/research\_v2/evidence\_extra\_fetch.py
<b.30-coderesearch_v2evidence_extra_fetch.py>
```
#!/usr/bin/python3
"""Bounded additional original-source search, Python 3.9; public GET only.
All writes: output/research_v2/evidence/additional_search/. No private data sent.
Does not rerun task1, alter accepted gates, or execute author code/pickle files.
"""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.request
from urllib.parse import urljoin
from lxml import html

TRACK = Path(__file__).resolve().parents[2]
ROOT = TRACK.parent
BASE = TRACK / 'output/research_v2/evidence'
OUT = BASE / 'additional_search'
CACHE = OUT / 'public'
NATURE = 'https://www.nature.com/articles/s41467-024-46346-0'
VERSIONS = 'https://zenodo.org/api/records/10653704/versions'


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--proxy', default='http://127.0.0.1:7897')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    records = []

    def fetch(item):
        url, name, md5_expected, cache_path = item
        target = CACHE / name
        record = {'url': url, 'retrieval_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'file': str(target.relative_to(ROOT)), 'expected_md5': md5_expected}
        try:
            if cache_path is not None and Path(cache_path).is_file():
                target = Path(cache_path)
                data = target.read_bytes()
                record.update(file=str(target.relative_to(ROOT)), mode='reuse_task1_public_cache_read_only')
            elif target.is_file():
                data = target.read_bytes(); record['mode'] = 'reuse_additional_cache'
            else:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http': args.proxy, 'https': args.proxy}))
                req = urllib.request.Request(url, headers={'User-Agent': 'OriginalBeerEvidence/1.0 (read-only source audit)'})
                with opener.open(req, timeout=90) as response:
                    data = response.read()
                    record.update(status=response.status, final_url=response.url, content_type=response.headers.get('Content-Type'))
                target.write_bytes(data); record['mode'] = 'public_GET'
            md5 = hashlib.md5(data).hexdigest()
            record.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), md5=md5)
            if md5_expected and md5 != md5_expected.split(':')[-1]:
                raise ValueError('Checksum mismatch')
            if name.endswith('.pdf') and not data.startswith(b'%PDF'):
                raise ValueError('Expected PDF; response is not a PDF')
            if name.endswith('.xlsx') and not data.startswith(b'PK'):
                raise ValueError('Expected XLSX; response is not a ZIP/XLSX')
            record['success'] = True
        except Exception as exc:
            record.update(success=False, error=type(exc).__name__ + ': ' + str(exc))
        print(json.dumps(record, ensure_ascii=False), flush=True)
        return record

    first = [(NATURE, 'publisher_article.html', None, None), (VERSIONS, 'zenodo_versions.json', None, None)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records.extend(pool.map(fetch, first))
    nature_record = records[0]
    if nature_record['success']:
        tree = html.fromstring((ROOT / nature_record['file']).read_bytes())
    else:
        tree = html.fromstring((BASE / 'public/article_PMC10966102.html').read_bytes())
    links = []
    seen = set()
    for a in tree.xpath('//a[@href]'):
        href = a.get('href')
        if 'MOESM' not in href:
            continue
        url = urljoin(NATURE if nature_record['success'] else 'https://pmc.ncbi.nlm.nih.gov', href)
        if url in seen:
            continue
        seen.add(url)
        links.append({'label': ' '.join(a.text_content().split()), 'url': url})
    write_json('publisher_supplement_links.json', links)
    # Inspect only bounded relevant publisher assets. Do not crawl the web.
    selected = ['MOESM1_ESM.pdf', 'MOESM2_ESM.pdf', 'MOESM3_ESM.pdf', 'MOESM6_ESM.xlsx', 'MOESM11_ESM.pdf', 'MOESM12_ESM.xlsx']
    pending = []
    for suffix in selected:
        found = next((r for r in links if suffix in r['url']), None)
        if found:
            name = found['url'].split('/')[-1].split('?')[0]
            pending.append((found['url'], name, None, None))
        else:
            records.append({'url': None, 'requested_asset': suffix, 'success': False, 'error': 'No exact asset link found in retrieved article'})
    version_path = CACHE / 'zenodo_versions.json'
    versions = json.loads(version_path.read_text(encoding='utf-8')) if records[1]['success'] else None
    if versions:
        version_rows = []
        for record in versions['hits']['hits']:
            version_rows.append({'record_id': record['id'], 'access_right': record['metadata']['access_right'], 'public_files_count': len(record.get('files', [])),
                                 'created': record['created'], 'modified': record['modified'], 'url': record['links']['self_html'],
                                 'action': 'inspect publicly offered files only; no request for restricted access'})
            if record['metadata']['access_right'] != 'open':
                continue
            for f in record.get('files', []):
                if not f['key'].endswith(('.txt', '.Rmd', '.py', '.ipynb')):
                    continue
                old = BASE / 'public' / f['key']
                pending.append((f['links']['self'], '%s_%s' % (record['id'], f['key']), f['checksum'], old if old.exists() else None))
        write_json('zenodo_version_scope.json', {'retrieval_date': '2026-10-23', 'endpoint': VERSIONS, 'total_reported': versions['hits']['total'], 'records': version_rows})
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records.extend(pool.map(fetch, pending))
    write_json('download_manifest.json', records)
    print('DONE: %d successful, %d unsuccessful requests/assets (failures retained as bounded evidence)' % (sum(bool(r['success']) for r in records), sum(not r['success'] for r in records)), flush=True)


if __name__ == '__main__':
    main()
```

=== B.31 code/research\_v2/evidence\_fetch.py
<b.31-coderesearch_v2evidence_fetch.py>
```
#!/usr/bin/python3
"""Read-only public source acquisition; no local data are sent over network.
Python 3.9. All writes stay in output/research_v2/evidence/public/.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'output' / 'research_v2' / 'evidence' / 'public'
ZENODO = 'https://zenodo.org/api/records/10653704'
FILES = [
    'README.txt',
    'Supplemental Files and Figure source files.xlsx',
    'Main Figure Generator.Rmd',
    'Supplemental Figure generator.Rmd',
    'Sensory data quality control - ANOVA on repeated samples.Rmd',
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--proxy', default='http://127.0.0.1:7897')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http': args.proxy, 'https': args.proxy}))
    records = []

    def fetch(url, name, expected_md5=None):
        target = OUT / name
        if target.exists():
            data = target.read_bytes()
            fetched = False
        else:
            request = urllib.request.Request(url, headers={'User-Agent': 'BeerSourceEvidence/1.0 (read-only scientific source audit)'})
            with opener.open(request, timeout=120) as response:
                data = response.read()
            target.write_bytes(data)
            fetched = True
        md5 = hashlib.md5(data).hexdigest()
        if expected_md5 and md5 != expected_md5.split(':')[-1]:
            raise RuntimeError('Public source MD5 mismatch: ' + name)
        record = {'url': url, 'local_file': str(target.relative_to(ROOT)), 'retrieval_date': dt.datetime.now(dt.timezone.utc).isoformat(),
                  'bytes': len(data), 'sha256': digest(data), 'md5': md5, 'zenodo_md5_expected': expected_md5, 'downloaded_this_run': fetched}
        records.append(record)
        print(json.dumps(record, ensure_ascii=False))
        return data

    metadata = json.loads(fetch(ZENODO, 'zenodo_record_10653704.json'))
    for name in FILES:
        item = next(f for f in metadata['files'] if f['key'] == name)
        fetch(item['links']['self'], name, item['checksum'])
    fetch('https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/', 'article_PMC10966102.html')
    (OUT / 'download_manifest.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
```

=== B.32 code/research\_v2/q1\_interface\_v2.py
<b.32-coderesearch_v2q1_interface_v2.py>
```
#!/usr/bin/python3
"""Independent Q1 v2 API. Processed sensory response, never raw 0–6.

AI-assisted implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
Only deserialize trusted local joblib bundles. Custom classes live in q1_models.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import q1_models  # importable class definitions for fresh-process joblib loads

DEFAULT_DIRECTORY = Path(__file__).resolve().parents[2] / 'output/research_v2/q1'


def _load_and_check(frame, path, expected_role):
    b = joblib.load(path)
    if b['role'] != expected_role:
        raise ValueError('Wrong prediction role: expected ' + expected_role)
    missing = sorted(set(b['features']) - set(frame.columns))
    if missing:
        raise ValueError('Missing chemical feature columns: ' + ', '.join(missing))
    x = frame.loc[:, b['features']].apply(pd.to_numeric, errors='raise')
    if np.isinf(x.to_numpy(float)).any():
        raise ValueError('Infinite chemical values are not supported')
    return b, x


def predict_profiles(frame, model_path=None):
    """Full-250 point predictor. Same input index and 50 response columns.

    Inputs retain attachment-1 stored scales; metadata ignored; NaNs permitted.
    Predictions on the 250 fitting beers are fitted values, not OOF evaluation.
    No calibrated uncertainty is attached to this full-data point model.
    """
    path = DEFAULT_DIRECTORY / 'point_model.joblib' if model_path is None else Path(model_path)
    b, x = _load_and_check(frame, path, 'full250_point_only')
    return pd.DataFrame(b['model'].predict(x), columns=b['targets'], index=frame.index)


def diagnose_ood(frame, model_path=None):
    """Training-only heuristic OOD flags; not validity/safety probabilities."""
    path = DEFAULT_DIRECTORY / 'point_model.joblib' if model_path is None else Path(model_path)
    b = joblib.load(path)
    b, x = _load_and_check(frame, path, b['role'])
    return pd.DataFrame(b['ood'].diagnose(x), index=frame.index)


def predict_intervals(frame, calibrator_id=1, model_dir=None):
    """90% marginal split-conformal intervals centered on THEIR proper model.

    Never replace returned center with predict_profiles(frame). These five
    persisted calibrators each use proper160/cal40 and leave their outer50
    unused in fitting/calibration. Default=1 is fixed, not chosen by coverage.
    Coverage requires exchangeability; not 50-dimensional simultaneous or
    automatic OOD/missingness/novel-style coverage. Units are processed response.
    """
    if not isinstance(calibrator_id, int) or not 1 <= calibrator_id <= 5:
        raise ValueError('calibrator_id must be an integer from 1 to 5')
    directory = DEFAULT_DIRECTORY if model_dir is None else Path(model_dir)
    b, x = _load_and_check(frame, directory / ('calibrator_%d.joblib' % calibrator_id),
                           'proper160_cal40_interval')
    center = np.asarray(b['model'].predict(x))
    return {'center': pd.DataFrame(center, columns=b['targets'], index=frame.index),
            'lower': pd.DataFrame(center-b['q'], columns=b['targets'], index=frame.index),
            'upper': pd.DataFrame(center+b['q'], columns=b['targets'], index=frame.index),
            'ood': pd.DataFrame(b['ood'].diagnose(x), index=frame.index),
            'metadata': {'calibrator_id': calibrator_id, 'alpha': b['alpha'],
                         'label_scale': b['label_scale'], 'raw_0_6_identified': False,
                         'candidate': b['candidate'], 'leaf': b['leaf'],
                         'n_proper': len(b['training_beer']),
                         'n_calibration': len(b['calibration_beer']),
                         'protocol_sha256': b['protocol_sha256']}}
```

=== B.33 code/research\_v2/q1\_models.py
<b.33-coderesearch_v2q1_models.py>
```
#!/usr/bin/python3
"""Q1 v2 fold-local estimators; Python 3.9, single-threaded.
AI-assisted implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
"""
import os
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_k] = '1'
import numpy as np
from scipy.spatial.distance import cdist
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin
from sklearn.compose import TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


class Columns(BaseEstimator, TransformerMixin):
    def __init__(self, names):
        self.names = names

    def fit(self, x, y=None):
        self.n_features_in_ = len(self.names)
        return self

    def transform(self, x):
        return x.loc[:, list(self.names)].to_numpy(dtype=float)


class LogDifferences(BaseEstimator, TransformerMixin):
    """Append only frozen log differences AFTER training-only imputation."""
    def __init__(self, indices=()):
        self.indices = indices

    def fit(self, x, y=None):
        self.n_features_in_ = x.shape[1]
        return self

    def transform(self, x):
        if not self.indices:
            return x
        return np.column_stack([x] + [x[:, a] - x[:, b] for a, b in self.indices])


class PartitionedForest(RegressorMixin, BaseEstimator):
    """One shared hyperparameter across disjoint target groups."""
    def __init__(self, groups, min_samples_leaf=3, n_estimators=120,
                 max_features=0.7, random_state=20261023, n_jobs=1):
        self.groups = groups
        self.min_samples_leaf = min_samples_leaf
        self.n_estimators = n_estimators
        self.max_features = max_features
        self.random_state = random_state
        self.n_jobs = n_jobs

    def fit(self, x, y):
        self.n_features_in_ = x.shape[1]
        self.n_outputs_ = y.shape[1]
        self.estimators_ = []
        for group in self.groups:
            reg = ExtraTreesRegressor(
                n_estimators=self.n_estimators, min_samples_leaf=self.min_samples_leaf,
                max_features=self.max_features, random_state=self.random_state, n_jobs=1)
            target = y[:, list(group)]
            reg.fit(x, target[:, 0] if len(group) == 1 else target)
            self.estimators_.append(reg)
        return self

    def predict(self, x):
        out = np.empty((len(x), self.n_outputs_))
        for group, reg in zip(self.groups, self.estimators_):
            p = np.asarray(reg.predict(x)).reshape(len(x), len(group))
            out[:, list(group)] = p
        return out


def make_model(candidate, leaf, features, targets, protocol):
    spec = protocol['q1']
    names = tuple(f for f in features if candidate != 'NoAggregateET'
                  or f not in spec['drop_aggregates'])
    if candidate == 'Mean':
        reg = DummyRegressor(strategy='mean')
    elif candidate in ('GroupedET', 'IndividualET'):
        if candidate == 'GroupedET':
            groups = tuple(tuple(i for i, t in enumerate(targets) if test(t)) for test in (
                lambda t: t.startswith('A_'), lambda t: t.startswith('F_'),
                lambda t: not t.startswith(('A_', 'F_'))))
        else:
            groups = tuple((i,) for i in range(len(targets)))
        reg = PartitionedForest(groups=groups, min_samples_leaf=leaf, **spec['forest'])
    else:
        reg = ExtraTreesRegressor(min_samples_leaf=leaf, **spec['forest'])
    indices = tuple((names.index(a), names.index(b)) for a, b in spec['chemistry_pairs']) \
        if candidate == 'ChemET' else ()
    return Pipeline([
        ('columns', Columns(names)),
        ('imputer', SimpleImputer(strategy='median', add_indicator=True)),
        ('chemistry', LogDifferences(indices)),
        ('scaler', StandardScaler()),
        ('reg', TransformedTargetRegressor(regressor=reg, transformer=StandardScaler()))])


def selection_score(model, x, y):
    scale = model.named_steps['reg'].transformer_.scale_
    return -float(np.mean(((y - model.predict(x)) / scale) ** 2))


class OODDetector:
    """Unsupervised training-only robust-z and standardized nearest-neighbor rule.

    Robust z uses observed training median/IQR; IQR/1.349 <=1e-12 falls back to
    observed training population SD, then 1. Missing values use training median.
    NN uses a separate median+indicator+StandardScaler training-only pipeline.
    """
    def fit(self, x):
        self.features = list(x.columns)
        a = x.to_numpy(float)
        self.median = np.nanmedian(a, axis=0)
        self.median = np.where(np.isfinite(self.median), self.median, 0.)
        q = np.nanquantile(a, [.25, .75], axis=0)
        iqr_scale = (q[1] - q[0]) / 1.349
        sd = np.nanstd(a, axis=0, ddof=0)
        valid = np.isfinite(iqr_scale) & (iqr_scale > 1e-12)
        self.fallback_sd = ~valid & np.isfinite(sd) & (sd > 1e-12)
        self.fallback_one = ~valid & ~self.fallback_sd
        self.robust_scale = np.where(valid, iqr_scale,
                                     np.where(self.fallback_sd, sd, 1.))
        self.nn_pipeline = Pipeline([
            ('imputer', SimpleImputer(strategy='median', add_indicator=True)),
            ('scaler', StandardScaler())])
        self.train_z = self.nn_pipeline.fit_transform(x)
        distances = cdist(self.train_z, self.train_z)
        np.fill_diagonal(distances, np.inf)
        self.train_loo_nn = distances.min(axis=1)
        self.nn_threshold = float(np.quantile(self.train_loo_nn, .95))
        return self

    def diagnose(self, x):
        x = x.loc[:, self.features]
        a = x.to_numpy(float)
        filled = np.where(np.isnan(a), self.median, a)
        z = np.abs((filled - self.median) / self.robust_scale)
        max_z = z.max(axis=1)
        count_z = (z > 5.).sum(axis=1)
        nn = cdist(self.nn_pipeline.transform(x), self.train_z).min(axis=1)
        return {'robust_max_abs_z': max_z, 'robust_z_exceed_count': count_z,
                'nn_distance': nn, 'nn_threshold': np.repeat(self.nn_threshold, len(x)),
                'robust_flag': max_z > 5., 'nn_flag': nn > self.nn_threshold,
                'ood_flag': (max_z > 5.) | (nn > self.nn_threshold),
                'missing_count': np.isnan(a).sum(axis=1)}
```

=== B.34 code/research\_v2/q1\_research.py
<b.34-coderesearch_v2q1_research.py>
````
#!/usr/bin/python3
"""Run the frozen Q1 v2 analysis; Python 3.9; no v1 writes.
AI-assisted implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn
from scipy.stats import spearmanr
from sklearn.model_selection import GroupKFold, KFold
from q1_models import make_model, selection_score, OODDetector

ROOT = Path(__file__).resolve().parents[3]
CODE = Path(__file__).resolve().parent
PROTOCOL = CODE / 'protocol.json'
EXPECTED_PROTOCOL = '640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
OUT_DEFAULT = ROOT / '赛道A-啤酒/output/research_v2/q1'
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
LEGACY = ROOT / '赛道A-啤酒/output/q1'
EVIDENCE = ROOT / '赛道A-啤酒/output/research_v2/evidence'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_write(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False),
                          encoding='utf-8')


def read_inputs():
    assert sha(PROTOCOL) == EXPECTED_PROTOCOL, 'Frozen protocol changed: stop for amendment'
    protocol = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    chem = pd.read_csv(DATA / '1.csv')
    panel = pd.read_csv(DATA / '4.csv')
    assert chem.beer.is_unique and panel.beer.is_unique
    assert set(chem.beer) == set(panel.beer)
    panel = panel.set_index('beer').loc[chem.beer].reset_index()
    assert chem.tasting_category_fine.equals(panel.tasting_category_fine)
    features, targets = list(chem.columns[3:]), list(panel.columns[3:])
    assert len(features) == 231 and len(targets) == 50
    x = chem.loc[:, features]
    y = panel.loc[:, targets].to_numpy(float)
    assert not np.isinf(x.to_numpy(float)).any() and np.isfinite(y).all()
    gate = pd.read_csv(EVIDENCE / 'q1_log_ratio_gate.csv')
    assert list(zip(gate.left, gate.right)) == [tuple(p) for p in protocol['q1']['chemistry_pairs']]
    assert gate.both_log10.all() and gate.same_declared_unit.all()
    assert (gate.left_unit == 'mg/L').all() and (gate.right_unit == 'mg/L').all()
    folds = pd.read_csv(LEGACY / 'cv_folds.csv').set_index('beer').loc[chem.beer]
    fold_id = folds.outer_fold.to_numpy(int)
    assert np.array_equal(np.bincount(fold_id)[1:], [50] * 5)
    legacy = {}
    for name in ('ExtraTrees', 'NestedSelector'):
        frame = pd.read_csv(LEGACY / ('oof_%s.csv' % name)).set_index('beer').loc[chem.beer]
        legacy['Legacy' + name] = frame[targets].to_numpy(float)
    return protocol, chem, x, y, features, targets, fold_id, legacy


def metrics(y, p, scale):
    err = y - p
    mse = np.mean(err ** 2, axis=0)
    denom = np.sum((y - y.mean(axis=0)) ** 2, axis=0)
    r2 = np.where(denom > 0., 1. - np.sum(err ** 2, axis=0) / np.maximum(denom, 1e-300),
                  np.where(np.sum(err ** 2, axis=0) == 0., 1., 0.))
    correlations = [float(spearmanr(y[:, j], p[:, j]).statistic)
                    if np.std(y[:, j]) > 1e-12 and np.std(p[:, j]) > 1e-12 else 0.
                    for j in range(y.shape[1])]
    return {'rmse': float(np.sqrt(np.mean(err ** 2))), 'mae': float(np.mean(np.abs(err))),
            'macro_r2': float(np.mean(r2)), 'macro_spearman': float(np.mean(correlations)),
            'macro_nrmse': float(np.mean(np.sqrt(mse) / scale))}


def report_groups(protocol, targets):
    groups = {}
    for name, fields in protocol['q1']['report_groups'].items():
        if isinstance(fields, str):
            prefix = 'A_' if name == 'Aroma' else 'F_'
            fields = [t for t in targets if t.startswith(prefix)]
        groups[name] = [targets.index(t) for t in fields]
    flat = [i for g in groups.values() for i in g]
    assert sorted(flat) == list(range(50))
    return groups


def append_roles(rows, context, fold, role, indices, beer, inner_fold=0):
    for position, i in enumerate(indices):
        rows.append({'context': context, 'outer_fold': fold, 'inner_fold': inner_fold,
                     'role': role, 'position': position, 'row_index': int(i), 'beer': int(beer[i])})


def choose(records, tolerance, order_key):
    best_score = max(r['score'] for r in records)
    return min([r for r in records if best_score - r['score'] <= tolerance], key=order_key)


def search_models(x, y, indices, context, fold, inner_seed, features, targets,
                  protocol, beer, tuning, selections, roles, refit_all=False):
    """Identical inner membership across all candidates; no test/cal labels used."""
    cv = list(KFold(3, shuffle=True, random_state=inner_seed).split(indices))
    for inner_fold, (itr, iva) in enumerate(cv, 1):
        append_roles(roles, context, fold, 'inner_train', indices[itr], beer, inner_fold)
        append_roles(roles, context, fold, 'inner_validation', indices[iva], beer, inner_fold)
    spec = protocol['q1']
    records = []
    for candidate in spec['candidates']:
        name = candidate['id']
        leaf_records = []
        for leaf in candidate.get('leaf_grid', [0]):
            scores = []
            for inner_fold, (itr, iva) in enumerate(cv, 1):
                tr, va = indices[itr], indices[iva]
                model = make_model(name, leaf, features, targets, protocol)
                model.fit(x.iloc[tr], y[tr])
                score = selection_score(model, x.iloc[va], y[va])
                assert np.isfinite(score)
                scores.append(score)
                tuning.append({'context': context, 'outer_fold': fold, 'inner_seed': inner_seed,
                               'candidate': name, 'leaf': leaf, 'inner_fold': inner_fold,
                               'n_train': len(tr), 'n_validation': len(va), 'score': score})
            leaf_records.append({'candidate': name, 'leaf': leaf, 'score': float(np.mean(scores))})
        winner = choose(leaf_records, spec['tie_tolerance'],
                        lambda r: (0 if r['leaf'] == spec['leaf_tie_preference'] else 1, -r['leaf']))
        records.append(winner)
    winner = choose(records, spec['tie_tolerance'], lambda r: spec['tie_order'].index(r['candidate']))
    models = {}
    for r in records:
        selections.append(dict(context=context, outer_fold=fold, inner_seed=inner_seed,
                               selected=(r['candidate'] == winner['candidate']), **r))
        if refit_all or r['candidate'] == winner['candidate']:
            model = make_model(r['candidate'], r['leaf'], features, targets, protocol)
            model.fit(x.iloc[indices], y[indices])
            models[r['candidate']] = model
    print(context, fold, 'winner', winner, flush=True)
    return models, winner, records


def bundle(model, detector, protocol, features, targets, winner, training_indices, beer, **extra):
    return dict(model=model, ood=detector, features=features, targets=targets,
                candidate=winner['candidate'], leaf=winner['leaf'], protocol_sha256=EXPECTED_PROTOCOL,
                label_scale=protocol['label_scale'], original_0_6_identified=False,
                training_beer=[int(beer[i]) for i in training_indices], **extra)


def make_missing(x, tr, te, rate, mechanism, derived_seed):
    a = x.iloc[te].to_numpy(float).copy()
    observed = np.isfinite(a)
    rng = np.random.RandomState(derived_seed)
    threshold = float(x.iloc[tr]['ethanol..v.v.'].median())
    high_fraction = float((x.iloc[tr]['ethanol..v.v.'] > threshold).mean())
    if mechanism == 'MCAR':
        probability = np.full((len(te), 1), rate)
        low_prob = high_prob = rate
    else:
        low_prob = rate / (1. + 2. * high_fraction)
        high_prob = 3. * low_prob
        high = x.iloc[te]['ethanol..v.v.'].to_numpy() > threshold
        probability = np.where(high, high_prob, low_prob)[:, None]
    mask = (rng.uniform(size=a.shape) < probability) & observed
    anchor = x.columns.get_loc('ethanol..v.v.')
    if mechanism == 'MAR':
        mask[:, anchor] = False
    a[mask] = np.nan
    eligible = observed.copy()
    if mechanism == 'MAR':
        eligible[:, anchor] = False
    info = {'threshold': threshold, 'training_high_fraction': high_fraction,
            'low_probability': low_prob, 'high_probability': high_prob,
            'observed_cells_before': int(observed.sum()), 'eligible_cells': int(eligible.sum()),
            'masked_cells': int(mask.sum()),
            'actual_rate_eligible': float(mask.sum() / eligible.sum()),
            'actual_rate_all_observed': float(mask.sum() / observed.sum())}
    return pd.DataFrame(a, index=x.index[te], columns=x.columns), mask, info


def create_figures(out, summary, group_summary, interval_target, missing_summary, ood_table):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 9})
    names = ['Mean', 'JointET', 'GroupedET', 'IndividualET', 'ChemET', 'NoAggregateET', 'NestedSelector']
    frame = summary.set_index('model').loc[names]
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.barh(frame.index, frame.primary_fold_macro_nrmse, color=['#94a3b8'] + ['#2563eb'] * 5 + ['#7c3aed'])
    ax.set_xlabel('Mean fold macro-NRMSE (outer-training SD)')
    fig.tight_layout(); fig.savefig(out / 'comparison.png', dpi=160); plt.close(fig)
    groups = group_summary[group_summary.model.isin(['JointET', 'GroupedET', 'IndividualET', 'NestedSelector'])]
    pivot = groups.pivot(index='group', columns='model', values='primary_fold_macro_nrmse')
    ax = pivot.plot.bar(figsize=(10, 4), rot=15)
    ax.set_ylabel('Mean fold macro-NRMSE'); ax.set_xlabel('Target group')
    ax.figure.tight_layout(); ax.figure.savefig(out / 'group_errors.png', dpi=160); plt.close(ax.figure)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].hist(interval_target.coverage, bins=12, color='#0891b2')
    axes[0].axvline(.9, color='black', linestyle='--'); axes[0].set_xlabel('Target marginal coverage')
    axes[0].set_ylabel('Number of targets')
    axes[1].scatter(interval_target.mean_width, interval_target.coverage, s=16)
    axes[1].axhline(.9, color='black', linestyle='--'); axes[1].set_xlabel('Mean width (processed response)')
    axes[1].set_ylabel('Coverage')
    fig.tight_layout(); fig.savefig(out / 'intervals.png', dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4))
    for mechanism, group in missing_summary.groupby('mechanism'):
        ax.errorbar(group.rate, group.primary_mean, yerr=group.primary_sd_over_seeds,
                    marker='o', label=mechanism, capsize=3)
    base = float(summary.set_index('model').loc['NestedSelector', 'primary_fold_macro_nrmse'])
    ax.axhline(base, color='black', linestyle='--', label='No additional missingness')
    ax.set_xlabel('Requested extra masking rate'); ax.set_ylabel('Mean fold macro-NRMSE')
    ax.legend(); fig.tight_layout(); fig.savefig(out / 'missingness.png', dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4))
    for flag, group in ood_table.groupby('ood_flag'):
        ax.scatter(group.robust_max_abs_z, group.sample_train_sd_rmse, s=15,
                   label='OOD flag=' + str(flag), alpha=.7)
    ax.set_xscale('symlog'); ax.set_xlabel('Maximum absolute robust z (training reference)')
    ax.set_ylabel('Sample normalized RMSE'); ax.legend()
    fig.tight_layout(); fig.savefig(out / 'ood.png', dpi=160); plt.close(fig)


def write_report(out, protocol, summary, groups, interval_group, missing_summary,
                 ood_metrics, style_summary, winners, final_winner, runtime):
    main = summary.set_index('model').loc['NestedSelector']
    joint = summary.set_index('model').loc['JointET']
    mean = summary.set_index('model').loc['Mean']
    table = ['|Model|Primary fold macro-NRMSE|Legacy pooled macro-NRMSE|OOF RMSE|Macro R2|',
             '|---|---:|---:|---:|---:|']
    for _, r in summary.iterrows():
        table.append('|%s|%.6f|%.6f|%.6f|%.6f|' % (r.model, r.primary_fold_macro_nrmse,
                     r.legacy_pooled_macro_nrmse, r.rmse, r.macro_r2))
    group_lines = ['|Group|Primary macro-NRMSE|90% marginal coverage|Mean width|',
                   '|---|---:|---:|---:|']
    for _, row in groups[groups.model == 'NestedSelector'].iterrows():
        interval = interval_group[interval_group.group == row['group']].iloc[0]
        group_lines.append('|%s|%.6f|%.4f|%.6f|' % (row['group'], row.primary_fold_macro_nrmse,
                            interval.coverage, interval.mean_width))
    coverage = float(interval_group.weighted_coverage.iloc[0])
    text = '''# Q1 v2：同批样本的冻结探索性再分析

## 主要实测结果

- 主结果为训练内选择器，不是按外测结果挑最好行。五外折选择：{winners}。
- 选择器主指标（折均、外训练SD）={primary:.6f}；旧全Y SD仅报告口径={pooled:.6f}；OOF RMSE={rmse:.6f}，宏R²={r2:.6f}。
- 相对Mean主指标变化={delta_mean:+.6f}，相对JointET={delta_joint:+.6f}。全部正负结果均保留。
- 全250部署点模型：{final_name}，leaf={final_leaf}。它的训练拟合不能作为泛化证据。

{table}

主指标为每外测目标RMSE/该外训练目标总体SD，再按50维及5折等权平均。旧全Y SD列只为对照，不参与选择。内层仍为内训练Y SD归一化负MSE；各外折3内折，候选、tie和leaf规则均按冻结协议。

## 目标分组、区间与角色

{group_table}

分组均精确保存于[target_groups.csv](<target_groups.csv>)，五组无重叠覆盖50维。potential_defect只是潜在、风格相关描述，不能解释成所有风格越低越好。区间模型与点模型分别内选，分组误差列为主200训练选择器而覆盖/宽度来自160proper/40cal校准器，二者中心不能混同。

90% split-conformal使用每外训练200中seed+1000+fold打乱的前160 proper和后40 cal；proper内重新选择六候选，不利用cal调参或重拟合。每目标k=ceil(41*.9)=37阶绝对残差，外测区间中心只来自该proper模型。总体单元边际覆盖={coverage:.4f}，并非50维同时覆盖，不能承诺每风格、缺失或OOD条件下90%。完整cal预测/残差/q及proper/cal/inner索引均落盘。

## 缺失、OOD与风格外推诊断

MCAR/MAR仅额外遮蔽原观测外测输入5/10/20%，三固定seed，不重训/重选。MAR保护ethanol锚，用外训练中位划分高低层，并以外训练高层比例校准3:1概率。实际率与每单元mask保存在CSV/NPZ中。跨seed误差条为固定seed的描述性SD，不是独立样本置信区间。

{missing_lines}

OOD仅以外训练拟合median/IQR、标准化空间NN；IQR/1.349≤1e-12时回退训练SD，再为1。任一|robust-z|>5或NN距离大于训练LOO-NN95%即flag。不删除任何样本。此高维启发式不是支持域证明或概率，flag及未flag样本数量/误差均报告；若flag很多，说明该门限筛选能力有限，而非这些观测均化学无效。

{ood_lines}

固定GroupKFold5按fine style整体留出，JointET leaf3：折均train-SD macroNRMSE={style_primary:.6f}，pooled RMSE={style_rmse:.6f}，宏R²={style_r2:.6f}。这是同批样本的新风格外推诊断，不是新生产商/批次外部独立验证，不加入主选择器。

## 化学特征与标尺边界

Chem只加3个预定义差：ethyl_hexanoate−ethyl_octanoate、ethyl_acetate−isopentyl_acetate、isoamyl_alcohol−isobutanol。两端经证据门禁均为log10且mg/L；正浓度时为log10浓度比，零替代处只能称正替代浓度比；不加交互、不猜aggregate恒等式。NoAggregate只去4个sum。所有中位数插补、缺失指示、X/Y缩放、组合特征及超参选择均在相关训练/proper训练分区内。

Y应称**原作者处理后感官响应**：逐品评员SD缩放和中心化再跨参与者平均，参与者不完全相同。内部Y StandardScaler仅为数值训练处理，不代表可以每属性μ/σ恢复原分。原始0–6仍不可识别，全部raw输出NA。不导出伪装原评分的代理等级。

来源：[原作者Trained panel方法](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/#Sec21)、[作者公开工作簿](https://zenodo.org/records/10653704)（2026-10-23证据调查）；公共S4与赛题同批，不是外部验证。

## API、复跑与审计

- 独立v2 API见[接口说明](<interface.md>)，不改v1。全250点模型和5个160/40校准器独立保存。interval API默认calibrator1，返回其自身中心，不把q套在full250中心。
- [role_membership.csv](<role_membership.csv>)记录原序、outer/inner/proper/cal/deployment角色；[tuning.csv](<tuning.csv>)保留全部内折分数；[selection.csv](<selection.csv>)保留所有候选选择。
- [predictions.npz](<predictions.npz>)、[fold_metrics.csv](<fold_metrics.csv>)、[per_target_metrics.csv](<per_target_metrics.csv>)与全部候选OOF CSV可机器重算。
- 协议SHA256={protocol_hash}，单线程/usr/bin/python3，主实验运行约{runtime:.2f}秒；源码/输入/环境/命令见[run_manifest.json](<run_manifest.json>)。

```bash
/usr/bin/python3 赛道A-啤酒/code/research_v2/q1_research.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/q1_validate.py
```

这是见过v1后对同250啤酒的本地冻结探索，不是注册确认性研究。不声称原分恢复、化学因果、所有维度高精度、规范盲品、新外部泛化或配方可酿造。
'''.format(winners=', '.join(winners), primary=main.primary_fold_macro_nrmse,
           pooled=main.legacy_pooled_macro_nrmse, rmse=main.rmse, r2=main.macro_r2,
           delta_mean=main.primary_fold_macro_nrmse-mean.primary_fold_macro_nrmse,
           delta_joint=main.primary_fold_macro_nrmse-joint.primary_fold_macro_nrmse,
           final_name=final_winner['candidate'], final_leaf=final_winner['leaf'],
           table='\n'.join(table), group_table='\n'.join(group_lines), coverage=coverage,
           missing_lines='\n'.join('- %s %.0f%%: 主指标 %.6f，seed SD %.6f。' %
                 (r.mechanism, r.rate*100, r.primary_mean, r.primary_sd_over_seeds)
                 for r in missing_summary.itertuples()),
           ood_lines='\n'.join('- %s: n=%d，折均宏NRMSE=%.6f。' %
                 (r.stratum, r.n, r.fold_mean_macro_nrmse) for r in ood_metrics.itertuples()),
           style_primary=style_summary['primary_fold_macro_nrmse'],
           style_rmse=style_summary['rmse'], style_r2=style_summary['macro_r2'],
           protocol_hash=EXPECTED_PROTOCOL, runtime=runtime)
    (out / 'report.md').write_text(text, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=str(OUT_DEFAULT))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    assert out == OUT_DEFAULT or OUT_DEFAULT in out.parents, 'Writes must remain within Q1 scope'
    out.mkdir(parents=True, exist_ok=True)
    start = time.time()
    protocol, chem, x, y, features, targets, fold_id, legacy = read_inputs()
    seed = protocol['seed']; spec = protocol['q1']; beer = chem.beer.to_numpy()
    baseline_path = ROOT / '赛道A-啤酒/output/research_v2/baseline_manifest.json'
    baseline = json.loads(baseline_path.read_text(encoding='utf-8'))['files']
    assert all(sha(ROOT / p) == h for p, h in baseline.items()), 'Protected v1/input changed before Q1'
    groups = report_groups(protocol, targets)
    pd.DataFrame([{'group': name, 'target': targets[j], 'target_index': j}
                  for name, js in groups.items() for j in js]).to_csv(out / 'target_groups.csv', index=False)
    candidate_names = [c['id'] for c in spec['candidates']]
    predictions = {name: np.zeros_like(y) for name in candidate_names + ['NestedSelector']}
    predictions.update(legacy)
    tuning, selections, roles, fold_rows, group_fold_rows, target_fold_rows = [], [], [], [], [], []
    winners, main_models, detectors, scales = [], {}, {}, np.empty((5, 50))
    interval_center, interval_lower, interval_upper = np.zeros_like(y), np.zeros_like(y), np.zeros_like(y)
    interval_q, cal_rows, cal_q_rows = [], [], []
    ood_rows, ood_reference_rows = [], []
    missing_rows, missing_masks, missing_predictions, missing_specs = [], [], [], []
    cal_winners = []
    for fold in range(1, 6):
        tr, te = np.flatnonzero(fold_id != fold), np.flatnonzero(fold_id == fold)
        scales[fold-1] = y[tr].std(axis=0, ddof=0)
        append_roles(roles, 'main', fold, 'outer_train', tr, beer)
        append_roles(roles, 'main', fold, 'outer_test', te, beer)
        models, winner, _ = search_models(x, y, tr, 'main', fold, seed+fold, features, targets,
                                         protocol, beer, tuning, selections, roles, refit_all=True)
        winners.append(winner['candidate'])
        for name, model in models.items():
            predictions[name][te] = model.predict(x.iloc[te])
        selected_model = models[winner['candidate']]
        predictions['NestedSelector'][te] = predictions[winner['candidate']][te]
        detector = OODDetector().fit(x.iloc[tr]); detectors[fold] = detector
        diagnosis = detector.diagnose(x.iloc[te])
        for k, i in enumerate(te):
            ood_rows.append(dict(beer=int(beer[i]), row_index=int(i), outer_fold=fold,
                sample_train_sd_rmse=float(np.sqrt(np.mean(((y[i]-predictions['NestedSelector'][i])/scales[fold-1])**2))),
                **{key: value[k] for key, value in diagnosis.items()}))
        for j, field in enumerate(features):
            ood_reference_rows.append({'context': 'main', 'outer_fold': fold, 'feature': field,
                'median': detector.median[j], 'robust_scale': detector.robust_scale[j],
                'fallback_sd': bool(detector.fallback_sd[j]), 'fallback_one': bool(detector.fallback_one[j]),
                'nn_threshold': detector.nn_threshold})
        main_models[fold] = selected_model
        joblib.dump(bundle(selected_model, detector, protocol, features, targets, winner, tr, beer,
                           role='outer200_point', outer_fold=fold), out / ('outer_model_%d.joblib' % fold), compress=3)
        proper_order = np.random.RandomState(seed+1000+fold).permutation(tr)
        proper, cal = proper_order[:160], proper_order[160:]
        append_roles(roles, 'calibration', fold, 'proper_train', proper, beer)
        append_roles(roles, 'calibration', fold, 'calibration', cal, beer)
        append_roles(roles, 'calibration', fold, 'outer_test', te, beer)
        cal_models, cal_winner, _ = search_models(x, y, proper, 'calibration', fold, seed+fold,
            features, targets, protocol, beer, tuning, selections, roles)
        cal_winners.append(cal_winner['candidate'])
        proper_model = cal_models[cal_winner['candidate']]
        cal_pred = proper_model.predict(x.iloc[cal])
        residual = np.abs(y[cal] - cal_pred)
        k_order = int(math.ceil((len(cal)+1)*(1.-spec['intervals']['alpha'])))
        q = np.sort(residual, axis=0)[k_order-1] if k_order <= len(cal) else np.full(50, np.inf)
        interval_q.append(q)
        center = proper_model.predict(x.iloc[te])
        interval_center[te], interval_lower[te], interval_upper[te] = center, center-q, center+q
        for row, i in enumerate(cal):
            for j, target in enumerate(targets):
                cal_rows.append({'outer_fold': fold, 'beer': int(beer[i]), 'cal_position': row,
                    'target': target, 'observed': y[i,j], 'prediction': cal_pred[row,j],
                    'abs_residual': residual[row,j]})
        for j, target in enumerate(targets):
            cal_q_rows.append({'outer_fold': fold, 'target': target, 'n_cal': len(cal),
                               'order_k': k_order, 'alpha': .1, 'q': q[j]})
        proper_detector = OODDetector().fit(x.iloc[proper])
        joblib.dump(bundle(proper_model, proper_detector, protocol, features, targets, cal_winner, proper, beer,
            role='proper160_cal40_interval', outer_fold=fold, q=q, alpha=.1,
            calibration_beer=[int(beer[i]) for i in cal], calibration_predictions=cal_pred,
            calibration_abs_residual=residual), out / ('calibrator_%d.joblib' % fold), compress=3)
        for mechanism_index, mechanism in enumerate(spec['missingness']['mechanisms']):
            for rate_index, rate in enumerate(spec['missingness']['rates']):
                for base_seed in spec['missingness']['seeds']:
                    derived = base_seed + 100*fold + 10000*(mechanism_index*3+rate_index)
                    masked, mask, info = make_missing(x, tr, te, rate, mechanism, derived)
                    pred = selected_model.predict(masked)
                    missing_rows.append(dict(outer_fold=fold, mechanism=mechanism, rate=rate,
                        base_seed=base_seed, derived_seed=derived, **info,
                        **metrics(y[te], pred, scales[fold-1])))
                    missing_masks.append(mask); missing_predictions.append(pred)
                    missing_specs.append((fold, mechanism_index, rate_index, base_seed, derived))
        print('finished outer fold', fold, 'elapsed', round(time.time()-start,2), flush=True)
    # All main and legacy scores, target/group diagnostics, using no result-driven selection.
    for name, pred in predictions.items():
        assert np.isfinite(pred).all()
        for fold in range(1, 6):
            te = np.flatnonzero(fold_id == fold); scale = scales[fold-1]
            fold_rows.append(dict(model=name, outer_fold=fold, n_test=len(te), **metrics(y[te], pred[te], scale)))
            for group, js in groups.items():
                group_fold_rows.append(dict(model=name, outer_fold=fold, group=group, n_targets=len(js),
                                           **metrics(y[te][:,js], pred[te][:,js], scale[js])))
            for j, target in enumerate(targets):
                target_fold_rows.append({'model': name, 'outer_fold': fold, 'target': target,
                    'train_sd': scale[j], 'rmse': float(np.sqrt(np.mean((y[te,j]-pred[te,j])**2))),
                    'nrmse': float(np.sqrt(np.mean((y[te,j]-pred[te,j])**2))/scale[j])})
        pd.concat([chem.iloc[:,:3], pd.DataFrame(pred,columns=targets)],axis=1).to_csv(out/('oof_%s.csv'%name),index=False)
    fold_table = pd.DataFrame(fold_rows)
    summary_rows = []
    per_target = []
    for name, pred in predictions.items():
        met = metrics(y, pred, y.std(axis=0))
        met['legacy_pooled_macro_nrmse'] = met.pop('macro_nrmse')
        summary_rows.append(dict(model=name, primary_fold_macro_nrmse=float(fold_table[fold_table.model==name].macro_nrmse.mean()), **met))
        for j, target in enumerate(targets):
            met_j = metrics(y[:,j:j+1],pred[:,j:j+1],y[:,j:j+1].std(axis=0))
            per_target.append(dict(model=name, target=target, **met_j))
    summary = pd.DataFrame(summary_rows)
    group_fold = pd.DataFrame(group_fold_rows)
    group_summary = group_fold.groupby(['model','group'],sort=False).macro_nrmse.mean().reset_index(name='primary_fold_macro_nrmse')
    coverage = (y >= interval_lower) & (y <= interval_upper)
    widths = interval_upper - interval_lower
    interval_target = pd.DataFrame({'target': targets, 'coverage': coverage.mean(axis=0), 'mean_width': widths.mean(axis=0)})
    interval_group = pd.DataFrame([{'group': group, 'n_targets': len(js),
        'coverage': float(coverage[:,js].mean()), 'mean_width': float(widths[:,js].mean()),
        'weighted_coverage': float(coverage.mean())} for group, js in groups.items()])
    interval_fold_rows = [dict(outer_fold=fold, target=t, coverage=float(coverage[fold_id==fold,j].mean()),
        mean_width=float(widths[fold_id==fold,j].mean())) for fold in range(1,6) for j,t in enumerate(targets)]
    missing_table = pd.DataFrame(missing_rows)
    missing_by_seed = missing_table.groupby(['mechanism','rate','base_seed'],sort=False).macro_nrmse.mean().reset_index(name='primary')
    missing_summary = missing_by_seed.groupby(['mechanism','rate'],sort=False).primary.agg(['mean','std']).reset_index().rename(columns={'mean':'primary_mean','std':'primary_sd_over_seeds'})
    ood_table = pd.DataFrame(ood_rows).sort_values('row_index')
    ood_metrics_rows = []
    for flag in (False, True):
        idx = ood_table.loc[ood_table.ood_flag==flag,'row_index'].to_numpy(int)
        if len(idx):
            values = [metrics(y[sel], predictions['NestedSelector'][sel], scales[f-1])['macro_nrmse']
                      for f in range(1,6) for sel in [idx[fold_id[idx]==f]] if len(sel)]
            ood_metrics_rows.append({'stratum': 'flagged' if flag else 'unflagged', 'n': len(idx),
                'nonempty_folds': len(values), 'fold_mean_macro_nrmse': float(np.mean(values)),
                'pooled_rmse': float(np.sqrt(np.mean((y[idx]-predictions['NestedSelector'][idx])**2)))})
    ood_metrics = pd.DataFrame(ood_metrics_rows)
    # Style extrapolation is fixed and excluded from candidate selection.
    style_pred = np.zeros_like(y); style_fold = np.zeros(len(y),dtype=int); style_rows=[]
    for fold, (tr,te) in enumerate(GroupKFold(5).split(x,y,chem.tasting_category_fine),1):
        append_roles(roles,'style_extrapolation',fold,'train',tr,beer)
        append_roles(roles,'style_extrapolation',fold,'test',te,beer)
        model=make_model('JointET',3,features,targets,protocol).fit(x.iloc[tr],y[tr])
        style_pred[te]=model.predict(x.iloc[te]);style_fold[te]=fold
        style_rows.append(dict(outer_fold=fold,n_train=len(tr),n_test=len(te),**metrics(y[te],style_pred[te],y[tr].std(axis=0))))
    style_summary=metrics(y,style_pred,y.std(axis=0))
    style_summary['primary_fold_macro_nrmse']=float(np.mean([r['macro_nrmse'] for r in style_rows]))
    # Deployment tuning uses legacy full-data inner seed+100, separate from all evaluation.
    all_idx=np.arange(len(y));append_roles(roles,'deployment',0,'full_train',all_idx,beer)
    final_models,final_winner,_=search_models(x,y,all_idx,'deployment',0,seed+100,features,targets,
        protocol,beer,tuning,selections,roles)
    final_model=final_models[final_winner['candidate']]
    final_detector=OODDetector().fit(x)
    joblib.dump(bundle(final_model,final_detector,protocol,features,targets,final_winner,all_idx,beer,
        role='full250_point_only'),out/'point_model.joblib',compress=3)
    pd.concat([chem.iloc[:,:3],pd.DataFrame(final_model.predict(x),columns=targets)],axis=1).to_csv(out/'predictions_fitted_processed.csv',index=False)
    pd.concat([chem.iloc[:,:3],pd.DataFrame(np.nan,index=range(len(y)),columns=targets)],axis=1).to_csv(out/'original_raw_0_6_UNIDENTIFIABLE.csv',index=False)
    # Pair every fold against the original frozen OOF and training means, no p-value claim.
    paired=[]
    pivot=fold_table.pivot(index='outer_fold',columns='model',values='macro_nrmse')
    for f in pivot.index:
        for model in candidate_names+['NestedSelector']:
            for reference in ['Mean','LegacyExtraTrees','LegacyNestedSelector']:
                paired.append({'outer_fold':int(f),'model':model,'reference':reference,
                               'delta_macro_nrmse':float(pivot.loc[f,model]-pivot.loc[f,reference])})
    tables={'metrics.csv':summary,'fold_metrics.csv':fold_table,'per_target_metrics.csv':pd.DataFrame(per_target),
        'per_target_fold_metrics.csv':pd.DataFrame(target_fold_rows),'group_metrics.csv':group_summary,
        'group_fold_metrics.csv':group_fold,'role_membership.csv':pd.DataFrame(roles),
        'tuning.csv':pd.DataFrame(tuning),'selection.csv':pd.DataFrame(selections),
        'calibration_residuals.csv':pd.DataFrame(cal_rows),'calibration_quantiles.csv':pd.DataFrame(cal_q_rows),
        'interval_per_target.csv':interval_target,'interval_group.csv':interval_group,
        'interval_fold_target.csv':pd.DataFrame(interval_fold_rows),'missingness_fold.csv':missing_table,
        'missingness_seed.csv':missing_by_seed,'missingness_summary.csv':missing_summary,
        'ood_diagnostics.csv':ood_table,'ood_stratified_metrics.csv':ood_metrics,
        'ood_reference.csv':pd.DataFrame(ood_reference_rows),'style_extrapolation_fold.csv':pd.DataFrame(style_rows),
        'paired_fold_differences.csv':pd.DataFrame(paired),
        'cv_folds.csv':pd.DataFrame({'beer':beer,'outer_fold':fold_id}),
        'style_extrapolation_membership.csv':pd.DataFrame({'beer':beer,'style':chem.tasting_category_fine,'fold':style_fold})}
    for filename,table in tables.items():table.to_csv(out/filename,index=False)
    np.savez_compressed(out/'predictions.npz',beer=beer,targets=np.array(targets),model_names=np.array(list(predictions)),
        y=y,predictions=np.stack(list(predictions.values())),fold_id=fold_id,train_sd=scales,
        interval_center=interval_center,interval_lower=interval_lower,interval_upper=interval_upper,
        interval_q=np.array(interval_q),style_predictions=style_pred,style_fold=style_fold)
    np.savez_compressed(out/'missingness.npz',masks=np.stack(missing_masks),predictions=np.stack(missing_predictions),
        specs=np.array(missing_specs,dtype=np.int64),features=np.array(features),
        test_indices=np.stack([np.flatnonzero(fold_id==f) for f in range(1,6)]))
    json_write(out/'style_extrapolation_summary.json',style_summary)
    json_write(out/'run_summary.json',{'winners':winners,'calibrator_winners':cal_winners,
        'deployment':final_winner,'protocol_sha256':EXPECTED_PROTOCOL,'features':features,'targets':targets,
        'main_primary':float(summary.set_index('model').loc['NestedSelector','primary_fold_macro_nrmse']),
        'interval_marginal_coverage':float(coverage.mean()),'interval_mean_width':float(widths.mean()),
        'n_ood_flagged':int(ood_table.ood_flag.sum()),'runtime_seconds':time.time()-start,
        'deployment_inner_seed':seed+100})
    create_figures(out,summary,group_summary,interval_target,missing_summary,ood_table)
    write_report(out,protocol,summary,group_summary,interval_group,missing_summary,ood_metrics,
                 style_summary,winners,final_winner,time.time()-start)
    assert all(sha(ROOT/p)==h for p,h in baseline.items()),'Protected v1/input changed during Q1'
    source_files=sorted(CODE.glob('q1*.py'))
    input_paths=[DATA/'1.csv',DATA/'4.csv',LEGACY/'cv_folds.csv',LEGACY/'oof_ExtraTrees.csv',
                 LEGACY/'oof_NestedSelector.csv',EVIDENCE/'q1_log_ratio_gate.csv',PROTOCOL]
    manifest={'protocol_sha256':EXPECTED_PROTOCOL,'command':[sys.executable]+sys.argv,
        'python':sys.version,'platform':platform.platform(),'versions':{'numpy':np.__version__,
        'pandas':pd.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__,'joblib':joblib.__version__},
        'threads':{k:os.environ[k] for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')},
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in source_files},
        'input_sha256':{str(p.relative_to(ROOT)):sha(p) for p in input_paths},
        'seed':seed,'proper_seed_rule':'seed+1000+fold','inner_seed_rule':'seed+fold',
        'deployment_inner_seed':seed+100,'missing_seed_rule':spec['missingness']['seed_rule'],
        'runtime_seconds':time.time()-start,'protected_files_checked':len(baseline),
        'protected_files_unchanged':True,'scientific_artifact_sha256':{p.name:sha(p) for p in sorted(out.glob('*'))
        if p.is_file() and p.suffix in ('.csv','.npz')},'output_dir':str(out)}
    json_write(out/'run_manifest.json',manifest)
    print('Q1 DONE',json.dumps({'runtime_seconds':time.time()-start,'winners':winners,
        'primary':float(summary.set_index('model').loc['NestedSelector','primary_fold_macro_nrmse']),
        'coverage':float(coverage.mean())}),flush=True)


if __name__=='__main__':
    main()
````

=== B.35 code/research\_v2/q1\_validate.py
<b.35-coderesearch_v2q1_validate.py>
```
#!/usr/bin/python3
"""Independent numerical/role/API replay of Q1 artifacts; no retraining search.
AI-assisted implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
import hashlib
import json
import math
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from sklearn.model_selection import GroupKFold, KFold
import q1_models
from q1_interface_v2 import predict_profiles, predict_intervals

ROOT=Path(__file__).resolve().parents[3]
DEFAULT=ROOT/'赛道A-啤酒/output/research_v2/q1'
EXPECTED='640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def close(a,b):
    assert np.allclose(a,b,rtol=1e-9,atol=1e-11,equal_nan=True), 'numeric replay mismatch'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',default=str(DEFAULT));args=parser.parse_args()
    out=Path(args.out).resolve();assert out==DEFAULT or DEFAULT in out.parents
    checks={}
    def checked(name, detail=True):checks[name]=detail
    protocol_path=ROOT/'赛道A-啤酒/code/research_v2/protocol.json'
    assert sha(protocol_path)==EXPECTED
    protocol=json.loads(protocol_path.read_text())
    baseline=json.loads((ROOT/'赛道A-啤酒/output/research_v2/baseline_manifest.json').read_text())['files']
    assert all(sha(ROOT/p)==h for p,h in baseline.items())
    checked('protected_v1_official_and_paper_unchanged',len(baseline))
    chem=pd.read_csv(ROOT/'题目/初赛赛题/赛道A/附件/1.csv')
    panel=pd.read_csv(ROOT/'题目/初赛赛题/赛道A/附件/4.csv').set_index('beer').loc[chem.beer]
    features=list(chem.columns[3:]);targets=list(panel.columns[2:])
    x=chem[features];y=panel[targets].to_numpy(float);beer=chem.beer.to_numpy()
    z=np.load(out/'predictions.npz',allow_pickle=False)
    assert np.array_equal(z['beer'],beer) and list(z['targets'])==targets
    close(z['y'],y)
    model_names=list(z['model_names']);pred=dict(zip(model_names,z['predictions']))
    folds=pd.read_csv(ROOT/'赛道A-啤酒/output/q1/cv_folds.csv').set_index('beer').loc[beer].outer_fold.to_numpy(int)
    assert np.array_equal(folds,z['fold_id'])
    assert np.isfinite(z['predictions']).all()
    checked('all_250_beer_aligned_exact_v1_folds_and_finite_predictions')
    roles=pd.read_csv(out/'role_membership.csv')
    tuning=pd.read_csv(out/'tuning.csv');selection=pd.read_csv(out/'selection.csv')
    table=pd.read_csv(out/'metrics.csv').set_index('model')
    fold_metrics=pd.read_csv(out/'fold_metrics.csv')
    def role(context,fold,name,inner=0):
        a=roles[(roles.context==context)&(roles.outer_fold==fold)&(roles.role==name)&(roles.inner_fold==inner)]
        a=a.sort_values('position');idx=a.row_index.to_numpy(int)
        assert np.array_equal(a.beer.to_numpy(),beer[idx]);return idx
    def inspect_fit(b,idx):
        m=b['model'];names=list(m.named_steps['columns'].names)
        assert not set(names)&set(protocol['q1_forbidden_predictors'])
        if b['candidate']=='NoAggregateET':assert not set(names)&set(protocol['q1']['drop_aggregates'])
        else:assert names==features
        xx=x.iloc[idx][names].to_numpy(float)
        close(m.named_steps['imputer'].statistics_,np.nanmedian(xx,axis=0))
        assert m.named_steps['imputer'].add_indicator
        close(m.named_steps['reg'].transformer_.mean_,y[idx].mean(axis=0))
        close(m.named_steps['reg'].transformer_.var_,y[idx].var(axis=0))
        filled=m.named_steps['imputer'].transform(xx)
        engineered=m.named_steps['chemistry'].transform(filled)
        close(m.named_steps['scaler'].mean_,engineered.mean(axis=0))
        assert np.array_equal(b['training_beer'],beer[idx])
        if b['candidate']=='ChemET':
            expected=np.column_stack([filled]+[filled[:,names.index(a)]-filled[:,names.index(c)] for a,c in protocol['q1']['chemistry_pairs']])
            close(engineered,expected)
        if b['candidate']!='Mean':
            reg=m.named_steps['reg'].regressor_
            forests=reg.estimators_ if b['candidate'] in ('GroupedET','IndividualET') else [reg]
            assert len(forests)==({'GroupedET':3,'IndividualET':50}.get(b['candidate'],1))
            for forest in forests:
                assert forest.n_estimators==120 and forest.n_jobs==1 and forest.max_features==.7
                assert forest.min_samples_leaf==b['leaf'] and forest.random_state==20261023
    def inner_roles(context,fold,idx,seed):
        for f,(it,iv) in enumerate(KFold(3,shuffle=True,random_state=seed).split(idx),1):
            assert np.array_equal(role(context,fold,'inner_train',f),idx[it])
            assert np.array_equal(role(context,fold,'inner_validation',f),idx[iv])
    outer_bundles={}
    expected_interval_center=np.zeros_like(y);expected_lower=np.zeros_like(y);expected_upper=np.zeros_like(y)
    qtable=pd.read_csv(out/'calibration_quantiles.csv')
    caltable=pd.read_csv(out/'calibration_residuals.csv')
    ood_rows=pd.read_csv(out/'ood_diagnostics.csv').set_index('row_index')
    coverage=(y>=z['interval_lower'])&(y<=z['interval_upper'])
    for fold in range(1,6):
        tr=np.flatnonzero(folds!=fold);te=np.flatnonzero(folds==fold)
        assert np.array_equal(role('main',fold,'outer_train'),tr)
        assert np.array_equal(role('main',fold,'outer_test'),te)
        inner_roles('main',fold,tr,20261023+fold)
        scale=y[tr].std(axis=0,ddof=0);close(z['train_sd'][fold-1],scale)
        for name,p in pred.items():
            nrmse=np.mean(np.sqrt(np.mean((y[te]-p[te])**2,axis=0))/scale)
            row=fold_metrics[(fold_metrics.model==name)&(fold_metrics.outer_fold==fold)].iloc[0]
            close(row.macro_nrmse,nrmse)
        selection_row=selection[(selection.context=='main')&(selection.outer_fold==fold)&selection.selected].iloc[0]
        close(pred['NestedSelector'][te],pred[selection_row.candidate][te])
        b=joblib.load(out/('outer_model_%d.joblib'%fold));outer_bundles[fold]=b
        inspect_fit(b,tr)
        close(b['model'].predict(x.iloc[te]),pred['NestedSelector'][te])
        # Reconstruct unsupervised OOD reference independently.
        a=x.iloc[tr].to_numpy(float);median=np.nanmedian(a,axis=0)
        q=np.nanquantile(a,[.25,.75],axis=0);s=(q[1]-q[0])/1.349;sd=np.nanstd(a,axis=0)
        s=np.where(np.isfinite(s)&(s>1e-12),s,np.where(np.isfinite(sd)&(sd>1e-12),sd,1.))
        close(b['ood'].median,median);close(b['ood'].robust_scale,s)
        trainz=b['ood'].nn_pipeline.transform(x.iloc[tr]);d=cdist(trainz,trainz);np.fill_diagonal(d,np.inf)
        threshold=np.quantile(d.min(axis=1),.95);close(b['ood'].nn_threshold,threshold)
        dx=cdist(b['ood'].nn_pipeline.transform(x.iloc[te]),trainz).min(axis=1)
        ax=x.iloc[te].to_numpy(float);filled=np.where(np.isnan(ax),median,ax)
        maxz=np.abs((filled-median)/s).max(axis=1)
        expected_flag=(maxz>5.)|(dx>threshold)
        assert np.array_equal(ood_rows.loc[te].ood_flag.to_numpy(bool),expected_flag)
        close(ood_rows.loc[te].nn_distance,dx)
        order=np.random.RandomState(20261023+1000+fold).permutation(tr)
        proper,cal=order[:160],order[160:]
        assert np.array_equal(role('calibration',fold,'proper_train'),proper)
        assert np.array_equal(role('calibration',fold,'calibration'),cal)
        assert len(set(proper)&set(cal))==0 and len(set(order)&set(te))==0
        inner_roles('calibration',fold,proper,20261023+fold)
        c=joblib.load(out/('calibrator_%d.joblib'%fold));inspect_fit(c,proper)
        assert c['role']=='proper160_cal40_interval' and np.array_equal(c['calibration_beer'],beer[cal])
        cp=c['model'].predict(x.iloc[cal]);res=np.abs(y[cal]-cp)
        k=math.ceil(41*.9);cq=np.sort(res,axis=0)[k-1]
        close(c['calibration_predictions'],cp);close(c['calibration_abs_residual'],res);close(c['q'],cq)
        cqcsv=qtable[qtable.outer_fold==fold].set_index('target').loc[targets]
        close(cqcsv.q,cq);assert (cqcsv.order_k==37).all()
        csv= caltable[caltable.outer_fold==fold]
        for calpos in range(40):
            rows=csv[csv.cal_position==calpos].set_index('target').loc[targets]
            assert (rows.beer==beer[cal[calpos]]).all()
            close(rows.observed,y[cal[calpos]]);close(rows.prediction,cp[calpos]);close(rows.abs_residual,res[calpos])
        center=c['model'].predict(x.iloc[te]);expected_interval_center[te]=center
        expected_lower[te]=center-cq;expected_upper[te]=center+cq
        api=predict_intervals(chem.iloc[te],calibrator_id=fold,model_dir=out)
        close(api['center'],center);close(api['lower'],center-cq);close(api['upper'],center+cq)
        assert api['center'].index.equals(chem.iloc[te].index)
    close(expected_interval_center,z['interval_center']);close(expected_lower,z['interval_lower']);close(expected_upper,z['interval_upper'])
    it=pd.read_csv(out/'interval_per_target.csv').set_index('target').loc[targets]
    close(it.coverage,coverage.mean(axis=0));close(it.mean_width,(z['interval_upper']-z['interval_lower']).mean(axis=0))
    checked('all_outer_inner_proper_calibration_roles_exact_and_disjoint')
    checked('persisted_model_training_statistics_and_forest_specs')
    checked('all_5_calibrators_residual_quantiles_coverage_and_api_replay')
    checked('training_only_ood_robust_z_and_loo_nearest_neighbor_recomputed')
    # Candidate/leaf tie and negative standardized-MSE arithmetic.
    for (context,fold),a in tuning.groupby(['context','outer_fold'],sort=False):
        candidates=[]
        for name,g in a.groupby('candidate',sort=False):
            mean=g.groupby('leaf').score.mean()
            maxscore=mean.max();leaves=[int(i) for i,v in mean.items() if maxscore-v<=1e-12]
            leaf=8 if 8 in leaves else min(leaves)
            sr=selection[(selection.context==context)&(selection.outer_fold==fold)&(selection.candidate==name)].iloc[0]
            assert int(sr.leaf)==leaf;close(sr.score,mean.loc[leaf])
            candidates.append((name,float(mean.loc[leaf])))
        high=max(v for _,v in candidates)
        eligible=[name for name,v in candidates if high-v<=1e-12]
        winner=min(eligible,key=protocol['q1']['tie_order'].index)
        assert selection[(selection.context==context)&(selection.outer_fold==fold)&selection.selected].candidate.tolist()==[winner]
    checked('all_inner_score_means_shared_leaf_and_deterministic_selection_rules')
    for name,p in pred.items():
        expected=np.mean([np.mean(np.sqrt(np.mean((y[folds==f]-p[folds==f])**2,axis=0))/y[folds!=f].std(axis=0)) for f in range(1,6)])
        close(table.loc[name,'primary_fold_macro_nrmse'],expected)
        close(table.loc[name,'legacy_pooled_macro_nrmse'],np.mean(np.sqrt(np.mean((y-p)**2,axis=0))/y.std(axis=0)))
        close(table.loc[name,'rmse'],np.sqrt(np.mean((y-p)**2)))
        close(table.loc[name,'mae'],np.abs(y-p).mean())
    close(pred['JointET'],pred['LegacyExtraTrees'])
    checked('all_candidate_primary_secondary_metrics_recomputed_and_joint_matches_v1')
    # Missingness is deterministically replayed from training-only anchor probabilities.
    missing=np.load(out/'missingness.npz',allow_pickle=False)
    ms=pd.read_csv(out/'missingness_fold.csv')
    for pos,(fold,mi,ri,base,derived) in enumerate(missing['specs']):
        fold,mi,ri,base,derived=map(int,(fold,mi,ri,base,derived))
        rate=protocol['q1']['missingness']['rates'][ri];mechanism=['MCAR','MAR'][mi]
        assert derived==base+100*fold+10000*(mi*3+ri)
        tr=np.flatnonzero(folds!=fold);te=np.flatnonzero(folds==fold)
        original=x.iloc[te].to_numpy(float);obs=np.isfinite(original)
        anchor=features.index('ethanol..v.v.');threshold=float(x.iloc[tr].iloc[:,anchor].median())
        high_fraction=float((x.iloc[tr].iloc[:,anchor]>threshold).mean())
        low=rate/(1+2*high_fraction) if mechanism=='MAR' else rate
        high=3*low if mechanism=='MAR' else rate
        prob=np.where(x.iloc[te].iloc[:,anchor].to_numpy()>threshold,high,low)[:,None]
        mask=(np.random.RandomState(derived).uniform(size=original.shape)<prob)&obs
        if mechanism=='MAR':mask[:,anchor]=False
        assert np.array_equal(mask,missing['masks'][pos]) and not (mask&~obs).any()
        row=ms[(ms.outer_fold==fold)&(ms.mechanism==mechanism)&(ms.rate==rate)&(ms.base_seed==base)].iloc[0]
        assert int(row.masked_cells)==mask.sum();close(row.low_probability,low);close(row.high_probability,high)
        modified=original.copy();modified[mask]=np.nan
        pp=outer_bundles[fold]['model'].predict(pd.DataFrame(modified,index=x.index[te],columns=features))
        close(pp,missing['predictions'][pos])
        close(row.macro_nrmse,np.mean(np.sqrt(np.mean((y[te]-pp)**2,axis=0))/y[tr].std(axis=0)))
    checked('all_90_missingness_masks_seeds_predictions_and_fold_metrics_replayed')
    # Fixed style-group membership and full250 fit are isolated from main evaluation.
    for f,(tr,te) in enumerate(GroupKFold(5).split(x,y,chem.tasting_category_fine),1):
        assert not set(chem.tasting_category_fine.iloc[tr])&set(chem.tasting_category_fine.iloc[te])
        assert np.array_equal(role('style_extrapolation',f,'train'),tr)
        assert np.array_equal(role('style_extrapolation',f,'test'),te)
    checked('style_extrapolation_has_disjoint_fine_styles_all_five_folds')
    allidx=np.arange(250);assert np.array_equal(role('deployment',0,'full_train'),allidx)
    inner_roles('deployment',0,allidx,20261023+100)
    full=joblib.load(out/'point_model.joblib');inspect_fit(full,allidx)
    fitted=pd.read_csv(out/'predictions_fitted_processed.csv')
    close(predict_profiles(chem,model_path=out/'point_model.joblib'),fitted[targets])
    try:predict_profiles(chem.drop(columns=features[0]),model_path=out/'point_model.joblib')
    except ValueError:pass
    else:raise AssertionError('Missing-column API must reject')
    bad=chem.head(1).copy();bad.loc[bad.index[0],features[0]]=np.inf
    try:predict_profiles(bad,model_path=out/'point_model.joblib')
    except ValueError:pass
    else:raise AssertionError('Infinite input API must reject')
    try:predict_profiles(chem.head(1),model_path=out/'calibrator_1.joblib')
    except ValueError:pass
    else:raise AssertionError('Point API must reject interval-role bundle')
    checked('fresh_joblib_loading_full_point_api_error_handling_and_role_separation')
    raw=pd.read_csv(out/'original_raw_0_6_UNIDENTIFIABLE.csv')
    assert raw[targets].isna().all().all()
    checked('raw_0_6_outputs_all_NA')
    groups=pd.read_csv(out/'target_groups.csv')
    assert sorted(groups.target)==sorted(targets) and groups.target.is_unique
    checked('five_report_groups_partition_all_50_targets')
    manifest=json.loads((out/'run_manifest.json').read_text())
    assert manifest['protocol_sha256']==EXPECTED
    for p,h in manifest['input_sha256'].items():assert sha(ROOT/p)==h
    for p,h in manifest['source_sha256'].items():assert sha(ROOT/p)==h
    for name,h in manifest['scientific_artifact_sha256'].items():assert sha(out/name)==h
    checked('source_input_protocol_and_scientific_artifact_hashes_match')
    result={'passed':True,'checks':checks,'n_checks':len(checks),'protocol_sha256':EXPECTED,
            'main_primary':float(table.loc['NestedSelector','primary_fold_macro_nrmse']),
            'interval_marginal_coverage':float(coverage.mean()),
            'not_a_claim':'Numerical/role checks do not establish raw-score recovery, external validation or joint/OOD coverage.'}
    (out/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
```

=== B.36 code/research\_v2/q2\_research.py
<b.36-coderesearch_v2q2_research.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Frozen Q2 v2 exploratory reanalysis. Python 3.9; local read-only inputs.

Only code/research_v2/q2* and output/research_v2/q2/ belong to this line.
No official GBM/SHAP sheets, Q1 predictions, network-based outcome screening,
external data uploads, package installs, or modifications of legacy artifacts.
"""
import os
for _key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[_key] = '1'

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy import linalg, stats
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform
import sklearn
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import r2_score
from threadpoolctl import threadpool_limits, threadpool_info
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[3]
TRACK = ROOT / '赛道A-啤酒'
CODE = TRACK / 'code' / 'research_v2'
OUT = TRACK / 'output' / 'research_v2' / 'q2'
OLD = TRACK / 'output' / 'q2'
EVIDENCE = TRACK / 'output' / 'research_v2' / 'evidence'
DATA = ROOT / '题目' / '初赛赛题' / '赛道A' / '附件'
PROTOCOL = CODE / 'protocol.json'
EXPECTED_PROTOCOL = '640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
SEED = 20261023
METHODS = ['style_rank_correlation', 'style_rank_ridge', 'consensus']
SCHEMES = ['style_stratified', 'ordinary_pairs']
THRESHOLDS = [0.6, 0.7, 0.8]
REVIEW_URL = 'https://www.mdpi.com/2304-8158/14/24/4287'
ARTICLE_URL = 'https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/'
PUBLIC_METADATA = 'https://zenodo.org/records/10653704'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(frame, filename):
    path = OUT / filename
    # Fixed gzip mtime avoids needless compression-only replay differences.
    comp = {'method': 'gzip', 'mtime': 0} if str(filename).endswith('.gz') else None
    frame.to_csv(path, index=False, encoding='utf-8-sig', compression=comp)


def dump(obj, filename):
    (OUT / filename).write_text(json.dumps(obj, ensure_ascii=False, indent=2,
                                         allow_nan=False) + '\n', encoding='utf-8')


def dot(a, b):
    # scipy BLAS avoids NumPy/Accelerate spurious FP-status warnings observed in v1.
    z = linalg.blas.dgemm(alpha=1.0, a=np.asarray(a, dtype=float),
                         b=np.asarray(b, dtype=float))
    assert np.isfinite(z).all()
    return z


def rankz(a):
    a = np.asarray(a, dtype=float)
    med = np.nanmedian(a, axis=0)
    assert np.isfinite(med).all(), 'All-missing resample column; stop, do not drop it'
    filled = np.where(np.isnan(a), med, a)
    z = stats.rankdata(filled, method='average', axis=0)
    z -= z.mean(axis=0)
    sd = np.sqrt(np.mean(z * z, axis=0))
    return z / np.where(sd > 1e-12, sd, 1.0)


def residualize(a, styles):
    z = a.copy()
    for style in np.unique(styles):
        ix = np.flatnonzero(styles == style)
        z[ix] -= z[ix].mean(axis=0)
    return z


def ranks_desc(a):
    return np.argsort(np.argsort(-a, axis=0, kind='stable'), axis=0,
                     kind='stable') + 1


def top3(a):
    return np.argsort(-a, axis=0, kind='stable')[:3]


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b)


def fit(X, Y, styles):
    """Full resample fit: median, ranks, style projection, ridge, all-p ranking.

    Ridge uses residuals of original rank-z variables without a second scaling:
    min ||M_style rankz(Y) - M_style rankz(X) B||^2 + 25 ||B||^2.
    Correlation additionally divides by residual L2 norms. Both signs retained.
    """
    x, y = rankz(X), rankz(Y)
    xr, yr = residualize(x, styles), residualize(y, styles)
    nx, ny = np.sqrt((xr * xr).sum(0)), np.sqrt((yr * yr).sum(0))
    denominator = nx[:, None] * ny[None, :]
    cross = dot(xr.T, yr)
    adjusted = np.divide(cross, denominator, out=np.zeros_like(cross),
                         where=denominator > 1e-12)
    beta = linalg.cho_solve(linalg.cho_factor(dot(xr.T, xr) + 25 * np.eye(X.shape[1])), cross)
    marginal = dot(x.T, y) / len(x)
    C = np.clip(dot(x.T, x) / len(x), -1, 1)
    np.fill_diagonal(C, 1)
    rank_corr, rank_ridge = ranks_desc(np.abs(adjusted)), ranks_desc(np.abs(beta))
    meanrank = (rank_corr + rank_ridge) / 2.0
    scores = [np.abs(adjusted), np.abs(beta), -meanrank]
    return dict(adjusted=adjusted, beta=beta, marginal=marginal, correlation=C,
                meanrank=meanrank, scores=scores, tops=np.asarray([top3(a) for a in scores]),
                ranks=np.asarray([ranks_desc(a) for a in scores]),
                zero_residual_X=(nx <= 1e-12), zero_residual_Y=(ny <= 1e-12),
                xr=xr, yr=yr)


def cluster(C, threshold):
    distance = np.clip(1.0 - np.abs(C), 0.0, 1.0)
    np.fill_diagonal(distance, 0)
    z = linkage(squareform(distance, checks=False), method='complete')
    raw_labels = fcluster(z, t=1.0-threshold, criterion='distance')
    # Deterministic reference IDs follow first feature position, not scipy labels.
    groups = [np.flatnonzero(raw_labels == k) for k in np.unique(raw_labels)]
    groups.sort(key=lambda g: int(g[0]))
    labels = np.zeros(len(C), dtype=np.int16)
    for g, indices in enumerate(groups):
        labels[indices] = g
        if len(indices) > 1:
            assert np.min(np.abs(C[np.ix_(indices, indices)])) >= threshold - 1e-10
    return labels, groups


def group_id(threshold, g):
    return 'G%02d_%03d' % (round(threshold*100), g+1)


def match_groups(reference, rebuilt):
    # Directional best Jaccard, all ties reported; not one-to-one matching.
    R = np.zeros((len(reference), sum(map(len, reference))), dtype=int)
    B = np.zeros((len(rebuilt), R.shape[1]), dtype=int)
    for k, members in enumerate(reference): R[k, members] = 1
    for k, members in enumerate(rebuilt): B[k, members] = 1
    overlap = R @ B.T
    union = R.sum(1)[:, None] + B.sum(1)[None, :] - overlap
    J = overlap / union
    best = np.argmax(J, axis=1)
    return best, J, overlap


def wilson(counts, B):
    phat = np.asarray(counts) / B
    den = 1 + 1.96**2 / B
    center = (phat + 1.96**2/(2*B)) / den
    half = 1.96 * np.sqrt(phat*(1-phat)/B + 1.96**2/(4*B*B)) / den
    return center-half, center+half


def load_inputs():
    assert sha(PROTOCOL) == EXPECTED_PROTOCOL, 'Frozen protocol fingerprint changed'
    protocol = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    score_gate = json.loads((EVIDENCE/'score_identification_gate.json').read_text(encoding='utf-8'))
    assert score_gate['original_0_6_identified'] is False
    raw, yraw = pd.read_csv(DATA/'1.csv'), pd.read_csv(DATA/'4.csv')
    mapping = pd.read_csv(OLD/'feature_mapping.csv').fillna('')
    assert mapping.feature.tolist() == raw.columns[3:].tolist()
    assert raw.beer.is_unique and yraw.beer.is_unique
    yraw = yraw.set_index('beer').loc[raw.beer].reset_index()
    assert (raw.tasting_category_fine == yraw.tasting_category_fine).all()
    candidates = mapping[mapping.feature_type == 'individual_compound'].copy().reset_index(drop=True)
    names, targets = candidates.feature.tolist(), yraw.columns[3:].tolist()
    assert len(names) == 217 and len(targets) == 50 and len(raw) == 250
    X, Y = raw[names].to_numpy(float), yraw[targets].to_numpy(float)
    assert np.isfinite(Y).all()
    styles = raw.tasting_category_fine.astype(str).to_numpy()
    folds = pd.read_csv(TRACK/'output'/'q1'/'cv_folds.csv')
    assert folds.beer.is_unique and len(folds) == len(raw)
    folds = folds.set_index('beer').loc[raw.beer].reset_index()
    assert sorted(folds.outer_fold.unique()) == [1, 2, 3, 4, 5]
    return protocol, raw, mapping, candidates, names, targets, X, Y, styles, folds


def chemical_sources():
    # Sources were fetched/read on 2026-10-23; numerical thresholds deliberately
    # not imported from this review, whose ranges differ by matrix and method.
    claims = [
        ('C01', 'X2.3.butanedione', ['diacetyl'], '2.4 Buttery',
         'Diacetyl (2,3-butanedione) imparts buttery or butterscotch aroma.'),
        ('C02', 'DMS', ['dms'], '2.7 Cooked Vegetable',
         'DMS is described as sweetcorn/cooked vegetable; style and matrix affect perception.'),
        ('C03', 'X4VG', ['X4vg', 'clove'], '2.21 Spicy, Clove',
         '4-vinylguaiacol can impart clove/spicy notes; it is style-dependent.'),
        ('C04', 'eugenol', ['clove'], '2.21 Spicy, Clove',
         'Eugenol has clove and other odour descriptors; it is not uniquely clove.'),
        ('C05', 'X.E..2.nonenal', ['t2n'], '2.16 Oxidised',
         'trans-2-nonenal is associated with cardboard/papery beer staling notes.'),
        ('C06', 'isopentyl_acetate', ['A_esters_isoaa', 'F_esters_isoaa'], '2.8 Estery, Fruity',
         'Isoamyl acetate has banana/fruity descriptors; interactions and thresholds matter.'),
        ('C07', 'ethyl_acetate', ['A_esters_ethac', 'F_esters_ethac'], '2.19 Solvent-like; 2.6 Cidery',
         'Ethyl acetate can have solvent-like character at high concentration and fruity notes at lower concentration.'),
        ('C08', 'phenethyl_acetate', ['A_esters_flower', 'F_esters_flower'], '2.8 Estery, Fruity',
         'Phenylethyl acetate imparts rose/floral/fruity notes; it is not the same molecule as ethyl phenylacetate.'),
        ('C09', 'phenethyl_alcohol', ['A_esters_flower', 'F_esters_flower'], '2.2 Alcoholic',
         '2-phenylethyl alcohol is described as sweet/rose-like; not an ester.'),
        ('C10', 'linalool', ['A_hops_all', 'F_hops_all', 'A_hops_citrus', 'F_hops_citrus'], '2.10 Hoppy',
         'Linalool is among hop aroma compounds with floral/citrus descriptors.'),
        ('C11', 'geraniol', ['A_hops_all', 'F_hops_all'], '2.10 Hoppy',
         'Geraniol is among hop aroma compounds with floral/rose descriptors.'),
        ('C12', 'lactic_acid.mg.L.', ['lactic', 'acidity'], '2.20 Sour Milk, Lactic, Acetic',
         'Lactic acid is associated with lactic/sour character; sour styles differ.'),
        ('C13', 'acetic_acid.g.L.', ['acetic', 'acidity'], '2.20 Sour Milk, Lactic, Acetic',
         'Acetic acid is associated with acetic/sour character; no universal defect designation.'),
        ('C14', 'ethanol..v.v.', ['alcohol'], '2.2 Alcoholic',
         'Ethanol and higher alcohols contribute alcoholic character.'),
    ]
    rows = [dict(source_id=i, feature=f, targets=ts, locator=loc, claim=claim,
                 source_url=REVIEW_URL, accessed='2026-10-23', evidence_type='external_review_not_this_dataset_validation',
                 boundary='Descriptor-level plausibility only; no concentration/OAV, sign, causality or unique-attribution claim.')
            for i, f, ts, loc, claim in claims]
    rows += [dict(source_id='C15', feature='ethanol..v.v.', targets=['body'], locator='Results / Tasting panel assessments of specific flavors correlate with chemical composition',
                  claim='The original study reports ethanol and glycerol associations with perceived body; this is the SAME dataset, not external replication.',
                  source_url=ARTICLE_URL+'#Sec5', accessed='2026-10-23', evidence_type='same_dataset_descriptive_context',
                  boundary='Not independent confirmation; ethanol need not uniquely explain body.'),
             dict(source_id='C16', feature='CO2.PSI.', targets=['co2'], locator='Chemical dataset / Sample preparation',
                  claim='The original assay measures pressure to calculate CO2; chemical identity matches carbonation but pressure is not sensory intensity.',
                  source_url=ARTICLE_URL+'#Sec14', accessed='2026-10-23', evidence_type='same_study_assay_identity',
                  boundary='Measurement identity, not an independent sensory validation or dose-response estimate.')]
    return rows


def chemistry_label(target, feature, sources, origin):
    matching = [s for s in sources if s['feature'] == feature and target in s['targets']]
    if matching:
        return ('descriptor_level_plausible_not_proven', ' | '.join(s['source_id'] for s in matching),
                ' | '.join(dict.fromkeys(s['source_url'] for s in matching)),
                ' | '.join(s['claim'] for s in matching))
    if 'hops' in target and origin == 'Hops':
        return ('origin_family_only_not_single_molecule_evidence', '', ARTICLE_URL+'#Sec3',
                'Hop origin is family-level context only; this molecule/descriptor attribution is unverified.')
    if 'malt' in target and origin == 'Malt':
        return ('origin_family_only_not_single_molecule_evidence', '', ARTICLE_URL+'#Sec3',
                'Malt origin is family-level context only; not evidence this molecule directly generates this attribute.')
    return ('proxy_or_unverified', '', '',
            'Statistical candidate only; no source-verified direct chemical explanation for this exact pair.')


def bootstrap(X, Y, styles, reference, targets, names, B):
    p, t = X.shape[1], Y.shape[1]
    counts = np.zeros((2, 3, p, t), dtype=np.int32)
    positive = np.zeros((2, 2, p, t), dtype=np.int32)
    indices = np.zeros((2, B, len(X)), dtype=np.int16)
    chosen = np.zeros((2, B, 3, 3, t), dtype=np.int16)
    boot_labels = np.zeros((2, B, 3, p), dtype=np.int16)
    fixed_group_counts, matched_group_counts = {}, {}
    for si in range(2):
        for hi, h in enumerate(THRESHOLDS):
            shape = (3, len(reference[h][1]), t)
            fixed_group_counts[si, hi] = np.zeros(shape, dtype=np.int32)
            matched_group_counts[si, hi] = np.zeros(shape, dtype=np.int32)
    selection_rows, match_rows, agreement = [], [], []
    base = fit(X, Y, styles)
    style_indices = [np.flatnonzero(styles == s) for s in np.unique(styles)]
    zero_diagnostics = []
    for si, scheme in enumerate(SCHEMES):
        # Independent deterministic streams; exact seed mapping recorded in manifest.
        rng = np.random.default_rng(SEED + si)
        for b in range(B):
            ix = np.concatenate([rng.choice(g, size=len(g), replace=True) for g in style_indices]) if si == 0 else rng.integers(0, len(X), size=len(X))
            indices[si, b] = ix
            model = fit(X[ix], Y[ix], styles[ix])
            chosen[si, b] = model['tops']
            positive[si, 0] += model['adjusted'] > 0
            positive[si, 1] += model['beta'] > 0
            zero_diagnostics.append((scheme, b, int(model['zero_residual_X'].sum()), int(model['zero_residual_Y'].sum()), len(np.unique(styles[ix]))))
            selected_masks = np.zeros((3, p, t), dtype=bool)
            for m, method in enumerate(METHODS):
                for ti, target in enumerate(targets):
                    ff = model['tops'][m, :, ti]
                    counts[si, m, ff, ti] += 1
                    selected_masks[m, ff, ti] = True
                    for rank, f in enumerate(ff, 1):
                        selection_rows.append((scheme, b, method, target, rank, names[f]))
            for ti, target in enumerate(targets):
                agreement.append((scheme, b, target,
                                  jaccard(model['tops'][0, :, ti], model['tops'][1, :, ti]),
                                  jaccard(model['tops'][2, :, ti], base['tops'][2, :, ti])))
            for hi, h in enumerate(THRESHOLDS):
                rebuilt_labels, rebuilt = cluster(model['correlation'], h)
                boot_labels[si, b, hi] = rebuilt_labels
                reference_groups = reference[h][1]
                best, J, overlaps = match_groups(reference_groups, rebuilt)
                reverse = np.argmax(J, axis=0)
                for g, members in enumerate(reference_groups):
                    bg = int(best[g]); local_members = rebuilt[bg]
                    fixed_group_counts[si, hi][:, g] += selected_masks[:, members].any(axis=1)
                    matched_group_counts[si, hi][:, g] += selected_masks[:, local_members].any(axis=1)
                    match_rows.append((scheme, b, h, group_id(h, g), bg,
                                       len(members), len(local_members), int(overlaps[g, bg]),
                                       float(J[g, bg]), int(np.isclose(J[g], J[g, bg], atol=1e-12).sum()),
                                       int((overlaps[g] > 0).sum()), int((overlaps[:, bg] > 0).sum()),
                                       bool(reverse[bg] == g), bool(J[g, bg] == 1.0)))
            if (b+1) % 25 == 0:
                print('%s bootstrap %d/%d' % (scheme, b+1, B), flush=True)
    save(pd.DataFrame(selection_rows, columns=['scheme','bootstrap','method','target','rank','feature']), 'bootstrap_top3_selections.csv.gz')
    matches = pd.DataFrame(match_rows, columns=['scheme','bootstrap','abs_rho_threshold','reference_group','rebuilt_group_index_0_based','reference_size','rebuilt_size','intersection','jaccard','best_tie_count','reference_split_count','rebuilt_merge_count','mutual_best','exact_membership'])
    save(matches, 'bootstrap_group_matches.csv.gz')
    agreement = pd.DataFrame(agreement, columns=['scheme','bootstrap','target','correlation_ridge_jaccard','consensus_vs_full_jaccard'])
    save(agreement, 'bootstrap_jaccard.csv')
    save(pd.DataFrame(zero_diagnostics, columns=['scheme','bootstrap','zero_residual_X','zero_residual_Y','observed_styles']), 'bootstrap_degeneracy.csv')
    np.savez_compressed(OUT/'bootstrap_arrays.npz', row_indices=indices, selections=chosen,
                        rebuilt_group_labels=boot_labels, counts=counts, positive_sign_counts=positive,
                        schemes=np.asarray(SCHEMES), methods=np.asarray(METHODS),
                        thresholds=np.asarray(THRESHOLDS), features=np.asarray(names), targets=np.asarray(targets))
    return counts, positive, fixed_group_counts, matched_group_counts, matches, agreement


def nonlinear_crosscheck(X, Y, styles, raw, folds, groups, names, targets):
    """Same legacy folds, 64-tree multi-output forest, one within-style permutation.

    Reference groups use full X only, not Y. They are deliberately transductive
    *descriptive sets*, not a train-only group-selection algorithm. No group
    construction or test outcomes tunes the trained forest. Singleton groups
    reuse the individual permutation, so they are numerically identical.
    """
    p, t = X.shape[1], Y.shape[1]
    col_effects, group_effects = np.zeros((5,p,t)), np.zeros((5,len(groups),t))
    oof, oof_mean = np.zeros_like(Y), np.zeros_like(Y)
    perm_rows, style_rows, mappings, loss_rows, preprocessing = [], [], [], [], []
    for fi, fold in enumerate(range(1,6)):
        tr = np.flatnonzero(folds.outer_fold.to_numpy() != fold)
        te = np.flatnonzero(folds.outer_fold.to_numpy() == fold)
        med = np.nanmedian(X[tr],axis=0)
        train, test = np.where(np.isnan(X[tr]),med,X[tr]), np.where(np.isnan(X[te]),med,X[te])
        mu, sd = Y[tr].mean(0), Y[tr].std(0,ddof=0)
        sd = np.where(sd > 1e-12, sd, 1)
        ytrain, ytest = (Y[tr]-mu)/sd, (Y[te]-mu)/sd
        model = ExtraTreesRegressor(n_estimators=64, min_samples_leaf=3,
                                    max_features=0.7, random_state=SEED, n_jobs=1)
        model.fit(train, ytrain)
        pred = model.predict(test)
        baseline = np.mean((pred-ytest)**2,axis=0)
        oof[te] = pred*sd+mu; oof_mean[te] = mu
        teststyles = styles[te]
        bystyle = [(s,np.flatnonzero(teststyles==s)) for s in np.unique(teststyles)]
        for s, ii in bystyle:
            style_rows.append((fold,s,len(ii),len(ii)>=2, len(ii) if len(ii)==1 else 0))
        for ti,target in enumerate(targets):
            loss_rows.append((fold,target,len(tr),len(te),sd[ti],baseline[ti],np.mean(ytest[:,ti]**2)))
        preprocessing.append(dict(fold=fold,training_beers=raw.beer.iloc[tr].tolist(),test_beers=raw.beer.iloc[te].tolist(),
                                  X_median=med.tolist(),Y_mean=mu.tolist(),Y_sd=sd.tolist()))
        rng = np.random.default_rng(SEED+10000+fold)
        individual_perms = []
        def make_permutation():
            perm = np.arange(len(te))
            for _, ii in bystyle: perm[ii] = rng.permutation(ii)
            return perm
        def audit_perm(kind, identity, members, perm):
            different = test[:,members] != test[perm][:,members]
            for s,ii in bystyle:
                perm_rows.append((fold,kind,identity,s,len(ii),len(members),int((perm[ii]!=ii).sum()),
                                  int(different[ii].any(axis=1).sum()),int(different[ii].sum()),len(ii)==1))
            for local, source in enumerate(perm):
                mappings.append((fold,kind,identity,int(raw.beer.iloc[te[local]]),int(raw.beer.iloc[te[source]]),
                                 teststyles[local],bool(local!=source)))
        for f, name in enumerate(names):
            perm = make_permutation(); individual_perms.append(perm)
            altered = test.copy(); altered[:,f] = test[perm,f]
            pp = model.predict(altered)
            col_effects[fi,f] = np.mean((pp-ytest)**2,axis=0)-baseline
            audit_perm('individual',name,[f],perm)
        for g,members in enumerate(groups):
            if len(members)==1:
                f=int(members[0]); perm=individual_perms[f]
                group_effects[fi,g] = col_effects[fi,f]
            else:
                perm=make_permutation(); altered=test.copy()
                altered[:,members] = test[perm][:,members]
                group_effects[fi,g] = np.mean((model.predict(altered)-ytest)**2,axis=0)-baseline
            audit_perm('reference_group',group_id(.7,g),members,perm)
        print('nonlinear fold %d/5 complete' % fold,flush=True)
    individual, grouped = [], []
    for fi,fold in enumerate(range(1,6)):
        for f,name in enumerate(names):
            for ti,target in enumerate(targets): individual.append((fold,target,name,col_effects[fi,f,ti]))
        for g,_ in enumerate(groups):
            for ti,target in enumerate(targets): grouped.append((fold,target,group_id(.7,g),group_effects[fi,g,ti]))
    save(pd.DataFrame(individual,columns=['fold','target','feature','delta_train_standardized_MSE']), 'nonlinear_individual_fold_importance.csv.gz')
    save(pd.DataFrame(grouped,columns=['fold','target','group','delta_train_standardized_MSE']), 'nonlinear_group_fold_importance.csv.gz')
    perm_audit = pd.DataFrame(perm_rows,columns=['fold','kind','id','style','style_n','n_columns','assigned_rows_moved','rows_with_changed_values','changed_cells','singleton_unperturbable'])
    save(perm_audit,'permutation_effective_counts.csv.gz')
    save(pd.DataFrame(mappings,columns=['fold','kind','id','destination_beer','source_beer','style','assigned_row_moved']), 'permutation_row_mappings.csv.gz')
    style_table=pd.DataFrame(style_rows,columns=['fold','style','held_out_n','can_shuffle','singleton_unperturbable_n'])
    save(style_table,'permutation_style_counts.csv')
    save(pd.DataFrame(loss_rows,columns=['fold','target','train_n','test_n','train_Y_sd','baseline_train_standardized_MSE','mean_train_standardized_MSE']), 'nonlinear_fold_losses.csv')
    predictions=[]
    for i,beer in enumerate(raw.beer):
        for ti,target in enumerate(targets): predictions.append((beer,int(folds.outer_fold.iloc[i]),target,Y[i,ti],oof[i,ti],oof_mean[i,ti]))
    save(pd.DataFrame(predictions,columns=['beer','fold','target','observed','forest_prediction','training_mean_prediction']), 'nonlinear_oof_predictions.csv')
    np.savez_compressed(OUT/'nonlinear_arrays.npz',individual=col_effects,groups=group_effects,
                        predictions=oof,mean_predictions=oof_mean)
    dump(preprocessing,'nonlinear_train_preprocessing.json')
    metrics=dict(forest_pooled_macro_R2=float(r2_score(Y,oof,multioutput='uniform_average')),
                 mean_pooled_macro_R2=float(r2_score(Y,oof_mean,multioutput='uniform_average')),
                 forest_pooled_RMSE=float(np.sqrt(np.mean((Y-oof)**2))),
                 unperturbable_rows_in_test_folds=int(style_table.singleton_unperturbable_n.sum()),
                 individual_negative_mean_impacts=int((col_effects.mean(0)<0).sum()),
                 individual_nonpositive_mean_impacts=int((col_effects.mean(0)<=0).sum()),
                 group_negative_mean_impacts=int((group_effects.mean(0)<0).sum()),
                 assigned_rows_moved_fraction=float(perm_audit.assigned_rows_moved.sum()/perm_audit.style_n.sum()),
                 changed_rows_fraction=float(perm_audit.rows_with_changed_values.sum()/perm_audit.style_n.sum()),
                 permutation_repeats=1)
    return col_effects,group_effects,metrics,style_table,perm_audit


def build_outputs(raw,mapping,candidates,names,targets,X,Y,styles,folds,base,reference,
                  counts,positive,fixed_counts,matched_counts,matches,agreement,
                  col_effects,group_effects,B,sources):
    save(mapping,'feature_mapping.csv')
    sample=raw[['beer','tasting_category_fine']].copy();sample['outer_fold']=folds.outer_fold
    save(sample,'sample_roles.csv')
    membership=[]
    for h in THRESHOLDS:
        labels,groups=reference[h]
        for g,members in enumerate(groups):
            for f in members:
                membership.append((h,group_id(h,g),len(members),names[f],int(f)))
    save(pd.DataFrame(membership,columns=['abs_rho_threshold','group','group_size','feature','candidate_index_0_based']), 'reference_group_membership.csv')
    dump(sources,'chemical_source_ledger.json')
    evidence=[]; cols_mean=col_effects.mean(0); cols_ranks=ranks_desc(cols_mean)
    rank_marginal=ranks_desc(np.abs(base['marginal']))
    lo,hi=wilson(counts[0,2],B)
    for ti,target in enumerate(targets):
        for f,name in enumerate(names):
            mr=candidates.iloc[f]
            chem,sourceids,urls,explain=chemistry_label(target,name,sources,mr.origin)
            r=dict(target=target,feature=name,network_name=mr.network_name,feature_type=mr.feature_type,
                   origin=mr.origin,unit=mr.unit,group=group_id(.7,int(reference[.7][0][f])),
                   group_size=len(reference[.7][1][int(reference[.7][0][f])]),
                   imputed_marginal_rank_correlation=base['marginal'][f,ti],
                   marginal_rank=int(rank_marginal[f,ti]), style_adjusted_rank_correlation=base['adjusted'][f,ti],
                   style_adjusted_rank_ridge_beta=base['beta'][f,ti],mean_rank=base['meanrank'][f,ti],
                   marginal_adjusted_sign_flip=bool(base['marginal'][f,ti]*base['adjusted'][f,ti]<0),
                   adjusted_ridge_sign_disagreement=bool(base['adjusted'][f,ti]*base['beta'][f,ti]<0),
                   frequency_wilson_low=lo[f,ti],frequency_wilson_high=hi[f,ti],
                   nonlinear_mean_delta_MSE=cols_mean[f,ti],nonlinear_delta_MSE_fold_sd=col_effects[:,f,ti].std(ddof=1),
                   nonlinear_positive_folds=int((col_effects[:,f,ti]>0).sum()),nonlinear_rank=int(cols_ranks[f,ti]),
                   chemistry_level=chem,source_ids=sourceids,source_urls=urls,chemical_boundary=explain,
                   missing_count=int(np.isnan(X[:,f]).sum()),n_available_pairs=int(np.isfinite(X[:,f]).sum()))
            for m,method in enumerate(METHODS):
                r[method+'_rank']=int(base['ranks'][m,f,ti])
                r[method+'_stratified_frequency']=counts[0,m,f,ti]/B
                r[method+'_ordinary_frequency']=counts[1,m,f,ti]/B
            for m,method in enumerate(METHODS[:2]):
                r[method+'_stratified_positive_sign_frequency']=positive[0,m,f,ti]/B
                r[method+'_ordinary_positive_sign_frequency']=positive[1,m,f,ti]/B
            evidence.append(r)
    evidence=pd.DataFrame(evidence)
    tops=[]
    for ti,target in enumerate(targets):
        for rank,f in enumerate(base['tops'][2,:,ti],1):
            r=evidence[(evidence.target==target)&(evidence.feature==names[f])].iloc[0].to_dict()
            r['rank']=rank; tops.append(r)
    tops=pd.DataFrame(tops)
    save(evidence,'all_compound_target_evidence.csv')
    save(tops,'top3_all_50_dimensions.csv')
    save(evidence[evidence.marginal_adjusted_sign_flip], 'all_marginal_adjusted_sign_reversals.csv')
    save(tops[tops.marginal_adjusted_sign_flip], 'top3_marginal_adjusted_sign_reversals.csv')
    summarymatches=matches.groupby(['scheme','abs_rho_threshold','reference_group'],sort=False).agg(
        mean_jaccard=('jaccard','mean'),sd_jaccard=('jaccard','std'),min_jaccard=('jaccard','min'),
        exact_membership_frequency=('exact_membership','mean'),mutual_best_frequency=('mutual_best','mean'),
        mean_rebuilt_size=('rebuilt_size','mean'),ambiguous_best_frequency=('best_tie_count',lambda s:float((s>1).mean())),
        split_frequency=('reference_split_count',lambda s:float((s>1).mean())),
        merge_frequency=('rebuilt_merge_count',lambda s:float((s>1).mean()))).reset_index()
    save(summarymatches,'group_matching_uncertainty.csv')
    grows=[]
    for hi,h in enumerate(THRESHOLDS):
        for g,members in enumerate(reference[h][1]):
            gid=group_id(h,g)
            for ti,target in enumerate(targets):
                memberbest=members[np.argmin(base['meanrank'][members,ti])]
                r=dict(abs_rho_threshold=h,group=gid,group_size=len(members),target=target,
                       members=' | '.join(names[f] for f in members),best_ranked_member=names[memberbest],
                       best_member_mean_rank=base['meanrank'][memberbest,ti],
                       best_member_stratified_frequency=float(np.max(counts[0,2,members,ti]/B)),
                       nonlinear_group_mean_delta_MSE=float(group_effects[:,g,ti].mean()) if h==.7 else np.nan,
                       nonlinear_group_fold_sd=float(group_effects[:,g,ti].std(ddof=1)) if h==.7 else np.nan)
                for si,scheme in enumerate(SCHEMES):
                    for m,method in enumerate(METHODS):
                        r[scheme+'_'+method+'_fixed_any_frequency']=fixed_counts[si,hi][m,g,ti]/B
                        r[scheme+'_'+method+'_rebuilt_matched_any_frequency']=matched_counts[si,hi][m,g,ti]/B
                grows.append(r)
    group_evidence=pd.DataFrame(grows)
    save(group_evidence,'all_group_target_evidence.csv')
    candidates_by_target=[]
    for ti,target in enumerate(targets):
        for g in sorted(set(reference[.7][0][base['tops'][2,:,ti]])):
            rr=group_evidence[(group_evidence.abs_rho_threshold==.7)&(group_evidence.group==group_id(.7,int(g)))&(group_evidence.target==target)].iloc[0].to_dict()
            rr['primary_top3_members']=' | '.join(names[f] for f in base['tops'][2,:,ti] if reference[.7][0][f]==g)
            candidates_by_target.append(rr)
    save(pd.DataFrame(candidates_by_target),'top3_candidate_groups_all_50.csv')
    # Every prior appears whether or not the ranking supports it; no post-hoc insertion.
    controls=[]
    for s in sources:
        for target in s['targets']:
            rr=evidence[(evidence.target==target)&(evidence.feature==s['feature'])].iloc[0].to_dict()
            rr.update(chemical_prior_id=s['source_id'],prior_claim=s['claim'],prior_url=s['source_url'],
                      selected_primary_top3=bool(rr['consensus_rank']<=3),
                      counterexample_not_top3=bool(rr['consensus_rank']>3),
                      counterexample_nonpositive_adjusted=bool(rr['style_adjusted_rank_correlation']<=0),
                      counterexample_nonlinear_nonpositive=bool(rr['nonlinear_mean_delta_MSE']<=0))
            controls.append(rr)
    controls=pd.DataFrame(controls)
    save(controls,'chemical_prior_audit_and_counterexamples.csv')
    save(tops[tops.chemistry_level=='proxy_or_unverified'], 'unverified_primary_top3_counterexamples.csv')
    broad=mapping[mapping.feature_type!='analytical_internal_standard']
    wide=fit(raw[broad.feature].to_numpy(float),Y,styles)
    wide_rows,wide_compare=[],[]
    for ti,target in enumerate(targets):
        wn=[]
        for rank,f in enumerate(wide['tops'][2,:,ti],1):
            mr=broad.iloc[f];wn.append(mr.feature)
            wide_rows.append((target,rank,mr.feature,mr.feature_type,wide['adjusted'][f,ti],wide['beta'][f,ti],wide['meanrank'][f,ti]))
        primary=[names[f] for f in base['tops'][2,:,ti]]
        wide_compare.append((target,' | '.join(primary),' | '.join(wn),jaccard(primary,wn),sum(f not in names for f in wn)))
    save(pd.DataFrame(wide_rows,columns=['target','rank','feature','feature_type','adjusted_correlation','ridge_beta','mean_rank']), 'wide_candidate_top3.csv')
    wide_compare=pd.DataFrame(wide_compare,columns=['target','compound_only','including_pools','jaccard','noncompound_count'])
    save(wide_compare,'wide_candidate_sensitivity.csv')
    # Retain v1 as a historical method comparison, not a fresh validation score.
    legacy=pd.read_csv(OLD/'top3_all_50_dimensions.csv')
    agree=[]
    for ti,target in enumerate(targets):
        bt=base['tops'][:,:,ti]
        marg=top3(np.abs(base['marginal']))[:,ti]
        nonlin=top3(cols_mean)[:,ti]
        agree.append(dict(target=target,adjusted_correlation_ridge_jaccard=jaccard(bt[0],bt[1]),
                          consensus_marginal_jaccard=jaccard(bt[2],marg),
                          consensus_nonlinear_jaccard=jaccard(bt[2],nonlin),
                          consensus_legacy_jaccard=jaccard([names[f] for f in bt[2]],legacy[legacy.target==target].feature),
                          stratified_bootstrap_mean_jaccard=agreement[(agreement.scheme==SCHEMES[0])&(agreement.target==target)].consensus_vs_full_jaccard.mean(),
                          ordinary_bootstrap_mean_jaccard=agreement[(agreement.scheme==SCHEMES[1])&(agreement.target==target)].consensus_vs_full_jaccard.mean()))
    agree=pd.DataFrame(agree);save(agree,'method_agreement.csv')
    return evidence,tops,group_evidence,controls,agree,wide_compare,summarymatches


def figures(tops,groups,controls,agreement):
    # English labels make figures portable without installing CJK fonts.
    targets=tops.target.unique().tolist()
    fig,ax=plt.subplots(figsize=(19,17))
    for ti,target in enumerate(targets):
        for rank,(_,r) in enumerate(tops[tops.target==target].iterrows()):
            v=r.consensus_stratified_frequency
            ax.scatter(rank,ti,s=60+180*v,c=[plt.cm.viridis(v)])
            ax.text(rank+.06,ti,'%s %.1f%%'%(r.network_name,100*v),fontsize=7,va='center')
    ax.set(xticks=[0,1,2],xticklabels=['Top 1','Top 2','Top 3'],xlim=(-.2,3.2),yticks=range(len(targets)))
    ax.set_yticklabels(targets,fontsize=8);ax.invert_yaxis();ax.grid(axis='y',alpha=.15)
    ax.set_title('All 50 targets: style-adjusted compound Top 3\n200 style-stratified bootstrap selection frequencies; not causal or external validation')
    fig.tight_layout();fig.savefig(OUT/'top3_all_50_stability.png',dpi=170);plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(16,4.5))
    axs[0].hist(tops.consensus_stratified_frequency,bins=np.linspace(0,1,11),alpha=.7,label='Stratified')
    axs[0].hist(tops.consensus_ordinary_frequency,bins=np.linspace(0,1,11),histtype='step',lw=2,label='Ordinary')
    axs[0].set(xlabel='Top-3 selection frequency',ylabel='Primary pairs',title='200 + 200 refitted bootstrap');axs[0].legend()
    axs[1].scatter(tops.imputed_marginal_rank_correlation,tops.style_adjusted_rank_correlation,c=np.where(tops.marginal_adjusted_sign_flip,'#cc6677','#4477aa'),s=15)
    axs[1].axhline(0,color='gray',lw=.6);axs[1].axvline(0,color='gray',lw=.6)
    axs[1].set(xlabel='Marginal rank correlation',ylabel='Style-adjusted rank correlation',title='Direction sensitivity (selected 150)')
    axs[2].scatter(tops.consensus_stratified_frequency,tops.nonlinear_mean_delta_MSE,s=15,c='#4477aa')
    axs[2].axhline(0,color='#cc6677',lw=1);axs[2].set(xlabel='Linear consensus selection frequency',ylabel='Within-style permutation delta MSE',title='Different evidence can disagree')
    fig.tight_layout();fig.savefig(OUT/'stability_confounding_crosscheck.png',dpi=180);plt.close(fig)
    primary=groups[groups.abs_rho_threshold==.7].copy()
    fig,axs=plt.subplots(1,2,figsize=(12,5))
    big=primary[primary.group_size>1]
    axs[0].scatter(big.best_member_stratified_frequency,big.style_stratified_consensus_fixed_any_frequency,s=12,alpha=.4)
    axs[0].plot([0,1],[0,1],color='gray',lw=1)
    axs[0].set(xlabel='Most frequent individual in reference set',ylabel='Any-member reference-set frequency',title='Replacement sets: size advantage, not effect CI')
    cs=controls[controls.target.isin(['diacetyl','dms','X4vg','t2n','clove','A_esters_isoaa'])]
    labels=(cs.target+' / '+cs.network_name).tolist()
    axs[1].barh(range(len(cs)),cs.consensus_rank,color='#4477aa')
    axs[1].set(yticks=range(len(cs)),xlabel='Consensus rank (1=highest)',title='Chemical priors retained even if not Top 3')
    axs[1].set_yticklabels(labels,fontsize=7);axs[1].invert_yaxis()
    fig.tight_layout();fig.savefig(OUT/'replacement_sets_and_counterexamples.png',dpi=180);plt.close(fig)


def make_report(summary,tops,controls,groups,agreement,wide,match_summary):
    # Reporting illustrations only: all sets and all negative results remain saved.
    big=groups[(groups.abs_rho_threshold==.7)&(groups.group_size>1)].copy()
    big['set_minus_best_member_frequency']=big.style_stratified_consensus_fixed_any_frequency-big.best_member_stratified_frequency
    illustrations=big.sort_values(['set_minus_best_member_frequency','group','target'],ascending=[False,True,True]).head(5)
    save(illustrations,'replacement_set_illustrations.csv')
    md=['# Q2 v2：风格混杂、共线替代集合与化学反例','',
        '**探索性再分析，不是新外部验证、机制识别或因果结论。** 同一250啤酒、217明确分子候选、50个原作者处理后的品评响应；原始0–6仍不可恢复。未使用官方GBM/SHAP或Q1预测作解释标签。','',
        '## 1. 冻结方法与可复现边界',
        '- 冻结协议SHA256：`'+EXPECTED_PROTOCOL+'`。主seed=20261023；Python3.9，线程数1。所有输入与代码哈希、实际命令/版本见[manifest](<run_manifest.json>)。',
        '- 每次样本重采样内重新中位填补X、average秩转换和全样本rank-z，然后逐风格减均值。风格调整秩相关是残差Pearson相关；rank-ridge固定alpha25，在同一残差rank-z矩阵拟合，不二次标准化。前者为一对一条件关联，后者为全部217分子的同时收缩线性系数；都非因果调整，也不排除其他混杂。无零残差目标的证据才可计算相应关联，退化情况另记。',
        '- 主Top3按这两方法的绝对效应在全部217候选内各自排名后平均名次最小三项；原列序打破平局。所有有符号效应/分歧保留。没有图岭充当独立方法。',
        '- 主200次按风格分层pairs bootstrap保留每风格样本数，ordinary pairs200次为固定敏感性。每轮重算插补/秩/风格投影/岭/全候选Top3和分组，不是仅重算最终三项；原始抽样行序和全部选择存档。Wilson区间只描述固定经验分布与算法下B=200的Monte Carlo频率误差，不是效应量、因果或外部重现置信区间。',
        '- 共线替代组只看X：插补后Spearman，距离1−|rho| complete-link，.70主、.60/.80敏感性，包含所有单例组。不是连通分量/生化通路。每轮重建分组，参考组按最大Jaccard方向匹配，记录并列、拆分/合并、互为最佳和完整成员一致性。方向匹配非一一最优，低Jaccard不能硬视为同一集合。',
        '- 固定参考集合“任一成员入选”与每轮匹配集合入选频率并列；大组天然更易入选，绝非组效应置信。非线性整组置换另有含义，不能与选择频率互代。',
        '- 非线性交叉核验：沿用旧五折，每折训练内中位插补、训练Y均值/SD缩放，多输出ExtraTrees64树/leaf3/max_features.7/seed20261023，风格不进模型。外测按风格单列或整组同步置换1次；每目标delta MSE=(置换损失−原损失)，以训练Y-SD²为分母，五折等权；保留负数。单例组复用对应单列置换，避免噪声差与重复计算。',
        '- **参考分组是全X的描述性固定集合，包含外测X分布信息；不是折内估计的可部署分组算法。** 不看Y、不调预测器，结果仅是这个固定集合上的OOF预测依赖诊断，不能声称训练内组选择的无偏泛化。所有模型预处理和训练仅使用外训练行。',
        '- 置换不强制derangement，不重试挑非零影响。折内单样本风格不能扰动，随机恒等和相同值也会降低有效扰动。保存每项/风格行映射、移动行数/值改变行数/单元数；0或负影响不证明无依赖。共线替代会稀释单列重要性，条件内置换也限制可见范围。','',
        '## 2. 实测摘要',
        '- 150主Top3对：分层bootstrap平均频率%.6f，中位%.6f，≥.5为%d/150；ordinary均频%.6f。'%(summary['primary_top3_mean_frequency'],summary['primary_top3_median_frequency'],summary['primary_top3_frequency_ge_half'],summary['ordinary_top3_mean_frequency']),
        '- 两主方法全样本Top3 Jaccard均值%.6f；主共识对边际Top3 %.6f，对非线性Top3 %.6f，对v1 Top3 %.6f。各方法是不同统计视角，不是独立样本复现。'%(summary['mean_method_jaccard'],summary['consensus_marginal_jaccard'],summary['consensus_nonlinear_jaccard'],summary['consensus_legacy_jaccard']),
        '- 全候选×目标边际→风格调整方向反转%d/10850，150主对中%d；主对调整相关与岭方向不同%d。符号可由共同风格/共线抑制效应改变，不能当成化学作用方向。'%(summary['all_sign_reversals'],summary['top3_sign_reversals'],summary['top3_adjusted_ridge_disagreements']),
        '- .70参考组%d个，其中多成员%d个；.60/.80组数%d/%d。多成员组分层bootstrap完整成员重现均值%.6f、方向匹配平均Jaccard %.6f。'%(summary['groups_070'],summary['multimember_groups_070'],summary['groups_060'],summary['groups_080'],summary['multi_group_exact_membership_mean'],summary['multi_group_matching_jaccard_mean']),
        '- 宽候选（aggregate/物化池单列，内标仍排除）主Top3 Jaccard均值%.6f；非分子入选%d/150。不能把此敏感性里的总量/颜色等叫单分子。'%(float(wide.jaccard.mean()),int(wide.noncompound_count.sum())),
        '- 固定森林OOF宏R²=%.6f，训练均值基线=%.6f，OOF RMSE=%.6f（原作者处理尺度）；这只是交叉方法诊断而非本轮优选性能。'%(summary['nonlinear']['forest_pooled_macro_R2'],summary['nonlinear']['mean_pooled_macro_R2'],summary['nonlinear']['forest_pooled_RMSE']),
        '- 单列10850对中负的五折平均置换影响%d；整组×目标负影响%d；250外测行里%d处于折内单例风格，无法风格内置换。所有列/组置换合计分配移动行比例%.4f，实际值改变行比例%.4f。1次置换的小样本噪声不能解读为显著性。'%(summary['nonlinear']['individual_negative_mean_impacts'],summary['nonlinear']['group_negative_mean_impacts'],summary['nonlinear']['unperturbable_rows_in_test_folds'],summary['nonlinear']['assigned_rows_moved_fraction'],summary['nonlinear']['changed_rows_fraction']),'',
        '## 3. 全部50维Top3','',
        '|目标|Top1（频率）|Top2（频率）|Top3（频率）|','|---|---|---|---|']
    for target in tops.target.unique():
        sub=tops[tops.target==target]
        md.append('|'+target+'|'+'|'.join('%s (%.1f%%)'%(r.network_name,100*r.consensus_stratified_frequency) for _,r in sub.iterrows())+'|')
    md += ['', '## 4. 化学依据与不一致反例（不硬包装）','',
           '化学先验描述来自已读取的[2025年综述](%s) §2.4/2.7/2.8/2.16/2.21等，仅用于气味描述级可解释性；浓度阈值受基质与测定方法影响，本任务不计算OAV，不从综述数值反推未知尺度。[原研究](%s#Sec5)中的乙醇/甘油—body等是同批数据背景，不是新外部支持。逐条URL、定位、访问日期与边界见[来源台账](<chemical_source_ledger.json>)。'%(REVIEW_URL,ARTICLE_URL),'',
           '|先验配对|主名次|调整rank相关|岭系数|分层Top3频率|非线性delta MSE|解读|',
           '|---|---:|---:|---:|---:|---:|---|']
    for _,r in controls.iterrows():
        decision='未入Top3，保留反例' if r.counterexample_not_top3 else '统计上入选，仍非机制证明'
        if r.counterexample_nonpositive_adjusted: decision+='；方向不符简单正向直觉'
        md.append('|%s / %s|%d|%.4f|%.4f|%.1f%%|%.6f|%s|'%(r.target,r.network_name,r.consensus_rank,r.style_adjusted_rank_correlation,r.style_adjusted_rank_ridge_beta,100*r.consensus_stratified_frequency,r.nonlinear_mean_delta_MSE,decision))
    md += ['', '- “统计代理/未核实”标签不是已证实没有化学作用；只是本次有限来源没有支持该精确配对。化学先验未入Top3也不否定其已知气味，可能受样本覆盖、阈值平台、相互作用、测量误差、共线替代或品评噪声影响；本数据不能区分这些解释。',
           '- 不能把DMS/diacetyl等排名错配改写成新机制；不能因来源写Hops或Malt就称单体直接致味。特别区分phenethyl acetate（乙酸苯乙酯）与ethyl phenylacetate（苯乙酸乙酯），二者不是同分子。',
           '- 所有主Top3的符号反转、未核实配对、未入选先验及非线性负影响全部机器可读保留；没有按化学直觉强塞先验分子。','',
           '### 4.1 主Top3中全部方向反转','',
           '|目标 / 分子|边际rank相关|风格调整rank相关|分层频率|','|---|---:|---:|---:|']
    for _,r in tops[tops.marginal_adjusted_sign_flip].iterrows():
        md.append('|%s / %s|%.4f|%.4f|%.1f%%|'%(r.target,r.network_name,r.imputed_marginal_rank_correlation,r.style_adjusted_rank_correlation,100*r.consensus_stratified_frequency))
    md += ['', '### 4.2 单体与替代集合的稳定性比较','',
           '以下是集合频率相对最频单体差值最大的5条**描述性示例**；全部1300条多成员组×目标留在[全组表](<all_group_target_evidence.csv>)，不按示例重新选择主Top3。集合更高是any-member定义的机械优势，不等于更可靠的组作用证据。匹配集合成员随bootstrap变化，须同时参照Jaccard与完整成员重现。','',
           '|目标 / 参考组|成员|最高单体频率|固定集合任一频率|重建匹配集合频率|整组置换delta MSE|',
           '|---|---|---:|---:|---:|---:|']
    for _,r in illustrations.iterrows():
        md.append('|%s / %s|%s|%.1f%%|%.1f%%|%.1f%%|%.6f|'%(r.target,r.group,r.members.replace(' | ', ', '),100*r.best_member_stratified_frequency,100*r.style_stratified_consensus_fixed_any_frequency,100*r.style_stratified_consensus_rebuilt_matched_any_frequency,r.nonlinear_group_mean_delta_MSE))
    md += ['', '## 5. 采用、放弃与下一步','',
           '- 采用冻结的风格条件关联、同时收缩岭、共线替代集合与非线性OOF依赖并列展示，因为它们回答不同问题，不将一致性当独立验证。普通pairs和三阈值均完整保留，未按可观测结果改主方案。',
           '- 不采用“岭与图岭一致就稳健”的论证：二者相近；不把汇总指标放入单分子主答案，不用官方GBM/SHAP当本队复现，不用化学先验手工改排名。',
           '- 不采用“升级后关键分子更稳定”的强结论：本轮均频仍低、跨方法一致性有限、124/150主对未有精确配对的外部化学依据。v1与v2方法和重采样口径不同，不能只比较频率大小就声称优劣。',
           '- 计算完成的是证据分层与失败边界，不是完整分子归因；下一步优先获取检测阈值/品评噪声资料、新批次样本及受控添加或盲品，而非事后增加复杂模型直到排名好看。','',
           '## 6. 文件与复跑','',
           '- [150 Top3](<top3_all_50_dimensions.csv>)、[10850全证据](<all_compound_target_evidence.csv>)、[全部组×目标](<all_group_target_evidence.csv>)、[50维所覆盖候选组](<top3_candidate_groups_all_50.csv>)。',
           '- [抽样/选择/重建组NPZ](<bootstrap_arrays.npz>)、[完整bootstrap选择](<bootstrap_top3_selections.csv.gz>)、[重建组匹配](<bootstrap_group_matches.csv.gz>)、[组匹配不确定性](<group_matching_uncertainty.csv>)。',
           '- [先验/反例](<chemical_prior_audit_and_counterexamples.csv>)、[全符号反转](<all_marginal_adjusted_sign_reversals.csv>)、[未核实Top3](<unverified_primary_top3_counterexamples.csv>)、[宽候选敏感性](<wide_candidate_sensitivity.csv>)。',
           '- [置换实际扰动](<permutation_effective_counts.csv.gz>)、[置换行映射](<permutation_row_mappings.csv.gz>)、[单列折影响](<nonlinear_individual_fold_importance.csv.gz>)、[整组折影响](<nonlinear_group_fold_importance.csv.gz>)、[OOF预测](<nonlinear_oof_predictions.csv>)、[训练预处理](<nonlinear_train_preprocessing.json>)。',
           '- [全部50维图](<top3_all_50_stability.png>)、[混杂与跨方法图](<stability_confounding_crosscheck.png>)、[集合与反例图](<replacement_sets_and_counterexamples.png>)。',
           '- 完整运行：`/usr/bin/python3 赛道A-啤酒/code/research_v2/q2_research.py`；核验：`/usr/bin/python3 赛道A-啤酒/code/research_v2/q2_validate.py`。',
           '- 新批次/新厂商样本、规范盲品与受控添加、完整LOD/LOQ及组成公式仍未取得，不能靠bootstrap/同批交叉方法解除这些现实门禁。']
    (OUT/'report.md').write_text('\n'.join(md)+'\n',encoding='utf-8')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.parse_args()
    start=time.time()
    OUT.mkdir(parents=True,exist_ok=True)
    protocol,raw,mapping,candidates,names,targets,X,Y,styles,folds=load_inputs()
    B=protocol['q2']['bootstrap']['primary_B']
    assert B==protocol['q2']['bootstrap']['sensitivity_B']==200
    inputs=[PROTOCOL,DATA/'1.csv',DATA/'2.csv',DATA/'4.csv',DATA/'8.xlsx',
            OLD/'feature_mapping.csv',OLD/'top3_all_50_dimensions.csv',
            TRACK/'output'/'q1'/'cv_folds.csv',EVIDENCE/'score_identification_gate.json',
            EVIDENCE/'chemical_dictionary_231.csv',EVIDENCE/'source_ledger.json']
    baseline_path=TRACK/'output'/'research_v2'/'baseline_manifest.json'
    baseline=json.loads(baseline_path.read_text(encoding='utf-8'))
    preserved_before={p:sha(ROOT/p) for p in baseline['files']}
    assert preserved_before==baseline['files'], 'A protected legacy/input file differs from freeze'
    inputs.append(baseline_path)
    before={str(p.relative_to(ROOT)):sha(p) for p in inputs}
    with threadpool_limits(limits=1):
        base=fit(X,Y,styles)
        reference={h:cluster(base['correlation'],h) for h in THRESHOLDS}
        counts,positive,fc,mc,matches,agreement=bootstrap(X,Y,styles,reference,targets,names,B)
        effects,geffects,nonlinear,style_table,perm_audit=nonlinear_crosscheck(X,Y,styles,raw,folds,reference[.7][1],names,targets)
        sources=chemical_sources()
        evidence,tops,groupev,controls,agree,wide,ms=build_outputs(raw,mapping,candidates,names,targets,X,Y,styles,folds,base,reference,counts,positive,fc,mc,matches,agreement,effects,geffects,B,sources)
    multigroups=[group_id(.7,g) for g,m in enumerate(reference[.7][1]) if len(m)>1]
    multi=ms[(ms.scheme==SCHEMES[0])&(ms.abs_rho_threshold==.7)&ms.reference_group.isin(multigroups)]
    summary=dict(n_samples=len(raw),n_candidates=len(names),n_targets=len(targets),primary_bootstrap=B,sensitivity_bootstrap=B,
                 primary_top3_mean_frequency=float(tops.consensus_stratified_frequency.mean()),
                 primary_top3_median_frequency=float(tops.consensus_stratified_frequency.median()),
                 primary_top3_frequency_ge_half=int((tops.consensus_stratified_frequency>=.5).sum()),
                 ordinary_top3_mean_frequency=float(tops.consensus_ordinary_frequency.mean()),
                 mean_method_jaccard=float(agree.adjusted_correlation_ridge_jaccard.mean()),
                 consensus_marginal_jaccard=float(agree.consensus_marginal_jaccard.mean()),
                 consensus_nonlinear_jaccard=float(agree.consensus_nonlinear_jaccard.mean()),
                 consensus_legacy_jaccard=float(agree.consensus_legacy_jaccard.mean()),
                 all_sign_reversals=int(evidence.marginal_adjusted_sign_flip.sum()),
                 top3_sign_reversals=int(tops.marginal_adjusted_sign_flip.sum()),
                 top3_adjusted_ridge_disagreements=int(tops.adjusted_ridge_sign_disagreement.sum()),
                 groups_060=len(reference[.6][1]),groups_070=len(reference[.7][1]),groups_080=len(reference[.8][1]),
                 multimember_groups_070=len(multigroups),multi_group_exact_membership_mean=float(multi.exact_membership_frequency.mean()),
                 multi_group_matching_jaccard_mean=float(multi.mean_jaccard.mean()),
                 chemical_priors_not_top3=int(controls.counterexample_not_top3.sum()),chemical_prior_rows=len(controls),
                 top3_unverified=int((tops.chemistry_level=='proxy_or_unverified').sum()),
                 nonlinear=nonlinear)
    figures(tops,groupev,controls,agree)
    make_report(summary,tops,controls,groupev,agree,wide,ms)
    after={str(p.relative_to(ROOT)):sha(p) for p in inputs}
    assert before==after, 'Read-only input changed during execution'
    preserved_after={p:sha(ROOT/p) for p in baseline['files']}
    assert preserved_after==preserved_before==baseline['files'], 'Protected legacy/input changed during Q2'
    dump(dict(status='PASS',protected_file_count=len(preserved_before),
              changed_before_run=[],changed_during_run=[],
              baseline_manifest_sha256=sha(baseline_path),
              boundary='Frozen legacy code/output/paper and official attachments, not another member v2 scope'),
         'preservation_checks.json')
    dump(summary,'summary.json')
    manifest=dict(protocol_id=protocol['protocol_id'],protocol_sha256=sha(PROTOCOL),
                  source_sha256={p.name:sha(p) for p in sorted(CODE.glob('q2*.py'))},
                  input_sha256=before,input_hashes_unchanged=True,seed=SEED,
                  bootstrap_seed_rule={'style_stratified':SEED,'ordinary_pairs':SEED+1},
                  nonlinear_seed_rule={'forest':SEED,'permutation':'20261023+10000+fold_1_based'},
                  threads=1,threadpool_info=threadpool_info(),
                  versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,sklearn=sklearn.__version__),
                  command='/usr/bin/python3 赛道A-啤酒/code/research_v2/q2_research.py',
                  argv=sys.argv,elapsed_seconds=time.time()-start,summary=summary,
                  scale='Original-author per-taster normalized and panel-averaged responses; original 0-6 unidentified',
                  group_X_policy='Full-X imputed Spearman descriptive fixed reference groups; not fold-local group selection. Every bootstrap rebuilds X groups.',
                  primary_formula='min_B ||M_style rankz(Y)-M_style rankz(X) B||_F^2 + 25||B||_F^2; rankz uses resample median imputation and no second residual scaling',
                  loaded_official_8_sheets=[],official_GBM_SHAP_used=False,
                  causal_claim=False,external_validation=False,
                  artifact_sha256={p.name:sha(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.suffix != '.log' and p.name not in ['run_manifest.json','validation.json','validation_arrays.json','replay_checks.json']})
    dump(manifest,'run_manifest.json')
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
    print('Elapsed %.2fs'%(time.time()-start),flush=True)


if __name__=='__main__':
    main()
```

=== B.37 code/research\_v2/q2\_validate.py
<b.37-coderesearch_v2q2_validate.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent arithmetic checks for Q2 v2, without importing its producer.

Writes only output/research_v2/q2/validation.json. Replays six bootstrap fits,
all saved selection counts and reference/matched group counts; reconstructs
all nonlinear perturbations and all five forest fits using saved source rows.
"""
import os
for _name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
              'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[_name]='1'
import hashlib
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import linalg, stats
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import r2_score
from threadpoolctl import threadpool_limits

ROOT=Path(__file__).resolve().parents[3]
TRACK=ROOT/'赛道A-啤酒'
OUT=TRACK/'output'/'research_v2'/'q2'
CODE=TRACK/'code'/'research_v2'
DATA=ROOT/'题目'/'初赛赛题'/'赛道A'/'附件'
HASH='640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
METHODS=['style_rank_correlation','style_rank_ridge','consensus']
SCHEMES=['style_stratified','ordinary_pairs']
THRESHOLDS=[.6,.7,.8]


def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def close(a,b):
    np.testing.assert_allclose(a,b,rtol=1e-9,atol=1e-11,equal_nan=True)

def independent_rank(a):
    a=np.asarray(a,float)
    a=np.where(np.isnan(a),np.nanmedian(a,axis=0),a)
    r=stats.rankdata(a,axis=0,method='average')
    sd=r.std(axis=0,ddof=0)
    return (r-r.mean(axis=0))/np.where(sd>1e-12,sd,1)

def descending(a):
    order=np.argsort(-a,axis=0,kind='stable')
    ranks=np.empty_like(order)
    np.put_along_axis(ranks,order,np.broadcast_to(np.arange(len(a))[:,None]+1,a.shape),axis=0)
    return ranks

def independent_fit(X,Y,s):
    x,y=independent_rank(X),independent_rank(Y)
    # Explicit dummy-variable projection, unlike producer's per-style loops.
    S=pd.get_dummies(s,dtype=float).to_numpy()
    xr=x-np.einsum('ik,kj->ij',S,linalg.lstsq(S,x)[0],optimize=False)
    yr=y-np.einsum('ik,kj->ij',S,linalg.lstsq(S,y)[0],optimize=False)
    rhs=np.einsum('ki,kj->ij',xr,yr,optimize=False)
    gram=np.einsum('ki,kj->ij',xr,xr,optimize=False)
    beta=linalg.solve(gram+25*np.eye(len(gram)),rhs,assume_a='pos')
    denominator=np.sqrt(np.sum(xr*xr,axis=0)[:,None]*np.sum(yr*yr,axis=0)[None,:])
    corr=np.divide(rhs,denominator,out=np.zeros_like(rhs),where=denominator>1e-12)
    rr=descending(np.abs(corr)); rb=descending(np.abs(beta))
    meanrank=(rr+rb)/2
    tops=np.asarray([np.argsort(-np.abs(corr),axis=0,kind='stable')[:3],
                     np.argsort(-np.abs(beta),axis=0,kind='stable')[:3],
                     np.argsort(meanrank,axis=0,kind='stable')[:3]])
    C=np.clip(np.einsum('ki,kj->ij',x,x,optimize=False)/len(x),-1,1);np.fill_diagonal(C,1)
    marginal=np.einsum('ki,kj->ij',x,y,optimize=False)/len(x)
    # Scalar einsum keeps this independent of producer BLAS and avoids the
    # NumPy 2/Accelerate spurious FP-status matmul warning documented in v1.
    normal=np.einsum('ij,jk->ik',gram+25*np.eye(len(gram)),beta,optimize=False)-rhs
    assert np.isfinite(normal).all() and np.max(np.abs(normal))<1e-9
    return corr,beta,meanrank,tops,C,marginal,float(np.max(np.abs(normal)))

def independent_groups(C,h):
    D=np.clip(1-np.abs(C),0,1);np.fill_diagonal(D,0)
    labels=fcluster(linkage(squareform(D,checks=False),method='complete'),t=1-h,criterion='distance')
    groups=[np.flatnonzero(labels==i) for i in np.unique(labels)]
    groups.sort(key=lambda a:int(a[0]))
    out=np.empty(len(C),dtype=int)
    for g,ix in enumerate(groups):
        out[ix]=g
        if len(ix)>1: assert np.min(np.abs(C[np.ix_(ix,ix)]))>=h-1e-10
    return out,groups

def group_name(h,g): return 'G%02d_%03d'%(round(h*100),g+1)


def validate():
    started=time.time();checks=[]
    manifest=json.loads((OUT/'run_manifest.json').read_text())
    assert digest(CODE/'protocol.json')==manifest['protocol_sha256']==HASH
    assert not manifest['official_GBM_SHAP_used'] and not manifest['causal_claim'] and not manifest['external_validation']
    for name,h in manifest['source_sha256'].items(): assert digest(CODE/name)==h,(name,'source hash')
    for name,h in manifest['input_sha256'].items(): assert digest(ROOT/name)==h,(name,'input hash')
    for name,h in manifest['artifact_sha256'].items(): assert digest(OUT/name)==h,(name,'artifact hash')
    checks.append('protocol_sources_inputs_and_scientific_artifact_hashes')
    baseline=json.loads((TRACK/'output'/'research_v2'/'baseline_manifest.json').read_text())
    for path,h in baseline['files'].items(): assert digest(ROOT/path)==h,(path,'frozen preservation')
    preservation=json.loads((OUT/'preservation_checks.json').read_text())
    assert preservation['status']=='PASS' and preservation['protected_file_count']==len(baseline['files'])
    checks.append('all_frozen_legacy_paper_and_official_attachment_fingerprints_preserved')
    raw=pd.read_csv(DATA/'1.csv');yr=pd.read_csv(DATA/'4.csv').set_index('beer').loc[raw.beer]
    mapping=pd.read_csv(OUT/'feature_mapping.csv');names=mapping[mapping.feature_type=='individual_compound'].feature.tolist()
    targets=yr.columns[2:].tolist();X=raw[names].to_numpy(float);Y=yr[targets].to_numpy(float)
    styles=raw.tasting_category_fine.astype(str).to_numpy();p,t=len(names),len(targets)
    assert (p,t,len(raw))==(217,50,250)
    cols={f:i for i,f in enumerate(names)};ts={t:i for i,t in enumerate(targets)}
    folds=pd.read_csv(TRACK/'output'/'q1'/'cv_folds.csv').set_index('beer').loc[raw.beer].outer_fold.to_numpy()
    ev=pd.read_csv(OUT/'all_compound_target_evidence.csv')
    top=pd.read_csv(OUT/'top3_all_50_dimensions.csv')
    assert len(ev)==p*t and len(top)==150
    assert top.groupby('target').feature.nunique().eq(3).all()
    assert set(top.target)==set(targets) and set(top.feature).issubset(names)
    corr,beta,mr,tops,C,marginal,normal_resid=independent_fit(X,Y,styles)
    ev=ev.set_index(['target','feature']).loc[pd.MultiIndex.from_product([targets,names])].reset_index()
    close(ev.style_adjusted_rank_correlation.to_numpy().reshape(t,p).T,corr)
    close(ev.style_adjusted_rank_ridge_beta.to_numpy().reshape(t,p).T,beta)
    close(ev.imputed_marginal_rank_correlation.to_numpy().reshape(t,p).T,marginal)
    close(ev.mean_rank.to_numpy().reshape(t,p).T,mr)
    for ti,target in enumerate(targets):
        assert top[top.target==target].sort_values('rank').feature.tolist()==[names[f] for f in tops[2,:,ti]]
    signflips=ev.imputed_marginal_rank_correlation*ev.style_adjusted_rank_correlation<0
    assert np.array_equal(signflips,ev.marginal_adjusted_sign_flip)
    checks.append('full_effects_independent_dummy_projection_normal_equations_all_50_top3_and_signs')
    arrays=np.load(OUT/'bootstrap_arrays.npz',allow_pickle=False)
    selection=arrays['selections'];indices=arrays['row_indices'];saved_counts=arrays['counts']
    assert selection.shape==(2,200,3,3,50) and indices.shape==(2,200,250)
    rebuilt_labels=arrays['rebuilt_group_labels']
    assert rebuilt_labels.shape==(2,200,3,p)
    log=pd.read_csv(OUT/'bootstrap_top3_selections.csv.gz')
    assert len(log)==180000
    assert log.groupby(['scheme','bootstrap','method','target']).feature.nunique().eq(3).all()
    counted=np.zeros_like(saved_counts)
    for si,scheme in enumerate(SCHEMES):
        rng=np.random.default_rng(20261023+si)
        strata=[np.flatnonzero(styles==s) for s in np.unique(styles)]
        for b in range(200):
            expected=np.concatenate([rng.choice(ix,len(ix),replace=True) for ix in strata]) if si==0 else rng.integers(0,len(X),size=len(X))
            assert np.array_equal(expected,indices[si,b])
            if si==0:
                assert pd.Series(styles[expected]).value_counts().sort_index().equals(pd.Series(styles).value_counts().sort_index())
        subset=log[log.scheme==scheme]
        for mi,method in enumerate(METHODS):
            sub=subset[subset.method==method]
            encoded=np.asarray([cols[f] for f in sub.feature]).reshape(200,t,3).transpose(0,2,1)
            assert np.array_equal(encoded,selection[si,:,mi])
            for b in range(200):
                for ti in range(t): counted[si,mi,selection[si,b,mi,:,ti],ti]+=1
            col=method+('_stratified_frequency' if si==0 else '_ordinary_frequency')
            close(ev[col].to_numpy().reshape(t,p).T,counted[si,mi]/200)
    assert np.array_equal(counted,saved_counts)
    checks.append('all_400_bootstrap_indices_seeds_strata_and_180000_logged_selections_frequencies')
    reference={h:independent_groups(C,h) for h in THRESHOLDS}
    membership=pd.read_csv(OUT/'reference_group_membership.csv')
    assert len(membership)==3*p
    for hi,h in enumerate(THRESHOLDS):
        for g,members in enumerate(reference[h][1]):
            sub=membership[(membership.abs_rho_threshold==h)&(membership.group==group_name(h,g))]
            assert sub.feature.tolist()==[names[f] for f in members]
    for si in range(2):
        for b in range(3):
            ix=indices[si,b];result=independent_fit(X[ix],Y[ix],styles[ix])
            assert np.array_equal(result[3],selection[si,b]),(si,b,'bootstrap replay')
            for hi,h in enumerate(THRESHOLDS):
                assert np.array_equal(independent_groups(result[4],h)[0],rebuilt_labels[si,b,hi])
    checks.append('six_bootstrap_fits_replayed_and_all_reference_complete_link_group_diameters')
    matches=pd.read_csv(OUT/'bootstrap_group_matches.csv.gz')
    groupev=pd.read_csv(OUT/'all_group_target_evidence.csv').set_index(['abs_rho_threshold','group','target'])
    match_index={(s,b,h):v.reset_index(drop=True) for (s,b,h),v in matches.groupby(['scheme','bootstrap','abs_rho_threshold'],sort=False)}
    max_match_error=0.0
    for si,scheme in enumerate(SCHEMES):
        for hi,h in enumerate(THRESHOLDS):
            labels,rg=reference[h]
            fc=np.zeros((3,len(rg),t),dtype=int);mc=fc.copy()
            for b in range(200):
                local=rebuilt_labels[si,b,hi];nlocal=int(local.max()+1)
                # Independent contingency-table overlap, no producer matching function.
                overlap=np.bincount(labels*nlocal+local,minlength=len(rg)*nlocal).reshape(len(rg),nlocal)
                refsize=np.bincount(labels);localsize=np.bincount(local)
                J=overlap/(refsize[:,None]+localsize[None,:]-overlap)
                best=np.argmax(J,axis=1);rev=np.argmax(J,axis=0)
                tab=match_index[scheme,b,h]
                assert tab.reference_group.tolist()==[group_name(h,g) for g in range(len(rg))]
                assert np.array_equal(tab.rebuilt_group_index_0_based,best)
                close(tab.jaccard,J[np.arange(len(rg)),best])
                max_match_error=max(max_match_error,float(np.max(np.abs(tab.jaccard-J[np.arange(len(rg)),best]))))
                assert np.array_equal(tab.reference_size,refsize)
                assert np.array_equal(tab.rebuilt_size,localsize[best])
                assert np.array_equal(tab.intersection,overlap[np.arange(len(rg)),best])
                assert np.array_equal(tab.best_tie_count,np.isclose(J,J[np.arange(len(rg)),best][:,None],atol=1e-12).sum(axis=1))
                assert np.array_equal(tab.reference_split_count,(overlap>0).sum(axis=1))
                assert np.array_equal(tab.rebuilt_merge_count,(overlap[:,best]>0).sum(axis=0))
                assert np.array_equal(tab.mutual_best,rev[best]==np.arange(len(rg)))
                assert np.array_equal(tab.exact_membership,J[np.arange(len(rg)),best]==1)
                for mi in range(3):
                    selected=selection[si,b,mi]
                    # Each target has three candidate slots. A set is counted once.
                    local_selected=local[selected];ref_selected=labels[selected]
                    for g in range(len(rg)):
                        fc[mi,g]+=np.any(ref_selected==g,axis=0)
                        mc[mi,g]+=np.any(local_selected==best[g],axis=0)
            for g,members in enumerate(rg):
                tab=groupev.loc[(h,group_name(h,g))].loc[targets]
                for mi,method in enumerate(METHODS):
                    close(tab[scheme+'_'+method+'_fixed_any_frequency'],fc[mi,g]/200)
                    close(tab[scheme+'_'+method+'_rebuilt_matched_any_frequency'],mc[mi,g]/200)
    checks.append('all_rebuilt_group_matches_uncertainty_fields_and_fixed_matched_any_member_frequencies')
    # Refit all five nonlinear forests and replay every saved within-style column/group permutation.
    nonlinear=np.load(OUT/'nonlinear_arrays.npz',allow_pickle=False)
    maps=pd.read_csv(OUT/'permutation_row_mappings.csv.gz')
    effective=pd.read_csv(OUT/'permutation_effective_counts.csv.gz').set_index(['fold','kind','id','style'])
    preprocess=json.loads((OUT/'nonlinear_train_preprocessing.json').read_text())
    metrics=json.loads((OUT/'summary.json').read_text())
    perm_max_error=0.0;changed_cells=0;map_count=0
    groups=reference[.7][1]
    for fold in range(1,6):
        fi=fold-1;tr=np.flatnonzero(folds!=fold);te=np.flatnonzero(folds==fold)
        med=np.nanmedian(X[tr],axis=0);mu=Y[tr].mean(0);sd=Y[tr].std(0,ddof=0);sd=np.where(sd>1e-12,sd,1)
        prep=preprocess[fi]
        assert prep['training_beers']==raw.beer.iloc[tr].tolist() and prep['test_beers']==raw.beer.iloc[te].tolist()
        close(prep['X_median'],med);close(prep['Y_mean'],mu);close(prep['Y_sd'],sd)
        train=np.where(np.isnan(X[tr]),med,X[tr]);test=np.where(np.isnan(X[te]),med,X[te])
        yt=(Y[te]-mu)/sd
        model=ExtraTreesRegressor(n_estimators=64,min_samples_leaf=3,max_features=.7,random_state=20261023,n_jobs=1)
        model.fit(train,(Y[tr]-mu)/sd)
        basepred=model.predict(test);loss=np.mean((basepred-yt)**2,axis=0)
        close(basepred*sd+mu,nonlinear['predictions'][te]);close(nonlinear['mean_predictions'][te],np.broadcast_to(mu,(len(te),t)))
        foldmap=maps[maps.fold==fold]
        bytestbeer={int(beer):i for i,beer in enumerate(raw.beer.iloc[te])}
        individual_perm=[]
        # Same exact RNG schedule can be checked without the producer's make_permutation helper.
        rng=np.random.default_rng(20261023+10000+fold)
        strata=[np.flatnonzero(styles[te]==s) for s in np.unique(styles[te])]
        def next_perm():
            perm=np.arange(len(te))
            for ix in strata: perm[ix]=rng.permutation(ix)
            return perm
        for kind in ['individual','reference_group']:
            items=[(names[f],[f],f) for f in range(p)] if kind=='individual' else [(group_name(.7,g),members,g) for g,members in enumerate(groups)]
            for identity,members,index in items:
                if kind=='reference_group' and len(members)==1:
                    expected=individual_perm[int(members[0])]
                else:
                    expected=next_perm()
                if kind=='individual': individual_perm.append(expected)
                rows=foldmap[(foldmap.kind==kind)&(foldmap.id==identity)]
                assert rows.destination_beer.tolist()==raw.beer.iloc[te].tolist()
                perm=np.asarray([bytestbeer[int(b)] for b in rows.source_beer])
                assert np.array_equal(perm,expected)
                assert np.array_equal(np.sort(perm),np.arange(len(te)))
                assert np.array_equal(styles[te],styles[te][perm])
                assert np.array_equal(rows.assigned_row_moved,perm!=np.arange(len(te)))
                altered=test.copy();altered[:,members]=test[perm][:,members]
                different=altered[:,members]!=test[:,members]
                for style in np.unique(styles[te]):
                    ii=np.flatnonzero(styles[te]==style)
                    audit=effective.loc[(fold,kind,identity,style)]
                    assert int(audit.style_n)==len(ii) and int(audit.n_columns)==len(members)
                    assert int(audit.assigned_rows_moved)==int((perm[ii]!=ii).sum())
                    assert int(audit.rows_with_changed_values)==int(different[ii].any(axis=1).sum())
                    assert int(audit.changed_cells)==int(different[ii].sum())
                    assert bool(audit.singleton_unperturbable)==(len(ii)==1)
                    changed_cells+=int(audit.changed_cells)
                effect=np.mean((model.predict(altered)-yt)**2,axis=0)-loss
                actual=nonlinear['individual'][fi,index] if kind=='individual' else nonlinear['groups'][fi,index]
                close(effect,actual);perm_max_error=max(perm_max_error,float(np.max(np.abs(effect-actual))))
                if kind=='reference_group' and len(members)==1:
                    close(actual,nonlinear['individual'][fi,int(members[0])])
                map_count+=len(te)
        print('validation nonlinear fold %d/5 replayed'%fold,flush=True)
    assert map_count==len(maps)
    style_table=pd.read_csv(OUT/'permutation_style_counts.csv')
    assert int(style_table.singleton_unperturbable_n.sum())==metrics['nonlinear']['unperturbable_rows_in_test_folds']
    assert int((nonlinear['individual'].mean(0)<0).sum())==metrics['nonlinear']['individual_negative_mean_impacts']
    assert int((nonlinear['groups'].mean(0)<0).sum())==metrics['nonlinear']['group_negative_mean_impacts']
    close(r2_score(Y,nonlinear['predictions'],multioutput='uniform_average'),metrics['nonlinear']['forest_pooled_macro_R2'])
    close(ev.nonlinear_mean_delta_MSE.to_numpy().reshape(t,p).T,nonlinear['individual'].mean(0))
    close(ev.nonlinear_delta_MSE_fold_sd.to_numpy().reshape(t,p).T,nonlinear['individual'].std(0,ddof=1))
    checks.append('all_five_forests_train_preprocessing_oof_predictions_and_all_permutation_impacts_replayed')
    checks.append('every_permutation_row_mapping_effective_counts_singletons_negative_impacts_and_exact_rng')
    for filename,key,dim in [('nonlinear_individual_fold_importance.csv.gz','individual',p),('nonlinear_group_fold_importance.csv.gz','groups',len(groups))]:
        frame=pd.read_csv(OUT/filename)
        assert len(frame)==5*dim*t
        close(frame.delta_train_standardized_MSE.to_numpy().reshape(5,dim,t),nonlinear[key])
    controls=pd.read_csv(OUT/'chemical_prior_audit_and_counterexamples.csv')
    sources=json.loads((OUT/'chemical_source_ledger.json').read_text())
    assert len(controls)==sum(len(s['targets']) for s in sources)==27
    for _,r in controls.iterrows():
        prior=next(s for s in sources if s['source_id']==r.chemical_prior_id)
        assert r.feature==prior['feature'] and r.target in prior['targets'] and r.prior_url==prior['source_url']
        assert bool(r.counterexample_not_top3)==(r.consensus_rank>3)
    assert int(controls.counterexample_not_top3.sum())==metrics['chemical_priors_not_top3']
    checks.append('nonlinear_long_tables_all_chemical_priors_source_urls_and_negative_results_retained')
    result=dict(status='PASS',checks=checks,n_checks=len(checks),n_candidates=p,n_targets=t,
                n_primary_top3=len(top),bootstrap_selection_rows=len(log),
                bootstrap_fit_replays=6,bootstrap_group_match_rows=len(matches),
                permutation_mapping_rows=len(maps),permutation_models_replayed=5,
                permutation_items_replayed=int(len(maps)/50),
                independently_recounted_changed_cells=changed_cells,
                normal_equation_max_residual=normal_resid,group_matching_max_error=max_match_error,
                permutation_impact_max_error=perm_max_error,
                protocol_sha256=HASH,validator_sha256=digest(__file__),
                elapsed_seconds=time.time()-started,
                boundary='Same-sample numerical validation only; not external, causal, chemical efficacy or sensory validation.')
    (OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    with threadpool_limits(limits=1): validate()
```

=== B.38 code/research\_v2/q3\_diagnostics.py
<b.38-coderesearch_v2q3_diagnostics.py>
```
# AI-assisted research diagnostics: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
"""Postprocess fixed Q3 outputs and independently contract warned linear algebra.
No candidate/model selection, no writes outside the Q3 v2 output scope.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.special import softmax
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import KFold
import matplotlib.pyplot as plt

SEED = 20261023
AGG = ['kcalperc', 'esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum']


def save_table(out, name, frame):
    options = {'compression': {'method': 'gzip', 'mtime': 0}} if name.endswith('.gz') else {}
    frame.to_csv(out / name, index=False, **options)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fit_transform(a, audit):
    raw = audit.set_index('feature').loc[a.columns, 'storage_transform'].eq('identity').to_numpy()
    x = a.to_numpy(float)
    median = np.nanmedian(x, axis=0)
    scale_raw = np.array([np.nanmedian(v[v > 0]) if np.any(v > 0) else 1. for v in x[:, raw].T])
    def work(frame):
        v = np.asarray(frame, dtype=float)
        v = np.where(np.isfinite(v), v, median)
        v[:, raw] = np.log1p(np.maximum(v[:, raw], 0) / scale_raw)
        return v
    w = work(a)
    center = w.mean(axis=0)
    sd = w.std(axis=0, ddof=1)
    sd = np.where(sd > 1e-8, sd, 1.)
    return (lambda x: (work(x) - center) / sd), (w - center) / sd


def numerical_crosscheck(root, out):
    """Independent expressions, not a second scientific candidate or new holdout."""
    d = pd.read_csv(root / '题目/初赛赛题/赛道A/附件/1.csv')
    features = list(d.columns[3:])
    audit = pd.read_csv(root / '赛道A-啤酒/output/q3/scale_threshold_audit.csv')
    membership = pd.read_csv(out / 'split_membership.csv')
    sampleidx = pd.read_csv(out / 'evaluation_sample_index.csv')
    samples = np.load(out / 'evaluation_samples.npz')['native']
    bybeer = d.set_index('beer', drop=False)
    max_cov, max_chol, max_score, max_probability, max_ridge_coef, max_ridge_prediction = 0., 0., 0., 0., 0., 0.
    ridge_n, checks, role_rows = 0, [], []
    for split in range(9):
        role_data = {}
        for role in ['A_generator', 'B_recognizer', 'C_real_holdout']:
            ids = membership[(membership.split == split) & (membership.role == role)].beer
            role_data[role] = bybeer.loc[ids].reset_index(drop=True)
        a, b, c = [role_data[k] for k in ['A_generator', 'B_recognizer', 'C_real_holdout']]
        for role, train in [('A', a), ('B', b)]:
            _, z = fit_transform(train[features], audit)
            residual = z.copy()
            for label in np.unique(train.tasting_category_fine):
                mask = train.tasting_category_fine.to_numpy() == label
                residual[mask] -= z[mask].mean(axis=0)
            lw = LedoitWolf().fit(residual)
            centered = residual - residual.mean(axis=0)
            covariance = np.einsum('ni,nj->ij', centered, centered, optimize=False) / len(centered)
            explicit = (1 - lw.shrinkage_) * covariance + lw.shrinkage_ * np.trace(covariance) / len(features) * np.eye(len(features))
            error = float(np.max(np.abs(lw.covariance_ - explicit)))
            max_cov = max(max_cov, error)
            checks.append(np.allclose(lw.covariance_, explicit, rtol=1e-9, atol=1e-11))
            chol = np.linalg.cholesky(lw.covariance_ + np.eye(len(features)) * 1e-6)
            reconstructed = np.einsum('ik,jk->ij', chol, chol, optimize=False)
            cholerror = float(np.max(np.abs(reconstructed - (explicit + np.eye(len(features)) * 1e-6))))
            max_chol = max(max_chol, cholerror)
            checks.append(np.allclose(reconstructed, explicit + np.eye(len(features)) * 1e-6, rtol=1e-9, atol=1e-11))
            role_rows.append(dict(split=split, role=role, covariance_max_abs_error=error, cholesky_max_abs_error=cholerror))
        bt, zb = fit_transform(b[features], audit)
        clf = LogisticRegression(C=.03, class_weight='balanced', max_iter=2000, random_state=SEED).fit(zb, b.tasting_category_fine)
        eval_samples = samples[sampleidx.split.to_numpy() == split]
        x = np.vstack([zb, bt(c[features]), bt(eval_samples)])
        manual_scores = np.einsum('ij,kj->ik', x, clf.coef_, optimize=False) + clf.intercept_
        native_scores = clf.decision_function(x)
        max_score = max(max_score, float(np.max(np.abs(native_scores - manual_scores))))
        checks.append(np.allclose(native_scores, manual_scores, rtol=1e-9, atol=1e-11))
        manual_probability = softmax(manual_scores, axis=1)
        native_probability = clf.predict_proba(x)
        max_probability = max(max_probability, float(np.max(np.abs(manual_probability - native_probability))))
        checks.append(np.allclose(native_probability, manual_probability, rtol=1e-9, atol=1e-11))
        # Ridge SVD fitted coefficients vs independent alpha10 dual-system solve.
        predictors = [f for f in features if f not in AGG]
        kfold = KFold(3, shuffle=True, random_state=SEED + 30000 + split)
        partitions = [(tr, te) for tr, te in kfold.split(a)] + [(np.arange(len(a)), np.arange(len(a)))]
        for tr, te in partitions:
            transform, xt = fit_transform(a.iloc[tr][predictors], audit)
            xv = transform(a.iloc[te][predictors])
            for f in AGG:
                y = a.iloc[tr][f].to_numpy(float)
                keep = np.isfinite(y)
                y0 = y[keep]
                sd = y0.std(ddof=1)
                sd = sd if sd > 1e-10 else 1.
                target = (y0 - y0.mean()) / sd
                xx = xt[keep]
                reg = Ridge(alpha=10., solver='svd').fit(xx, target)
                mean_x, mean_y = xx.mean(axis=0), target.mean()
                centered = xx - mean_x
                gram = np.einsum('ij,kj->ik', centered, centered, optimize=False)
                dual = np.linalg.solve(gram + 10. * np.eye(len(xx)), target - mean_y)
                coefficient = np.einsum('ij,i->j', centered, dual, optimize=False)
                intercept = mean_y - np.dot(mean_x, coefficient)
                predicted = np.einsum('ij,j->i', xv, coefficient, optimize=False) + intercept
                fitted_prediction = reg.predict(xv)
                max_ridge_coef = max(max_ridge_coef, float(np.max(np.abs(reg.coef_ - coefficient))))
                max_ridge_prediction = max(max_ridge_prediction, float(np.max(np.abs(fitted_prediction - predicted))))
                checks.append(np.allclose(fitted_prediction, predicted, rtol=1e-9, atol=1e-11))
                ridge_n += 1
    # Retain exact triggering operands' provenance, bounds, warning sites and three-backend differences.
    import warnings
    from scipy.linalg.blas import dgemm
    products = []
    cases = [('Logistic_B_C_retained_G_scores_split8', x, clf.coef_.T),
             ('LedoitWolf_residual_crossproduct_B_split8', residual.T, residual),
             ('LedoitWolf_squared_crossproduct_B_split8', (residual ** 2).T, residual ** 2),
             ('Ridge_prediction_last_fullA_sulfur_sum_split8', xv, reg.coef_[:, None])]
    for operation, left, right in cases:
        with warnings.catch_warnings(record=True) as events:
            warnings.simplefilter('always')
            native = left @ right
        stable = np.einsum('ij,jk->ik', left, right, optimize=False)
        blas = dgemm(alpha=1., a=np.asfortranarray(left), b=np.asfortranarray(right))
        finite = bool(np.isfinite(left).all() and np.isfinite(right).all() and np.isfinite(native).all()
                      and np.isfinite(stable).all() and np.isfinite(blas).all())
        passed = finite and np.allclose(native, stable, rtol=1e-9, atol=1e-11) and np.allclose(blas, stable, rtol=1e-9, atol=1e-11)
        checks.append(bool(passed))
        products.append(dict(operation=operation, left_shape=list(left.shape), right_shape=list(right.shape),
            max_abs_left=float(np.abs(left).max()), max_abs_right=float(np.abs(right).max()),
            conservative_product_magnitude_bound=float(left.shape[1] * np.abs(left).max() * np.abs(right).max()),
            all_inputs_outputs_finite=finite, passed=bool(passed),
            numpy_vs_einsum_max_abs_error=float(np.max(np.abs(native - stable))),
            dgemm_vs_einsum_max_abs_error=float(np.max(np.abs(blas - stable))),
            warning_events=[dict(category=w.category.__name__, message=str(w.message), filename=w.filename, line=w.lineno) for w in events]))
    save_table(out, 'matmul_trigger_operations.csv', pd.DataFrame([{k: v for k, v in p.items() if k != 'warning_events'} for p in products]))
    (out / 'matmul_trigger_operations.json').write_text(json.dumps(products, ensure_ascii=False, indent=2))
    np.savez_compressed(out / 'matmul_operands.npz', **{str(i) + suffix: value for i, (_, left, right) in enumerate(cases) for suffix, value in [('_left', left), ('_right', right)]})
    result = dict(all_passed=bool(all(checks)), n_comparisons=len(checks), n_Ridge_fits=ridge_n,
        covariance_vs_explicit_max_abs_error=max_cov, cholesky_vs_explicit_max_abs_error=max_chol,
        logistic_score_vs_explicit_max_abs_error=max_score, probability_vs_explicit_max_abs_error=max_probability,
        ridge_coefficient_vs_dual_max_abs_error=max_ridge_coef, ridge_prediction_vs_dual_max_abs_error=max_ridge_prediction,
        numpy_vs_einsum_product_max_abs_error=max(p['numpy_vs_einsum_max_abs_error'] for p in products),
        dgemm_vs_einsum_product_max_abs_error=max(p['dgemm_vs_einsum_max_abs_error'] for p in products),
        triggering_product_warning_count=sum(len(p['warning_events']) for p in products),
        tolerance='rtol1e-9/atol1e-11 on numerical arrays, no threshold relaxation',
        scope='A/B covariance, B recognizer B/C/retained G samples, every A-inner/full alpha10 Ridge plus retained representative warned matmul operands with NumPy/einsum/dgemm. Warnings remain recorded. Not an independent author audit.')
    (out / 'numerical_crosschecks.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    save_table(out, 'covariance_crosschecks.csv', pd.DataFrame(role_rows))
    assert result['all_passed'], result
    return result


def run_diagnostics(root, out):
    cand = pd.read_csv(out / 'migration_candidates.csv.gz')
    selected = pd.read_csv(out / 'migration_selected.csv')
    budget = pd.read_csv(out / 'migration_budget_sensitivity.csv')
    summary = pd.read_csv(out / 'summary_metrics.csv')
    agg = pd.read_csv(out / 'aggregate_diagnostics.csv.gz')
    sensory = pd.read_csv(out / 'sensory_transfer_diagnostics.csv')
    defects = pd.read_csv(out / 'migration_defects.csv.gz')
    with np.load(out / 'migration_profiles.npz') as archive:
        profiles = {key: archive[key] for key in archive.files}  # Cache once; no repeated whole-array decompression.
    features = list(profiles['columns'])
    meta = pd.read_csv(out / 'defect_units_thresholds.csv').set_index('field')
    # All three points use IDENTICAL C-source rows, B models, and per-split units.
    point_frames = []
    for point, frame in [('source', cand[cand.candidate_index == 0]),
                         ('legacy_alpha1_rho1', cand[np.isclose(cand.alpha, 1.) & np.isclose(cand.rho, 1.)]),
                         ('new_fixed_budget', cand[cand.selected])]:
        piece = frame.copy()
        piece['point'] = point
        point_frames.append(piece)
    points = pd.concat(point_frames, ignore_index=True)
    bysplit = []
    for (split, point), frame in points.groupby(['split', 'point']):
        bysplit.append(dict(split=int(split), point=point, n_sources=len(frame),
            B_target_recognition=float((frame.B_prediction == 'Tripel').mean()),
            B_target_probability=frame.B_target_probability.mean(), B_target_distance=frame.B_target_distance.mean(),
            A_target_distance=frame.dT.mean(), dChange=frame.dChange.mean(), dID=frame.dID.mean(),
            n_fallback=int(frame.fallback.sum()), n_unknown_sources=int((frame.unknown_defect_n > 0).sum()),
            label='independent_B_C_source' if split >= 0 else 'all250_fit_descriptive_NOT_independent'))
    bysplit = pd.DataFrame(bysplit)
    save_table(out, 'migration_point_comparison_by_split.csv', bysplit)
    point_summary = []
    keys = ['B_target_recognition', 'B_target_probability', 'B_target_distance', 'A_target_distance', 'dChange', 'dID']
    for point in ['source', 'legacy_alpha1_rho1', 'new_fixed_budget']:
        raw = points[(points.split >= 0) & (points.point == point)]
        split_rows = bysplit[(bysplit.split >= 0) & (bysplit.point == point)]
        pooled = dict(point=point, weighting='pooled33_C_source_occurrences', n_sources=len(raw), n_splits=9,
            B_target_recognition=float((raw.B_prediction == 'Tripel').mean()),
            B_target_probability=raw.B_target_probability.mean(), B_target_distance=raw.B_target_distance.mean(),
            A_target_distance=raw.dT.mean(), dChange=raw.dChange.mean(), dID=raw.dID.mean())
        point_summary.append(pooled)
        equal = dict(point=point, weighting='equal9_split_mean', n_sources=33, n_splits=9)
        for key in keys:
            equal[key] = float(split_rows[key].mean())
            equal[key + '_SD_over_shared_beer_splits'] = float(split_rows[key].std(ddof=1))
        point_summary.append(equal)
        full = bysplit[(bysplit.split == -1) & (bysplit.point == point)].iloc[0]
        point_summary.append(dict(point=point, weighting='all250_fit_descriptive', n_sources=11, n_splits=0,
                                  **{key: full[key] for key in keys}))
    point_summary = pd.DataFrame(point_summary)
    save_table(out, 'migration_point_comparison_summary.csv', point_summary)
    # Eligibility reasons are separate from chemical feasibility and unknown certificates.
    decisions = cand[['candidate_id', 'split', 'source_beer', 'candidate_index', 'feasible',
                      'fully_observed_certificate', 'finite_native', 'pareto', 'selected', 'fallback']].copy()
    reasons, eligible = [], []
    for _, row in cand.iterrows():
        group = cand[(cand.split == row.split) & (cand.source_beer == row.source_beer)]
        base = float(group[group.candidate_index == 0].dT.iloc[0])
        why = []
        if not row.feasible: why.append('chemical_or_finite_infeasibility')
        if not row.finite_native: why.append('native_NA_original_fallback_exception' if row.candidate_index == 0 else 'nonfinite')
        if row.dChange > .5: why.append('dChange_budget_exceeded')
        if row.dID > .5: why.append('dID_budget_exceeded')
        if not row.dT < base - 1e-12: why.append('no_strict_target_improvement')
        good = not why
        if good and not row.selected: why.append('eligible_but_higher_lexicographic_objective')
        reasons.append(';'.join(why)); eligible.append(good)
    decisions['eligible_for_default_positive_transfer'] = eligible
    decisions['representative_exclusion_reason'] = reasons
    # Count violations in unprojected proposals without inventing unknown source values.
    proposal_bad = []
    for i, row in cand.iterrows():
        dr = defects[defects.candidate_id == row.candidate_id].set_index('feature')
        count = 0
        for f in meta.index:
            native = profiles['unprojected'][i, features.index(f)]
            concentration = 10. ** native if meta.loc[f, 'stored_scale'] == 'log10' else native
            if bool(dr.loc[f, 'source_observed']) and concentration > dr.loc[f, 'source'] + 1e-9:
                count += 1
        proposal_bad.append(count)
    decisions['unprojected_observed_increase_n'] = proposal_bad
    save_table(out, 'migration_candidate_decisions.csv.gz', decisions)
    budget_summary = budget.groupby(['split', 'budget']).agg(
        n_sources=('source_beer', 'size'), n_fallback=('fallback', 'sum'), dT=('dT', 'mean'),
        dChange=('dChange', 'mean'), dID=('dID', 'mean')).reset_index()
    save_table(out, 'migration_budget_by_split.csv', budget_summary)
    # Mean/median original-unit threshold records are never combined into a mixed-unit burden.
    selected_ids = set(cand[cand.selected].candidate_id)
    sd = defects[defects.candidate_id.isin(selected_ids)]
    threshold_rows = []
    for split_group, frame in [('C33_occurrences', sd[sd.split >= 0]), ('full11_descriptive', sd[sd.split == -1])]:
        for f, group in frame.groupby('feature'):
            for convention in ['mean', 'median']:
                threshold = group['threshold_' + convention].iloc[0]
                valid = group.source_observed & group['threshold_' + convention].notna()
                known = group[valid]
                threshold_rows.append(dict(scope=split_group, feature=f, unit=group.unit.iloc[0], convention=convention,
                    threshold=threshold, n_source_observed=int(group.source_observed.sum()), n_unknown_source=int((~group.source_observed).sum()),
                    n_pairs_with_known_threshold=int(valid.sum()),
                    source_above_threshold=int((known.source > threshold).sum()) if valid.any() else np.nan,
                    output_above_threshold=int((known.output > threshold).sum()) if valid.any() else np.nan,
                    mean_source_excess=known['source_excess_' + convention].mean() if valid.any() else np.nan,
                    mean_output_excess=known['output_excess_' + convention].mean() if valid.any() else np.nan,
                    observed_nonincrease_n=int((group.loc[group.source_observed, 'output'] <= group.loc[group.source_observed, 'source'] + 1e-9).sum())))
    save_table(out, 'migration_threshold_summary.csv', pd.DataFrame(threshold_rows))
    aggregate_summary = agg.groupby(['role', 'config', 'feature'], dropna=False).agg(
        n_blocks=('n_observed', 'size'), mean_abs_standardized_residual=('mean_abs_standardized_residual', 'mean'),
        outside_A90_fraction=('outside_A_inner90_fraction', 'mean')).reset_index()
    save_table(out, 'aggregate_summary.csv', aggregate_summary)
    sensory_summary = sensory.groupby('target', sort=False).agg(
        n_sources=('source_beer', 'size'), mean_delta=('delta', 'mean'), min_delta=('delta', 'min'),
        max_delta=('delta', 'max'), proxy_nonincrease_n=('proxy_nonincrease', 'sum')).reset_index()
    save_table(out, 'sensory_transfer_summary.csv', sensory_summary)
    picks = ['X4vg', 'diacetyl', 'dms', 'stale_hops', 't2n']
    fig, ax = plt.subplots(figsize=(7, 3.6))
    p = sensory_summary.set_index('target').loc[picks]
    ax.bar(picks, p.mean_delta, color='#397b9c')
    ax.scatter(np.arange(len(picks)), p.max_delta, marker='x', color='#b9533d', label='Maximum individual proxy increase')
    ax.axhline(0, color='black', lw=.8)
    ax.set(ylabel='Q1 processed-response prediction delta', title='Diagnostic proxy only; chemical nonincrease is NOT sensory safety')
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    for ext in ['png', 'pdf', 'svg']:
        fig.savefig(out / ('sensory_proxy_conflicts.' + ext), dpi=180, bbox_inches='tight')
    plt.close(fig)
    reasons = {
        'main': 'Keep as prespecified comparison/migration anchor, not an ED winner; matched ED worse than real A baseline and underdispersed.',
        'no_mean_shrink': 'Recognition improves but matched ED deteriorates; do not substitute recognizability for distribution fidelity.',
        'strong_shrink': 'Suppresses style signal; worse matched ED. Retained negative control.',
        'diagonal': 'Similar matched ED but worse correlation preservation; no unconditional shared-covariance superiority.',
        'low_temperature': 'Severe diversity collapse; retain as negative temperature sensitivity.',
        'full_temperature': 'Improved diversity but not matched ED; no holdout-driven promotion.',
        'style_bootstrap': '100% exact-copy positive control, original NAs retained; cannot count resampled rows as new evidence.',
        'shared_residual_bootstrap': 'Higher diversity but weaker recognition and measurable near-copy frequency; preserve tradeoff.',
        'factor_gaussian_rank8': 'Slightly lower matched ED than main, still worse than real baseline, and correlation loss; no claimed improvement.',
        'gaussian_copula': 'Better correlation error but lower diversity and worse matched ED; bounded empirical marginals do not establish composition.'}
    method_decisions = summary.copy()
    method_decisions['decision'] = ['fixed_anchor' if c == 'main' else 'retained_comparator_not_promoted' for c in method_decisions.config]
    method_decisions['reason'] = method_decisions.config.map(reasons)
    save_table(out, 'method_decisions.csv', method_decisions)
    solver_events = cand[~cand.solver_success].copy()
    save_table(out, 'solver_nonconvergence.csv', solver_events)
    solver_receipt = dict(n_nonconverged=len(solver_events), n_selected_nonconverged=int(solver_events.selected.sum()),
        n_pareto_nonconverged=int(solver_events.pareto.sum()),
        max_projected_gradient_inf=float(solver_events.solver_projected_gradient_inf.max()) if len(solver_events) else 0.,
        max_upper_violation=float(solver_events.solver_upper_violation_max.max()) if len(solver_events) else 0.,
        all_selected_converged=bool(cand.loc[cand.selected, 'solver_success'].all()),
        global_optimum_claim=False, action='Retain feasible iterates and their Pareto flags as algorithm outputs, not proven optima; no scientific rule changed.')
    (out / 'solver_receipt.json').write_text(json.dumps(solver_receipt, ensure_ascii=False, indent=2))
    numerical = numerical_crosscheck(root, out)
    # Existing scientific measurements are unchanged; this section only rearranges them.
    lines = ['## 补充复核与同口径对照', '',
        '**主要负结果：十个生成配置的三目标匹配ED均不及同样本数A实谱基线。**rank8只比main略低，仍非成功的分布改进；不据此更换预定main。',
        '样本匹配后结论弱于“40生成谱对少量A实谱”的非等样本比较；匹配ED含对角项且每类n很小，统计量仍有有限样本偏差。bootstrap有放回会产生重复，ED高于无放回A基线并不矛盾。',
        '采用/不提升为主方案的逐配置理由见[方法决策表](<method_decisions.csv>)；全部配置与负结果不删除。', '',
        '### source / 原v1约束端点 / 新代表：相同C源上的比较', '',
        '原v1端点即当前网格alpha=1,rho=1（main同一A拟合及投影），不是直接拼接旧报告数字。以下每行使用相同33次C源出现、同一B识别器；pooled33按源出现加权，equal9按split等权，不能混比。33次为11款原啤酒各三次，不是33个独立外部样本。', '',
        '|权重|方案|Tripel识别率|Tripel概率|B目标距离↓|A目标距离↓|', '|---|---|---:|---:|---:|---:|']
    for _, row in point_summary[point_summary.weighting != 'all250_fit_descriptive'].iterrows():
        lines.append('|%s|%s|%.6f|%.6f|%.6f|%.6f|' %
            (row.weighting, row.point, row.B_target_recognition, row.B_target_probability, row.B_target_distance, row.A_target_distance))
    lines.extend(['', '完整逐split值及SD见[九split对照](<migration_point_comparison_by_split.csv>)和[两种权重汇总](<migration_point_comparison_summary.csv>)。',
        '新代表更接近模型目标均值，却不保证比原端点更容易被独立B判为Tripel；它优化的是预定A目标与预算，不是B分类成功率。',
        '固定.5预算当前没有选择原谱回退，不等于无法失败；所有44组原NA回退候选及.25/.5/1预算结果均保留，回退分支经过逐值含NA复核。', '',
        '### 聚合经验一致性与感官代理负结果', '',
        '|聚合项|真实C带外率(9轮均值)|main生成带外率(9轮×22风格宏均值)|', '|---|---:|---:|'])
    for f in AGG:
        cr = aggregate_summary[(aggregate_summary.role == 'C') & (aggregate_summary.feature == f)].outside_A90_fraction.iloc[0]
        gr = aggregate_summary[(aggregate_summary.role == 'G') & (aggregate_summary.config == 'main') & (aggregate_summary.feature == f)].outside_A90_fraction.iloc[0]
        lines.append('|%s|%.4f|%.4f|' % (f, cr, gr))
    lines.extend(['', '这些只是原存储数值的可预测性；生成落入经验带也不能把五个公式unknown变成通过。', '',
        '|感官代理|平均变化|最大个体变化|不增源数/11|', '|---|---:|---:|---:|'])
    for f in picks:
        r = sensory_summary.set_index('target').loc[f]
        lines.append('|%s|%+.6f|%+.6f|%d|' % (f, r.mean_delta, r.max_delta, r.proxy_nonincrease_n))
    full = selected[selected.split == -1]
    lines.extend(['', '全量代表rho=0的源%d/11、rho=.5的源%d/11；固定目标优先会牺牲部分源类残差，不可宣称全部保留个性。' %
        (int((full.rho == 0).sum()), int((full.rho == .5).sum())),
        '[感官逐源变化](<sensory_transfer_diagnostics.csv>)保留所有550项，且没有反馈筛选；[代理冲突图](<sensory_proxy_conflicts.png>)不是真实品评。',
        'mean/median逐原单位阈值汇总见[阈值表](<migration_threshold_summary.csv>)；未加总ug/L与mg/L超阈负担。[候选排除理由](<migration_candidate_decisions.csv.gz>)分开化学可行、预算不符、无严格改进和代理/物理未知。', '',
        '### 数值警告不隐藏', '',
        '运行环境会发出matmul除零/溢出/invalid告警，原始计数与位置保留于[warnings](<warnings.json>)，不是把警告静默当作成功。',
        '以不调用BLAS的einsum重新构造A/B收缩协方差、Cholesky重构、B/C及留存G的Logistic分数/概率，并以独立dual线性方程解核对全部180个A-inner/full Ridge。%d个数组数值比较按rtol1e-9/atol1e-11通过。' % numerical['n_comparisons'],
        '最大绝对差：协方差%.3g、Logistic分数%.3g、Ridge预测%.3g。详见[数值交叉核查](<numerical_crosschecks.json>)。这是对已计算数组的核验，不是外部验证，也不声称已经识别/消除底层告警根因。' %
        (numerical['covariance_vs_explicit_max_abs_error'], numerical['logistic_score_vs_explicit_max_abs_error'], numerical['ridge_prediction_vs_dual_max_abs_error']), ''])
    lines.extend(['NumPy matmul、独立scipy BLAS dgemm及einsum对照的最大绝对差分别为%.3g / %.3g；全部输入与结果有限。触发操作、形状、幅度界、警告位置和可复核操作数见[触发操作](<matmul_trigger_operations.json>)及[操作数](<matmul_operands.npz>)。' %
        (numerical['numpy_vs_einsum_product_max_abs_error'], numerical['dgemm_vs_einsum_product_max_abs_error']),
        '三次非收敛（若数值相同重跑）以实际[solver收据](<solver_receipt.json>)为准：共%d项、被选代表%d项；最大投影梯度残差%.3g、上界违反%.3g。非收敛可行迭代点原样保留，不声称全局QP最优，repair后结果同样没有该最优性证明。' %
        (solver_receipt['n_nonconverged'], solver_receipt['n_selected_nonconverged'], solver_receipt['max_projected_gradient_inf'], solver_receipt['max_upper_violation']), ''])
    report_path = out / 'report.md'
    report = report_path.read_text(encoding='utf-8').split('\n## 补充复核与同口径对照\n')[0]
    report_path.write_text(report.rstrip() + '\n\n' + '\n'.join(lines), encoding='utf-8')
    result = dict(numerical_checks=numerical, source_sha256=sha(__file__),
                  scope='Existing fixed Q3 results reordered; no new candidate or selection tuning')
    (out / 'diagnostic_manifest.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result
```

=== B.39 code/research\_v2/q3\_research.py
<b.39-coderesearch_v2q3_research.py>
````
# AI-assisted research implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
# Frozen exploratory protocol; no original 0-6 scores or brewing/sensory guarantees.
"""Q3 v2. /usr/bin/python3 .../q3_research.py [--verify-only] [--replay].
Writes only output/research_v2/q3. Does not call any legacy main/output function.
"""
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / '赛道A-啤酒/output/research_v2/q3'
OUT.mkdir(parents=True, exist_ok=True)
for _name in ['OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
              'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[_name] = '1'
os.environ['MPLCONFIGDIR'] = str(OUT / '.mplconfig')
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import platform
import time
import warnings
from collections import Counter
import numpy as np
import pandas as pd
import scipy
from scipy.spatial.distance import cdist, pdist
from scipy.special import ndtri
from scipy.stats import rankdata
from scipy.optimize import minimize
import sklearn
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

PROTOCOL = ROOT / '赛道A-啤酒/code/research_v2/protocol.json'
EXPECTED_PROTOCOL = '640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
EVIDENCE = ROOT / '赛道A-啤酒/output/research_v2/evidence'
LEGACY = ROOT / '赛道A-啤酒/output/q3'
DATA = ROOT / '题目/初赛赛题/赛道A/附件/1.csv'
SEED = 20261023
TARGETS = ['Tripel', 'Kriek', 'Lambic']
DEFECTS = ['DMS', 'X2.3.butanedione', 'X4VG', 'X.E..2.nonenal',
           'acetaldehyde', 'DES', 'H2S', 'MeSH', 'SO2.mg.L.']
AGGREGATES = ['kcalperc', 'esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum']
CONFIGS = ['main', 'no_mean_shrink', 'strong_shrink', 'diagonal',
           'low_temperature', 'full_temperature', 'style_bootstrap',
           'shared_residual_bootstrap', 'factor_gaussian_rank8', 'gaussian_copula']
LEGACY_CONFIG = {'main': (2., 'shared', .65), 'no_mean_shrink': (0., 'shared', .65),
                 'strong_shrink': (10., 'shared', .65), 'diagonal': (2., 'diagonal', .65),
                 'low_temperature': (2., 'shared', .35), 'full_temperature': (2., 'shared', 1.)}
ROLES = ['A_generator', 'B_recognizer', 'C_real_holdout']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(a):
    a = np.array(a, dtype='<f8', order='C', copy=True)
    a[np.isnan(a)] = np.nan
    return hashlib.sha256(a.tobytes()).hexdigest()


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2,
                                      allow_nan=False), encoding='utf-8')


def csv(name, rows):
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    if name.endswith('.gz'):
        frame.to_csv(OUT / name, index=False, compression={'method': 'gzip', 'mtime': 0})
    else:
        frame.to_csv(OUT / name, index=False)
    return frame


def baseline_check():
    manifest = json.loads((OUT.parent / 'baseline_manifest.json').read_text())
    bad = [p for p, h in manifest['files'].items() if not (ROOT / p).is_file() or sha(ROOT / p) != h]
    return {'file_count': len(manifest['files']), 'unchanged': not bad, 'changed': bad}


def load_inputs():
    assert sha(PROTOCOL) == EXPECTED_PROTOCOL, 'Frozen protocol changed'
    protocol = json.loads(PROTOCOL.read_text())
    assert protocol['q3']['configs'] == CONFIGS
    assert protocol['q3']['migration']['candidate_count_per_source'] == 64
    d = pd.read_csv(DATA)
    tab = pd.read_csv(LEGACY / 'scale_threshold_audit.csv')
    membership = pd.read_csv(LEGACY / 'split_membership.csv')
    defectmeta = pd.read_csv(EVIDENCE / 'protected_defect_units_thresholds.csv').set_index('field')
    gate = pd.read_csv(EVIDENCE / 'aggregate_formula_gate.csv')
    assert len(d) == 250 and d.beer.is_unique and len(d.columns[3:]) == 231
    assert len(membership) == 2250 and set(gate.field) == set(AGGREGATES)
    assert not gate.formula_verified.any(), 'Formula gate changed; do not invent an amendment'
    return d, tab, membership, defectmeta


class WorkingTransform:
    """Exact v1 train-local monotone working transformation; unknown native stays native."""
    def __init__(self, audit):
        self.audit = audit.set_index('feature') if 'feature' in audit.columns else audit

    def fit(self, x):
        self.columns = list(x.columns)
        a = x.to_numpy(float)
        self.median = np.nanmedian(a, axis=0)
        assert np.isfinite(self.median).all(), 'An all-NA training column cannot be silently repaired'
        self.raw = np.array([self.audit.loc[f, 'storage_transform'] == 'identity' for f in self.columns])
        r = a[:, self.raw]
        self.raw_scale = np.array([np.nanmedian(v[v > 0]) if np.any(v > 0) else 1. for v in r.T])
        w = self.native_to_work(a)
        self.center = w.mean(axis=0)
        self.scale = w.std(axis=0, ddof=1)
        self.scale = np.where(self.scale > 1e-8, self.scale, 1.)
        z = self.transform(a)
        self.low, self.high = z.min(axis=0), z.max(axis=0)
        return self

    def native_to_work(self, x):
        a = np.asarray(x, dtype=float).copy()
        a = np.where(np.isfinite(a), a, self.median)
        a[:, self.raw] = np.log1p(np.maximum(a[:, self.raw], 0) / self.raw_scale)
        return a

    def transform(self, x):
        return (self.native_to_work(x) - self.center) / self.scale

    def inverse(self, z):
        a = np.asarray(z) * self.scale + self.center
        a[:, self.raw] = np.expm1(a[:, self.raw]) * self.raw_scale
        return pd.DataFrame(a, columns=self.columns)


def matmul(a, b):
    # Explicit contractions avoid previously observed macOS BLAS matmul warnings.
    return np.einsum('ij,jk->ik', a, b, optimize=False)


class Generator(WorkingTransform):
    def __init__(self, audit, config='main'):
        super().__init__(audit)
        self.config = config
        self.kappa, self.cov_kind, self.temp = LEGACY_CONFIG.get(config, (2., 'shared', .65))

    def fit(self, x, labels):
        super().fit(x)
        self.native_train = x.reset_index(drop=True).copy()
        self.labels = np.asarray(labels)
        self.classes = np.unique(labels)
        self.ztrain = self.transform(x)
        self.means, self.n = {}, {}
        residuals = self.ztrain.copy()
        for s in self.classes:
            idx = self.labels == s
            self.n[s] = int(idx.sum())
            empirical = self.ztrain[idx].mean(axis=0)
            self.means[s] = self.n[s] / (self.n[s] + self.kappa) * empirical
            residuals[idx] -= empirical
        self.residuals = residuals
        cov = LedoitWolf().fit(residuals).covariance_
        if self.cov_kind == 'diagonal':
            cov = np.diag(np.diag(cov))
        self.cov = cov + np.eye(len(self.columns)) * 1e-6
        self.chol = np.linalg.cholesky(self.cov)
        if self.config == 'factor_gaussian_rank8':
            _, singular, vt = np.linalg.svd(residuals, full_matrices=False)
            available = int(np.sum(singular > 1e-10))
            self.rank = min(8, available)
            self.loadings = vt[:self.rank].T * (singular[:self.rank] / np.sqrt(len(x) - 1))
            total_var = np.var(residuals, axis=0, ddof=1)
            self.noise_sd = np.sqrt(np.maximum(total_var - (self.loadings ** 2).sum(axis=1), 1e-6))
        if self.config == 'gaussian_copula':
            latent = np.column_stack([ndtri((rankdata(v, method='average') - .5) / len(x))
                                      for v in self.ztrain.T])
            self.copula_knots, self.copula_values = [], []
            for j in range(len(self.columns)):
                vals, first = np.unique(latent[:, j], return_index=True)
                self.copula_knots.append(vals)
                self.copula_values.append(self.ztrain[first, j])
            r = latent.copy()
            self.copula_means = {}
            for s in self.classes:
                idx = self.labels == s
                empirical = latent[idx].mean(axis=0)
                self.copula_means[s] = self.n[s] / (self.n[s] + 2.) * empirical
                r[idx] -= empirical
            self.copula_chol = np.linalg.cholesky(LedoitWolf().fit(r).covariance_ + np.eye(len(self.columns)) * 1e-6)
        return self

    def sample(self, style, n, rng):
        p = len(self.columns)
        if self.config == 'style_bootstrap':
            ix = rng.choice(np.flatnonzero(self.labels == style), n, replace=True)
            # Preserve original missingness; exact empirical copy is the positive control.
            return self.native_train.iloc[ix].reset_index(drop=True), 0.
        if self.config == 'shared_residual_bootstrap':
            z = self.means[style] + self.residuals[rng.randint(len(self.residuals), size=n)]
        elif self.config == 'factor_gaussian_rank8':
            z = (self.means[style] + self.temp * (
                matmul(rng.normal(size=(n, self.rank)), self.loadings.T) +
                rng.normal(size=(n, p)) * self.noise_sd))
        elif self.config == 'gaussian_copula':
            q = self.copula_means[style] + self.temp * matmul(rng.normal(size=(n, p)), self.copula_chol.T)
            clipped = np.mean(np.column_stack([(q[:, j] < k[0]) | (q[:, j] > k[-1])
                                               for j, k in enumerate(self.copula_knots)]))
            z = np.column_stack([np.interp(q[:, j], self.copula_knots[j], self.copula_values[j])
                                 for j in range(p)])
            return self.inverse(z), float(clipped)
        else:
            z = self.means[style] + self.temp * matmul(rng.normal(size=(n, p)), self.chol.T)
        clipped = float(((z < self.low) | (z > self.high)).mean())
        return self.inverse(np.clip(z, self.low, self.high)), clipped


def distance(a, b):
    return cdist(a, b) / np.sqrt(a.shape[1])


def energy(a, b):
    return float(2 * distance(a, b).mean() - distance(a, a).mean() - distance(b, b).mean())


def correlation(a):
    r = a - a.mean(axis=0)
    cov = np.einsum('ij,ik->jk', r, r, optimize=False)
    den = np.sqrt(np.outer(np.diag(cov), np.diag(cov)))
    return np.divide(cov, den, out=np.full_like(cov, np.nan), where=den > 1e-15)


def get_roles(d, membership, split):
    bybeer = d.set_index('beer', drop=False)
    sub = membership[membership.split == split]
    assert len(sub) == 250 and sub.beer.is_unique
    result = [bybeer.loc[sub[sub.role == role].beer].reset_index(drop=True) for role in ROLES]
    assert set(result[0].beer).isdisjoint(result[1].beer)
    assert set(result[0].beer).isdisjoint(result[2].beer)
    assert set(result[1].beer).isdisjoint(result[2].beer)
    return result


class AggregateDiagnostic:
    """Statistical predictability only; all five physical identities remain unverified."""
    def __init__(self, a, audit, split):
        self.features = [f for f in a.columns[3:] if f not in AGGREGATES]
        self.foldrows = []
        oof = np.full((len(a), len(AGGREGATES)), np.nan)
        kfold = KFold(3, shuffle=True, random_state=SEED + 30000 + max(split, 0))
        for fold, (tr, te) in enumerate(kfold.split(a)):
            transform = WorkingTransform(audit).fit(a.iloc[tr][self.features])
            xt, xv = transform.transform(a.iloc[tr][self.features]), transform.transform(a.iloc[te][self.features])
            for j, f in enumerate(AGGREGATES):
                y = a.iloc[tr][f].to_numpy(float)
                observed = np.isfinite(y)
                center, scale = np.mean(y[observed]), np.std(y[observed], ddof=1)
                scale = scale if scale > 1e-10 else 1.
                reg = Ridge(alpha=10., solver='svd').fit(xt[observed], (y[observed] - center) / scale)
                oof[te, j] = reg.predict(xv) * scale + center
            self.foldrows.extend([dict(split=split, fold=fold, beer=int(a.iloc[k].beer), role='validation') for k in te])
        yall = a[AGGREGATES].to_numpy(float)
        self.band = np.nanquantile(np.abs(oof - yall), .9, axis=0)
        self.scale_y = np.nanstd(yall, axis=0, ddof=1)
        self.scale_y = np.where(self.scale_y > 1e-10, self.scale_y, 1.)
        self.oofrows = []
        for i in range(len(a)):
            for j, f in enumerate(AGGREGATES):
                self.oofrows.append(dict(split=split, beer=int(a.iloc[i].beer), feature=f,
                    observed=yall[i, j], prediction=oof[i, j], residual=yall[i, j] - oof[i, j],
                    abs_residual_band90=self.band[j], scale_y_train=self.scale_y[j]))
        self.transformer = WorkingTransform(audit).fit(a[self.features])
        x = self.transformer.transform(a[self.features])
        self.models, self.yparameters = [], []
        for f in AGGREGATES:
            y = a[f].to_numpy(float)
            observed = np.isfinite(y)
            center, scale = y[observed].mean(), y[observed].std(ddof=1)
            scale = scale if scale > 1e-10 else 1.
            self.models.append(Ridge(alpha=10., solver='svd').fit(x[observed], (y[observed] - center) / scale))
            self.yparameters.append((center, scale))

    def summarize(self, frame, split, role, config='', style='all'):
        x = self.transformer.transform(frame[self.features])
        predicted = np.column_stack([reg.predict(x) * par[1] + par[0]
                                     for reg, par in zip(self.models, self.yparameters)])
        observed = frame[AGGREGATES].to_numpy(float)
        rows = []
        for j, f in enumerate(AGGREGATES):
            mask = np.isfinite(observed[:, j])
            residual = observed[mask, j] - predicted[mask, j]
            rows.append(dict(split=split, role=role, config=config, style=style, feature=f,
                n_observed=int(mask.sum()), mean_abs_residual=float(np.abs(residual).mean()) if len(residual) else np.nan,
                mean_abs_standardized_residual=float(np.abs(residual).mean() / self.scale_y[j]) if len(residual) else np.nan,
                outside_A_inner90_fraction=float((np.abs(residual) > self.band[j]).mean()) if len(residual) else np.nan,
                A_inner_abs_residual_band90=float(self.band[j]), physical_identity_verified=False))
        return rows


def objective_values(m, original, final):
    z = m.transform(original)[0]
    v = m.transform(final)[0]
    delta = m.means['Tripel'] - m.means['Pils/Lager']
    difference = (v - m.means['Tripel']) - (z - m.means['Pils/Lager'])
    if np.linalg.norm(delta) > 1e-15:
        e = delta / np.linalg.norm(delta)
        difference = difference - np.dot(difference, e) * e
    p = len(z)
    return (float(np.linalg.norm(v - m.means['Tripel']) / np.sqrt(p)),
            float(np.linalg.norm(v - z) / np.sqrt(p)),
            float(np.linalg.norm(difference) / np.sqrt(p)))


def nondominated(vals, feasible, tol=1e-10):
    vals = np.asarray(vals)
    out = np.zeros(len(vals), dtype=bool)
    ids = np.flatnonzero(feasible)
    for i in ids:
        dominates = np.all(vals[ids] <= vals[i] + tol, axis=1) & np.any(vals[ids] < vals[i] - tol, axis=1)
        out[i] = not dominates.any()
    return out


def choose_candidate(rows, budget):
    base = rows[0]['dT']
    eligible = [r for r in rows if r['feasible'] and r['finite_native'] and
                r['dChange'] <= budget and r['dID'] <= budget and r['dT'] < base - 1e-12]
    if not eligible:
        return 0
    return int(min(eligible, key=lambda r: (r['dT'], r['dChange'], r['dID'], r['alpha'], r['rho']))['candidate_index'])


def physical(native, f, meta):
    return 10. ** native if meta.loc[f, 'stored_scale'] == 'log10' else native


def migration_group(m, source, split, evaluator, clf, defectmeta):
    features = m.columns
    idx = np.array([features.index(f) for f in DEFECTS])
    precision = np.linalg.inv(m.cov[np.ix_(idx, idx)])
    adjustment = matmul(m.cov[:, idx], precision)
    records, defects, profiles, budgets, selections = [], [], [], [], []
    for _, srow in source.iterrows():
        original = pd.DataFrame([srow[features].to_numpy(float)], columns=features)
        z = m.transform(original)[0]
        capframe = original.copy()
        unknown = []
        for f in DEFECTS:
            if pd.isna(original[f].iloc[0]):
                assert m.raw[features.index(f)], 'Missing non-raw defect cannot be certified'
                capframe[f] = 0.
                unknown.append(f)
        cap = m.transform(capframe)[0, idx]
        grid = [(0., 1.)] + [(a, r) for a in list(np.arange(1, 21) / 20.) + [1.25] for r in [0., .5, 1.]]
        local, local_profiles = [], []
        for ci, (alpha, rho) in enumerate(grid):
            if alpha == 0:
                unprojected = conditioned = final = original.copy()
                success, status, iterations, clipped = True, 'exact_source_fallback', 0, 0.
                solver_objective, projected_gradient, upper_violation = 0., 0., 0.
                support_conflict = int(((z < m.low - 1e-9) | (z > m.high + 1e-9)).sum())
            else:
                u = (1 - alpha) * z + alpha * (m.means['Tripel'] + rho * (z - m.means['Pils/Lager']))
                fun = lambda q: .5 * np.dot(q - u[idx], np.dot(precision, q - u[idx]))
                jac = lambda q: np.dot(precision, q - u[idx])
                opt = minimize(fun, np.minimum(u[idx], cap), jac=jac, method='L-BFGS-B',
                               bounds=[(None, b) for b in cap],
                               options={'ftol': 1e-12, 'gtol': 1e-9, 'maxiter': 1000})
                conditioned_z = u + np.einsum('ij,j->i', adjustment, opt.x - u[idx], optimize=False)
                v = np.clip(conditioned_z, m.low, m.high)
                clipped = float(np.mean(np.abs(v - conditioned_z) > 1e-12))
                v[idx] = np.minimum(v[idx], cap)
                unprojected, conditioned, final = m.inverse(u[None, :]), m.inverse(conditioned_z[None, :]), m.inverse(v[None, :])
                for f in unknown:
                    final[f] = 0.  # Assumption, not a recovered/observed source value.
                success, status, iterations = bool(opt.success), str(opt.message), int(opt.nit)
                solver_objective = float(opt.fun)
                gradient = jac(opt.x)
                projected_gradient = float(np.max(np.abs(opt.x - np.minimum(opt.x - gradient, cap))))
                upper_violation = float(np.maximum(opt.x - cap, 0).max())
                support_conflict = int(((v < m.low - 1e-9) | (v > m.high + 1e-9)).sum())
            finite = bool(np.isfinite(final.to_numpy(float)).all())
            observed_checks = []
            cid = '%s_%s_%02d' % (split, int(srow.beer), ci)
            for f in DEFECTS:
                x0 = float(original[f].iloc[0])
                x1 = float(final[f].iloc[0])
                a, b = physical(x0, f, defectmeta), physical(x1, f, defectmeta)
                known = bool(np.isfinite(a))
                passed = bool(np.isfinite(b) and b <= a + 1e-9) if known else None
                if known:
                    observed_checks.append(passed)
                dr = dict(split=split, source_beer=int(srow.beer), candidate_index=ci, candidate_id=cid,
                    feature=f, unit=defectmeta.loc[f, 'unit'], source=a, output=b, delta=b - a,
                    source_observed=known, concentration_nonincrease=passed,
                    missing_source_policy='observed' if known else ('exact_original_NA' if alpha == 0 else 'zero_nonnegative_assumption'),
                    threshold_mean=defectmeta.loc[f, 'threshold_mean'], threshold_median=defectmeta.loc[f, 'threshold_median'])
                for convention in ['mean', 'median']:
                    threshold = dr['threshold_' + convention]
                    dr['source_excess_' + convention] = max(a - threshold, 0) if np.isfinite(a) and np.isfinite(threshold) else np.nan
                    dr['output_excess_' + convention] = max(b - threshold, 0) if np.isfinite(b) and np.isfinite(threshold) else np.nan
                defects.append(dr)
            feasible = bool(all(observed_checks) and (finite or alpha == 0))
            dt, dc, di = objective_values(m, original, final)
            duplicate = next((j for j, prev in enumerate(local_profiles)
                              if np.allclose(prev[2], final.to_numpy(float), atol=1e-10, rtol=0, equal_nan=True)), None)
            row = dict(split=split, source_beer=int(srow.beer), candidate_index=ci, candidate_id=cid,
                alpha=float(alpha), rho=float(rho), dT=dt, dChange=dc, dID=di,
                feasible=feasible, finite_native=finite, observed_nonincrease=bool(all(observed_checks)),
                observed_defect_n=len(observed_checks), unknown_defect_n=len(unknown),
                fully_observed_certificate=(len(unknown) == 0), unknown_fields=';'.join(unknown),
                rejection_reason='' if feasible else ('nonfinite_output' if not finite else 'observed_defect_increase'),
                solver_success=success, solver_status=status, solver_iterations=iterations,
                solver_objective=solver_objective, solver_projected_gradient_inf=projected_gradient,
                solver_upper_violation_max=upper_violation,
                optimization_global_optimum_claim=False,
                repair_clipped_coordinate_fraction=clipped, final_support_conflict_n=support_conflict,
                duplicate_of=duplicate, fallback=(ci == 0))
            local.append(row)
            local_profiles.append((unprojected.to_numpy(float), conditioned.to_numpy(float), final.to_numpy(float)))
        vals = np.array([[r['dT'], r['dChange'], r['dID']] for r in local])
        pareto = nondominated(vals, [r['feasible'] for r in local])
        choice = choose_candidate(local, .5)
        for i, r in enumerate(local):
            r['pareto'] = bool(pareto[i])
            r['selected'] = i == choice
        for budget in [.25, .5, 1.]:
            chosen = choose_candidate(local, budget)
            budgets.append(dict(split=split, source_beer=int(srow.beer), budget=budget,
                candidate_index=chosen, alpha=local[chosen]['alpha'], rho=local[chosen]['rho'],
                dT=local[chosen]['dT'], dChange=local[chosen]['dChange'], dID=local[chosen]['dID'],
                fallback=chosen == 0))
        # External B scoring occurs strictly AFTER Pareto and representative selection.
        native_all = pd.DataFrame(np.vstack([p[2] for p in local_profiles]), columns=features)
        z_b = evaluator.transform(native_all)
        prediction, probabilities = clf.predict(z_b), clf.predict_proba(z_b)
        ti = list(clf.classes_).index('Tripel')
        for i, r in enumerate(local):
            r['B_prediction'] = str(prediction[i])
            r['B_target_probability'] = float(probabilities[i, ti])
            r['B_target_distance'] = float(np.linalg.norm(z_b[i] - evaluator.means['Tripel']) / np.sqrt(len(features)))
        selections.append(dict(local[choice], source_dT=local[0]['dT'],
            source_B_target_probability=local[0]['B_target_probability'],
            source_B_target_distance=local[0]['B_target_distance'],
            source_B_target_prediction=local[0]['B_prediction'],
            pareto_candidate_n=int(pareto.sum())))
        records.extend(local)
        profiles.extend(local_profiles)
    return records, defects, profiles, budgets, selections


def savefig(fig, name):
    for ext in ['png', 'pdf', 'svg']:
        fig.savefig(OUT / (name + '.' + ext), dpi=180, bbox_inches='tight')
    plt.close(fig)


def figures_and_report(style, splits, migrations, selected, aggregates, manifest):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'pdf.fonttype': 42, 'svg.fonttype': 'none'})
    target = style[style['style'].isin(TARGETS)]
    summary = splits.groupby('config', sort=False).agg(
        matched_ED=('primary_matched_ED', 'mean'), matched_ED_SD=('primary_matched_ED', 'std'),
        matched_baseline=('primary_matched_baseline', 'mean'), recognition=('generated_recognition', 'mean'),
        diversity_ratio=('diversity_ratio', 'mean'), correlation_MAE=('correlation_MAE', 'mean'),
        exact_copy=('exact_copy_rate', 'mean'), near_copy=('near_copy_rate', 'mean'))
    summary = summary.reindex(CONFIGS)
    csv('summary_metrics.csv', summary.reset_index())
    csv('target_styles_summary.csv', target.groupby(['config', 'style'], sort=False).mean(numeric_only=True).reset_index())
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6))
    for ax, col, title in zip(axes, ['matched_ED', 'diversity_ratio', 'exact_copy'],
                              ['Three-target matched ED (lower)', 'All-style diversity ratio', 'Numeric exact-copy rate']):
        ax.barh(CONFIGS, summary[col], color=['#cb7257' if c == 'style_bootstrap' else '#397b9c' for c in CONFIGS])
        ax.set_title(title)
    axes[0].axvline(summary.matched_baseline.iloc[0], color='black', ls='--', label='A vs C')
    axes[0].legend(frameon=False)
    axes[1].axvline(1, color='black', ls='--')
    fig.tight_layout()
    savefig(fig, 'generation_comparison')
    final = migrations[migrations.split == -1]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    colors = plt.cm.tab20(np.linspace(0, 1, final.source_beer.nunique()))
    for (beer, group), color in zip(final.groupby('source_beer'), colors):
        axes[0].scatter(group.dChange, group.dT, s=8, alpha=.13, color=color)
        p = group[group.pareto]
        axes[0].scatter(p.dChange, p.dT, s=17, alpha=.8, color=color)
        s = group[group.selected].iloc[0]
        axes[0].scatter([s.dChange], [s.dT], marker='*', s=85, color=color, edgecolor='black', linewidth=.5)
        axes[1].scatter([s.dChange], [s.dID], color=color, s=30, label=str(beer))
    axes[0].set(xlabel='Source displacement', ylabel='A target distance', title='All candidates, Pareto and fixed-budget choices')
    axes[1].set(xlabel='Source displacement', ylabel='Orthogonal identity loss', title='0.5 is a statistical budget, NOT safety')
    axes[1].axvline(.5, color='gray', ls='--'); axes[1].axhline(.5, color='gray', ls='--')
    fig.tight_layout(); savefig(fig, 'migration_pareto')
    external = selected[selected.split >= 0]
    source_rate = float((external.source_B_target_prediction == 'Tripel').mean())
    selected_rate = float((external.B_prediction == 'Tripel').mean())
    full = selected[selected.split == -1]
    main = summary.loc['main']
    lines = ['# Q3 v2：小样本生成对照与多目标迁移', '',
        '**这是同一250款啤酒、看过v1后的探索性再分析，不是新外部验证。**', '',
        '## 冻结规格与实测执行', '',
        '- 协议SHA256：`%s`。Python %s；单线程；旧9个A/B/C成员和顺序不变。' % (EXPECTED_PROTOCOL, platform.python_version()),
        '- 十个配置均计算、全部保留；每轮22风格各40谱，共79,200评估谱。最终三个目标每配置各200，共6,000谱。',
        '- 主指标是三个目标风格等权、20次固定无放回n_A样本匹配的经验ED；B独立拟合距离标度/识别器，C不选择配置或迁移参数。',
        '- 9轮共享原250啤酒，SD只是重划分敏感性；20次MC也不是新增实样本或置信区间。', '',
        '## 生成比较：完整候选而非只报获胜者', '',
        '|配置|三目标匹配ED↓|轮间SD|22风格多样性比|22风格精确复制率|',
        '|---|---:|---:|---:|---:|']
    for config, row in summary.iterrows():
        lines.append('|%s|%.6f|%.6f|%.4f|%.4f|' % (config, row.matched_ED, row.matched_ED_SD, row.diversity_ratio, row.exact_copy))
    lines.extend(['', '样本数匹配A实谱对C基线ED为%.6f；main为%.6f。' % (main.matched_baseline, main.matched_ED),
        '风格bootstrap是记忆阳性对照，保留被抽原行的NA；其复制率/缺失和重复不是新算法成功。共享残差bootstrap无额外温度；因子模型rank≤8，剩余方差对角噪声；copula只用A经验边际。',
        '所有配置的识别率、全40谱ED、匹配coverage、相关误差、裁剪和支持域计数保留于[逐风格指标](<evaluation_by_style.csv>)和[逐轮指标](<evaluation_splits.csv>)。识别率提高可能来自集中到风格中心，不能单凭该指标宣称真实。',
        '近复制阈值=.1×每轮C到全部A最近B空间距离的中位数，仅用于事后报告；退化阈值NA。距离和复制率不是隐私或无记忆保证。', '',
        '## 五项聚合：没有公式就不能伪造恒等', '',
        'kcalperc和四sum都是计算属性，但本轮证据未识别完整组分/权重/单位/构造次序。五项formula_verified均为false，未实施物理恒等投影。',
        '另用排除全部五聚合项的226维基础特征、A内3折Ridge(alpha=10)预测每项，目标仅用观测值拟合。90%绝对OOF残差带是描述性的经验一致性诊断，既不是严格预测区间，也不是质量守恒/正确公式。所有预处理在相应训练内。',
        'B/C及每配置每风格的经验带外率完整保留于[聚合经验诊断](<aggregate_diagnostics.csv.gz>)；带内不能解除公式unknown。', '',
        '## 多目标迁移、约束代价与回退', '',
        '主迁移生成器预定为main，不根据C选择。每源64候选：alpha=0唯一原NA谱，加alpha=.05…1/1.25、rho=0/.5/1。Gaussian条件投影后支持域repair，不声称含支持域约束的全局QP最优。',
        '三个最小化目标为A目标距离、源位移和正交风格主方向的残差损失；最后一项仅为统计个体性定义，不等于感官个体性。逐源Pareto保留重复标识和全部失败/拒绝原因。',
        '固定代表只在位移≤.5、残差损失≤.5内最小目标距离，须严格改善，否则精确回退。预算是统计尺度，不是物理安全阈值。',
        '- 外层C源共%d次出现：B独立Tripel识别率 %.4f → %.4f；概率 %.6f → %.6f。只在选择完成后打分，不进入Pareto/代表选择。' %
        (len(external), source_rate, selected_rate, external.source_B_target_probability.mean(), external.B_target_probability.mean()),
        '- 全量11源：非零迁移%d，原谱回退%d；平均A目标距离 %.6f → %.6f；平均改动 %.6f。全量拟合和全量B描述不是泛化证据。' %
        (int((~full.fallback).sum()), int(full.fallback.sum()), full.source_dT.mean(), full.dT.mean(), full.dChange.mean()),
        '- 全量源九缺陷97项观测、2项Diacetyl未知；九项完整可核验9/11。缺测正迁移零输出仅来自非负边界假设，证书仍NA；回退保留原NA。',
        '- DMS/DES/H2S/MeSH单位ug/L，其他保护项mg/L。mean/median感官参考阈值分别计算超阈负担；MeSH、nonenal阈值NA。阈值不是食品安全限值或全风格适宜上限，不增加也不等于低于阈值。',
        '- 留出源低于A下界时优先保留缺陷上界；支持域冲突原样报告，不伪称完全分布内。Stale hops无一对一化学字段/阈值，真实非恶化不可核验。', '',
        '## 模型闭环 ≠ 现实品评', '',
        'Q1 v1全数据部署模型只提供50维处理后感官画像与逐源代理冲突诊断，不用于本轮化学选择；它已见过原250啤酒，预测不是独立品评。原始0–6仍不可识别。',
        '化学不增加不能保证50维多变量感官预测单调；所有代理恶化也保留。未验证真实酿造可达性、反应/质量守恒、真实stale hops、真实口感安全。需要新批次、盲品、受控添加/酿造与主办方公式/LOD说明。', '',
        '## 复现与审计数据', '',
        '```bash', '/usr/bin/python3 赛道A-啤酒/code/research_v2/q3_research.py',
        '/usr/bin/python3 赛道A-啤酒/code/research_v2/q3_research.py --verify-only --replay', '```', '',
        '- [配置与哈希](<run_manifest.json>)、[复算检查](<checks.json>)、[警告](<warnings.json>)、[失败/solver日志](<failure_log.json>)。',
        '- [20次匹配子样本指标](<matched_mc.csv.gz>)、[块seed/完整数组哈希](<generation_blocks.csv>)和[评估复核谱](<evaluation_samples.npz>)；--replay逐块重建并核对全部79,200谱哈希。',
        '- [最终6000谱](<final_generated_profiles.npz>)、[全部迁移候选](<migration_candidates.csv.gz>)、[未投影/条件投影/repair后谱](<migration_profiles.npz>)、[逐源选择](<migration_selected.csv>)。',
        '- [逐候选逐缺陷原单位/双阈值/NA证书](<migration_defects.csv.gz>)、[预算敏感性](<migration_budget_sensitivity.csv>)。',
        '- [生成比较图](<generation_comparison.png>)、[Pareto图](<migration_pareto.png>)（另有SVG/PDF）。',
        '', '本报告由实际数值表自动生成；独立审计另行执行。'])
    (OUT / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def run():
    started = time.time()
    before = baseline_check()
    assert before['unchanged'], before
    d, audit, membership, defectmeta = load_inputs()
    features = list(d.columns[3:])
    csv('split_membership.csv', membership)
    csv('defect_units_thresholds.csv', defectmeta.reset_index())
    csv('aggregate_formula_gate.csv', pd.read_csv(EVIDENCE / 'aggregate_formula_gate.csv'))
    metrics, splitmetrics, mcrows, blocks, realpreds = [], [], [], [], []
    aggregate_rows, aggregate_oof, aggregate_folds = [], [], []
    migration_rows, defect_rows, migration_profiles, budget_rows, selected_rows = [], [], [], [], []
    verification_samples, verification_index = [], []
    eval_parameters = {}
    for split in range(9):
        a, b, c = get_roles(d, membership, split)
        evaluator = Generator(audit).fit(b[features], b.tasting_category_fine)
        zb, zc, za = evaluator.transform(b[features]), evaluator.transform(c[features]), evaluator.transform(a[features])
        clf = LogisticRegression(C=.03, class_weight='balanced', max_iter=2000, random_state=SEED).fit(zb, b.tasting_category_fine)
        realp = clf.predict(zc)
        realpreds.extend([dict(split=split, beer=int(row.beer), style=row.tasting_category_fine, prediction=str(realp[i])) for i, row in c.iterrows()])
        nearest_real = distance(zc, za).min(axis=1)
        near_threshold = .1 * float(np.median(nearest_real))
        valid_threshold = np.isfinite(near_threshold) and near_threshold > 0
        aggregate = AggregateDiagnostic(a, audit, split)
        aggregate_oof.extend(aggregate.oofrows); aggregate_folds.extend(aggregate.foldrows)
        aggregate_rows.extend(aggregate.summarize(b, split, 'B'))
        aggregate_rows.extend(aggregate.summarize(c, split, 'C'))
        eval_parameters['split%d_center' % split] = evaluator.center
        eval_parameters['split%d_scale' % split] = evaluator.scale
        eval_parameters['split%d_median' % split] = evaluator.median
        eval_parameters['split%d_raw_scale' % split] = evaluator.raw_scale
        realresid = np.vstack([zc[c.tasting_category_fine.to_numpy() == s] -
                              zc[c.tasting_category_fine.to_numpy() == s].mean(axis=0) for s in evaluator.classes])
        realcorr = correlation(realresid)
        for config in CONFIGS:
            m = Generator(audit, config).fit(a[features], a.tasting_category_fine)
            rng = np.random.RandomState(SEED + split)
            generated_residuals, localmetrics = [], []
            for si, s in enumerate(m.classes):
                g, clipped = m.sample(s, 40, rng)
                zg = evaluator.transform(g)
                a_s = za[a.tasting_category_fine.to_numpy() == s]
                c_s = zc[c.tasting_category_fine.to_numpy() == s]
                n_match = len(a_s)
                baseline = energy(a_s, c_s)
                refdist = distance(c_s, a_s).min(axis=1)
                matched_rng = np.random.RandomState(SEED + 200000 + split * 1000 + si)
                matches, coverages = [], []
                for draw in range(20):
                    ix = matched_rng.choice(40, n_match, replace=False)
                    ed = energy(zg[ix], c_s)
                    coverage = float((distance(c_s, zg[ix]).min(axis=1) <= refdist).mean())
                    matches.append(ed); coverages.append(coverage)
                    mcrows.append(dict(split=split, config=config, style=s, draw=draw, n_match=n_match,
                        matched_ED=ed, baseline_ED=baseline, matched_coverage=coverage, indices=';'.join(str(i) for i in ix)))
                nearest = distance(zg, za).min(axis=1)
                diversity = float(pdist(zg).mean() / np.sqrt(len(features)))
                realdiv = float(pdist(c_s).mean() / np.sqrt(len(features))) if len(c_s) > 1 else np.nan
                support = m.transform(g)
                row = dict(split=split, config=config, style=s, n_A=len(a_s), n_B=int((b.tasting_category_fine == s).sum()),
                    n_C=len(c_s), n_generated=40, matched_ED=float(np.mean(matches)),
                    matched_ED_mcSD=float(np.std(matches, ddof=1)), baseline_ED=baseline, all40_ED=energy(zg, c_s),
                    generated_recognition=float((clf.predict(zg) == s).mean()),
                    real_C_recognition=float((realp[c.tasting_category_fine.to_numpy() == s] == s).mean()),
                    diversity=diversity, real_diversity=realdiv, diversity_ratio=diversity / realdiv if realdiv > 0 else np.nan,
                    matched_coverage=float(np.mean(coverages)),
                    all40_coverage=float((distance(c_s, zg).min(axis=1) <= refdist).mean()),
                    G_to_A_nearest_mean=float(nearest.mean()), C_to_A_nearest_mean=float(nearest_real.mean()),
                    C_to_A_nearest_median=float(np.median(nearest_real)), near_copy_threshold=near_threshold,
                    exact_copy_rate=float((nearest < 1e-8).mean()),
                    near_copy_rate=float((nearest < near_threshold).mean()) if valid_threshold else np.nan,
                    clipping=clipped, finite_coordinate_fraction=float(np.isfinite(g.to_numpy(float)).mean()),
                    support_violation_fraction=float(((support < m.low - 1e-8) | (support > m.high + 1e-8)).mean()))
                metrics.append(row); localmetrics.append(row)
                generated_residuals.append(zg - zg.mean(axis=0))
                blocks.append(dict(split=split, config=config, style=s, seed=SEED + split, style_order=si,
                    n_generated=40, array_sha256=array_sha(g.to_numpy(float)), rng_rule='Reset once per config/split; consume styles in np.unique order'))
                aggregate_rows.extend(aggregate.summarize(g, split, 'G', config, str(s)))
                if s in TARGETS:
                    for j in range(5):
                        verification_index.append(dict(split=split, config=config, style=s, generated_index=j))
                        verification_samples.append(g.iloc[j].to_numpy(float))
            gen_corr = correlation(np.vstack(generated_residuals))
            mask = np.triu(np.ones_like(realcorr, dtype=bool), 1) & np.isfinite(realcorr) & np.isfinite(gen_corr)
            target_metrics = [r for r in localmetrics if r['style'] in TARGETS]
            sr = dict(split=split, config=config,
                primary_matched_ED=float(np.mean([r['matched_ED'] for r in target_metrics])),
                primary_matched_baseline=float(np.mean([r['baseline_ED'] for r in target_metrics])),
                correlation_MAE=float(np.mean(np.abs(realcorr[mask] - gen_corr[mask]))), correlation_pairs=int(mask.sum()))
            for key in ['generated_recognition', 'diversity_ratio', 'exact_copy_rate', 'near_copy_rate', 'matched_ED', 'baseline_ED', 'clipping']:
                sr[key] = float(np.nanmean([r[key] for r in localmetrics]))
            splitmetrics.append(sr)
            if config == 'main':
                source = c[c.tasting_category_fine == 'Pils/Lager']
                result = migration_group(m, source, split, evaluator, clf, defectmeta)
                migration_rows.extend(result[0]); defect_rows.extend(result[1]); migration_profiles.extend(result[2]); budget_rows.extend(result[3]); selected_rows.extend(result[4])
        print('Finished split', split, flush=True)
    # Full-data deliverables are descriptive, never appended to held-out metrics.
    generated_all, generated_index = [], []
    for config in CONFIGS:
        m = Generator(audit, config).fit(d[features], d.tasting_category_fine)
        rng = np.random.RandomState(SEED)
        for s in TARGETS:
            g, _ = m.sample(s, 200, rng)
            generated_all.extend(g.to_numpy(float))
            generated_index.extend([dict(config=config, style=s, sample_id='%s_%s_%03d' % (config, s, j)) for j in range(200)])
    full_m = Generator(audit).fit(d[features], d.tasting_category_fine)
    full_z = full_m.transform(d[features])
    full_clf = LogisticRegression(C=.03, class_weight='balanced', max_iter=2000, random_state=SEED).fit(full_z, d.tasting_category_fine)
    result = migration_group(full_m, d[d.tasting_category_fine == 'Pils/Lager'], -1, full_m, full_clf, defectmeta)
    migration_rows.extend(result[0]); defect_rows.extend(result[1]); migration_profiles.extend(result[2]); budget_rows.extend(result[3]); selected_rows.extend(result[4])
    csv('generation_blocks.csv', blocks)
    csv('evaluation_sample_index.csv', verification_index)
    np.savez_compressed(OUT / 'evaluation_samples.npz', native=np.asarray(verification_samples), columns=np.array(features))
    np.savez_compressed(OUT / 'evaluator_transforms.npz', **eval_parameters)
    csv('final_generated_index.csv', generated_index)
    np.savez_compressed(OUT / 'final_generated_profiles.npz', native=np.asarray(generated_all), columns=np.array(features))
    csv('matched_mc.csv.gz', mcrows)
    style = csv('evaluation_by_style.csv', metrics)
    splits = csv('evaluation_splits.csv', splitmetrics)
    csv('real_holdout_predictions.csv', realpreds)
    aggregates = csv('aggregate_diagnostics.csv.gz', aggregate_rows)
    csv('aggregate_A_inner_residuals.csv.gz', aggregate_oof)
    csv('aggregate_inner_membership.csv', aggregate_folds)
    migrations = csv('migration_candidates.csv.gz', migration_rows)
    csv('migration_defects.csv.gz', defect_rows)
    selected = csv('migration_selected.csv', selected_rows)
    csv('migration_budget_sensitivity.csv', budget_rows)
    np.savez_compressed(OUT / 'migration_profiles.npz',
        unprojected=np.vstack([p[0] for p in migration_profiles]),
        conditioned=np.vstack([p[1] for p in migration_profiles]),
        repaired=np.vstack([p[2] for p in migration_profiles]), columns=np.array(features))
    failures = [{'candidate_id': r['candidate_id'], 'solver_status': r['solver_status'],
                 'rejection_reason': r['rejection_reason'], 'retained': True}
                for r in migration_rows if not r['solver_success'] or not r['feasible']]
    dump('failure_log.json', {'failed_fit_blocks': [], 'solver_or_constraint_events': failures,
         'policy': 'Every candidate retained. A solver warning is not hidden, or automatically a chemical failure.'})
    # Diagnostic all-data sensory projections, NEVER fed to choose_candidate.
    import joblib
    bundle = joblib.load(ROOT / '赛道A-啤酒/output/q1/model.joblib')
    gpred = bundle['model'].predict(pd.DataFrame(np.asarray(generated_all), columns=features)[bundle['features']])
    native_selected = np.vstack([p[2] for p, r in zip(migration_profiles, migration_rows) if r['split'] == -1 and r['selected']])
    selected_full = selected[selected.split == -1]
    source_full = d.set_index('beer').loc[selected_full.source_beer, features].reset_index(drop=True)
    tpred = bundle['model'].predict(pd.DataFrame(native_selected, columns=features)[bundle['features']])
    spred = bundle['model'].predict(source_full[bundle['features']])
    np.savez_compressed(OUT / 'sensory_diagnostics.npz', generated=gpred, source=spred, transferred=tpred, targets=np.array(bundle['targets']))
    sensory_changes = []
    for i, beer in enumerate(selected_full.source_beer):
        for j, f in enumerate(bundle['targets']):
            sensory_changes.append(dict(source_beer=int(beer), target=f, source_prediction=spred[i, j],
                output_prediction=tpred[i, j], delta=tpred[i, j] - spred[i, j],
                proxy_nonincrease=bool(tpred[i, j] <= spred[i, j] + 1e-9), real_sensory_verified=False))
    csv('sensory_transfer_diagnostics.csv', sensory_changes)
    versions = {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__,
                'scipy': scipy.__version__, 'sklearn': sklearn.__version__, 'matplotlib': matplotlib.__version__}
    input_paths = [DATA, LEGACY / 'split_membership.csv', LEGACY / 'scale_threshold_audit.csv',
                   EVIDENCE / 'aggregate_formula_gate.csv', EVIDENCE / 'protected_defect_units_thresholds.csv',
                   ROOT / '赛道A-啤酒/output/q1/model.joblib']
    manifest = dict(protocol_sha256=sha(PROTOCOL), source_sha256=sha(__file__),
        source_path=str(Path(__file__).relative_to(ROOT)), input_sha256={str(p.relative_to(ROOT)): sha(p) for p in input_paths},
        versions=versions, threads=1, seed=SEED, generated_seed_rule='SEED+split, reset per config; final SEED; sequential style order',
        matched_seed_rule='SEED+200000+split*1000+np.unique_style_index; 20 draws/config',
        aggregate_fold_seed_rule='SEED+30000+split; KFold3 shuffled',
        command='/usr/bin/python3 赛道A-啤酒/code/research_v2/q3_research.py' + (' ' + ' '.join(sys.argv[1:]) if sys.argv[1:] else ''),
        baseline_before=before, baseline_after=baseline_check(), elapsed_seconds=time.time() - started,
        n_generation_blocks=len(blocks), n_evaluation_generated=79200, n_final_generated=len(generated_all),
        n_migration_candidates=len(migration_rows), n_migration_source_occurrences=len(selected_rows),
        migration_model='main, fixed before execution; all-data split=-1 descriptive only',
        sensory_status='Q1 v1 all250 deployment projections; diagnostic only, not independent sensory evaluation',
        retained_real_boundaries=['all five aggregate formulas unverified', 'stale hops chemical map unknown',
            'two Pils/Lager Diacetyl baselines unknown', 'nonenal/MeSH thresholds unknown',
            'original0-6 unidentified', 'no external validation or brewing experiment'])
    assert manifest['baseline_after']['unchanged'], manifest['baseline_after']
    dump('run_manifest.json', manifest)
    figures_and_report(style, splits, migrations, selected, aggregates, manifest)
    from q3_diagnostics import run_diagnostics
    run_diagnostics(ROOT, OUT)
    manifest['additional_source_sha256'] = {'q3_diagnostics.py': sha(Path(__file__).with_name('q3_diagnostics.py'))}
    manifest['elapsed_seconds'] = time.time() - started
    manifest['baseline_after'] = baseline_check()
    assert manifest['baseline_after']['unchanged']
    dump('run_manifest.json', manifest)
    print('Finished all outputs', json.dumps({k: manifest[k] for k in ['elapsed_seconds', 'n_final_generated', 'n_migration_candidates']}), flush=True)


def verify(replay=False):
    d, audit, membership, defectmeta = load_inputs()
    features = list(d.columns[3:])
    metrics = pd.read_csv(OUT / 'evaluation_by_style.csv')
    splits = pd.read_csv(OUT / 'evaluation_splits.csv')
    mc = pd.read_csv(OUT / 'matched_mc.csv.gz')
    blocks = pd.read_csv(OUT / 'generation_blocks.csv')
    cand = pd.read_csv(OUT / 'migration_candidates.csv.gz')
    defects = pd.read_csv(OUT / 'migration_defects.csv.gz')
    with np.load(OUT / 'migration_profiles.npz') as archive:
        profiles = {key: archive[key] for key in archive.files}  # Cache once without changing any numerical values.
    generated = np.load(OUT / 'final_generated_profiles.npz')
    selected = pd.read_csv(OUT / 'migration_selected.csv')
    checks = {}
    checks['protocol_hash'] = sha(PROTOCOL) == EXPECTED_PROTOCOL
    checks['baseline_206_unchanged'] = baseline_check()['unchanged']
    checks['split_partition_unique'] = all(len(x) == 250 and x.beer.is_unique for _, x in membership.groupby('split'))
    checks['each_beer_C_three'] = bool((membership[membership.role == 'C_real_holdout'].groupby('beer').size() == 3).all())
    checks['all_ten_configs_and_1980_style_rows'] = len(metrics) == 1980 and set(metrics.config) == set(CONFIGS)
    checks['all20_MC_per_block'] = len(mc) == 39600 and bool((mc.groupby(['split', 'config', 'style']).size() == 20).all())
    grouped = mc.groupby(['split', 'config', 'style']).matched_ED.mean()
    from_metrics = metrics.set_index(['split', 'config', 'style']).matched_ED
    checks['matched_ED_recomputed'] = bool(np.allclose(grouped.sort_index(), from_metrics.sort_index(), atol=1e-11, rtol=1e-9))
    primary = metrics[metrics['style'].isin(TARGETS)].groupby(['split', 'config']).matched_ED.mean()
    checks['primary_macro_recomputed'] = bool(np.allclose(primary.sort_index(), splits.set_index(['split', 'config']).primary_matched_ED.sort_index(), atol=1e-11, rtol=1e-9))
    checks['final6000_231'] = generated['native'].shape == (6000, 231)
    missing_n = (~np.isfinite(generated['native'])).sum(axis=1)
    index = pd.read_csv(OUT / 'final_generated_index.csv')
    checks['nonbootstrap_outputs_finite'] = bool((missing_n[index.config.to_numpy() != 'style_bootstrap'] == 0).all())
    checks['all2816_migration_rows_profiles'] = len(cand) == 2816 and profiles['repaired'].shape == (2816, 231)
    checks['all64_per_source'] = bool((cand.groupby(['split', 'source_beer']).size() == 64).all())
    observed = defects.source_observed
    checks['all_observed_candidate_defects_nonincrease'] = bool((defects.loc[observed, 'output'] <= defects.loc[observed, 'source'] + 1e-9).all())
    checks['unknown_certificate_stays_NA'] = bool(defects.loc[~observed, 'concentration_nonincrease'].isna().all())
    checks['unknown_positive_outputs_zero'] = bool((defects.loc[(~observed) & (defects.candidate_index > 0), 'output'] == 0).all())
    checks['unknown_thresholds_stay_NA'] = bool(defects.loc[defects.feature.isin(['MeSH', 'X.E..2.nonenal']), ['threshold_mean', 'threshold_median']].isna().all().all())
    pareto_ok, selected_ok, objective_ok, fallback_ok, profiledefect_ok = True, True, True, True, True
    models = {}
    max_objective_error = 0.
    for (split, beer), group in cand.groupby(['split', 'source_beer'], sort=False):
        split, beer = int(split), int(beer)
        if split not in models:
            a = d if split == -1 else get_roles(d, membership, split)[0]
            models[split] = Generator(audit).fit(a[features], a.tasting_category_fine)
        model = models[split]
        original = d.set_index('beer').loc[[beer], features].reset_index(drop=True)
        rows = group.to_dict('records')
        expected_pareto = nondominated(group[['dT', 'dChange', 'dID']].to_numpy(), group.feasible.to_numpy())
        pareto_ok &= np.array_equal(expected_pareto, group.pareto.to_numpy())
        choice = choose_candidate(rows, .5)
        selected_ok &= list(group[group.selected].candidate_index) == [choice]
        for global_index, row in group.iterrows():
            final = pd.DataFrame(profiles['repaired'][global_index:global_index + 1], columns=features)
            obj = np.array(objective_values(model, original, final))
            error = float(np.max(np.abs(obj - row[['dT', 'dChange', 'dID']].to_numpy(float))))
            max_objective_error = max(max_objective_error, error)
            objective_ok &= error < 1e-9
            if int(row.candidate_index) == 0 or (bool(row.selected) and bool(row.fallback)):
                fallback_ok &= np.allclose(final.to_numpy(), original.to_numpy(), rtol=0, atol=0, equal_nan=True)
            dr = defects[defects.candidate_id == row.candidate_id].set_index('feature')
            for f in DEFECTS:
                actual = physical(float(final[f].iloc[0]), f, defectmeta)
                recorded = dr.loc[f, 'output']
                profiledefect_ok &= (np.isnan(actual) and np.isnan(recorded)) or np.isclose(actual, recorded, rtol=1e-9, atol=1e-11)
    checks['all_objectives_recomputed_from_profiles'] = bool(objective_ok)
    checks['all_Pareto_recomputed'] = bool(pareto_ok)
    checks['all_fixed_budget_choices_recomputed'] = bool(selected_ok)
    checks['exact_source_fallback_including_NA'] = bool(fallback_ok)
    checks['physical_defect_logs_match_profiles'] = bool(profiledefect_ok)
    replay_ok = None
    if replay:
        replay_ok = True
        for split in range(9):
            a = get_roles(d, membership, split)[0]
            for config in CONFIGS:
                m = Generator(audit, config).fit(a[features], a.tasting_category_fine)
                rng = np.random.RandomState(SEED + split)
                for s in m.classes:
                    g, _ = m.sample(s, 40, rng)
                    expected = blocks[(blocks.split == split) & (blocks.config == config) & (blocks['style'] == s)].array_sha256.iloc[0]
                    replay_ok &= array_sha(g.to_numpy(float)) == expected
            print('Replay checked split', split, flush=True)
        checks['all79200_profiles_hash_replayed'] = bool(replay_ok)
    # A source's NA is never made into a full observed certificate.
    final_selected = selected[selected.split == -1]
    checks['final_unknown_sources_two'] = int((final_selected.unknown_defect_n > 0).sum()) == 2
    checks['final_full_observation_nine'] = int(final_selected.fully_observed_certificate.sum()) == 9
    byte_count = sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())
    result = {'checks': checks, 'all_passed': all(checks.values()), 'n_checks': len(checks),
        'max_objective_abs_error': max_objective_error, 'artifact_bytes_at_check': byte_count,
        'under50MB_target': byte_count < 50_000_000, 'replay_requested': replay,
        'boundary': 'Computational checks only; no real sensory/physical composition/brewing guarantee.'}
    dump('checks.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    assert result['all_passed'], result
    return result


def scientific_fingerprints():
    result = {}
    for filename in ['evaluation_by_style.csv', 'evaluation_splits.csv', 'generation_blocks.csv', 'matched_mc.csv.gz']:
        if (OUT / filename).is_file():
            result[filename] = sha(OUT / filename)
    for filename in ['final_generated_profiles.npz', 'migration_profiles.npz', 'evaluation_samples.npz']:
        if (OUT / filename).is_file():
            with np.load(OUT / filename) as data:
                for key in data.files:
                    if data[key].dtype.kind in 'fiu':
                        result[filename + ':' + key] = array_sha(data[key])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--replay', action='store_true')
    args = parser.parse_args()
    previous = scientific_fingerprints() if not args.verify_only else {}
    if previous and not (OUT / 'initial_run_receipt.json').exists():
        receipt = {'scientific_fingerprints': previous,
                   'note': 'Original successful execution retained before adding diagnostics. No scientific specification changed.'}
        for filename in ['run_manifest.json', 'warnings.json', 'failure_log.json', 'checks.json']:
            if (OUT / filename).exists():
                receipt[filename] = json.loads((OUT / filename).read_text())
        dump('initial_run_receipt.json', receipt)
    with threadpool_limits(limits=1), warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        if not args.verify_only:
            run()
        verify(replay=args.replay)
    counts = Counter((w.category.__name__, str(w.message), w.filename, w.lineno) for w in captured)
    name = 'verification_warnings.json' if args.verify_only else 'warnings.json'
    dump(name, {'total': len(captured), 'events': [{'category': cat, 'message': msg, 'filename': filename, 'line': line, 'count': n}
                                                for (cat, msg, filename, line), n in counts.items()]})
    if previous:
        current = scientific_fingerprints()
        same = {key: current.get(key) == value for key, value in previous.items()}
        dump('rerun_stability.json', {'unchanged_scientific_fingerprints': same,
             'all_unchanged': all(same.values()), 'previous': previous, 'current': current,
             'reason': 'Additional numeric/solver/report diagnostics only; no candidate, parameter, split, output-profile or selection change.'})
        assert all(same.values()), 'Unexpected change in original scientific arrays/metrics'


if __name__ == '__main__':
    main()
````

=== B.40 code/research\_v2/run\_all.py
<b.40-coderesearch_v2run_all.py>
```
#!/usr/bin/python3
"""Offline, v2-only reproduction. Never calls the legacy run_all or changes inputs.

Default: rerun the frozen evidence/model/audit entrypoints, compare all existing
v2 scientific CSV/NPZ tables numerically, and verify the preserved v1 fingerprints.
--verify-only: rerun the independent audit without retraining.
--check-integrity: check only the frozen protocol and original files.
Python 3.9; research reanalysis, not independent external scientific validation.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
REPO = WORK.parent
OUT = WORK / 'output/research_v2'
PROTOCOL = HERE / 'protocol.json'
BASELINE = OUT / 'baseline_manifest.json'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_frozen_files():
    baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
    actual = sha256(PROTOCOL)
    if actual != baseline['protocol_sha256']:
        raise AssertionError('Frozen protocol hash changed: ' + actual)
    failures = []
    for relative, expected in baseline['files'].items():
        path = REPO / relative
        if not path.is_file():
            failures.append({'path': relative, 'reason': 'missing'})
        elif sha256(path) != expected:
            failures.append({'path': relative, 'reason': 'sha256_changed'})
    for name, expected in baseline['stage_one_gate_hashes'].items():
        path = OUT / 'evidence' / name
        if not path.is_file() or sha256(path) != expected:
            failures.append({'path': 'evidence/' + name, 'reason': 'frozen_stage_one_gate_changed'})
    if failures:
        raise AssertionError('Preserved input/v1/evidence gate changed: ' + json.dumps(failures, ensure_ascii=False))
    return {'protocol_sha256': actual, 'files_checked': len(baseline['files']),
            'official_input_count': len(baseline['official_inputs']),
            'stage_one_gates_checked': len(baseline['stage_one_gate_hashes']),
            'baseline_commit': baseline['baseline_git_commit'], 'status': 'pass'}


def scientific_snapshot():
    import numpy as np
    import pandas as pd
    snapshot = {}
    for module in ['q1', 'q2', 'q3']:
        directory = OUT / module
        if not directory.exists():
            continue
        for path in sorted(directory.rglob('*')):
            relative = str(path.relative_to(OUT))
            if path.is_file() and (path.name.endswith('.csv') or path.name.endswith('.csv.gz')):
                snapshot[relative] = ('csv', pd.read_csv(path), sha256(path))
            elif path.is_file() and path.suffix == '.npz':
                with np.load(path, allow_pickle=False) as data:
                    snapshot[relative] = ('npz', {k: data[k].copy() for k in data.files}, sha256(path))
    return snapshot


def compare_snapshots(before, after):
    import numpy as np
    import pandas as pd
    if not before:
        return {'status': 'not_tested_first_run', 'reason': 'No previous v2 scientific outputs exist.', 'compared': 0}
    if set(before) != set(after):
        raise AssertionError('Scientific artifact set changed on replay: ' + repr(sorted(set(before) ^ set(after))))
    results = []
    for relative in sorted(before):
        kind, a, old_hash = before[relative]
        kind2, b, new_hash = after[relative]
        if kind != kind2:
            raise AssertionError('Artifact format changed: ' + relative)
        if kind == 'csv':
            pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9, atol=1e-11)
        else:
            if set(a) != set(b):
                raise AssertionError('NPZ keys changed: ' + relative)
            for key in sorted(a):
                if a[key].shape != b[key].shape or a[key].dtype.kind != b[key].dtype.kind:
                    raise AssertionError('NPZ schema changed: ' + relative + '/' + key)
                if a[key].dtype.kind in 'biufc':
                    if not np.allclose(a[key], b[key], rtol=1e-9, atol=1e-11, equal_nan=True):
                        raise AssertionError('NPZ values changed: ' + relative + '/' + key)
                elif not np.array_equal(a[key], b[key]):
                    raise AssertionError('NPZ labels changed: ' + relative + '/' + key)
        results.append({'artifact': relative, 'status': 'pass', 'sha256_before': old_hash,
                        'sha256_after': new_hash, 'byte_identical': old_hash == new_hash})
    return {'status': 'pass', 'compared': len(results), 'rtol': 1e-9, 'atol': 1e-11,
            'note': 'Semantic comparison; compressed file timestamps need not be byte-identical.', 'artifacts': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--verify-only', action='store_true')
    modes.add_argument('--check-integrity', action='store_true')
    args = parser.parse_args()
    started = time.monotonic()
    initial = verify_frozen_files()
    print('Frozen protocol and preserved v1/input integrity:', initial, flush=True)
    if args.check_integrity:
        return
    protocol = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    env = os.environ.copy()
    for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
        env[name] = '1'
    entrypoints = protocol['entrypoints']
    modules = ['audit'] if args.verify_only else ['evidence', 'q1', 'q2', 'q3', 'audit']
    source_hashes = {name: sha256(HERE / entrypoints[name]) for name in modules}
    source_tree = {str(path.relative_to(HERE)): sha256(path) for path in sorted(HERE.glob('*.py'))}
    previous = {} if args.verify_only else scientific_snapshot()
    steps = []
    failure = None
    try:
        for name in modules:
            script = HERE / entrypoints[name]
            print('\n>>> v2 ' + name + ': ' + script.name, flush=True)
            then = time.monotonic()
            subprocess.run([sys.executable, str(script)], cwd=str(REPO), env=env, check=True)
            if sha256(script) != source_hashes[name]:
                raise AssertionError('Source changed while running: ' + script.name)
            steps.append({'module': name, 'status': 'pass', 'seconds': time.monotonic() - then,
                          'script_sha256': source_hashes[name]})
        final = verify_frozen_files()
        source_after = {str(path.relative_to(HERE)): sha256(path) for path in sorted(HERE.glob('*.py'))}
        if source_after != source_tree:
            raise AssertionError('V2 helper/source tree changed during replay')
        comparison = {'status': 'not_requested_verify_only'} if args.verify_only else compare_snapshots(previous, scientific_snapshot())
    except Exception as error:
        failure = error
        final = verify_frozen_files()
        comparison = {'status': 'failed', 'error': str(error)}
    report = {'scope': 'Offline computation/artifact replay; not new external validation.',
              'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'python': sys.version, 'mode': 'verify_only' if args.verify_only else 'full_reproduction',
              'status': 'fail' if failure else 'pass', 'seconds': time.monotonic() - started,
              'initial_integrity': initial, 'final_integrity': final, 'steps': steps,
              'source_tree_sha256': source_tree, 'scientific_replay': comparison}
    destination = OUT / ('verification_checks.json' if args.verify_only else 'reproduction_checks.json')
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ['steps', 'scientific_replay']}, ensure_ascii=False, indent=2))
    print('Scientific replay:', comparison.get('status'), comparison.get('compared'), flush=True)
    if failure:
        raise failure


if __name__ == '__main__':
    main()
```

=== B.41 code/research\_v2/test\_integration.py
<b.41-coderesearch_v2test_integration.py>
```
"""Small regression tests for the v2 replay gate; no official inputs are needed."""
import unittest
import numpy as np
import pandas as pd
from run_all import compare_snapshots


class ReplayGateTests(unittest.TestCase):
    def csv(self, value=1.0):
        return {'q1/test.csv': ('csv', pd.DataFrame({'beer': [1, 2], 'value': [value, np.nan]}), str(value))}

    def test_small_float_roundoff_is_accepted(self):
        self.assertEqual(compare_snapshots(self.csv(), self.csv(1.0 + 1e-12))['compared'], 1)

    def test_changed_scientific_value_is_rejected(self):
        with self.assertRaises(AssertionError):
            compare_snapshots(self.csv(), self.csv(2.0))

    def test_changed_csv_schema_is_rejected(self):
        newer = self.csv()
        newer['q1/test.csv'][1].columns = ['beer', 'different_target']
        with self.assertRaises(AssertionError):
            compare_snapshots(self.csv(), newer)

    def test_missing_output_is_rejected(self):
        with self.assertRaises(AssertionError):
            compare_snapshots(self.csv(), {})

    def test_first_run_is_not_misreported_as_reproduced(self):
        self.assertEqual(compare_snapshots({}, self.csv())['status'], 'not_tested_first_run')

    def test_npz_numeric_nan_and_string_replay(self):
        old = {'q3/test.npz': ('npz', {'x': np.array([1.0, np.nan]), 's': np.array(['a', 'b'])}, 'old')}
        self.assertEqual(compare_snapshots(old, old)['status'], 'pass')

    def test_npz_changed_labels_are_rejected(self):
        old = {'q3/test.npz': ('npz', {'s': np.array(['a', 'b'])}, 'old')}
        new = {'q3/test.npz': ('npz', {'s': np.array(['a', 'c'])}, 'new')}
        with self.assertRaises(AssertionError):
            compare_snapshots(old, new)

    def test_npz_changed_shape_is_rejected(self):
        old = {'q3/test.npz': ('npz', {'x': np.ones((2, 3))}, 'old')}
        new = {'q3/test.npz': ('npz', {'x': np.ones((3, 2))}, 'new')}
        with self.assertRaises(AssertionError):
            compare_snapshots(old, new)


if __name__ == '__main__':
    unittest.main()
```

=== B.42 code/run\_all.py
<b.42-coderun_all.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""One-command sequential model reproduction; no web access and no raw-data edits.
Run from any directory: /usr/bin/python3 path/to/code/run_all.py
Requires the official attachment files in the repository's original data location.
PDF/DOCX rendering is separate (render_paper.py), with optional Pandoc/Typst tools.
"""
import os
import sys
import json
import hashlib
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
OUTPUT = HERE.parent / 'output'


def fingerprint():
    names = ['1.csv', '2.csv', '3.xlsx', '4.csv', '5.csv', '6.csv', '7.csv', '8.xlsx']
    return {name: hashlib.sha256((DATA/name).read_bytes()).hexdigest() for name in names}


def main():
    before = fingerprint()  # Fail early if official inputs have not been supplied.
    env = os.environ.copy()
    for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
        env[name] = '1'
    for filename in ['q1_train.py', 'q1_sensitivity.py', 'q1_validate.py',
                     'q2_network.py', 'q2_validate.py', 'q2_publication_figures.py',
                     'q3_model.py', 'q3_publication_figures.py', 'verify_outputs.py']:
        print('\n>>> ' + filename, flush=True)
        subprocess.run([sys.executable, str(HERE/filename)], check=True, env=env)
    after = fingerprint()
    if before != after:
        raise RuntimeError('An official input was changed during reproduction')
    (OUTPUT/'input_sha256.json').write_text(json.dumps(after, ensure_ascii=False, indent=2))
    print('\nAll model steps and integration checks passed; official inputs unchanged.')


if __name__ == '__main__':
    main()
```

=== B.43 code/verify\_outputs.py
<b.43-codeverify_outputs.py>
```
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Independent integration checks; no training, no mutations of model outputs.
Run: /usr/bin/python3 赛道A-啤酒/code/verify_outputs.py
Checks arithmetic/artifact consistency; this is not external scientific validation.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from sklearn.metrics import r2_score

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / '题目/初赛赛题/赛道A/附件'
OUT = ROOT / 'output'


def main():
    checks = []

    def check(condition, name, details=None):
        if not bool(condition):
            raise AssertionError(name + ': ' + str(details))
        checks.append({'check': name, 'status': 'pass', 'details': details})

    x = pd.read_csv(DATA / '1.csv')
    panel = pd.read_csv(DATA / '4.csv').set_index('beer').loc[x.beer].reset_index()
    targets = list(panel.columns[3:])
    y = panel[targets].to_numpy(float)
    check(x.beer.is_unique and panel.beer.is_unique, 'unique_beer_identity')
    check(len(targets) == 50, 'fifty_panel_targets')
    bundle = joblib.load(OUT / 'q1/model.joblib')
    check(not set(bundle['features']) & {'beer', 'beer_id', 'tasting_category_fine'},
          'metadata_not_used_as_sensory_features')
    cv = pd.read_csv(OUT / 'q1/cv_folds.csv').set_index('beer').loc[x.beer]
    check(len(cv) == len(x) and cv.outer_fold.nunique() == 5 and cv.index.is_unique,
          'every_beer_has_one_outer_test_fold')
    pred = pd.read_csv(OUT / 'q1/predictions_oof_standardized.csv').set_index('beer').loc[x.beer]
    p = pred[targets].to_numpy(float)
    metrics = pd.read_csv(OUT / 'q1/metrics.csv').set_index('model').loc['NestedSelector']
    rmse = float(np.sqrt(np.mean((y-p)**2)))
    r2 = float(r2_score(y, p, multioutput='uniform_average'))
    check(np.isclose(rmse, metrics.rmse, atol=1e-12) and
          np.isclose(r2, metrics.macro_r2, atol=1e-12),
          'independent_oof_metric_recomputation', {'rmse': rmse, 'macro_r2': r2})
    proxy = pd.read_csv(OUT / 'q1/predictions_oof_proxy_0_6.csv').set_index('beer').loc[x.beer]
    grades = proxy[targets].to_numpy(float)
    check(np.isfinite(grades).all() and ((grades >= 0) & (grades <= 6)).all() and
          (grades == np.floor(grades)).all(), 'proxy_grades_are_integers_zero_to_six')
    rebuilt = np.zeros_like(grades)
    folds = cv.outer_fold.to_numpy()
    for fold in np.unique(folds):
        tr, te = folds != fold, folds == fold
        for j in range(len(targets)):
            reference = np.sort(y[tr, j])
            percentile = (np.searchsorted(reference, p[te, j], 'left') +
                          np.searchsorted(reference, p[te, j], 'right'))/(2.*len(reference))
            rebuilt[te, j] = np.clip(np.floor(7*percentile), 0, 6)
    check(np.array_equal(grades, rebuilt), 'proxy_thresholds_use_outer_training_labels_only')
    raw = pd.read_csv(OUT / 'q1/summary_raw_0_6_unidentifiable_all250.csv')
    check(raw.iloc[:, 1:-1].isna().all().all(), 'unidentifiable_original_grades_not_fabricated')
    fitted = pd.read_csv(OUT / 'q1/predictions_fitted_standardized.csv').set_index('beer').loc[x.beer]
    replay = bundle['model'].predict(x[bundle['features']])
    check(np.allclose(replay, fitted[targets].to_numpy(), atol=1e-12),
          'saved_model_prediction_replay')

    top = pd.read_csv(OUT / 'q2/top3_all_50_dimensions.csv')
    check(len(top) == 150 and top.target.nunique() == 50 and
          top.groupby('target')['rank'].apply(lambda s: set(s) == {1, 2, 3}).all(),
          'q2_every_panel_dimension_has_exactly_three_factors')
    selections = pd.read_csv(OUT / 'q2/bootstrap_top3_selections.csv')
    chosen = selections[selections.method == 'consensus']
    b = chosen.bootstrap.nunique()
    freq = chosen.groupby(['target', 'feature']).size()/b
    compare = [float(freq.get((r.target, r.feature), 0.)) for r in top.itertuples()]
    check(b >= 200 and np.allclose(compare, top.consensus_top3_frequency),
          'bootstrap_frequencies_rebuilt_from_selection_log', {'replicates': int(b)})
    eligible = set(pd.read_csv(OUT / 'q2/feature_mapping.csv').query(
        "feature_type == 'individual_compound'").feature)
    check(set(top.feature) <= eligible, 'q2_top_factors_exclude_aggregate_and_pool_parameters')

    generated = pd.read_csv(OUT / 'q3/generated_profiles.csv')
    features = list(x.columns[3:])
    check(len(generated) == 600 and generated.groupby('target_style').size().eq(200).all(),
          'three_target_styles_have_two_hundred_profiles_each')
    check(np.isfinite(generated[features].to_numpy()).all(), 'generated_native_profiles_are_finite')
    tr = pd.read_csv(OUT / 'q3/transferred_profiles.csv')
    check(len(tr) == 11 and tr.source_beer.is_unique and
          set(tr.source_beer) == set(x.loc[x.tasting_category_fine == 'Pils/Lager', 'beer']),
          'eleven_pils_lager_sources_all_transferred_once')
    defect = pd.read_csv(OUT / 'q3/transfer_defect_audit.csv')
    observed = np.isfinite(defect.source) & np.isfinite(defect.transferred)
    known = defect.loc[observed]
    check((known.transferred <= known.source + 1e-8).all(),
          'all_observed_defect_concentrations_nonincreasing',
          {'observed_pairs': int(observed.sum()), 'unknown_pairs': int((~observed).sum()),
           'not_a_guarantee_for_missing_baselines': True})
    check(int((~observed).sum()) == 2, 'two_missing_diacetyl_baselines_remain_explicit')
    membership = pd.read_csv(OUT / 'q3/split_membership.csv')
    disjoint = True
    for split, group in membership.groupby('split'):
        role_sets = [set(g.beer) for role, g in group.groupby('role')]
        disjoint &= (len(role_sets) == 3 and len(group) == 250 and group.beer.is_unique
                     and set(group.beer) == set(x.beer))
    check(disjoint and membership.split.nunique() == 9,
          'q3_generator_evaluator_holdout_roles_are_disjoint_in_every_split')
    ccounts = membership[membership.role == 'C_real_holdout'].groupby('beer').size()
    check(set(ccounts.index) == set(x.beer) and ccounts.eq(3).all(),
          'each_real_beer_is_held_out_three_times')
    secondary = pd.read_csv(OUT / 'q3/secondary_surrogate_safe_audit.csv')
    check(len(secondary) == 11 and
          (secondary.secondary_stale_hops <= secondary.source_stale_hops + 1e-9).all(),
          'secondary_stale_hops_model_proxy_does_not_increase',
          {'nonzero_transfers': int((secondary.alpha > 0).sum()),
           'fallbacks': int(secondary.fallback_to_source.sum()),
           'not_independent_sensory_validation': True})
    safe = pd.read_csv(OUT / 'q3/secondary_surrogate_safe_transfers.csv').set_index('source_beer')
    source = x.set_index('beer').loc[safe.index]
    replay_safe = bundle['model'].predict(safe[bundle['features']])
    stale_index = bundle['targets'].index('stale_hops')
    declared = secondary.set_index('source_beer').loc[safe.index]
    check(np.allclose(replay_safe[:, stale_index], declared.secondary_stale_hops, atol=1e-12),
          'secondary_proxy_replayed_from_saved_q1_model')
    defects = defect.feature.unique().tolist()
    src_values = source[defects].to_numpy(float)
    out_values = safe[defects].to_numpy(float)
    finite = np.isfinite(src_values) & np.isfinite(out_values)
    check((out_values[finite] <= src_values[finite] + 1e-8).all(),
          'secondary_screen_preserves_observed_chemical_constraints')
    result = {'scope': 'artifact arithmetic and replay, not independent experimental validation',
              'checks_passed': len(checks), 'checks': checks}
    destination = OUT / 'integration_checks.json'
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
```

=== B.44 output/audit/inspect\_attachments.py
<b.44-outputauditinspect_attachments.py>
```
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Read-only independent attachment audit; outputs only audit directory."""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
from openpyxl import load_workbook
P=Path(__file__).resolve().parents[3]/'题目/初赛赛题/赛道A/附件'
O=Path(__file__).resolve().parent
out={}
for name in ['1.csv','2.csv','3.xlsx','4.csv','5.csv','6.csv','7.csv','8.xlsx','数据说明.txt']:
 out[name]={'sha256':hashlib.sha256((P/name).read_bytes()).hexdigest()}
for i in [1,2,4,5,6,7]:
 d=pd.read_csv(P/('%s.csv'%i));out[str(i)+'.csv'].update(shape=list(d.shape),columns=list(d.columns),missing=int(d.isna().sum().sum()))
a=pd.read_csv(P/'1.csv').set_index('beer');b=pd.read_excel(P/'8.xlsx',sheet_name='Calibrated chemical dataset').set_index('beer')
rows=[]
for c in b.select_dtypes('number').columns:
 if c not in a or c=='beer_id':continue
 x=a[c].astype(float); y=b[c].reindex(a.index).astype(float); m=x.notna()&y.notna()&(y>0)
 rows.append({'column':c,'positive_pairs':int(m.sum()),'max_abs_log10_error':float(np.max(np.abs(x[m]-np.log10(y[m])))),'max_abs_ln_error':float(np.max(np.abs(x[m]-np.log(y[m])))),'max_abs_raw_error':float(np.max(np.abs(x[m]-y[m]))),'calibrated_zero_count':int((y==0).sum()),'calibrated_min':float(y.min()),'calibrated_max':float(y.max())})
pd.DataFrame(rows).to_csv(O/'transform_evidence.csv',index=False)
t=pd.read_excel(P/'8.xlsx',sheet_name='Sensory thresholds');t.to_csv(O/'threshold_reference.csv',index=False)
n=pd.read_excel(P/'8.xlsx',sheet_name='Sensory names');n.to_csv(O/'sensory_names.csv',index=False)
w=load_workbook(P/'3.xlsx',data_only=False)
out['3.xlsx']['sheets']=w.sheetnames
out['3.xlsx']['summary_cells']={str(c.coordinate):c.value for row in w['summary'] for c in row if c.value is not None}
out['3.xlsx']['beer1_nonempty']={str(c.coordinate):c.value for row in w['beer_1'] for c in row if c.value is not None}
for i in [4,7]:
 d=pd.read_csv(P/('%s.csv'%i));out[str(i)+'.csv']['beer_unique']=bool(d.beer.is_unique);out[str(i)+'.csv']['beer_matches_1']=bool(d.beer.tolist()==a.index.tolist())
base={c.coordinate:c.value for row in w['beer_1'] for c in row if c.value is not None and c.coordinate!='S3'}
out['3.xlsx']['all_cards_identical_except_beer_number']=all({c.coordinate:c.value for row in w[s] for c in row if c.value is not None and c.coordinate!='S3'}==base for s in w.sheetnames[:-1])
r2=pd.read_csv(P/'2.csv',index_col=0);r5=pd.read_csv(P/'5.csv',index_col=0);r6=pd.read_csv(P/'6.csv',index_col=0)
x=a.drop(columns=['beer_id','tasting_category_fine']);y=pd.read_csv(P/'4.csv').set_index('beer').loc[a.index].drop(columns=['beer_id','tasting_category_fine'])
# Explicit semantic order: file 5 puts carbonation before aftertaste and body.
y=y[list(y.columns[:46])+['co2','aftertaste','body','overall']]
indices=[list(r2.columns).index(c) for c in r6.index]
checks={}
for method in ['spearman','pearson']:
 for key,actual,ref in [('2',x.corr(method=method).to_numpy(),r2.to_numpy()),('5',y.corr(method=method).to_numpy(),r5.to_numpy()),('6',pd.concat([x.iloc[:,indices],y],axis=1).corr(method=method).iloc[:44,44:].to_numpy(),r6.to_numpy())]:
  err=abs(actual-ref);checks[key+'_'+method]={'max_abs':float(np.nanmax(err)),'mae':float(np.nanmean(err))}
(O/'correlation_checks.json').write_text(json.dumps(checks,indent=2))
(O/'attachment_evidence.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str))
print(pd.DataFrame(rows).to_string(index=False))
print('\nDEFECT REFERENCES\n',t[t.astype(str).apply(lambda x:x.str.contains('diacet|DMS|Dimethyl|nonenal|4VG|vinyl|stale',case=False)).any(axis=1)].to_string(index=False))
print('\nSENSORY sources',n.groupby('dataset').size().to_dict())
print('\n3 summary first cells',list(out['3.xlsx']['summary_cells'].items())[:12])
print('\n3 beer1 nonempty',out['3.xlsx']['beer1_nonempty'])
```

=== B.45 冻结机器评价协议
<b.45-冻结机器评价协议>
```
{
  "protocol_id": "beer-research-v2-20261023-r1",
  "status": "frozen_before_v2_model_execution",
  "scope": "Exploratory reanalysis of the same 250 beers after seeing v1. Local protocol freeze is not a registered confirmatory study or new external validation.",
  "stage_one_gate": "output/research_v2/evidence/checks.json; score_identification_gate.json; q1_log_ratio_gate.csv; aggregate_formula_gate.csv; Lead task-9 acceptance",
  "seed": 20261023,
  "python": "/usr/bin/python3 (3.9)",
  "threads": 1,
  "sample_key": "beer",
  "q1_forbidden_predictors": ["beer", "beer_id", "tasting_category_fine"],
  "label_scale": "Original-author processed sensory response: per-taster SD scaling and mean-centering then panel aggregation; not an identifiable inverse of beer-level z-scores.",
  "original_0_6_recovered": false,
  "raw_score_output_policy": "NA; any seven-bin output is an explicitly assumed relative proxy only",
  "private_data_policy": "Official attachments stay local and read-only; no public upload, no organizer contact or submission by this run.",
  "entrypoints": {
    "evidence": "evidence_audit.py",
    "q1": "q1_research.py",
    "q2": "q2_research.py",
    "q3": "q3_research.py",
    "audit": "audit_verify.py"
  },
  "q1": {
    "outer_splits": "Exact beer membership from legacy output/q1/cv_folds.csv; five folds, seed 20261023; no new favorable split",
    "inner_cv": {"folds": 3, "shuffle": true, "seed_rule": "20261023 + outer_fold_1_based"},
    "selection_metric": "Negative mean squared residual standardized by INNER TRAINING target population SD (ddof=0), averaged equally across all 50 targets and three validation folds; same criterion as v1",
    "primary_report_metric": "Mean of five fold macro-NRMSE values: per-target outer-test RMSE divided by that OUTER TRAINING target population SD (ddof=0); equal target and fold weights",
    "secondary_metrics": ["pooled OOF RMSE", "pooled OOF MAE", "macro R2", "macro Spearman", "legacy pooled macro-NRMSE using full-Y SD for reporting only", "paired same-fold differences against legacy OOF and Mean"],
    "preprocessing": "Every imputer, missing indicator, X scaler, Y scaler, feature engineering and tuning fit within relevant training/proper training only; median+missing indicators; no full-sample correlation matrices or official GBM/SHAP used",
    "candidates": [
      {"id": "Mean", "type": "training_mean"},
      {"id": "JointET", "type": "native_50_output_forest", "leaf_grid": [3, 8]},
      {"id": "GroupedET", "type": "independent_A15_F15_other20_forests_with_one_shared_leaf_setting", "leaf_grid": [3, 8]},
      {"id": "IndividualET", "type": "50_independent_forests", "leaf_grid": [3]},
      {"id": "ChemET", "type": "JointET_plus_three_predefined_log_differences", "leaf_grid": [3, 8]},
      {"id": "NoAggregateET", "type": "JointET_without_four_sum_features", "leaf_grid": [3, 8]}
    ],
    "forest": {"n_estimators": 120, "max_features": 0.7, "random_state": 20261023, "n_jobs": 1},
    "tie_tolerance": 1e-12,
    "tie_order": ["Mean", "JointET", "NoAggregateET", "ChemET", "GroupedET", "IndividualET"],
    "leaf_tie_preference": 8,
    "drop_aggregates": ["esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"],
    "chemistry_pairs": [["ethyl_hexanoate", "ethyl_octanoate"], ["ethyl_acetate", "isopentyl_acetate"], ["isoamyl_alcohol", "isobutanol"]],
    "chemistry_gate": "All three pairs passed calibrated log10 and same mg/L metadata checks before freeze. Differences equal log10 concentration ratios on positive calibrated pairs; zeros use positive substitutions. No extra interaction features. If a gate is later invalidated, stop/amend, not replace with a favorable pair.",
    "report_groups": {
      "Aroma": "all 15 A_ targets",
      "Flavour": "all 15 F_ targets",
      "taste_mouthfeel": ["acidity", "bitternes", "sweetness", "alcohol", "aftertaste", "body", "co2", "overall"],
      "style_spice": ["X4vg", "orange", "coriander", "clove"],
      "potential_defect": ["diacetyl", "dms", "metallic", "stale_hops", "t2n", "lactic", "acetic", "barnyard"]
    },
    "intervals": {
      "alpha": 0.1, "proper_n": 160, "calibration_n": 40,
      "split_rule": "Shuffle outer training indices with RandomState(20261023+1000+fold); first 160 proper, last 40 calibration",
      "selection": "Repeat frozen inner selection on proper only; calibration labels cannot tune or refit point predictor",
      "quantile": "For each target absolute calibration residual, k=ceil((n_cal+1)*0.9), kth order statistic; if k>n_cal output infinity, not clipped rank",
      "evaluation": "Outer-test marginal coverage and width per target and report group; not joint 50-dimensional coverage, no automatic missingness/OOD guarantee",
      "deployment": "Independent full-250 point model and five persisted proper160/cal40 calibrators. Interval API defaults to calibrator 1 and uses that calibrator's own point center; never attach its q to the full-data point predictor. Save all role memberships, calibration predictions/residuals/q."
    },
    "missingness": {
      "rates": [0.05, 0.10, 0.20], "seeds": [20261024, 20261025, 20261026],
      "mechanisms": ["MCAR", "MAR"],
      "seed_rule": "base_seed + 100*outer_fold + 10000*(mechanism_index_0_based*3 + rate_index_0_based)",
      "application": "Additional masking of originally observed OUTER TEST cells only, no retraining or model reselection; original NAs stay NA; report actual masked counts",
      "MAR": "Always-observed ethanol..v.v. anchor protected from masking; threshold=outer-training median, high:low masking probability 3:1; probabilities calibrated to requested rate using outer-training high fraction, not test Y"
    },
    "ood": "Training median and IQR/1.349 with documented zero-scale fallback; flag any abs robust-z>5 OR distance to training nearest neighbor exceeds 95th percentile of training leave-one-out NN distances in training standardized space. Report full OOF and flag-stratified error; never delete flagged beers.",
    "style_extrapolation": "Additional fixed GroupKFold(5), grouping by fine style; JointET leaf3 without outer-result tuning. All preprocessing fold-local; diagnostic only, no manufacturer/batch claim."
  },
  "q2": {
    "candidate_set": "Same 217 individual compounds as legacy feature_mapping.csv; explicit exclusion of five calculated attributes, eight physicochemical/pool indicators and one internal standard; wide candidate result only sensitivity",
    "primary_methods": ["absolute style-adjusted rank correlation", "style-adjusted rank ridge alpha=25"],
    "consensus": "Mean rank of the two methods across ALL 217 candidates; lowest three, deterministic original-column tie break; both signed effects retained",
    "confounding": "Rank/median preprocessing and within-style residualization rebuilt per resample; adjustment is conditional association, never a causal effect",
    "bootstrap": {"primary_B": 200, "primary": "style-stratified pairs preserving each observed style count", "sensitivity_B": 200, "sensitivity": "ordinary pairs", "seed": 20261023, "refit": "imputation, ranks, residualization, ridge, full-candidate ranking and correlation groups on every resample; save all selections"},
    "collinear_groups": {"method": "complete-link clustering using distance 1-abs(Spearman rho)", "primary_abs_rho": 0.70, "sensitivity_abs_rho": [0.60, 0.80], "interpretation": "Any-member selection frequency describes replacement-set stability, biased by group size, not a group causal effect or confidence interval", "matching": "Rebuild groups each bootstrap and record overlap/Jaccard matching to fixed reference groups, including uncertainty"},
    "nonlinear_crosscheck": {"cv": "same legacy five outer folds", "n_estimators": 64, "min_samples_leaf": 3, "max_features": 0.7, "permutation_repeats": 1, "permutation": "Within held-out style; each individual and all members of each reference group permuted together; preserve negative impacts", "interpretation": "OOF predictive dependence on same samples, not new independent empirical validation"},
    "required_outputs": ["150 primary Top3 rows for all 50 targets", "all 217x50 candidate evidence", "complete bootstrap selection logs and frequencies", "group membership and group matching uncertainty", "method agreement", "marginal-to-adjusted sign reversals", "chemical-prior counterexamples with source URLs", "wide candidate sensitivity", "negative permutation impacts"]
  },
  "q3": {
    "splits": "Reuse exact legacy output/q3/split_membership.csv: nine A_generator/B_recognizer/C_real_holdout splits; every beer in C three times; same 250 beers, not nine independent datasets",
    "configs": ["main", "no_mean_shrink", "strong_shrink", "diagonal", "low_temperature", "full_temperature", "style_bootstrap", "shared_residual_bootstrap", "factor_gaussian_rank8", "gaussian_copula"],
    "legacy_configs": "Exact six legacy kappa/covariance/temperature settings, retained as controls",
    "new_configs": {
      "style_bootstrap": "Within-style empirical bootstrap; explicit memorization positive control, not improvement",
      "shared_residual_bootstrap": "Shrunk class mean kappa2 plus pooled empirical within-style residual bootstrap",
      "factor_gaussian_rank8": "Shrunk class mean kappa2, rank8 residual PCA plus diagonal remaining variance; rank capped by A available rank; temperature0.65",
      "gaussian_copula": "A-only pooled empirical ranks to normal scores, shrunk class mean kappa2 and shared covariance, temperature0.65; A-only empirical marginal inverse"
    },
    "fitting": "All generator imputation, transform scales, quantiles, PCA, covariance and bounds on A only. Independent evaluator transform and Logistic(C=.03,balanced,max_iter=2000) on B only. C cannot choose any config/alpha/rho/threshold.",
    "eval_profiles_per_style": 40,
    "primary_styles": ["Tripel", "Kriek", "Lambic"],
    "primary_metric": "Three-style macro mean matched-sample biased empirical energy distance, in B-standardized Euclidean/sqrt(231) space; take n_A_style generated samples without replacement in 20 fixed Monte Carlo draws and compare to same C_style, alongside A_style vs C_style equal-size baseline",
    "secondary_metrics": ["all-40 energy distance", "all22 style macro metrics", "independent B style recognition vs real C", "diversity ratio with NA for C n<2", "within-style residual correlation MAE", "matched-n coverage vs training", "G-to-A and C-to-A nearest distances", "numeric exact-copy rate at tolerance1e-8", "near-copy rate", "clipping and finite/support checks"],
    "near_copy_definition": "Distance in B-standardized Euclidean/sqrt(231); threshold=0.1*median_C nearest_distance(C,all_A), used for reporting only. Degenerate zero/invalid threshold -> NA. Exact-copy absence and near-copy diagnostic are not privacy/no-memory guarantees.",
    "summary_uncertainty": "Mean and sample SD over repeated shared-beer splits and paired differences only, not independent-split confidence intervals; Monte Carlo draws are not new samples",
    "final_profiles_per_config_per_target_style": 200,
    "aggregate_features": ["kcalperc", "esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"],
    "aggregate_policy": "Stage-one formula gate false for all five; no invented hard equality or fitted coefficients called physics. Add A-only Ridge alpha10 empirical aggregate prediction residual diagnostics, using A-inner3fold descriptive90% residual band. No global-data fitted composition projection.",
    "migration": {
      "source": "Pils/Lager", "target": "Tripel",
      "alpha": [0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.00, 1.25],
      "rho": [0, 0.5, 1],
      "candidate_count_per_source": 64,
      "unprojected": "u=(1-alpha)*z+alpha*(mu_T+rho*(z-mu_S)); alpha0 is one exact native source including its original NAs",
      "constraints": "Legacy nine chemically protected coordinates; original-unit nonincrease per source. Monotone transforms, Gaussian conditional projection then documented support repair. Save pre/post repair, unknown baseline/threshold and support conflict. Not a global constrained-QP optimality claim.",
      "objectives_minimize": ["dT=norm(v-mu_T)/sqrt(p)", "dChange=norm(v-z)/sqrt(p)", "dID=norm(P*((v-mu_T)-(z-mu_S)))/sqrt(p), P=I-eeT, e=(mu_T-mu_S)/norm(mu_T-mu_S); if zero direction P=I"],
      "pareto": "Per source, feasible candidates only, componentwise nondominance tolerance1e-10; keep duplicate status/tie identifiers and all rejected candidates with reasons",
      "representative": "From nonincreasing, finite candidates with dChange<=.5 and dID<=.5, minimize dT; ties by dChange,dID,alpha,rho; must strictly improve dT over source or fall back to exact original source including NAs. Budget0.5 is a statistical change budget, not a physical/safety bound.",
      "budget_sensitivity": [0.25, 0.5, 1.0],
      "external_scoring": "B classification/probability/distance after selection only; never feed B/C scores into selection/Pareto. C source chemistry can be transformed, but C outcomes cannot choose configuration.",
      "missing_defect_policy": "Two source Diacetyl NAs remain unknown in audit; positive-transfer concentration zero is only a nonnegative-bound assumption, never observed nonincrease. No change preserves source NAs exactly.",
      "threshold_policy": "Report mean and median sensory reference thresholds separately; unknown trans-2-nonenal threshold and stale-hops chemical map stay null; thresholds are not food safety limits.",
      "sensory_proxy": "v1 Q1 deployment model may supply diagnostic processed-response profiles only; not used for main selection and not a real sensory guarantee. No new proxy-filter selection branch in this round."
    },
    "storage": "Preserve all candidate/objective/rejection/defect logs; final6000 profiles compressed csv.gz/npz; evaluation generated samples can be replayed by seed+config+hash with sufficient retained verification samples. Target new artifacts<50MB."
  },
  "reproducibility": {
    "baseline": "Hash all198 legacy tracked code/output/paper files plus original eight official attachments; exclude v2 and preserve existing user modifications/untracked legacy files",
    "manifests": "Each line saves protocol SHA256, actual source SHA256, full splits/roles/order, seeds, input hashes, package versions and command",
    "replay": "Lead reruns all v2 entrypoints, compares scientific CSV/NPZ tables semantically with rtol1e-9/atol1e-11 and verifies preserved files before/after; file format compression timestamps not scientific changes",
    "audit": "Independent author read/code review plus executable recomputation; never reduce checks to force pass"
  },
  "not_completed_by_computation": ["Organizer confirmation of scorecards/absolute scale/sample mapping", "Raw per-taster scoring and normalization parameters", "New external producer/batch samples", "Blinded sensory, controlled additions and brewing feasibility experiments", "Verified hard composition formulas and analytical LOD/LOQ for unresolved fields"],
  "change_control": "Do not silently edit this frozen JSON. A genuine implementation error may be fixed without changing scientific specifications and logged; a research-choice change requires a new numbered protocol and preserved amendment/old outputs."
}
```

]
