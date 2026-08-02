# Risk Register

| ID | Risk | Likelihood | Impact | Current mitigation | Owner | Status |
|---|---|---|---|---|---|---|
| R-01 | Naive elasticity estimates (pooled regression) drive a pricing decision with the wrong sign | Medium | High | Baseline model retained for comparison only; production recommendations use the two-way fixed-effects causal model (`python/models/causal_impact.py`), validated to 0.065 mean absolute error against known elasticity | Pricing Analytics | Mitigated |
| R-02 | Regional price-zone strategy is flagged by the fairness dispersion guardrail on every product | Low | Medium | Documented as an intentional zone-pricing decision in `governance/privacy_assessment.md`; Pricing Governance Board reviewing whether to widen the threshold or restructure zone multipliers | Pricing Governance Board | Open |
| R-03 | Promotion ROI calculation is sensitive to a near-zero cost denominator, producing extreme raw ratios | Medium | Low | `promotion_roi_capped` (winsorised to [-3, 6]) used for all reporting/aggregation; raw `promotion_roi` retained for audit | Pricing Analytics | Mitigated |
| R-04 | Naive before/after cannibalisation estimate is unreliable when category promotional density is high | Medium | Medium | Two-way FE model's `cannibalisation_coefficient_log` used as the primary read; naive method retained for comparison and the limitation documented in `docs/metrics_catalogue.md` | Pricing Analytics | Open (methodology improvement planned) |
| R-05 | Uplift targeting model has modest lift over random targeting (Qini ~0.006) using demographic features only | Medium | Medium | Documented as a model-card limitation; richer behavioural features (browse history, RFM) are the recommended next iteration | Marketing Science | Open |
| R-06 | Reconciliation check between transactional truth and the finance/POS-extract feeds shows a high nominal breach rate, partly driven by percentage-variance instability near zero-margin weeks | Medium | Medium | Materiality floor recommended before promoting this check to a hard release gate; currently informational only | Data Engineering | Open |
| R-07 | Model or guardrail thresholds become stale as the business or cost base shifts | Low | High | `configs/config.yml` and `configs/monitoring.yml` centralise thresholds under version control; quarterly threshold review scheduled | Pricing Governance Board | Mitigated |
| R-08 | Override rate on a specific recommendation rule rises without anyone noticing | Low | Medium | Override rate tracked per rule in `governance/decision_audit_log.csv` and surfaced on the Governance and Guardrails dashboard page | Pricing Governance Board | Mitigated |
| R-09 | Synthetic data volumes (dev mode) understate the dollar scale of production decisions | High | Low | Explicitly labelled "sample-scope" throughout docs and dashboards; `configs/config.yml`'s `full` volume profile documents the production-scale assumptions | Pricing Analytics | Accepted |

## Escalation path

Medium/high severity guardrail breaches and any risk moving from "Open" to
"Escalated" route to the Pricing Governance Board within 2 business days,
logged via `python/governance/approval_workflow.py` and visible on the
Governance and Guardrails dashboard page.
