"""Generate Stage 12 charts from the validated tables."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'assets/figures'
OUT.mkdir(exist_ok=True,parents=True)
TEAL,BLUE,RED,INK = '#107e81','#3864be','#bd5924','#19324b'
plt.rcParams.update({'text.color':INK,'axes.labelcolor':INK,'xtick.color':INK,'ytick.color':INK,
                     'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,
                     'axes.spines.bottom':False,'font.size':10})


def read(name):
    return pd.read_csv(ROOT/f'reports/tables/12_{name}.csv')


def bars(ax,d,key,col,title,color=TEAL,unit='%',digits=2):
    ax.set_title(title,loc='left',weight='bold',pad=12)
    z = d.dropna(subset=[col]).iloc[::-1]
    if z.empty:
        ax.text(.5,.5,'No qualifying observations',ha='center',transform=ax.transAxes)
        ax.axis('off')
        return
    v = z[col].astype(float)
    rects = ax.barh(range(len(z)),v,height=.57,color=[color if n>=0 else RED for n in v])
    ax.set_yticks(range(len(z)),z[key].astype(str))
    ax.bar_label(rects,labels=[f'{n:,.{digits}f}{unit}' for n in v],padding=4)
    ax.margins(x=.35)
    ax.axvline(0,color='#879bab',lw=.8)
    ax.grid(axis='x',color='#e0e8ed')
    ax.set_axisbelow(True)
    ax.tick_params(length=0,pad=6)


def canvas(title):
    fig,(l,r) = plt.subplots(1,2,figsize=(15,5.6),layout='constrained')
    fig.suptitle('12   /   '+title,weight='bold',fontsize=18,ha='left',x=.012)
    return fig,l,r


def save(fig,name,note):
    fig.supxlabel(note,fontsize=10,color='#536879')
    fig.savefig(OUT/f'12_{name}.png',dpi=160,pad_inches=.25,bbox_inches='tight')
    plt.close(fig)


def main():
    v = read('validation')
    if v.empty or not v.status.eq('PASS').all():
        raise ValueError('Run the Stage 12 analysis first.')
    for file,title,key,left,right,note in [
        ('price_quality','First-view price coverage','quality','view_share_pct','conversion_pct',
         'Each unit represents a viewed product in one session. Only valid positive prices enter the price comparisons.'),
        ('price_bands','Conversion by first-view price','band','cart_pct','conversion_pct',
         'Price bands use source units. Differences can reflect the products and shoppers in each band.'),
        ('change_summary','Adjacent months for the same product','direction','cart_delta_pp','delta_pp',
         'At least 100 priced views in each month. Stable means less than 5% change in either direction. Weights use the smaller view count.'),
        ('matched_summary','Higher versus lower price in the same product and month','gap','cart_delta_pp','delta_pp',
         'Two most frequent prices with at least 30 views each and a gap of at least 5%. Differences are observational.'),
        ('support_sensitivity','Does the result depend on minimum traffic?','min_views','pairs','delta_pp',
         'Rows show minimum views per price. Increasing the threshold changes the set of product-month pairs.'),
        ('nov_feb_bridge','November 2019 to February 2020 by price movement','price_group','within_pp','contribution_pp',
         'All viewed units enter the total. Grouping by median price change describes associations. It cannot isolate a causal price effect.')]:
        labels = dict(view_share_pct='Share of viewed units',conversion_pct='View to purchase via cart',
                      cart_pct='View to cart',cart_delta_pp='Change in view to cart',delta_pp='Change in conversion',
                      pairs='Matched product-month pairs',within_pp='Within-product contribution',contribution_pp='Total contribution')
        d = read(file)
        if key=='gap':
            d = d.set_index(key).reindex(['5 to <10%','10 to <20%','20%+']).reset_index()
        fig,l,r = canvas(title)
        for ax,col,c in [(l,left,TEAL),(r,right,BLUE)]:
            bars(ax,d,key,col,labels[col],c,'%' if col.endswith('pct') else '' if col=='pairs' else ' pp',
                 0 if col=='pairs' else 2 if col.endswith('pct') else 4)
        save(fig,file,note)
    d = read('band_decomposition')
    d['pair'] = d.low.astype(str)+' vs '+d.high.astype(str)
    d.loc[d.common_products==0,'within_pp'] = np.nan
    fig,l,r = canvas('Conversion gap by price band')
    bars(l,d,'pair','gap_pp','Observed gap',TEAL,' pp',3)
    bars(r,d,'pair','composition_pp','Product mix including exclusive products',BLUE,' pp',3)
    save(fig,'band_decomposition','Higher band minus lower band. The difference between the panels is the within-product contribution. Check overlap before interpreting it.')
    fig,l,r = canvas('How much traffic supports a same-product comparison?')
    d['overlap'] = d[['low_overlap_pct','high_overlap_pct']].min(axis=1)
    bars(l,d,'pair','overlap','Smaller of the two shared view percentages')
    bars(r,d,'pair','within_pp','Within-product contribution',BLUE,' pp',3)
    save(fig,'overlap','The right panel omits pairs with no shared products. Each contribution uses full-band weights.')
    d = read('monthly_bands')
    fig,l,r = canvas('Monthly conversion by price band')
    for ax,col,title in [(l,'cart_pct','View to cart (%)'),(r,'conversion_pct','View to purchase via cart (%)')]:
        ax.set_title(title,loc='left',weight='bold')
        for label in ['(0, 5]','(5, 10]','(10, 20]','(20, 50]','>50']:
            g = d[d.band==label].set_index('period')[col].reindex(sorted(d.period.unique()))
            if g.notna().any():
                ax.plot(g.index,g.values,marker='o',label=label)
        if ax.lines:
            ax.legend(frameon=False,ncol=2,fontsize=9)
        else:
            ax.text(.5,.5,'No priced views',ha='center')
        ax.grid(axis='y',color='#e0e8ed')
    save(fig,'monthly_bands','Month follows the first eligible event for the session-product unit in UTC. The price comes from its first view.')
    print('Saved nine PNG figures in',OUT)


if __name__=='__main__':
    main()
