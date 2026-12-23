"""Generate Stage 11 figures from validated reports."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
T, F = ROOT/'reports/tables', ROOT/'assets/figures'
F.mkdir(exist_ok=True,parents=True)
teal, blue, orange, green, gray = '#147f84','#3666bf','#c46123','#078560','#657890'
plt.rcParams.update({'text.color':'#193147','axes.labelcolor':'#40566b','axes.spines.top':False,
                     'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,
                     'xtick.color':'#40566b','ytick.color':'#40566b','font.size':10})


def read(name):
    return pd.read_csv(T/f'11_{name}.csv',dtype={'category':str,'brand':str},keep_default_na=False,na_values=[''])


def panels(title):
    fig, axes = plt.subplots(1,2,figsize=(17,6.6),layout='constrained')
    fig.suptitle('11   /   '+title,fontsize=19,weight='bold',x=.02,ha='left')
    for ax in axes:
        ax.set_axisbelow(True)
        ax.tick_params(length=0,pad=6)
    return fig, axes


def save(fig,name,note):
    fig.supxlabel(note,fontsize=10,color=gray)
    fig.savefig(F/f'11_{name}.png',dpi=155,bbox_inches='tight',pad_inches=.25)
    plt.close(fig)


def bars(ax,d,key,val,title,color,suffix='%',digits=2):
    ax.set_title(title,loc='left',pad=14,weight='bold')
    z = d.dropna(subset=[val]).sort_values(val,ascending=False).head(10).iloc[::-1]
    if z.empty:
        ax.text(.5,.5,'No qualifying groups',ha='center',transform=ax.transAxes)
        ax.axis('off')
        return
    rect = ax.barh(range(len(z)),z[val],color=color,height=.61)
    ax.set_yticks(range(len(z)),[str(i)[:28] for i in z[key]],fontsize=9)
    ax.bar_label(rect,labels=[f'{v:,.{digits}f}{suffix}' for v in z[val]],padding=5)
    ax.set_xlim(0,max(z[val].max()*1.34,.01))
    ax.grid(axis='x',color='#dfe6ea')


def main():
    v = read('validation')
    if v.empty or not v.status.eq('PASS').all():
        raise ValueError('Run the analysis and resolve validation failures first.')
    for k in ['category','brand']:
        a = read(k+'_performance')
        a = a[~a[k].isin(['[missing]','[conflict]'])]
        fig,(l,r) = panels(k.title()+' performance')
        bars(l,a,k,'purchase_events','Purchase events',teal,'',0)
        bars(r,a[a.view_units>=1000],k,'conversion_pct','Strict same-product conversion',blue)
        save(fig,k+'_performance','Each ranking excludes unresolved labels. Conversion pools same-product paths across at least 1,000 viewed session-product units per group.')
        fig,(l,r) = panels(k.title()+' cart outcomes')
        bars(l,a[a.cart_units>=100],k,'noncompletion_pct','No later same-session purchase',orange)
        bars(r,a[a.complete_7d_followup_units>=100],k,'recovery_7d_pct','Seven-day recovery',green)
        save(fig,k+'_cart','At least 100 carts on the left and 100 incomplete carts with full follow-up on the right. One purchase can match multiple earlier carts.')
        fig,(l,r) = panels('Monthly '+k+' performance')
        m = read('monthly_'+k)
        months = sorted(m.period.unique())
        for ax,col,title in [(l,'view_to_cart_pct','View to cart (%)'),(r,'conversion_pct','View to purchase via cart (%)')]:
            for label in a.nlargest(5,'view_units')[k]:
                y = m[m[k]==label].set_index('period')[col].reindex(months)
                ax.plot(months,y,marker='o',label=label)
            ax.set_title(title,loc='left',weight='bold')
            ax.grid(axis='y',color='#dfe6ea')
            if ax.lines:
                ax.legend(frameon=False,fontsize=8)
            else:
                ax.text(.5,.5,'No known groups',ha='center')
        save(fig,'monthly_'+k,'Top five known groups by viewed units over the full period. Month follows the first eligible session-product event in UTC.')
    fig,axes = panels('Concentration of purchase events')
    for ax,k in zip(axes,['category','brand']):
        d = read(k+'_pareto')
        ax.set_title(k.title(),loc='left',weight='bold')
        ax.plot([0,100],[0,100],ls='--',color=gray)
        if d.purchase_events.sum():
            ax.plot([0,*d.catalog_pct],[0,*d.cumulative_pct],lw=3,color=teal)
            t = d[d.first_80].iloc[-1]
            ax.scatter(t.catalog_pct,t.cumulative_pct,color=orange,zorder=3)
            msg = f'{int(t.position):,} of {len(d):,} groups reach 80%'
        else:
            msg = 'No known purchase events'
        ax.text(.96,.1,msg,transform=ax.transAxes,ha='right',weight='bold')
        ax.set(xlabel='Cumulative groups (%)',ylabel='Cumulative purchase events (%)')
    save(fig,'pareto','Ranked independently within known groups, including those with zero purchases. The dashed line represents equal event counts.')
    fig,(l,r) = panels('Category opportunity matrix')
    d = read('category_opportunity')
    l.set_title('Conversion gap by traffic',loc='left',weight='bold')
    if len(d):
        for label,c in zip(['Stars','High-traffic underperformers','Hidden gems','Low performers'],[green,orange,blue,gray]):
            z = d[d.segment==label]
            l.scatter(z.view_units,z.gap_pp,s=32,color=c,alpha=.72,label=f'{label} ({len(z)})')
        l.set_xscale('log')
        l.axvline(d.traffic_p75.iloc[0],ls='--',color=gray)
        l.axhline(0,ls='--',color=gray)
        l.legend(fontsize=8,frameon=False,loc='upper center',bbox_to_anchor=(.5,-.14),ncol=2)
    else:
        l.text(.5,.5,'No qualifying categories',ha='center')
    l.set(xlabel='Benchmarkable viewed units',ylabel='Conversion minus peer rate (pp)')
    bars(r,d[d.additional_paths>0],'category','additional_paths','Additional paths at peer rates',orange,'',1)
    save(fig,'category_opportunity_matrix','Peers exclude the focal category within each price band. The scenario fixes traffic and includes only supported bands. Check coverage before prioritizing.')
    fig,(l,r) = panels('Brand coverage and purchase share')
    d = read('brand_sensitivity')
    bars(l,d,'scope','conversion_pct','Conversion by labeling coverage',teal)
    bars(r,read('brand_pareto'),'brand','purchase_share_pct','Share of all purchase events',blue)
    save(fig,'brand_coverage','Fully labeled products are a subset of known products. The right panel includes unresolved brands in the denominator.')
    s = read('mix_summary').iloc[0]
    fig,(l,r) = panels(f'Conversion change   /   {s.start} to {s.end}')
    vals = [s.mix_pp,s.within_pp,s.entry_pp,s.exit_pp,s.change_pp]
    for ax,labels,values,title in [(l,['Shared product mix','Within products','Entry','Exit','Total'],vals,
        f'{s.start_pct:.3f}% to {s.end_pct:.3f}%'),(r,None,None,'Largest category contributions')]:
        if labels is None:
            z = read('category_contributions')
            z = z.loc[z.change_pp.abs().nlargest(10).index].sort_values('change_pp')
            labels,values = z.category,z.change_pp
        bars2 = ax.barh(list(labels),values,color=[orange if i<0 else teal for i in values],height=.6)
        ax.bar_label(bars2,fmt='%+.4f',padding=4,fontsize=9)
        ax.axvline(0,color=gray,lw=1)
        ax.margins(x=.32)
        ax.ticklabel_format(axis='x', style='plain')
        ax.set_title(title,loc='left',weight='bold')
        ax.set_xlabel('Contribution to overall change (percentage points)')
    save(fig,'product_mix_decomposition','Midpoint decomposition for products viewed in both periods. Entry and exit refer to observed views. Category contributions include all four effects.')
    print('Saved 10 charts to', F)


if __name__ == '__main__':
    main()
