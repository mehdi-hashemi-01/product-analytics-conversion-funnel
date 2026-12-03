from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
FIGURE_DIR = ROOT / "assets" / "figures"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

summary = pd.read_csv(REPORT_DIR / "03_preparation_summary.csv")
events = pd.read_csv(REPORT_DIR / "03_event_type_counts.csv")
overall = summary.loc[summary["source_file"] == "ALL_FILES"].iloc[0]
event_types = events.loc[events["source_file"] == "ALL_FILES"].copy()
event_types["event_type"] = event_types["event_type"].fillna("(Missing)")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.labelcolor": "#334155",
    "xtick.color": "#475569",
    "ytick.color": "#475569",
})

# Compare storage rows with raw event multiplicity, not estimated traffic loss.
event_types = event_types.sort_values("raw_events")
fig, axes = plt.subplots(1, 2, figsize=(13, 6), facecolor="white")

ax = axes[0]
bars = ax.barh(
    ["Raw event records", "Prepared distinct records"],
    [overall["raw_rows"] / 1e6, overall["prepared_rows"] / 1e6],
    color=["#268B91", "#64748b"],
    height=0.56,
)
ax.bar_label(bars, fmt="%.2fM", padding=5, fontsize=11, color="#334155")
ax.set_xlim(0, max(1, overall["raw_rows"] / 1e6 * 1.22))
ax.set_xlabel("Records (millions)")
ax.set_title("Raw vs. prepared population", loc="left", fontweight="bold")
ax.grid(axis="x", alpha=0.17)
ax.set_axisbelow(True)

ax = axes[1]
bars = ax.barh(
    event_types["event_type"],
    event_types["extra_row_pct"].fillna(0),
    color="#D97706",
    height=0.58,
)
ax.bar_label(bars, fmt="%.2f%%", padding=5, fontsize=10, color="#334155")
ax.set_xlim(0, max(1, event_types["extra_row_pct"].fillna(0).max() * 1.25))
ax.set_xlabel("Extra records (% of raw events of that type)")
ax.set_title("Identical copies by event type", loc="left", fontweight="bold")
ax.grid(axis="x", alpha=0.17)
ax.set_axisbelow(True)

fig.suptitle("Prepared event population", fontsize=18, fontweight="bold")
fig.text(
    0.5, 0.015,
    "Raw counts are preserved by event_multiplicity; distinct records retain source-file lineage.",
    ha="center", color="#64748b", fontsize=10,
)
fig.tight_layout(rect=(0, 0.06, 1, 0.92))
fig.savefig(FIGURE_DIR / "03_prepared_population.png", dpi=180, bbox_inches="tight")
plt.close(fig)

months = ["2019-Oct", "2019-Nov", "2019-Dec", "2020-Jan", "2020-Feb"]
monthly = events[events["source_file"] != "ALL_FILES"].copy()
monthly["month"] = monthly["source_file"].str[:8]
monthly = monthly[monthly["event_type"].notna()]
monthly = monthly[monthly["event_type"].isin(["view", "cart", "remove_from_cart", "purchase"])]

if not monthly.empty:
    pivot = monthly.pivot_table(
        index="month", columns="event_type",
        values="zero_price_pct", aggfunc="first",
    )
    pivot = pivot.reindex([month for month in months if month in pivot.index])

    fig, ax = plt.subplots(figsize=(11, 6), facecolor="white")
    colors = {
        "view": "#2563eb", "cart": "#268B91",
        "remove_from_cart": "#D97706", "purchase": "#059669",
    }

    for event_type in ["view", "cart", "remove_from_cart", "purchase"]:
        if event_type in pivot.columns:
            ax.plot(
                pivot.index, pivot[event_type], marker="o",
                linewidth=2, label=event_type, color=colors[event_type],
            )

    ax.set_ylabel("Zero-price events (%)")
    ax.set_xlabel("Source month")
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", alpha=0.18)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="best")
    fig.suptitle("Zero-price events by type and month", fontsize=18, fontweight="bold")
    ax.set_title(
        "Weighted raw counts | Rates use the event type as the denominator",
        loc="left", fontsize=10, color="#64748b",
    )
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(FIGURE_DIR / "03_zero_price_by_event.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

print("Preparation figures saved.")
