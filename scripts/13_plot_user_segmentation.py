"""Generate charts from Stage 13 aggregate tables only."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import StrMethodFormatter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'assets/figures'
TEAL,BLUE,RED,GREEN,GRAY,INK = '#137e83','#3666bf','#be5b23','#098463','#738397','#19324b'
plt.rcParams.update({'text.color':INK,'axes.labelcolor':INK,'xtick.color':INK,'ytick.color':INK,
                     'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,
                     'axes.spines.bottom':False,'font.size':10})


def read(name):
    return pd.read_csv(ROOT/f'reports/tables/13_{name}.csv')


def canvas(title):
    fig,(l,r) = plt.subplots(1,2,figsize=(16,6.1),layout='constrained')
    fig.suptitle('13   /   '+title,weight='bold',fontsize=18,ha='left',x=.012)
    return fig,l,r


def save(fig,name,note):
    fig.supxlabel(note,fontsize=10,color='#536879')
    fig.savefig(OUT/f'13_{name}.png',dpi=155,bbox_inches='tight',pad_inches=.23)
    plt.close(fig)


def bars(ax,d,key,col,title,c,mode):
    ax.set_title(title,loc='left',weight='bold',pad=12)
    z = d.dropna(subset=[col]).iloc[::-1]
    if z.empty:
        ax.text(.5,.5,'No eligible observations',ha='center',transform=ax.transAxes)
        ax.axis('off')
        return
    vals = z[col].astype(float)
    fmt = {'pct':'{:,.2f}%','count':'{:,.0f}','mean':'{:,.2f}'}[mode]
    rect = ax.barh(range(len(z)),vals,color=c,height=.56)
    ax.set_yticks(range(len(z)),z[key].astype(str))
    ax.bar_label(rect,labels=[fmt.format(n) for n in vals],padding=4)
    ax.set_xlim(0,max(vals.max()*1.34,.01))
    ax.xaxis.set_major_formatter(StrMethodFormatter('{x:,.2f}' if vals.max()<10 else '{x:,.0f}'))
    ax.grid(axis='x',color='#dfe6ea')
    ax.tick_params(length=0,pad=6)
    ax.set_axisbelow(True)


def pair(name,title,d,key,left,right,note):
    fig,l,r = canvas(title)
    bars(l,d,key,*left)
    bars(r,d,key,*right)
    save(fig,name,note)


def main():
    v = read('validation')
    if v.empty or not v.status.eq('PASS').all():
        raise ValueError('Run the analysis and resolve validation failures first.')
    OUT.mkdir(exist_ok=True,parents=True)
    s = read('segments')
    users = ('users','Historical users',TEAL,'count')
    rate = ('purchase_pct','February buyers (%)',BLUE,'pct')
    pair('segments','Who returned in February?',s,'segment',users,
         ('return_pct','Any February activity (%)',BLUE,'pct'),
         'Segments use October 2019 through January 2020. Inactive users remain in the denominator. High-value buyers take precedence.')
    pair('engagement','Engagement before February',s,'segment',
         ('active_days_per_user','Active days per user',TEAL,'mean'),
         ('sessions_per_user','Eligible sessions per user',BLUE,'mean'),
         'Historical averages include every profile. Users without a valid session can still have eligible activity.')
    e = read('engagement').set_index('engagement').reindex(['1','2-3','4-7','8+']).reset_index()
    pair('active_days','February outcomes by prior active days',e,'engagement',
         ('return_pct','Return rate (%)',TEAL,'pct'),rate,
         'Each row groups users by the number of active UTC dates in the profile period. User history lengths can differ.')
    f = read('frequency')
    f['frequency'] = f.frequency.astype(str)
    f = f.set_index('frequency').reindex(['0','1','2','3-4','5+']).reset_index()
    pair('frequency','Purchase frequency and later buying',f,'frequency',users,rate,
         'Rows count distinct historical purchase days. The zero group measures first observed purchases among prior non-buyers.')
    d = read('intent')
    d['label'] = d.cart_recency+' / '+d.intensity
    d.loc[d.cart_recency.eq('No cart'), 'label'] = 'No prior cart'
    pair('intent','Prior non-buyers by cart recency and frequency',d,'label',users,rate,
         'Age is measured on February 1. Frequency counts distinct days with a cart addition. February purchases can concern any product.')
    x = read('value')
    x = x[x.value_band!='Non-buyer'].copy()
    total = x.recorded_value.sum()
    x['share'] = 100*x.recorded_value/total if total>0 else np.nan
    pair('value','Historical buyer value and February purchasing',x,'value_band',
         ('share','Share of recorded purchase value (%)',TEAL,'pct'),rate,
         'High value starts at the 90th percentile among buyers with complete positive value. Ties stay together. Recorded amounts can include repeated events.')
    pair('funnel','February same-product funnel',s,'segment',
         ('view_to_cart_pct','View to later cart (%)',TEAL,'pct'),
         ('conversion_pct','View to later cart to later purchase (%)',BLUE,'pct'),
         'Both rates use February viewed session-product units. Events must occur in strict order in February. Empty denominators are omitted.')
    pair('cart','February cart non-completion',s,'segment',
         ('incomplete','Carted units without a later purchase',RED,'count'),
         ('noncompletion_pct','Share of carted units (%)',TEAL,'pct'),
         'Any February cart qualifies. A purchase must follow it in the same session for the same product by month end. Later recovery remains possible.')
    rfm = read('rfm')
    fig,l,r = canvas('RFM   /   February buyer rates by purchase history')
    for ax,key,cols,title in [(l,'frequency',['1','2','3-4','5+'],'Purchase days'),
                              (r,'value_band',['Lower value','Middle value','High value','Zero value','Partial value'],'Recorded value group')]:
        z = rfm[rfm.recency_band!='No purchase'].copy()
        z[key] = z[key].astype(str)
        idx = ['01-30 days','31-60 days','61+ days']
        t = z.groupby(['recency_band',key])[['users','buyers']].sum()
        if t.empty:
            ax.text(.5,.5,'No historical buyers',ha='center')
            ax.axis('off')
            continue
        n = t.users.unstack().reindex(index=idx,columns=cols)
        p = 100*t.buyers.unstack().reindex_like(n)/n
        a = p.to_numpy()
        vmax = max(1,p.max().max()) if p.count().sum() else 1
        ax.imshow(a,cmap='BuGn',aspect='auto',vmin=0,vmax=vmax)
        for i,j in np.ndindex(a.shape):
            if np.isfinite(a[i,j]):
                ax.text(j,i,f'{a[i,j]:.2f}%\n({n.iloc[i,j]:,.0f})',ha='center',va='center',
                    color='white' if a[i,j]>.6*vmax else INK)
        ax.set_xticks(range(len(cols)),cols,rotation=14)
        ax.set_yticks(range(3),idx)
        ax.set_title(title,loc='left',weight='bold')
    save(fig,'rfm','Rows show days since the last historical purchase. Cells show February buyer rate and historical users. Shading scales independently by panel.')
    o = read('opportunity')
    fig,l,r = canvas('Customer opportunity matrix')
    colors = {'Investigate':RED,'Maintain':GREEN,'Test expansion':BLUE,'Monitor':GRAY}
    for ax,group in [(l,'Non-buyer'),(r,'Buyer')]:
        z = o[(o.audience==group)&o.gap_pp.notna()]
        ax.set_title('Prior '+group.lower()+'s',loc='left',weight='bold')
        if z.empty:
            ax.text(.5,.5,'Insufficient peer coverage',ha='center')
            ax.axis('off')
            continue
        for marker,row in zip("oDs^P",z.itertuples()):
            ax.scatter(row.users,row.gap_pp,s=105,marker=marker,color=colors[row.priority],
                       label=f'{row.segment} / {row.priority}')
        ax.set_xscale('log')
        ax.axhline(0,color=GRAY,ls='--',lw=1)
        ax.axvline(z.median_size.iloc[0],color=GRAY,ls='--',lw=1)
        ax.set(xlabel='Historical users (log scale)',ylabel='Buyer rate minus other groups (pp)')
        ax.legend(loc='upper center',bbox_to_anchor=(.5,-.17),frameon=False,fontsize=8)
        ax.margins(.18)
    save(fig,'opportunity','The vertical split is median group size. Each benchmark pools other segments with the same prior buyer status. Gaps are descriptive.')
    print('Saved ten PNG files in',OUT)


if __name__=='__main__':
    main()
