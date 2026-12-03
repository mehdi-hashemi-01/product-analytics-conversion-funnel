from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "tables"
FIGURE_DIR = ROOT / "assets" / "figures"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

validation = pd.read_csv(REPORT_DIR / "04_validation.csv")
if validation.empty or not validation["status"].eq("PASS").all():
    raise ValueError("Stage 04 validation did not pass. Run 04_build_session_features.py.")

monthly = pd.read_csv(REPORT_DIR / "04_monthly_sessions.csv").sort_values("session_month")
duration = pd.read_csv(REPORT_DIR / "04_session_duration.csv").sort_values("bucket_order")
activity = pd.read_csv(REPORT_DIR / "04_session_activity.csv")
presence = pd.read_csv(REPORT_DIR / "04_session_event_presence.csv")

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


def save_figure(fig, filename, note):
    fig.text(0.5, 0.015, note, ha="center", color=SLATE, fontsize=10)
    fig.tight_layout(rect=(0, 0.055, 1, 0.93))
    fig.savefig(FIGURE_DIR / filename, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {filename}", flush=True)


print("Stage 04 - Session feature figures", flush=True)

# Month is the first observed eligible event, not the event source month.
month_labels = pd.to_datetime(monthly["session_month"]).dt.strftime("%b %Y")
fig, axes = plt.subplots(1, 2, figsize=(13, 6), facecolor="white")

ax = axes[0]
bars = ax.bar(month_labels, monthly["sessions"], color=TEAL, width=0.64)
ax.bar_label(bars, labels=[compact(v) for v in monthly["sessions"]],
             padding=4, color="#334155", fontsize=10)
ax.set_ylim(0, max(1, monthly["sessions"].max() * 1.18))
ax.yaxis.set_major_formatter(FuncFormatter(compact))
ax.set_ylabel("Sessions")
ax.set_title("Sessions by first observed month", loc="left", fontweight="bold")
ax.tick_params(axis="x", rotation=25)
ax.grid(axis="y", alpha=0.17)
ax.set_axisbelow(True)

ax = axes[1]
ax.plot(month_labels, monthly["median_duration_seconds"] / 60,
        marker="o", linewidth=2, label="Median", color=TEAL)
ax.plot(month_labels, monthly["p90_duration_seconds"] / 60,
        marker="o", linewidth=2, label="90th percentile", color=BLUE)
ax.set_ylim(bottom=0)
ax.set_ylabel("Observed duration (minutes)")
ax.set_title("Typical duration and upper tail", loc="left", fontweight="bold")
ax.tick_params(axis="x", rotation=25)
ax.legend(frameon=False)
ax.grid(axis="y", alpha=0.17)
ax.set_axisbelow(True)

fig.suptitle("Monthly session profile", fontsize=18, fontweight="bold")
save_figure(fig, "04_monthly_sessions.png",
            "A session is assigned once, to the UTC month of its first eligible observed event.")

# Duration and count distributions describe engagement without inferring order.
fig, axes = plt.subplots(1, 2, figsize=(14, 6.4), facecolor="white")

ax = axes[0]
bars = ax.barh(duration["duration_bucket"], duration["session_pct"],
               color=TEAL, height=0.62)
ax.bar_label(bars, fmt="%.1f%%", padding=4, color="#334155", fontsize=10)
ax.set_xlim(0, max(1, duration["session_pct"].max() * 1.23))
ax.invert_yaxis()
ax.set_xlabel("Share of sessions (%)")
ax.set_title("Observed duration", loc="left", fontweight="bold")
ax.grid(axis="x", alpha=0.17)
ax.set_axisbelow(True)

ax = axes[1]
raw = activity[activity["count_basis"] == "raw_events"].sort_values("bucket_order")
distinct = activity[activity["count_basis"] == "distinct_records"].sort_values("bucket_order")
positions = list(range(len(raw)))
ax.barh([p - 0.19 for p in positions], raw["session_pct"], height=0.35,
        color=TEAL, label="Raw events")
ax.barh([p + 0.19 for p in positions], distinct["session_pct"], height=0.35,
        color=SLATE, label="Distinct records")
ax.set_yticks(positions, raw["event_count_bucket"])
ax.invert_yaxis()
ax.set_xlabel("Share of sessions (%)")
ax.set_ylabel("Events or records per session")
ax.set_title("Activity count sensitivity", loc="left", fontweight="bold")
ax.legend(frameon=False, loc="best")
ax.grid(axis="x", alpha=0.17)
ax.set_axisbelow(True)

fig.suptitle("Session engagement distributions", fontsize=18, fontweight="bold")
save_figure(fig, "04_session_engagement.png",
            "Duration is last minus first observed event; 0 seconds does not imply a known bounce.")

# Presence combinations are mutually exclusive but not ordered journeys.
presence = presence.sort_values("sessions", ascending=True)
colors = [GREEN if value else SLATE for value in presence["has_purchase"]]
fig, ax = plt.subplots(figsize=(12, max(5.5, 0.42 * len(presence) + 2.4)),
                       facecolor="white")
bars = ax.barh(presence["event_presence"], presence["session_pct"], color=colors, height=0.64)
ax.bar_label(bars, fmt="%.2f%%", padding=5, color="#334155", fontsize=10)
ax.set_xlim(0, max(1, presence["session_pct"].max() * 1.23))
ax.set_xlabel("Share of eligible sessions (%)")
ax.set_title("Exact combinations of recorded event types", loc="left", fontsize=11, color=SLATE)
ax.grid(axis="x", alpha=0.17)
ax.set_axisbelow(True)
ax.legend(handles=[Patch(color=GREEN, label="Purchase present"),
                   Patch(color=SLATE, label="No purchase recorded")],
          frameon=False, loc="lower right")
fig.suptitle("Session event presence", fontsize=18, fontweight="bold")
save_figure(fig, "04_session_event_presence.png",
            "Combinations show event presence only and do not establish chronological order.")

print("Session feature figures completed.")
