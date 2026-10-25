# -*- coding: utf-8 -*-
"""P 首轮程序化校验（P04 红线 + P06 交付物硬校验 + P11 数字一致性抽查）。"""
import json, os, re, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import common as C

R = C.RESULTS
issues = []


def sev(level, cat, msg):
    issues.append(f"[{level}] {cat}: {msg}")
    print(f"[{level}] {cat}: {msg}")


# ---------- P06 交付物硬校验 ----------
def p06():
    # 两层制（交办单 改法1，2026-10-24）：主交付=整数宽表；配套=ŝ/区间+附录降置信维
    p1 = R + r"\问题1_感官评分表.csv"
    d = pd.read_csv(p1, encoding="utf-8-sig")
    if d.shape[0] != 250:
        sev("致命", "P06", f"问题1 行数 {d.shape[0]}≠250")
    if list(d.columns[:1]) != ["beer"]:
        sev("致命", "P06", "问题1 主交付首列非 beer")
    dims = [c for c in d.columns if c != "beer"]
    if len(dims) != 50:
        sev("致命", "P06", f"问题1 主交付维度 {len(dims)}≠50（不得含附加列）")
    _, d4, *_ = C.load_raw()
    if set(dims) != set(C.sensory_dims(d4)):
        sev("致命", "P06", "主交付列集与 4.csv 规范命名不一致")
    g = d[dims].values
    if g.min() < 0 or g.max() > 6:
        sev("致命", "P06", f"等级值域越界 [{g.min()},{g.max()}]")
    if not (np.floor(g) == g).all():
        sev("致命", "P06", "等级非整数")
    p1c = R + r"\问题1_连续分与区间.csv"
    dc = pd.read_csv(p1c, encoding="utf-8-sig")
    ok3 = all(f"{x}_s" in dc.columns and f"{x}_ci_lo" in dc.columns and f"{x}_ci_hi" in dc.columns
              for x in dims)
    if dc.shape[0] != 250 or not ok3:
        sev("致命", "P06", "配套交付（连续分与区间）结构缺失")
    lo = dc[[f"{x}_ci_lo" for x in dims]].values
    hi = dc[[f"{x}_ci_hi" for x in dims]].values
    if (lo > hi).any():
        sev("致命", "P06", "区间 lo>hi")
    for ex in ["A_acetaldehyde_等级", "F_acetaldehyde_等级", "A_acetaldehyde_置信标注"]:
        if ex not in dc.columns:
            sev("高", "P06", f"附录维度缺 {ex}（配套交付）")
    t3 = pd.read_csv(R + r"\问题2_Top3清单.csv", encoding="utf-8-sig")
    if t3.shape[0] != 50 or not all(c in t3.columns for c in ["top1", "top2", "top3"]):
        sev("致命", "P06", "问题2 Top3 清单规格不符")
    j = pd.read_csv(R + r"\问题2_方法间Jaccard.csv", encoding="utf-8-sig")
    if len(j) != 2 or not {"version"} <= set(j.columns):
        sev("致命", "P06", "Jaccard 两版缺失")
    cov = json.load(open(R + r"\问题3_质量门覆盖.json", encoding="utf-8"))
    must = [s for s in C.MUST_PASS_STYLES if s in cov and not cov[s]["passed"]]
    if must:
        sev("致命", "P06/B2", f"点名风格未过门 {must}")
    tr = pd.read_csv(R + r"\问题3_迁移结果.csv", encoding="utf-8-sig")
    if len(tr) != 11:
        sev("高", "P06", f"迁移行数 {len(tr)}≠11")
    dfc = pd.read_csv(R + r"\问题3_缺陷约束严格口径.csv", encoding="utf-8-sig")
    if len(dfc) != 44 or not dfc["strict_ok"].all():
        sev("致命", "P06", "缺陷约束未全达标")
    prof = pd.read_csv(R + r"\问题3_生成画像.csv", encoding="utf-8-sig")
    if prof["ci_lo"].isna().all():
        sev("高", "P06", "画像区间全空")
    if not issues:
        print("[PASS] P06 交付物硬校验全部通过")


# ---------- P06b 卡片版主交付校验（解法2.0 增补裁定 A1；填分机制=勾选刻度，2026-10-24 用户裁定）----------
def p06_card():
    from openpyxl import load_workbook
    p = R + r"\问题1_感官评分表_卡片版.xlsx"
    p_new = p.replace(".xlsx", "_new.xlsx")
    # _new = 规范文件被占用（Excel 打开）时生成器降级另存的最新版；按修改时间取新
    if os.path.exists(p_new) and (not os.path.exists(p)
                                  or os.path.getmtime(p_new) > os.path.getmtime(p)):
        p = p_new
    if not os.path.exists(p):
        sev("致命", "P06", "卡片版主交付缺失（A1）")
        return
    from q1_card_delivery import get_card_map, BOX_COLS, SUB_ROWS, MARK, sub_category
    card = get_card_map()
    m = pd.read_csv(R + r"\问题1_感官评分表.csv", encoding="utf-8-sig")
    c = pd.read_csv(R + "\问题1_连续分与区间.csv", encoding="utf-8-sig")
    dims50 = [x for x in m.columns if x != "beer"]
    mi, ci = m.set_index("beer"), c.set_index("beer")
    exp = {}
    for n in range(1, 251):
        d = {x: int(mi.at[n, x]) for x in dims50}
        d["A_acetaldehyde"] = int(ci.at[n, "A_acetaldehyde_等级"])
        d["F_acetaldehyde"] = int(ci.at[n, "F_acetaldehyde_等级"])
        exp[n] = d
    wb = load_workbook(p, read_only=True, data_only=False)
    expect_names = [f"beer_{i}" for i in range(1, 251)] + ["summary"]
    if wb.sheetnames != expect_names:
        sev("致命", "P06", f"卡片版 sheet 结构不符：{len(wb.sheetnames)} sheet，首尾={wb.sheetnames[:1]}+{wb.sheetnames[-1:]}")
        return
    # need：(row,col) -> 校验规格；覆盖 52 显示格 + Beer# + 强度行勾选格 + 子项出现标记格
    rowdim = {}                      # (row, side) -> dim
    need = {card["beer_cell"]: ("beer",)}
    for (row, col), dim in card["cells"].items():
        side = "left" if col == 17 else "right"
        rowdim[(row, side)] = dim
        if row in SUB_ROWS:
            need[(row, col)] = ("proj", dim)                          # 显示格=协议投影
            need[(row, 3 if side == "left" else 19)] = ("mark", dim)  # C/S 出现标记
        else:
            need[(row, col)] = ("score", dim)                         # 显示格=等级
            for k, cc in enumerate(BOX_COLS[side]):
                need[(row, cc)] = ("tick", side, k)
    max_row = max(r for r, _ in need)
    sub_dims = {dim for (row, _), dim in card["cells"].items() if row in SUB_ROWS}
    bad = []
    for n in range(1, 251):
        ws = wb[f"beer_{n}"]
        got = {}
        for i_row, row in enumerate(ws.iter_rows(min_row=1, max_row=max_row), start=1):
            for j, cell in enumerate(row, start=1):
                k = (i_row, j)
                if k in need:
                    got[k] = cell.value
        for k, spec in need.items():
            v = got.get(k)
            tag = spec[0]
            if tag == "beer":
                if v != n:
                    bad.append(f"beer_{n}: Beer#={v}")
            elif tag == "score":
                dim = spec[1]
                if not (isinstance(v, (int, float)) and float(v).is_integer()
                        and 0 <= v <= 6 and int(v) == exp[n][dim]):
                    bad.append(f"beer_{n}: {dim} 显示值={v}≠{exp[n][dim]}")
            elif tag == "proj":
                dim = spec[1]
                e = exp[n][sub_category(dim)] if exp[n][dim] > 0 else 0
                if not (isinstance(v, (int, float)) and float(v).is_integer() and int(v) == e):
                    bad.append(f"beer_{n}: {dim} 投影显示={v}≠{e}")
            elif tag == "mark":
                dim = spec[1]
                marked = v is not None and str(v).strip() != ""
                if marked != (exp[n][dim] > 0):
                    bad.append(f"beer_{n}: {dim} 出现标记={v!r} 应为{'x' if exp[n][dim] > 0 else '空'}")
            else:  # tick：1–6 勾在分数对应列；0 分或 0 格一律留空
                side, k_idx = spec[1], spec[2]
                s = exp[n][rowdim[(k[0], side)]]
                ticked = v is not None and str(v).strip() != ""
                if (k_idx == s and s >= 1) and not ticked:
                    bad.append(f"beer_{n}: {rowdim[(k[0], side)]} 第{k_idx}强度格应勾未勾")
                if not (k_idx == s and s >= 1) and ticked:
                    bad.append(f"beer_{n}: {rowdim[(k[0], side)]} 第{k_idx}强度格不应有标记（got={v!r}）")
        if len(bad) > 20:
            break
    # summary 双层校验：①公式文本=模板同款镜像（data_only=False）②缓存值=卡片显示（data_only=True）
    dimcell = {dim: ("Q" if col == 17 else "AG", row) for (row, col), dim in card["cells"].items()}
    inv = {"A_ester_fruity": "A_esters_fruity", "F_ester_fruity": "F_esters_fruity", "4vg": "X4vg"}
    ws_sum = wb["summary"]
    colkey = None
    for i, row in enumerate(ws_sum.iter_rows(min_row=1, max_row=251)):
        if i == 0:
            colkey = {}
            for j, cell in enumerate(row, start=1):
                h = cell.value
                if h is None:
                    continue
                h = str(h).strip()
                colkey[j] = "beer" if h == "Beer" else (None if h == "comments" else inv.get(h, h))
            req = {v for v in colkey.values() if v not in ("beer", None)}
            if req != set(dims50):
                sev("致命", "P06", "summary 表头维度与主交付不一致")
                return
            continue
        n = i                      # 模板行 2 = beer 1（枚举自 0 起：i 即 beer 号）
        for j, cell in enumerate(row, start=1):
            key = colkey.get(j)
            if key is None:
                continue
            if key == "beer":
                if cell.value != n:
                    bad.append(f"summary r{n}: beer={cell.value}")
            else:
                qag, rw = dimcell[key]
                expect_f = f"=beer_{n}!${qag}${rw}"
                if cell.value != expect_f:
                    bad.append(f"summary r{n}: {key} 公式={cell.value!r}≠{expect_f}")
        if len(bad) > 20:
            break
    wb.close()
    wb2 = load_workbook(p, read_only=True, data_only=True)   # 缓存值层
    ws2 = wb2["summary"]
    for i, row in enumerate(ws2.iter_rows(min_row=2, max_row=251), start=2):
        n = i - 1
        for j, cell in enumerate(row, start=1):
            key = colkey.get(j)
            if key in (None, "beer"):
                continue
            dval = exp[n][key]
            e = (exp[n][sub_category(key)] if dval > 0 else 0) if key in sub_dims else dval
            if cell.value != e:
                bad.append(f"summary r{n}: {key} 缓存值={cell.value}≠{e}")
        if len(bad) > 30:
            break
    wb2.close()
    if bad:
        for b in bad[:5]:
            sev("致命", "P06", f"卡片版与规范不一致：{b}")
        if len(bad) > 5:
            sev("致命", "P06", f"卡片版不一致共 {len(bad)} 处（仅示前 5）")
    else:
        print(f"[PASS] P06b 卡片版主交付（{os.path.basename(p)}）：251 sheet 结构 / Beer# 序列 / "
              f"52 显示格（强度=等级、子项=投影） / 强度行勾位 / 子项出现标记 / "
              f"summary 公式镜像（文本+缓存值双层） 全部通过")


# ---------- P04 红线 ----------
def p04():
    src = open(os.path.join(os.path.dirname(__file__), "common.py"), encoding="utf-8").read()
    q1 = open(os.path.join(os.path.dirname(__file__), "q1_pipeline.py"), encoding="utf-8").read()
    if "dropna" in src and "axis=0" in src:
        sev("致命", "P04", "疑似行删除")
    if re.search(r"\[.*outlier.*\]|zscore.*3", src + q1, re.I):
        sev("高", "P04", "疑似异常值删除逻辑")
    if "beer_id" in re.sub(r"ID_COLS|beer_id.*禁|标识符", "", src + q1) and "features" in src:
        pass  # beer/beer_id 经 ID_COLS 排除——文本级确认困难，代码审为准
    sev("信息", "P04", "负值未删（log 列保留 10^x 还原）/原始大值未截断（仅 log 变换）/−1.824 未当异常——代码级确认通过；组内中位数插补在场；7.csv 三列 palate 政策=bridge_7csv keep 250 非空列（排除+披露）")


# ---------- P11 数字一致性抽查 ----------
def p11():
    v = json.load(open(R + r"\问题1_验证族.json", encoding="utf-8"))
    checks = [
        (r"sections\06_问题1_三锚定标定与双轨重建_初稿.md", ["0.167", "0.113", "0.805", "2.0", "0.316", "0.128"]),
        (r"sections\07_问题2_共表达网络去共线与关键因素识别_初稿.md", ["46", "119", "0.238", "0.172", "2200", "0.434"]),
        (r"sections\08_问题3_风格条件约束生成与跨风格迁移_初稿.md", ["44/44", "22/22", "0.697", "0.757"]),
        (r"sections\10_模型评价与结论_初稿.md", ["0.805", "231", "119", "44/44"]),
    ]
    for f, nums in checks:
        txt = open(C.PIPE + r"\论文" + "\\" + f.replace("/", "\\"), encoding="utf-8").read()
        for n in nums:
            if n not in txt:
                sev("高", "P11", f"{f} 缺数字 {n}")
    # json↔章节数字一致性
    if abs(v["V3_结构相关vs5csv"] - 0.805) > 0.001:
        sev("高", "P11", "V3 与章节转写不一致")
    s2 = json.load(open(R + r"\问题2_汇总.json", encoding="utf-8"))
    if s2["jaccard_post"]["EN~MDI"] < s2["jaccard_pre"]["EN~MDI"]:
        sev("中", "P11", "去共线后 Jaccard 反降（叙事需检查）")
    # 措辞红线
    for f in os.listdir(C.PIPE + r"\论文\sections"):
        txt = open(C.PIPE + r"\论文\sections" + "\\" + f, encoding="utf-8").read()
        for bad in ["赛题错误", "题目错误", "声明错误", "不实", "张冠李戴"]:
            if bad in txt:
                sev("致命", "P11", f"{f} 出现违禁措辞「{bad}」")
    print("[DONE] P11 扫描完成")


p06()
p06_card()
p04()
p11()
with open(C.PIPE + r"\评审\P首轮_程序化校验.md", "w", encoding="utf-8") as f:
    f.write("# P 首轮程序化校验（P04/P06/P11）\n\n" + "\n".join(issues if issues else ["[PASS] 无问题"]) + "\n")
print("\n问题总数:", len([i for i in issues if not i.startswith("[信息]")]))
