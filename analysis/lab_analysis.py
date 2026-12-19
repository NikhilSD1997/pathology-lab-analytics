"""
Pathology Lab Analytics - Python analysis (pandas + matplotlib)

Reads the CSVs in /data, prints the key business numbers and saves
charts to /images.

Run:  python analysis/lab_analysis.py
"""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "images"
OUT.mkdir(exist_ok=True)

orders = pd.read_csv(DATA / "orders.csv", parse_dates=["order_datetime"])
items = pd.read_csv(DATA / "order_items.csv",
                    parse_dates=["sample_collected_at", "result_entered_at", "approved_at"])
tests = pd.read_csv(DATA / "tests.csv")
doctors = pd.read_csv(DATA / "doctors.csv")

items = items.merge(tests, on="test_code", how="left")
items["tat_hours"] = (items.approved_at - items.sample_collected_at).dt.total_seconds() / 3600
items["within_target"] = items.tat_hours <= items.tat_target_hours

plt.rcParams.update({"figure.dpi": 120, "axes.spines.top": False, "axes.spines.right": False})
BLUE = "#2563eb"


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name)
    plt.close(fig)


# ----------------------------------------------------------------- 1. KPIs
kpi = {
    "Orders": len(orders),
    "Tests performed": len(items),
    "Unique patients": orders.patient_id.nunique(),
    "Net revenue (Rs)": int(orders.net_amount.sum()),
    "Average bill (Rs)": round(orders.net_amount.mean()),
    "Tests per order": round(len(items) / len(orders), 2),
    "TAT within target (%)": round(100 * items.within_target.mean(), 1),
}
print("=== Headline KPIs (Oct-Dec 2025) ===")
for k, v in kpi.items():
    print(f"{k:<24}{v:>12,}" if isinstance(v, int) else f"{k:<24}{v:>12}")

# ------------------------------------------------------ 2. Daily order trend
daily = orders.set_index("order_datetime").resample("D").size()
fig, ax = plt.subplots(figsize=(9, 3.5))
ax.plot(daily.index, daily.values, color="#94a3b8", lw=1, label="Daily orders")
ax.plot(daily.index, daily.rolling(7).mean(), color=BLUE, lw=2.2, label="7-day average")
ax.set_title("Daily orders - Sundays dip sharply, Mondays peak")
ax.set_ylabel("Orders")
ax.legend(frameon=False)
save(fig, "01_daily_orders.png")

# ------------------------------------------------- 3. Department revenue
dept = items.groupby("department").price.sum().sort_values()
fig, ax = plt.subplots(figsize=(7, 3.8))
ax.barh(dept.index, dept.values / 1e5, color=BLUE)
ax.set_xlabel("Revenue at list price (Rs lakh)")
ax.set_title("Revenue by department")
save(fig, "02_department_revenue.png")

# --------------------------------------------------- 4. TAT by department
tat = (items.groupby("department")
       .agg(within=("within_target", "mean"), n=("test_code", "size"))
       .sort_values("within"))
print("\n=== % of tests reported within TAT target ===")
print((tat.within * 100).round(1).to_string())

# ------------------------------------------- 5. Breaches by weekday x hour
items["weekday"] = items.sample_collected_at.dt.day_name().str[:3]
items["hour"] = items.sample_collected_at.dt.hour
order_days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
heat = (1 - items.pivot_table(index="weekday", columns="hour",
                              values="within_target", aggfunc="mean")).reindex(order_days)
fig, ax = plt.subplots(figsize=(9, 3.6))
im = ax.imshow(heat.values * 100, aspect="auto", cmap="Reds")
ax.set_yticks(range(7), order_days)
ax.set_xticks(range(len(heat.columns)), heat.columns)
ax.set_xlabel("Hour sample was collected")
ax.set_title("% of tests that missed TAT target")
fig.colorbar(im, ax=ax, label="% breached")
save(fig, "03_tat_breach_heatmap.png")

# ------------------------------------------------------- 6. Busy hours
hours = orders.order_datetime.dt.hour.value_counts().sort_index()
fig, ax = plt.subplots(figsize=(8, 3.2))
ax.bar(hours.index, hours.values, color=BLUE)
ax.set_xlabel("Hour of day")
ax.set_ylabel("Orders")
ax.set_title("When patients arrive")
save(fig, "04_orders_by_hour.png")

# ----------------------------------------------- 7. Doctor referral concentration
ref = (orders.merge(doctors, on="doctor_id")
       .query("specialty != 'Walk-in'")
       .groupby("doctor_id").net_amount.sum().sort_values(ascending=False))
top10_share = 100 * ref.head(10).sum() / ref.sum()
print(f"\nTop 10 referring doctors bring {top10_share:.1f}% of referred revenue")

# ------------------------------------------------------ 8. Dengue season
ns1 = items[items.test_code == "NS1"].set_index("sample_collected_at")
weekly = ns1.resample("W-MON", label="left", closed="left").agg(
    tests=("test_code", "size"), positives=("is_abnormal", "sum"))
fig, ax = plt.subplots(figsize=(8, 3.2))
ax.bar(weekly.index, weekly.tests, width=5, color="#fca5a5", label="NS1 tests")
ax.bar(weekly.index, weekly.positives, width=5, color="#dc2626", label="Positive")
ax.set_title("Dengue NS1 tests per week")
ax.legend(frameon=False)
save(fig, "05_dengue_ns1_weekly.png")

# ------------------------------------------------------- 9. Repeat patients
visits = orders.groupby("patient_id").size()
repeat_pct = 100 * (visits > 1).mean()
spend = orders.groupby("patient_id").net_amount.sum().sort_values(ascending=False)
top25_share = 100 * spend.head(-(-len(spend) // 4)).sum() / spend.sum()
print(f"Repeat patients: {repeat_pct:.1f}% | top 25% of patients = {top25_share:.1f}% of revenue")

print(f"\nCharts saved to {OUT}")
