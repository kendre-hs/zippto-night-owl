import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
LAUNCH = pd.Timestamp("2026-09-28")
START = pd.Timestamp("2026-08-03")


def build_orders():
    """Delivered orders with every column needed for analysis (one row per order)."""
    clean = pd.read_parquet(OUT / "orders_clean.parquet")
    costs = json.loads((RAW / "cost_sheet.json").read_text())
    rider = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    stores = pd.read_csv(RAW / "stores.csv")
    groups = pd.read_csv(RAW / "experiment_assignment.csv")

    df = clean[clean["status"] == "DELIVERED"].copy()

    # Refund amount per original order, as a positive number
    refunds = clean[clean["status"] == "REFUNDED"]
    refunds = -refunds.groupby("original_order_id")["gmv"].sum()
    df["refund"] = df["order_id"].map(refunds).fillna(0)

    # Time columns
    df["hour"] = df["created_ist"].dt.hour
    df["date"] = df["created_ist"].dt.normalize()
    df["week"] = (df["date"] - START).dt.days // 7 + 1
    df["since_launch"] = df["created_ist"] >= LAUNCH
    df["period"] = np.where(df["hour"] < 4, "night", "day")
    df["hour_band"] = pd.cut(df["hour"], bins=[0, 4, 6, 22, 24], right=False,
                             labels=["00-04", "04-06", "06-22", "22-24"]).astype(str)
    df["on_time"] = df["delivered_minutes"] <= df["promised_minutes"]

    df = df.merge(groups[["customer_id", "experiment_group"]],
                  on="customer_id", how="left", validate="m:1")

    # Revenue and costs
    df["net_revenue"] = (costs["gross_margin_on_goods"] * (df["gmv"] - df["discount"])
                         + df["delivery_fee"])
    df["rider_cost"] = df["hour"].map(rider.set_index(rider.columns[0]).iloc[:, 0])
    df["packaging_cost"] = costs["packaging_cost_per_order"]

    night_stores = stores.loc[stores["night_enabled"], "store_id"]
    is_night = df["since_launch"] & (df["period"] == "night")
    assert df.loc[is_night, "store_id"].isin(night_stores).all()
    per_store_night = df[is_night].groupby(["store_id", "date"])["order_id"].transform("size")
    df["store_cost"] = 0.0
    df.loc[is_night, "store_cost"] = (
        costs["night_store_cost_per_store_per_night_inr"] / per_store_night)

    df["margin"] = (df["net_revenue"] - df["rider_cost"]
                    - df["packaging_cost"] - df["store_cost"])
    assert df["margin"].notna().all()

    # Store-nights with no orders still cost money
    nights = (df["date"].max() - LAUNCH).days + 1
    used = df[is_night].groupby(["store_id", "date"]).ngroups
    empty = len(night_stores) * nights - used
    assert np.isclose(df["store_cost"].sum(),
                      used * costs["night_store_cost_per_store_per_night_inr"])
    return df, empty * costs["night_store_cost_per_store_per_night_inr"]


if __name__ == "__main__":
    df, empty_cost = build_orders()
    df.to_parquet(OUT / "orders_metrics.parquet", index=False)

    post = df[df["since_launch"]]
    cols = ["net_revenue", "rider_cost", "packaging_cost", "store_cost", "margin", "refund"]
    print("Per order, since launch:")
    print(post.groupby("period")[cols].mean().round(2).T.to_string())
    print("\nOrders:")
    print(post["period"].value_counts().to_string())
    print(f"\nCost of store-nights with no orders: {empty_cost:,.0f}")
    print(f"Total night store cost: {post['store_cost'].sum() + empty_cost:,.0f}")
