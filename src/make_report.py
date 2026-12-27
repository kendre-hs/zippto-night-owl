"""Builds report/Zippto_Night_Owl_Report.pdf from the pipeline outputs."""
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle)
from metrics import ROOT, RAW, OUT, build_orders

df, _ = build_orders()
post = df[df.since_launch].copy()
night = post[post.period == "night"].copy()
night["pre"] = night.margin + night.store_cost
users = pd.read_csv(RAW / "experiment_assignment.csv")
ids = users[users.experiment_group == "control"]
scale = len(users) / len(ids)


def plan(refunds):
    """8-week night margin if Bengaluru and Mumbai stay open and everyone pays the fee."""
    part = night[(night.experiment_group == "control") & night.city.isin(["Bengaluru", "Mumbai"])]
    money = part.pre - (part.refund if refunds else 0)
    return money.sum() * scale - 8 * 56 * 2300


now, now_ref = night.margin.sum(), (night.margin - night.refund).sum()

css = getSampleStyleSheet()
for name in ("BodyText", "Bullet"):
    css[name].fontSize, css[name].leading = 9.5, 13
story = []


def money(x):
    return ("-" if x < 0 else "") + f"Rs {abs(x):,.0f}"


def h(text, level=2):
    story.append(Paragraph(text, css[f"Heading{level}" if level else "Title"]))


def para(text):
    story.append(Paragraph(text, css["BodyText"]))


def bullets(items):
    for item in items:
        story.append(Paragraph(item, css["Bullet"], bulletText="•"))


def table(rows, widths=None):
    cells = [[Paragraph(str(c), css["BodyText"]) for c in r] for r in rows]
    t = Table(cells, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EAF6")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(t)


# Page 1: CFO memo
h("CFO memo: Zippto Night Owl", 0)
para("<b>Decision:</b> end free night delivery now. Keep nights in Bengaluru and Mumbai on a "
     "time-limited trial with targets. Pause nights in Hyderabad and Gurugram, or redesign them "
     "(for example, fewer night stores).")
para(f"<b>Expected effect (estimate):</b> with the fee charged in 2 cities, an 8-week night "
     f"margin of {money(plan(False))}, compared with {money(now)} today.")
h("Evidence")
bullets([
    f"Nights lose money today: each night order loses Rs {-night.margin.mean():.2f}, while a "
    f"day order earns Rs {post[post.period == 'day'].margin.mean():.2f}. The 8-week night loss "
    f"is Rs {-now:,.0f}.",
    "The cities differ because of volume. A night store needs about 37 orders a night to cover "
    "Rs 2,300. With the fee charged we estimate about 42 in Bengaluru, 37 in Mumbai, "
    "22 in Hyderabad and 21 in Gurugram.",
    "Free delivery raised night orders by 14.85% overall, but the lift fell from 36.6% in week 9 "
    "to about 0% in week 16. Night margin per user was Rs 12.48 lower, before store cost.",
])
h("Risks")
bullets([
    f"Refunds are not in the headline margin. With them deducted, today is {money(now_ref)} and "
    f"the plan is {money(plan(True))}. The plan reduces the loss; it does not prove a profit.",
    "The estimate assumes all users behave like the control group and that no orders move "
    "between cities or into the day.",
    "We found no clear rise in daytime ordering, but only 8 weeks are observed and night users "
    "chose themselves. A longer-term habit cannot be ruled out.",
])
h("Next 8 weeks")
para("Stay in Bengaluru and Mumbai only if night margin after refunds reaches zero or better. "
     "Test a higher night fee or a minimum basket with a new randomised experiment.")
story.append(PageBreak())

h("Contents")
para("CFO memo (page 1); 1. Problem; 2. Data and approach; 3. Findings; 4. Recommendations; "
     "Appendices A to E: data quality, unit economics, experiment, 12 questions, AI judgment.")
h("1. The problem")
para("Zippto, a 10-minute grocery app, started delivering from midnight to 4 AM in 4 cities and "
     "waived the delivery fee for a random half of users. Finance believes nights lose money. "
     "Growth believes nights build a customer habit. This report tests both views.")
h("2. Data and approach")
para("We used 16 weeks of orders (340,249 raw rows), customers, stores, riders, the experiment "
     "groups and the cost sheet. Steps: clean the data, calculate the profit on each order, "
     "compare day with night and city with city, test the free delivery experiment, then decide.")
h("3. Findings")
bullets(["Each night order loses Rs 21.52; each day order earns Rs 97.17.",
         "Hyderabad and Gurugram lose the most: they have too few night orders per store.",
         "Free delivery added night orders at first, but the extra faded to about zero.",
         "We found no clear sign that night delivery made people order more in the day.",
         "Night delivery was on time more often than day delivery (80% against 67%)."])
h("4. Recommendations")
rec = pd.read_csv(OUT / "recommendations.csv")
table([list(rec.columns)] + rec.astype(str).values.tolist(), [25, 190, 170, 90])
para("These are proposals to test. Review after 8 weeks using night margin after refunds.")
story.append(PageBreak())

h("Appendix A. Data quality")
log = pd.read_csv(OUT / "cleaning_log.csv")
table([["Step", "Rows affected", "Rows before", "Rows after"]] +
      [[r.step, f"{r.rows_affected:,}", f"{r.rows_before:,}", f"{r.rows_after:,}"]
       for r in log.itertuples()], [220, 80, 80, 80])
para("Fixes: city text stripped, lowercased and mapped to 4 names; legacy_pos (UTC) moved +5:30 "
     "to IST; one row kept per order_id and status; is_test rows dropped; the -R suffix removed "
     "to link refunds. Duplicates are removed before test orders so that all copies are counted.")

h("Appendix B. Unit economics (since launch)")
para("Margin = 22% x (GMV - discount) + delivery fee - rider cost - Rs 7 packaging - night store "
     "cost. Rs 2,300 per store-night is shared over that store-night's orders.")
pivot = post.pivot_table(index="city", columns="hour_band", values="margin", aggfunc="mean")
table([["City (Rs per order)"] + list(pivot.columns)] +
      [[c] + [f"{v:.2f}" for v in row] for c, row in pivot.iterrows()])
para("No delivered orders fall between 04:00 and 06:00. Night orders are not margin-positive.")

h("Appendix C. Experiment: free delivery against control")
para("Randomisation: group split p = 0.341, city mix p = 0.492, signup date p = 0.021 (means "
     "about 3 days apart). Orders, GMV and AOV before launch show no significant difference. "
     "95% ranges come from bootstrapping customers.")
eff = pd.read_csv(OUT / "exp_effects.csv")
table([["Metric", "Free", "Control", "Difference (95% range)", "p"]] +
      [[r.metric, f"{r.free:.3f}", f"{r.control:.3f}",
        f"{r.diff:.3f} ({r.ci_low:.3f} to {r.ci_high:.3f})",
        "&lt;0.001" if r.p_value < 0.001 else f"{r.p_value:.3f}"]
       for r in eff.itertuples()], [170, 60, 60, 130, 45])
para("AOV and margin per order compare only users who ordered, so they are not pure causal "
     "effects. Novelty: the weekly lift fell about 4.3 points per week (p = 0.002). Night users' "
     "day orders moved from 3.454 to 3.439 per user; other users from 3.399 to 3.437.")

h("Appendix D. The 12 questions")
ans = pd.read_csv(OUT / "answers.csv")
table([["No", "Question", "Answer"]] +
      [[r.no, r.question, r.answer] for r in ans.itertuples()], [28, 190, 240])
para("The query for each answer is in src/questions.py and in data/processed/answers.csv. "
     "A refund takes the date and hour of its original order.")

h("Appendix E. AI judgment")
bullets([
    "Where AI helped: an AI assistant (Claude) drafted the plan, the pandas code, the dashboard "
    "and this report.",
    "How it was checked: scripts stop on failed assertions; the pipeline was rerun on my own "
    "computer and matched; the 12 answers were recalculated separately in SQL (by the AI).",
    "Where it was wrong: its first city mapping missed 'bengaluru ' and 'hyderabad ' because of "
    "trailing spaces. Comparing each order's city with its store's city exposed this.",
])

(ROOT / "report").mkdir(exist_ok=True)
SimpleDocTemplate(str(ROOT / "report" / "Zippto_Night_Owl_Report.pdf"), pagesize=A4,
                  leftMargin=50, rightMargin=50, topMargin=40, bottomMargin=40).build(story)
print("plan", plan(False), plan(True), "now", now, now_ref)
