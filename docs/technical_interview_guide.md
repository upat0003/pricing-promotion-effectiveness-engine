# Technical Interview Guide

Talking points for explaining this project in a technical interview,
organised the way a senior data/analytics engineer would actually walk
through their own build.

## "Walk me through the architecture"

Medallion architecture on DuckDB standing in for Fabric: bronze views over
raw CSV (`sql/bronze/`), silver conformance with an explicit
`silver_data_quality_exceptions` ledger rather than silently dropped rows
(`sql/silver/`), gold dimensional star schema with ASOF-joined cost history
for point-in-time-correct margin (`sql/gold/`). A parallel dbt project
(`dbt/`) mirrors the same staging/intermediate/marts structure so the
project demonstrates both a hand-rolled SQL pipeline and a dbt-managed one
against the same warehouse. `python/pipeline.py` orchestrates the whole
thing end to end and is what CI runs.

## "What was the hardest modelling problem?"

Getting a defensible price elasticity estimate. A naive pooled log-log
regression (`python/models/elasticity_model.py`) gets the sign wrong in 5
of 10 categories - because price is endogenous here: it moves with
promotions, and promotions are timed around demand shocks, so a simple
regression picks up the confound instead of the causal price effect. The
fix (`python/models/causal_impact.py`) is a two-way fixed-effects panel
model - product fixed effects absorb each SKU's own baseline level, week
fixed effects absorb the shared seasonal shock, and what's left is a much
cleaner read on the price coefficient. I implemented it as an exact
dummy-variable (LSDV) regression rather than iterative demeaning, after
finding the iterative "within" transform hadn't fully converged on this
panel and was producing a spurious, wrong-signed coefficient with a
deceptively high R² - a good example of why you validate an estimator
against a synthetic case with a known-true coefficient before trusting it
on real data, which is exactly what `data/reference/ground_truth_elasticity.csv`
is there for.

## "How do you know your uplift model is actually finding something real?"

The `campaign_exposure.csv` table is a genuine randomised treatment/control
design (see `python/ingestion/simulate_transactions.py`'s `_simulate_campaigns`),
with a heterogeneous true effect by loyalty tier baked into the simulation
and held out in `data/reference/ground_truth_uplift.csv`. The T-learner's
segment-level uplift estimates (Bronze +6.1pp, Silver +10.9pp, Gold
+17.3pp) land within about 1-1.5 points of the true simulated effects
(+5pp, +10pp, +16pp) - that's the validation, not just "the model ran
without errors."

## "Why two elasticity models instead of just the good one?"

Because the failure mode of the naive model is itself the interesting
finding, and a portfolio project that only shows the working model doesn't
demonstrate the judgement to know when a simpler model is actively
dangerous. `governance/model_card.md` documents both, explicitly, as a
governance decision: the baseline model is retained for comparison and
teaching purposes and is explicitly barred from driving a pricing decision.

## "How would this actually run in production?"

Swap DuckDB for a Fabric Warehouse SQL endpoint connection in
`python/utils/db.py` - the SQL in `sql/` doesn't change since it's already
written in portable, ANSI-leaning syntax. Swap the synthetic data generator
for real source-system extracts landing on the same raw schema. Flip
`dev_mode: false` in `configs/config.yml` to size for the full 140-store,
3,200-SKU estate. Schedule `python -m python.pipeline` as a Fabric
pipeline trigger. None of the model or governance code needs to change.

## "What would you build next?"

Richer features for the uplift model (its Qini of 0.0056 is real but
modest with only demographic features); a proper synthetic-control design
for cannibalisation instead of the naive before/after comparison, which the
project documents as unreliable under dense promotional calendars
(`governance/risk_register.md` R-04); and a materiality floor on the
margin reconciliation check before it becomes a hard release gate rather
than an informational flag (R-06).
