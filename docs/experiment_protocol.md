# Experiment protocol

The rules below were written before the treatment arm was generated and before any result was
looked at. They are the reason the result in the README can be read as a measurement rather
than as a story told after the fact. Changing any one of them makes it a different
experiment, and the change has to be stated.

## 1. Population and decision date

- Decision date: **1 March 2011**.
- Eligibility: at least one purchase between 1 March 2010 and 28 February 2011, and no
  purchase between 1 December 2010 and 28 February 2011.
- No other filters. Customers outside the UK are included, guest checkouts cannot be included
  because they carry no customer ID, and cancellations are excluded from revenue.

## 2. Assignment

- Stratified randomisation on six strata: recency (91 to 180 days, 181 to 365 days) crossed
  with prior 12 month spend (under GBP 250, GBP 250 to 749, GBP 750 and over).
- Even split inside every stratum, 50/50 overall.
- Seed 20110301. The resulting file, `data/experiment_assignments.csv`, is committed so the
  split can be checked without rerunning anything.

## 3. Treatment

- The treatment arm receives one contact, a win-back message with an offer.
- The holdout arm receives nothing. Not a cheaper message, not a later message. Nothing.
- Nobody in this dataset was actually contacted. The treatment arm's outcomes are simulated
  in `analysis/02_design_experiment.py`, at each customer's stratum reactivation rate
  multiplied by an assumed uplift of 1.20x, with seed 20110302.

## 4. Measurement

- Window: 1 March 2011 to 30 May 2011 inclusive, 90 days.
- Primary metric: share of the arm with at least one invoice in the window.
- Secondary: revenue in the window, revenue per reactivator, incremental gross profit.
- No metric outside this list decides the outcome of the test.

## 5. Decision rule

Ship if the lower end of the 95% interval on incremental gross profit is above zero, where
incremental gross profit is incremental revenue times the assumed gross margin minus the
contact cost times the number contacted. Otherwise do not ship on this evidence, and do not
conclude the campaign failed either: read the power table first.

## 6. Stopping

- One look, at week 13. The weekly series in chart 3 exists to check that data is arriving
  and to catch a broken send, not to decide anything.
- Reason: with 13 weekly looks and a naive 95% rule, the chance of a false positive somewhere
  in the sequence is about 49% even when the intervention does nothing. A sequential design
  with a spending function would be the right tool if interim decisions were genuinely
  needed; this protocol does not have one.

## 7. Guardrails, fixed in advance

- Contact cost per customer must stay inside the range tested in
  `tables/cost_scenarios.csv`.
- The holdout must not be used for anything else during the window, including a second
  campaign. A holdout that gets contacted is not a holdout.
- If more than 5% of contacts bounce or fail, the test is reported as contaminated and the
  affected customers are excluded from both arms, not just one.

## 8. What would count as a failure of the design, not of the campaign

- An imbalance of more than 0.1 standardised difference on prior spend, invoice count or
  recency.
- A false positive rate materially above 5% on the random split check in
  `tables/aa_test.csv`.
- A measured effect smaller than the smallest detectable effect, which means the test could
  not have found it either way.

## 9. Reproduction

```
python3 analysis/01_prepare_data.py
python3 analysis/02_design_experiment.py
python3 analysis/03_measure.py
python3 analysis/04_charts.py
```

Both seeds are fixed, so the assignment, the simulated arm, the tables and the charts are
identical on every run.
