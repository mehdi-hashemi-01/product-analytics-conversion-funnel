from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, FuncFormatter
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
FIGURE_DIR = ROOT / "assets" / "figures"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

validation = pd.read_csv(REPORT_DIR / "08_validation.csv")
if (validation.empty or validation["check_name"].duplicated().any()
        or not validation["status"].eq("PASS").all()):
    raise ValueError("Stage 08 validation failed. Run 08_analyze_ordered_funnel.py first.")

GRAINS = ["User", "Session", "Session-Product"]
summary = pd.read_csv(REPORT_DIR / "08_ordered_funnel_summary.csv").set_index("grain").loc[GRAINS]
monthly = pd.read_csv(REPORT_DIR / "08_monthly_ordered_funnel.csv")
paths = pd.read_csv(REPORT_DIR / "08_purchase_paths.csv")
cross = pd.read_csv(REPORT_DIR / "08_cross_session_journeys.csv").set_index("method")
same_product = pd.read_csv(REPORT_DIR / "08_same_product_sessions.csv").set_index("method")
duration = pd.read_csv(REPORT_DIR / "08_session_duration.csv")

TEAL = "#26858B"
SLATE = "#64748b"
BLUE = "#2563eb"
GREEN = "#059669"
ORANGE = "#d97706"
METHODS = [("presence", "Presence", SLATE), ("relaxed", "Relaxed", TEAL),
           ("strict", "Strict", GREEN)]
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.labelcolor": "#334155",
    "xtick.color": "#475569",
    "ytick.color": "#475569",
    "font.size": 11,
})


def compact(value, _position=None):
    if abs(value) >= 1e6:
        return f"{value / 1e6:.2f}M"
    if abs(value) >= 1e3:
        return f"{value / 1e3:.1f}K"
    return f"{value:.0f}"


def style_axis(ax, title, ylabel, percent=True):
    ax.set_title(title, loc="left", fontweight="bold", fontsize=13)
    ax.set_ylabel(ylabel)
    ax.set_axisbelow(True)
    ax.grid(axis="y", alpha=0.16)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(PercentFormatter(100) if percent else FuncFormatter(compact))


def save_figure(fig, title, filename, note):
    fig.suptitle(title, fontsize=19, fontweight="bold", y=0.98)
    fig.text(0.5, 0.015, note, ha="center", color=SLATE, fontsize=9.5)
    fig.tight_layout(rect=(0, 0.055, 1, 0.90))
    fig.savefig(FIGURE_DIR / filename, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {filename}", flush=True)


def label_bars(ax, bars):
    for bar in bars:
        value = bar.get_height()
        if np.isfinite(value):
            ax.annotate(f"{value:.2f}%", (bar.get_x() + bar.get_width() / 2, value),
                        xytext=(0, 4), textcoords="offset points", ha="center",
                        va="bottom", fontsize=9, color="#334155")


print("Stage 08 - Ordered funnel figures", flush=True)

# Compare the two nested transitions and overall conversion.
fig, axes = plt.subplots(1, 3, figsize=(16, 5.5), facecolor="white")
x = np.arange(len(GRAINS))
for ax, suffix, title in zip(axes,
        ["view_to_cart_pct", "cart_to_purchase_pct", "conversion_pct"],
        ["View → Cart", "Cart → Purchase", "View → Purchase"]):
    for i, (method, label, color) in enumerate(METHODS):
        values = summary[f"{method}_{suffix}"]
        bars = ax.bar(x + (i - 1) * 0.25, values, width=0.24, label=label, color=color)
        label_bars(ax, bars)
    style_axis(ax, title, "Conversion (%)")
    ax.set_xticks(x, ["User", "Session", "Session-\nProduct"])
    ax.set_ylim(0, max(1, ax.get_ylim()[1] * 1.18))
axes[0].legend(frameon=False, loc="upper right", fontsize=9)
save_figure(fig, "Presence vs. ordered conversion", "08_ordered_funnel_comparison.png",
            "Strict: view < cart < purchase | Relaxed allows equal timestamps; overall conversion uses viewed units.")

# Preserve calendar gaps instead of connecting unavailable months.
fig, axes = plt.subplots(1, 3, figsize=(16, 5.5), facecolor="white")
for ax, grain in zip(axes, GRAINS):
    data = monthly[monthly["grain"] == grain].copy()
    data["month"] = pd.to_datetime(data["period"], format="%Y-%m")
    data = data.set_index("month").sort_index().asfreq("MS")
    for method, label, color in METHODS:
        ax.plot(data.index, data[f"{method}_conversion_pct"], color=color,
                marker="o", linewidth=2, label=label)
    style_axis(ax, grain, "Purchase stage / View stage (%)")
    ax.set_xticks(data.index, data.index.strftime("%b %Y"), rotation=30, ha="right")
    ax.set_xlim(data.index.min() - pd.Timedelta(days=12),
                data.index.max() + pd.Timedelta(days=12))
axes[0].legend(frameon=False, fontsize=9)
save_figure(fig, "Monthly conversion by ordering rule", "08_monthly_ordered_conversion.png",
            "User: events within UTC month | Session and session-product: month of first observed eligible event.")

# Mutually exclusive purchasing-unit categories; ties are not assured order.
fig, ax = plt.subplots(figsize=(12, 5.5), facecolor="white")
overall_paths = paths[paths["period"] == "Overall"]
labels = ["Strict chronological path", "Inclusive path only (tie-sensitive)",
          "All stages present, no inclusive path", "Purchase without all stages present"]
colors = [GREEN, TEAL, ORANGE, SLATE]
left = np.zeros(len(GRAINS))
for label, color in zip(labels, colors):
    values = (overall_paths[overall_paths["purchase_path"] == label]
              .set_index("grain").loc[GRAINS, "share_of_purchase_units_pct"].to_numpy())
    widths = np.nan_to_num(values, nan=0.0)
    ax.barh(GRAINS, widths, left=left, color=color, height=0.55, label=label)
    for i, value in enumerate(values):
        if np.isfinite(value) and value >= 6:
            ax.text(left[i] + value / 2, i, f"{value:.1f}%", color="white",
                    ha="center", va="center", fontweight="bold", fontsize=10)
    left += widths
for i, grain in enumerate(GRAINS):
    if summary.loc[grain, "purchase_units"] == 0:
        ax.text(50, i, "N/A (no purchasing units)", ha="center", color=SLATE)
ax.invert_yaxis()
ax.set_xlim(0, 100)
ax.set_xlabel("Share of purchasing units (%)")
ax.xaxis.set_major_formatter(PercentFormatter(100))
ax.grid(axis="x", alpha=0.14)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=9)
save_figure(fig, "Purchase paths and timestamp sensitivity", "08_purchase_path_ordering.png",
            "Each purchasing unit belongs to exactly one category. Inclusive-only paths are not verified chronological order.")

# Separate equal-timestamp sensitivity from event-order failures among full presence units.
fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), facecolor="white")
for ax, denominator, columns, title in [
    (axes[0], "view_cart_units", ["strict_cart_units", "tie_sensitive_cart_units", "presence_only_cart_units"], "View + cart presence"),
    (axes[1], "full_funnel_units", ["strict_full_units", "tie_sensitive_full_units", "presence_only_full_units"], "View + cart + purchase presence"),
]:
    bottom = np.zeros(len(GRAINS))
    for column, label, color in zip(columns, ["Strict", "Relaxed only", "No inclusive path"],
                                    [GREEN, TEAL, ORANGE]):
        values = 100 * summary[column] / summary[denominator].replace(0, np.nan)
        heights = values.fillna(0).to_numpy()
        ax.bar(x, heights, bottom=bottom, color=color, label=label, width=0.56)
        for i, value in enumerate(heights):
            if value >= 7:
                ax.text(i, bottom[i] + value / 2, f"{value:.1f}%", color="white",
                        ha="center", va="center", fontsize=9, fontweight="bold")
        bottom += heights
    for i, grain in enumerate(GRAINS):
        if summary.loc[grain, denominator] == 0:
            ax.text(i, 50, "N/A", ha="center", color=SLATE, fontweight="bold")
    style_axis(ax, title, "Share of presence-stage units (%)")
    ax.set_ylim(0, 105)
    ax.set_xticks(x, ["User", "Session", "Session-\nProduct"])
axes[0].legend(frameon=False, bbox_to_anchor=(0.5, -0.15), loc="upper center", ncol=3, fontsize=9)
save_figure(fig, "What changes when chronology is enforced?", "08_timestamp_sensitivity.png",
            "Strict, inclusive-only and no-inclusive-path units sum to the corresponding presence-stage population.")

# Within the same session, isolate same-product rather than mixed-product paths.
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), facecolor="white")
index = ["presence", "relaxed", "strict"]
labels = ["Presence", "Relaxed", "Strict"]
for ax, data, col1, col2, title, ylabel, legend in [
    (axes[0], same_product, "same_product_full_sessions", "no_same_product_full_sessions",
     "Product constraint within sessions", "Full sessions",
     ["At least one same-product path", "No same-product path"]),
    (axes[1], cross, "same_session_full_units", "cross_session_required_units",
     "User-product journeys", "Full user-product units",
     ["Same-session path exists", "Cross-session path required"]),
]:
    a = data.loc[index, col1].to_numpy()
    b = data.loc[index, col2].to_numpy()
    ax.bar(x, a, color=GREEN, label=legend[0], width=0.56)
    ax.bar(x, b, bottom=a, color=ORANGE, label=legend[1], width=0.56)
    style_axis(ax, title, ylabel, percent=False)
    ax.set_xticks(x, labels)
    for i, total in enumerate(a + b):
        ax.annotate(compact(total), (i, total), xytext=(0, 4),
                    textcoords="offset points", ha="center", color="#334155", fontsize=10)
    ax.set_ylim(0, max(1, ax.get_ylim()[1] * 1.18))
    ax.legend(frameon=False, fontsize=9)
save_figure(fig, "Same-product and cross-session journeys", "08_product_journeys.png",
            "Cross-session required = qualifying user-product path but no qualifying same-session product path; valid session IDs only.")

fig, axes = plt.subplots(1, 2, figsize=(15, 5.5), facecolor="white")
x = np.arange(len(duration))
ax = axes[0]
ax.bar(x, duration["eligible_units"], color=TEAL)
style_axis(ax, "Session population", "Sessions", percent=False)
ax = axes[1]
for method, label, color in METHODS:
    ax.plot(x, duration[f"{method}_conversion_pct"], color=color, marker="o", linewidth=2, label=label)
style_axis(ax, "Conversion by observed duration", "Full stage / Viewed sessions (%)")
ax.legend(frameon=False, fontsize=9)
for ax in axes:
    ax.set_xticks(x, duration["duration_band"], rotation=25, ha="right")
save_figure(fig, "Session duration sensitivity", "08_session_duration_conversion.png",
            "Observed duration = last minus first eligible event; zero duration does not establish a bounce. Descriptive only.")

print("Stage 08 figures complete.", flush=True)
