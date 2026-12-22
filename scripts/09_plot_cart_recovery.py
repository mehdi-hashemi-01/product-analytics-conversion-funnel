from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, FuncFormatter
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
FIGURE_DIR = ROOT / "assets" / "figures"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

validation = pd.read_csv(REPORT_DIR / "09_validation.csv")
if (validation.empty or validation["check_name"].duplicated().any()
        or not validation["status"].eq("PASS").all()):
    raise ValueError("Stage 09 validation failed. Run 09_analyze_cart_recovery.py first.")

GRAINS = ["Session", "Session-Product"]
SCOPES = ["No later same-session purchase", "No same-session purchase presence"]
WINDOWS = ["1 hour", "24 hours", "7 days", "30 days"]
PATHS = ["Same-session completion", "Cross-session observed recovery"]
BANDS = ["(0, 1] hour", "(1, 24] hours", "(1, 7] days", "(7, 30] days", ">30 days"]

cart = pd.read_csv(REPORT_DIR / "09_cart_summary.csv").set_index("grain").loc[GRAINS]
monthly = pd.read_csv(REPORT_DIR / "09_monthly_cart.csv")
recovery = pd.read_csv(REPORT_DIR / "09_recovery_summary.csv")
windows = pd.read_csv(REPORT_DIR / "09_recovery_windows.csv")
timing = pd.read_csv(REPORT_DIR / "09_purchase_timing.csv")
removal = pd.read_csv(REPORT_DIR / "09_removal_behavior.csv")

TEAL = "#26858B"
SLATE = "#64748b"
BLUE = "#2563eb"
GREEN = "#059669"
ORANGE = "#d97706"
LIGHT = "#cbd5e1"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.labelcolor": "#334155",
    "xtick.color": "#475569",
    "ytick.color": "#475569",
})


def compact(number, _position=None):
    if abs(number) >= 1e6:
        return f"{number / 1e6:.2f}M"
    if abs(number) >= 1e3:
        return f"{number / 1e3:.1f}K"
    return f"{number:.0f}"


def style_axis(ax, title, ylabel, percent=True):
    ax.set_title(title, loc="left", fontweight="bold", fontsize=13)
    ax.set_ylabel(ylabel)
    ax.set_axisbelow(True)
    ax.grid(axis="y", alpha=0.16)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(PercentFormatter(100) if percent else FuncFormatter(compact))


def save(fig, title, filename, note):
    fig.suptitle(title, fontsize=19, fontweight="bold", y=0.98)
    fig.text(0.5, 0.015, note, ha="center", color=SLATE, fontsize=9.5)
    fig.tight_layout(rect=(0, 0.065, 1, 0.90))
    fig.savefig(FIGURE_DIR / filename, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {filename}", flush=True)


def add_bar_labels(ax, bars):
    for bar in bars:
        value = bar.get_height()
        if np.isfinite(value):
            ax.annotate(f"{value:.2f}%", (bar.get_x() + bar.get_width() / 2, value),
                        xytext=(0, 4), textcoords="offset points", ha="center",
                        va="bottom", fontsize=9, color="#334155")


def month_axis(ax, data):
    ax.set_xticks(data.index, data.index.strftime("%b %Y"), rotation=25, ha="right")
    ax.set_xlim(data.index.min() - pd.Timedelta(days=12),
                data.index.max() + pd.Timedelta(days=12))


def stack_percent(ax, labels, frame, columns, denominator, colors, names):
    bottom = np.zeros(len(labels))
    den = frame[denominator].replace(0, np.nan).to_numpy()
    for col, color, name in zip(columns, colors, names):
        values = 100 * frame[col].to_numpy() / den
        heights = np.nan_to_num(values, nan=0.0)
        ax.bar(labels, heights, bottom=bottom, color=color, label=name, width=0.58)
        for i, v in enumerate(heights):
            if v >= 7:
                ax.text(i, bottom[i] + v / 2, f"{v:.1f}%", color="white",
                        ha="center", va="center", fontsize=10, fontweight="bold")
        bottom += heights
    for i, value in enumerate(den):
        if not np.isfinite(value):
            ax.text(i, 50, "N/A", ha="center", color=SLATE)


print("Stage 09 - Cart abandonment and recovery figures", flush=True)

# Presence and strict non-completion answer different questions.
fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), facecolor="white")
x = np.arange(len(GRAINS))
for i, (col, label, color) in enumerate([
    ("no_purchase_presence_pct", "No purchase presence", SLATE),
    ("strict_noncompletion_pct", "No later purchase", ORANGE),
]):
    bars = axes[0].bar(x + (i - 0.5) * 0.33, cart[col], width=0.32, color=color, label=label)
    add_bar_labels(axes[0], bars)
style_axis(axes[0], "Non-completion by definition", "Share of carted units (%)")
axes[0].set_xticks(x, GRAINS)
axes[0].set_ylim(0, 115)
axes[0].legend(frameon=False, fontsize=9)
stack_percent(axes[1], GRAINS, cart,
              ["strict_cart_purchase", "tie_only_units", "prior_purchase_only_units", "cart_without_purchase"],
              "cart_units", [GREEN, TEAL, ORANGE, SLATE],
              ["Strict later purchase", "Equal timestamp only", "Prior purchase only", "No purchase present"])
style_axis(axes[1], "Carted-unit purchase status", "Share of carted units (%)")
axes[1].set_ylim(0, 105)
axes[1].legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2, fontsize=9)
save(fig, "Cart non-completion and ordering", "09_cart_abandonment.png",
     "Session may mix products; Session-Product requires the same product. Neither measure proves permanent abandonment.")

fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), facecolor="white")
for ax, grain in zip(axes, GRAINS):
    data = monthly[monthly.grain == grain].copy()
    data["month"] = pd.to_datetime(data.period, format="%Y-%m")
    data = data.set_index("month").sort_index().asfreq("MS")
    ax.plot(data.index, data.no_purchase_presence_pct, marker="o", color=SLATE,
            linewidth=2, label="No purchase presence")
    ax.plot(data.index, data.strict_noncompletion_pct, marker="o", color=ORANGE,
            linewidth=2, label="No later purchase")
    style_axis(ax, grain, "Share of carted units (%)")
    ax.set_ylim(0, 105)
    month_axis(ax, data)
axes[0].legend(frameon=False, fontsize=9)
save(fig, "Monthly cart non-completion", "09_monthly_cart_abandonment.png",
     "Month of first eligible observed event for the session or session-product unit; same attribution as stage 08.")

# Show all carted session-product anchors, not distinct recovered sales.
product = cart.loc["Session-Product"]
main = recovery[(recovery.scope == SCOPES[0]) & (recovery.period == "Overall")].iloc[0]
values = [product.strict_cart_purchase, main.observed_recovered_units, main.no_recovery_observed_units]
fig, ax = plt.subplots(figsize=(12, 4.7), facecolor="white")
labels = ["Strict same-session purchase", "Post-session purchase observed", "No recovery observed in available block"]
bars = ax.barh(labels, values, color=[GREEN, TEAL, SLATE], height=0.56)
for bar, value in zip(bars, values):
    pct = 100 * value / product.cart_units if product.cart_units else float("nan")
    if np.isfinite(pct):
        ax.annotate(f"{compact(value)} ({pct:.2f}%)", (value, bar.get_y() + bar.get_height()/2),
                    xytext=(5, 0), textcoords="offset points", va="center", color="#334155", fontsize=10)
ax.invert_yaxis()
ax.set_xlim(0, max(1, max(values) * 1.30))
ax.xaxis.set_major_formatter(FuncFormatter(compact))
ax.set_xlabel("Carted session-product anchors")
ax.grid(axis="x", alpha=0.16)
ax.set_axisbelow(True)
save(fig, "Observed cart outcomes", "09_cart_recovery_outcomes.png",
     "Post-session purchase must be for the same user and product; unequal follow-up, not a standardized recovery rate.")

fig, axes = plt.subplots(1, 3, figsize=(17, 5.5), facecolor="white")
x = np.arange(len(WINDOWS))
for i, (scope, label, color) in enumerate([
    (SCOPES[0], "No later purchase", TEAL),
    (SCOPES[1], "No purchase presence", BLUE),
]):
    data = windows[(windows.scope == scope) & (windows.period == "Overall")].set_index("window_label").loc[WINDOWS]
    bars = axes[0].bar(x + (i - 0.5) * 0.33, data.recovery_pct, width=0.32, color=color, label=label)
    add_bar_labels(axes[0], bars)
    axes[1].plot(x, data.recovery_common_30d_pct, color=color, marker="o", linewidth=2, label=label)
    axes[2].plot(x, data.incomplete_followup_pct, color=color, marker="o", linewidth=2, label=label)
style_axis(axes[0], "Recovery among complete follow-up", "Recovery rate (%)")
axes[0].set_ylim(0, max(1, axes[0].get_ylim()[1] * 1.22))
style_axis(axes[1], "Common 30-day follow-up cohort", "Cumulative recovery (%)")
style_axis(axes[2], "Incomplete observation windows", "Share of candidates (%)")
axes[2].set_ylim(0, 105)
for ax in axes:
    ax.set_xticks(x, WINDOWS)
    ax.legend(frameon=False, fontsize=9)
save(fig, "Recovery windows and right censoring", "09_recovery_windows.png",
     "Left: horizon-specific denominator | Middle: fixed 30-day cohort | Right: share excluded for incomplete follow-up.")

fig, ax = plt.subplots(figsize=(13, 5.4), facecolor="white")
for label, color in zip(WINDOWS, [SLATE, TEAL, BLUE, GREEN]):
    data = windows[(windows.scope == SCOPES[0]) & (windows.period != "Overall")
                   & (windows.window_label == label)].copy()
    data["month"] = pd.to_datetime(data.period, format="%Y-%m")
    data = data.set_index("month").sort_index().asfreq("MS")
    ax.plot(data.index, data.recovery_pct, marker="o", linewidth=2, label=label, color=color)
style_axis(ax, "First-cart month cohorts", "Recovery rate among complete follow-up (%)")
month_axis(ax, data)
ax.legend(frameon=False, ncol=2)
save(fig, "Monthly post-session recovery", "09_monthly_cart_recovery.png",
     "Blank rates indicate no complete follow-up denominator. Cohorts use first cart month, not first event month.")

fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), facecolor="white")
x = np.arange(len(BANDS))
for ax, path, title, color in zip(axes, PATHS,
        ["Same-session purchase from first cart", "Post-session purchase from observed end"], [GREEN, TEAL]):
    data = timing[timing.path == path].set_index("timing_band").loc[BANDS]
    bars = ax.bar(x, data.share_of_path_pct, color=color, width=0.62)
    add_bar_labels(ax, bars)
    style_axis(ax, title, "Share of observed completions (%)")
    ax.set_xticks(x, ["≤1h", "1–24h", "1–7d", "7–30d", ">30d"])
    ax.set_ylim(0, 112)
save(fig, "Observed purchase timing", "09_purchase_timing.png",
     "Conditional on an observed completion/recovery. The two clocks differ; this is not survival analysis.")

fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), facecolor="white")
x = np.arange(len(removal))
for ax, col, title, color in [
    (axes[0], "same_session_completion_pct", "Strict same-session completion", GREEN),
    (axes[1], "recovery_7d_pct", "7-day post-session recovery", TEAL),
]:
    bars = ax.bar(x, removal[col], width=0.58, color=color)
    add_bar_labels(ax, bars)
    style_axis(ax, title, "Rate (%)")
    ax.set_xticks(x, ["Removal before\ncompletion", "No such observed\nremoval"])
    ax.set_ylim(0, max(1, ax.get_ylim()[1] * 1.20))
save(fig, "Cart removal and purchase outcomes", "09_removal_behavior.png",
     "Removal grouping uses observed activity after the cart anchor. Descriptive only; 7-day rate uses complete follow-up.")

print("Stage 09 figures complete.", flush=True)
