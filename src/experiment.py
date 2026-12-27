import numpy as np
import pandas as pd
from scipy import stats
from metrics import RAW, OUT, LAUNCH, build_orders

rng = np.random.default_rng(42)  # same result on every run
df, _ = build_orders()
users = pd.read_csv(RAW / "experiment_assignment.csv")[["customer_id", "experiment_group"]]
customers = pd.read_csv(RAW / "customers.csv")
users = users.merge(customers, on="customer_id", how="left", validate="1:1")
users = users.set_index("customer_id")

# Margin before the fixed store cost: free delivery does not change that rent
df["margin_before_store"] = df["margin"] + df["store_cost"]

pre = df[~df["since_launch"]]
post = df[df["since_launch"]]
night = post[post["period"] == "night"]
day = post[post["period"] == "day"]


def per_user(orders, column=None):
    g = orders.groupby("customer_id")
    s = g.size() if column is None else g[column].sum()
    return s.reindex(users.index, fill_value=0).astype(float)


free = (users["experiment_group"] == "free_delivery").to_numpy()


def compare(name, num, den=None, boots=3000):
    """Free minus control for sum(num) / sum(den), bootstrapping customers."""
    num = num.to_numpy()
    den = np.ones(len(num)) if den is None else den.to_numpy()
    values, samples = [], []
    for mask in (free, ~free):
        n, d = num[mask], den[mask]
        values.append(n.sum() / d.sum())
        draws = np.empty(boots)
        for i in range(boots):
            pick = rng.integers(0, len(n), len(n))
            draws[i] = n[pick].sum() / d[pick].sum()
        samples.append(draws)
    diff = values[0] - values[1]
    boot = samples[0] - samples[1]
    low, high = np.percentile(boot, [2.5, 97.5])
    p = 2 * stats.norm.sf(abs(diff) / boot.std(ddof=1))
    return {"metric": name, "free": values[0], "control": values[1], "diff": diff,
            "ci_low": low, "ci_high": high, "p_value": p}


# A. Randomisation: before launch the two groups should look the same
balance = pd.DataFrame([
    compare("pre orders per user", per_user(pre)),
    compare("pre GMV per user", per_user(pre, "gmv")),
    compare("pre AOV", per_user(pre, "gmv"), per_user(pre)),
])
city_p = stats.chi2_contingency(pd.crosstab(users["city"], users["experiment_group"])).pvalue
signup = pd.to_datetime(users["signup_date"])
signup_p = stats.ks_2samp(signup[free].astype("int64"), signup[~free].astype("int64")).pvalue
split_p = stats.binomtest(int(free.sum()), len(users), 0.5).pvalue

# B. Effects since launch
orderers = (per_user(night) > 0).astype(float)
effects = pd.DataFrame([
    compare("night conversion", orderers),
    compare("night orders per user", per_user(night)),
    compare("night AOV", per_user(night, "gmv"), per_user(night)),
    compare("night margin per order, before store cost",
            per_user(night, "margin_before_store"), per_user(night)),
    compare("night margin per user, before store cost",
            per_user(night, "margin_before_store")),
    compare("day orders per user", per_user(day)),
    compare("all margin per user, before store cost",
            per_user(post, "margin_before_store")),
])

# C. Novelty: lift in night orders for each week since launch
weekly = pd.DataFrame([
    {"week": week, **compare("night orders per user", per_user(w), boots=1000)}
    for week, w in night.groupby("week")
])
weekly["lift_pct"] = (weekly["free"] / weekly["control"] - 1) * 100

pd.DataFrame({"check": ["group split", "city mix", "signup date"],
              "p_value": [split_p, city_p, signup_p]}).to_csv(OUT / "exp_random.csv", index=False)
balance.to_csv(OUT / "exp_balance.csv", index=False)
effects.to_csv(OUT / "exp_effects.csv", index=False)
weekly.to_csv(OUT / "exp_weekly.csv", index=False)

pd.set_option("display.width", 200)
print(f"Group split p = {split_p:.3f} | city mix p = {city_p:.3f} | signup date p = {signup_p:.3f}")
print("\nBEFORE LAUNCH\n", balance.round(4).to_string(index=False))
print("\nSINCE LAUNCH\n", effects.round(4).to_string(index=False))
print("\nWEEKLY\n", weekly[["week", "free", "control", "lift_pct", "p_value"]].round(4).to_string(index=False))
