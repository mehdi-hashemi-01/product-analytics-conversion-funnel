from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
FIGURE_DIR = ROOT / "assets" / "figures"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

validation = pd.read_csv(REPORT_DIR / "05_validation.csv")
if validation.empty or not validation["status"].eq("PASS").all():
    raise ValueError("Stage 05 validation failed. Run 05_analyze_product_kpis.py first.")

daily = pd.read_csv(REPORT_DIR / "05_daily_user_kpis.csv", parse_dates=["event_date"])
daily = daily.sort_values("event_date")
monthly = pd.read_csv(REPORT_DIR / "05_monthly_user_kpis.csv").sort_values("event_month")
sessions = pd.read_csv(REPORT_DIR / "05_monthly_session_kpis.csv").sort_values("session_month")

TEAL = "#268B91"
SLATE = "#64748b"
BLUE = "#2563eb"
GREEN = "#059669"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.labelcolor": "#334155",
    "xtick.color": "#475569",
    "ytick.color": "#475569",
})


def compact(value, _position=None):
    if abs(value) >= 1e6:
        return f"{value / 1e6:.2f}M"
    if abs(value) >= 1e3:
        return f"{value / 1e3:.0f}K"
    return f"{value:.0f}"


def style_axis(ax, title, ylabel, percent=False, compact_numbers=False):
    ax.set_title(title, loc="left", fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=0.17)
    ax.set_axisbelow(True)
    ax.set_ylim(bottom=0)
    if percent:
        ax.yaxis.set_major_formatter(PercentFormatter(100))
    elif compact_numbers:
        ax.yaxis.set_major_formatter(FuncFormatter(compact))


def save_figure(fig, filename, note):
    fig.text(0.5, 0.015, note, ha="center", color=SLATE, fontsize=10)
    fig.tight_layout(rect=(0, 0.055, 1, 0.93))
    fig.savefig(FIGURE_DIR / filename, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {filename}", flush=True)


def month_axis(ax, dates):
    ax.set_xticks(dates, dates.dt.strftime("%b %Y"), rotation=25, ha="right")


print("Stage 05 - Product KPI figures", flush=True)

# Keep missing source-month gaps visible rather than connecting the lines.
indexed = daily.set_index("event_date").asfreq("D")
fig, ax = plt.subplots(figsize=(13, 5), facecolor="white")
ax.plot(indexed.index, indexed["active_users"], color=TEAL, linewidth=1.3, label="DAU")
ax.plot(indexed.index, indexed["active_users"].rolling(7, min_periods=7).mean(),
        color=BLUE, linewidth=2.2, label="7-day mean")
style_axis(ax, "Daily active users and 7-day trend", "Active users", compact_numbers=True)
ax.legend(frameon=False)
fig.autofmt_xdate(rotation=25)
fig.suptitle("Daily product activity", fontsize=19, fontweight="bold")
save_figure(fig, "05_daily_active_users.png",
            "UTC event dates | Zero means no eligible event was recorded, not verified tracking completeness.")

months = pd.to_datetime(monthly["event_month"])
fig, axes = plt.subplots(1, 3, figsize=(15, 5.5), facecolor="white")
ax = axes[0]
ax.bar(months, monthly["active_users"], width=18, color=TEAL)
style_axis(ax, "Monthly active users", "Unique users", compact_numbers=True)
month_axis(ax, months)

ax = axes[1]
ax.plot(months, monthly["avg_dau"], color=BLUE, marker="o", linewidth=2)
style_axis(ax, "Average daily active users", "Users per calendar day", compact_numbers=True)
month_axis(ax, months)

ax = axes[2]
ax.plot(months, monthly["dau_mau_pct"], color=GREEN, marker="o", linewidth=2)
style_axis(ax, "DAU / MAU stickiness", "Share (%)", percent=True)
month_axis(ax, months)
fig.suptitle("Monthly user activity and stickiness", fontsize=19, fontweight="bold")
save_figure(fig, "05_monthly_user_activity.png",
            "User activity includes eligible events without session IDs. Average DAU uses calendar days.")

fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), facecolor="white")
ax = axes[0]
ax.plot(months, monthly["user_purchase_pct"], color=GREEN, marker="o", linewidth=2)
style_axis(ax, "User purchase rate", "Buyers / active users (%)", percent=True)
month_axis(ax, months)

ax = axes[1]
ax.plot(months, monthly["raw_events_per_user"], color=TEAL, marker="o", linewidth=2,
        label="Raw events")
ax.plot(months, monthly["distinct_records_per_user"], color=SLATE, marker="o",
        linewidth=2, label="Distinct records")
style_axis(ax, "Events per active user", "Events per user")
month_axis(ax, months)
ax.legend(frameon=False)
fig.suptitle("Monthly user purchase and engagement KPIs", fontsize=19, fontweight="bold")
save_figure(fig, "05_monthly_user_kpis.png",
            "Buyers are distinct active users with a recorded purchase; event counts preserve multiplicity.")

session_months = pd.to_datetime(sessions["session_month"])
fig, axes = plt.subplots(1, 3, figsize=(15, 5.5), facecolor="white")
ax = axes[0]
ax.plot(session_months, sessions["purchase_session_pct"], color=GREEN, marker="o", linewidth=2)
style_axis(ax, "Session purchase rate", "Purchase sessions / sessions (%)", percent=True)
month_axis(ax, session_months)

ax = axes[1]
ax.plot(session_months, sessions["sessions_per_session_user"],
        color=TEAL, marker="o", linewidth=2)
style_axis(ax, "Sessions per session user", "Sessions per user")
month_axis(ax, session_months)

ax = axes[2]
ax.plot(session_months, sessions["raw_purchase_event_value_per_session"],
        color=TEAL, marker="o", linewidth=2, label="Weighted raw")
ax.plot(session_months, sessions["distinct_purchase_record_value_per_session"],
        color=SLATE, linestyle="--", marker="o", linewidth=2, label="Distinct records")
style_axis(ax, "Purchase-event value per session", "Recorded price units")
month_axis(ax, session_months)
ax.legend(frameon=False)
fig.suptitle("Monthly session KPIs", fontsize=19, fontweight="bold")
save_figure(fig, "05_monthly_session_kpis.png",
            "Sessions are assigned by first eligible UTC event, not purchase date. Recorded value is not net revenue.")

print("Stage 05 figures complete.", flush=True)
