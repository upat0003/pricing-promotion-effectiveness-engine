# Technical Architecture

## System overview

```mermaid
flowchart TB
    subgraph Synthetic source systems
        SRC[python/ingestion/generate_synthetic_data.py\n+ simulate_transactions.py]
    end

    subgraph Medallion warehouse - DuckDB stands in for Fabric Warehouse
        BZ[Bronze\nsql/bronze/*.sql]
        SV[Silver\nsql/silver/*.sql]
        GD[Gold\nsql/gold/*.sql]
    end

    subgraph dbt project - parallel transformation path
        DBT[dbt/models/staging,intermediate,marts]
    end

    subgraph AI and analytics layer
        FEAT[python/features]
        MODELS[python/models]
    end

    subgraph Governance and monitoring
        MON[python/monitoring]
        GOV[python/governance]
    end

    subgraph Serving
        PBI_DATA[powerbi/data/*.csv]
        PBI[Power BI semantic model\n8 dashboard pages]
    end

    SRC --> BZ --> SV --> GD
    SV -.reads same raw CSVs.-> DBT
    GD --> FEAT --> MODELS --> MON --> GOV --> PBI_DATA --> PBI
    FEAT --> PBI_DATA
```

## Why DuckDB for Fabric

Every SQL file under `sql/` is written in ANSI-leaning DuckDB SQL and
organised exactly as Fabric Lakehouse/Warehouse artefacts would be: bronze
views over raw files, silver conformance with an explicit exception ledger,
gold dimensional tables. Porting to Fabric means pointing the same SQL at
OneLake shortcuts and Warehouse tables instead of `read_csv_auto` - the
transformation logic itself does not change. `python/transformation/build_warehouse.py`
is the local stand-in for a Fabric pipeline's "run bronze, then silver, then
gold" orchestration.

## Why a Python pipeline layer, not just SQL

Elasticity/uplift/causal modelling, Monte Carlo demand simulation, and the
rules-based recommendation engine are genuinely easier to reason about and
test in Python (statsmodels, scikit-learn) than in SQL. `python/pipeline.py`
is the single entry point that runs the whole thing end to end and is what
CI exercises.

## Medallion layer contract

| Layer | Responsibility | Idempotent? | Tests |
|---|---|---|---|
| Bronze | Typed pass-through views, one per source file | Yes (views) | Row count sanity in `tests/` |
| Silver | Dedup, conformance, rule-based exception routing | Yes (recreated each run) | `dbt/tests/`, `tests/test_pipeline.py` |
| Gold | Dimensional star schema, ASOF-joined cost/margin, reconciliation | Yes | `dbt/models/marts/schema.yml`, `tests/test_pipeline.py` |
| Features/Models | Elasticity, uplift, causal impact, margin optimisation | Deterministic given a fixed random seed | `tests/test_models.py` |
| Governance | Guardrail checks, approval workflow, experiment registry | Yes | `tests/test_governance.py` |
| Serving | `powerbi/data/*.csv` exports | Yes | Manual + CI smoke run |

## Configuration and dev mode

`configs/config.yml`'s `dev_mode` flag (or the `PRICING_ENGINE_DEV_MODE`
environment variable) switches between a small synthetic estate (18 stores,
220 products, 78 weeks - the default, full pipeline runs in under two
minutes) and a `full` production-scale profile (140 stores, 3,200 products,
156 weeks) used for load-testing the pipeline's runtime and memory
footprint before a real rollout. No code changes are required to switch.

## Scaling to production size

1. Flip `dev_mode: false` in `configs/config.yml` (or the environment
   variable override) and re-run `python -m python.pipeline`.
2. Swap `python/utils/db.py`'s DuckDB connection for a Fabric Warehouse SQL
   endpoint connection string; the SQL files do not change.
3. Replace `read_csv_auto` sources in `sql/bronze/` with OneLake shortcut
   references.
4. Move the synthetic data generator's role to real source-system
   extracts landing in `data/raw/` on the same schema.
5. Schedule `python -m python.pipeline` (or the dbt-equivalent build) as a
   Fabric pipeline / Data Factory trigger instead of a manual run.

## Repository map

See the top-level `README.md` for the full folder-by-folder description.
