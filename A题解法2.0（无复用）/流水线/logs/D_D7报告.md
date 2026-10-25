# D 包（图表+校验+编排）D7 报告 —— T23–T32

> 实现：figures_export / figures_render / figures_flow / figures_deepen / figures_common（私有助手）/
> m7_summary / p_first_round / run.sh / requirements.txt；测试：test_figures / test_m7_summary /
> test_p_first_round / test_run_sh / fixtures_results（夹具库）。全部按红→绿逐票推进（每票先立失败测试）。

## 一、15 图清单逐张数据源映射

| 图 | 文件名（fig+slug） | 模块 | 契约件（figures_data） | 契约件上游真源 |
|---|---|---|---|---|
| fig0 | fig0_技术路线 | flow | 无（示意） | — |
| fig1 | fig1_量纲全景与检出限指纹 | render | F1a+F1b | 中间档{量纲全景_逐列minmax负值占比, 检出限指纹_分布, 量纲对账明细} |
| fig3 | fig3_三锚定标定路线 | flow | 无（示意） | — |
| fig4 | fig4_层0性能对S3 | render | S1 | q1_pipeline（对表 S3基线_GradientBoost.csv） |
| fig6 | fig6_共表达网络 | render | F2_网络节点+F2_网络边 | q2_pipeline（τ=0.4 主图/1569 边为数据导出注记） |
| fig7 | fig7_Top3稳定性 | render | F3_Jaccard+F3_稳定性频率 | q2_pipeline（方法间Jaccard/稳定性表） |
| fig8 | fig8_生成与迁移机制 | flow | 无（示意） | — |
| fig10 | fig10_质量门与四件套 | render | S4+F5 | q3_pipeline（质量门覆盖.json/四件套评估.csv） |
| fig11 | fig11_真实风格谱对比 | render | F11 | export（生成画像+机读层分风格中位+1.csv 风格标签） |
| fig12 | fig12_迁移缺陷OAV对照 | render | F12 | export（缺陷约束严格口径+迁移结果[路径列]） |
| fig13 | fig13_V3结构对比散点 | deepen | D2 | q1_deepen（903 对；V3 注记=图内数据实时 Spearman） |
| fig14 | fig14_断链OAV证据 | deepen | D4 | q1_deepen（断链维+43 化合物背景+中位） |
| fig15 | fig15_等级分布与OAV_ref敏感性 | deepen | D6+D1 | q1_deepen（12500 总计行入图） |
| fig16 | fig16_表面效度热图 | deepen | D5 | q1_deepen（5 风格×8 关键维） |
| fig17 | fig17_逐维区间信息量 | render | S2 | q1_pipeline（预注册线 2.0 虚线） |

全部图：Okabe-Ito 八色、300dpi、Microsoft YaHei、PDF+PNG 双出 `流水线\论文\figures\`；
fig_deepen.verify_figures 收口断言 15 图×2 格式在位（缺即停机）。

## 二、实现要点

- **figures_export**：七导出器（F1a/F1b/F2/F3/F5/S4/F11/F12）+ verify_contract 19 契约件在位
  schema 对表（列名逐字+行数 exact/min，缺失/越界→RuntimeError 停机）。F2/F3/S4/F5 采
  **补缺语义**（在位跳过）——消解 MOD-00 §五（写者=figures_export）与 MOD-05 §四（q2 直落）
  的写者并列冲突，单一写者原则优先。
- **渲染三模块**：只读 figures_data；渲染函数带 figdata/out_dir 参数（fixture 态可注入，
  缺省=契约路径）；缺字告警即测试断言停机项（实测捕获 ₁/ẑ/Σ̂/⁻ 缺字并改为 YaHei 安全写法）。
- **m7_summary**：三问 32+ 条数字，每条 {数值,出处文件,出处字段}；出处字段机读约定
  （JSON 点路径 / CSV col[agg] / col[agg|筛选列=值] / 等级计数[g]）为 P11 独立置读的解析口径；
  数值存原始浮点（不四舍五入，保证对账逐字相等）。
- **p_first_round**：P04（扫描+锚点+产物断言；白名单注释锚点 `# P04豁免:` 约定在 docstring）
  /P06/P06b（勾位=刻度列 x 键集合语义比较；summary 公式镜像以 附件\3.xlsx 为模板基准+
  barnyard=$AG$90 唯一修正+comments=$S$93；缓存值 data_only 读回对卡显示格）/P11（m7 逐条
  独立置读对账+论文对账接口[在位挂接/不在位 PASS-带注]+四禁词扫描）；run() 0/1/2 三值退出码；
  另落 评审\V1_validation验证族总表.md（规格 §〇 交付清单 4，MOD-08 未列）。
- **run.sh**：set -euo pipefail；四阶段序与 MOD-09 §二逐字一致；--stage/--skip-stage1；
  步骤名+耗时打印；Q2 检查点续跑说明在头注释+失败分支提示；全角括号路径整体双引号。
  requirements.txt 契约 §6 逐字（matplotlib 段锁定）。

## 三、与规格的偏离（登记）

1. **pytest 未装机** → 测试全库 unittest 形态；MOD-09 S-3 `pytest --collect-only` 以
   unittest TestLoader 等价实现（契约 §6 无 pytest，不擅自加装；偏离已按裁定书精神保守处理）。
2. **common.py 交付前的路径回退** → figures_common 以 `__file__` 推导与契约 §2 同值路径；
   B 包 common.py 已落位，try-import 已切换生效（实测 ATT/FIGDATA 逐值一致）。
3. **F1a schema 增补列**（检出限指纹值/检出限重复列数，源=检出限指纹_分布.csv）：MOD-07 未定
   F1a 列名，fig1 必含"检出限指纹"要素所需（D3 命名自由度内落位）。
4. **F11 真实侧口径**＝机读层等级分风格中位（风格标签取 附件\1.csv）+生成侧=生成画像等级中位，
   关键维=R13.6 八维；MOD-07 仅写"1.csv 真实中位"，等级真值只能出自 Q1 管线产物，故取此口径。
5. **F12 增"路径"补充列**（直接命中/投影精修）：fig12"投影精修标记"必含要素所需；五列逐字在位。
6. **F3_Jaccard 为 2 行（版本,配对=三法平均,jaccard）**：MOD-07 §二 明示行数 2；三配对明细留在
   问题2_方法间Jaccard.csv（results 侧）。
7. **Date/Name 空判定格位**＝B2/B4/C1/C3 全空（模板 B1/B3 为标签、无值格涂写先例，保守四格）。
8. **P11 论文在位时**输出"接口挂接 PASS"（逐数扫描交 L13；MOD-08 措辞"预留接口"）。
9. **PNG dpi 断言容差 ±0.05**：PNG pHYs 按像素/米整数量化（300→299.9994）格式固有。
10. **P06/P04/P06b 带 dims/expected_rows/card_map 等参数**：MOD-08 S-1 迷你好件夹具需要；
    真跑缺省=250 行/附件 4.csv 规范名/中间档 3xlsx_52维映射/附件 3.xlsx 模板。
11. **S-3 收窄为本包测试库收集**：B/C 在途件使全库收集非稳定（见 §五），全库收集归 T35 集成门。

## 四、测试结果

- 本包 56 测试（test_figures 25 / test_m7_summary 4 / test_p_first_round 21 / test_run_sh 6）
  全绿：`python -m unittest tests.test_figures tests.test_m7_summary tests.test_p_first_round tests.test_run_sh` → OK。
- fixture 态端到端自测：19 契约件对表 PASS → 15 图×2=30 文件落位非空 → m7 两件产出 →
  p_first_round 好件全 PASS 退出 0 / 坏件（禁词、m7 数字不符、缺件）退出 1 / 输入缺失退出 2。
- `bash -n run.sh` 通过；`./run.sh --stage 9` 走 usage 分支；requirements↔实装版本逐项一致
  （pandas 3.1.0/numpy 2.5.4/scipy 1.18.1/sklearn 1.9.1/openpyxl 3.1.5/matplotlib 3.10.9）。
- P04 预扫全 src：D 包+C 包 q2/q3 零红线命中；本包 3 处展示层 .dropna 已改为 notna 掩码、
  docstring 字面前缀点已改写（扫描器不自噬）。

## 五、遗留与上报（D0 知悉）

1. **B 包源码 2 处 dropna**（common.py:100 阈值表清洗、q1_pipeline.py:473 S3 注释行过滤）：
   语义均为表清洗非 250 样本行删除，但 P04 严格扫描将在 T35 真跑 FAIL——需 B 包改写或走
   `# P04豁免:` 白名单锚点（约定见 p_first_round docstring）。
2. **C 包 test_q3_pipeline 在途失败**（T21 六错→本次 T22 两错，随其提交变动）：非本包范围，
   T35 前需 C 包收口。
3. **真件集成（T35）**：17 契约件真值汇聚（B/C 直落件与 export 补缺的写者消解已就位）→
   15 图真渲染 → m7/p_first_round 真跑；P06b 的 Date/Name 格位与 summary 行适配在 B 包
   q1_card_delivery 交付后需一次对表复核。
4. fig6 布局 seed=42 固定（spring_layout），社区着色=Okabe-Ito 循环取色（社区数>8 时循环），
   视觉细节留 M8/L10 人工抽查。

—— D7（D 包）2026-10-24


## 六、D9 评审修复轮（2026-10-24，对 D9_评审报告.md D 包问题项）

| 评审项 | 修复 |
|---|---|
| 致命#2（D2=1081） | CONTRACT 改 ("exact",1081)（补裁-03：50 维全桥接全对 1225、成对删 NaN 后 1081；903 系规格旧口径澄清）；fig13 图注 N/入对维数全数据驱动+口径澄清句；夹具与断言同步 1081 |
| 致命#3（m7 读 q2 汇总键崩） | 防御式读取三助手（_q2_jaccard/_q2_top1/_q2_tau_scan）：Jaccard两版嵌套含"平均"（C 现行）/收敛两行单值/旧扁平 Jaccard 键、Top-1频率小写 enet/gbm（兼容大写）、τ扫描 list[{tau,n_communities}]（C 现行）/旧 dict；出处字段随实际命中形状记录（嵌套→"Jaccard两版.x.平均"、扁平→版本键、list→τ扫描[i].n_communities、dict→τ扫描.键），P11 解析器增 list 下标支持；夹具改为 C 写出器实形（合同测试方向）+ jaccard_detail 在途键 |
| 致命#4（缓存 0 vs 显示 None 误报） | check_p06b 缓存复核双侧 None/空→0 归一（Excel 空引用显示 0，B2-DEV-05 口径）；仅显示格有静态整数而缓存缺失/不等才 FAIL；新增回归用例 test_cache_zero_vs_display_none_passes |
| #5/P04 精化（D9 终裁2） | 硬门=250 样本行删除（产物行数恒在+无 NaN+无 palate 泄漏）与政策在场锚点；drop/dropna/分位过滤命中转"披露清单"PASS+detail（`# P04豁免:` 锚点仍有效）；docstring 同步终裁口径；测试改披露断言 |
| #6（图注硬编码） | fig13"43 维/903 对"、fig15"Spearman=1.000/12500"、fig14 断链名单、fig1"231 列"全部改数据驱动；口径类文字（预注册线/门带/τ=0.4/ref 档）保留为规格预注册参数 |
| #12（fig11 措辞） | 左联"真实谱（观测中位等级）"→"真实谱（评分表·重建轨中位等级）"（构造性估计表述规则①） |
| #13（dict 入底表） | 复核 collect 全数值标量并新增 test_all_values_scalar 守卫（现行实现本已标量） |
| #1（F3_Jaccard 2 vs 6） | D0 单选=C 收敛两行单值（q2_pipeline 已改，明细入 jaccard_detail）；本包 exact 2 维持；真件 figures_data 现存 6 行系 C 修复前旧跑，T35 重跑自愈 |

修复轮回归：本包 59 测试 OK；全库 209 项 OK（13 skip=B/C slow）；E2E 三路退出码 0/1/2；
真件 figures_data 预检——F1a/F1b/F11/F12 缺失属阶段3 export 产出项、F3 旧 6 行待 C 重跑，本包无 T35 阻塞项。


## 七、run.sh 阶段3 断流修复轮（2026-10-24，全 readers 对表扫）

- 修复①：export_transfer_oav 缺陷约束严格口径件列名防御式映射——C 实际写出
  "化合物(DMS/diacetyl/4VG/t2n)"，按"等于或前缀 化合物"匹配并归一为契约列名"化合物"；夹具同步真形。
- 修复②：figures_deepen._p(figdata=None) 崩溃（run() 入口裸调路径）——补 FIGDATA 缺省。
- 全 readers 对表扫（一次性脚本，逐文件列名/键名/行数 vs 真件）：mismatch 共 2 处=上述①②；
  其余全对——契约 19 件（F3=2 行/D2=1081/边 1569 等）、验证族/Q2/Q3 汇总键、相关保真对照值、
  区间层 161 列、机读层 51 列、m7 32 条出处独立置读 0 mismatch、P06b 真卡片 10 项全 PASS。
- 点名 4 风格确认：Tripel/Kriek/Lambic/Pils/Lager 通过全 true；门 21/22（Brett/cofermented
  NN 2.111，非点名不触发停机）；本包无 22/22 硬断言（S4/F5 仅 22 行 schema 断言；m7 门覆盖为
  C 汇总字符串如实转引）。
- 真件回归：stage3 预演（export 19/19→15 图 30 文件→m7 两件）+ stage4 真跑退出码 0（G4 全 PASS）；
  本包 59 测试 OK、全库 209 项 OK（13 skip）。
