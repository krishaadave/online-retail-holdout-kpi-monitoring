"""
Step 4: draw the charts from the tables written by 03_measure.py.

Every chart is a committed PNG so the repo reads without running anything.
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

DECISION = pd.Timestamp("2011-03-01")
WINDOW_END = pd.Timestamp("2011-05-30")

INK = "#1f2933"
GREY = "#8b98a5"
BLUE = "#2f6f9f"
ORANGE = "#c4703a"
RED = "#a4443a"
LIGHT = "#e6ebf0"

plt.rcParams.update({
    "figure.dpi": 160,
    "savefig.dpi": 160,
    "font.size": 10,
    "font.family": "DejaVu Sans",
    "axes.edgecolor": INK,
    "axes.labelcolor": INK,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": INK,
    "ytick.color": INK,
    "legend.frameon": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def wilson(k, n, z=1.959963985):
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return centre - half, centre + half


def chart_weekly_kpis():
    k = pd.read_csv("tables/weekly_kpis.csv", parse_dates=["week_start"]).sort_values("week_start")
    k["react_pct"] = k["reactivation_rate"] * 100
    k["react_roll"] = k["react_pct"].rolling(4, min_periods=2).mean()
    k["risk_share"] = k["share_at_risk"] * 100
    k["ret_share"] = k["returning_share"] * 100
    k["ret_roll"] = k["ret_share"].rolling(4, min_periods=2).mean()

    fig, axes = plt.subplots(3, 1, figsize=(9.2, 8.4), sharex=True)

    ax = axes[0]
    ax.plot(k.week_start, k.react_pct, color=GREY, lw=0.8, alpha=0.7, label="Weekly")
    ax.plot(k.week_start, k.react_roll, color=BLUE, lw=2.0, label="4 week average")
    ax.set_ylabel("Share of lapsed\ncustomers who buy (%)")
    ax.set_title("1. Weekly reactivation of the lapsed list", loc="left")
    ax.legend(loc="upper left", ncols=2)
    ax.set_ylim(0, max(k.react_pct.max() * 1.15, 5))

    ax = axes[1]
    ax.plot(k.week_start, k.risk_share, color=ORANGE, lw=1.8)
    ax.fill_between(k.week_start, 0, k.risk_share, color=ORANGE, alpha=0.12)
    ax.set_ylabel("Revenue at risk, share of\nthe last 12 months (%)")
    ax.set_title("2. Revenue at risk", loc="left")
    ax.set_ylim(0, k.risk_share.max() * 1.22)
    peak = k.loc[k.risk_share.idxmax()]
    ax.annotate(f"{peak.risk_share:.0f}% at the end of February 2011:\n"
                "the November and December buyers\nare 91 days quiet by then",
                xy=(peak.week_start, peak.risk_share),
                xytext=(pd.Timestamp("2011-05-05"), peak.risk_share * 0.30),
                fontsize=8.2, color=INK, ha="left", va="center",
                arrowprops=dict(arrowstyle="-", color=INK, lw=0.8, shrinkA=0, shrinkB=4))

    ax = axes[2]
    ax.plot(k.week_start, k.ret_share, color=GREY, lw=0.8, alpha=0.7)
    ax.plot(k.week_start, k.ret_roll, color=BLUE, lw=2.0)
    ax.set_ylabel("Share of weekly revenue\nfrom returning customers (%)")
    ax.set_title("3. Returning customer share of revenue", loc="left")
    ax.set_ylim(0, 100)

    for ax in axes:
        ax.axvline(DECISION, color=RED, lw=1.0, ls="--")
        ax.axvspan(pd.Timestamp("2010-12-24"), pd.Timestamp("2011-01-03"), color=GREY, alpha=0.16, lw=0)
        ax.grid(axis="y", color=LIGHT, lw=0.8)
        ax.set_axisbelow(True)
    axes[0].annotate("no invoices at all:\nclosed 24 Dec to 3 Jan",
                     xy=(pd.Timestamp("2010-12-29"), 0.25),
                     xytext=(pd.Timestamp("2010-12-02"), axes[0].get_ylim()[1] * 0.92),
                     fontsize=8, color=INK, ha="right", va="top",
                     arrowprops=dict(arrowstyle="-", color=INK, lw=0.8, shrinkA=2, shrinkB=2))
    axes[0].annotate("test decision date\n1 Mar 2011", xy=(DECISION, axes[0].get_ylim()[1] * 0.72),
                     xytext=(8, 0), textcoords="offset points", color=RED, fontsize=8.5, va="top")
    axes[2].set_xlabel("Week starting")

    fig.suptitle("Three weekly retention measures on the public dataset, December 2009 to November 2011",
                 x=0.012, ha="left", fontsize=12.5, fontweight="bold", y=0.985)
    fig.text(0.012, 0.012,
             "Definitions in the README. The first year is shape only, while the 12 month lookback fills. Every point is a real invoice; nothing here is simulated.",
             fontsize=8.5, color=GREY)
    fig.tight_layout(rect=[0, 0.03, 1, 0.96])
    fig.savefig("charts/01_weekly_kpis.png")
    plt.close(fig)


def chart_arm_balance():
    a = pd.read_csv("data/experiment_assignments.csv")
    counts = (a.groupby(["stratum", "arm"]).size().unstack(fill_value=0)
                .sort_values("holdout"))

    def smd(col):
        h = a.loc[a.arm == "holdout", col]
        t = a.loc[a.arm == "treatment", col]
        pooled = np.sqrt((h.var(ddof=1) + t.var(ddof=1)) / 2)
        return (t.mean() - h.mean()) / pooled

    covariates = ["revenue_365", "invoices_365", "recency_days"]
    smds = {c: smd(c) for c in covariates}

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.5), gridspec_kw={"width_ratios": [1.45, 1]})

    ax = axes[0]
    y = np.arange(len(counts))
    ax.barh(y + 0.19, counts["holdout"], height=0.36, color=GREY, label="Holdout")
    ax.barh(y - 0.19, counts["treatment"], height=0.36, color=BLUE, label="Treatment")
    ax.set_yticks(y)
    ax.set_yticklabels([s.replace(" / ", "\n") for s in counts.index], fontsize=8.5)
    ax.set_xlabel("Customers")
    ax.set_title("Randomisation inside each stratum", loc="left")
    ax.legend(loc="lower right")
    ax.grid(axis="x", color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)

    ax = axes[1]
    vals = [smds[c] for c in covariates]
    ax.axvline(0, color=INK, lw=1.0)
    ax.axvspan(-0.1, 0.1, color=BLUE, alpha=0.10)
    ax.scatter(vals, np.arange(len(covariates)), color=BLUE, s=45, zorder=3)
    for i, v in enumerate(vals):
        ax.plot([0, v], [i, i], color=BLUE, lw=1.0, alpha=0.6)
    ax.set_yticks(np.arange(len(covariates)))
    ax.set_yticklabels(["Revenue, prior 12 months", "Invoices, prior 12 months", "Days since last purchase"],
                       fontsize=9)
    ax.set_xlim(-0.12, 0.12)
    ax.set_xlabel("Standardised difference")
    ax.set_title("Balance on key covariates", loc="left")
    ax.set_ylim(-0.7, 2.9)
    ax.text(-0.115, 2.82, "shaded band: the usual tolerance of 0.1.\nPositive means the treatment arm is higher.",
            fontsize=7.6, color=GREY, ha="left", va="top")
    ax.grid(axis="x", color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)

    fig.suptitle("Stratified randomisation keeps the two arms comparable before any contact",
                 x=0.012, ha="left", fontsize=12.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig("charts/02_arm_balance.png")
    plt.close(fig)


def chart_monitoring():
    c = pd.read_csv("tables/experiment_weekly_curve.csv")
    hsrc = c[c.arm == "holdout"].sort_values("week_number")
    tsrc = c[c.arm == "treatment"].sort_values("week_number")

    rows = []
    for wk in hsrc.week_number:
        kh = int(hsrc.loc[hsrc.week_number == wk, "reactivated_customers"].iloc[0])
        nh = int(hsrc.loc[hsrc.week_number == wk, "customers"].iloc[0])
        kt = int(tsrc.loc[tsrc.week_number == wk, "reactivated_customers"].iloc[0])
        nt = int(tsrc.loc[tsrc.week_number == wk, "customers"].iloc[0])
        rows.append({"week": wk, "h": kh / nh * 100, "t": kt / nt * 100,
                     "h_lo": wilson(kh, nh)[0] * 100, "h_hi": wilson(kh, nh)[1] * 100,
                     "t_lo": wilson(kt, nt)[0] * 100, "t_hi": wilson(kt, nt)[1] * 100,
                     "diff": (kt / nt - kh / nh) * 100,
                     "d_lo": (kt / nt - kh / nh) * 100 - 1.96 * np.sqrt(
                         kt / nt * (1 - kt / nt) / nt + kh / nh * (1 - kh / nh) / nh) * 100,
                     "d_hi": (kt / nt - kh / nh) * 100 + 1.96 * np.sqrt(
                         kt / nt * (1 - kt / nt) / nt + kh / nh * (1 - kh / nh) / nh) * 100})
    d = pd.DataFrame(rows)

    fig, axes = plt.subplots(2, 1, figsize=(9.2, 7.4), sharex=True,
                             gridspec_kw={"height_ratios": [2.1, 1]})

    ax = axes[0]
    ax.fill_between(d.week, d.h_lo, d.h_hi, color=GREY, alpha=0.22)
    ax.fill_between(d.week, d.t_lo, d.t_hi, color=BLUE, alpha=0.18)
    ax.plot(d.week, d.h, color=GREY, lw=2.2, marker="o", ms=4, label="Holdout, no contact (real outcomes)")
    ax.plot(d.week, d.t, color=BLUE, lw=2.2, marker="o", ms=4, label="Treatment, contacted (simulated)")
    ax.annotate(f"{d.h.iloc[-1]:.1f}%", xy=(d.week.iloc[-1], d.h.iloc[-1]), xytext=(6, -2),
                textcoords="offset points", color=GREY, fontsize=9, fontweight="bold")
    ax.annotate(f"{d.t.iloc[-1]:.1f}%", xy=(d.week.iloc[-1], d.t.iloc[-1]), xytext=(6, 2),
                textcoords="offset points", color=BLUE, fontsize=9, fontweight="bold")
    ax.set_ylabel("Cumulative reactivation (%)")
    ax.set_title("Cumulative share of the list that bought again", loc="left")
    ax.legend(loc="upper left")
    ax.grid(axis="y", color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_ylim(0, max(d.t_hi.max(), d.h_hi.max()) * 1.12)
    ax.axvline(13, color=RED, lw=1.0, ls=":")
    ax.annotate("measurement window closes\nweek 13, 30 May 2011", xy=(12.9, 3.0),
                fontsize=8.5, color=RED, ha="right")

    ax = axes[1]
    ax.axhline(0, color=INK, lw=1.0)
    ax.errorbar(d.week, d["diff"], yerr=[d["diff"] - d.d_lo, d.d_hi - d["diff"]],
                fmt="o", color=ORANGE, ecolor=ORANGE, elinewidth=1.6, capsize=3, ms=5)
    ax.set_ylabel("Gap, percentage points")
    ax.set_xlabel("Week since decision date")
    ax.set_title("Gap between the arms, with a 95% interval at each week", loc="left")
    ax.grid(axis="y", color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xticks(range(1, 14))


    fig.suptitle("The monitoring view: holdout against treatment, week by week",
                 x=0.012, ha="left", fontsize=13, fontweight="bold", y=0.98)
    fig.text(0.012, 0.012,
             "Holdout outcomes are what these customers really did in the 90 days after 1 Mar 2011. Treatment outcomes are a simulation at an assumed 1.20x uplift.",
             fontsize=8.2, color=GREY)
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig("charts/03_monitoring_curve.png")
    plt.close(fig)


def chart_effect():
    e = pd.read_csv("tables/effect_estimates.csv").set_index("measure")["value"]
    boot = pd.read_csv("tables/bootstrap_distributions.csv")

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.2), gridspec_kw={"width_ratios": [1, 1.2]})

    ax = axes[0]
    point = float(e["absolute difference, percentage points"])
    lo_nc, hi_nc = float(e["95% CI lower, percentage points (Newcombe)"]), float(e["95% CI upper, percentage points (Newcombe)"])
    lo_b, hi_b = float(e["95% CI lower, percentage points (bootstrap)"]), float(e["95% CI upper, percentage points (bootstrap)"])
    ax.axvline(0, color=RED, lw=1.2, ls="--")
    ax.plot([lo_nc, hi_nc], [1, 1], color=BLUE, lw=2.4, solid_capstyle="butt", label="Newcombe score interval")
    ax.plot([lo_b, hi_b], [0, 0], color=ORANGE, lw=2.4, solid_capstyle="butt", label="Bootstrap, 10,000 draws")
    ax.scatter([point], [1], color=BLUE, s=55, zorder=4)
    ax.scatter([point], [0], color=ORANGE, s=55, zorder=4)
    ax.axvspan(lo_nc, hi_nc, color=BLUE, alpha=0.07)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Bootstrap", "Score interval"])
    ax.set_ylim(-0.6, 1.6)
    ax.set_xlabel("Difference in reactivation, percentage points")
    ax.set_title(f"Effect on reactivation: +{point:.1f} points", loc="left")
    ax.set_xlim(-1, 11.5)
    ax.annotate(f"{point:.1f}", xy=(point, 1), xytext=(0, 10), textcoords="offset points",
                ha="center", fontsize=9, color=BLUE, fontweight="bold")
    ax.legend(loc="lower right", fontsize=8.5)
    ax.grid(axis="x", color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)

    ax = axes[1]
    rev = boot["bootstrap_revenue_difference_per_customer_gbp"] * 1290 / 1000
    ax.hist(rev, bins=60, color=BLUE, alpha=0.55, edgecolor="white", lw=0.4)
    ax.axvline(0, color=RED, lw=1.2, ls="--")
    ax.axvline(rev.median(), color=INK, lw=1.4)
    ax.set_xlabel("Incremental revenue for the contacted arm (GBP thousands)")
    ax.set_ylabel("Bootstrap draws")
    ax.set_title("Same comparison in money", loc="left")
    ax.text(0.97, 0.94, f"median GBP {rev.median():,.0f}k", transform=ax.transAxes,
            ha="right", va="top", fontsize=9, color=INK)
    ax.annotate("no effect", xy=(0, ax.get_ylim()[1] * 0.55), xytext=(6, 0),
                textcoords="offset points", fontsize=8.5, color=RED)
    ax.grid(axis="y", color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}"))

    fig.suptitle("The measured effect of the intervention against the holdout",
                 x=0.012, ha="left", fontsize=12.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig("charts/04_effect_estimate.png")
    plt.close(fig)


def chart_power():
    pc = pd.read_csv("tables/power_curve.csv")
    sens = pd.read_csv("tables/uplift_sensitivity.csv")
    e = pd.read_csv("tables/effect_estimates.csv").set_index("measure")["value"]
    n_used = int(float(e["holdout customers"]))

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.3))

    ax = axes[0]
    ax.plot(pc.customers_per_arm, pc.mde_percentage_points, color=BLUE, lw=2.0)
    ax.axvline(n_used, color=RED, lw=1.2, ls="--")
    ax.annotate(f"this list\n{n_used:,} per arm", xy=(n_used, 9.2), xytext=(8, 0),
                textcoords="offset points", fontsize=8.5, color=RED)
    for u, label in [(1.10, "1.10x"), (1.15, "1.15x"), (1.20, "1.20x")]:
        ax.axhline(22.71 * (u - 1), color=GREY, lw=0.9, ls=":")
        ax.annotate(label, xy=(pc.customers_per_arm.min(), 22.71 * (u - 1)), xytext=(6, 4),
                    textcoords="offset points", fontsize=8, color=GREY, ha="left")
    ax.set_xlabel("Customers per arm")
    ax.set_ylabel("Smallest detectable difference\n(percentage points)")
    ax.set_title("What a list this size can resolve", loc="left")
    ax.set_ylim(0, 14)
    ax.grid(color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)

    ax = axes[1]
    ax.plot(sens.assumed_uplift, sens.share_of_runs_detected * 100, color=ORANGE, lw=2.2, marker="o", ms=4)
    ax.axhline(80, color=GREY, lw=1.0, ls="--")
    ax.annotate("80% power", xy=(sens.assumed_uplift.max(), 80), xytext=(-4, 5),
                textcoords="offset points", fontsize=8.5, color=GREY, ha="right")
    ax.axvline(1.20, color=BLUE, lw=1.0, ls=":")
    ax.set_xlabel("True uplift if the intervention works (multiple of the base rate)")
    ax.set_ylabel("Share of simulated runs\nthat detect an effect (%)")
    ax.set_title("Chance of proving it, at the truth", loc="left")
    ax.set_ylim(0, 105)
    ax.grid(color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)

    fig.suptitle("Honest planning: the same list detects a large effect easily and a small one badly",
                 x=0.012, ha="left", fontsize=12.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig("charts/05_power_sensitivity.png")
    plt.close(fig)


def chart_naive():
    nv = pd.read_csv("tables/naive_vs_holdout.csv")
    e = pd.read_csv("tables/effect_estimates.csv").set_index("measure")["value"]
    lo = float(e["95% CI lower, incremental revenue GBP (bootstrap)"]) / 1000
    hi = float(e["95% CI upper, incremental revenue GBP (bootstrap)"]) / 1000

    labels = ["No holdout:\neverything the contacted\ncustomers spent",
              "With the holdout:\nthe part the campaign\nactually added"]
    vals = [nv.value_gbp.iloc[0] / 1000, nv.value_gbp.iloc[1] / 1000]

    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    bars = ax.bar(labels, vals, color=[GREY, BLUE], width=0.5)
    ax.errorbar([1], [vals[1]], yerr=[[vals[1] - lo], [hi - vals[1]]], fmt="none",
                ecolor=INK, elinewidth=1.6, capsize=5)
    ax.annotate(f"GBP {vals[0]:,.0f}k", xy=(0, vals[0]), xytext=(0, 6),
                textcoords="offset points", ha="center", fontsize=10, fontweight="bold", color=INK)
    ax.annotate(f"GBP {vals[1]:,.0f}k", xy=(0.87, vals[1]), xytext=(0, 6),
                textcoords="offset points", ha="center", fontsize=10, fontweight="bold", color=INK)
    ax.annotate(f"95% interval GBP {lo:,.0f}k to {hi:,.0f}k", xy=(1, hi), xytext=(0, 12),
                textcoords="offset points", ha="center", fontsize=8.5, color=INK)
    ax.set_ylabel("Revenue in the 90 day window (GBP thousands)")
    ax.set_title("Why the holdout changes the answer", loc="left")
    ax.set_ylim(0, max(vals) * 1.22)
    ax.grid(axis="y", color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)
    fig.text(0.012, 0.015,
             "The customers in the list had bought nothing for 90 days before the decision date, so a before and after comparison credits the campaign with all of it.",
             fontsize=8, color=GREY, wrap=True)
    fig.tight_layout(rect=[0, 0.06, 1, 0.95])
    fig.savefig("charts/06_holdout_vs_naive.png")
    plt.close(fig)


if __name__ == "__main__":
    chart_weekly_kpis()
    chart_arm_balance()
    chart_monitoring()
    chart_effect()
    chart_power()
    chart_naive()
    print("charts written to charts/")
