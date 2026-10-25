# -*- coding: utf-8 -*-
"""figures 四模块共享私有助手（MOD-07 §三"公共约定"授权落位）。

职责：路径常量（优先 import common——契约 §2；B 包交付前以 __file__ 推导同值回退）、
Okabe-Ito 色板、300dpi 双出（PDF+PNG）、Microsoft YaHei 全局字体、契约 CSV 读写。
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

# ---- 路径常量（与契约 §2 逐字同值；common 交付后自动切换为其权威值） ----
_SRC = Path(__file__).resolve().parent          # <PIPE>\code\src
PIPE = _SRC.parents[1]                          # <PIPE>
ATT = PIPE.parent / "附件"
DERIVED = PIPE / "data_derived"
RESULTS = PIPE / "results"
FIGDATA = RESULTS / "figures_data"
FIG_DIR = PIPE / "论文" / "figures"

try:  # 契约 §2：common 为唯一公共依赖（B 包交付后生效；值与上方推导一致）
    from common import ATT as _ATT, PIPE as _PIPE, DERIVED as _DERIVED, \
        RESULTS as _RESULTS, FIGDATA as _FIGDATA  # type: ignore
    ATT, PIPE = Path(_ATT), Path(_PIPE)
    DERIVED, RESULTS, FIGDATA = Path(_DERIVED), Path(_RESULTS), Path(_FIGDATA)
except ImportError:
    pass

# ---- 预注册绘图参数（MOD-07 §六 逐字） ----
OKABE_ITO: list = ["#000000", "#E69F00", "#56B4E9", "#009E73",
                   "#F0E442", "#0072B2", "#D55E00", "#CC79A7"]
DPI = 300
FONT_FAMILY = "Microsoft YaHei"

plt.rcParams["font.family"] = [FONT_FAMILY]
plt.rcParams["font.sans-serif"] = [FONT_FAMILY]
plt.rcParams["axes.unicode_minus"] = False

# 15 图文件名登记（规格 §6.3 图号 + MOD-07 §三 中文 slug；缺号 2/5/9 为规格原貌）
FIG_NAMES = {
    0: "fig0_技术路线",
    1: "fig1_量纲全景与检出限指纹",
    3: "fig3_三锚定标定路线",
    4: "fig4_层0性能对S3",
    6: "fig6_共表达网络",
    7: "fig7_Top3稳定性",
    8: "fig8_生成与迁移机制",
    10: "fig10_质量门与四件套",
    11: "fig11_真实风格谱对比",
    12: "fig12_迁移缺陷OAV对照",
    13: "fig13_V3结构对比散点",
    14: "fig14_断链OAV证据",
    15: "fig15_等级分布与OAV_ref敏感性",
    16: "fig16_表面效度热图",
    17: "fig17_逐维区间信息量",
}
FIG_IDS = list(FIG_NAMES)  # [0,1,3,4,6,7,8,10,11,12,13,14,15,16,17]


def fig_path(fig_id: int, ext: str = "png", out_dir=None) -> Path:
    return (Path(out_dir) if out_dir else FIG_DIR) / f"{FIG_NAMES[fig_id]}.{ext}"


def save_fig(fig, name: str, out_dir=None) -> None:
    """副作用：写 <out_dir>/<name>.pdf + <name>.png（300dpi）并关闭图。"""
    out = Path(out_dir) if out_dir else FIG_DIR
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.pdf", dpi=DPI, bbox_inches="tight")
    fig.savefig(out / f"{name}.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def read_contract(path) -> pd.DataFrame:
    """契约 CSV 读取（utf-8-sig）。"""
    return pd.read_csv(path, encoding="utf-8-sig")


def write_contract(df: pd.DataFrame, path) -> Path:
    """契约 CSV 写出（utf-8-sig、index=False）。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path
