from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
FIGURE_DIR = ROOT / "assets" / "figures"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

EVENTS = ["view", "cart", "remove_from_cart", "purchase"]
LABELS = ["View", "Cart", "Remove from cart", "Purchase"]
COLORS = ["#2563eb", "#26858e", "#d97706", "#059669"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.labelcolor": "#374151", "xtick.color": "#475569", "ytick.color": "#475569",
                     "figure.facecolor": "white", "axes.facecolor": "white"})

checks = pd.read_csv(REPORT_DIR / "06_validation.csv")
if checks.empty or not checks.status.eq("PASS").all():
    raise ValueError("Run the event behavior analysis successfully first.")


def load(name):
    return pd.read_csv(REPORT_DIR / f"06_{name}.csv")


def save(fig, name, note):
    fig.text(0.5, 0.02, note, ha="center", fontsize=10, color="#64748b")
    fig.tight_layout(rect=(0, 0.055, 1, 0.92))
    path = FIGURE_DIR / f"06_{name}.png"
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {path.name}")


summary = load("event_summary").set_index("event_type").reindex(EVENTS)
monthly = load("monthly_events")
daily = load("daily_events")
hourly = load("hourly_events")
heat = load("weekday_hour")
behavior = load("session_behavior")

# Monthly event composition and the effect of identical records.
fig, axes = plt.subplots(1, 2, figsize=(14, 5.2))
fig.suptitle("Event composition and record-count sensitivity", fontsize=19, fontweight="bold")
for ax, metric, title in zip(axes, ["raw_events_share_pct", "distinct_records_share_pct"],
                             ["Weighted raw event mix", "Distinct record mix"]):
    table = monthly.pivot(index="event_month", columns="event_type", values=metric).reindex(columns=EVENTS)
    bottom = np.zeros(len(table))
    for event, label, color in zip(EVENTS, LABELS, COLORS):
        values = table[event].fillna(0).to_numpy()
        ax.bar(table.index, values, bottom=bottom, color=color, label=label, width=.7)
        bottom += values
    ax.set(title=title, ylabel="Share of events (%)", ylim=(0, 100))
    ax.tick_params(axis="x", rotation=25)
    ax.grid(axis="y", alpha=.15)
axes[1].legend(loc="upper center", bbox_to_anchor=(.5, -.19), ncol=2, frameon=False)
save(fig, "monthly_event_mix", "Eligible user events | Shares use separate raw and distinct denominators.")

# Daily event counts and seven-day smoothing. Do not bridge unobserved months.
fig, axes = plt.subplots(2, 2, figsize=(14, 8), sharex=True)
fig.suptitle("Daily event behavior", fontsize=19, fontweight="bold")
daily["event_date"] = pd.to_datetime(daily.event_date)
for ax, event, label, color in zip(axes.flat, EVENTS, LABELS, COLORS):
    group = daily.loc[daily.event_type == event].sort_values("event_date").set_index("event_date")
    group = group.asfreq("D")
    ax.plot(group.index, group.raw_events, color=color, alpha=.30, lw=1, label="Raw daily")
    ax.plot(group.index, group.raw_events.rolling(7, min_periods=7).mean(), color=color, lw=2, label="Raw 7-day mean")
    ax.plot(group.index, group.distinct_records.rolling(7, min_periods=7).mean(), color="#64748b", lw=1.5, linestyle="--", label="Distinct 7-day mean")
    ax.set(title=label, ylabel="Records")
    ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("{x:,.0f}"))
    ax.grid(alpha=.18)
axes[0, 0].legend(frameon=False, fontsize=9)
fig.autofmt_xdate(rotation=25)
save(fig, "daily_event_trends", "UTC event date | Seven-day averages require seven consecutive calendar days.")

# Average daily intensity avoids bias from different weekday counts.
fig, axes = plt.subplots(1, 2, figsize=(15, 5.4), gridspec_kw={"width_ratios": [1, 1.15]})
fig.suptitle("When users interact with products", fontsize=19, fontweight="bold")
for event, label, color in zip(EVENTS, LABELS, COLORS):
    group = hourly.loc[hourly.event_type == event].sort_values("event_hour")
    axes[0].plot(group.event_hour, group.raw_events_per_calendar_day, color=color, label=label, lw=2)
axes[0].set(title="Hourly activity by event type", xlabel="Hour (UTC)", ylabel="Mean raw events per calendar day", xticks=range(0, 24, 3))
axes[0].grid(alpha=.18)
axes[0].legend(frameon=False, fontsize=9)
heatmap = heat.groupby(["day_of_week", "event_hour"])["raw_events_per_calendar_day"].sum(min_count=1).unstack().reindex(index=range(1, 8), columns=range(24))
image = axes[1].imshow(heatmap, aspect="auto", cmap="Blues")
axes[1].set(title="All-event weekday-hour intensity", xlabel="Hour (UTC)", yticks=range(7), yticklabels=DAYS, xticks=range(0, 24, 3))
fig.colorbar(image, ax=axes[1], shrink=.85, label="Mean raw events per weekday")
save(fig, "temporal_activity", "UTC | Calendar-day denominators include zero-activity days in available source months.")

# Event reach and behavior in purchasing and non-purchasing sessions.
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
fig.suptitle("Behavioral reach and purchase-session activity", fontsize=19, fontweight="bold")
x = np.arange(len(EVENTS))
w = .34
axes[0].barh(x - w/2, summary.user_reach_pct, height=w, color="#26858e", label="Users")
axes[0].barh(x + w/2, summary.session_reach_pct, height=w, color="#64748b", label="Sessions")
axes[0].set(title="Event reach", xlabel="Share of eligible population (%)", yticks=x, yticklabels=LABELS, xlim=(0, 100))
for i, (name, color) in enumerate([("No purchase recorded", "#64748b"), ("Purchase present", "#059669")]):
    group = behavior.loc[behavior.purchase_group == name].set_index("event_type").reindex(EVENTS)
    axes[1].barh(x + (i-.5)*w, group.event_session_pct, height=w, color=color, label=name)
axes[1].set(title="Event presence by purchase group", xlabel="Share of sessions in group (%)", yticks=x, yticklabels=LABELS, xlim=(0, 100))
for ax in axes:
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=.18)
    ax.legend(frameon=False, loc="lower right", fontsize=9)
save(fig, "behavioral_reach", "Overlapping event-presence groups; no chronological or causal interpretation.")

# Relative sensitivity is distinct from changes in event composition.
fig, ax = plt.subplots(figsize=(10, 4.8))
fig.suptitle("Identical-record sensitivity by event type", fontsize=19, fontweight="bold")
bars = ax.barh(LABELS, summary.extra_record_pct, color=COLORS)
ax.invert_yaxis()
ax.set_xlabel("Extra identical records (% of raw events of that type)")
ax.bar_label(bars, fmt="%.2f%%", padding=4)
ax.set_xlim(0, max(1, float(summary.extra_record_pct.max()) * 1.2))
ax.grid(axis="x", alpha=.18)
save(fig, "event_count_sensitivity", "Extra copies are not necessarily logging errors; both count definitions are preserved.")
