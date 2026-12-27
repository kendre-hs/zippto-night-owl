import pandas as pd
from metrics import RAW, OUT, build_orders

df, _ = build_orders()
raw = pd.read_csv(RAW / "orders.csv")
users = pd.read_csv(RAW / "experiment_assignment.csv")
# post = delivered orders since launch; night = post orders from 00:00 to 03:59 IST
SETUP = """post = df[df.since_launch]
night = post[post.period == 'night']
"""

QUESTIONS = [
 ("Delivered orders after cleaning", "result = len(df)"),
 ("Net GMV by city since launch (Rs)",
  "result = post.assign(net=post.gmv - post.refund).groupby('city').net.sum().sort_values(ascending=False).round(2)"),
 ("Night share of orders (%)", "result = round(len(night) / len(post) * 100, 2)"),
 ("Average order value, day and night (Rs)", "result = post.groupby('period').gmv.mean().round(2)"),
 ("On-time, day and night (%)", "result = (post.groupby('period').on_time.mean() * 100).round(2)"),
 ("Contribution margin per order (Rs)", "result = post.groupby('period').margin.mean().round(2)"),
 ("City with most negative night margin per order (Rs)",
  "by_city = night.groupby('city').margin.mean()\nresult = f'{by_city.idxmin()}: {by_city.min():.2f}'"),
 ("Night repeat rate (%)",
  "per_user = night.groupby('customer_id').size()\nresult = round((per_user >= 2).mean() * 100, 2)"),
 ("Refund rate, day and night (%)",
  "g = post.groupby('period')[['refund', 'gmv']].sum()\nresult = (g.refund / g.gmv * 100).round(2)"),
 ("Duplicate order rows removed", "result = int(raw.duplicated(['order_id', 'status']).sum())"),
 ("Raw rows stamped in UTC", "result = int(raw.created_at.str.endswith('Z').sum())"),
 ("Night orders per assigned user, and lift",
  "assigned = users.experiment_group.value_counts()\n"
  "orders = night.experiment_group.value_counts()\n"
  "rate = orders / assigned\n"
  "lift = (rate['free_delivery'] / rate['control'] - 1) * 100\n"
  "result = f\"free_delivery: {rate['free_delivery']:.4f}; control: {rate['control']:.4f}; lift: {lift:.2f}%\""),
]


def solve():
    rows = []
    for number, (question, query) in enumerate(QUESTIONS, 1):
        space = {"df": df, "raw": raw, "users": users, "pd": pd}
        exec(SETUP + query, space)
        value = space["result"]
        if isinstance(value, pd.Series):
            value = "; ".join(f"{k}: {v:,.2f}" for k, v in value.items())
        rows.append({"no": number, "question": question, "answer": str(value),
                     "query": SETUP + query})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    table = solve()
    table.to_csv(OUT / "answers.csv", index=False)
    for row in table.itertuples():
        print(f"Q{row.no}. {row.question}\n    {row.answer}")
