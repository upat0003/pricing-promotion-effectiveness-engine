"""Promotion-level feature engineering: baseline demand, incremental units,
incremental margin and promotion ROI.

The core idea, and the one genuine analytical problem this whole project
exists to solve: a promotion's *actual* sales during the promotion window
mixes units that would have sold anyway (at full price) with units that are
genuinely incremental. Baseline is estimated from the four weeks immediately
before the promotion started, at the product level across all stores.
Anything above that baseline (scaled to the promotion's length) is treated
as incremental; the discount given on the baseline units is the "wasted"
promotional spend that drags ROI down even when the promotion looks busy.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("features.promotion_performance")

PRE_PERIOD_WEEKS = 4


def build_promotion_performance() -> pd.DataFrame:
    con = get_connection()
    try:
        promos = con.execute("select * from dim_promotion where is_live").fetchdf()
        weekly = con.execute("select * from fact_weekly_product_store").fetchdf()
        products = con.execute("select product_id, category_id, category_name, base_list_price, base_unit_cost from dim_product").fetchdf()
    finally:
        con.close()

    weekly["week_ending"] = pd.to_datetime(weekly["week_ending"])
    promos["start_date"] = pd.to_datetime(promos["start_date"])
    promos["end_date"] = pd.to_datetime(promos["end_date"])

    prod_weekly = weekly.groupby(["product_id", "week_ending"], as_index=False).agg(
        units_sold=("units_sold", "sum"), revenue=("revenue", "sum"), gross_margin_value=("gross_margin_value", "sum")
    ).sort_values(["product_id", "week_ending"])

    rows = []
    for _, promo in promos.iterrows():
        pid = promo["product_id"]
        prod_series = prod_weekly[prod_weekly["product_id"] == pid]
        pre_start = promo["start_date"] - pd.Timedelta(weeks=PRE_PERIOD_WEEKS)
        pre = prod_series[(prod_series["week_ending"] >= pre_start) & (prod_series["week_ending"] < promo["start_date"])]
        during = prod_series[(prod_series["week_ending"] >= promo["start_date"]) & (prod_series["week_ending"] <= promo["end_date"])]

        if len(pre) == 0 or len(during) == 0:
            continue

        n_weeks_during = max(1, len(during))
        baseline_weekly_units = pre["units_sold"].mean()
        baseline_units = baseline_weekly_units * n_weeks_during
        actual_units = during["units_sold"].sum()
        incremental_units = actual_units - baseline_units

        actual_revenue = during["revenue"].sum()
        actual_margin = during["gross_margin_value"].sum()
        avg_unit_price_during = actual_revenue / actual_units if actual_units else 0
        pre_avg_price = (pre["revenue"].sum() / pre["units_sold"].sum()) if pre["units_sold"].sum() else avg_unit_price_during

        prod_row = products[products["product_id"] == pid]
        unit_cost = float(prod_row["base_unit_cost"].iloc[0]) if len(prod_row) else 0
        category_name = prod_row["category_name"].iloc[0] if len(prod_row) else None

        baseline_revenue = baseline_units * pre_avg_price
        incremental_revenue = actual_revenue - baseline_revenue

        # promotion cost = margin given up on units that would have sold at
        # full/pre-promo price anyway (the non-incremental volume)
        non_incremental_units = min(baseline_units, actual_units)
        promotion_cost = non_incremental_units * max(0.0, pre_avg_price - avg_unit_price_during)
        incremental_margin = incremental_units * max(0.0, avg_unit_price_during - unit_cost)
        promotion_roi = (incremental_margin / promotion_cost) if promotion_cost > 0 else np.nan

        rows.append({
            "promotion_id": promo["promotion_id"],
            "product_id": pid,
            "category_id": promo["category_id"],
            "category_name": category_name,
            "promo_type": promo["promo_type"],
            "funding_source": promo["funding_source"],
            "discount_depth_pct": promo["discount_depth_pct"],
            "duration_days": promo["duration_days"],
            "start_date": promo["start_date"],
            "end_date": promo["end_date"],
            "baseline_units": round(baseline_units, 1),
            "actual_units": int(actual_units),
            "incremental_units": round(incremental_units, 1),
            "incremental_uplift_pct": round(incremental_units / baseline_units, 4) if baseline_units else np.nan,
            "actual_revenue": round(actual_revenue, 2),
            "incremental_revenue": round(incremental_revenue, 2),
            "actual_margin": round(actual_margin, 2),
            "promotion_cost": round(promotion_cost, 2),
            "incremental_margin": round(incremental_margin, 2),
            "promotion_roi": round(promotion_roi, 3) if pd.notna(promotion_roi) else np.nan,
            "is_effective": bool(promotion_roi >= 1.0) if pd.notna(promotion_roi) else False,
        })

    perf = pd.DataFrame(rows)
    # Promotion ROI is a ratio with a small, sometimes near-zero denominator
    # (promotion_cost), so a handful of promotions produce extreme raw
    # ratios. promotion_roi_capped is the version used for reporting and
    # portfolio-level KPIs; the raw promotion_roi is kept for audit.
    perf["promotion_roi_capped"] = perf["promotion_roi"].clip(lower=-3, upper=6)
    logger.info("Built promotion performance for %d live promotions (%d skipped: insufficient history)",
                len(perf), len(promos) - len(perf))
    return perf


if __name__ == "__main__":
    df = build_promotion_performance()
    print(df.describe(include="all"))
