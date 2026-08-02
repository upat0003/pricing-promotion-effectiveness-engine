"""End-to-end pipeline orchestrator for the pricing and promotion
effectiveness engine.

Runs the full path from synthetic source data through the Medallion
warehouse, the AI/analytics layer, monitoring and governance, and finishes
by exporting the flattened tables Power BI (via powerbi/data/*.csv) and a
run summary (artifacts/run_summary.json) consume. Every step logs its own
headline numbers, so this file is also the fastest way to sanity-check a
change to any upstream module.

    python -m python.pipeline
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from python.utils.config import REPO_ROOT, get_path, load_config
from python.utils.logging_setup import get_logger

logger = get_logger("pipeline")


def run(skip_data_generation: bool = True) -> dict:
    started = datetime.now(timezone.utc)
    cfg = load_config()
    summary: dict = {"started_at": started.isoformat(), "dev_mode": cfg["dev_mode"]}

    raw_dir = get_path("raw")
    if not skip_data_generation or not (raw_dir / "transactions.csv").exists():
        from python.ingestion.generate_synthetic_data import main as generate_data
        summary["data_generation"] = generate_data()
    else:
        logger.info("Skipping data generation - raw files already present")

    from python.transformation.build_warehouse import build as build_warehouse
    summary["warehouse"] = build_warehouse()

    from python.features.promotion_performance import build_promotion_performance
    from python.features.cannibalization import build_cannibalization_report
    promo_perf = build_promotion_performance()
    cannibal = build_cannibalization_report()
    summary["promotion_performance"] = {
        "n_promotions_evaluated": len(promo_perf),
        "pct_ineffective": round(float((~promo_perf["is_effective"]).mean()), 4) if len(promo_perf) else None,
        "mean_promotion_roi_capped": round(float(promo_perf["promotion_roi_capped"].mean()), 3) if len(promo_perf) else None,
        "total_incremental_margin": round(float(promo_perf["incremental_margin"].sum()), 2) if len(promo_perf) else None,
        "total_promotion_cost": round(float(promo_perf["promotion_cost"].sum()), 2) if len(promo_perf) else None,
    }
    summary["cannibalization"] = {
        "n_pairs_evaluated": len(cannibal),
        "mean_cannibalisation_rate": round(float(cannibal["cannibalisation_rate"].mean()), 4) if len(cannibal) else None,
    }

    from python.models.elasticity_model import fit_category_elasticities
    from python.models.causal_impact import fit_two_way_fixed_effects
    baseline_elasticity = fit_category_elasticities()
    causal_elasticity = fit_two_way_fixed_effects()
    summary["elasticity_baseline_model"] = {
        "mean_r_squared": round(float(baseline_elasticity["r_squared"].mean()), 4),
        "mean_abs_error_vs_truth": round(float(baseline_elasticity["estimation_error"].abs().mean()), 4),
        "categories_wrong_sign": int((baseline_elasticity["estimated_elasticity"] > 0).sum()),
    }
    summary["elasticity_causal_model"] = {
        "mean_within_r_squared": round(float(causal_elasticity["r_squared_within"].mean()), 4),
        "mean_abs_error_vs_truth": round(float(causal_elasticity["estimation_error"].abs().mean()), 4),
        "categories_wrong_sign": int((causal_elasticity["estimated_elasticity"] > 0).sum()),
    }

    from python.models.uplift_model import fit_uplift_model
    uplift_result = fit_uplift_model()
    summary["uplift_model"] = uplift_result["metrics"]

    from python.models.margin_optimizer import optimise_discounts
    discount_opt = optimise_discounts()
    summary["margin_optimisation"] = {
        "categories": len(discount_opt),
        "mean_margin_maximising_discount_pct": round(float(discount_opt["margin_maximising_discount_depth_pct"].mean()), 3),
    }

    from python.models.recommendation_engine import build_recommendations
    recs = build_recommendations()
    summary["recommendations"] = {
        "n_products": len(recs),
        "high_priority": int((recs["priority"] == "high").sum()),
        "medium_priority": int((recs["priority"] == "medium").sum()),
        "low_priority": int((recs["priority"] == "low").sum()),
    }

    from python.monitoring.guardrail_monitor import check_guardrails
    from python.monitoring.drift_monitor import run_drift_report
    guardrail_breaches = check_guardrails()
    drift = run_drift_report()
    summary["guardrail_monitoring"] = {
        "total_breaches": len(guardrail_breaches),
        "high_severity": int((guardrail_breaches["severity"] == "high").sum()) if len(guardrail_breaches) else 0,
    }
    def _clean_nan(records):
        import math
        return [{k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in rec.items()} for rec in records]

    summary["drift_monitoring"] = _clean_nan(drift.to_dict("records")) if len(drift) else []

    from python.governance.approval_workflow import run_approval_workflow
    from python.governance.experiment_registry import build_experiment_registry
    from python.governance.model_registry import register_model_run
    decisions = run_approval_workflow()
    experiments = build_experiment_registry()
    summary["governance"] = {
        "decisions_logged": len(decisions),
        "auto_approved": int((decisions["decision"] == "Auto-approved").sum()),
        "overridden": int(decisions["overridden"].sum()),
        "experiments_registered": len(experiments),
        "experiments_significant": int(experiments["significant_at_95pct"].sum()) if len(experiments) else 0,
    }

    register_model_run("elasticity_causal_model", "1.0.0", summary["elasticity_causal_model"],
                        notes="Two-way fixed-effects panel model, product+week FE")
    register_model_run("uplift_model", "1.0.0", summary["uplift_model"],
                        notes="T-learner random forest on campaign_exposure experiment table")
    register_model_run("recommendation_engine", "1.0.0", summary["recommendations"],
                        notes="Rules layer over elasticity + margin optimisation + promotion performance")

    _export_powerbi_datasets(promo_perf, cannibal, baseline_elasticity, causal_elasticity,
                              uplift_result["scored_customers"], discount_opt, recs, guardrail_breaches,
                              decisions, experiments, drift)

    summary["finished_at"] = datetime.now(timezone.utc).isoformat()
    duration = (datetime.now(timezone.utc) - started).total_seconds()
    summary["duration_seconds"] = round(duration, 1)

    artifacts_dir = get_path("artifacts")
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    with open(artifacts_dir / "run_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, default=str)
    logger.info("Pipeline complete in %.1fs. Summary written to artifacts/run_summary.json", duration)
    return summary


def _export_powerbi_datasets(promo_perf, cannibal, baseline_elasticity, causal_elasticity, uplift_scored,
                              discount_opt, recs, guardrail_breaches, decisions, experiments, drift) -> None:
    out_dir = REPO_ROOT / "powerbi" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)

    con_path = get_path("warehouse_db")
    import duckdb
    con = duckdb.connect(str(con_path), read_only=True)
    try:
        weekly_exec = con.execute("""
            select p.category_name, f.week_ending, sum(f.revenue) as revenue, sum(f.gross_margin_value) as gross_margin_value,
                   sum(f.units_sold) as units_sold, sum(f.promoted_units) as promoted_units
            from fact_weekly_product_store f join dim_product p on f.product_id = p.product_id
            group by 1, 2 order by 2
        """).fetchdf()
        reconciliation = con.execute("select * from fact_reconciliation").fetchdf()
        dq_exceptions = con.execute("select * from silver_data_quality_exceptions").fetchdf()
    finally:
        con.close()

    weekly_exec.to_csv(out_dir / "fact_weekly_executive.csv", index=False)
    promo_perf.to_csv(out_dir / "promotion_performance.csv", index=False)
    cannibal.to_csv(out_dir / "cannibalisation_report.csv", index=False)
    baseline_elasticity.to_csv(out_dir / "elasticity_baseline.csv", index=False)
    causal_elasticity.to_csv(out_dir / "elasticity_causal.csv", index=False)
    uplift_scored.to_csv(out_dir / "uplift_scored_customers.csv", index=False)
    discount_opt.to_csv(out_dir / "margin_optimisation.csv", index=False)
    recs.to_csv(out_dir / "recommendations.csv", index=False)
    guardrail_breaches.to_csv(out_dir / "guardrail_breaches.csv", index=False)
    decisions.to_csv(out_dir / "decision_audit_log.csv", index=False)
    experiments.to_csv(out_dir / "experiment_registry.csv", index=False)
    reconciliation.sample(min(5000, len(reconciliation)), random_state=1).to_csv(out_dir / "reconciliation_sample.csv", index=False)
    dq_exceptions.to_csv(out_dir / "data_quality_exceptions.csv", index=False)
    if len(drift):
        drift.to_csv(out_dir / "drift_report.csv", index=False)
    logger.info("Exported %d Power BI data files to %s", len(list(out_dir.glob('*.csv'))), out_dir)


if __name__ == "__main__":
    run()
