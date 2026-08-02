# Privacy Impact Assessment

## Scope

This assessment covers `customers`, `transactions` (via `customer_id`),
`campaign_exposure` and `coupons` - the four synthetic datasets that carry
customer-level identifiers.

## Data minimisation

- `customer_id` is a synthetic surrogate key (`CUS-000001` style); no name,
  email address, phone number or physical address is generated or stored
  anywhere in this project.
- `age_band` and `region` are generalised (6-band age bracket, state-level
  region), not exact date of birth or address.
- 35% of transaction lines carry no `customer_id` at all (guest/anonymous
  checkout), which is preserved rather than backfilled, matching real POS
  behaviour and avoiding manufacturing an identity trail that does not exist.

## Purpose limitation

Customer-level data is used only for: (1) uplift/CATE modelling to make
targeting more efficient (fewer customers contacted for the same
incremental result), and (2) loyalty-tier/segment aggregation for the
Customer Response dashboard page. It is never used for individual
profiling decisions outside the marketing-campaign context, and the
dashboard only ever displays segment-level aggregates (loyalty tier, age
band, region) - no page displays a single customer's record.

## Access control

See `governance/access_control_matrix.md`. Row-level customer data is
restricted to the Marketing Science and Data Engineering roles; the Power
BI semantic model exposes only pre-aggregated `uplift_scored_customers.csv`
style extracts to broader audiences, with `customer_id` retained only for
join integrity in the underlying dataset, not surfaced in any visual.

## Retention

- Raw synthetic `customers.csv` and `campaign_exposure.csv`: retained for
  the project's synthetic-data lifecycle only; in production this would
  follow the organisation's CRM retention schedule (typically 7 years from
  last activity, subject to applicable privacy law).
- Model outputs (`uplift_scored_customers.csv`) are treated as derived data
  with the same retention and access constraints as the source.

## Re-identification risk

Because this is synthetic data, re-identification risk is nil by
construction. The design nonetheless follows the same controls a real
deployment would need (surrogate keys, generalised demographics, no free-text
fields, aggregated dashboard exposure) so the pattern transfers directly to
a production rollout without redesign.

## Fairness and customer-outcome checks

`python/monitoring/guardrail_monitor.py` checks price dispersion across
store regions for the same product as a proxy fairness control - flagging
where regional pricing zones create a price gap wide enough to look like
inconsistent treatment rather than a deliberate, documented regional
pricing strategy. See `governance/risk_register.md` for the current status
of that control.
