# MOD-07 · figures 四模块 + m7_summary.py 模块规格（图表与数字底表）

> 状态：ready-for-agent。D7 包：D。上位：规格 §6.3/§〇、契约 §5、MOD-00 §五 写者分配。

## 一、模块职责

**figures_export**：把 results/data_derived 产物导成 figures_data 契约 CSV（含 F11/F12 补充件），并对非自产契约件做在位 schema 对表。**figures_render / figures_flow / figures_deepen**：15 张图逐张渲染（只读 figures_data）。**m7_summary**：汇总三问关键数字成 JSON+MD 数字底表（M9 材料整备输入，论文每个数字带落盘出处）。

## 二、figures_export.py

```python
def run() -> None
def export_dimension_panorama() -> None     # F1a_量纲全景 ← 中间档\量纲全景_逐列minmax负值占比.csv + 量纲字典
def export_calibration_check() -> None      # F1b_校准对账 ← 中间档\量纲对账明细.csv
def export_network(...) -> None            # F2_网络节点(231)/F2_网络边(主τ) ← 问题2_汇总.json+检查点重导或Q2直落件
def export_stability(...) -> None          # F3_Jaccard(2)/F3_稳定性频率(50) ← 问题2_方法间Jaccard/稳定性表
def export_q3_gate(...) -> None            # F5_四件套(22)/S4_质量门覆盖(22) ← 问题3_四件套评估/质量门覆盖.json
def export_style_contrast() -> None        # F11_真实风格谱对比 ← 问题3_生成画像.csv + 1.csv 真实中位（22×关键维）
def export_transfer_oav() -> None          # F12_迁移缺陷OAV对照 ← 问题3_缺陷约束严格口径+迁移结果
def verify_contract() -> None              # 全部 17 契约件在位+行数/列名对表；F4/S1/S2/D1–D6 缺失→停机
```

补充件 schema：`F11_真实风格谱对比.csv`=风格,维度,真实中位等级,生成等级中位（22×50 或关键维子集，行数在文件内注明）；`F12_迁移缺陷OAV对照.csv`=源啤酒,化合物,OAV_源,OAV_迁移,达标（44 行）。

## 三、15 张图逐张规格（全部：Okabe-Ito 色板、300dpi、中文字体 Microsoft YaHei、PDF+PNG 双出、落 `流水线\论文\figures\fig<n>*.{pdf,png}`）

| 图号 | 模块 | 数据源（figures_data） | 图型与必含要素 |
|---|---|---|---|
| fig0 技术路线 | flow | 无（示意） | 全局流程图：白名单→考据六件→Q1 三锚定三层交付→Q2 网络三法→Q3 生成迁移→校验门→论文；泳道式 |
| fig1 量纲全景与检出限指纹 | render | F1a+F1b | 量纲四类计数条形+检出限指纹（−1.817819 重复值计数，裁定书 §四-1 实测值口径）+校准对账中位偏差分布 |
| fig3 三锚定标定路线 | flow | 无（示意） | 统计锚（z_atom/MLE）/化学锚（直锚+类OAV+ζ 反解+断链回退）/附录维三路汇入融合与 bootstrap |
| fig4 层 0 性能对 S3 | render | S1 | 逐维散点 ENet R² vs S3 GB R²（y=x 参考线、反超维高亮、均值注记） |
| fig6 共表达网络 | render | F2×2 | 网络图（社区着色、代表节点放大、三类节点形状区分、τ=0.4/1569 边注记） |
| fig7 Top-3 稳定性 | render | F3×2 | Jaccard 前后两版条形+Top-1 保持频率分布；"绝对值低=方法敏感性预期"注记 |
| fig8 生成与迁移机制 | flow | 无（示意） | copula 公式链（秩→正态得分→Σ_λ→Cholesky→Φ→经验分位反变换）+迁移约束筛选/投影精修阶梯 |
| fig10 质量门与四件套 | render | S4+F5 | 22 风格门面板（NN 比/KS 占比带线 0.45/2.0 与 0.8）+四件套小提琴/条形 |
| fig11 真实风格谱对比 | render | F11 | 22 风格×关键维 真实 vs 生成中位等级热图对照（双联） |
| fig12 迁移缺陷 OAV 对照 | render | F12 | 11 款×4 化合物 源 vs 迁移 OAV 成对log图（对角线=不恶化边界，投影精修标记） |
| fig13 V3 结构对比散点 | deepen | D2 | 903 对 rho_本文 vs rho_5csv 散点+拟合线+V3 值注记 |
| fig14 断链 OAV 证据 | deepen | D4 | 断链维超阈占比 vs 背景化合物分布（箱线/条形+中位线） |
| fig15 等级分布与 OAV_ref 敏感性 | deepen | D6+D1 | 分锚型堆叠等级分布（七计数）+D1 差异率/结构相关子图 |
| fig16 表面效度热图 | deepen | D5 | 5 风格×8 关键维中位等级热图 |
| fig17 逐维区间信息量 | render | S2 | 逐维中位区间宽条形+预注册线 2.0（虚线）+置信标注着色 |

```python
# 公共约定（四渲染模块共享，可入 figures_common 私有助手或各模块内联）
OKABE_ITO: list[str]        # 八色色板逐字
FIG_DIR = PIPE + r"\论文\figures"
DPI = 300; FONT_FAMILY = "Microsoft YaHei"
def save_fig(fig, name: str) -> None   # 副作用：写 fig<n>_<slug>.pdf + .png
def run() -> None                       # 各模块入口：逐图渲染+打印
```

## 四、m7_summary.py

```python
def run() -> None
    # 读 results 全部关键产物 → 关键数字底表：
    # Q1（ENet CV R²、锚型分布、V3/V2/V1/区间中位宽、等级七计数）、
    # Q2（社区数、代表数、Jaccard 两版、Top-1 频率、τ 扫描）、
    # Q3（门 22/22、四件套摘要、迁移 44/44 与 8/11、质心缩短比、相关保真范围）。
    # 每条数字必须附落盘出处（文件名+字段名）——M9 数字底表/P11 对账的直接输入。
def collect() -> dict; def to_markdown(d: dict) -> str
```

输出：`results\m7_关键数字底表.json` + `results\m7_关键数字底表.md`（键=三问分组；MD=表格，含"出处"列）。

## 五、输入/输出汇总

- 输入：`results\` 全部三问产物、`results\figures_data\` 契约件、`data_derived\中间档\{量纲全景_逐列minmax负值占比, 量纲对账明细}.csv`、`附件\1.csv`（F11 真实中位）。
- 输出：17 契约 CSV（export 产出 9+2，验核 6）、15 图×2 格式（30 文件）、m7 两件。
- 15 图文件名：`fig0_技术路线` … `fig17_逐维区间信息量`（中文 slug 与 §三 表一致，fig 编号一字不改；缺号 2/5/9 为规格 §6.3 原貌，不补）。

## 六、预注册参数逐字表

| 参数 | 值 | 出处 |
|---|---|---|
| 图清单 | fig0/1/3/4/6/7/8/10/11/12/13/14/15/16/17 共 15 张 | 规格 §6.3 |
| 色板 | Okabe-Ito | 规格 §6.3 |
| 分辨率 | 300dpi | 规格 §6.3 |
| 字体 | Microsoft YaHei（中文） | 规格 §6.3 / 契约 §6 |
| 输出 | PDF+PNG 双出，`流水线\论文\figures\` | 规格 §6.3 / 契约 §1 |
| 契约件名单 | 契约 §5 十七名+F11/F12 补充（MOD-00 §五） | 契约 §5 / Z02 尾注机制 |
| 检出限口径 | 图注与轴用实测 −1.817819（名义 −1.824 入口径澄清） | 裁定书 §四-1 |
| 等级分布参考线 | 预注册线中位宽 2.0 级 | 规格 §3.6-V6 |

## 七、测试 seam（D7 先写）

| seam | 抓得住什么 | 漏掉什么 |
|---|---|---|
| S-1 `verify_contract`：缺件/错列名合成夹具→停机；全件在位→PASS | 契约完备性门（渲染前置） | 契约件内容正确性（上游 seam） |
| S-2 每渲染模块"冒烟+文件判据"：合成最小契约件→产出 pdf/png 存在、dpi=300、中文字体无缺框告警（捕获 matplotlib warning） | 管线可用性+双出+分辨率 | 视觉质量（人工抽查，M8/L10 负责） |
| S-3 fig13/14/15/16/17 逐张数据绑定断言（读 D*→图为非空 artist） | deepen 数据链 | — |
| S-4 `m7_summary`：合成 results 夹具→JSON 键齐全、每数字带出处、MD 表列名=JSON 键 | 数字底表契约（P11 上游） | 数字本身正确性（源自 results） |

测试库：`code\tests\test_figures.py`、`code\tests\test_m7_summary.py`（matplotlib 用 Agg 后端）。

## 八、边界与停机上报

- 契约件缺失/行数列名不符 → 停机（S-1）。
- 任一图渲染抛错/中文缺字 → 停机上报（环境字体缺失）。
- m7 关键数字在 results 缺字段 → 停机（产物-规格漂移）。
- 非停机：图幅式样细节（字号/边距）自由；PNG 体积。

## 九、实现自由度声明

- 图内布局、子图划分、注释位置自由；§三"必含要素"逐项在图为硬要求。
- fig0/3/8 可用 matplotlib patches 手绘或 graphviz 风格库（沙箱内已装包范围内），成果判据只认要素齐全。
- figures_export 对 Q2 契约件的来源（Q2 直落 vs 从检查点重导）不规定——以 figures_data 在位且 schema 合格为准。
- m7 JSON 嵌套自由，但三问分组键与"出处"字段必须逐字在位。
