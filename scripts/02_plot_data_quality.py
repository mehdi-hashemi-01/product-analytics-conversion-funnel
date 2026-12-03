from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
FIGURE_DIR = ROOT / "assets" / "figures"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

missing = pd.read_csv(REPORT_DIR / "02_missing_values.csv")
duplicates = pd.read_csv(REPORT_DIR / "02_duplicate_summary.csv")
summary = pd.read_csv(REPORT_DIR / "02_quality_summary.csv")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.labelcolor": "#334155",
    "xtick.color": "#475569",
    "ytick.color": "#475569",
})

labels = {
    "missing_time": "Event time",
    "missing_event_type": "Event type",
    "missing_product": "Product ID",
    "missing_category": "Category ID",
    "missing_category_code": "Category code",
    "missing_brand": "Brand",
    "missing_price": "Price",
    "missing_user": "User ID",
    "missing_session": "Session ID",
}

overall = missing[missing["source_file"] == "ALL_FILES"].copy()
overall["label"] = overall["check_name"].map(labels)
overall["missing_pct"] = overall["missing_pct"].fillna(0)
overall = overall.sort_values("missing_pct")

fig, ax = plt.subplots(figsize=(11, 6.5), facecolor="white")
colors = [
    "#D97706" if name in ["Brand", "Category code", "Category ID"] else "#268B91"
    for name in overall["label"]
]
bars = ax.barh(overall["label"], overall["missing_pct"], color=colors, height=0.62)
ax.bar_label(bars, fmt="%.2f%%", padding=5, fontsize=9, color="#334155")
ax.set_xlim(0, max(5, overall["missing_pct"].max() * 1.18))
ax.set_xlabel("Missing records (% of source rows)")
ax.grid(axis="x", alpha=0.17)
ax.set_axisbelow(True)
fig.suptitle("Missing values by field", x=0.12, ha="left", fontsize=18, fontweight="bold")
ax.set_title("All inspected files | Orange indicates product attributes", loc="left", fontsize=10, color="#64748b")
fig.tight_layout(rect=(0, 0, 1, 0.94))
fig.savefig(FIGURE_DIR / "02_missing_values.png", dpi=180, bbox_inches="tight")
plt.close(fig)

months = ["2019-Oct", "2019-Nov", "2019-Dec", "2020-Jan", "2020-Feb"]
monthly = summary[summary["source_file"] != "ALL_FILES"].merge(
    duplicates[["source_file", "extra_row_pct"]], on="source_file", how="left"
)

if not monthly.empty:
    monthly["month"] = monthly["source_file"].str[:8]
    monthly["month"] = pd.Categorical(monthly["month"], months, ordered=True)
    monthly = monthly.sort_values("month")
    monthly["core_review_pct"] = monthly["core_review_pct"].fillna(0)
    monthly["extra_row_pct"] = monthly["extra_row_pct"].fillna(0)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5), facecolor="white")

    for ax, column, title, color in [
        (axes[0], "core_review_pct", "Core fields requiring review", "#268B91"),
        (axes[1], "extra_row_pct", "Extra identical records", "#D97706"),
    ]:
        bars = ax.bar(monthly["month"].astype(str), monthly[column], color=color, width=0.65)
        ax.bar_label(bars, fmt="%.2f%%", padding=3, fontsize=9, color="#334155")
        ax.set_ylim(0, max(0.5, monthly[column].max() * 1.25))
        ax.set_ylabel("Share of monthly source rows (%)")
        ax.set_title(title, fontsize=12, fontweight="bold")
        ax.tick_params(axis="x", rotation=30)
        ax.grid(axis="y", alpha=0.17)
        ax.set_axisbelow(True)

    fig.suptitle("Monthly data quality profile", fontsize=18, fontweight="bold")
    fig.text(0.5, 0.01, "Counts are diagnostic. Identical records are not automatically deleted.", ha="center", color="#64748b", fontsize=10)
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    fig.savefig(FIGURE_DIR / "02_monthly_quality.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

print("Data quality figures saved.")
