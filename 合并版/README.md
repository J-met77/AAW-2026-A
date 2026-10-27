# 啤酒风味联合稿：计算与交付

本目录整合队友仓库 d4d76f6 中的 B v5 与 hzf v3，原稿均保留。本文采用统一证据主线，不拼接不同协议成绩；当前同批250款啤酒已被探索，不是新外部验证。

## 当前唯一主线：联合全链 v3（2026-10-27）

按[完整路线](internal/联合版优化路线_v2.md)推进的现有数据研究、独立核验、干净重训及最终论文/附件均已完成，详见[全计划验收](internal/全计划验收.md)。当前论文源码在 [paper_v3](paper_v3/main.tex)，旧 [paper](paper/main.tex) 与旧交付只作冻结历史。最终文件见 [交付_v3说明](交付_v3/交付说明.md)：正式全源码稿238页（正文18页）、正文阅读副本21页、附件204文件/84.4MB及逐件哈希；队号/签名/上传仍待真实资料，不把代码完成当作外部实验完成。

- Q1：八候选、训练内稳健变换、proper自身中心区间、OOD及两等级构造；选择器只改善0.370%，未过升级门槛，接受244/250。
- Q2：249999固定置换及10850对BH，250项达到阈值，150Top3中24项通过探索性筛查；来源旁表4精确描述/3家族/143未知，不作因果证明。
- Q3：四角色/九拆分、正阴记忆对照、三种生成和多维比较；机械复制拦截不等于真实性，大量近复制仍通过。
- 迁移：Pils/Lager→Tripel，主要6例及描述性11源全部精确回退，不把回退记成功。
- [外部验证准备包](internal/external_validation/README.md)已备齐协议/空模板；真实外部数据与盲品尚未采集，不虚构原始0–6或实验结论。

```sh
# 官方八附件须原样置于inputs/；输出必须全新，不覆盖随包结果。
python -B code/run_unified.py --output-root results/unified_v3_runs/new_run
# 对主运行重核全部字节和独立数值，不重训：
python -B code/run_unified.py --verify-only
# 真正干净目录完整重训、附录PDF、评分卡、AI详情、白名单ZIP：
python -B code/finalize_joint.py --delivery-dir 交付_v3_runs/new_release
```

[冻结协议](code/unified_protocol.json)、[主运行回执](results/unified_v3/run_manifest.json)、[独立检查](results/unified_v3/independent_checks.json)、[KS统计量独核](internal/ks_statistic_audit.json)均保留。首次解析精度失败记录归档，不改模型/阈值/预算掩盖失败。567条KS p算法回退警告未抹除，787个有定义KS统计批次已用独立经验CDF重算；未使用该p值推断。

## 历史里程碑：原始数据统一重训 v2（冻结，不再单独推进）

后续仅推进本联合版本；旧双稿和已交付联合稿保留为冻结基线，不再并行优化。完整路线及本轮边界见 [联合版优化路线 v2](internal/联合版优化路线_v2.md)。

新的 [冻结评价协议](code/retrain_protocol.json) 与 [训练入口](code/run_retrain.py) **不复用历史 OOF、排名或 bootstrap 结果作为训练输入**。直接使用官方附件1/4的观测，静态分子身份白名单不含排名或拟合参数。Q1从头做训练内宏NRMSE选型与独立proper/cal区间；Q2从头做折内排序/分组、200+200 bootstrap和199次风格内联合Y置换，再跨10850对统一BH。已有250款均被探索，仍是内部再分析而非新验证。

```sh
# 须使用全新输出目录；不会覆盖旧结果、论文或交付文件。
python -B code/run_retrain.py
# 校验全部结果字节，并独立重算OOF指标、cal分位数、所有null相关统计：
python -B code/run_retrain.py --verify-only
# 数值复跑用另一新目录，不覆盖首次运行；不是增加新样本。
python -B code/run_retrain.py --output-root results/retrain_v2_runs/run2
```

注意：为保护旧结果，新输出仅允许在 `results/retrain_v2/` 或 `results/retrain_v2_runs/` 研究命名空间内。复跑应采用后一独立目录，不要嵌套进首跑清单已绑定的目录，勿使用旧研究目录。保存结果核验不等于重新训练；首次训练的清单逐项记载实际动作。主稿替换需另行通过验收，不能把“代码能跑”当作“方法提升”。

首轮原始数据重训和独立核验已完成，见 [首轮验收报告](internal/重训v2首轮验收.md)。Q1选择器只比本轮固定基线改善0.338%，未过预设升级门槛；Q2 Top3整体未优于style-only，FDR及探索性priority均为0（受置换分辨率限制，不等于无关联）。这些负结果完整保留；尚未据此替换主稿或交付。

## 已交付联合 v1 结果（冻结基线，非新研究训练输入）

- Q1：复用冻结嵌套选择器的连续OOF/校准记录；新增训练角色内单调锚层，14维化学锚、36维经验分位回退。0–6为显式假设构造等级，不是原始评分恢复；原始分仍NA。Beer1–12工作簿是模型展示覆盖层，不伪装原协议勾选记录。
- Q2：固定217单分子，完整50维150项Top3、频率、替代组、来源与反例保留；124未核实、17家族支持、9精确描述来源，均不构成直接因果证据。
- Q3：旧十配置加新逐风格copula及两阴性，共13配置、9轮ABC隔离。新copula未改善主分布距离；阴性同样过门，门控不是真实性认证。全量生成及画像按配置独立编号。
- 迁移：保留原固定预算/Pareto证据；新增五感官预测代理筛查，5非零迁移、6精确回退。97个源化学观测端点不增、2个双乙酰原值未知；代理通过是内部选择结果，不是盲品成功。

## v1历史回放入口（非当前主线，无网络）

在Python 3.9环境安装 `code/requirements.txt` 中的依赖。其他环境可以试运行，但不能未经测试声称逐值等价。将本队已有的官方八附件原样放在 `inputs/`：1.csv、2.csv、3.xlsx、4.csv、5.csv、6.csv、7.csv、8.xlsx。源码包不重复装原始附件。

```sh
python -m pip install -r code/requirements.txt
python -B code/run_all.py
# 仅重核保存结果、单元测试和保存谱ED，不重训：
python -B code/run_all.py --verify-only
```

默认入口重算本轮新增锚定、冻结证据导出、三个新配置ABC比较、冻结部署规格的重新拟合、全量画像和附加代理筛查，并逐值核对部署拟合结果。**原有六候选嵌套CV和200+200 bootstrap的历史产物是带哈希的冻结输入，不由此入口声称重新训练。** 源码与协议随包保留，供核对原计算方法；历史1112项审计/104复现收据不自动验证新程序。`results/integration/replay.json`只记录实际执行过的步骤。

随机种子、角色、单位/标尺边界及本轮算法合同见 `code/protocol.json`。所有输入在运行前后核对字节，不依赖作者私有绝对路径、未装的图社区包或外部模型文件。

## v1冻结论文与交付构建（当前v3用上方完整构建器）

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
