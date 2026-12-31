"""Render validated Stage 15 summaries as PNG figures."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, StrMethodFormatter, MaxNLocator
from matplotlib.colors import PowerNorm
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT/'reports/tables'
OUT = ROOT/'assets/figures'
MONTHS = ['2019-10','2019-11','2019-12','2020-01','2020-02']
COLORS = ['#137e83','#3666bf','#be5b23','#098463','#8864b5']
INK = '#19324b'
plt.rcParams.update({'text.color':INK,'axes.labelcolor':INK,'xtick.color':INK,
                     'ytick.color':INK,'axes.spines.top':False,'axes.spines.right':False,
                     'font.size':11,'axes.titleweight':'bold'})


def read(name):
    return pd.read_csv(TABLES/f'15_{name}.csv')


def canvas(title):
    fig,axes = plt.subplots(1,2,figsize=(16,6.2),layout='constrained')
    fig.suptitle('15   /   '+title,fontsize=19,fontweight='bold',x=.012,ha='left')
    return fig,axes


def save(fig,name,note):
    fig.supxlabel(note,fontsize=10,color='#536879')
    fig.savefig(OUT/f'15_{name}.png',dpi=150,bbox_inches='tight',pad_inches=.25)
    plt.close(fig)


def heatmap(ax,df,value,title,x='age',den='cohort_users',daily=False):
    cols = [1,7,30] if daily else range(5)
    matrix = df.pivot(index='cohort',columns=x,values=value).reindex(index=MONTHS,columns=cols)
    support = df.pivot(index='cohort',columns=x,values=den).reindex(index=MONTHS,columns=cols)
    cmap = plt.get_cmap('GnBu').copy()
    cmap.set_bad('#edf0f3')
    masked = np.ma.masked_invalid(matrix.to_numpy(dtype=float))
    norm = PowerNorm(gamma=.65,vmin=0,vmax=100)
    ax.imshow(masked,cmap=cmap,norm=norm,aspect='auto')
    ax.set_xticks(range(len(cols)),[f'D{v}' if daily else f'M{v}' for v in cols])
    sizes = df.groupby('cohort').cohort_users.max().reindex(MONTHS,fill_value=0)
    ax.set_yticks(range(len(MONTHS)),[f'{m}  ({int(sizes[m]):,})' for m in MONTHS])
    ax.set_title(title,loc='left',pad=10)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_xticks(np.arange(-.5,len(cols),1),minor=True)
    ax.set_yticks(np.arange(-.5,len(MONTHS),1),minor=True)
    ax.grid(which='minor',color='white',linewidth=2)
    ax.tick_params(which='minor',length=0)
    for i in range(len(MONTHS)):
        for j in range(len(cols)):
            v = matrix.iloc[i,j]
            if np.isfinite(v):
                label = f'{v:.1f}%'
                if daily:
                    label += f'\n(n={int(support.iloc[i,j]):,})'
                ax.text(j,i,label,ha='center',va='center',fontsize=10,
                        color='white' if norm(v)>=.65 else INK)


def line_style(ax,title,pct=False,age=False):
    ax.set_title(title,loc='left',pad=10)
    ax.grid(axis='y',color='#dfe6ea')
    ax.set_axisbelow(True)
    ax.set_xticks(range(5),[f'M{i}' for i in range(5)] if age else MONTHS)
    ax.set_xlim(-.4,4.4)
    ax.yaxis.set_major_formatter(PercentFormatter(100) if pct else StrMethodFormatter('{x:,.2f}'))


def cohort_lines(ax,df,field,title,pct=False):
    line_style(ax,title,pct,age=True)
    for cohort,color in zip(MONTHS,COLORS):
        part = df[df.cohort==cohort]
        if part[field].notna().any():
            ax.plot(part.age,part[field],marker='o',lw=2,color=color,label=cohort)
    if ax.lines:
        ax.legend(frameon=False,fontsize=9)
    if pct:
        ax.set_ylim(0,105)
    else:
        ax.set_ylim(bottom=0)


def main():
    v = read('validation')
    if v.empty or not v.status.eq('PASS').all():
        raise ValueError('Resolve validation failures before plotting.')
    OUT.mkdir(parents=True,exist_ok=True)
    a,p,d,m,s,age = [read(x) for x in ['acquisition_cohorts','purchase_cohorts',
        'daily_retention','monthly_lifecycle','retention_by_buyer_status','age_summary']]

    fig,(l,r) = canvas('Activity cohorts')
    heatmap(l,a,'retention_pct','Active users / original cohort (%)')
    heatmap(r,a,'buyer_rate_pct','Buyers / original cohort (%)')
    save(fig,'activity_cohorts','Cohorts use first observed activity month. Blank cells have no observed follow-up or no cohort.')

    fig,(l,r) = canvas('Purchase cohorts')
    heatmap(l,p,'purchase_retention_pct','Purchased in the specified month (%)')
    heatmap(r,p,'cumulative_repeat_pct','Ever bought in a later month (%)')
    save(fig,'purchase_cohorts','M0 is the first observed purchase month. Repeat buying requires a later calendar month; same-month purchases are excluded from this definition.')

    fig,(l,r) = canvas('First observed purchase after acquisition')
    heatmap(l,a,'cumulative_first_buyer_pct','Cumulative first observed buyers (%)')
    cohort_lines(r,a,'cumulative_first_buyer_pct','Cumulative acquisition-to-buyer rate',True)
    save(fig,'first_purchase','Original cohort is the denominator, including users who never return. October may include earlier, unobserved customers.')

    for kind,name,title in [('Activity','daily_activity','Fixed-day activity retention'),
                            ('Purchase','daily_purchase','Fixed-day repeat purchasing')]:
        sub = d[d.cohort_type==kind]
        fig,(l,r) = canvas(title)
        heatmap(l,sub,'exact_day_pct','Activity on the exact day (%)' if kind=='Activity' else 'Purchase on the exact day (%)',
                x='horizon_days',den='eligible_users',daily=True)
        heatmap(r,sub,'within_window_pct','Returned within the window (%)' if kind=='Activity' else 'Bought on a later day within window (%)',
                x='horizon_days',den='eligible_users',daily=True)
        save(fig,name,'UTC dates, excluding the anchor date. n = users with complete follow-up; blank indicates no eligible denominator.')

    fig,(l,r) = canvas('Monthly lifecycle and reactivation')
    x = np.arange(len(MONTHS))
    base = np.zeros(len(MONTHS))
    for k,color,label in [('new_users',COLORS[0],'New'),('consecutive_users',COLORS[1],'Consecutive'),
                          ('reactivated_users',COLORS[2],'Reactivated')]:
        y = m[k].to_numpy()
        l.bar(x,y,bottom=base,label=label,color=color,width=.65)
        base += y
    line_style(l,'Active users by observed lifecycle')
    l.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    l.yaxis.set_major_locator(MaxNLocator(integer=True))
    l.set_ylim(0,max(base.max()*1.22,1))
    l.legend(frameon=False,fontsize=9,loc='upper right')
    line_style(r,'Returning share vs previous-month return rate',True)
    r.plot(x,m.returning_share_pct,marker='o',lw=2.3,color=COLORS[0],label='Share of current active users returning')
    r.plot(x,m.previous_month_return_pct,marker='o',lw=2.3,color=COLORS[1],label='Share of previous-month users back')
    r.set_ylim(bottom=0)
    r.legend(frameon=False,fontsize=9)
    save(fig,'lifecycle','Consecutive = also active in previous month; reactivated = earlier activity but not in previous month. October is the initial observation.')

    fig,(l,r) = canvas('Next-month return by current buyer status')
    line_style(l,'Returned next month / active group (%)',True)
    line_style(r,'Eligible users for following-month measurement')
    r.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    r.yaxis.set_major_locator(MaxNLocator(integer=True))
    for i,group in enumerate(['Buyer','Non-buyer']):
        sub = s[s.status==group].set_index('month').reindex(MONTHS)
        l.plot(x,sub.next_month_return_pct,marker='o',lw=2.3,color=COLORS[i],label=group)
        count = sub.eligible_users.where(sub.eligible_users>0)
        r.bar(x+(i-.5)*.32,count,width=.32,color=COLORS[i],label=group)
    l.set_ylim(bottom=0)
    r.set_ylim(bottom=0)
    l.legend(frameon=False,fontsize=9)
    r.legend(frameon=False,fontsize=9)
    save(fig,'buyer_status','Buyer status uses only the base month and any observed purchase. March is unavailable; February follow-up is omitted.')

    fig,(l,r) = canvas('Retention by cohort age and available support')
    line_style(l,'Weighted retention by age (%)',True,age=True)
    line_style(r,'Original users in observable cohorts',age=True)
    r.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    r.yaxis.set_major_locator(MaxNLocator(integer=True))
    for i,kind in enumerate(['Activity','Purchase']):
        sub = age[age.cohort_type==kind]
        l.plot(sub.age,sub.retention_pct,marker='o',lw=2.3,color=COLORS[i],label=kind)
        r.plot(sub.age,sub.cohort_users,marker='o',lw=2.3,color=COLORS[i],label=kind)
    l.set_ylim(0,105)
    r.set_ylim(bottom=0)
    l.legend(frameon=False,fontsize=9)
    r.legend(frameon=False,fontsize=9)
    save(fig,'age_summary','Rates pool people across observable cohorts at each age. The eligible cohort mix changes with age; this is not a single fixed-cohort survival curve.')

    fig,(l,r) = canvas('Cumulative recorded purchase value')
    cohort_lines(l,a,'cumulative_value_per_acquired_user','Recorded value / acquired user')
    cohort_lines(r,p,'cumulative_value_per_buyer_cohort_user','Recorded value / first-purchase cohort user')
    save(fig,'cohort_value','Only eligible recorded prices times event multiplicity. Recorded value is not verified revenue, margin, order value or predicted lifetime value.')

    print('9 PNG figures saved.',flush=True)


if __name__ == '__main__':
    main()
