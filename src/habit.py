"""Did night delivery make people order more in the day?"""
import numpy as np
import pandas as pd
from metrics import RAW, OUT, build_orders

df, _ = build_orders()
day = df[df["period"] == "day"]
users = pd.read_csv(RAW / "customers.csv")["customer_id"]


def count(rows):
    return rows.groupby("customer_id").size().reindex(users, fill_value=0)


t = pd.DataFrame({"before": count(day[~day["since_launch"]]),
                  "after": count(day[day["since_launch"]])})
night_users = df.loc[df["since_launch"] & (df["period"] == "night"), "customer_id"]
t["night_user"] = t.index.isin(night_users)
t["change"] = t["after"] - t["before"]

summary = t.groupby("night_user")[["before", "after", "change"]].mean()
summary.index = summary.index.map({True: "night users", False: "other users"})
summary.loc["all users"] = t[["before", "after", "change"]].mean()

# Compare night users with others who ordered about as much before launch
t["level"] = t["before"].clip(upper=12)
g = t.groupby(["level", "night_user"])["change"].mean().unstack()
weight = t[t["night_user"]]["level"].value_counts()
gap = g[True] - g[False]
matched = np.average(gap.dropna(), weights=weight.reindex(gap.dropna().index))

summary.to_csv(OUT / "habit.csv", index_label="group")
print("Day orders per user, 8 weeks before vs 8 weeks after")
print(summary.round(3).to_string())
print(f"\nExtra change for night users, matched on earlier orders: {matched:.3f}")
