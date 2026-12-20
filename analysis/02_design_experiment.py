"""
Step 2: define the experiment and write the assignment file.

This is the part to read first, because it fixes the rules before any outcome is looked at:

  1. A decision date, and a single eligibility rule applied as of that date.
  2. A stratified random split of the eligible list into a treatment arm and a holdout arm.
  3. A fixed outcome window, one primary metric, and one decision rule.

The holdout arm is never contacted. In this dataset nobody was contacted at all, so the
holdout arm's outcomes are simply what those customers actually did. The treatment arm is
simulated: each customer's chance of coming back is their stratum's real observed
reactivation rate multiplied by an assumed uplift. The uplift is an assumption, stated as
one, and it is varied in step 3.

Outputs
  data/experiment_assignments.csv   one row per eligible customer
  tables/design_pool.csv            pool size and composition
  tables/design_strata.csv          stratum sizes, real baseline rates, arm split
"""
import argparse
import os

import numpy as np
import pandas as pd

# Fixed before looking at any outcome. Changing any of these makes it a new experiment.
DECISION_DATE = pd.Timestamp("2011-03-01")
PRIOR_WINDOW_DAYS = 365      # must have bought at least once in the year before the decision date
QUIET_DAYS = 90              # must have bought nothing in the 90 days before it
OUTCOME_WINDOW_DAYS = 90     # measurement window after the decision date
HOLDOUT_SHARE = 0.5
UPLIFT = 1.20                # assumed relative lift in reactivation for contacted customers
SEED_ASSIGN = 20110301
SEED_SIM = 20110302


def spend_band(x: float) -> str:
    if x < 250:
        return "under 250"
    if x < 750:
        return "250 to 749"
    return "750 plus"


def recency_band(days: int) -> str:
    return "91 to 180 days" if days <= 180 else "181 to 365 days"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--transactions", default="data/clean_transactions.csv.gz")
    ap.add_argument("--out", default="data/experiment_assignments.csv")
    args = ap.parse_args()

    tx = pd.read_csv(args.transactions, parse_dates=["invoice_date"])
    inv = (tx.groupby(["customer_id", "invoice"], as_index=False)
             .agg(purchase_date=("invoice_date", "min"), revenue=("revenue", "sum")))

    as_of = DECISION_DATE
    prior_start = as_of - pd.Timedelta(days=PRIOR_WINDOW_DAYS)
    quiet_start = as_of - pd.Timedelta(days=QUIET_DAYS)
    window_end = as_of + pd.Timedelta(days=OUTCOME_WINDOW_DAYS)

    prior = inv[(inv.purchase_date >= prior_start) & (inv.purchase_date < as_of)]
    quiet = inv[(inv.purchase_date >= quiet_start) & (inv.purchase_date < as_of)]

    buyers = set(prior.customer_id.unique())
    recently_active = set(quiet.customer_id.unique())
    eligible = sorted(buyers - recently_active)

    hist = (prior.groupby("customer_id")
                 .agg(last_purchase=("purchase_date", "max"),
                      revenue_365=("revenue", "sum"),
                      invoices_365=("invoice", "count"))
                 .loc[eligible]
                 .reset_index())

    hist["recency_days"] = (as_of - hist["last_purchase"]).dt.days
    hist["recency_band"] = hist["recency_days"].map(recency_band)
    hist["spend_band"] = hist["revenue_365"].map(spend_band)
    hist["stratum"] = hist["recency_band"] + " / " + hist["spend_band"] + " GBP"

    # Real outcomes for everyone in the pool. Nobody was contacted, so this is the untreated
    # rate for the whole pool, and it is what the simulation is built on.
    after = inv[(inv.purchase_date >= as_of) & (inv.purchase_date < window_end)]
    after_by_customer = (after.groupby("customer_id")
                              .agg(window_revenue=("revenue", "sum"),
                                   first_purchase_after=("purchase_date", "min")))
    hist["reactivated_observed"] = hist["customer_id"].isin(after_by_customer.index).astype(int)
    hist["window_revenue_observed"] = (hist["customer_id"].map(after_by_customer["window_revenue"])
                                       .fillna(0.0).round(2))
    hist["days_to_return"] = (hist["customer_id"].map(after_by_customer["first_purchase_after"])
                              - as_of).dt.days

    # Stratified assignment: inside each stratum the customers are shuffled with a fixed seed
    # and split evenly. Stratifying keeps the arms balanced on recency and past spend, the two
    # things that move reactivation the most.
    rng = np.random.default_rng(SEED_ASSIGN)
    arm = pd.Series(index=hist.index, dtype=object)
    for _, idx in hist.groupby("stratum").groups.items():
        idx = np.array(sorted(idx))
        shuffled = rng.permutation(idx)
        n_holdout = int(round(len(shuffled) * HOLDOUT_SHARE))
        arm.loc[shuffled[:n_holdout]] = "holdout"
        arm.loc[shuffled[n_holdout:]] = "treatment"
    hist["arm"] = arm

    # Baseline hazard per stratum, from the real untreated pool, is the counterfactual
    # probability used to simulate the treatment arm. It is not the treatment arm's own
    # outcome, so nothing is fitted to the simulated result.
    base = hist.groupby("stratum")["reactivated_observed"].mean().rename("base_rate")
    hist = hist.merge(base, left_on="stratum", right_index=True, how="left")

    # Treatment arm simulation: one draw per customer at base rate times the assumed uplift.
    sim_rng = np.random.default_rng(SEED_SIM)
    treat = hist["arm"].eq("treatment")
    p_treat = np.minimum(0.95, hist.loc[treat, "base_rate"] * UPLIFT)
    hist.loc[treat, "treated_prob"] = p_treat.round(6)
    hist.loc[treat, "reactivated_simulated"] = (sim_rng.random(len(p_treat)) < p_treat.values).astype(int)
    hist.loc[~treat, "treated_prob"] = np.nan
    hist.loc[~treat, "reactivated_simulated"] = np.nan

    # Money and timing for the treatment arm come from real invoices. Every simulated
    # reactivator is matched to one real reactivator in the same stratum and takes that
    # customer's window revenue and that customer's day of return. The pairing keeps the
    # size of an order and the timing of it together, the way they occur in the data.
    real_react = hist[hist.reactivated_observed == 1]
    by_stratum = {s: g[["window_revenue_observed", "days_to_return"]].to_numpy()
                  for s, g in real_react.groupby("stratum")}
    overall = real_react[["window_revenue_observed", "days_to_return"]].to_numpy()
    match_rng = np.random.default_rng(SEED_SIM + 1)
    sim_rev = np.zeros(len(hist))
    sim_days = np.full(len(hist), np.nan)
    for i in hist.index[treat]:
        if hist.at[i, "reactivated_simulated"] == 1:
            candidates = by_stratum.get(hist.at[i, "stratum"], overall)
            rev, days = candidates[match_rng.integers(0, len(candidates))]
            sim_rev[i] = rev
            sim_days[i] = days
    hist["window_revenue_simulated"] = np.where(treat, np.round(sim_rev, 2), np.nan)
    hist["days_to_return_simulated"] = np.where(treat, sim_days, np.nan)

    # The measured arm outcomes: holdout is real, treatment is the simulated one.
    hist["reactivated"] = np.where(treat, hist["reactivated_simulated"], hist["reactivated_observed"])
    hist["window_revenue"] = np.where(treat, hist["window_revenue_simulated"], hist["window_revenue_observed"])

    # Date of return, so the monitoring view can show progress week by week. For the holdout
    # arm this is the real invoice date. For the treatment arm it is the decision date plus
    # the day of return of the real reactivator that customer was matched to.
    days = np.where(treat, hist["days_to_return_simulated"], hist["days_to_return"])
    return_date = as_of + pd.to_timedelta(days, unit="D")
    hist["return_date"] = np.asarray(return_date.strftime("%Y-%m-%d"))
    hist.loc[hist.reactivated != 1, "return_date"] = ""

    keep = ["customer_id", "arm", "stratum", "recency_band", "spend_band", "recency_days",
            "last_purchase", "revenue_365", "invoices_365", "base_rate", "treated_prob",
            "reactivated", "window_revenue", "return_date",
            "reactivated_observed", "window_revenue_observed"]
    out = hist[keep].sort_values(["stratum", "arm", "customer_id"])
    out.to_csv(args.out, index=False)

    os.makedirs("tables", exist_ok=True)
    strata = (out.groupby("stratum")
                 .agg(customers=("customer_id", "size"),
                      holdout=("arm", lambda s: int((s == "holdout").sum())),
                      treatment=("arm", lambda s: int((s == "treatment").sum())),
                      base_rate_real=("base_rate", "first"),
                      mean_revenue_365=("revenue_365", "mean"))
                 .reset_index())
    strata["mean_revenue_365"] = strata["mean_revenue_365"].round(2)
    strata["base_rate_real"] = strata["base_rate_real"].round(6)
    strata.to_csv("tables/design_strata.csv", index=False)

    pool = pd.DataFrame([
        {"item": "decision date", "value": str(as_of.date())},
        {"item": "prior purchase window start", "value": str(prior_start.date())},
        {"item": "quiet period start", "value": str(quiet_start.date())},
        {"item": "outcome window end", "value": str(window_end.date())},
        {"item": "eligible customers", "value": f"{len(out):,}"},
        {"item": "holdout arm", "value": f"{int((out.arm == 'holdout').sum()):,}"},
        {"item": "treatment arm", "value": f"{int((out.arm == 'treatment').sum()):,}"},
        {"item": "real reactivation rate, whole pool", "value": f"{out.reactivated_observed.mean():.4f}"},
        {"item": "real reactivation rate, holdout arm", "value": f"{out[out.arm == 'holdout'].reactivated_observed.mean():.4f}"},
        {"item": "assumed uplift on treatment", "value": f"{UPLIFT:.2f}x"},
        {"item": "assignment seed", "value": str(SEED_ASSIGN)},
        {"item": "simulation seed", "value": str(SEED_SIM)},
    ])
    pool.to_csv("tables/design_pool.csv", index=False)

    print(f"decision date {as_of.date()}, outcome window to {window_end.date()}")
    print(f"eligible customers: {len(out):,}")
    print(out.groupby("arm").agg(n=("customer_id", "size"),
                                 reactivation=("reactivated", "mean"),
                                 revenue=("window_revenue", "sum")).round(4).to_string())
    print()
    print(strata.to_string(index=False))


if __name__ == "__main__":
    main()
