# MOD-03 · q1_delivery.py + q1_card_delivery.py 模块规格（Q1 三层交付）

> 状态：ready-for-agent。D7 包：B。上位：规格 §3.7、裁定书 R14/R15/R13-1、3xlsx_卡片结构考据.md（下称"卡考据"）、中间档 3xlsx_52维映射.csv。

## 一、模块职责

**q1_delivery**：把 q1_pipeline 内部件转成层① 机读 CSV（250×51）与层② 区间 CSV（250×161），附置信标注。**q1_card_delivery**：生成层③ 卡片式主交付 xlsx（251 sheet），按 3xlsx_52维映射.csv 逐格写卡，含 summary 公式镜像、barnyard 修正、XML 缓存注入、写前自检与保存后复核。两脚本可独立重跑（幂等覆写）。进度打印（250 卡每 50 卡一报）。

## 二、函数级签名

### q1_delivery.py

```python
def run() -> None
def deliver_machine(internal: pd.DataFrame) -> pd.DataFrame
    # 输入=results\问题1_内部_三列组.csv；输出 beer + 50 维等级 int64（0–6），
    # 落 results\问题1_感官评分表.csv（250×51，beer 列顺序=4.csv 行序）。
def deliver_interval(internal: pd.DataFrame, appendix: pd.DataFrame) -> pd.DataFrame
    # beer + 50×{dim}_s(float)/{dim}_ci_lo(int)/{dim}_ci_hi(int)
    # + {A,F}_acetaldehyde_等级/_s/_ci_lo/_ci_hi/_note（每维 5 列）
    # = 1+150+10=161 列；落 results\问题1_连续分与区间.csv。
    # 逐维校验：ci_lo≤ci_hi、等级∈[0,6]、_note 取值=R15 固定串。
```

### q1_card_delivery.py

```python
def run() -> None   # 全流程：复制模板骨架→逐卡写→summary→自检→保存→缓存注入→复核

CARD_MAP: pd.DataFrame   # 读 中间档\3xlsx_52维映射.csv（52 行：块,行号,标签原文,归一维度名,行类型,显示格列）
SCALE_COLS: dict         # 左块刻度列 C..O 奇数列 C=0..O=6；右块 S..AE 奇数列 S=0..AE=6（卡考据 §2.2）
MARKER = "x"             # 勾位字符（小写）
SUMMARY_COLS: list[str]  # 50 列=模板表头经变体归一（A_/F_ester_fruity→esters_fruity、4vg→X4vg）
BARNYARD_FIX = ("AX", 90)  # summary barnyard 列公式目标格=$AG$90（模板错线 $AG$76 之唯一修正）

def write_card(ws, beer_idx: int, grades: dict, appendix_grades: dict, proj: dict) -> None
    # 副作用：写 beer_{n} sheet。强度行（28）：等级 1–6 → 对应分数数字正上方刻度格写 "x"；
    #   0 分整行留空（含 0 格不勾）；显示格 Q/AG 覆写静态整数=等级。
    # 子项行（24）：自身模型维等级≥1 → C/S 格写 "x"（R14 出现标记）；显示格=出现时父维（同族 _all 行）
    #   等级、未出现留空（R14）。附录维 A/F_acetaldehyde（行 45）：同强度行规则 + 格批注
    #   "附录维：纯化学锚定降置信"。
    # S3=beer 序号 n；Date/Name 留空；AG62/AG94 杂散格不触碰。
def build_summary(wb) -> None
    # 表头行=SUMMARY_COLS 50 名+Beer+comments（模板同款布局适配 250 行）；
    # 数据行 2..251：逐维列 =beer_n!$Q$xx 或 $AG$xx（按 CARD_MAP 显示格列+行号）；
    # barnyard 列=beer_n!$AG$90（修正）；comments 列==beer_n!$S$93；其余 51 格与模板逐一核对一致。
def inject_xml_cache(xlsx_path: str, expected: dict) -> None
    # 保存后 XML 缓存值注入：openpyxl 不写公式缓存；将 expected（公式格→应显数值）注入 sheet XML，
    # 使机读 data_only=True 可读、Excel 打开重算结果恒等。
def self_check_pre(state: dict) -> None      # 写前自检：52 显示格+勾位+标记逐格比对预期，任一失败抛错停机
def verify_cache_post(xlsx_path: str, expected: dict) -> None  # 保存后缓存复核：data_only 读回=expected
```

## 三、输入文件（精确路径）

`results\问题1_内部_三列组.csv`（两脚本共同输入）；`附件\3.xlsx`（模板骨架源）；`流水线\data_derived\中间档\3xlsx_52维映射.csv`；`results\问题1_连续分与区间.csv`（卡片复核对照，可选）。

## 四、输出文件与 schema

| 文件 | 规格 |
|---|---|
| `results\问题1_感官评分表.csv` | 250 行×51 列；beer(str) + 50 维(int64 0–6)；utf-8-sig、index=False |
| `results\问题1_连续分与区间.csv` | 250 行×161 列；beer(str) + 50×_s(float64)/_ci_lo/_ci_hi(int64) + 2×附录 5 列（_等级 int64、_s float64、_ci_lo/_ci_hi int64、_note str） |
| `results\问题1_感官评分表_卡片版.xlsx` | 251 sheet=beer_1..beer_250+summary；约 3 MB；模板版式保留（底纹/合并格/公式格不动） |

## 五、预注册参数逐字表

| 参数 | 值 | 出处 |
|---|---|---|
| 强度行规则 | 1–6 分勾位 x 于对应分数正上方格；0 分整行留空（不勾 0 格） | 规格 §3.7 层③ |
| 子项行规则 | C/S 格 x=出现（自身等级≥1）、空=不出现；显示=父维等级（出现时） | 规格 §3.7 / R14 |
| 父维定义 | 同族 "_all" 强度行（模板行邻接，52 维映射表考据固化） | R14 / F3 |
| 显示格 | 左 Q、右 AG；覆写静态整数（强度=等级、子项=协议投影） | 规格 §3.7 |
| 杂散格 | AG62（杂散公式）、AG94（Comments 行）跳过不触碰 | 卡考据 §2.4 / 契约 §2 |
| summary 公式 | =beer_n!$Q$xx/$AG$xx 跨表镜像；comments==beer_n!$S$93；适配 250 行 | 规格 §3.7 |
| barnyard 修正 | 模板 barnyard 列 $AG$76→$AG$90（唯一对模板的修正，其余 51 格逐一核对一致） | 规格 §3.7 / 卡考据 §四 |
| 缓存注入 | 保存后 XML 注入；验收=机读 data_only 可读且 Excel 重算恒等 | 规格 §3.7 |
| 附录维批注 | "附录维：纯化学锚定降置信" | R15 |
| 置信标注值域 | {"一级锚","二级锚","统计锚","断链-统计锚"}；附录固定串 | R15 |
| Beer# | S3=n；Date/Name 留空（模型填表） | 规格 §3.7 |
| 交付轨 | 主交付轨=重建轨（R13-1），三层一致出自内部件 | R13-1 |

## 六、测试 seam（D7 先写）

| seam | 抓得住什么 | 漏掉什么 |
|---|---|---|
| S-1 `deliver_machine/deliver_interval` 用 5 行合成内部件断言 schema、列名逐字、区间序、标注值域 | P06 的全部判据（先于 P06 实现） | 全量 250 行内容正确性（源自 MOD-02 seam） |
| S-2 写卡函数单卡黄金用例：等级 0/3/6 三行勾位矩阵逐格断言、0 分全空、子项标记与显示格投影 | 勾位规则+R14 投影 | 跨卡一致性（S-3 覆盖） |
| S-3 3 卡迷你簿（beer_1..3+summary）roundtrip：公式文本镜像（含 barnyard=$AG$90、comments=$S$93）、缓存注入后 data_only 读回=卡片显示值、Excel 恒等性以"公式重算库/手算"代验 | P06b 的全部判据（先于 P06b 实现） | 真 3 MB 251 sheet 的写出性能与 Excel 兼容（全量跑+抽检） |
| S-4 自检失败路径：构造错一级勾位/漏批注/缓存不匹配 → 抛错且退出码≠0 | 三层任一失败即停 | — |

测试库：`code\tests\test_q1_delivery.py`、`code\tests\test_q1_card_delivery.py`（迷你簿用 openpyxl 现场构造）。

## 七、边界与停机上报

- 写前自检、保存后缓存复核任一失败 → 停机（规格 §3.7"三层任一失败即停"）。
- 输入内部件 schema 不符（211 列/250 行/等级越界）→ 停机。
- 模板 3.xlsx 缺失或 52 维映射与模板实测行结构不一致（行号/显示格列错位）→ 停机上报（映射档与模板漂移）。
- xlsx 写出超时/损坏（打开复验失败）→ 停机上报。
- 非停机：卡片文件体积超预期（约 3 MB 量级偏差）仅日志披露。

## 八、实现自由度声明

- 缓存注入手段自由（直改 zip 内 sheetN.xml `<v>` 节点 / 其他库），验收只认 S-3 两条判据。
- summary 250 行适配的写序、样式继承实现自由；模板底纹与合并格允许随 openpyxl 载入自然保留，不要求逐像素还原。
- 勾位字符固定 "x"；单元格对齐/字体不规定。
- 附录维等级来源=内部件附录列（round 同 R11），不重算。
- 三个脚本文件可各自独立运行（`python src\q1_delivery.py` 幂等重跑），入口形态自由但 run() 必须存在（run.sh 依赖）。
