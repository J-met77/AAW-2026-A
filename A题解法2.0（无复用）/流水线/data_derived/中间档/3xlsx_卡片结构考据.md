# 3.xlsx 品评卡结构考据（q1_card_delivery 前置输入）

- 考据对象：`附件\3.xlsx`（空白品评协议模板，文件时间 2026-10-13）
- 实测方式：openpyxl 3.1.5 双通道读取（data_only=False 取公式原文、data_only=True 取缓存值），逐格枚举非空单元格、逐 sheet 比对、填充与批注全量扫描。查询日期 2026-10-24。
- 所有行号/列号均为 1 基 Excel 坐标，实测自 beer_1（beer_2..12 已程序化比对，除 S3 外逐格一致，见 §六）。

## 一、13 sheet 清单

| sheet | 维度 (max_row×max_col) | 说明 |
|---|---|---|
| beer_1 … beer_12 | 各 101×33（A1:AG101） | 12 张品评卡，仅 S3（Beer#）不同，分别为 1..12 |
| summary | 13×52 (A1:AZ13) | 跨表汇总：行 1 表头，行 2..13 = beer_1..12 |

无其他 sheet、无隐藏 sheet、无批注（comment 数 = 0）。

## 二、单卡版面（以 beer_1 实测）

### 2.1 页眉与表头

| 格 | 内容 | 说明 |
|---|---|---|
| B1 | `Date` | 日期标签（右侧数据格空白） |
| B3 | `Name:` | 品评员姓名标签 |
| R3 | `Beer#:` | 啤酒编号标签 |
| S3 | `1`（beer_n 为 n） | 唯一的逐卡差异格 |
| B5:P5（合并） | `Aroma` | 左块（嗅觉）大标题 |
| R5:AF5（合并） | `Flavour` | 右块（味觉）大标题 |

### 2.2 分数行区与显示列

- 每个维度一行"打分行"：品评员在该行 C..O（左块）或 S..AE（右块）的数字刻度格上做标记；行尾公式格换算出 0–6 分。
- **显示列（公式列）：左块 = Q 列，右块 = AG 列**（实测全部 54 个公式格所在列）。
- **刻度数字列（0–6 所在列，实测起止）**：
  - 左块：C,E,G,I,K,M,O（列号 3,5,7,9,11,13,15 —— C..O 的全部奇数列），自 C=0 递增至 O=6；
  - 右块：S,U,W,Y,AA,AC,AE（列号 19,21,23,25,27,29,31 —— S..AE 的全部奇数列），自 S=0 递增至 AE=6。
  - 0 分刻度格即各刻度行第 1 格（左 C、右 S）；6 分刻度格为最末格（左 O、右 AE）。
- 刻度行（数字行）实测出现在打分行下一行：行 8, 21, 34, 46, 51, 55, 59, 63, 69, 73, 77, 83, 87, 91, 95（左块全有；右块仅 8,21,34,46,51,55,59,69,73,77,83,87,91 有，**行 63 右块无刻度行**、行 95 仅左块）。
- **底部量表图例（实测位置）**：E97 `Not present` 与 C98 `0`；E100 `Predominant/overwhelming` 与 C101 `6`。即量表语义 0=不存在、6=占主导/压倒性（与规格 §1.2 一致）。

### 2.3 公式语义（原文照录）

- 套头/单维强度行（以 Malt 套头为例，Q7）：

  ```
  =IF(ISBLANK(O7),IF(ISBLANK(M7),IF(ISBLANK(K7),IF(ISBLANK(I7),IF(ISBLANK(G7),IF(ISBLANK(E7),0,1),2),3),4),5),6)
  ```

  从 O（=6）向 E（=1）嵌套探测：标记打在哪一格即得对应分；C 格（=0）未被显式探测——未标记与标 0 同样得 0。右块同构（对 AE..U 探测）。

- 子项行（以 Malt 子项为例，Q10）：

  ```
  =IF(ISBLANK(C10),0,Q7)
  ```

  **子项行不是独立 0–6 打分**：公式只探测本行 C 格（左块）/S 格（右块）是否被勾选——勾选=该子项存在，取所属套头强度行（Q7/AG7）的分值；未勾=0。子项行下方亦无刻度数字行（刻度行只出现在强度/单维行下方）。q1_card_delivery 写卡时须遵守此语义：子项格只能写"勾/不勾"，强度由套头行承载。

### 2.4 分数行区全景（54 个公式格 = 27 左 + 27 右；行号即公式行号）

左块（Aroma，标签在 B/E 列，显示格 Q）：

| 公式行 | 标签原文（所在格） | 维度归属 | 行类型 |
|---|---|---|---|
| 7 | `Malt`（B6，套头） | A_malt_all | 强度 |
| 10/12/14/16 | `Cereals, flour, grains` / `Bread crust` / `Caramel` / `Smoked, burnt toast`（E 列本行） | A_malt_grain/bread/cara/burn | 子项 |
| 20 | `Hops`（B19，套头） | A_hops_all | 强度 |
| 23/25/27/29 | `Citrus` / `Tropical fruit` / `Noble hops (dried herbs, dried grass, hay)` / `Pine, woody, resinous` | A_hops_citrus/tropical/noble/woody | 子项 |
| 33 | `Esters`（B32，套头） | A_esters_all | 强度 |
| 36/38/40/42 | `Ethyl acetate, solvent, nail polish` / `Banana, pear, candy` / `Flowers, roses` / `Sweet, fruity, apples` | A_esters_ethac/isoaa/flower/fruity | 子项 |
| 45 | `Acetaldehyde (green apples, peel)`（B44） | （无 4.csv 对应，见 §四） | 强度（单维） |
| 50 | `Body`（B49） | body | 强度 |
| 54 | `Bitterness`（B53） | bitternes | 强度 |
| 58 | `Carbonation`（B57） | co2 | 强度 |
| 62 | `Aftertaste`（B61） | aftertaste | 强度 |
| 68 | `DMS (cooked cabbage, corn)`（B67，Faults 节） | dms | 强度 |
| 72 | `Metallic`（B71，Faults 节） | metallic | 强度 |
| 76 | `4VG (smoky, clove, medicinal, dentist)`（B75，Faults 节） | X4vg | 强度 |
| 82 | `Orange`（B81，Spiced beers 节 B80:P80 合并） | orange | 强度 |
| 86 | `Coriander`（B85） | coriander | 强度 |
| 90 | `Clove/anise`（B89） | clove | 强度 |
| 94 | `Overall`（B93） | overall | 强度 |

右块（Flavour，标签在 R/U 列，显示格 AG）：

| 公式行 | 标签原文（所在格） | 维度归属 | 行类型 |
|---|---|---|---|
| 7 | `Malt`（R6） | F_malt_all | 强度 |
| 10/12/14/16 | 同左块四子项（U 列本行） | F_malt_grain/bread/cara/burn | 子项 |
| 20 | `Hops`（R19） | F_hops_all | 强度 |
| 23/25/27/29 | 同左块四子项 | F_hops_citrus/tropical/noble/woody | 子项 |
| 33 | `Esters`（R32） | F_esters_all | 强度 |
| 36/38/40/42 | 同左块四子项 | F_esters_ethac/isoaa/flower/fruity | 子项 |
| 45 | `Acetaldehyde (green apples, peel)`（R44） | （无 4.csv 对应） | 强度（单维） |
| 50 | `Alcohol`（R49） | alcohol | 强度 |
| 54 | `Sweetness`（R53） | sweetness | 强度 |
| 58 | `Acidity/sourness`（R57） | acidity | 强度 |
| **62** | **无标签、无刻度行**（R61/R62 空，行 63 右块无刻度） | **非维度：AG62 杂散公式格**（模板复制残留） | 非维度 |
| 68 | `Trans-2-nonenal (wet cardboard, old attic, papery)`（R67，Faults 节） | t2n | 强度 |
| 72 | `Diacetyl (buttery, caramel/butterscotch)`（R71） | diacetyl | 强度 |
| 76 | `Stale hops (cheesy, roquefort)`（R75） | stale_hops | 强度 |
| 82 | `Lactic acid`（R81，Lambic/Geuze 节 R80:AF80 合并） | lactic | 强度 |
| 86 | `Acetic acid`（R85） | acetic | 强度 |
| 90 | `Barnyard/horsey`（R89） | barnyard | 强度 |
| **94** | `Comments:`（R93，评语区 S93:AF93 合并） | **非维度：AG94 为 Comments 行上的杂散公式格**（summary 的 comments 列读 S93，不读 AG94） | 非维度 |

计数核对（与规格 §1.2 逐项一致）：左 27 + 右 27 = 54 公式格；扣 AG62、AG94 两个非维度格 = **52 维 = 强度行 28（套头 3×2 + 乙醛 2 + 单维 20：左 11 + 右 9）+ 子项行 24（Malt/Hops/Esters 各 4×2）**。

### 2.5 节标题（B/R 列，非打分行）

左：B6 `Malt`、B19 `Hops`、B32 `Esters`、B44 乙醛单维、B49 `Body`、B53 `Bitterness`、B57 `Carbonation`、B61 `Aftertaste`、B66 `Faults`、B80 `Spiced beers`、B93 `Overall`；右：R6/R19/R32、R44、R49 `Alcohol`、R53 `Sweetness`、R57 `Acidity/sourness`、R67 t2n、R71 Diacetyl、R75 Stale hops、R80 `Lambic/Geuze`、R93 `Comments:`。

## 三、summary sheet 结构（13×52）

- 行 1 表头：A1 `Beer` + B1..AY1 共 **50 个维度名** + AZ1 `comments`；行 2..13 对应 beer_1..12（A 列 1..12）。
- 50 个表头名（实测原文，含命名变体）：
  `A_malt_all, A_malt_grain, A_malt_bread, A_malt_cara, A_malt_burn, A_hops_all, A_hops_citrus, A_hops_tropical, A_hops_noble, A_hops_woody, A_esters_all, A_esters_ethac, A_esters_isoaa, A_esters_flower, A_ester_fruity, F_malt_all, F_malt_grain, F_malt_bread, F_malt_cara, F_malt_burn, F_hops_all, F_hops_citrus, F_hops_tropical, F_hops_noble, F_hops_woody, F_esters_all, F_esters_ethac, F_esters_isoaa, F_esters_flower, F_ester_fruity, body, bitternes, co2, aftertaste, alcohol, sweetness, acidity, dms, metallic, 4vg, t2n, diacetyl, stale_hops, orange, coriander, clove, lactic, acetic, barnyard, overall`
- **与 4.csv 列名的差异仅 3 处（变体）**：`A_ester_fruity`/`F_ester_fruity`（4.csv 为 `A_esters_fruity`/`F_esters_fruity`，少一个 s）、`4vg`（4.csv 为 `X4vg`）；其余 47 个逐字相同（含 4.csv 的原样拼写 `bitternes`）。summary 是数据作者自身的 50 维汇总口径，与 4.csv 同构（规格 §1.2 说法实测成立）。
- **Acetaldehyde 缺席实锤**：卡上乙醛两行（Q45/AG45）在 summary 50 列中无对应列——卡 52 维 − 乙醛 2 = summary/4.csv 50 维。
- 跨表公式样例（原文照录 3 条）：
  1. `B2 = beer_1!$Q$7`（A_malt_all ← 卡 1 左块 Malt 强度显示格）
  2. `AZ2 = beer_1!$S$93`（comments ← 卡 1 评语合并区锚点格）
  3. `AX2 = beer_1!$AG$76`（barnyard 列 ← 见下，模板错线）
- 全部 600 个维度公式格（50 维 × 12 行）缓存值均为 0；comments 列缓存为空。

## 四、barnyard 错线实测结论（规格断言复核）

- 规格 §1.2 称"summary 模板 barnyard 公式错线：指向 $AG$76，应为 $AG$90"。**实测确认**：
  - barnyard 列（AX，表头 AX1=`barnyard`）12 行公式全部为 `=beer_n!$AG$76`；
  - 而 $AG$76 是右块 **Stale hops** 的显示格（R75 标签 `Stale hops (cheesy, roquefort)`，刻度行 77）——与 stale_hops 列（AR，`=beer_n!$AG$76`）完全同源；
  - barnyard 的真实卡格是 **$AG$90**（R89 标签 `Barnyard/horsey`，刻度行 91），模板未引用。
- 后果：若直接读 summary，barnyard 列值 = stale_hops 值（重复），barnyard 真值丢失。**q1_card_delivery 一律按卡的 Q/AG 显示格直读（本文件 §2.4 行号表），禁用 summary 列作维度真值**；summary 仅作结构对照。

## 五、卡 52 维 → 4.csv 规范名归一规则

产出机读表：`流水线\data_derived\中间档\3xlsx_52维映射.csv`（52 行 = 强度 28 + 子项 24；列：块,行号,标签原文,归一维度名,行类型,显示格列）。规则：

1. **§1.5 官方变体规则**：`A_ester_fruity/F_ester_fruity → A_esters_fruity/F_esters_fruity`（卡子项 `Sweet, fruity, apples`，summary 表头即变体拼法）；`4vg → X4vg`。
2. **套头/子项命名**：块前缀 A_/F_ + 节名/子项官方代码（与 summary 表头、4.csv 列名一致）：grain/bread/cara/burn、citrus/tropical/noble/woody、ethac/isoaa/flower/fruity、*_all。
3. **单维行**：按 summary 表头=4.csv 名直取：body、bitternes（4.csv 原样拼写，非 bitterness）、co2、aftertaste、alcohol、sweetness、acidity、dms、metallic、t2n、diacetyl、stale_hops、orange、coriander、clove、lactic、acetic、barnyard、overall。
4. **乙醛 2 行**：卡上有、4.csv 与 summary 均无对应列。映射表中记 `A_acetaldehyde`/`F_acetaldehyde`（工作命名，非 4.csv 列），行类型=强度。写卡时按卡原始行处理，不得强行并入 4.csv 任何列。
5. 非维度格 AG62（杂散公式）与 AG94（Comments 行杂散公式）不入 52 维表。

## 六、空白模板实锤（供 Q1 论证"无 0–6 序数真值"引用）

- 12 张卡除 S3（Beer# 1..12）外逐格一致（程序化全格比对，差异集为空）。
- 全部 648 个公式格（54 格 × 12 卡）缓存值 = 0；刻度标记格、Date/Name/Comments 数据格全部为空。
- 填充扫描：唯一填充为行 81–91 × B..AF 的统一浅灰（solid FFEEEEEE）模板底纹（Specialty 节装饰），330 格/卡；无任何品评涂色；全簿 0 条批注。
- 结论：3.xlsx 是未使用的协议模板，不含任何品评数据——0–6 序数真值在全数据集不存在（规格 §1.2 判断实测成立）。

## 七、开放问题

1. AG62 杂散格与行 63 左块刻度行的配对残缺：模板作者复制行块时的残留，无品评语义；不改卡、不引用。
2. summary comments 列指向 S93（合并区锚点）而非 AG94；两处"杂散"均建议下游仅按 Q/AG 行号表直读，绕开 summary。
3. 乙醛 A/F 两行的 z 值需从 4.csv 之外的口径补（4.csv 无此列）；q1_card_delivery 若要给乙醛行写卡，只能用化学轨（1.csv acetaldehyde + OAV），映射表已标注。

（来源：`附件\3.xlsx` 全部 13 sheet 逐格实测，openpyxl 3.1.5，2026-10-24；比对基准 `附件\4.csv` 表头、`解法2.0-全量规格-从零重跑.md` §1.2/§1.5。）
