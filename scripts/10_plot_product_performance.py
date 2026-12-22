"""Generate the nine Stage 10 PNG figures from validated aggregate reports."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, FuncFormatter, MaxNLocator
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
FIGURES = ROOT / "assets" / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)
INK, SLATE, TEAL, BLUE, ORANGE, GREEN = "#142D46", "#536A80", "#158187", "#3868C9", "#C45E23", "#088561"
PALE = "#DCE8EF"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                     "axes.labelcolor": SLATE, "axes.edgecolor": PALE, "xtick.color": SLATE,
                     "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlepad": 13, "axes.titlecolor": INK})


def read(name):
    return pd.read_csv(TABLES / f"10_{name}.csv", dtype={"product_id": str, "period": str},
                       keep_default_na=False, na_values=[""])


def compact(x, pos=None):
    if abs(x) >= 1e6:
        return f"{x/1e6:.2f}M"
    if abs(x) >= 1000:
        return f"{x/1000:.1f}K"
    return f"{x:g}"


def canvas(title, sub, panels=2, width=14):
    fig, axes = plt.subplots(1, panels, figsize=(width, 6.6), squeeze=False)
    fig.subplots_adjust(left=0.105, right=0.97, top=0.76, bottom=0.18, wspace=0.39)
    fig.text(0.045, 0.946, "10    /    PRODUCT PERFORMANCE", color=TEAL, weight="bold", fontsize=10)
    fig.text(0.045, 0.882, title, fontsize=19, weight="bold")
    fig.text(0.045, 0.832, sub, fontsize=10.5, color=SLATE)
    for ax in axes[0]:
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=6)
    return fig, axes[0]


def save(fig, name, note):
    fig.text(0.045, 0.038, note, color=SLATE, fontsize=9)
    fig.savefig(FIGURES / f"10_{name}.png", dpi=180, facecolor="white", bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)
    print("Saved 10_" + name + ".png")


def empty(ax, message="No eligible observations"):
    ax.set_axis_off()
    ax.text(0.5, 0.5, message, ha="center", va="center", transform=ax.transAxes, color=SLATE)


def ranked(ax, data, field, title, color, percent=False, include_zero=False):
    ax.set_title(title, loc="left")
    subset = data.dropna(subset=[field])
    if not include_zero:
        subset = subset[subset[field] > 0]
    top = subset.sort_values([field, "product_id"], ascending=[False, True]).head(10).iloc[::-1]
    if top.empty:
        empty(ax)
        return
    vals = top[field].to_numpy()
    pos = np.arange(len(top))
    ax.barh(pos, vals, height=0.63, color=color)
    ax.set_yticks(pos, top.product_id, fontsize=9)
    ax.set_xlim(0, max(1, vals.max()*1.28))
    ax.xaxis.set_major_locator(MaxNLocator(5))
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=1) if percent else FuncFormatter(compact))
    ax.grid(axis="x", color=PALE, alpha=0.7)
    for i, val in enumerate(vals):
        label = f"{val:.2f}%" if percent else (f"{val:,.1f}" if field == "potential_completions" else f"{val:,.0f}")
        ax.annotate(label, (val,i), xytext=(5,0), textcoords="offset points", va="center", fontsize=9)


def trend(ax, x, y, title, color):
    ax.set_title(title, loc="left")
    if not y.notna().any():
        empty(ax)
        return
    positions = np.arange(len(y))
    ax.plot(positions, y.to_numpy(), color=color, marker="o", markersize=7, lw=2.4)
    ax.set_xticks(positions, pd.to_datetime(x).strftime("%b %Y"), rotation=25, ha="right")
    ax.set_ylim(0, max(1, y.max()*1.23))
    ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=1))
    ax.grid(axis="y", color=PALE)
    for i, val in enumerate(y):
        if pd.notna(val):
            ax.annotate(f"{val:.2f}%", (i,val), xytext=(0,10), textcoords="offset points",
                        ha="center", fontsize=9, color=color)


v = read("validation")
if v.empty or v.check_name.duplicated().any() or not v.status.eq("PASS").all():
    raise ValueError("Run 10_analyze_product_performance.py successfully before plotting.")
products = read("product_performance")
summary = read("product_summary").iloc[0]
opp = read("product_opportunity")
pareto = read("product_pareto")
bands = read("product_price_analysis")
monthly = read("monthly_product_performance")
minimum = int(summary.min_views)
if len(products) != int(summary.products) or set(products.product_id) != set(opp.product_id):
    raise ValueError("Inconsistent report files. Rerun the Stage 10 analysis.")
popular = products[products.view_units >= minimum]

fig, ax = canvas("Which products attract the most attention?",
                 "Top products by reach and frequency. Each panel ranks products independently.")
ranked(ax[0], products, "total_views", "View events", TEAL)
ranked(ax[1], products, "unique_viewers", "Distinct viewers", BLUE)
save(fig,"top_viewed_products","Labels are product IDs. Event counts include repeated records. Each viewer counts once per product.")

fig, ax = canvas("Which products do shoppers buy most often?",
                 "Purchase event volume and the number of people buying a product measure different aspects of demand.")
ranked(ax[0], products, "purchase_events", "Purchase events", GREEN)
ranked(ax[1], products, "unique_buyers", "Distinct buyers", BLUE)
save(fig,"top_purchased_products","Purchase events include eligible session activity regardless of price. They do not identify separate orders.")

fig, ax = canvas("Same-product conversion", f"Strict event order within each session. The ranking requires at least {minimum:,} viewed sessions per product.")
ranked(ax[0], popular, "conversion_pct", "Highest conversion rates", GREEN, True, True)
ranked(ax[1], products, "strict_full_units", "Most completed paths, all products", TEAL)
save(fig,"product_conversion","Conversion uses viewed sessions for that product. Each completed path requires view, cart and purchase at strictly increasing timestamps.")

fig, ax = canvas("Where does the funnel lose the most volume?",
                 "The largest losses by product at each transition. Large counts can reflect higher traffic.")
ranked(ax[0], products, "view_dropoff_units", "Views without a later cart", BLUE)
ranked(ax[1], products, "cart_dropoff_units", "Ordered carts without a later purchase", ORANGE)
save(fig,"product_dropoff","Each bar counts session-product units. A later purchase must concern the same product and occur in the same session.")

fig, ax = canvas("Seven-day recovery after the session",
                 f"Only incomplete carts with a full week of coverage qualify. Rate rankings require at least {minimum:,} such cases.")
ranked(ax[0], products, "recovered_7d_units", "Most matches within seven days", TEAL)
ranked(ax[1], products[products.complete_7d_followup_units >= minimum], "recovery_7d_pct",
       "Highest recovery rates", GREEN, True, True)
save(fig,"product_recovery","The same user must purchase the same product after the original session ends. One purchase can match several earlier carts.")

fig, ax = canvas("Price and conversion",
                 "Products are grouped by their median eligible view price. Band rates pool all viewed sessions.")
p = popular[popular.median_price.notna()]
ax[0].set_title(f"Products with at least {minimum:,} viewed sessions", loc="left")
if p.empty:
    empty(ax[0])
else:
    ax[0].scatter(p.median_price, p.conversion_pct, s=18, color=TEAL, alpha=0.45, linewidths=0)
    ax[0].set_xscale("symlog", linthresh=1)
    ax[0].xaxis.set_major_formatter(FuncFormatter(compact))
    ax[0].set_xlabel("Median view price (log scale above 1)")
    ax[0].set_ylabel("Strict conversion")
    ax[0].yaxis.set_major_formatter(PercentFormatter(100))
    ax[0].set_ylim(bottom=0)
    ax[0].grid(color=PALE)
b = bands[bands.view_units > 0].copy()
b["product_id"] = b.price_band
ranked(ax[1], b, "conversion_pct", "Conversion by price band", BLUE, True, True)
save(fig,"price_vs_conversion","Prices use source units. Product mix, availability and shopper intent may differ across bands. The comparison does not estimate price elasticity.")

fig, (ax,) = canvas("How concentrated is purchase activity?",
                    "Products are ranked by purchase events, including zero-purchase products at the end of the catalog.",1,12)
if pareto.purchase_events.sum():
    x = np.r_[0, pareto.product_share_pct]
    y = np.r_[0, pareto.cumulative_purchase_pct]
    k = int(summary.products_for_80pct)
    ax.fill_between(x, y, color=TEAL, alpha=.09)
    ax.plot(x, y, color=TEAL, lw=2.7)
    ax.plot([0,100],[0,100], ls="--", color=SLATE, lw=1.1)
    ax.plot([0,x[k],x[k]], [80,80,0], color=ORANGE, ls="--", lw=1.4)
    ax.scatter(x[k],y[k],s=55,color=ORANGE,zorder=4)
    ax.text(.96,.27, f"{k:,} products ({x[k]:.1f}%) reach 80% of events" +
            f"\nTop fifth of products: {summary.top_20pct_purchase_share:.1f}% of events",
            transform=ax.transAxes,ha="right",weight="bold",linespacing=1.7,
            bbox=dict(boxstyle="round,pad=0.6",facecolor="white",edgecolor=PALE))
    ax.set(xlim=(0,100),ylim=(0,103),xlabel="Cumulative share of products",ylabel="Cumulative share of purchase events")
    for axis in (ax.xaxis,ax.yaxis):
        axis.set_major_formatter(PercentFormatter(100,decimals=0))
    ax.grid(color=PALE, alpha=.6)
else:
    empty(ax,"No purchase events in this period")
save(fig,"product_pareto","The dashed diagonal represents equal purchase volume per product. The highlighted point includes the product that crosses the threshold.")

fig, ax = canvas("Product opportunity matrix",
                 f"At least {minimum:,} viewed sessions and a qualifying peer group are required. The peer rate excludes the product being assessed.", width=15)
colors = {"Star Products": GREEN, "High-Traffic Underperformers": ORANGE, "Hidden Gems": BLUE, "Low Performers": SLATE}
qualified = opp[opp.benchmark_pct.notna()]
if qualified.empty:
    empty(ax[0],"No products meet both traffic and peer requirements")
else:
    ax[0].set_position([0.105,0.18,0.362,0.55])
    ax[0].axhline(0,color=INK,lw=1,ls="--")
    ax[0].axvline(summary.high_traffic_cutoff,color=INK,lw=1,ls="--")
    for segment, color in colors.items():
        group = qualified[qualified.segment == segment]
        ax[0].scatter(group.view_units, group.gap_pp, label=f"{segment} ({len(group):,})",
                      color=color, alpha=0.7, s=23, edgecolors="none")
    ax[0].set_xscale("log")
    ax[0].xaxis.set_major_formatter(FuncFormatter(compact))
    ax[0].set_xlabel("Viewed sessions per product (log scale)")
    ax[0].set_ylabel("Conversion minus peer rate (percentage points)")
    ax[0].grid(color=PALE,alpha=.55)
    ax[0].legend(loc="upper center", bbox_to_anchor=(.5,1.12), ncol=2, fontsize=8, frameon=False, borderaxespad=0.2)
ranked(ax[1], opp, "potential_completions", "Potential additional completed paths", ORANGE)
save(fig,"product_opportunity_matrix","The traffic split uses the 75th percentile by default. The scenario holds traffic fixed and assumes each below-peer product reaches its peer rate.")

fig, ax = canvas("Monthly product performance",
                 "Pooled session-product rates by the first eligible event month. Changes can reflect shifts in product mix.")
m = monthly.groupby("period")[["view_units","strict_cart_units","strict_full_units"]].sum().sort_index()
trend(ax[0],m.index,100*m.strict_cart_units/m.view_units.replace(0,np.nan),"View to cart",TEAL)
trend(ax[1],m.index,100*m.strict_full_units/m.view_units.replace(0,np.nan),"View to purchase via cart",BLUE)
save(fig,"monthly_product_performance","Both panels use the same denominator of viewed session-product units. Missing rates have no eligible denominator.")
