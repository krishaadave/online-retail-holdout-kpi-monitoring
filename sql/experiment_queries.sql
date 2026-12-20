-- Experiment and monitoring queries, run on SQLite by analysis/03_measure.py.
--
-- Parameters in braces are substituted by the Python runner:
--   {decision_date}  experiment decision date, 2011-03-01
--   {window_end}     90 days after the decision date
--   {week_first}     first complete week in the data
--   {week_last}      last complete week in the data
--
-- Each query is separated by a "-- name:" line and is written to tables/ by the runner.

-- name: pool_eligibility
-- Rebuilds the eligible list in SQL, as a check on the Python design step.
-- Eligible: at least one purchase in the 365 days before the decision date, and no
-- purchase in the 90 days before it.
WITH invoices AS (
    SELECT customer_id, invoice, MIN(date(invoice_date)) AS purchase_date, SUM(revenue) AS revenue
    FROM transactions
    GROUP BY customer_id, invoice
),
prior AS (
    SELECT customer_id, MAX(purchase_date) AS last_purchase, SUM(revenue) AS revenue_365
    FROM invoices
    WHERE purchase_date >= date('{decision_date}', '-365 days')
      AND purchase_date <  date('{decision_date}')
    GROUP BY customer_id
),
quiet AS (
    SELECT DISTINCT customer_id
    FROM invoices
    WHERE purchase_date >= date('{decision_date}', '-90 days')
      AND purchase_date <  date('{decision_date}')
)
SELECT COUNT(*) AS eligible_customers,
       ROUND(AVG(revenue_365), 2) AS mean_revenue_365,
       ROUND(MIN(revenue_365), 2) AS min_revenue_365,
       ROUND(MAX(revenue_365), 2) AS max_revenue_365
FROM prior
WHERE customer_id NOT IN (SELECT customer_id FROM quiet);

-- name: arm_balance
-- Pre-period covariates by arm. Randomisation should make these nearly identical;
-- if they are not, the comparison is not trustworthy.
SELECT a.arm,
       COUNT(*) AS customers,
       ROUND(AVG(a.revenue_365), 2) AS mean_revenue_365,
       ROUND(AVG(a.invoices_365), 2) AS mean_invoices_365,
       ROUND(AVG(a.recency_days), 1) AS mean_recency_days,
       SUM(CASE WHEN a.spend_band = 'under 250' THEN 1 ELSE 0 END) AS band_under_250,
       SUM(CASE WHEN a.spend_band = '250 to 749' THEN 1 ELSE 0 END) AS band_250_749,
       SUM(CASE WHEN a.spend_band = '750 plus' THEN 1 ELSE 0 END) AS band_750_plus
FROM assignments a
GROUP BY a.arm
ORDER BY a.arm;

-- name: arm_outcomes
-- Primary metric: share of the arm with at least one purchase in the 90 day window.
SELECT arm,
       COUNT(*) AS customers,
       SUM(reactivated) AS reactivated_customers,
       ROUND(1.0 * SUM(reactivated) / COUNT(*), 4) AS reactivation_rate,
       ROUND(SUM(window_revenue), 2) AS window_revenue,
       ROUND(SUM(window_revenue) / COUNT(*), 2) AS revenue_per_customer
FROM assignments
GROUP BY arm
ORDER BY arm;

-- name: revenue_per_reactivator
-- The money side comes from real invoices for both arms.
SELECT arm,
       SUM(CASE WHEN reactivated = 1 THEN 1 ELSE 0 END) AS reactivators,
       ROUND(AVG(CASE WHEN reactivated = 1 THEN window_revenue END), 2) AS mean_revenue,
       ROUND(MIN(CASE WHEN reactivated = 1 THEN window_revenue END), 2) AS min_revenue,
       ROUND(MAX(CASE WHEN reactivated = 1 THEN window_revenue END), 2) AS max_revenue
FROM assignments
GROUP BY arm
ORDER BY arm;

-- name: weekly_reactivation_hazard
-- KPI 1, weekly. Of the customers who are lapsed at the start of a week (bought in the
-- previous 365 days, nothing in the previous 90), what share buys during that week.
WITH RECURSIVE weeks(week_start) AS (
    SELECT date('{week_first}')
    UNION ALL
    SELECT date(week_start, '+7 days') FROM weeks WHERE week_start < date('{week_last}')
),
invoices AS (
    SELECT customer_id, MIN(date(invoice_date)) AS purchase_date
    FROM transactions
    GROUP BY customer_id, invoice
),
buyers_prior AS (
    SELECT w.week_start, i.customer_id
    FROM weeks w
    JOIN invoices i
      ON i.purchase_date >= date(w.week_start, '-365 days')
     AND i.purchase_date <  w.week_start
    GROUP BY w.week_start, i.customer_id
),
quiet AS (
    SELECT w.week_start, i.customer_id
    FROM weeks w
    JOIN invoices i
      ON i.purchase_date >= date(w.week_start, '-90 days')
     AND i.purchase_date <  w.week_start
    GROUP BY w.week_start, i.customer_id
),
lapsed AS (
    SELECT b.week_start, b.customer_id
    FROM buyers_prior b
    LEFT JOIN quiet q
      ON q.week_start = b.week_start AND q.customer_id = b.customer_id
    WHERE q.customer_id IS NULL
),
bought AS (
    SELECT w.week_start, i.customer_id
    FROM weeks w
    JOIN invoices i
      ON i.purchase_date >= w.week_start
     AND i.purchase_date <  date(w.week_start, '+7 days')
    GROUP BY w.week_start, i.customer_id
)
SELECT l.week_start,
       COUNT(*) AS lapsed_customers,
       SUM(CASE WHEN b.customer_id IS NOT NULL THEN 1 ELSE 0 END) AS reactivated_customers,
       ROUND(1.0 * SUM(CASE WHEN b.customer_id IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 5) AS reactivation_rate
FROM lapsed l
LEFT JOIN bought b
  ON b.week_start = l.week_start AND b.customer_id = l.customer_id
GROUP BY l.week_start
ORDER BY l.week_start;

-- name: weekly_revenue_at_risk
-- KPI 3, weekly. Trailing 365 day revenue held by customers who have already been quiet
-- for 91 days or more as of the end of that week. Last purchase is measured as of the week
-- end, never from later data, so the series contains no look-ahead.
WITH RECURSIVE weeks(week_start) AS (
    SELECT date('{week_first}')
    UNION ALL
    SELECT date(week_start, '+7 days') FROM weeks WHERE week_start < date('{week_last}')
),
invoices AS (
    SELECT customer_id, MIN(date(invoice_date)) AS purchase_date, SUM(revenue) AS revenue
    FROM transactions
    GROUP BY customer_id, invoice
),
cust_week AS (
    SELECT w.week_start,
           i.customer_id,
           MAX(i.purchase_date) AS last_purchase,
           SUM(i.revenue) AS revenue_365
    FROM weeks w
    JOIN invoices i
      ON i.purchase_date >= date(w.week_start, '-365 days')
     AND i.purchase_date <= date(w.week_start, '+6 days')
    GROUP BY w.week_start, i.customer_id
)
SELECT week_start,
       ROUND(SUM(revenue_365), 2) AS revenue_365_all,
       ROUND(SUM(CASE WHEN julianday(date(week_start, '+6 days')) - julianday(last_purchase) >= 91
                      THEN revenue_365 ELSE 0 END), 2) AS revenue_at_risk,
       ROUND(1.0 * SUM(CASE WHEN julianday(date(week_start, '+6 days')) - julianday(last_purchase) >= 91
                            THEN revenue_365 ELSE 0 END) / SUM(revenue_365), 4) AS share_at_risk,
       SUM(CASE WHEN julianday(date(week_start, '+6 days')) - julianday(last_purchase) >= 91
                THEN 1 ELSE 0 END) AS customers_at_risk
FROM cust_week
GROUP BY week_start
ORDER BY week_start;

-- name: weekly_returning_share
-- KPI 2, weekly. Share of the week's product revenue that comes from customers who had
-- already bought before that week, rather than from first-time buyers.
WITH RECURSIVE weeks(week_start) AS (
    SELECT date('{week_first}')
    UNION ALL
    SELECT date(week_start, '+7 days') FROM weeks WHERE week_start < date('{week_last}')
),
invoices AS (
    SELECT customer_id, MIN(date(invoice_date)) AS purchase_date, SUM(revenue) AS revenue
    FROM transactions
    GROUP BY customer_id, invoice
),
first_purchase AS (
    SELECT customer_id, MIN(purchase_date) AS first_purchase FROM invoices GROUP BY customer_id
)
SELECT w.week_start,
       ROUND(SUM(i.revenue), 2) AS weekly_revenue,
       ROUND(SUM(CASE WHEN i.purchase_date > f.first_purchase THEN i.revenue ELSE 0 END), 2) AS returning_revenue,
       ROUND(1.0 * SUM(CASE WHEN i.purchase_date > f.first_purchase THEN i.revenue ELSE 0 END) / SUM(i.revenue), 4) AS returning_share,
       COUNT(DISTINCT i.customer_id) AS buying_customers
FROM weeks w
JOIN invoices i
  ON i.purchase_date >= w.week_start
 AND i.purchase_date <  date(w.week_start, '+7 days')
JOIN first_purchase f ON f.customer_id = i.customer_id
GROUP BY w.week_start
ORDER BY w.week_start;

-- name: experiment_weekly_curve
-- Cumulative reactivation by week since the decision date, by arm. This is the series the
-- monitoring chart is drawn from. It is shown for reading progress, not for stopping early.
-- The holdout arm's return dates are real invoice dates. The treatment arm's return dates are
-- simulated in 02_design_experiment.py, matched to a real reactivator in the same stratum.
WITH RECURSIVE weeks(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM weeks WHERE n < 13
)
SELECT a.arm,
       w.n AS week_number,
       date('{decision_date}', '+' || (7 * w.n) || ' days') AS week_end,
       COUNT(*) AS customers,
       SUM(CASE WHEN a.return_date IS NOT NULL
                 AND a.return_date <> ''
                 AND a.return_date < date('{decision_date}', '+' || (7 * w.n) || ' days')
                THEN 1 ELSE 0 END) AS reactivated_customers,
       ROUND(1.0 * SUM(CASE WHEN a.return_date IS NOT NULL
                 AND a.return_date <> ''
                 AND a.return_date < date('{decision_date}', '+' || (7 * w.n) || ' days')
                THEN 1 ELSE 0 END) / COUNT(*), 5) AS cumulative_rate
FROM assignments a
CROSS JOIN weeks w
GROUP BY a.arm, w.n
ORDER BY a.arm, w.n;
