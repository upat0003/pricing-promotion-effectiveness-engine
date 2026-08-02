"""Margin-optimising discount recommendation.

Given a category's estimated price elasticity (from the two-way
fixed-effects causal model) and its cost structure, grid-search over
candidate discount depths to find the depth that maximises expected gross
margin, subject to the pricing guardrails in configs/config.yml (a margin
floor and a discount ceiling). This is the arithmetic behind the
"recommended discount depth" shown on the Recommendation Review dashboard
page: not the deepest discount that moves the most units, and not zero
discount that protects margin percentage but forgoes volume - the point on
the curve that maximises absolute gross margin dollars.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from python.models.causal_impact import fit_two_way_fixed_effects
from python.utils.config import load_config
from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("models.margin_optimizer")


def _category_economics() -> pd.DataFrame:
    con = get_connection()
    try:
        df = con.execute("""
            select category_id, category_name, avg(base_list_price) as avg_list_price,
                   avg(base_unit_cost) as avg_unit_cost, avg(target_margin_pct) as target_margin_pct
            from dim_product group by 1, 2
        """).fetchdf()
    finally:
        con.close()
    return df


def optimise_discounts() -> pd.DataFrame:
    cfg = load_config()["margin_optimisation"]
    guardrails = load_config()["guardrails"]
    elasticities = fit_two_way_fixed_effects()
    economics = _category_economics()

    depths = np.arange(0.0, min(cfg["max_discount_depth_pct"], guardrails["max_discount_depth_pct"]) + 1e-9, cfg["search_step_pct"])

    rows = []
    for _, cat in economics.iterrows():
        el_row = elasticities[elasticities["category_id"] == cat["category_id"]]
        if el_row.empty:
            continue
        elasticity = float(el_row["estimated_elasticity"].iloc[0])
        list_price, unit_cost = cat["avg_list_price"], cat["avg_unit_cost"]
        baseline_units = 1000.0  # index baseline; only relative economics matter

        best = None
        best_revenue = None
        curve = []
        for depth in depths:
            price = list_price * (1 - depth)
            units = baseline_units * (price / list_price) ** elasticity
            revenue = price * units
            margin_value = (price - unit_cost) * units
            margin_pct = (price - unit_cost) / price if price > 0 else -1
            feasible = margin_pct >= max(cfg["min_gross_margin_pct"], guardrails["min_margin_pct"])
            row = {"discount_depth_pct": round(float(depth), 2), "units_index": round(float(units), 1),
                   "revenue_index": round(float(revenue), 1),
                   "margin_value_index": round(float(margin_value), 1), "margin_pct": round(float(margin_pct), 4),
                   "feasible": bool(feasible)}
            curve.append(row)
            if feasible and (best is None or margin_value > best["margin_value_index"]):
                best = row
            if feasible and (best_revenue is None or revenue > best_revenue["revenue_index"]):
                best_revenue = row

        if best is None:
            best = min(curve, key=lambda r: r["discount_depth_pct"])  # fall back to shallowest depth
        if best_revenue is None:
            best_revenue = best

        rows.append({
            "category_id": cat["category_id"],
            "category_name": cat["category_name"],
            "estimated_elasticity": elasticity,
            "margin_maximising_discount_depth_pct": best["discount_depth_pct"],
            "revenue_maximising_discount_depth_pct": best_revenue["discount_depth_pct"],
            "expected_margin_index_at_recommendation": best["margin_value_index"],
            "expected_margin_pct_at_recommendation": best["margin_pct"],
            "current_target_margin_pct": round(float(cat["target_margin_pct"]), 4),
            "zero_discount_margin_index": curve[0]["margin_value_index"],
            "margin_uplift_vs_no_discount_pct": round(
                (best["margin_value_index"] - curve[0]["margin_value_index"]) / curve[0]["margin_value_index"], 4
            ) if curve[0]["margin_value_index"] else None,
        })

    result = pd.DataFrame(rows).sort_values("margin_uplift_vs_no_discount_pct", ascending=False)
    logger.info("Optimised discount depth for %d categories", len(result))
    return result


if __name__ == "__main__":
    print(optimise_discounts().to_string(index=False))
