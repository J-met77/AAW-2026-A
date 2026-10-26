# 啤酒风味联合稿：计算与交付

本目录整合队友仓库 d4d76f6 中的 B v5 与 hzf v3，原稿均保留。本文采用统一证据主线，不拼接不同协议成绩；当前同批250款啤酒已被探索，不是新外部验证。

## 当前结果

- Q1：复用冻结嵌套选择器的连续OOF/校准记录；新增训练角色内单调锚层，14维化学锚、36维经验分位回退。0–6为显式假设构造等级，不是原始评分恢复；原始分仍NA。Beer1–12工作簿是模型展示覆盖层，不伪装原协议勾选记录。
- Q2：固定217单分子，完整50维150项Top3、频率、替代组、来源与反例保留；124未核实、17家族支持、9精确描述来源，均不构成直接因果证据。
- Q3：旧十配置加新逐风格copula及两阴性，共13配置、9轮ABC隔离。新copula未改善主分布距离；阴性同样过门，门控不是真实性认证。全量生成及画像按配置独立编号。
- 迁移：保留原固定预算/Pareto证据；新增五感官预测代理筛查，5非零迁移、6精确回退。97个源化学观测端点不增、2个双乙酰原值未知；代理通过是内部选择结果，不是盲品成功。

## 一键复跑（无网络）

在Python 3.9环境安装 `code/requirements.txt` 中的依赖。其他环境可以试运行，但不能未经测试声称逐值等价。将本队已有的官方八附件原样放在 `inputs/`：1.csv、2.csv、3.xlsx、4.csv、5.csv、6.csv、7.csv、8.xlsx。源码包不重复装原始附件。

```sh
python -m pip install -r code/requirements.txt
python -B code/run_all.py
# 仅重核保存结果、单元测试和保存谱ED，不重训：
python -B code/run_all.py --verify-only
```

默认入口重算本轮新增锚定、冻结证据导出、三个新配置ABC比较、冻结部署规格的重新拟合、全量画像和附加代理筛查，并逐值核对部署拟合结果。**原有六候选嵌套CV和200+200 bootstrap的历史产物是带哈希的冻结输入，不由此入口声称重新训练。** 源码与协议随包保留，供核对原计算方法；历史1112项审计/104复现收据不自动验证新程序。`results/integration/replay.json`只记录实际执行过的步骤。

随机种子、角色、单位/标尺边界及本轮算法合同见 `code/protocol.json`。所有输入在运行前后核对字节，不依赖作者私有绝对路径、未装的图社区包或外部模型文件。

## 论文与交付构建

论文按队友的六章模板组织：A4、四边2.5cm、摘要和目录无页码、正文起1、正文含文献/声明保守计不超过30页；附录按实际源清单完整直引。当前构建使用Tectonic 0.17.0、Mac系统Songti SC/Heiti SC/Menlo。其他系统需等价可用字体替换并重新验页，不将字号边距偏好冒称官方硬指标。

```sh
# 将TECTONIC指向已安装的编译器，或显式--compiler /path/to/tectonic。
TECTONIC=tectonic python code/build_paper.py --source-list internal/source_list.json
# 只有阅读用途，不是正式全部源码稿：
TECTONIC=tectonic python code/build_paper.py --source-list internal/source_list.json --body-only
python code/build_paper.py --verify-only
python code/make_ai_record.py --compiler tectonic
```

开发目录另有 `code/build_submission.py`：白名单导出到全新目录→放本地原附件进行完整本轮重算→全部测试及保存谱核对→重建PDF/全文源码附录→排除原附件、缓存、内部评审与旧稿→生成ZIP及清单。不会上传、联络组委会或代签。

`baseline/hzf/SOURCE_MANIFEST.json`绑定既有科学证据；裁剪后的交付包清单另记录开发母清单SHA256。`支撑材料清单.json`给出包内逐文件哈希及对应正式PDF哈希。哈希一致不等于重新训练成功；干净目录实跑记录另列。

## 提交前仍须人工资料

当前真实报名MCB队号未提供，审阅文件名不得直接作为已核对的上传名。取得真实编号后统一首页、PDF、附件和承诺书命名；不要套用A2600001等官方示例。承诺书须填写真实队伍/学校资料并由全员手写或电子签名，另行上传；不能用空模板或键入姓名冒签。上传包只含正文实际对应代码、结果、必要元数据和官方要求的AI工具使用详情PDF；内部评审、辩论记录、旧论文均不装入。

本目录及资料应仅在本队私有仓库中流转。当前产物是可复核研究交付，不是已签署或已上传赛事系统的状态。
