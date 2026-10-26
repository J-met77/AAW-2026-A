#set page(paper: "a4", margin: (x: 23mm, y: 21mm), numbering: "1", number-align: center)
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

= AI工具使用详情说明：研究升级与主稿v2
<ai工具使用详情说明研究升级与主稿v2>
== 一、工具、范围与版本
<一工具范围与版本>
- 软件为DeepSeek Harness，安装包Info.plist实测版本0.2.1-rc.2，软件署名Copyright © 2026 DeepSeek Harness。
- 本轮会话及研究升级团队的模型路由为gpt-6.1-sol；历史初稿还使用过deepseek-flash。记录的是会话路由，不另作底层模型供应商认证。
- 使用日期：2026年10月23日至24日。覆盖研究升级、证据与数值核验、主稿整合、图表与Word/PDF呈现；不是赛事提交回执。
- 历史初稿及其#link("AI工具使用详情说明.md")[原使用说明]保留。本说明补记研究升级与新主稿，不回写或改造既往记录。
- 所有赛题原始数据保留在本机；未上传到公共检索服务。远程仓库保持私有，下载公开来源仅用于来源和方法核对。

== 二、研究升级中的具体参与
<二研究升级中的具体参与>
#figure(
  align(center)[#table(
    columns: (33.33%, 33.33%, 33.33%),
    align: (auto,auto,auto,),
    table.header([环节], [AI参与与实际采纳], [证据与结论边界],),
    table.hline(),
    [数据溯源], [读取原研究、作者与出版社公开材料；编写逐值对应、字段/单位、评分卡及标尺门禁], [同批公开表是溯源，不是外部新样本；确认逐品评员处理后聚合，原始0---6仍不可识别],
    [冻结与分工], [Lead统筹，evidence、prediction、interpretation、generation、audit与writer六成员分别负责来源、三问、独立核验与写作], [数据门禁后冻结算法、候选、划分、seed与指标；已看过旧版，同批分析仍为探索研究],
    [Q1], [六候选任务结构/化学特征对照、嵌套内选、proper/cal区间、缺失/OOD及风格外推], [主折均NRMSE约改善0.78%；保留单折恶化、弱属性、覆盖不足和OOD近饱和],
    [Q2], [风格调整、分层与普通各200重采样、全候选Top3、共线替代组与折外置换], [主Top3平均频率0.329867；保留方向反转、负置换及先验落选，不改写为因果因素],
    [Q3], [十配置样本数匹配生成对照、三分互斥评价、64候选/源与Pareto预算选择], [全部匹配距离未胜真实谱；更近目标中心不等于更好识别或保留个体；97已观测缺陷配对不增，2项源值未知],
    [数值排障], [保留matmul告警与三个非收敛候选；使用不同表达/后端交叉核对，并修复NPZ重复解压诊断开销], [受检数值一致不等于已查明底层告警原因；零个非收敛候选被选中，不声称全局最优],
    [独立审计与整链], [audit独立实现关键计算和重放；Lead运行全链重训及只读核验], [已有1112项独立检查零失败；104份科学产物同次复跑语义且字节一致，均非外部实样本验证],
  )]
  , kind: table
  )

来源：#link("../../docs/研究升级v2-评价协议.md")[研究协议]、#link("../output/research_v2/audit/report.md")[独立审计]、#link("../output/research_v2/reproduction_checks.json")[整链重现收据]及#link("../../LEDGER.md")[研究台账]。

== 三、本次主稿更新的关键交互与采纳
<三本次主稿更新的关键交互与采纳>
+ 用户在研究升级交付后提出“更新一下主稿吧”。Lead据此授权将已核验结果整合为能独立阅读的完整论文，保留旧版，不只把增补稿附到旧结论之后。
+ writer负责新主稿与证据映射，audit只读独立核对；Lead负责路线图、呈现程序、Word/PDF、保护性指纹与交付记录。采用互不重叠的写入范围，避免并行覆盖。
+ audit提出逐品评员聚合、两种NRMSE口径、旧共表达图与新182组定义、Q3仍用旧Q1部署预测器、九轮等权/33出现合并权重、未知缺陷证书等防混用条件；writer按真实输出整合，不为叙述完整而捏造原分、化学公式或实验。
+ Lead新增路线图，仅表达数据角色及方法链；新排版入口从同一Markdown快照生成Word/PDF，附完整实际程序及冻结配置，检查本地引用、原生数学公式、匿名元数据、正文页数、目录和起始页码。
+ 本次主稿整合不再拟合研究模型，不更新任何已有科学结果。1112项审计和104份复跑一致性来自已有研究收据；本次检查针对内容整合、文件保护和交付呈现，两个范围不混称。

== 四、修改与核验的性质
<四修改与核验的性质>
采用的AI建议包括：更新三问真实对照、删去旧版不成立的排序假设、纠正旧新权重/模型混用、区分化学不增与感官代理变化、用简洁主图和完整证据表组织正文。报告保留负结果、未知值和现实待验证项。

独立成员审阅及Lead复核属于代理互审、计算和文档检查，不被写作参赛队员人工签审、真实盲品或酿造实验。没有代签承诺书、访问赛事账户或执行正式提交。

== 五、复核入口
<五复核入口>
- #link("主稿_v2.md")[主稿源文]及#link("主稿_v2证据映射.md")[主稿证据映射]。
- #link("主稿_v2审阅.md")[主稿独立代理审阅]与#link("主稿_v2排版检查.json")[实际排版检查]。
- #link("../code/render_main_v2.py")[主稿呈现程序]、#link("../code/plot_main_v2.py")[路线图程序]；呈现不改变模型或实验数值。
- #link("../code/research_v2/README.md")[研究重现说明]、#link("../output/research_v2/verification_checks.json")[最终计算复核收据]。

上述文件均保留在本队私有工作区。主稿是研究论文的更新版本，不将模型预测误标为人工原始评分，不将统计候选误标为已验证配方。
