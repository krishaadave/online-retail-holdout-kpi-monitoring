# Data

The dataset is not committed to this repo. Download it and put it here.

| | |
|---|---|
| Source | UCI Machine Learning Repository, dataset 502, Online Retail II |
| Download | https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip |
| Dataset page | https://archive.ics.uci.edu/dataset/502/online+retail+ii |
| Licence | CC BY 4.0 |
| Citation | Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D |

Steps:

```bash
cd data
curl -L -o online_retail_ii.zip "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
unzip online_retail_ii.zip          # writes online_retail_II.xlsx, about 43.5 MB
cd ..
python3 analysis/01_prepare_data.py  # writes data/clean_transactions.csv.gz
```

The workbook has two worksheets, `Year 2009-2010` and `Year 2010-2011`, which overlap between
1 and 9 December 2010. `01_prepare_data.py` concatenates them and drops exact duplicate lines,
which removes that overlap.

## Files in this folder

| File | What it is |
|---|---|
| `sample_transactions.csv` | 20 real invoices from the cleaned table, for shape only |
| `experiment_assignments.csv` | the 2,580 row assignment file: arm, stratum, simulated outcome, return date, seeds |

## What the cleaning does, and how much it removes

| Rule | Rows removed |
|---|---|
| Exact duplicate lines across the two worksheets | 34,335 |
| No customer ID, so the sale cannot be attributed to anyone | 235,151 |
| Cancellations, invoice numbers starting with C | 18,390 |
| Non-positive quantity or price | 70 |
| Postage, carriage, adjustments, bank charges and test entries | 2,848 |
| The partial final month, December 2011, which stops mid-day on the 9th | 16,964 |

Left: 759,613 lines, 35,818 invoices, 5,824 customers, GBP 16,556,340 of product revenue.
