# v2 研究复现入口

本目录是独立研究分支，不覆盖原有 Q1/Q2/Q3 或队友论文。它实现的是同批 250 款啤酒的探索性再分析，不是新外部样本验证。

## 环境和输入

- 原生 Python 3.9；[v2依赖锁定表](<赛道A-啤酒/code/research_v2/requirements.txt>)包含原模型依赖以及实测使用的threadpoolctl/lxml/pypdf版本。新环境先执行 `python3 -m pip install -r 赛道A-啤酒/code/research_v2/requirements.txt`；本轮没有升级或变更运行中的包。DOCX另用DSH捆绑环境，不与数值环境混装。
- 官方八附件放在原赛题位置，不入 git，不上传到外部服务。
- 作者公开工作簿、出版社 Source Data 及文章证据是溯源材料，不是新增训练样本。两个 `evidence/**/public/` 原始缓存只留本机、不提交 git，避免复制同源原始数据与公开验证者元数据；下载指纹和派生证据保留入库。
- 新克隆或缓存缺失时，先取得官方附件，再依次执行以下只读公开下载；公开 URL 需仍可达。随后可全程离线重算。PDF 逐页文本由 extra audit 自动重建。
- 运行命令以下均从比赛仓库根目录执行，脚本本身支持任意 cwd。

```bash
/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_fetch.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_extra_fetch.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_extra_audit.py
```

## 入口

```bash
# 快速检查冻结协议、4个数据门禁及198个v1文件+8个官方附件的SHA256
/usr/bin/python3 赛道A-啤酒/code/research_v2/run_all.py --check-integrity

# 8项复现门禁回归测试，不训练模型
/usr/bin/python3 -m unittest discover -s 赛道A-啤酒/code/research_v2 -p test_integration.py -v

# 完整离线重算：证据→Q1→Q2→Q3→独立审计；保存数值复跑比对
/usr/bin/python3 赛道A-啤酒/code/research_v2/run_all.py

# 已有完整产出时，仅重算独立审计，不训练模型
/usr/bin/python3 赛道A-啤酒/code/research_v2/run_all.py --verify-only
```

第一次没有 v2 模型表时，重现比较明确标为 `not_tested_first_run`；先前已有表时，比较全部 Q1/Q2/Q3 CSV、压缩 CSV、NPZ 的结构和数值，容差 rtol=1e-9、atol=1e-11。模型二进制的功能性重放由独立审计负责。压缩文件时间戳不要求逐字节一致。源码及辅助模块在整链运行中也必须保持不变。

不要使用旧一键入口代替本目录入口：旧入口会更新 v1 产物。不要在整链重算过程中同时修改源码或运行同一作用域的实验；团队各研究线完成并停止写入后再整链复跑。

## 单模块与公开证据补取

```bash
/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_audit.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/q1_research.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/q2_research.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/q3_research.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/audit_verify.py

# 仅在作者公共证据文件缺失时联网GET；不发送任何私有附件
/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_fetch.py
```

科学规格在[协议](<赛道A-啤酒/code/research_v2/protocol.json>)与[中文说明](<docs/研究升级v2-评价协议.md>)中冻结；[基线清单](<赛道A-啤酒/output/research_v2/baseline_manifest.json>)绑定其 SHA256 和旧文件集合。每个模块另存输入/代码/协议指纹、分割角色、seed、环境及实测结果。

## 阅读顺序与结论边界

1. [数据依据](<赛道A-啤酒/output/research_v2/evidence/report.md>)：原始0–6不可恢复、公开表与附件同源、样本键/单位/未知公式。
2. 各研究线 report：完整对照、负结果及适用范围，不能只看最好的一行。
3. 独立审计与整链重现记录：通过的是软件/数据事实和既定计算检查，不是因果、真实品评、可酿造性或食品安全保证。
4. 顶层研究报告与论文增补稿：供队内解释和整合；原有论文不被覆盖。

Q1 全250点模型与 proper/calibration 校准器是不同对象，预测区间必须以校准器自身的点模型为中心。Q2 的共线组入选频率不是因果概率。Q3 alpha=0 原谱回退保留原始NA，缺源值不计入观测约束通过分母；Stale hops 无一对一化学保证。现实待办（主办方答复、逐品评员原分、新批次样本、盲品/加标/酿造实验）单列，不写成已完成。

## 排版

```bash
# 使用DSH捆绑Python（内含python-docx/lxml），保持数值实验解释器不变
"$BUNDLED_PYTHON" 赛道A-啤酒/code/research_v2/build_report.py
```

排版只读取顶层 Markdown 和已生成图，输出独立 DOCX/PDF、Typst 源及页数检查。默认使用本机已备 Pandoc/Typst 路径，可用命令行参数覆盖；不会重新训练、变更科学结果或写入 paper 目录。文稿不是已签署或已提交的赛事文件。
