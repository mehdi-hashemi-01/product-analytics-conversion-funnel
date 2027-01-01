"""Stage 16: plot aggregate CSV reports (PNG only)."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT/"reports"/"tables"
FIGURES = ROOT/"assets"/"figures"
TEAL, BLUE, ORANGE, GRAY = "#147D82", "#3562B6", "#B85923", "#677784"
INK = "#193247"
plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":11,
                     "axes.labelcolor":INK, "text.color":INK, "xtick.color":INK,
                     "ytick.color":INK, "axes.edgecolor":"#9AABB7",
                     "axes.spines.top":False, "axes.spines.right":False,
                     "axes.axisbelow":True, "figure.facecolor":"white"})


def read(tables, name):
    return pd.read_csv(tables/f"16_{name}.csv", encoding="utf-8-sig")


def twin(title, left, right, note, figsize=(18,7.2)):
    fig, axes = plt.subplots(1,2,figsize=figsize)
    fig.suptitle("16   /   "+title, x=.025, y=.98, ha="left",
                 fontsize=23, fontweight="bold")
    for ax, name in zip(axes, [left,right]):
        ax.set_title(name, loc="left", fontsize=15, fontweight="bold", pad=10)
        ax.grid(axis="x", alpha=.22)
    fig.text(.5,.025,note,ha="center",fontsize=10,color=GRAY)
    return fig, axes


def save(fig, path):
    fig.tight_layout(rect=(.01,.065,.99,.91),w_pad=3)
    fig.savefig(path,dpi=135,bbox_inches="tight",facecolor="white",pad_inches=.18)
    plt.close(fig)


def fmt_value(x):
    return f"{x:,.2f}"


def horizontal(ax, categories, values, color=TEAL, fmt=fmt_value):
    labels=list(categories)
    vals=np.asarray(values,dtype=float)
    y=np.arange(len(labels))
    finite=np.isfinite(vals)
    ax.barh(y[finite], vals[finite], color=color, height=.58)
    ax.set_yticks(y,labels)
    ax.invert_yaxis()
    maxval=max(0,float(np.nanmax(vals))) if finite.any() else 0
    ax.set_xlim(0,maxval*1.25 if maxval>0 else 1)
    for i,v in enumerate(vals):
        ax.text((v if np.isfinite(v) else 0)+(.015*maxval if maxval>0 else .015),
                i,fmt(v) if np.isfinite(v) else "N/A",va="center",fontsize=10)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_:f"{x:,.0f}" if maxval>=20 else f"{x:.1f}"))


def line(ax, x, y, color=TEAL, label=None):
    ax.plot(x,y,marker="o",linewidth=2,color=color,label=label)
    ax.grid(axis="y", alpha=.24)
    ax.grid(axis="x",visible=False)
    ax.set_ylim(bottom=0)


def group_totals(frame, key, order):
    g=frame.groupby(key,observed=True)[["users","predicted_buyers","predicted_recorded_value"]].sum().reindex(order)
    g["predicted_value_per_user"]=g.predicted_recorded_value/g.users
    g["predicted_buyer_rate_pct"]=100*g.predicted_buyers/g.users
    return g


def plot_all(tables, figures):
    tables,figures=Path(tables),Path(figures)
    figures.mkdir(parents=True,exist_ok=True)
    validation=read(tables,"validation")
    if validation.empty or not validation.status.eq("PASS").all():
        raise RuntimeError("Stage 16 validation must pass before plotting.")
    hist=read(tables,"historical_summary").iloc[0]
    monthly=read(tables,"monthly_value")
    frequency=read(tables,"purchase_frequency")
    # Keep frequency bands as labels even if CSV type inference changes.
    frequency["frequency_group"]=frequency.frequency_group.astype(str)
    segments=read(tables,"value_segments")
    concentration=read(tables,"value_concentration")
    support=read(tables,"snapshot_support")
    metrics=read(tables,"forecast_validation")
    score=read(tables,"future_value")
    opportunity=read(tables,"opportunity")
    holdout=read(tables,"holdout_groups")
    percent=lambda v:f"{v:.2f}%"
    count=lambda v:f"{v:,.0f}"

    f,a=twin("Historical customer value","Monthly recorded purchase value","Recorded value per monthly buyer",
             "Values reflect eligible purchase-event prices × event multiplicity, not verified revenue.")
    line(a[0],monthly.month,monthly.recorded_value)
    line(a[1],monthly.month,monthly.mean_value_per_buyer,BLUE)
    a[0].yaxis.set_major_formatter(FuncFormatter(lambda x,_:f"{x:,.0f}"))
    save(f,figures/"16_historical_value.png")

    f,a=twin("Purchase frequency","Buyers by distinct purchase days","Mean recorded value per buyer",
             "Purchase days are distinct UTC dates, not numbers of orders.")
    horizontal(a[0],frequency.frequency_group,frequency.buyers,TEAL,count)
    horizontal(a[1],frequency.frequency_group,frequency.mean_value_per_buyer,BLUE)
    save(f,figures/"16_purchase_frequency.png")

    f,a=twin("Average recorded purchase value","Value per eligible purchase event","Weighted purchase-event value coverage",
             "Each eligible event contributes its recorded price with multiplicity; unavailable denominators are omitted.")
    line(a[0],monthly.month,monthly.mean_value_per_priced_event,TEAL)
    line(a[1],monthly.month,monthly.value_coverage_pct,BLUE)
    a[1].set_ylim(0,105)
    a[1].yaxis.set_major_formatter(FuncFormatter(lambda v,_:f"{v:.0f}%"))
    save(f,figures/"16_average_value.png")

    f,a=twin("Customer value segmentation","Observed buyers","Share of recorded purchase value",
             "P50/P90 from complete positive-value buyers; partial, no eligible and zero-value buyers remain separate.")
    horizontal(a[0],segments.value_group,segments.buyers,TEAL,count)
    horizontal(a[1],segments.value_group,segments.value_share_pct,BLUE,percent)
    save(f,figures/"16_value_segments.png")

    f,a=twin("Customer value concentration","Cumulative share of recorded value (%)","Selected top buyer groups",
             "All observed buyers ranked by recorded value, including incomplete recorded amounts; ties have equal amounts.")
    line(a[0],concentration.actual_buyer_share_pct,concentration.value_share_pct)
    a[0].plot([0,100],[0,100],color=GRAY,linestyle="--",label="Equal distribution")
    a[0].set_xlim(0,100); a[0].set_ylim(0,105)
    a[0].set_xlabel("Top share of buyers (%)")
    a[0].legend(frameon=False)
    selected=concentration[concentration.top_pct.isin([1,5,10,20,50])]
    horizontal(a[1],[f"Top {v}%" for v in selected.top_pct],selected.value_share_pct,ORANGE,percent)
    save(f,figures/"16_value_concentration.png")

    f,a=twin("Chronological holdout / 1–28 February","Mean recorded value per eligible user","Mean absolute error (lower is better)",
             "Training outcomes from December and January only. The global baseline uses the same training population.")
    observed=metrics.mean_actual_value.iloc[0]
    horizontal(a[0],["Actual","Segment model","Global baseline"],
               [observed,*metrics.mean_predicted_value],TEAL)
    horizontal(a[1],metrics.model,metrics.mae,BLUE)
    save(f,figures/"16_forecast_validation.png")

    # Show observed calibration by actual value bands in holdout; weighted counts.
    holdout_value=holdout.groupby("value_group",observed=True).agg(
        users=("users","sum"),actual=("actual_recorded_value","sum"),
        predicted=("predicted_recorded_value","sum"))
    order=segments.value_group.tolist()
    holdout_value=holdout_value.reindex(order)
    f,a=twin("Holdout calibration by value group","Actual value per eligible user","Estimated value per eligible user",
             "Groups are fixed before February using trailing-60-day features; unavailable groups are not zero.")
    horizontal(a[0],order,holdout_value.actual/holdout_value.users,TEAL)
    horizontal(a[1],order,holdout_value.predicted/holdout_value.users,BLUE)
    save(f,figures/"16_holdout_calibration.png")

    recency=group_totals(score,"recency_group",["1–14","15–30","31–60"])
    f,a=twin("Estimated future customer value / 1–28 March","Expected buyer rate by recency","Expected recorded value per eligible user",
             "Forecast only: no March outcomes are available. Includes buyers with at least one purchase in the preceding 60 days.")
    horizontal(a[0],recency.index,recency.predicted_buyer_rate_pct,TEAL,percent)
    horizontal(a[1],recency.index,recency.predicted_value_per_user,BLUE)
    save(f,figures/"16_future_value.png")

    selected=opportunity[opportunity.scenario_extra_recorded_value.notna()].head(8)
    if selected.empty:
        selected=opportunity.head(8)
    labels=[f"{r.recency_group}d / {r.frequency_group} / {r.value_group}" for r in selected.itertuples()]
    f,a=twin("CLV opportunity / illustrative +1 pp buyer-rate scenario","Expected baseline recorded value","Additional recorded value under scenario",
             "Illustration only: assumes +1 percentage point and constant conditional value; not estimated campaign lift or profit.",
             figsize=(20,7.6))
    horizontal(a[0],labels,selected.predicted_recorded_value,TEAL,lambda v:f"{v:,.0f}")
    horizontal(a[1],labels,selected.scenario_extra_recorded_value,ORANGE)
    save(f,figures/"16_opportunity.png")

    print(f"Completed: 9 PNG figures in {figures}")


if __name__ == "__main__":
    plot_all(TABLES, FIGURES)
