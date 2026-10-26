# 2026 MathorCup 大数据竞赛 A 题 附件说明（v3 重写版）

> 论文版本：v3（Z/L/P 流水线对蓝队主稿 v2 的重写版）。全册 183 页＝摘要 1 页＋目录 2 页（均无页码）＋正文含文献 23 页（自 1 起编，≤30 页达标）＋附录 A 附表与附录 B 全量源代码 49 件 157 页。
> 重写纪律：数字/模型方法/结论零改动——正文 734 处内容数字逐一对账可溯（L13 审校 100% PASS），P15 审计 36/36 抽检通过。
> 本附件 zip 与论文 PDF 配套；参赛承诺书（手写或电子签名）需另行单独上传，勿忘。

## 目录结构

```
code/            全部源码（Python 3.12；入口 run_all.py 串行三问+验证）
  run_all.py          一键复现入口（q1→q2→q3+模块验证+独立 22 项接口/数值检查）
  q1_train.py 等      问题 1：50 目标多任务回归（六候选+嵌套 5外×3内折选择）+折内校准区间
  q2_network.py       问题 2：化合物映射+共表达图+风格调整双证据+bootstrap 稳定性
  q3_model.py         问题 3：风格条件生成（copula/高斯后端）+质量门+迁移约束+指纹
  research_v2/        冻结实验与审计线（论文数字以 research_v2 报告为准，D-1 口径）
  requirements-model.txt  依赖清单
results/         三问交付物（原 output/ 布局，205 件）
  q1/ q2/ q3/    各问结果表/图/报告（report.md 为该问结论底稿）
  figures/ tables/ audit/  全文图源、表格与独立审计（1112 项检查记录）
  manuscript_v2/ 研究路线图、共表达结构图（论文图源）
  research_v2/   冻结报告与复现核查（final_verification.log 等）
  summary.md     每步实验小结
logs/
  reproduce.log  全链复现日志（含 8 个关键 CSV rtol=1e-10 一致性检查记录）
paper_v2_source/ 主稿 v2 的 Markdown 源与 AI 工具使用详情说明（重写底本，留档对照）
论文v3_全流程/   v3 重写论文源：paper.tex、chapters/（摘要+六章）、figures/、
                 figures_data/（图数据契约）、refs/symbols/GLOSSARY 与 L13/Z1/L15 报告
题目/初赛赛题/赛道A/附件/放置官方附件.txt
                 官方原始数据不入包说明（复现时先放置 1.csv…8.xlsx）
支撑材料清单_v3.json  逐文件 SHA256 清单（261 件 v2 材料对账一致+新增件）
README.md        本文件
```

## 一键复现

```bash
# 先把官方 1.csv、2.csv、3.xlsx、4.csv、5.csv、6.csv、7.csv、8.xlsx 放入
# 题目/初赛赛题/赛道A/附件/（或按 code 内脚本的数据路径约定放置）
cd code && python run_all.py
```

随机种子全局固定（20261023，28 处）；关键 CSV 冻结一致（rtol=1e-10/atol=1e-12）；官方附件哈希前后不变。

## 关键口径

- 数据 250×234（22 种风格、231 数值特征、50 维感官）；原始 0–6 量表不可识别（题给 3.xlsx 为空白协议模板），问题一为构造性估计而非标签拟合，交付以标准化口径+ECDF 七档相对等级表述
- 论文数字基线：output\q1/q2/q3\report.md 与 output\research_v2\（D-1 双轨口径以 research_v2 为准）
- AI 工具使用：按竞赛规则披露，详见 paper_v2_source/AI工具使用详情说明_主稿v2（v3 论文 §6.3 有对应披露句）
- 匿名合规：全册无队号实值/姓名/学校；首页队伍编号 XXXXXXX 为占位，取得真实队号后替换重编译
