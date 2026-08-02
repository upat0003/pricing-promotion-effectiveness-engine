"""Feature and model drift monitoring using Population Stability Index (PSI).

Compares a recent "current" window against an earlier "reference" window for
the features the pricing models depend on. A PSI above the warning
threshold means the population the models are scoring has shifted enough
that performance should be re-validated before recommendations are trusted;
above the critical threshold, the recommendation engine's outputs should be
held for manual review until the model is refreshed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from python.utils.config import load_monitoring_config
from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("monitoring.drift_monitor")


def _psi(reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
    reference, current = reference.dropna(), current.dropna()
    if len(reference) < 20 or len(current) < 20:
        return float("nan")
    quantiles = np.linspace(0, 1, bins + 1)
    edges = np.unique(reference.quantile(quantiles).values)
    if len(edges) < 3:
        return float("nan")
    ref_counts, _ = np.histogram(reference, bins=edges)
    cur_counts, _ = np.histogram(current, bins=edges)
    ref_pct = np.where(ref_counts == 0, 1e-4, ref_counts / ref_counts.sum())
    cur_pct = np.where(cur_counts == 0, 1e-4, cur_counts / cur_counts.sum())
    return float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))


def _load_feature_panel() -> pd.DataFrame:
    con = get_connection()
    try:
        df = con.execute("""
            select f.week_ending, f.product_id, f.store_id,
                   f.revenue / nullif(f.units_sold, 0) as avg_selling_price,
                   f.promoted_units::double / nullif(f.units_sold, 0) as discount_incidence,
                   f.units_sold::double / nullif(f.transaction_count, 0) as units_per_transaction
            from fact_weekly_product_store f
        """).fetchdf()
    finally:
        con.close()
    return df


def run_drift_report() -> pd.DataFrame:
    mon_cfg = load_monitoring_config()["drift"]
    panel = _load_feature_panel()
    panel["week_ending"] = pd.to_datetime(panel["week_ending"])
    weeks = sorted(panel["week_ending"].unique())
    if len(weeks) < 12:
        logger.warning("Not enough weeks of history for a stable drift comparison")
        return pd.DataFrame()

    split = weeks[len(weeks) // 2]
    reference = panel[panel["week_ending"] < split]
    current = panel[panel["week_ending"] >= split]

    features = ["avg_selling_price", "discount_incidence", "units_per_transaction"]
    rows = []
    for feat in features:
        psi = _psi(reference[feat], current[feat])
        severity = "critical" if psi >= mon_cfg["psi_critical"] else "warning" if psi >= mon_cfg["psi_warning"] else "stable"
        rows.append({"feature": feat, "psi": round(psi, 4), "severity": severity,
                      "reference_window_weeks": reference["week_ending"].nunique(),
                      "current_window_weeks": current["week_ending"].nunique()})

    result = pd.DataFrame(rows)
    logger.info("Drift report: %s", result.to_dict("records"))
    return result


if __name__ == "__main__":
    print(run_drift_report().to_string(index=False))
