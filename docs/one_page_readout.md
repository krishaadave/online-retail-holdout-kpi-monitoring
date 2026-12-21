# One page readout

**Independent portfolio analysis on public data. The campaign is a simulation. Nobody was
contacted and no company ran this test.**

## The question

A giftware wholesaler has 5,824 identified customers and no subscription. If the retention
team contacts customers who have gone quiet, how many extra come back, what is that worth,
and how would they know it worked?

## The design

- Decision date 1 March 2011. List: bought in the previous 12 months, nothing in the
  previous 90 days. **2,580 customers.**
- Random 50/50 split, stratified on recency and past spend, six strata. **1,290 holdout,
  1,290 treatment.**
- Holdout is never contacted and is counted the same way. Whatever the holdout does is what
  the treatment would have done anyway.
- One primary metric, fixed in advance: share of the arm with a purchase in the 90 days to
  30 May 2011. One decision, at week 13, on incremental gross profit.
- Treatment outcomes are simulated at an assumed 1.20x uplift on each stratum's real
  reactivation rate. Every simulated reactivator takes a real reactivator's order value and
  day of return from the same stratum.

## The result

| | Holdout | Treatment (simulated) |
|---|---|---|
| Bought again within 90 days | 22.7% | 29.2% |

- **+6.4 percentage points, 95% interval +3.1 to +9.8.** p = 0.0002. The stratified estimate
  is the same.
- **83 extra reactivations**, or 64 per 1,000 customers contacted.
- **GBP 48,309 incremental revenue**, interval GBP 13,202 to GBP 82,853. At a 35% margin and
  GBP 1.00 per contact that is GBP 15,618 of gross profit, as a point estimate.
- **The decision rule is not answered here.** It needs the lower end of a 95% interval on
  incremental gross profit, and this analysis reports no interval on gross profit: only the
  point estimate of GBP 15,618. So the test reports an effect and leaves ship or no ship open.
- Without the holdout the same campaign would have been credited with GBP 197,283, four
  times the measured effect, because the list was selected on having spent nothing.

## The limits

- The uplift is an assumption, not a finding. The interval covers the comparison; the
  sensitivity table covers the assumption.
- At 1,290 per arm the smallest detectable effect is 4.8 points (1.21x). A true 1.10x lift
  would be detected only 27% of the time, so a null result on a list this size proves
  nothing either.
- Revenue, not profit. Margin and contact cost are stated assumptions with a grid.
- No acquisition cost, no attribution beyond 90 days, and 22.8% of rows have no customer ID
  and are dropped.
- One retailer, one country, two years, one decision date.
- The p value describes a comparison inside a simulated arm. It is not evidence about the
  world, and it does not say a real win-back email works.
- The uplift is applied proportionally to every stratum, so the biggest absolute gains land in
  the high spend, recently lapsed strata and the smallest in the low spend ones. A real
  campaign could work better or worse in any one of them.
- A real campaign would add its own operational noise: undelivered email, duplicate contacts,
  people who see the offer twice. None of that is in the simulation.
- The workbook is not in the repo. `data/README.md` has the download step, and nothing here
  can be rebuilt without it.

## What a team would do next

1. **Do not run this as a prove it or kill it test.** Break even is a 2.3% lift at GBP 1.00
   per contact and a 35% margin. The economics are far less demanding than the measurement.
2. **Hold out a slice for measurement, not half the list.** A 10% rolling holdout on a list
   this size measures a large effect slowly and protects most of the revenue. Keep the
   holdout long lived so the same customers are not repeatedly contacted and then used as
   their own control.
3. **Set the decision on money, not on a percentage.** Incremental gross profit against the
   contact cost, with the interval reported. Here the interval on revenue is GBP 13,000 to
   GBP 83,000, which is a decision a finance team can make and a percentage point is not.
4. **Target by value and recency, in that order.** Baseline reactivation runs from 12% in the
   low spend, 181 to 365 day stratum to 42% in the high spend, 91 to 180 day stratum. Contact
   cost is flat and revenue per reactivator is not.
5. **Fix the calendar before the campaign.** The business issued no invoices between 24
   December and 3 January, and at-risk revenue peaks at 28.7% in the last week of February.
   Contact timing has to sit either side of that, not inside it.
6. **Instrument it properly next time.** Log the contact date, the channel and the cost per
   customer. None of those exist in this dataset, which is why the cost side of the
   calculation has to be assumed.
