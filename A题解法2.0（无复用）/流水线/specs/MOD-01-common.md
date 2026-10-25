# MOD-01 · common.py 模块规格（公共基座）

> 状态：ready-for-agent。D7 包：B。上位：规格 §1.3/§1.4/§1.5/§3.1/§3.4、契约 §2、裁定书 R01/R08/R30、裁定书 §四-2。

## 一、模块职责

唯一公共基座：路径常量、种子派生、白名单原始数据装载、量纲字典驱动特征空间（R01 口径）、官方/文献阈值装载与 OAV 序列（三档口径）、风格分组、感官维 roster、协议卡 52 维 roster。全部只读，无文件写副作用（允许进程内缓存）。其余 12 模块一律 import 本模块取公共事实，禁止重复实现。

## 二、函数级签名（契约 §2 逐字落位+行为细化）

```python
# 路径与常量（<SB>=沙箱根 C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用））
ATT: str      # <SB>\附件
PIPE: str     # <SB>\流水线
DERIVED: str  # PIPE\data_derived
RESULTS: str  # PIPE\results
FIGDATA: str  # PIPE\results\figures_data
ZEN: str      # <SB>\zenodo
MASTER_SEED: int = 42
ID_COLS: list[str] = ["beer", "beer_id", "tasting_category_fine"]
DERIVED_SUM: set[str] = {"esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"}
MUST_PASS_STYLES: list[str] = ["Tripel", "Kriek", "Lambic", "Pils/Lager"]

def seed_of(exp_id: int, sub: int = 0) -> int
    # 返回 42+1000*exp_id+sub。纯函数。随机一律 np.random.default_rng(seed_of(...))；禁 hash() 派生。

def load_raw() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]
    # -> (d1, d4, d5, d6, d7)：1.csv/4.csv/7.csv 原样读入（utf-8）；5.csv/6.csv index_col=0。
    # 副作用：进程内缓存（@lru_cache 或等价）；磁盘只读。

def load_dict() -> pd.DataFrame
    # -> 量纲字典（DERIVED\量纲字典-正式版.csv，列"列名"/"量纲类别"，234 行）。
    # 装入即断言：234 行；五类计数 {log10浓度:173, 原始浓度:48, 理化log10:6, 派生汇总:4, 标识符:3}（R30/F1）。

def load_thresholds() -> dict[str, tuple[float, str]]
    # -> {field_name_R: (threshold_mean, unit)}，源=data_derived\中间档\官方阈值表_8xlsx.csv
    # （列 field_name_R/threshold_mean/unit，8.xlsx Sensory thresholds 43 行有值的落档缓存）。
    # 断言：恰好 43 条、threshold_mean 全为有限正数。键=8.xlsx 侧 R 风格名（如 ethanol..v.v.）。

def load_lit_thresholds() -> tuple[dict[str, tuple[float, str]], float]
    # -> (lit, oav_ref)：lit[compound]=(threshold_value, 备注) 取 DERIVED\文献阈值表.csv 中"主值"行
    # （t2n 0.05 μg/L、eugenol 40、limonene 200；敏感性行不入主字典）；oav_ref=10.0
    # （读 DERIVED\OAV_ref锚点表.csv 校验，硬编码兜底 10.0）。

def feature_space(d1: pd.DataFrame | None = None, dd: pd.DataFrame | None = None)
    -> tuple[pd.DataFrame, pd.DataFrame]
    # -> (X_norm, X_conc)，均 250×231、列=1.csv 231 特征列原序、行=1.csv 原行序，无 NaN。
    # 规则（R01 逐字）：先在 1.csv 存储值空间做风格组内中位数插补（兜底全列中位数）；
    #   后变换——log10浓度/理化log10 列：Xn=原值、Xc=10^x；
    #   原始浓度/派生汇总列：Xc=插补后原值、Xn=log10(c+ε)，ε=0.5×该列插补后最小正值（0/负不计入亦不剔除）。
    # 断言：两表 shape==(250,231)；X_conc 全有限；标识符三列不在列集。

def oav_series(Xc: pd.DataFrame, col: str, thr_table: dict, lit: dict)
    -> tuple[pd.Series, str]
    # -> (OAV=浓度/阈值 250 行, 标注串)。档位：官方档1（thr_table 有该化合物）优先；
    #   缺则文献档2（lit，仅限规格点名的 t2n/eugenol/limonene 等）；再缺→KeyError 由调用方防（调用前必属其一）。
    # 单位对齐（裁定书 §四-2）：化合物阈值与浓度统一换算 μg/L（g/L×1e6、mg/L×1e3）；
    #   理化锚（bitterness IBU、ethanol %vol）用原生量纲比值。
    # 标注串逐值级：如 "官方档1(8.xlsx)" / "文献档2-a(t2n 0.05μg/L)"，聚合为该列唯一来源串+逐值异常标记。

def style_groups(d1: pd.DataFrame | None = None) -> dict[str, list[int]]
    # -> {tasting_category_fine 原值: [0 基行号]}，22 键。风格名原样（"Pils/Lager" 斜杠）。

def sensory_dims(d4: pd.DataFrame | None = None) -> list[str]
    # -> 4.csv 除 ID_COLS 外 50 维列名（原序），断言 len==50；缓存。

def protocol_card_dims() -> dict
    # -> {"summary_dims": 50, "card_only": ["A_acetaldehyde", "F_acetaldehyde"],
    #     "card_dims": [52 个归一名]}。源=data_derived\中间档\3xlsx_52维映射.csv（52 行）。
    # 归一规则（§1.5）：A_/F_ester_fruity→A_/F_esters_fruity、4vg→X4vg；乙醛 2 行=card_only；
    # 断言：card_dims = sensory_dims() ∪ card_only（多重集相等）、52 行含强度 28+子项 24。
```

允许私有辅助函数（如 `normalize_dim_name`、单位换算表），不得外泄为公共名。

## 三、输入文件（精确路径）

| 文件 | 用途 |
|---|---|
| `附件\1.csv / 4.csv / 5.csv / 6.csv / 7.csv` | load_raw |
| `附件\8.xlsx`（仅 Sensory thresholds 表） | 官方阈值（经中间档缓存，直读仅限核验） |
| `流水线\data_derived\量纲字典-正式版.csv` | load_dict / feature_space |
| `流水线\data_derived\中间档\官方阈值表_8xlsx.csv` | load_thresholds（43 行） |
| `流水线\data_derived\文献阈值表.csv`、`OAV_ref锚点表.csv` | load_lit_thresholds |
| `流水线\data_derived\中间档\3xlsx_52维映射.csv` | protocol_card_dims |

## 四、输出

无磁盘输出。进程内缓存不算输出。

## 五、预注册参数逐字表

| 参数 | 值 | 出处 |
|---|---|---|
| MASTER_SEED | 42 | 规格 §1.5 |
| seed_of 公式 | 42+1000×exp_id+sub | 契约 §2 / 裁定书 §六 |
| 插补时机 | 先插补（1.csv 存储值空间、风格组内中位数、兜底全列中位数）后变换 | R01 |
| ε | 0.5×min(该列插补后正值)；0/负不计入亦不剔除 | R01 / 规格 §3.1 |
| 量纲类别枚举 | log10浓度/原始浓度/理化log10/派生汇总/标识符 | 契约 §3 / GLOSSARY §3.2 |
| kcalperc 归档 | log10浓度（字典落档为准；理化六列名单以字典为准） | R30 / 裁定书 §四-5 |
| 官方阈值源 | 8.xlsx Sensory thresholds threshold_mean 43 行有值 | 规格 §1.5 |
| linalool 单位 | 0.027285 mg/L（8.xlsx 实测值与实测单位；OAV 时换算 μg/L） | 裁定书 §四-2 |
| OAV_ref 主锚 | 10.0；敏感性 [10,100] | 规格 §1.5 / R29 |
| 风格随机化键 | 风格在 1.csv 风格列 sorted(unique()) 的 0 基序号 | 裁定书 §六 / 开工 §五 |
| MUST_PASS_STYLES | Tripel/Kriek/Lambic/Pils/Lager（斜杠原值） | 契约 §2 / GLOSSARY 冲突 1 |

## 六、测试 seam（D7 先写）

| seam | 抓得住什么 | 漏掉什么 |
|---|---|---|
| S-1 `seed_of` 纯函数值（(1,0)=1042、(22,0)=22042、(31,7)=31049） | 种子公式回归 | rng 消费次序（在 MOD-02/05/06 测） |
| S-2 `feature_space` 用 5 行合成 d1（含负值/0/缺失/三量纲类）断言 Xn/Xc 逐值与 ε 规则、无 NaN、形状 | R01 全部口径、插补兜底顺序 | 真实 231 列的类别正确性（靠 load_dict 断言+真实数据 smoke） |
| S-3 `load_dict/load_thresholds/protocol_card_dims` 真实档断言（234/43/52、五类计数、card_dims=50+2） | 落档件 schema 漂移 | 字典内容本身的正确性（M3/D5 已审，不在 D7 责） |
| S-4 `oav_series` 合成：官方在位→档1；官方缺→档2；mg/L↔μg/L 换算；标注串 | 三档优先序与单位对齐 | 真实阈值全表核对（在 MOD-02 锚定测试连带） |
| S-5 `sensory_dims/style_groups` 真实档（50 维、22 键、"Pils/Lager" 拼写） | roster 与风格命名红线 | — |

测试库：`code\tests\test_common.py`，纯 pytest，红→绿。

## 七、边界与停机上报

- 任何白名单文件缺失/行列数不符（234/43/50/52/22）→ 立即抛错停机（属环境问题非数据问题）。
- `feature_space` 插补后仍含 NaN（全列中位数兜底后不可能，防御式断言）→ 停机。
- `3xlsx_52维映射.csv` 的 card_dims 与 sensory_dims 不闭合（50+2≠52）→ 停机上报（映射档损坏）。
- 中间档 `官方阈值表_8xlsx.csv` 缺失时可回退直读 8.xlsx 重建缓存并在日志声明（唯一允许的直读例外），重建结果不一致→停机。

## 八、实现自由度声明

- 缓存机制（lru_cache/手写 dict/模块级单例）自由；但同进程内对同一文件的重复读取必须命中缓存或幂等。
- ε/单位换算的实现形式（逐列 apply/向量化）自由；数值口径必须与 R01 逐字一致（浮点逐位等价不要求，相对偏差 <1e-12 视为一致）。
- `oav_series` 标注串的具体措辞自由（"官方档1/文献档2-a/2-b"字样必须出现），但须唯一可解析到档位。
- 允许为 Q2/Q3 增设小助手（如 origin 装载）放各自模块而非 common，避免 common 膨胀——公共性判据=≥2 模块使用。
