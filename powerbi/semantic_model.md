# Power BI Semantic Model

## Star schema

```mermaid
erDiagram
    DIM_PRODUCT ||--o{ FACT_WEEKLY : "product_id"
    DIM_STORE ||--o{ FACT_WEEKLY : "store_id"
    DIM_DATE ||--o{ FACT_WEEKLY : "week_ending"
    DIM_PROMOTION ||--o{ PROMOTION_PERFORMANCE : "promotion_id"
    DIM_PRODUCT ||--o{ PROMOTION_PERFORMANCE : "product_id"
    DIM_CUSTOMER ||--o{ UPLIFT_SCORED_CUSTOMERS : "customer_id"

    DIM_PRODUCT {
        string product_id PK
        string category_name
        string brand
        string status
    }
    DIM_STORE {
        string store_id PK
        string region
        string format
    }
    DIM_DATE {
        date week_ending PK
        int iso_week
        int quarter
    }
    DIM_PROMOTION {
        string promotion_id PK
        string promo_type
        string funding_source
        string approval_status
    }
    FACT_WEEKLY {
        string product_id FK
        string store_id FK
        date week_ending FK
        double units_sold
        double revenue
        double gross_margin_value
    }
    PROMOTION_PERFORMANCE {
        string promotion_id FK
        string product_id FK
        double promotion_roi_capped
        double incremental_units
        boolean is_effective
    }
    UPLIFT_SCORED_CUSTOMERS {
        string customer_id FK
        string campaign_id
        double predicted_uplift
        int decile
    }
```

## Tables and source files

| Semantic model table | Source file | Load mode |
|---|---|---|
| fact_weekly_executive | `powerbi/data/fact_weekly_executive.csv` | Import |
| promotion_performance | `powerbi/data/promotion_performance.csv` | Import |
| cannibalisation_report | `powerbi/data/cannibalisation_report.csv` | Import |
| elasticity_baseline / elasticity_causal | `powerbi/data/elasticity_baseline.csv`, `elasticity_causal.csv` | Import |
| uplift_scored_customers | `powerbi/data/uplift_scored_customers.csv` | Import |
| margin_optimisation | `powerbi/data/margin_optimisation.csv` | Import |
| recommendations | `powerbi/data/recommendations.csv` | Import |
| guardrail_breaches | `powerbi/data/guardrail_breaches.csv` | Import |
| decision_audit_log | `powerbi/data/decision_audit_log.csv` | Import |
| experiment_registry | `powerbi/data/experiment_registry.csv` | Import |
| data_quality_exceptions | `powerbi/data/data_quality_exceptions.csv` | Import |
| dim_date | Generated in Power Query from min/max `week_ending` | Import |

## Relationships

- `fact_weekly_executive[category_name]` <-> category slicer used across all
  pages (single direction, many-to-one against a generated category
  dimension).
- `promotion_performance[promotion_id]` -> `decision_audit_log` and
  `guardrail_breaches` are related on `product_id` (many-to-many, cross
  filter both directions) so the Recommendation Review and Governance pages
  can slice each other.
- `uplift_scored_customers[campaign_id]` -> `experiment_registry[campaign_id]`
  (many-to-one) to let the Customer Response page drill into the
  experiment-level significance test.

## Row-level security (production design)

Not implemented in this synthetic-data build (single workspace, no real
users), but designed for: an RLS role `Category Manager` filtering
`dim_product[category_name] = USERPRINCIPALNAME()`-mapped lookup table, and
a `Store Operations` role filtering `dim_store[store_id]` similarly - see
`governance/access_control_matrix.md`.

## Calculation groups

A single calculation group, `Time Intelligence`, with three calculation
items (`Current Period`, `Prior Period`, `% Change`) applied to the base
measures in `dax_measures.md`, so every trend visual can reuse one measure
instead of duplicating a `Prior Period` version of each metric.
