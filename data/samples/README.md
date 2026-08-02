# Data Samples

The first ~300 rows of each dataset `python -m python.ingestion.generate_synthetic_data`
produces, committed for quick browsing without running anything. The full
synthetic estate (366k transactions, 165k weekly product/store rows, etc.)
is regenerated locally by that script and intentionally excluded from
version control to keep the repository lightweight - see `.gitignore`.

To regenerate the full `data/raw/` estate and rebuild everything downstream:

```bash
python -m python.pipeline
```

This writes the full raw CSVs, builds the DuckDB warehouse
(`data/processed/pricing_engine.duckdb`), trains all models, runs
governance and monitoring checks, and exports the dashboard-ready extracts
to `powerbi/data/`.
