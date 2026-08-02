# Pricing and Promotion Effectiveness Engine

A production-style analytics and AI platform for a retailer that runs
frequent price promotions but cannot reliably tell genuine incremental
sales apart from discounting that would have happened anyway. Built on a
Medallion architecture (DuckDB standing in for Microsoft Fabric), with a
parallel dbt project, causal/uplift modelling, a governed recommendation
engine, and an 8-page Power BI dashboard package - all running against
realistic, messy synthetic data.

> **The headline finding**: across the 400 promotions evaluated in this
> sample, the average promotion returns **$0.49 of incremental gross
> margin per $1 of discount given away**, and **85.3% run below a 1.0x ROI
> break-even** - while blended gross margin still looks healthy at 42.5%.
> See `docs/business_case.md` for the full story.

![Pricing Executive Overview](powerbi/Screenshots/01_pricing_executive_overview.png)

## What's in this repository

| Layer | Where | Highlights |
|---|---|---|
| Business | `docs/` | Business case, operating model, metrics catalogue, executive presentation, interview guides |
| Data | `data/`, `sql/`, `dbt/` | 15 synthetic source datasets, bronze/silver/gold Medallion SQL, parallel dbt project |
| AI/Analytics | `python/features/`, `python/models/` | Elasticity (naive + causal), uplift, cannibalisation, margin optimisation, demand simulation, recommendations |
| Governance | `governance/`, `python/governance/` | Data catalogue, access control, privacy, risk register, model card, approval workflow, experiment registry |
| Monitoring | `python/monitoring/` | Guardrail checks, PSI drift monitoring |
| BI | `powerbi/` | Semantic model, DAX measures, 8-page dashboard spec, reproducible screenshot renderer |
| Engineering | `.github/workflows/`, `tests/`, `Dockerfile` | CI, unit/integration tests, containerised run |

## Architecture

```mermaid
flowchart LR
    A[Synthetic source systems\npython/ingestion] --> B[Bronze\nsql/bronze]
    B --> C[Silver\nsql/silver]
    C --> D[Gold star schema\nsql/gold]
    D --> E[AI/Analytics\npython/features, python/models]
    E --> F[Governance & Monitoring\npython/governance, python/monitoring]
    F --> G[powerbi/data/*.csv]
    G --> H[Power BI - 8 pages]
```

Full architecture, data-flow and governance-workflow diagrams:
`docs/architecture.md`, `governance/lineage.md`, `docs/operating_model.md`.

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Generates the synthetic estate, builds the DuckDB warehouse, trains every
# model, runs governance/monitoring checks, and exports powerbi/data/*.csv.
# Runs in under two minutes on the default dev-scale synthetic estate.
python -m python.pipeline

# Renders powerbi/Screenshots/*.png and powerbi/Mockups/*.png (8 pages each)
python powerbi/Templates/render_mockups.py

# Run the test suite
pytest -q
```

Or with Docker:

```bash
docker compose up pipeline render_dashboards
```

## Dev mode vs full scale

`configs/config.yml`'s `dev_mode: true` (default) runs against 18 stores,
220 products, 6,000 customers and 78 weeks of history - small enough that
the whole pipeline runs in under two minutes. Set `dev_mode: false` (or
`PRICING_ENGINE_DEV_MODE=0`) to switch to the `full` profile (140 stores,
3,200 products, 156 weeks) for load-testing at production scale. No code
changes are required either way - see `docs/architecture.md` for the full
scaling note.

## AI/analytics layer

| Model | What it does | Key result (this run) |
|---|---|---|
| Baseline elasticity (`python/models/elasticity_model.py`) | Pooled log-log OLS per category | Wrong-signed in 5/10 categories, R²=0.013 - kept as a documented failure case |
| Causal elasticity (`python/models/causal_impact.py`) | Two-way fixed-effects panel regression | Correct sign in 10/10 categories, 0.065 mean abs. error vs true simulated elasticity |
| Uplift model (`python/models/uplift_model.py`) | T-learner CATE on a randomised campaign experiment | Segment uplift within ~1.5pp of true simulated effect; top decile 15.9% vs 9.3% campaign average |
| Cannibalisation (`python/features/cannibalization.py`, `causal_impact.py`) | Category-sibling sales impact of a promotion | Naive method unstable under dense promo calendars (documented limitation); causal coefficient negative in 8/10 categories |
| Margin optimiser (`python/models/margin_optimizer.py`) | Grid search over discount depth | Margin-maximising discount is 0% in all 10 categories at current elasticity |
| Recommendation engine (`python/models/recommendation_engine.py`) | Rules layer combining the above | 178 products assessed, 100 flagged high priority |

All numbers are computed by the pipeline against the synthetic data in this
repository, validated against held-out ground truth in `data/reference/`
(not hard-coded) - re-run `python -m python.pipeline` to regenerate them.

## Power BI dashboard

8 pages, each with a colour-coded legend, labelled axes, a hover-tooltip
callout, a cross-filter highlight and a persistent filter-chip row:

1. Pricing Executive Overview
2. Promotion ROI
3. Incremental Uplift
4. Margin Impact
5. Price Elasticity
6. Customer Response
7. Recommendation Review
8. Governance and Guardrails

Specification: `powerbi/dashboard_specification.md` · Semantic model:
`powerbi/semantic_model.md` · DAX: `powerbi/dax_measures.md` · Theme:
`powerbi/theme.json` · Screenshots: `powerbi/Screenshots/` · Annotated
walkthrough mockups: `powerbi/Mockups/`.

## Governance

`governance/` contains an executable governance package, not just
documentation: a data catalogue, access-control matrix, privacy
assessment, risk register and model card, backed by runnable Python
(`python/governance/`) that produces a real approval workflow, override
tracking with reason codes, an experiment registry with computed
statistical significance, and guardrail/drift monitoring.

## Documentation index

| Doc | Purpose |
|---|---|
| `docs/business_case.md` | Problem, stakeholders, baseline/target KPIs, financial value, adoption plan |
| `docs/architecture.md` | Technical architecture, Medallion contract, scaling to production |
| `docs/data_dictionary.md` | Column-level reference for every dataset |
| `docs/metrics_catalogue.md` | Every metric, its formula, owner and latest computed value |
| `docs/operating_model.md` | Approval workflow, decision rights, escalation |
| `docs/executive_presentation.md` | Slide narrative + five-minute walkthrough script |
| `docs/technical_interview_guide.md` | How to explain the build in a technical interview |
| `docs/business_interview_guide.md` | How to explain the value in a business interview |
| `docs/portfolio_summary.md` | Resume-ready bullet points |

## Repository structure

```
configs/            Runtime configuration (dev/full volumes, guardrails, monitoring thresholds)
data/                raw (gitignored, regenerated) / reference (ground truth) / processed (DuckDB) / samples (committed preview)
python/
  ingestion/         Synthetic data generation
  transformation/     DuckDB warehouse build orchestration
  features/           Promotion performance, cannibalisation
  models/             Elasticity, causal impact, uplift, margin optimisation, demand simulation, recommendations
  monitoring/         Guardrail checks, drift monitoring
  governance/          Approval workflow, experiment registry, model registry
  utils/               Config, logging, DuckDB helpers
sql/                 bronze / silver / gold / analytics DuckDB SQL
dbt/                 Parallel dbt project (staging/intermediate/marts)
powerbi/             Semantic model, DAX, dashboard spec, theme, Templates (renderer), Screenshots, Mockups, data exports
governance/           Data catalogue, lineage, DQ rules, privacy, access control, risk register, model card
docs/                Business case, architecture, dictionaries, presentations, interview guides
tests/               Unit + integration tests
.github/workflows/   CI (lint, tests, full pipeline smoke run, screenshot render)
```

## License

MIT - see `LICENSE`.
