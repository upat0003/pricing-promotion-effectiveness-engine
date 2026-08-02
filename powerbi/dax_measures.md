# DAX Measures

Core measures backing the 8 dashboard pages. Written against the semantic
model in `powerbi/semantic_model.md`.

## Revenue and margin

```dax
Revenue = SUM(fact_weekly_executive[revenue])

Gross Margin Value = SUM(fact_weekly_executive[gross_margin_value])

Gross Margin % =
DIVIDE([Gross Margin Value], [Revenue])

Margin Gap vs Target (pp) =
[Gross Margin %] - AVERAGE(dim_category[target_margin_pct])

Units Sold = SUM(fact_weekly_executive[units_sold])

% Units on Promotion =
DIVIDE(SUM(fact_weekly_executive[promoted_units]), [Units Sold])
```

## Promotion ROI and incrementality

```dax
Promotion ROI (avg) =
AVERAGE(promotion_performance[promotion_roi_capped])

Promotions Evaluated = COUNTROWS(promotion_performance)

Ineffective Promotions =
CALCULATE(COUNTROWS(promotion_performance), promotion_performance[is_effective] = FALSE())

% Ineffective Promotions =
DIVIDE([Ineffective Promotions], [Promotions Evaluated])

Incremental Units = SUM(promotion_performance[incremental_units])

Incremental Margin = SUM(promotion_performance[incremental_margin])

Total Promotion Cost = SUM(promotion_performance[promotion_cost])

Net Promotion Margin Impact =
[Incremental Margin] - [Total Promotion Cost]

Incremental Uplift % =
AVERAGE(promotion_performance[incremental_uplift_pct])
```

## Elasticity and margin optimisation

```dax
Estimated Elasticity (Causal) =
AVERAGE(elasticity_causal[estimated_elasticity])

Elasticity Estimation Error (Causal) =
AVERAGE(elasticity_causal[estimation_error])

Elasticity Estimation Error (Baseline) =
AVERAGE(elasticity_baseline[estimation_error])

Margin-Maximising Discount % =
AVERAGE(margin_optimisation[margin_maximising_discount_depth_pct])

Revenue-Maximising Discount % =
AVERAGE(margin_optimisation[revenue_maximising_discount_depth_pct])
```

## Customer response / uplift

```dax
Predicted Uplift (avg) = AVERAGE(uplift_scored_customers[predicted_uplift])

Top Decile Uplift =
CALCULATE([Predicted Uplift (avg)], uplift_scored_customers[decile] = 0)

Campaign ATE =
DIVIDE(
    CALCULATE(AVERAGE(uplift_scored_customers[predicted_uplift]), ALL(uplift_scored_customers)),
    1
)

Experiments Registered = COUNTROWS(experiment_registry)

Experiments Significant =
CALCULATE(COUNTROWS(experiment_registry), experiment_registry[significant_at_95pct] = TRUE())
```

## Governance and guardrails

```dax
Guardrail Breaches = COUNTROWS(guardrail_breaches)

High Severity Breaches =
CALCULATE([Guardrail Breaches], guardrail_breaches[severity] = "high")

Decisions Logged = COUNTROWS(decision_audit_log)

Auto-Approved Decisions =
CALCULATE([Decisions Logged], decision_audit_log[decision] = "Auto-approved")

Override Rate =
DIVIDE(
    CALCULATE([Decisions Logged], decision_audit_log[overridden] = TRUE()),
    [Decisions Logged]
)

Data Quality Exceptions = COUNTROWS(data_quality_exceptions)
```

## Alert thresholds (used for conditional formatting)

| Measure | Warning | Critical |
|---|---|---|
| Promotion ROI (avg) | < 1.0x | < 0.5x |
| Gross Margin % | < target - 2pp | < target - 5pp |
| Override Rate | > 15% | > 25% |
| High Severity Breaches | > 0 | > 5 |
