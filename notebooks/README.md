# Notebooks

Exploratory analysis for this project happens against the same DuckDB
warehouse and CSV outputs the production modules use, then gets
productionised into `python/features/` and `python/models/` rather than
left in a notebook. There is no exploratory notebook checked in here by
design - every analysis in this repository is reproducible by running
`python -m python.pipeline`, which is the point.

If you want to explore interactively:

```python
import duckdb
con = duckdb.connect("data/processed/pricing_engine.duckdb")
con.sql("select * from fact_weekly_product_store limit 20").df()
```

or import any function directly, e.g.
`from python.models.causal_impact import fit_two_way_fixed_effects`.
