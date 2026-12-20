"""
Step 3: measure the effect, put uncertainty around it, and check the design.

Everything that can be expressed as a set query runs as SQL from sql/experiment_queries.sql.
This script:

  1. loads the clean transactions and the assignment file into SQLite
  2. runs every query and writes each result to tables/
  3. estimates the effect of the intervention against the holdout, with confidence intervals
  4. checks the design: balance, a false positive check on the real data, power, and a
     sensitivity sweep over the assumed uplift
  5. prices the intervention under stated cost and margin assumptions, and finds the
     break-even uplift

Run after 01_prepare_data.py and 02_design_experiment.py.
"""
import math
import os
import sqlite3

import numpy as np
import pandas as pd

DECISION_DATE = "2011-03-01"
WINDOW_END = "2011-05-30"
WEEK_FIRST = "2009-12-07"
WEEK_LAST = "2011-11-21"

CONTACT_COST = 1.00     # GBP per contacted customer, assumption, not in the data
GROSS_MARGIN = 0.35     # share of revenue that is gross profit, assumption, not in the data
N_BOOT = 10000
N_AA = 1000
N_SIM_POWER = 500
Z_95 = 1.959963985


# ---------------------------------------------------------------- statistics helpers
def wilson(k: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval for a single proportion."""
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return centre - half, centre + half


def newcombe_diff(k1: int, n1: int, k2: int, n2: int) -> tuple[float, float]:
    """Newcombe hybrid score interval for the difference of two independent proportions.
    It behaves well when one arm has few events, which is the case in the first weeks."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1)
    l2, u2 = wilson(k2, n2)
    d = p1 - p2
    lo = d - np.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + np.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return lo, hi


def two_prop_p(k1: int, n1: int, k2: int, n2: int) -> float:
    """Two sided p value for a difference in proportions, pooled standard error."""
    p1, p2 = k1 / n1, k2 / n2
    p = (k1 + k2) / (n1 + n2)
    se = np.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = (p1 - p2) / se
    # normal survival function without scipy
    return float(2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2)))))


def bootstrap_diff(hold: pd.DataFrame, treat: pd.DataFrame, rng, n_boot=N_BOOT):
    """Bootstrap the arm difference in reactivation rate and in revenue per customer."""
    h_rate = hold["reactivated"].to_numpy()
    t_rate = treat["reactivated"].to_numpy()
    h_rev = hold["window_revenue"].to_numpy()
    t_rev = treat["window_revenue"].to_numpy()
    nh, nt = len(h_rate), len(t_rate)
    d_rate, d_rev = [], []
    for _ in range(n_boot):
        ih = rng.integers(0, nh, nh)
        it = rng.integers(0, nt, nt)
        d_rate.append(t_rate[it].mean() - h_rate[ih].mean())
        d_rev.append(t_rev[it].mean() - h_rev[ih].mean())
    return (np.percentile(d_rate, [2.5, 97.5]),
            np.percentile(d_rev, [2.5, 97.5]),
            np.std(d_rate), np.std(d_rev),
            np.array(d_rate), np.array(d_rev))


def mde(n_per_arm: int, p0: float, alpha: float = 0.05, power: float = 0.8) -> float:
    """Smallest absolute difference a two arm test can detect at the stated power."""
    z_a, z_b = 1.959963985, 0.841621234
    delta = (z_a + z_b) * np.sqrt(2 * p0 * (1 - p0) / n_per_arm)
    for _ in range(60):
        p1 = p0 + delta
        se = np.sqrt(p0 * (1 - p0) / n_per_arm + p1 * (1 - p1) / n_per_arm)
        delta = (z_a + z_b) * se
    return delta


def n_for_effect(p0: float, p1: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Customers per arm needed to detect a move from p0 to p1."""
    z_a, z_b = 1.959963985, 0.841621234
    se = np.sqrt(p0 * (1 - p0) + p1 * (1 - p1))
    return int(np.ceil(((z_a + z_b) * se / (p1 - p0)) ** 2))


# ---------------------------------------------------------------- sql plumbing
def load_queries(path: str) -> dict[str, str]:
    queries, name, buf = {}, None, []
    with open(path) as fh:
        for line in fh:
            if line.startswith("-- name:"):
                if name:
                    queries[name] = "\n".join(buf).strip().rstrip(";")
                name = line.split(":", 1)[1].strip()
                buf = []
            elif name is not None:
                buf.append(line)
    if name:
        queries[name] = "\n".join(buf).strip().rstrip(";")
    return queries


def build_db(tx_path: str, assign_path: str) -> sqlite3.Connection:
    tx = pd.read_csv(tx_path)
    tx["invoice_date"] = tx["invoice_date"].astype(str)
    assign = pd.read_csv(assign_path)
    con = sqlite3.connect(":memory:")
    tx.to_sql("transactions", con, index=False, chunksize=50000)
    assign.to_sql("assignments", con, index=False)
    con.execute("CREATE INDEX ix_tx_cust ON transactions(customer_id)")
    con.execute("CREATE INDEX ix_tx_date ON transactions(invoice_date)")
    con.execute("CREATE INDEX ix_as_cust ON assignments(customer_id)")
    return con


def main() -> None:
    os.makedirs("tables", exist_ok=True)
    rng = np.random.default_rng(7)

    con = build_db("data/clean_transactions.csv.gz", "data/experiment_assignments.csv")
    params = {"decision_date": DECISION_DATE, "window_end": WINDOW_END,
              "week_first": WEEK_FIRST, "week_last": WEEK_LAST}
    queries = load_queries("sql/experiment_queries.sql")

    results = {}
    for name, sql in queries.items():
        df = pd.read_sql_query(sql.format(**params), con)
        df.to_csv(f"tables/{name}.csv", index=False)
        results[name] = df
        print(f"{name}: {len(df)} rows")

    assign = pd.read_csv("data/experiment_assignments.csv")
    hold = assign[assign.arm == "holdout"].reset_index(drop=True)
    treat = assign[assign.arm == "treatment"].reset_index(drop=True)

    # ------------------------------------------------------------ primary estimate
    k_h, n_h = int(hold.reactivated.sum()), len(hold)
    k_t, n_t = int(treat.reactivated.sum()), len(treat)
    p_h, p_t = k_h / n_h, k_t / n_t
    diff = p_t - p_h
    lo_nc, hi_nc = newcombe_diff(k_t, n_t, k_h, n_h)
    boot_rate, boot_rev, sd_rate, sd_rev, boot_rate_all, boot_rev_all = bootstrap_diff(hold, treat, rng)
    pd.DataFrame({"bootstrap_rate_difference_pp": boot_rate_all * 100,
                  "bootstrap_revenue_difference_per_customer_gbp": boot_rev_all}
                 ).to_csv("tables/bootstrap_distributions.csv", index=False)

    rev_per_h = hold.loc[hold.reactivated == 1, "window_revenue"].mean()
    rev_per_t = treat.loc[treat.reactivated == 1, "window_revenue"].mean()

    incr_rate_per_1000 = diff * 1000
    incr_reactivations = diff * n_t
    incr_revenue = n_t * (p_t * rev_per_t - p_h * rev_per_h)
    incr_profit = incr_revenue * GROSS_MARGIN - n_t * CONTACT_COST

    # Stratified estimate, in case the small imbalance between arms matters. Mantel-Haenszel
    # risk difference pools the within-stratum differences, weighting each stratum by the
    # product of the two arm sizes over their sum.
    strat = (assign.groupby(["stratum", "arm"])
                   .agg(n=("customer_id", "size"), k=("reactivated", "sum"))
                   .reset_index())
    wide = strat.pivot(index="stratum", columns="arm", values=["n", "k"]).fillna(0)
    rows = []
    num_w, den_w, var_terms = 0.0, 0.0, 0.0
    for st in wide.index:
        n1, n2 = wide.loc[st, ("n", "treatment")], wide.loc[st, ("n", "holdout")]
        k1, k2 = wide.loc[st, ("k", "treatment")], wide.loc[st, ("k", "holdout")]
        p1, p2 = k1 / n1, k2 / n2
        w = n1 * n2 / (n1 + n2)
        num_w += w * (p1 - p2)
        den_w += w
        var_terms += w * w * (p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
        rows.append({"stratum": st, "treatment_n": int(n1), "treatment_rate": round(p1, 4),
                     "holdout_n": int(n2), "holdout_rate": round(p2, 4),
                     "difference_pp": round((p1 - p2) * 100, 2)})
    mh = num_w / den_w
    mh_se = np.sqrt(var_terms) / den_w
    pd.DataFrame(rows).to_csv("tables/stratified_estimates.csv", index=False)

    effect = pd.DataFrame([
        {"measure": "holdout customers", "value": n_h},
        {"measure": "treatment customers", "value": n_t},
        {"measure": "holdout reactivation rate", "value": round(p_h, 4)},
        {"measure": "treatment reactivation rate", "value": round(p_t, 4)},
        {"measure": "absolute difference, percentage points", "value": round(diff * 100, 2)},
        {"measure": "relative lift", "value": round(p_t / p_h, 4)},
        {"measure": "95% CI lower, percentage points (Newcombe)", "value": round(lo_nc * 100, 2)},
        {"measure": "95% CI upper, percentage points (Newcombe)", "value": round(hi_nc * 100, 2)},
        {"measure": "95% CI lower, percentage points (bootstrap)", "value": round(boot_rate[0] * 100, 2)},
        {"measure": "95% CI upper, percentage points (bootstrap)", "value": round(boot_rate[1] * 100, 2)},
        {"measure": "p value, two sided", "value": round(two_prop_p(k_t, n_t, k_h, n_h), 6)},
        {"measure": "incremental reactivations per 1,000 contacted", "value": round(incr_rate_per_1000, 1)},
        {"measure": "incremental reactivations, total", "value": round(incr_reactivations, 1)},
        {"measure": "revenue per reactivator, holdout", "value": round(rev_per_h, 2)},
        {"measure": "revenue per reactivator, treatment", "value": round(rev_per_t, 2)},
        {"measure": "incremental revenue, GBP", "value": round(incr_revenue, 0)},
        {"measure": "95% CI lower, incremental revenue GBP (bootstrap)", "value": round(boot_rev[0] * n_t, 0)},
        {"measure": "95% CI upper, incremental revenue GBP (bootstrap)", "value": round(boot_rev[1] * n_t, 0)},
        {"measure": "assumed contact cost per customer, GBP", "value": CONTACT_COST},
        {"measure": "assumed gross margin", "value": GROSS_MARGIN},
        {"measure": "incremental gross profit, GBP", "value": round(incr_profit, 0)},
        {"measure": "bootstrap sd of rate difference, percentage points", "value": round(sd_rate * 100, 2)},
        {"measure": "stratified adjusted difference, percentage points (Mantel-Haenszel)", "value": round(mh * 100, 2)},
        {"measure": "stratified adjusted 95% CI lower, percentage points", "value": round((mh - Z_95 * mh_se) * 100, 2)},
        {"measure": "stratified adjusted 95% CI upper, percentage points", "value": round((mh + Z_95 * mh_se) * 100, 2)},
    ])
    effect.to_csv("tables/effect_estimates.csv", index=False)
    print()
    print(effect.to_string(index=False))

    # ------------------------------------------------------------ cost scenarios
    rows = []
    for cost in [0.25, 0.50, 1.00, 2.00, 3.00]:
        for margin in [0.25, 0.35, 0.45]:
            profit = incr_revenue * margin - n_t * cost
            rows.append({"contact_cost_gbp": cost, "gross_margin": margin,
                         "incremental_revenue_gbp": round(incr_revenue, 0),
                         "incremental_gross_profit_gbp": round(profit, 0),
                         "payback": "pays" if profit > 0 else "does not pay"})
    cost_df = pd.DataFrame(rows)
    cost_df.to_csv("tables/cost_scenarios.csv", index=False)

    # break-even uplift: smallest relative lift whose incremental gross profit covers contact
    base = assign.reactivated_observed.mean()
    be_rows = []
    for cost in [0.25, 0.50, 1.00, 2.00, 3.00]:
        for margin in [0.25, 0.35, 0.45]:
            per_reactivation_profit = base * rev_per_h * margin
            be = 1 + cost / per_reactivation_profit if per_reactivation_profit > 0 else np.nan
            be_rows.append({"contact_cost_gbp": cost, "gross_margin": margin,
                            "break_even_uplift": round(be, 4)})
    be_df = pd.DataFrame(be_rows)
    be_df.to_csv("tables/break_even_uplift.csv", index=False)

    # ------------------------------------------------------------ power
    power_rows = []
    p0 = p_h
    power_rows.append({"item": "observed holdout rate used as baseline", "value": round(p0, 4)})
    power_rows.append({"item": "customers per arm in this design", "value": n_h})
    m = mde(n_h, p0)
    power_rows.append({"item": "minimum detectable difference, percentage points", "value": round(m * 100, 2)})
    power_rows.append({"item": "minimum detectable relative lift", "value": round(1 + m / p0, 3)})
    for u in [1.05, 1.10, 1.15, 1.20, 1.25, 1.50]:
        p1 = p0 * u
        power_rows.append({"item": f"customers per arm needed for a {u:.2f}x effect",
                           "value": n_for_effect(p0, p1)})
    power_df = pd.DataFrame(power_rows)
    power_df.to_csv("tables/power_requirements.csv", index=False)

    # curve of minimum detectable effect against list size, for the chart
    curve = pd.DataFrame({"customers_per_arm": np.arange(250, 5001, 250)})
    curve["mde_percentage_points"] = [round(mde(int(n), p0) * 100, 2) for n in curve.customers_per_arm]
    curve.to_csv("tables/power_curve.csv", index=False)

    # ------------------------------------------------------------ uplift sensitivity
    # Each replicate is a full two arm simulation: both arms are drawn from the same real
    # stratum baselines, with the treatment arm lifted. This measures how often this design
    # would actually detect a true effect of that size.
    base_by_stratum = assign.groupby("stratum")["base_rate"].first()
    strata = assign["stratum"].to_numpy()
    base_vec = assign["stratum"].map(base_by_stratum).to_numpy()
    idx_h = np.where(assign.arm.to_numpy() == "holdout")[0]
    idx_t = np.where(assign.arm.to_numpy() == "treatment")[0]
    sim_rng = np.random.default_rng(99)

    sens_rows = []
    for u in [1.00, 1.025, 1.05, 1.075, 1.10, 1.15, 1.20, 1.25, 1.30, 1.40, 1.50]:
        est, detected, widths = [], [], []
        for _ in range(N_SIM_POWER):
            ph = np.minimum(0.95, base_vec[idx_h])
            pt = np.minimum(0.95, base_vec[idx_t] * u)
            kh = int((sim_rng.random(len(ph)) < ph).sum())
            kt = int((sim_rng.random(len(pt)) < pt).sum())
            d = kt / len(pt) - kh / len(ph)
            lo, hi = newcombe_diff(kt, len(pt), kh, len(ph))
            est.append(d)
            widths.append(hi - lo)
            detected.append(1 if (lo > 0 or hi < 0) else 0)
        sens_rows.append({"assumed_uplift": u,
                          "mean_measured_difference_pp": round(np.mean(est) * 100, 2),
                          "mean_ci_width_pp": round(np.mean(widths) * 100, 2),
                          "share_of_runs_detected": round(np.mean(detected), 3)})
    sens_df = pd.DataFrame(sens_rows)
    sens_df.to_csv("tables/uplift_sensitivity.csv", index=False)

    # ------------------------------------------------------------ false positive check
    # Re-split the real pool at random many times with no intervention at all. If the test
    # is calibrated, roughly 5% of splits should show a significant difference.
    obs = assign["reactivated_observed"].to_numpy()
    n = len(obs)
    fp = 0
    diffs = []
    for _ in range(N_AA):
        perm = rng.permutation(n)
        a, b = perm[: n // 2], perm[n // 2:]
        ka, kb = int(obs[a].sum()), int(obs[b].sum())
        lo, hi = newcombe_diff(ka, len(a), kb, len(b))
        if lo > 0 or hi < 0:
            fp += 1
        diffs.append(ka / len(a) - kb / len(b))
    aa = pd.DataFrame([
        {"item": "random splits tested", "value": N_AA},
        {"item": "splits with a 95% CI excluding zero", "value": fp},
        {"item": "false positive rate", "value": round(fp / N_AA, 4)},
        {"item": "mean absolute difference, percentage points", "value": round(np.mean(np.abs(diffs)) * 100, 2)},
    ])
    aa.to_csv("tables/aa_test.csv", index=False)

    # ------------------------------------------------------------ what the holdout removes
    # Two comparisons a reader might make without a holdout, next to the measured one.
    prior = pd.read_csv("data/clean_transactions.csv.gz", usecols=["customer_id", "invoice", "invoice_date", "revenue"],
                        parse_dates=["invoice_date"])
    inv = prior.groupby(["customer_id", "invoice"], as_index=False).agg(date=("invoice_date", "min"),
                                                                      revenue=("revenue", "sum"))
    pool_ids = set(assign.customer_id)
    before = inv[(inv.date >= pd.Timestamp(DECISION_DATE) - pd.Timedelta(days=90)) & (inv.date < pd.Timestamp(DECISION_DATE))]
    naive_prior_revenue = before[before.customer_id.isin(pool_ids)].revenue.sum()

    # Group that a careless analysis would compare against: customers who were active in the
    # 90 days before the decision date, a different population with a different baseline.
    active_ids = set(before.customer_id)
    after = inv[(inv.date >= pd.Timestamp(DECISION_DATE)) & (inv.date < pd.Timestamp(WINDOW_END))]
    active_forward = after[after.customer_id.isin(active_ids)].customer_id.nunique() / len(active_ids)

    naive = pd.DataFrame([
        {"comparison": "no holdout: all treatment revenue counted as incremental",
         "value_gbp": round(treat.window_revenue.sum(), 0),
         "note": "the 90 days before the decision date are quiet by construction, so this comparison cannot separate the campaign from the baseline"},
        {"comparison": "holdout: incremental revenue measured against the holdout arm",
         "value_gbp": round(incr_revenue, 0),
         "note": "difference between the two arms, in GBP"},
        {"comparison": "pre-period revenue of the same pool, 90 days before the decision date",
         "value_gbp": round(naive_prior_revenue, 0),
         "note": "zero by the eligibility rule"},
    ])
    naive.to_csv("tables/naive_vs_holdout.csv", index=False)

    # ------------------------------------------------------------ weekly monitoring
    curve = results["experiment_weekly_curve"]
    piv = curve.pivot(index="week_number", columns="arm", values=["reactivated_customers", "customers", "cumulative_rate"])
    peek = []
    for wk in sorted(curve.week_number.unique()):
        row = curve[curve.week_number == wk]
        kh = int(row.loc[row.arm == "holdout", "reactivated_customers"].iloc[0])
        nh = int(row.loc[row.arm == "holdout", "customers"].iloc[0])
        kt = int(row.loc[row.arm == "treatment", "reactivated_customers"].iloc[0])
        nt = int(row.loc[row.arm == "treatment", "customers"].iloc[0])
        lo, hi = newcombe_diff(kt, nt, kh, nh)
        peek.append({"week": wk,
                     "holdout_rate": round(kh / nh, 4),
                     "treatment_rate": round(kt / nt, 4),
                     "difference_pp": round((kt / nt - kh / nh) * 100, 2),
                     "ci_low_pp": round(lo * 100, 2),
                     "ci_high_pp": round(hi * 100, 2),
                     "ci_excludes_zero": "yes" if (lo > 0 or hi < 0) else "no"})
    peek_df = pd.DataFrame(peek)
    peek_df.to_csv("tables/weekly_experiment_view.csv", index=False)

    kpis = (results["weekly_reactivation_hazard"]
            .merge(results["weekly_revenue_at_risk"], on="week_start", how="outer")
            .merge(results["weekly_returning_share"], on="week_start", how="outer")
            .sort_values("week_start"))
    kpis.to_csv("tables/weekly_kpis.csv", index=False)

    print()
    print(sens_df.to_string(index=False))
    print()
    print(aa.to_string(index=False))
    print()
    print(power_df.to_string(index=False))
    print()
    print(peek_df.to_string(index=False))
    print()
    print(naive.to_string(index=False))
    print(f"\nactive-in-quiet-period customers forward 90 day rate: {active_forward:.4f}")


if __name__ == "__main__":
    main()
