"""Render Stage 14 aggregate reports to PNG in the existing project style."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, StrMethodFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT/'reports/tables'
OUT = ROOT/'assets/figures'
TEAL, BLUE, ORANGE, GREEN, INK = '#137e83','#3666bf','#be5b23','#098463','#19324b'
MONTHS = ['2019-10','2019-11','2019-12','2020-01','2020-02']
COLORS = {'New':TEAL,'Returning':BLUE,'Returning / no prior purchase':ORANGE,
          'Returning / prior buyer':GREEN}
plt.rcParams.update({'text.color':INK,'axes.labelcolor':INK,'xtick.color':INK,'ytick.color':INK,
                     'axes.spines.top':False,'axes.spines.right':False,'font.size':11})


def read(name):
    return pd.read_csv(TABLES/f'14_{name}.csv')


def canvas(title):
    fig,axes = plt.subplots(1,2,figsize=(16,6.2),layout='constrained')
    fig.suptitle('14   /   '+title,fontsize=19,fontweight='bold',x=.012,ha='left')
    return fig,axes


def save(fig,name,note):
    fig.supxlabel(note,fontsize=10,color='#536879')
    fig.savefig(OUT/f'14_{name}.png',dpi=150,bbox_inches='tight',pad_inches=.25)
    plt.close(fig)


def style(ax,title,fmt):
    ax.set_title(title,loc='left',weight='bold',pad=12)
    ax.grid(axis='y',color='#dfe6ea')
    ax.set_axisbelow(True)
    if fmt=='pct':
        ax.yaxis.set_major_formatter(PercentFormatter(100))
    elif fmt=='count':
        ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    else:
        ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.2f}'))
    ax.set_xticks(range(len(MONTHS)),MONTHS)
    ax.tick_params(axis='x',length=0)


def lines(ax,df,key,metric,title,fmt='pct',groups=('New','Returning')):
    style(ax,title,fmt)
    for group in groups:
        y = df[df[key]==group].set_index('month').reindex(MONTHS)[metric]
        if y.notna().any():
            ax.plot(range(len(MONTHS)),y,marker='o',lw=2.5,color=COLORS[group],label=group)
    if any(line.get_label()[0]!='_' for line in ax.lines):
        ax.legend(loc='best',fontsize=9,frameon=False)
    ax.set_ylim(bottom=0)


def stacked(ax,df,metric,title,fmt,groups=('New','Returning'),key='user_type'):
    style(ax,title,fmt)
    base = np.zeros(len(MONTHS))
    for group in groups:
        v = df[df[key]==group].set_index('month').reindex(MONTHS)[metric].fillna(0).to_numpy()
        ax.bar(range(len(MONTHS)),v,bottom=base,label=group,color=COLORS[group],width=.62)
        base += v
    ax.legend(frameon=False,fontsize=9,loc='upper right')
    ax.set_ylim(0,max(base.max()*1.15,1))


def main():
    v=read('validation')
    if v.empty or not v.status.eq('PASS').all():
        raise ValueError('Resolve validation failures before plotting.')
    OUT.mkdir(parents=True,exist_ok=True)
    m=read('monthly_users')
    h=read('buyer_history')
    fig,(a,b)=canvas('New and returning active users')
    stacked(a,m,'users','Active users','count')
    stacked(b,m,'users_share_pct','Share of active users','pct')
    save(fig,'population','First observed month defines new users. October is the initial observation window; earlier history is unavailable.')

    fig,(a,b)=canvas('Engagement by user type')
    lines(a,m,'user_type','active_days_per_user','Mean active dates per user','mean')
    lines(b,m,'user_type','sessions_per_user','Mean eligible sessions per user','mean')
    save(fig,'engagement','Denominators are active users. Sessions are distinct within each user and month; sessions without valid labels are excluded.')

    fig,(a,b)=canvas('Purchasing and purchase-event share')
    lines(a,m,'user_type','buyer_pct','Share of active users with a purchase')
    stacked(b,m,'purchase_events_share_pct','Share of purchase events','pct')
    save(fig,'purchases','Buyer rates include any purchase of any product. Purchase-event counts include recorded multiplicity.')

    fig,(a,b)=canvas('Recorded purchase value and coverage')
    stacked(a,m,'recorded_value_share_pct','Share of recorded purchase value','pct')
    lines(b,m,'user_type','value_coverage_pct','Purchase events with eligible recorded value')
    save(fig,'value','Recorded value sums eligible prices times event multiplicity. It can include repeated events and is not net revenue.')

    fig,(a,b)=canvas('First purchase and repeat buying')
    groups=('New','Returning / no prior purchase','Returning / prior buyer')
    lines(a,h,'buyer_history','buyer_pct','Monthly buyer rate',groups=groups)
    stacked(b,h,'buyers','Active buyers by prior history','count',groups=groups,key='buyer_history')
    save(fig,'buyer_history','Prior purchase means an observed purchase before the month begins. A new user may have purchased before the dataset starts.')

    fig,(a,b)=canvas('Same-product conversion funnel')
    lines(a,m,'user_type','view_to_cart_pct','View to later cart')
    lines(b,m,'user_type','conversion_pct','View to later cart to later purchase')
    save(fig,'funnel','Both rates use viewed user-session-product-month units. Events must occur in strict order in the same month.')

    fig,(a,b)=canvas('Cart outcomes')
    stacked(a,m,'incomplete','Carted units without a later purchase','count')
    lines(b,m,'user_type','noncompletion_pct','Share without a later purchase')
    save(fig,'cart','Counts use all carted session-product-month units. A later purchase must follow the cart in the same month and session.')

    fig,(a,b)=canvas('Return in the following calendar month')
    stacked(a,m,'next_month_returned','Users active in the following month','count')
    lines(b,m,'user_type','next_month_return_pct','Next-month return rate')
    # No February follow-up. Zero eligible is unavailable, not zero returns.
    a.set_xticks(range(4),MONTHS[:4]); a.set_xlim(-.5,3.5)
    b.set_xticks(range(4),MONTHS[:4]); b.set_xlim(-.5,3.5)
    save(fig,'retention','March is outside the dataset. Denominators include all active users in the base month, even if they never return.')

    d=read('decomposition')
    d=d[(d.start_month=='2019-11')&(d.end_month=='2020-02')&(d.user_type=='Combined')]
    fig,axes=canvas('November to February / conversion change')
    for ax,metric in zip(axes,['User buyer rate','Same-product conversion']):
        row=d[d.metric==metric]
        ax.set_title(metric,loc='left',weight='bold',pad=12)
        ax.axvline(0,color=INK,lw=.9)
        ax.set_xlabel('Contribution (percentage points)')
        if row.empty or not row.iloc[0].supported:
            ax.text(.5,.5,'Insufficient shared denominator',ha='center',transform=ax.transAxes)
            ax.set_yticks([])
            continue
        row=row.iloc[0]
        values=[row.observed_change_pp,row.mix_pp,row.within_pp]
        bars=ax.barh(['Observed change','User-type mix','Within user type'],values,
                     color=[GREEN if x>=0 else ORANGE for x in values])
        ax.invert_yaxis()
        ax.bar_label(bars,labels=[f'{x:+.4f} pp' for x in values],padding=4)
        limit=max(abs(np.array(values)).max()*1.5,.05)
        ax.set_xlim(-limit,limit)
        ax.grid(axis='x',color='#dfe6ea')
        ax.set_axisbelow(True)
        ax.set_title(f'{metric}\n{row.start_pct:.3f}% to {row.end_pct:.3f}%',loc='left',weight='bold')
    save(fig,'decomposition','Midpoint decomposition uses active-user weights for buyer rates and viewed-unit weights for strict conversion. Gaps are descriptive.')
    print('9 Stage 14 PNG figures saved.')


if __name__=='__main__':
    main()
