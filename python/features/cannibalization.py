"""Promotion cannibalisation analysis.

When a product is promoted, some of its uplift is not new demand at all -
it is share pulled from other products in the same category that the
shopper would otherwise have bought. This module measures that effect by
comparing each non-promoted category sibling's unit sales during a
promotion week against its own pre-promotion baseline, the same way
promotion_performance.py measures the promoted product's own uplift.
"""
from __future__ import annotations

import pandas as pd

from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("features.cannibalization")

PRE_PERIOD_WEEKS = 4


def _category_quiet_weeks(promos: pd.DataFrame, all_weeks: pd.DatetimeIndex) -> dict:
    """For each category, the set of weeks where *no* product in that
    category had a live promotion - the "clean" baseline window. Because
    promotions run densely (many products, many overlapping campaigns), a
    naive four-week-before-vs-during comparison is unreliable: the "before"
    window is frequently itself contaminated by a different sibling's
    promotion. Anchoring to genuinely quiet weeks gives a much less biased
    read on true cannibalisation.
    """
    quiet = {}
    for category_id, cat_promos in promos.groupby("category_id"):
        busy = set()
        for _, p in cat_promos.iterrows():
            busy.update(pd.date_range(p["start_date"], p["end_date"], freq="D"))
        quiet_weeks = [w for w in all_weeks if not any(d in busy for d in pd.date_range(w - pd.Timedelta(days=6), w, freq="D"))]
        quiet[category_id] = set(quiet_weeks)
    return quiet


def build_cannibalization_report() -> pd.DataFrame:
    con = get_connection()
    try:
        promos = con.execute("select * from dim_promotion where is_live").fetchdf()
        weekly = con.execute("select * from fact_weekly_product_store").fetchdf()
        products = con.execute("select product_id, category_id, category_name from dim_product").fetchdf()
    finally:
        con.close()

    weekly["week_ending"] = pd.to_datetime(weekly["week_ending"])
    promos["start_date"] = pd.to_datetime(promos["start_date"])
    promos["end_date"] = pd.to_datetime(promos["end_date"])

    prod_weekly = weekly.groupby(["product_id", "week_ending"], as_index=False).agg(units_sold=("units_sold", "sum"))
    all_weeks = pd.DatetimeIndex(sorted(prod_weekly["week_ending"].unique()))
    quiet_weeks_by_category = _category_quiet_weeks(promos, all_weeks)

    rows = []
    for _, promo in promos.iterrows():
        category_id = promo["category_id"]
        siblings = products[(products["category_id"] == category_id) & (products["product_id"] != promo["product_id"])]
        quiet_weeks = quiet_weeks_by_category.get(category_id, set())
        if siblings.empty or not quiet_weeks:
            continue

        for sib_pid in siblings["product_id"]:
            sib_series = prod_weekly[prod_weekly["product_id"] == sib_pid]
            quiet = sib_series[sib_series["week_ending"].isin(quiet_weeks)]
            during = sib_series[(sib_series["week_ending"] >= promo["start_date"]) & (sib_series["week_ending"] <= promo["end_date"])]
            if len(quiet) < 3 or len(during) == 0:
                continue
            baseline_weekly = quiet["units_sold"].mean()
            baseline = baseline_weekly * len(during)
            actual = during["units_sold"].sum()
            rows.append({
                "promotion_id": promo["promotion_id"],
                "promoted_product_id": promo["product_id"],
                "sibling_product_id": sib_pid,
                "category_id": category_id,
                "baseline_units": round(baseline, 1),
                "actual_units": int(actual),
                "cannibalised_units": round(baseline - actual, 1),
                "cannibalisation_rate": round((baseline - actual) / baseline, 4) if baseline else 0.0,
            })

    report = pd.DataFrame(rows)
    logger.info("Built cannibalisation report: %d promotion-sibling pairs, mean cannibalisation rate=%.4f",
                len(report), report["cannibalisation_rate"].mean() if len(report) else float("nan"))
    return report


if __name__ == "__main__":
    df = build_cannibalization_report()
    print(f"rows={len(df)} mean_cannibalisation_rate={df['cannibalisation_rate'].mean():.4f}")
