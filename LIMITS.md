# Limits: what is real here, and what is simulated

The README says this at the top and again in its Limits section. This file puts it in one place, so a reader can see exactly which parts of the result are data and which are assumption.

## What is real

- **The transaction data.** UCI Machine Learning Repository, Online Retail II, public and CC BY 4.0, cited in the README.
- **The customer list, the eligibility pool, the stratified 50/50 split, the holdout's outcomes**, and every invoice and pound attached to them.
- **The weekly KPI series**, all computed from real invoices.
- **The design rules**, fixed in `docs/experiment_protocol.md` before any outcome was looked at.

## What is simulated

- **The treatment arm.** Each contacted customer's outcome is drawn from their stratum's real reactivation rate multiplied by an assumed 1.20x uplift, and each simulated reactivator is matched to a real one for order value and day of return.
- **The 1.20x itself.** It is an assumption, chosen because it sits at the smallest effect this list can detect. It is not evidence that a win-back email works.
- **The economics.** GBP 1.00 per contact and a 35% gross margin are assumptions, shown in a grid so a reader can substitute their own.

## What is not recorded

- **Any campaign.** Nobody was contacted, no email was sent, no money was spent and no company was involved.
- **Margin, marketing cost or acquisition cost.** The dataset holds none of them.
- **Attribution beyond the 90 day window.**
- **The workbook.** It is not committed. `data/README.md` gives the download step, and nothing here can be rebuilt without it.

## What a reader should not conclude

- That a win-back campaign lifted reactivation by 28%. The gap is a simulation on a stated assumption.
- That the p value is evidence about the world. It describes a comparison inside a simulated arm.
- That a real campaign would behave like this one. Undelivered email, duplicate contacts and people who see the offer twice are all absent.
