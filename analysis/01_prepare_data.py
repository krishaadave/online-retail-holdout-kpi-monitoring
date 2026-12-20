"""
Step 1: turn the raw UCI Online Retail II workbook into one clean transaction table.

Input : data/online_retail_II.xlsx (download instructions in data/README.md)
Output: data/clean_transactions.csv.gz

This is the same cleaning rule set as the companion cohort-retention analysis of the
same dataset, so row counts and totals match across the two repos.

Every rule below removes rows for a stated reason and prints the count, so the size
of each exclusion is visible rather than buried.
"""
import argparse
import os
import sys

import pandas as pd

SHEETS = ["Year 2009-2010", "Year 2010-2011"]

# Non-merchandise stock codes present in the file: postage, manual adjustments,
# carriage, bank charges, test entries. They are real money on the invoice but
# not product sales, so they are excluded from a product-revenue view.
NON_PRODUCT_CODES = {
    "M", "POST", "C2", "DOT", "D", "ADJUST", "ADJUST2", "BANK CHARGES",
    "TEST001", "TEST002", "PADS", "SP1002", "AMAZONFEE", "gift_0001_20",
    "gift_0001_40", "gift_0001_50", "gift_0001_80", "gift_0001_30",
}


def load_raw(path: str) -> pd.DataFrame:
    frames = []
    for sheet in SHEETS:
        df = pd.read_excel(path, sheet_name=sheet, engine="openpyxl")
        df["sheet"] = sheet
        frames.append(df)
    raw = pd.concat(frames, ignore_index=True)
    raw = raw.rename(columns={
        "Invoice": "invoice", "StockCode": "stock_code", "Description": "description",
        "Quantity": "quantity", "InvoiceDate": "invoice_date", "Price": "unit_price",
        "Customer ID": "customer_id", "Country": "country",
    })
    return raw


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/online_retail_II.xlsx")
    ap.add_argument("--output", default="data/clean_transactions.csv.gz")
    args = ap.parse_args()

    if not os.path.exists(args.input):
        sys.exit(f"Missing {args.input}. See data/README.md for the download step.")

    raw = load_raw(args.input)
    n0 = len(raw)
    print(f"raw rows: {n0:,}")

    # The two workbook sheets both cover 1-9 Dec 2010, so the same line can appear
    # twice. Duplicates are dropped on the full line, ignoring which sheet it came from.
    raw = raw.drop(columns=["sheet"]).drop_duplicates()
    print(f"after dropping exact duplicate lines: {len(raw):,} (-{n0 - len(raw):,})")
    n1 = len(raw)

    # No customer id means the sale cannot be attributed to anyone, so it cannot
    # enter a customer-level analysis.
    raw = raw[raw["customer_id"].notna()].copy()
    raw["customer_id"] = raw["customer_id"].astype(int)
    print(f"after dropping rows with no customer id: {len(raw):,} (-{n1 - len(raw):,})")
    n2 = len(raw)

    invoice = raw["invoice"].astype(str).str.upper()
    cancelled = invoice.str.startswith("C")
    raw = raw[~cancelled]
    print(f"after dropping cancellations: {len(raw):,} (-{int(cancelled.sum()):,})")
    n3 = len(raw)

    bad = (raw["quantity"] <= 0) | (raw["unit_price"] <= 0)
    raw = raw[~bad]
    print(f"after dropping non-positive quantity or price: {len(raw):,} (-{int(bad.sum()):,})")
    n4 = len(raw)

    code = raw["stock_code"].astype(str).str.strip()
    is_product = code.str.match(r"^\d{5}[A-Za-z]{0,3}$") & ~code.isin(NON_PRODUCT_CODES)
    raw = raw[is_product]
    print(f"after dropping postage/adjustment/test lines: {len(raw):,} (-{int((~is_product).sum()):,})")
    n5 = len(raw)

    # The file stops mid-day on 9 Dec 2011. December 2011 is a partial month and
    # would make the last weeks of any time series look like a collapse.
    cutoff = pd.Timestamp("2011-12-01")
    raw = raw[raw["invoice_date"] < cutoff]
    print(f"after dropping the partial final month (Dec 2011): {len(raw):,} (-{n5 - len(raw):,})")

    raw["revenue"] = (raw["quantity"] * raw["unit_price"]).round(2)
    raw["invoice_month"] = raw["invoice_date"].dt.to_period("M").astype(str)

    out = raw[[
        "invoice", "stock_code", "description", "quantity", "invoice_date",
        "unit_price", "revenue", "customer_id", "country", "invoice_month",
    ]].sort_values(["invoice_date", "invoice"])

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    out.to_csv(args.output, index=False, compression="gzip")
    print()
    print(f"clean rows: {len(out):,}")
    print(f"customers: {out['customer_id'].nunique():,}")
    print(f"invoices: {out['invoice'].nunique():,}")
    print(f"date range: {out['invoice_date'].min()} -> {out['invoice_date'].max()}")
    print(f"product revenue: {out['revenue'].sum():,.2f} GBP")
    print(f"written to {args.output}")


if __name__ == "__main__":
    main()
