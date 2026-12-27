from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
COLORS = {"night": "#5B6FD6", "day": "#D9982E"}
LOSS = "background-color: rgba(214, 69, 69, 0.22)"
st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")


@st.cache_data
def load():
    cols = ["order_id", "customer_id", "store_id", "city", "created_ist", "week", "since_launch",
            "period", "hour_band", "experiment_group", "gmv", "discount", "delivery_fee",
            "net_revenue", "rider_cost", "packaging_cost", "store_cost", "margin", "on_time"]
    return pd.read_parquet(DATA / "orders_metrics.parquet", columns=cols)


@st.cache_data
def load_csv(name):
    return pd.read_csv(DATA / name)


def rupees(x):
    return f"-₹{abs(x):,.2f}" if x < 0 else f"₹{x:,.2f}"


def p_text(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def red_if_negative(v):
    return LOSS if pd.notna(v) and v < 0 else ""


df = load()
night_stores = set(df.loc[df.store_cost > 0, "store_id"])

st.sidebar.header("Filters")
all_cities = sorted(df.city.unique())
all_bands = sorted(df.hour_band.unique())
cities = st.sidebar.multiselect("City", all_cities, all_cities)
bands = st.sidebar.multiselect("Hour band (IST)", all_bands, all_bands)
st.sidebar.caption("No delivered orders fall between 04:00 and 06:00.")
weeks = st.sidebar.slider("Week (night launch = week 9)", 1, 16, (9, 16))
groups = st.sidebar.multiselect("Experiment group", ["free_delivery", "control"],
                                ["free_delivery", "control"])

view = df[df.city.isin(cities) & df.hour_band.isin(bands)
          & df.week.between(*weeks) & df.experiment_group.isin(groups)]

st.title("🦉 Zippto Night Owl: do late-night orders make money?")

# Headline: all cities since launch, not affected by filters
base = df[df.since_launch].groupby("period").margin.mean()
st.error(f"**No. Each night order loses {rupees(abs(base['night']))}; each day order earns "
         f"{rupees(base['day'])}.** (All cities since launch, filters not applied.)")
st.markdown("**Proposed action:** end free night delivery, keep Bengaluru and Mumbai under close "
            "watch, and pause or redesign nights in Hyderabad and Gurugram.")

if view.empty:
    st.warning("No orders match these filters.")
    st.stop()

overview, economics, experiment, drill, quality, answers, advice = st.tabs(
    ["Overview", "Unit economics", "Experiment", "Drill-down", "Data quality", "12 questions", "Recommendations"])

with overview:
    per_customer = view.groupby("customer_id").size()
    kpis = [("Orders", f"{len(view):,}"),
            ("GMV", f"₹{view.gmv.sum() / 1e7:.2f} cr"),
            ("AOV", rupees(view.gmv.mean())),
            ("Margin per order", rupees(view.margin.mean())),
            ("Repeat rate", f"{(per_customer >= 2).mean():.2%}"),
            ("On-time", f"{view.on_time.mean():.2%}")]
    for column, (label, value) in zip(st.columns(6), kpis):
        column.metric(label, value, border=True)
    st.subheader("Day vs night")
    split = view.groupby("period").agg(
        Orders=("order_id", "size"), AOV=("gmv", "mean"),
        Margin=("margin", "mean"), OnTime=("on_time", "mean"))
    split = split.rename(columns={"Margin": "Margin per order", "OnTime": "On-time"})
    st.dataframe(split.style.format({"Orders": "{:,}", "AOV": rupees,
                                     "Margin per order": rupees, "On-time": "{:.2%}"})
                 .map(red_if_negative, subset=["Margin per order"]))
    weekly = view.groupby(["week", "period"]).agg(
        orders=("order_id", "size"), margin=("margin", "mean")).reset_index()
    for column, (y, title) in zip(st.columns(2), [("orders", "Orders by week"),
                                                 ("margin", "Margin per order by week (₹)")]):
        fig = px.line(weekly, x="week", y=y, color="period", markers=True,
                      color_discrete_map=COLORS, title=title,
                      labels={"week": "Week", y: "", "period": ""})
        fig.update_yaxes(rangemode="tozero")
        column.plotly_chart(fig)

with advice:
    st.caption("Based on all cities since launch. The sidebar filters do not apply.")
    st.subheader("What we recommend")
    for r in load_csv("recommendations.csv").to_dict("records"):
        with st.container(border=True):
            st.markdown(f"**{r['No']}. {r['Recommendation']}**")
            st.write(f"Why: {r['Why']}")
            st.caption(f"Track: {r['How to measure']}")
    st.info("Review after 8 weeks. Keep nights in Bengaluru and Mumbai only if night margin "
            "after refunds reaches zero or better. These are proposals to test, not guarantees.")

with economics:
    means = view[["gmv", "discount", "delivery_fee", "net_revenue", "rider_cost",
                  "packaging_cost", "store_cost", "margin"]].mean()
    # Net revenue keeps 22% of (GMV - discount), so the rest is the cost of goods
    goods = means.gmv - means.discount + means.delivery_fee - means.net_revenue
    steps = [means.gmv, -means.discount, -goods, means.delivery_fee, means.net_revenue,
             -means.rider_cost, -means.packaging_cost, -means.store_cost, means.margin]
    fig = go.Figure(go.Waterfall(
        x=["GMV", "Discount", "Cost of goods", "Delivery fee", "Net revenue",
           "Rider", "Packaging", "Night store", "Margin"],
        measure=["absolute", "relative", "relative", "relative", "total",
                 "relative", "relative", "relative", "total"],
        y=steps, text=[rupees(v) for v in steps], textposition="outside"))
    fig.update_layout(title="From GMV to margin, per order", height=480)
    fig.update_yaxes(range=[min(0, means.margin * 1.5), means.gmv * 1.15])
    st.plotly_chart(fig)
    st.subheader("Margin per order: city × hour band")
    table = view.pivot_table(index="city", columns="hour_band", values="margin", aggfunc="mean")
    st.dataframe(table.style.format(rupees, na_rep="–").map(red_if_negative))
    st.caption("Red cells are losses. Night store cost is shared equally across each "
               "store-night's orders. Refunds are not deducted from margin.")

with experiment:
    st.caption("All cities and all weeks since launch. The sidebar filters do not apply.")
    st.subheader("Free delivery vs control")
    rows = []
    for r in load_csv("exp_effects.csv").itertuples():
        if "conversion" in r.metric:
            f = lambda v: f"{v:.2%}"
        elif "orders per user" in r.metric:
            f = lambda v: f"{v:.3f}"
        else:
            f = rupees
        rows.append({"Metric": r.metric[0].upper() + r.metric[1:], "Free delivery": f(r.free),
                     "Control": f(r.control), "Difference": f(r.diff),
                     "95% range": f"{f(r.ci_low)} to {f(r.ci_high)}",
                     "p-value": p_text(r.p_value)})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    lift = load_csv("exp_weekly.csv")
    fig = px.bar(lift, x="week", y="lift_pct", text=lift.lift_pct.round(1).add(0).map("{:.1f}%".format),
                 title="Free delivery lift in night orders fades to zero by week 16",
                 labels={"week": "Week", "lift_pct": "Lift (%)"})
    fig.update_traces(marker_color=COLORS["night"], textposition="outside")
    st.plotly_chart(fig)
    st.subheader("Night margin per order by city (scenario)")
    st.caption("An estimate if all users behaved like one group. Store cost stays fixed; "
               "refunds are not deducted. Bengaluru's profit disappears if they are.")
    sc = load_csv("scenario_city.csv")
    sc = sc.rename(columns={"scenario": "Scenario", "city": "City", "ci_low": "Low (95%)",
                            "ci_high": "High (95%)", "margin_per_order": "Margin per order"})
    money = ["Margin per order", "Low (95%)", "High (95%)"]
    st.dataframe(sc.style.format(rupees, subset=money)
                 .map(red_if_negative, subset=["Margin per order"]), hide_index=True)
    st.subheader("Do night users order more in the day?")
    st.caption("Day orders per user, 8 weeks before and after launch. No clear increase. "
               "Night users chose to order at night, so this does not prove cause.")
    st.dataframe(load_csv("habit.csv").round(3), hide_index=True)
    with st.expander("Randomisation and balance checks"):
        st.dataframe(load_csv("exp_random.csv").round(3), hide_index=True)
        st.dataframe(load_csv("exp_balance.csv").round(3), hide_index=True)

with drill:
    city = st.selectbox("City", sorted(view.city.unique()))
    in_city = view[view.city == city]
    by_store = in_city.groupby("store_id").agg(
        orders=("order_id", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
        margin=("margin", "mean"), on_time=("on_time", "mean"))
    by_store.insert(0, "night", ["Yes" if s in night_stores else "No" for s in by_store.index])
    by_store.columns = ["Night store", "Orders", "GMV", "AOV", "Margin per order", "On-time"]
    st.dataframe(by_store.style.format({"Orders": "{:,}", "GMV": rupees, "AOV": rupees,
                                        "Margin per order": rupees, "On-time": "{:.1%}"})
                 .map(red_if_negative, subset=["Margin per order"]))
    store = st.selectbox("Store", by_store.index)
    orders = in_city[in_city.store_id == store].sort_values("created_ist", ascending=False)
    st.caption(f"Latest {min(500, len(orders)):,} of {len(orders):,} orders")
    st.dataframe(orders.head(500)[["order_id", "created_ist", "hour_band", "experiment_group",
                                   "gmv", "discount", "delivery_fee", "margin", "on_time"]]
                 .round(2), hide_index=True)

with quality:
    st.caption("Counts for the full raw data. The sidebar filters do not apply.")
    fixes = {
        "City spellings fixed": "Stripped spaces, lowercased, mapped 13 spellings to 4 cities",
        "UTC timestamps converted to IST": "Added 5 h 30 min to legacy_pos rows",
        "Duplicate rows removed": "Kept one row per order_id and status",
        "Test orders removed": "Dropped rows flagged is_test",
        "Refunds linked to orders": "Removed the -R suffix to find the original order",
        "Cancelled orders excluded from metrics": "Left out of delivered-order metrics",
        "Refund rows moved onto their orders": "Refund amount stored on the original order",
    }
    log = load_csv("cleaning_log.csv")
    log.insert(1, "how we fixed it", log["step"].map(fixes))
    st.table(log.set_index("step"))

with answers:
    st.caption("Fixed answers from the brief's definitions. The sidebar filters do not apply.")
    table = load_csv("answers.csv")
    st.table(table.set_index("no")[["question", "answer"]].astype(str))
    number = st.selectbox("Show the query for question", table["no"])
    st.code(table.loc[table["no"] == number, "query"].iloc[0], language="python")
