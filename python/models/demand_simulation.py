"""Monte Carlo demand simulation for pricing scenario planning.

Wraps the fitted category elasticities in a stochastic simulator so a
category manager can ask "what would happen to units, revenue and margin if
we ran this discount depth next quarter" and get a distribution, not just a
point estimate - the uncertainty band is what actually informs whether a
scenario is worth the guardrail risk.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from python.models.causal_impact import fit_two_way_fixed_effects
from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("models.demand_simulation")


def _category_baselines() -> pd.DataFrame:
    con = get_connection()
    try:
        df = con.execute("""
            select p.category_id, p.category_name, avg(p.base_list_price) as avg_list_price,
                   avg(p.base_unit_cost) as avg_unit_cost,
                   sum(f.units_sold) / count(distinct f.week_ending) as avg_weekly_units
            from fact_weekly_product_store f join dim_product p on f.product_id = p.product_id
            group by 1, 2
        """).fetchdf()
    finally:
        con.close()
    return df


def simulate_scenarios(discount_scenarios: list[float] | None = None, n_simulations: int = 2000,
                        elasticity_uncertainty_sd: float = 0.15, seed: int = 42) -> pd.DataFrame:
    discount_scenarios = discount_scenarios or [0.0, 0.10, 0.20, 0.30]
    rng = np.random.default_rng(seed)
    elasticities = fit_two_way_fixed_effects()
    baselines = _category_baselines()

    rows = []
    for _, cat in baselines.iterrows():
        el_row = elasticities[elasticities["category_id"] == cat["category_id"]]
        if el_row.empty:
            continue
        elasticity_mean = float(el_row["estimated_elasticity"].iloc[0])
        elasticity_se = float(el_row["elasticity_std_error"].iloc[0])

        for depth in discount_scenarios:
            elasticity_draws = rng.normal(elasticity_mean, max(elasticity_se, elasticity_uncertainty_sd), n_simulations)
            price = cat["avg_list_price"] * (1 - depth)
            price_ratio = price / cat["avg_list_price"]
            units = cat["avg_weekly_units"] * price_ratio ** elasticity_draws
            margin = units * (price - cat["avg_unit_cost"])

            rows.append({
                "category_id": cat["category_id"],
                "category_name": cat["category_name"],
                "discount_depth_pct": depth,
                "p10_units": round(float(np.percentile(units, 10)), 1),
                "p50_units": round(float(np.percentile(units, 50)), 1),
                "p90_units": round(float(np.percentile(units, 90)), 1),
                "p10_margin": round(float(np.percentile(margin, 10)), 1),
                "p50_margin": round(float(np.percentile(margin, 50)), 1),
                "p90_margin": round(float(np.percentile(margin, 90)), 1),
                "prob_margin_below_baseline": round(float(np.mean(margin < cat["avg_weekly_units"] * (cat["avg_list_price"] - cat["avg_unit_cost"]))), 3),
            })

    result = pd.DataFrame(rows)
    logger.info("Simulated %d category/discount scenarios with %d draws each", len(result), n_simulations)
    return result


if __name__ == "__main__":
    print(simulate_scenarios().to_string(index=False))
