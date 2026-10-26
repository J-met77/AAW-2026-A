# 合并版论文构建与提交验收口径

本文件为内部核验说明，不是额外上传材料；不改研究结果、不承诺已提交。

## 官方要求与版式

- 首页：队伍编号/赛道 A 表、题目、摘要、关键词；第二物理页开始目录，目录可续页，不显示页码。
- 目录之后正文页脚中央从阿拉伯数字 1 连续编号，无页眉；中文写作，不出现姓名、学校等身份信息。
- 正文不超过 30 页，附录不限。工程验收保守地将参考文献与文后声明计入正文；文献/声明之后 `clearpage` 独立起附录，摘要、目录不计。
- 六章：问题重述、问题分析、模型假设与符号说明、模型建立与求解（三问分小节）、模型检验、模型评价与推广。
- 队友 B 风格：A4、12pt、四边 2.5cm、1.5 倍正文行距、黑体题目。字体字号/边距并非官方附加强制指标。
- 引用以 [编号] 标示、按首次引用排序；书籍注页码，网页有访问年月日。

## 源码附录与程序

附录 A 列软件、依赖和真实复现命令，附录 B 从当前文件全量直引。

构建器自动收录 `code/` 下全部 Python 源程序、requirements 依赖文件及 protocol.json。基线科研代码仅由最终实际使用闭包白名单添加；不机械沿用旧 34/49 件清单，不追加旧渲染器/旧打包器/历史说明。

源码清单 JSON 支持两种形式：

```json
{"sources": ["baseline/hzf/赛道A-啤酒/code/q1_train.py", {"path": "baseline/hzf/赛道A-啤酒/code/research_v2/protocol.json"}]}
```

也可直接使用路径数组。路径必须在合并版根目录内并为实际 UTF-8 文件；不允许越界。

```bash
python code/build_paper.py --source-list internal/source_list.json --prepare-only
HTTPS_PROXY=http://127.0.0.1:7897 python code/build_paper.py --source-list internal/source_list.json
python code/build_paper.py --source-list internal/source_list.json --body-only
python code/build_paper.py --verify-only
```

`--prepare-only` 不编译；`--body-only` 只是阅读版，不作为完整提交论文。默认完整附录，便携 Tectonic 可由 `--compiler` 或 `TECTONIC` 指定，不需要全局安装。系统须具 Python、pypdf；当前机器使用 Songti SC / Heiti SC / Menlo 字体。跨平台编译时需在 main.tex 中将其替换为等价中文宋体/黑体及等宽字体（例如 Fandol/Noto CJK 与 DejaVu Sans Mono），并重新核查缺字与分页，不保证仅复制 macOS 字体名称即可直接跨平台编译。首次编译会下载 Tectonic TeX 包缓存，网络代理只逐条传递。

构建器不生成研究正文，只组装 lead 写入的 `paper/sections/` 十个文件及可选 `paper/results.tex` 宏。源码变动时必须重建；`paper/source_manifest.json` 记录源文件 SHA256/字节数，编译前后均检查，源码不转写、不删节。

## 输出及验收

- `paper/build/full/main.pdf`：完整论文；`paper/build/body/main.pdf`：无附录阅读版。
- 同目录 `verification.json`：正文起始物理页、附录起始物理页、正文含文献页数、前言/页脚坐标、A4、缺字/未解析引用、Overfull、正文个人主目录路径、作者元数据及源码哈希核验；独立构建目录保存当次源码及论文输入快照，防止阅读版覆盖完整版本证据。
- `compiler.stdout.log`：完整编译记录；Overfull 警告另列待视觉复核。PDF 元数据页标签不能替代可见页码核验。
- 版式、匿名、图表可读性、签名、平台提交仍须人工确认。构建器永远不自动将输出标成 `submission_ready=true`。

## 仅最终人工补全

真实报名队号是 MCB 开头，以平台登记为准；默认 `MCB待填` 不阻断研究/编译，但不能作为可提交命名。承诺书单独填写赛道 A、报名队号、队长学校完整名称、每位队员手写或电子签名、日期。论文匿名不混入这些个人信息。

最终交付仅论文 PDF、单独签名承诺书 PDF/图片、当前完整可复现源码及三问结果的 zip/rar 支撑包（原始八附件不入包）。题目未要求独立计算结果文档，不凭空新增上传项。内部清单、旧稿、评委报告、辩论轨迹、缓存等不上传。官方另要求的工具使用详情 PDF 由 lead 归口，不由本构建器编造。

队长在电脑端赛氪选择赛道 A，点击提交/更新电子档，状态显示已提交才算最终提交。本构建器不打包、不上传。

## 版本证据

第四届红队 B v5 正式 PDF 实际 196 页，README 的 195 页已失准；文献延伸至印刷页 27 且与附录 A 同页，不能照抄“正文含文献 26 页”。蓝队 v3 为 183 页，正文含文献 23 页。克隆中的 B 旧 TeX 源不等于 v5 正式 PDF；本构建器仅重建视觉结构，不继承旧论文数字或旧源码计数。
