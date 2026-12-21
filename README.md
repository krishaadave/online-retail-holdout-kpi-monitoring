# Online retail: a holdout test and weekly retention monitoring

> ### This repo simulates a retention campaign on real public transaction data.
> **Nobody was contacted. No campaign ran. No company is involved.** The transaction data is
> real; the size of the intervention effect is an assumption, not a measurement. Read the
> design and the sensitivity table before quoting any number here.

This is an independent portfolio analysis on public data, and the campaign in it is a
simulation, not a real one. Nobody was contacted, no money was spent, and no company ran
this test. The dataset is the UCI Machine Learning Repository's Online Retail II: every
invoice line from a UK online giftware retailer between 1 December 2009 and 9 December 2011.
What is real is the data, the customer list, the holdout, the outcome window, the weekly
metrics and the money on each invoice. What is simulated is the effect of contacting a
lapsed customer: the treatment arm's results are generated from a stated assumption, and
the assumption is tested, varied and reported as an assumption throughout.

The point of the exercise is the measurement design, not the headline number. Anyone can
report that a win-back email "lifted reactivation by 28%". This repo shows what has to be
true before that sentence means anything: who was held out, how they were chosen, what
window was fixed in advance, how wide the interval is, how big an effect this list could
even detect, and how the answer changes when you drop the holdout.

## The question

The retailer has 5,824 identified customers and no subscription. Some stop buying. A
retention team's question is practical: **if we contact the customers who have gone quiet,
how many extra of them come back, what is that worth, and how would we know?**

## Data

| | |
|---|---|
| Source | UCI Machine Learning Repository, dataset 502, Online Retail II |
| Download | https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip |
| Dataset page | https://archive.ics.uci.edu/dataset/502/online+retail+ii |
| Licence | CC BY 4.0 |
| Citation | Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D |
| Coverage | 1 December 2009 to 9 December 2011, two worksheets, 1,067,371 rows |

The workbook is not committed here. `data/README.md` has the download step and
`data/sample_transactions.csv` shows the shape of the cleaned table with 20 real invoices.

After cleaning, the analysis works on **759,613 invoice lines, 35,818 invoices and 5,824
customers, worth GBP 16,556,340 in product revenue** over 24 complete months. The cleaning
rules and the row count each one removes are printed by `analysis/01_prepare_data.py`, and
they are the same rules as the companion cohort retention repo on the same dataset,
[online-retail-cohort-analysis](https://github.com/krishaadave/online-retail-cohort-analysis),
which is why the totals match exactly across the two repos: 759,613 invoice lines, 35,818
invoices, 5,824 customers and GBP 16,556,340 in both.

## The design, in plain words

| Decision | What was fixed, before any outcome was looked at |
|---|---|
| Decision date | 1 March 2011 |
| Who is in the list | Bought at least once in the 12 months to 28 February 2011, and bought nothing in the 90 days to 28 February 2011 |
| List size | 2,580 customers |
| Split | Random, 50/50, stratified on recency (91 to 180 days, 181 to 365 days) and on prior 12 month spend (under GBP 250, GBP 250 to 749, GBP 750 and over). Six strata, 1,290 customers per arm |
| Holdout | 1,290 customers, never contacted, counted the same way as everyone else |
| Treatment | 1,290 customers, contacted once with a win-back offer |
| Outcome window | 90 days, 1 March to 30 May 2011, fixed in advance |
| Primary metric | Share of the arm with at least one purchase in the window |
| Decision rule | Ship if the lower end of the 95% interval on incremental gross profit is above zero. One look, at week 13 |
| Seeds | assignment 20110301, simulation 20110302, both recorded in `data/experiment_assignments.csv` |

**Which customers were held out and why that makes the measurement honest.** The 1,290
holdout customers are a random half of the list, drawn inside each stratum, so they are the
same kind of customer as the 1,290 who were contacted: same recency, same past spend, same
season, same everything the data can see. They receive no contact. Whatever they do in the
90 days is what the contacted customers would have done anyway. The campaign's effect is the
difference between the two arms, and nothing else. Without them, the only available
comparison is "these customers spent nothing for 90 days before we contacted them and
GBP 197,283 after", which is not a comparison at all, because the 90 quiet days were the
entry ticket to the list.

**What is real and what is simulated.**

- Real: the customer list, the split, the holdout's outcomes, every invoice and every pound.
- Simulated: the treatment arm. Each contacted customer is given a chance of coming back
  equal to their stratum's real observed reactivation rate multiplied by an assumed uplift
  of **1.20x**, and one draw decides the outcome. Every simulated reactivator is then
  matched to a real reactivator in the same stratum and takes that customer's real order
  value and real day of return, so no money or timing in this repo is invented.
- The assumption is varied from 1.00x to 1.50x in `tables/uplift_sensitivity.csv`, and the
  cost and margin assumptions are varied in `tables/cost_scenarios.csv`.

## The weekly view a retention team would actually watch

Three metrics, all computed from real invoices, all weekly, all in `tables/weekly_kpis.csv`
and chart 1. The SQL is in `sql/experiment_queries.sql`.

1. **Weekly reactivation of the lapsed list.** Of the customers who are lapsed at the start
   of a week (bought in the previous 365 days, nothing in the previous 90), the share who
   buy during that week. Median 3.2% over the 90 weeks from 8 March 2010 to 21 November 2011,
   range 0% to 9.4%. The list itself moves between 179 and 2,717 customers, which is the
   point: the denominator changes every week, so the rate has to be read next to it.
2. **Revenue at risk.** The share of the trailing 12 months of revenue that sits with
   customers who have already been quiet for 91 days or more. Median 15.1% over the 103 weeks
   from 7 December 2009 to 21 November 2011. It peaks at 28.7% in the last week of February
   2011, when the November and December buyers have just crossed 91 days of silence, and falls
   to 12.9% by late November 2011.
3. **Returning customer share of revenue.** The share of the week's product revenue from
   customers who had bought before. Median 89.3% over the 101 weeks that had any revenue,
   7 December 2009 to 21 November 2011. This business is almost entirely a repeat business,
   which is why acquisition is not the lever here.

Two calendar facts are worth knowing before reading the series. The retailer has **no
invoices at all between 24 December 2010 and 3 January 2011**, so a weekly chart shows a
false collapse over that fortnight. And the first year is shape only, because the trailing
12 month lookback is still filling until December 2010.

The same reactivation metric, split by arm, is the monitoring chart for the test itself
(chart 3). The holdout line is real. The treatment line is simulated.

## The result

| | Holdout | Treatment (simulated) |
|---|---|---|
| Customers | 1,290 | 1,290 |
| Bought again within 90 days | 293 (22.7%) | 376 (29.2%) |
| Revenue in the window | GBP 148,974 | GBP 197,283 |
| Revenue per reactivator | GBP 508 | GBP 525 |

| Measure | Value | 95% interval |
|---|---|---|
| Difference in reactivation | **+6.4 percentage points** (1.28x) | +3.1 to +9.8 (score), +3.0 to +9.8 (bootstrap) |
| Difference, adjusted for stratum | +6.4 percentage points | +3.2 to +9.7 (Mantel-Haenszel) |
| Two sided p value | 0.0002 | |
| Incremental reactivations | 83, or 64 per 1,000 contacted | |
| Incremental revenue | **GBP 48,309** | GBP 13,202 to GBP 82,853 |
| Incremental gross profit, 35% margin, GBP 1.00 per contact | GBP 15,618 | not reported |

The decision rule set in advance needs the **lower end of a 95% interval on incremental gross
profit**, and that interval is not reported anywhere in this repo. The revenue interval is
there, and the point estimate of gross profit is there, but the interval on gross profit is
not, so this test does not answer its own rule: it reports an effect and leaves ship or no
ship open.

The assumed 1.20x on the pool's real 24.0% baseline implies 28.8%, and the simulation landed
at 29.2%. The holdout arm drew 22.7% against the same 24.0% baseline, which is ordinary
sampling noise in a 1,290 customer arm, and it is why the measured gap of 6.4 points is a
little wider than the 4.8 points the assumption implies. The interval is wide enough to
cover both readings, and that width is the honest part of the answer.

**What the holdout removes.** A reading without it credits the campaign with all GBP 197,283
of contacted revenue. The holdout says GBP 48,309 of that was going to happen anyway, and
the rest is the campaign. Chart 6 shows the two numbers side by side.

## The checks that make the number worth trusting

- **Balance.** The strata are split evenly by construction: 352 customers in the under GBP 250
  band in both arms, 518 against 519 in the middle band, 420 against 419 in the top band. On
  the underlying covariates the standardised
  differences are 0.06 for prior revenue, 0.07 for prior invoice count and 0.02 for recency,
  all inside the usual tolerance of 0.1 (chart 2, `tables/arm_balance.csv`).
- **A false positive check on real data.** Split the real pool at random 1,000 times with no
  intervention at all and apply the same test: **5.3% of splits come back significant**,
  which is what a calibrated 95% test should do. The mean absolute difference between two
  random halves is 1.34 points, which is the noise floor to keep in mind when reading any
  single week's gap (`tables/aa_test.csv`).
- **Power.** At 1,290 per arm and a 22.7% baseline, the smallest difference this design can
  detect with 80% power is **4.8 points, or a 1.21x lift**. The assumed 1.20x is 4.5 points on
  that baseline, just under the floor rather than on it. Simulating the whole design 500 times per effect size: a true 1.10x lift is
  detected 27% of the time, 1.15x 57%, 1.20x 81%, 1.25x 91% (chart 5,
  `tables/uplift_sensitivity.csv`). A list this size can prove a big effect and cannot prove
  a small one.
- **What a bigger list would need.** For a 1.10x effect, 5,523 customers per arm. For 1.15x,
  2,492. For 1.20x, 1,422 (`tables/power_requirements.csv`).
- **No peeking.** The weekly view in chart 3 shows the gap with an interval at every week.
  With 13 weekly looks and a naive "significant means decide" rule, the chance of a false
  positive somewhere in the sequence is about 49% even when the intervention does nothing.
  That is why the decision rule fixes one look at week 13.
- **Economics.** The campaign breaks even at a **2.3% relative lift** at GBP 1.00 per
  contact and a 35% margin, or 9.8% at GBP 3.00 per contact and a 25% margin
  (`tables/break_even_uplift.csv`). The measurement is far less sensitive than the money,
  which is the real finding for a team deciding what to do next.

## What I would do

Run this design on a real campaign before scaling any win-back: contact one half of a lapsed list, hold the other half out, fix one look at week 13 and the break-even bar before the first email goes. The cost is that the holdout half is deliberately not contacted, so the campaign gives up the incremental revenue on those customers to buy the measurement. The risk is that a list this size can only resolve a 1.21x lift, so a real 1.10x effect comes back null and reads as failure. With another month I would have the one thing this repo cannot produce: whether a campaign clears break-even on real contact rather than on an assumed 1.20x.

## Charts

**1. Three weekly retention measures** over the whole dataset. The grey band is the holiday
shutdown, when the retailer issued no invoices at all.

![Weekly KPIs](charts/01_weekly_kpis.png)

**2. Balance between the arms** inside each stratum, and on the covariates that move
reactivation.

![Arm balance](charts/02_arm_balance.png)

**3. The monitoring view.** Cumulative reactivation by week, holdout against treatment, with
95% intervals, and the gap at each week. Holdout is real, treatment is simulated.

![Monitoring](charts/03_monitoring_curve.png)

**4. The effect and its uncertainty**, as a difference in rate and as a bootstrap
distribution of incremental revenue.

![Effect](charts/04_effect_estimate.png)

**5. What this design can and cannot resolve.** Left: the smallest detectable effect against
list size. Right: the share of simulated runs that detect a true effect of each size.

![Power](charts/05_power_sensitivity.png)

**6. Why the holdout changes the answer.**

![Holdout versus naive](charts/06_holdout_vs_naive.png)

## Limits

Read these before quoting any number above.

- **The treatment arm is simulated.** The effect size is an assumption, chosen at 1.20x
  because it is roughly the smallest lift this list can detect. It is not evidence that a
  win-back email works. The interval describes the uncertainty in the comparison, not in the
  assumption; the sensitivity table describes the assumption.
- **The uplift is applied proportionally to every stratum.** That is why the biggest
  absolute gains land in the high spend, recently lapsed strata (+11.6 points and +10.9
  points) and the smallest in the low spend strata (+0.5 and +0.7 points). A real campaign
  might work better or worse in any one of them.
- **Revenue, not profit.** The dataset has no margin and no marketing cost. The GBP 1.00
  contact cost and the 35% gross margin are assumptions, shown in a grid so a reader can
  substitute their own.
- **No acquisition cost and no attribution.** There is no way to say what these customers
  would have cost to acquire, or which of their future orders the campaign influenced
  beyond the 90 day window.
- **"Lapsed" is behavioural.** 90 days of silence is a rule, not a status. For annual giftware
  buyers, a 90 day gap is normal, which is why the 181 to 365 day stratum still reactivates
  at 13% to 24% without any contact.
- **22.8% of rows remaining after duplicate removal have no customer ID** and are dropped, so guest checkouts are invisible and
  the totals are lower than the retailer's real revenue. Cancellations and returns are also
  removed, so revenue is gross of returns.
- **Two years, one retailer, one country.** 83.5% of revenue is UK. Nothing here generalises
  to another business without redoing the work.
- **One decision date.** 1 March 2011 was chosen because it leaves a clean 90 day window
  inside the data. A different date would give a different baseline and a different list.
- **The simulation assumes the holdout and the treatment are independent draws.** They are,
  because the treatment arm is generated separately. A real campaign would add its own
  operational noise: undelivered email, duplicate contacts, people who see the offer twice.
- **Slight imbalance on prior spend.** The treatment arm averages GBP 881 of prior 12 month
  revenue against GBP 809 in the holdout. The strata are balanced exactly; the within
  stratum means are not. The stratified estimate is reported next to the unadjusted one and
  they agree, but in a live test this would be a reason to adjust for the covariate.

Read [LIMITS.md](LIMITS.md) alongside the limits above: it separates what is real from what is simulated, and says what is not recorded anywhere.

## Repo structure

```
.
├── README.md
├── requirements.txt
├── analysis/
│   ├── 01_prepare_data.py       # workbook to one clean transaction table, with row counts per rule
│   ├── 02_design_experiment.py  # eligibility, strata, randomisation, simulated treatment arm
│   ├── 03_measure.py            # runs the SQL, estimates the effect, checks the design
│   └── 04_charts.py             # draws the committed charts
├── sql/
│   └── experiment_queries.sql   # eligibility, balance, outcomes, weekly KPIs, weekly curve
├── charts/                      # committed PNG charts used above
├── tables/                      # every number in this README, as CSV
├── docs/
│   ├── experiment_protocol.md   # the rules, fixed before the result was looked at
│   └── one_page_readout.md      # the one page version
└── data/
    ├── README.md                # where to download the dataset
    ├── sample_transactions.csv  # 20 real invoices, for shape only
    └── experiment_assignments.csv  # the 2,580 row assignment file, with seeds
```

## How to run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# download online_retail_II.xlsx from the link in data/README.md
# and put it at data/online_retail_II.xlsx

python3 analysis/01_prepare_data.py      # reads the 43.5 MB workbook
python3 analysis/02_design_experiment.py # about 1 second
python3 analysis/03_measure.py           # about 10 seconds, writes tables/
python3 analysis/04_charts.py            # about 2 seconds, writes charts/
```

Tested on Python 3.10 with pandas 2.3, numpy 2.2 and matplotlib 3.10. The SQL runs on SQLite
through Python's standard library, so no database server is needed. Everything is seeded, so
the tables and charts reproduce exactly.

## Licence and credit

The dataset is CC BY 4.0, cited above. The analysis code in this repo is offered under the
MIT licence. This is not client work and was not commissioned by anyone.
