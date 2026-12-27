from pathlib import Path
import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

expected = {
    "orders": 340249,
    "customers": 42000,
    "stores": 28,
    "riders": 240,
    "experiment_assignment": 42000,
    "cost_rider_by_hour": 24,
}

for name, rows in expected.items():
    df = pd.read_csv(RAW / f"{name}.csv")
    status = "OK" if len(df) == rows else "CHECK"
    print(f"{name}: {len(df)} rows, {df.shape[1]} columns -> {status}")

orders = pd.read_csv(RAW / "orders.csv")
print("\nMissing values:")
print(orders.isna().sum())
print("\nCity spellings:")
for city, count in orders["city"].value_counts().items():
    print(repr(city), count)