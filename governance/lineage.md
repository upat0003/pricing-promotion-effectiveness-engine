# Data Lineage

```mermaid
flowchart LR
    subgraph Source systems
        A1[Merchandising: products, categories, prices, costs]
        A2[POS / Ecommerce: transactions]
        A3[CRM / Loyalty: customers, campaign_exposure, coupons]
        A4[Supply Chain: inventory]
        A5[Finance: margins, sales_outcomes]
        A6[Competitive Intel: competitor_prices]
        A7[Trade Marketing: promotions, markdowns]
    end

    subgraph Bronze [Bronze - sql/bronze]
        B1[bronze_* views over raw CSV]
    end

    subgraph Silver [Silver - sql/silver]
        S1[Cleaned + conformed: dedup, type cast,\nrule-based exception routing]
        S2[(silver_data_quality_exceptions)]
    end

    subgraph Gold [Gold - sql/gold]
        G1[(dim_product, dim_store, dim_customer,\ndim_promotion, dim_date)]
        G2[(fact_transactions)]
        G3[(fact_weekly_product_store)]
        G4[(fact_reconciliation)]
    end

    subgraph Features [AI/Analytics - python/features, python/models]
        F1[promotion_performance.py]
        F2[cannibalization.py]
        F3[elasticity_model.py / causal_impact.py]
        F4[uplift_model.py]
        F5[margin_optimizer.py / demand_simulation.py]
        F6[recommendation_engine.py]
    end

    subgraph Governance
        GV1[guardrail_monitor.py / drift_monitor.py]
        GV2[approval_workflow.py / experiment_registry.py / model_registry.py]
    end

    subgraph Serving
        P1[(powerbi/data/*.csv)]
        P2[Power BI semantic model]
    end

    A1 & A2 & A3 & A4 & A5 & A6 & A7 --> B1 --> S1
    S1 -.rejected records.-> S2
    S1 --> G1 & G2 --> G3 --> G4
    G1 & G2 & G3 --> F1 & F2 & F3
    F3 --> F5 --> F6
    F1 --> F6
    A3 --> F4
    F1 & F3 & F4 & F5 & F6 --> GV1 --> GV2
    F6 & GV1 & GV2 --> P1 --> P2
```

## Column-level lineage for the headline metrics

| Dashboard metric | Traced back through |
|---|---|
| Gross margin % | `fact_weekly_product_store.gross_margin_value / revenue` <- `fact_transactions` <- `silver_transactions` ASOF-joined to `silver_costs` |
| Promotion ROI | `python/features/promotion_performance.py` <- `fact_weekly_product_store` + `dim_promotion` |
| Price elasticity | `python/models/causal_impact.py` <- `fact_weekly_product_store` + `dim_product` |
| Predicted uplift | `python/models/uplift_model.py` <- `data/raw/campaign_exposure.csv` (independent of the warehouse; a CRM experiment table) |
| Guardrail breaches | `python/monitoring/guardrail_monitor.py` <- `dim_promotion`, `fact_weekly_product_store`, `silver_prices` x `silver_stores` |

Every gold table and every model output is reproducible end to end by
re-running `python -m python.pipeline` against the same raw CSVs - there is
no manually-edited intermediate step anywhere in the chain.
