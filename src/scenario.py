import numpy as np
import pandas as pd
from scipy import stats
from metrics import RAW, OUT, build_orders

rng = np.random.default_rng(42)
STORE_COST, NIGHTS = 2300, 56

df, _ = build_orders()
night = df[df["since_launch"] & (df["period"] == "night")].copy()
night["pre_store"] = night["margin"] + night["store_cost"]
users = pd.read_csv(RAW / "experiment_assignment.csv")
stores = pd.read_csv(RAW / "stores.csv")
night_stores = stores[stores["night_enabled"]].groupby("city").size()

rows = []
for group in ["control", "free_delivery"]:
    ids = users.loc[users["experiment_group"] == group, "customer_id"]
    scale = len(users) / len(ids)  # as if every user were in this group
    for city in ["Bengaluru", "Mumbai", "Hyderabad", "Gurugram", "All"]:
        part = night[night["experiment_group"] == group]
        if city != "All":
            part = part[part["city"] == city]
        fixed = STORE_COST * NIGHTS * (night_stores.sum() if city == "All"
                                       else night_stores[city])
        g = part.groupby("customer_id")["pre_store"]
        money = g.sum().reindex(ids, fill_value=0).to_numpy()
        count = g.size().reindex(ids, fill_value=0).to_numpy()
        value = (money.sum() * scale - fixed) / (count.sum() * scale)
        draws = []
        for _ in range(2000):  # bootstrap customers for a 95% range
            i = rng.integers(0, len(ids), len(ids))
            draws.append((money[i].sum() * scale - fixed) / (count[i].sum() * scale))
        low, high = np.percentile(draws, [2.5, 97.5])
        rows.append({"scenario": "all pay fee" if group == "control" else "all free",
                     "city": city, "margin_per_order": value,
                     "ci_low": low, "ci_high": high})

result = pd.DataFrame(rows)
result.to_csv(OUT / "scenario_city.csv", index=False)
print(result.round(2).to_string(index=False))

weekly = pd.read_csv(OUT / "exp_weekly.csv")
trend = stats.linregress(weekly["week"], weekly["lift_pct"])
print(f"\nLift trend: {trend.slope:.2f} points per week (p = {trend.pvalue:.4f})")
