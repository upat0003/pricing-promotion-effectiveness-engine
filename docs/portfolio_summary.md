# Portfolio Summary

## Project: Pricing and Promotion Effectiveness Engine

An end-to-end pricing and promotion analytics platform built to demonstrate
production-style data engineering, causal/ML modelling and governance for
a commercial retail pricing function. Synthetic but realistic data (15
source datasets, 220 products, 18 Australian stores, 6,000 customers, 78
weeks of history), a Medallion architecture on DuckDB (standing in for
Microsoft Fabric), a dbt project, and a full AI layer covering price
elasticity, uplift modelling, causal impact and margin optimisation, all
wrapped in a governance and guardrail framework with a full decision audit
trail and an 8-page Power BI dashboard package.

## What makes this a strong portfolio piece, not a tutorial

- Two elasticity models are built on purpose - a naive one that
  demonstrably gets the sign wrong in half the categories, and a two-way
  fixed-effects causal model that fixes it - because the failure mode is
  as instructive as the fix.
- Every model is validated against a known ground truth held out of the
  training data (`data/reference/`), not just run once and reported.
- A genuine limitation (the naive cannibalisation estimate is unreliable
  under dense promotional calendars) is documented as a real finding in the
  risk register, not hidden.
- Governance is executable, not aspirational: a real approval workflow,
  override tracking with reason codes, and an experiment registry that
  computes actual statistical significance, all as runnable Python.

## Resume-ready bullet points

- Designed and built an end-to-end pricing and promotion effectiveness
  platform (Medallion architecture on DuckDB/Fabric patterns, dbt, Power
  BI) processing 360k+ synthetic transactions across 220 SKUs and 18
  stores, with full bronze/silver/gold data-quality controls and a
  reconciliation framework against two independent downstream feeds.
- Built a two-way fixed-effects causal panel model for price elasticity
  that reduced mean absolute estimation error from 0.90 to 0.065 versus a
  naive pooled regression, and corrected wrong-signed coefficients in 5 of
  10 product categories.
- Developed a T-learner uplift model on a randomised marketing experiment
  dataset to estimate customer-level treatment effects, validating
  segment-level predictions within ~1.5 percentage points of known
  simulated ground truth and identifying a top-decile segment with 71%
  higher predicted response than the campaign average.
- Built a rules-based recommendation engine combining elasticity, margin
  optimisation and promotion-ROI models into 178 prioritised, auditable
  pricing actions, backed by an automated guardrail-checking and
  approval-workflow system with full override tracking.
- Authored a complete governance package (data catalogue, access control
  matrix, privacy assessment, risk register, model card) and an 8-page
  Power BI dashboard specification with DAX measures and a reproducible
  screenshot-rendering pipeline, delivered as a fully documented,
  CI-tested, containerised repository.

## Skills demonstrated

Python (pandas, numpy, scikit-learn, statsmodels), SQL (DuckDB/Fabric
patterns, ASOF joins, window functions), dbt, causal inference (two-way
fixed effects, panel regression), uplift/CATE modelling, Monte Carlo
simulation, data governance and responsible-AI controls, Power BI semantic
modelling and DAX, GitHub Actions CI/CD, Docker, and technical writing
(architecture, business case, model card, executive presentation).
