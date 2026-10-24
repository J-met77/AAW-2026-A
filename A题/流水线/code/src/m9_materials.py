# -*- coding: utf-8 -*-
"""M9 材料包：三问全部产出的索引与摘要（L 层写作的一站式入口）。"""
import json, os, sys
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import common as C

OUT = C.PIPE + r"\材料包"


def main():
    os.makedirs(OUT, exist_ok=True)
    idx = []
    def add(path, desc, question):
        if os.path.exists(path):
            sz = os.path.getsize(path)
            idx.append(dict(question=question, file=os.path.relpath(path, C.PIPE), size_kb=round(sz / 1024, 1), desc=desc))
    for f, d in [
        (r"results\问题1_感官评分表.csv", "Q1 主交付：250×50 维三列组+附录 2 维"),
        (r"results\问题1_验证族.json", "Q1 层3 验证族 V1-V6 数字"),
        (r"results\问题2_Top3清单.csv", "Q2 主交付：50 维 Top-3"),
        (r"results\问题2_稳定性表.csv", "Q2 bootstrap 入选频率"),
        (r"results\问题2_方法间Jaccard.csv", "Q2 Jaccard 去共线前后两版"),
        (r"results\问题2_6csv复算对照.csv", "Q2 6.csv 逐单元格复算（第二复现证明）"),
        (r"results\问题2_负强对披露.csv", "Q2 负强对清单"),
        (r"results\问题2_论证层_维度Top3与origin.csv", "Q2 论证层：Top-3+origin+6.csv 覆盖"),
        (r"results\问题2_汇总.json", "Q2 汇总（社区/代表/Jaccard/MDI 对照）"),
        (r"results\问题2_复现证明_原始值口径.json", "Q2 Spearman 复现（原始值口径 max≈6.7e-16）"),
        (r"results\问题3_质量门覆盖.json", "Q3 22 风格质量门与 λ 清单"),
        (r"results\问题3_四件套评估.csv", "Q3 四件套（NN/MMD/KS/基准）"),
        (r"results\问题3_迁移结果.csv", "Q3 迁移主实验（含投影精修状态）"),
        (r"results\问题3_缺陷约束严格口径.csv", "Q3 缺陷 OAV 双侧对照（44/44）"),
        (r"results\问题3_生成画像.csv", "Q3 生成画像（等级+预测区间）"),
        (r"results\问题3_汇总.json", "Q3 汇总"),
        (r"results\V1_validation.json", "M7 验证族总表"),
        (r"results\figures_data\F1a_量纲全景.csv", "图1 数据"),
        (r"results\figures_data\F2_网络节点.csv", "图6 数据（Q2）"),
        (r"results\figures_data\F2_网络边.csv", "图6 数据（Q2）"),
        (r"results\figures_data\F3_稳定性频率.csv", "图7 数据（Q2）"),
        (r"results\figures_data\F3_Jaccard.csv", "图7 数据（Q2）"),
        (r"results\figures_data\F4_锚定分级表.csv", "Q1 锚定分级全表（含 μ/σ）"),
        (r"results\figures_data\S1_层0逐维性能对S3.csv", "图4 数据"),
        (r"results\figures_data\S2_区间信息量.csv", "图5 数据"),
        (r"specs\M4_model_spec.md", "冻结规格（S1-S30）"),
        (r"specs\M5_algorithm_spec.md", "算法规格"),
        (r"DG-B决议记录.md", "DG-B1 全部决议（001-009）"),
        (r"黑板.md", "状态机与口径定案"),
    ]:
        add(C.PIPE + "\\" + f, d, f.split("\\")[0].replace("results", "三问").replace("specs", "规格") if "问题" in f or "figures" in f else "文档")
    # 摘要数字卡
    card = {}
    v1 = json.load(open(C.PIPE + r"\results\问题1_验证族.json", encoding="utf-8"))
    card["Q1"] = {k: v1[k] for k in ["n_chem_anchor", "n_stat_anchor", "V2_等级翻转率", "V3_结构相关vs5csv", "V6_区间中位宽度", "V6_宽度≤2占比"]}
    s1p = pd.read_csv(C.PIPE + r"\results\figures_data\S1_层0逐维性能对S3.csv", encoding="utf-8-sig")
    card["Q1"]["层0"] = dict(enet=round(s1p["enet_r2"].mean(), 3), pls=round(s1p["pls_r2"].mean(), 3),
                             ridge=round(s1p["ridge_r2"].mean(), 3), paper_GB=round(s1p["paper_GB"].mean(), 3),
                             enet胜出维数=int((s1p["enet_r2"] > s1p["paper_GB"]).sum()))
    for q, f in [("Q2", "问题2_汇总.json"), ("Q3", "问题3_汇总.json")]:
        p = C.PIPE + r"\results" + "\\" + f
        if os.path.exists(p):
            card[q] = json.load(open(p, encoding="utf-8"))
    json.dump(card, open(OUT + r"\数字卡.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=float)
    pd.DataFrame(idx).to_csv(OUT + r"\材料索引.csv", index=False, encoding="utf-8-sig")
    print("M9 材料包:", len(idx), "项 →", OUT)


if __name__ == "__main__":
    main()
