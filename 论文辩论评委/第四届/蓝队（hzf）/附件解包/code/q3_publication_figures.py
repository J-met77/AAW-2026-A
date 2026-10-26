# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Publication-size Q3 figures, reading frozen CSVs only. Python 3.9.
No models are imported, trained, or run; no source data tables are modified.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parents[1] / 'output/q3'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'axes.titlesize': 11, 'axes.labelsize': 10,
                     'xtick.labelsize': 10, 'ytick.labelsize': 10,
                     'legend.fontsize': 9, 'pdf.fonttype': 42,
                     'svg.fonttype': 'none', 'axes.spines.top': False,
                     'axes.spines.right': False})


def save(fig, name):
    # Keep exact physical canvas size, not bbox_inches='tight' enlargement.
    for ext in ['png', 'pdf', 'svg']:
        fig.savefig(OUT / (name + '.' + ext), dpi=300)
    plt.close(fig)


def main():
    summary = pd.read_csv(OUT / 'generated_sensory_summary.csv')
    dimensions = ['A_malt_all', 'A_hops_all', 'A_esters_all', 'acidity',
                  'bitternes', 'sweetness', 'X4vg', 'diacetyl', 'dms',
                  'stale_hops', 't2n', 'lactic', 'acetic', 'barnyard',
                  'alcohol', 'body']
    labels = ['Malt aroma', 'Hop aroma', 'Ester aroma', 'Acidity', 'Bitterness',
              'Sweetness', '4VG', 'Diacetyl', 'DMS', 'Stale hops',
              'trans-2-nonenal', 'Lactic', 'Acetic', 'Barnyard', 'Alcohol', 'Body']
    values = summary.pivot(index='sensory_dimension', columns='style', values='mean').loc[
        dimensions, ['Tripel', 'Kriek', 'Lambic']]
    limit = max(.5, abs(values.to_numpy()).max())
    fig, ax = plt.subplots(figsize=(6.4, 5.0))
    fig.subplots_adjust(left=.28, right=.80, top=.88, bottom=.10)
    image = ax.imshow(values.to_numpy(), cmap='RdBu_r', vmin=-limit, vmax=limit,
                      aspect='auto', interpolation='nearest')
    ax.set_xticks(np.arange(3)); ax.set_xticklabels(values.columns)
    ax.set_yticks(np.arange(16)); ax.set_yticklabels(labels)
    ax.tick_params(axis='both', length=0, pad=6)
    fig.suptitle('Generated sensory fingerprints', y=.98, fontsize=11)
    # Subtitle is not allowed to imply an identifiable raw scoring scale.
    fig.text(.53, .925, 'Model predictions: standardized, not raw 0–6',
             ha='center', fontsize=9)
    cax = fig.add_axes([.84, .16, .025, .64])
    colorbar = fig.colorbar(image, cax=cax)
    colorbar.set_label('Predicted centered value', fontsize=9, labelpad=8)
    colorbar.ax.tick_params(labelsize=9)
    save(fig, 'sensory_fingerprints_publication')

    changes = pd.read_csv(OUT / 'transfer_sensory_changes.csv').set_index('dimension')
    picks = ['A_esters_all', 'acidity', 'sweetness', 'alcohol', 'body',
             'X4vg', 'diacetyl', 'dms', 'stale_hops', 't2n']
    short = ['Ester aroma', 'Acidity', 'Sweetness', 'Alcohol', 'Body',
             '4VG', 'Diacetyl', 'DMS', 'Stale hops', 'trans-2-nonenal']
    selected = changes.loc[picks]
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    fig.subplots_adjust(left=.25, right=.97, top=.80, bottom=.15)
    y = np.arange(len(picks))
    ax.barh(y-.18, selected.source_mean, .36, label='Source Pils/Lager', color='#d58600')
    ax.barh(y+.18, selected.transfer_mean, .36, label='Chemical-constrained transfer', color='#367ba5')
    ax.set_yticks(y); ax.set_yticklabels(short); ax.invert_yaxis()
    ax.axvline(0, color='gray', linewidth=.7)
    ax.set_xlabel('Model-predicted centered value (not raw 0–6)', fontsize=9)
    ax.legend(loc='lower center', bbox_to_anchor=(.50, 1.01), frameon=False, fontsize=9)
    fig.suptitle('Main transfer: mean sensory predictions', y=.96, fontsize=11)
    fig.text(.61, .035, 'Chemical nonincrease does not imply sensory-proxy monotonicity.',
             ha='center', fontsize=9)
    save(fig, 'transfer_sensory_publication')
    print('Created 2 publication figure sets; frozen tables and models unchanged.')


if __name__ == '__main__':
    main()
