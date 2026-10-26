#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Draw the main-manuscript research route; does not fit or change any model.

Run with the native model environment: /usr/bin/python3 code/plot_main_v2.py
AI-assisted presentation: DeepSeek Harness, gpt-6.1-sol, 2026-10-24.
"""
from pathlib import Path
import json
import hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/manuscript_v2'


def draw_network():
    """Re-present frozen edges/communities with constant, non-supervised sizes."""
    import importlib.util
    import pandas as pd
    path = ROOT / 'code/q2_publication_figures.py'
    spec = importlib.util.spec_from_file_location('legacy_q2_presentation', str(path))
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    original = ROOT / 'output/q2'
    inputs = [original / name for name in ['network_nodes.csv', 'network_edges_compounds.csv',
                                           'run_manifest.json']]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    nodes = pd.read_csv(inputs[0], usecols=['feature', 'network_name', 'degree',
                                          'weighted_degree', 'community'])
    edges = pd.read_csv(inputs[1])
    manifest = json.loads(inputs[2].read_text(encoding='utf-8'))
    display_nodes = nodes.copy()
    display_nodes['top3_dimension_count'] = 0  # Visual size only; source table unchanged.
    legacy.OUT = OUT
    generated = []
    linked = nodes.loc[nodes['degree'].gt(0)].copy()
    groups = linked.groupby('community', sort=True).size().sort_values(ascending=False, kind='stable').index[:6]
    representatives = [linked.loc[linked['community'].eq(group)].sort_values(
        ['degree', 'weighted_degree', 'feature'], ascending=[False, False, True]).iloc[0]
        for group in groups]

    def save_uniform_network(fig, unused_stem):
        import re
        ax = fig.axes[0]
        for item in list(ax.texts):
            if isinstance(item, matplotlib.text.Annotation):
                item.remove()
        for item in list(fig.texts):
            if re.match(r'^[1-6]  ', item.get_text()):
                item.remove()
            elif 'size: Top-3 usage' in item.get_text():
                item.set_text('Color: community; equal node sizes; labels: X-only degree representatives.')
        offsets = ax.collections[0].get_offsets()
        assert len(offsets) == len(linked) == 69
        positions = dict(zip(linked['feature'], offsets))
        for i, row in enumerate(representatives):
            ax.annotate(str(i + 1), positions[row['feature']], xytext=(7, 7),
                        textcoords='offset points', fontsize=9, ha='center', va='center',
                        bbox=dict(boxstyle='circle,pad=.12', fc='white', ec='#333333', lw=.6),
                        arrowprops=dict(arrowstyle='-', color='#555555', lw=.5), zorder=4)
            fig.text(.075 + .49 * (i // 3), .182 - .040 * (i % 3),
                     '%d  %s' % (i + 1, row['network_name']), fontsize=9)
        for item in fig.findobj(matplotlib.text.Text):
            assert item.get_fontsize() >= 9
        for suffix in ['png', 'pdf']:
            dest = OUT / ('共表达结构.' + suffix)
            fig.savefig(dest, dpi=320, facecolor='white')
            generated.append(dest.name)
        plt.close(fig)

    legacy.write_formats = save_uniform_network
    legacy.network(display_nodes, edges, manifest)
    assert hashes == {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    return {'input_sha256': hashes, 'files': generated, 'nodes': len(nodes), 'edges': len(edges),
            'node_size': 'constant; no historical Top3 or target information used for size',
            'label_rule': 'highest-degree member in each of six largest non-isolated X-only communities; ties weighted degree then field name',
            'label_features': [str(row['feature']) for row in representatives],
            'layout': 'same frozen graph and community layout; presentation only'}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'Arial Unicode MS', 'axes.unicode_minus': False,
                         'pdf.fonttype': 42, 'font.size': 11})
    fig, ax = plt.subplots(figsize=(13.4, 7.5))
    fig.patch.set_facecolor('white')
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    dark, accent, soft = '#1C2C3C', '#325E80', '#F1F5F8'

    def box(x, y, w, h, title, text, fill=soft):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.008,rounding_size=0.012',
                                   linewidth=1.15, edgecolor=accent, facecolor=fill))
        ax.text(x + w / 2, y + h - 0.037, title, ha='center', va='top', color=dark,
                fontsize=18, weight='bold')
        ax.text(x + w / 2, y + h / 2 - 0.018, text, ha='center', va='center', color=dark,
                fontsize=16, linespacing=1.5)

    def arrow(start, end):
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle='-|>', mutation_scale=13,
                                     linewidth=1.1, color=accent, shrinkA=3, shrinkB=3))

    box(0.015, 0.66, 0.27, 0.25, '附件核验与来源对应',
        '250款 × 231特征，50响应\n唯一 beer 对齐\n同批公开表仅用于溯源')
    box(0.015, 0.26, 0.27, 0.28, '语义与评价门禁',
        '逐品评员处理后聚合的 Y\n变换、单位、未知公式分开\n沿用 split；训练内拟合')
    arrow((0.15, 0.66), (0.15, 0.54))

    methods = [
        (0.69, 'Q1 预测与校准', '5外折 × 3内折；六候选内选\nproper160 / cal40 独立校准'),
        (0.405, 'Q2 条件关联与稳定性', '217单分子；风格残差化\n分层重采样＋组/单列置换'),
        (0.12, 'Q3 生成与受限迁移', 'A生成 / B识别 / C真实留出\n同样本数距离；64候选/Pareto'),
    ]
    outputs = [
        ('响应预测与边际区间', '原始0—6保持 NA\n薄弱维度与OOD失败保留'),
        ('全部50维候选与频率', '共表达图＋共线替代组\n统计候选，不作因果清单'),
        ('三风格谱与11源迁移', '已观测化学端点不增；NA单列\n近中心不等于更真实或转换成功'),
    ]
    for (y, title, text), (otitle, otext) in zip(methods, outputs):
        box(0.36, y, 0.285, 0.22, title, text)
        box(0.715, y, 0.27, 0.22, otitle, otext, fill='#FAFAFA')
        arrow((0.285, 0.40), (0.36, y + 0.11))
        arrow((0.645, y + 0.11), (0.715, y + 0.11))

    ax.text(0.5, 0.038, '独立核算与保存重放贯穿三问；新批次、原始评分、盲品与酿造属于后续现实验证。',
            ha='center', va='center', color=dark, fontsize=14)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.99)
    for suffix in ['png', 'pdf']:
        fig.savefig(OUT / ('研究路线.' + suffix), dpi=260, facecolor='white', bbox_inches='tight')
    plt.close(fig)
    network = draw_network()
    report = {'scope': 'Presentation only; no experimental values or scientific outputs changed.',
              'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'files': ['研究路线.png', '研究路线.pdf'] + network['files'], 'network': network}
    (OUT / 'figure_checks.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
