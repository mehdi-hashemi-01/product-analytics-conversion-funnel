from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / 'reports' / 'tables'
FIGURE_DIR = ROOT / 'assets' / 'figures'
GRAINS = ['User', 'Session', 'Session-Product']
COLORS = ['#2563eb', '#268B91', '#059669']
SLATE = '#64748b'
ORANGE = '#D97706'


def save(fig, name, note):
    fig.text(0.5, 0.02, note, ha='center', color=SLATE, fontsize=10)
    fig.tight_layout(rect=(0, 0.06, 1, 0.94))
    fig.savefig(FIGURE_DIR / name, dpi=180, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(name)


def main():
    checks = pd.read_csv(REPORT_DIR/'07_validation.csv')
    if checks.empty or not checks.status.eq('PASS').all():
        raise ValueError('Run the validated funnel analysis first.')
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    summary = pd.read_csv(REPORT_DIR/'07_funnel_summary.csv').set_index('grain').loc[GRAINS]
    monthly = pd.read_csv(REPORT_DIR/'07_monthly_funnel.csv')
    paths = pd.read_csv(REPORT_DIR/'07_purchase_paths.csv').query("period == 'Overall'")
    plt.rcParams.update({'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.axisbelow': True, 'grid.alpha': .2, 'figure.facecolor': 'white'})

    fig, axes = plt.subplots(1, 3, figsize=(15, 5), sharex=True)
    fig.suptitle('Conversion funnel by analytical grain', fontsize=18, fontweight='bold')
    for ax, grain in zip(axes, GRAINS):
        row = summary.loc[grain]
        counts = row[['view_units','view_cart_units','full_funnel_units']].to_numpy(dtype=float)
        rates = counts/counts[0]*100 if counts[0] else np.full(3,np.nan)
        ax.barh(range(3), rates, color=COLORS)
        ax.set_yticks(range(3), ['View','View + Cart','View + Cart + Purchase'])
        ax.invert_yaxis()
        ax.set_title(grain, fontweight='bold')
        ax.set_xlim(0, 130)
        ax.set_xticks([0,25,50,75,100])
        ax.xaxis.set_major_formatter(PercentFormatter(100))
        ax.grid(axis='x')
        for i, (n, rate) in enumerate(zip(counts,rates)):
            if np.isfinite(rate):
                ax.text(rate+2, i, f'{n:,.0f}\n({rate:.1f}%)', va='center', fontsize=9)
    save(fig,'07_funnel_comparison.png','Nested event presence | Share of units entering the view stage; chronological order not required.')

    fig, axes = plt.subplots(1, 3, figsize=(15, 5), sharex=True)
    fig.suptitle('Monthly conversion funnel performance', fontsize=18, fontweight='bold')
    for ax, metric, title in zip(axes, ['view_to_cart_pct','cart_to_purchase_pct','overall_conversion_pct'],
                                  ['View to cart','Cart to purchase','Overall conversion']):
        for grain,color in zip(GRAINS,COLORS):
            rows=monthly[monthly.grain==grain].sort_values('period')
            ax.plot(rows.period, rows[metric], marker='o', label=grain, color=color)
        ax.set_title(title, fontweight='bold')
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_formatter(PercentFormatter(100))
        ax.tick_params(axis='x',rotation=35)
        ax.grid(axis='y')
    axes[0].legend(frameon=False, fontsize=9)
    save(fig,'07_monthly_conversion.png','User: event month | Session and session-product: first observed month of the respective unit.')

    fig, ax = plt.subplots(figsize=(11, 5))
    fig.suptitle('Purchase presence inside and outside the funnel', fontsize=18, fontweight='bold')
    labels = ['View + Cart + Purchase','View + Purchase (no cart)','Cart + Purchase (no view)','Purchase (no view or cart)']
    left = np.zeros(len(GRAINS))
    for label,color in zip(labels,['#059669','#2563eb','#D97706','#64748b']):
        values=paths[paths.purchase_path==label].set_index('grain').loc[GRAINS,'share_of_purchases_pct'].to_numpy()
        ax.barh(GRAINS,values,left=left,color=color,label=label)
        for i,(l,v) in enumerate(zip(left,values)):
            if np.isfinite(v) and v>=6:
                ax.text(l+v/2,i,f'{v:.1f}%',ha='center',va='center',color='white',fontsize=10)
        left += np.nan_to_num(values)
    ax.invert_yaxis()
    ax.set_xlim(0,100)
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.13),ncol=2,frameon=False,fontsize=9)
    save(fig,'07_purchase_paths.png','Mutually exclusive combinations among units with purchase events; not chronological paths.')

    fig, ax = plt.subplots(figsize=(10, 5))
    fig.suptitle('Where units leave the presence-based funnel', fontsize=18, fontweight='bold')
    y=np.arange(len(GRAINS))
    ax.barh(y-.18,summary.view_dropoff_pct,height=.33,color=SLATE,label='View to cart drop-off')
    ax.barh(y+.18,summary.cart_dropoff_pct,height=.33,color=ORANGE,label='Cart to purchase drop-off')
    ax.set_yticks(y,GRAINS)
    ax.invert_yaxis()
    ax.set_xlim(0,110)
    ax.set_xticks([0,20,40,60,80,100])
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.grid(axis='x')
    for offset,metric in [(-.18,'view_dropoff_pct'),(.18,'cart_dropoff_pct')]:
        for i,value in enumerate(summary[metric]):
            if np.isfinite(value):
                ax.text(value+1,i+offset,f'{value:.1f}%',va='center')
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.13),ncol=2,frameon=False)
    save(fig,'07_funnel_dropoff.png','Each drop-off rate uses the preceding funnel stage as its denominator.')


if __name__ == '__main__':
    main()
