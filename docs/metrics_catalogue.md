# Metrics Catalogue

Every metric shown on a dashboard page or quoted in the business case is
defined here, with its formula, owner and the module that computes it.
Values are from the most recent `python -m python.pipeline` run
(`artifacts/run_summary.json`) and refresh automatically on re-run.

| Metric | Formula | Computed in | Owner | Latest value |
|---|---|---|---|---|
| Gross margin % | `sum(gross_margin_value) / sum(revenue)` | `sql/gold/02_facts.sql` | Finance | 42.5% |
| Baseline units | Mean weekly units in the 4 weeks before a promotion started, x promotion duration in weeks | `python/features/promotion_performance.py` | Pricing Analytics | - |
| Incremental units | `actual_units - baseline_units` during the promotion window | `python/features/promotion_performance.py` | Pricing Analytics | - |
| Promotion cost | `min(baseline_units, actual_units) x max(0, pre_promo_price - promo_price)` | `python/features/promotion_performance.py` | Pricing Analytics | $41.1k (12mo sample) |
| Incremental margin | `incremental_units x max(0, promo_price - unit_cost)` | `python/features/promotion_performance.py` | Pricing Analytics | $11.7k (12mo sample) |
| Promotion ROI | `incremental_margin / promotion_cost` (capped to [-3, 6] for reporting) | `python/features/promotion_performance.py` | Pricing Analytics | 0.49x mean |
| % ineffective promotions | Share of evaluated promotions with `promotion_roi < 1.0` | `python/features/promotion_performance.py` | Pricing Analytics | 85.3% |
| Cannibalisation rate (naive) | `(quiet_week_baseline - actual) / quiet_week_baseline` for a category sibling during a promotion window | `python/features/cannibalization.py` | Pricing Analytics | -2.1% (see limitation below) |
| Price elasticity (baseline) | OLS coefficient on `ln(price)` in `ln(units) ~ ln(price)`, pooled by category | `python/models/elasticity_model.py` | Pricing Analytics | Wrong sign in 5/10 categories - comparison only |
| Price elasticity (causal) | Coefficient on `ln(price)` in a two-way (product + week) fixed-effects panel regression | `python/models/causal_impact.py` | Pricing Analytics | 0.065 mean abs. error vs truth |
| Cannibalisation coefficient (causal) | Coefficient on `sibling_promo_active` in the same two-way FE regression | `python/models/causal_impact.py` | Pricing Analytics | Negative in 8/10 categories |
| Customer treatment effect (ATE) | `mean(purchased | treatment) - mean(purchased | control)` on a randomised campaign | `python/governance/experiment_registry.py` | Marketing Science | +9.3 pp overall |
| CATE (predicted uplift) | T-learner difference in predicted purchase probability, treatment model minus control model | `python/models/uplift_model.py` | Marketing Science | Top decile 15.9% |
| Qini coefficient | Normalised area between the model's cumulative uplift curve and random targeting | `python/models/uplift_model.py` | Marketing Science | 0.0056 |
| Margin-maximising discount depth | Grid-search discount depth maximising `(price - cost) x units` subject to the margin-floor guardrail | `python/models/margin_optimizer.py` | Pricing Analytics | 0% in all 10 categories |
| Revenue-maximising discount depth | Grid-search discount depth maximising `price x units` subject to the margin-floor guardrail | `python/models/margin_optimizer.py` | Pricing Analytics | Up to 21% for the most elastic categories |
| PSI (feature drift) | Population Stability Index between a reference and current window | `python/monitoring/drift_monitor.py` | Data Engineering | All features "stable" this run |
| Guardrail breach count | Count of promotions/margin-weeks/products failing a `configs/config.yml` guardrail | `python/monitoring/guardrail_monitor.py` | Pricing Governance Board | 221 (0 high severity) |
| Reconciliation variance | `abs(transaction_truth - independent_feed) / transaction_truth` | `sql/gold/02_facts.sql` | Finance / Data Engineering | Flagged at >5% |
| Override rate | Share of recommendations with `decision = 'Overridden'` | `python/governance/approval_workflow.py` | Pricing Governance Board | 13.5% |

## Known methodology limitations (documented, not hidden)

- **Cannibalisation (naive method)**: measured at -2.1% on average, i.e.
  slightly *positive* sibling sales during a promotion window rather than
  the expected loss. This is a real finding, not an error: at this
  project's promotional density, "quiet" (no-category-promotion) baseline
  weeks are scarce and confounded with calendar effects. The two-way
  fixed-effects model's `cannibalisation_coefficient_log` (negative in 8 of
  10 categories) is the recommended read; see `governance/risk_register.md` R-04.
- **Reconciliation variance**: the percentage-based check is unstable for
  weeks with a small margin denominator. A materiality floor is recommended
  before this becomes a hard release gate (`governance/risk_register.md` R-06).
