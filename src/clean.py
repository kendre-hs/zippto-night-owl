from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

orders = pd.read_csv(RAW / "orders.csv")
stores = pd.read_csv(RAW / "stores.csv")
log = []


def record(step, affected, before, after):
    log.append({"step": step, "rows_affected": int(affected),
                "rows_before": before, "rows_after": after})


# 1. City spellings: remove spaces, lowercase, then map
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
clean_city = orders["city"].str.strip().str.lower().map(city_map)
assert clean_city.notna().all(), "Unknown city spelling"
record("City spellings fixed", (clean_city != orders["city"]).sum(), len(orders), len(orders))
orders["city"] = clean_city
store_city = orders["store_id"].map(stores.set_index("store_id")["city"])
assert (orders["city"] == store_city).all(), "Order city differs from store city"

# 2. Time zones: legacy_pos is UTC, app is already IST
assert set(orders["source_system"]) == {"app", "legacy_pos"}
is_utc = orders["source_system"] == "legacy_pos"
assert (orders["created_at"].str.endswith("Z") == is_utc).all(), "Z suffix mismatch"
text = orders["created_at"].str.replace("T", " ").str.rstrip("Z")
orders["created_ist"] = pd.to_datetime(text, format="%Y-%m-%d %H:%M:%S")
orders.loc[is_utc, "created_ist"] += pd.Timedelta(hours=5, minutes=30)
record("UTC timestamps converted to IST", is_utc.sum(), len(orders), len(orders))

# 3. Duplicates: same order_id and status (done first, so all copies are counted)
keys = ["order_id", "status"]
same = ["customer_id", "store_id", "rider_id", "city", "created_ist",
        "gmv", "discount", "delivery_fee"]
dup = orders[orders.duplicated(keys, keep=False)]
assert (dup.groupby(keys)[same].nunique() <= 1).all().all(), "Duplicate copies disagree"
before = len(orders)
orders = orders.sort_values(keys + ["source_system"]).drop_duplicates(keys)
record("Duplicate rows removed", before - len(orders), before, len(orders))

# 4. Test orders (distinct rows left after removing duplicates)
before = len(orders)
orders = orders[~orders["is_test"]]
record("Test orders removed", before - len(orders), before, len(orders))

# 5. Refunds: link each one to its original order
is_refund = orders["status"] == "REFUNDED"
orders["original_order_id"] = orders["order_id"].str.replace(r"-R$", "", regex=True)
delivered_ids = set(orders.loc[orders["status"] == "DELIVERED", "order_id"])
assert orders.loc[is_refund, "original_order_id"].isin(delivered_ids).all(), "Unlinked refund"
assert (orders.loc[is_refund, "gmv"] < 0).all(), "Refund is not negative"
record("Refunds linked to orders", is_refund.sum(), len(orders), len(orders))

# 6. What the delivered-order metrics leave out
cancelled = (orders["status"] == "CANCELLED").sum()
record("Cancelled orders excluded from metrics", cancelled,
       len(orders), len(orders) - cancelled)
record("Refund rows moved onto their orders", is_refund.sum(),
       len(orders) - cancelled, len(orders) - cancelled - is_refund.sum())

# Save
delivered = (orders["status"] == "DELIVERED").sum()
assert delivered == 316981, f"Unexpected delivered count: {delivered}"
orders.to_parquet(OUT / "orders_clean.parquet", index=False)
log = pd.DataFrame(log)
log.to_csv(OUT / "cleaning_log.csv", index=False)

print(log.to_string(index=False))
print("\nRows by status:")
print(orders["status"].value_counts().to_string())
print("\nRows by city:")
print(orders["city"].value_counts().to_string())
print("\nAll checks passed.")
