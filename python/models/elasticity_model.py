"""Baseline price-elasticity model.

A simple, interpretable log-log regression of units sold on price, fit per
category, in the style a category manager's spreadsheet model would use:

    ln(units) = alpha + beta * ln(price) + epsilon

beta is the price elasticity of demand. This is deliberately the *baseline*
model - python/models/causal_impact.py fits a two-way fixed-effects panel
model that controls for seasonality and product-level baseline differences,
which is the model actually used for pricing decisions. Keeping both lets
the model card show the uplift from the simpler approach to the rigorous
one, which is the real methodological argument for the more expensive model.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from python.utils.config import get_path
from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("models.elasticity_model")


def _load_panel() -> pd.DataFrame:
    con = get_connection()
    try:
        df = con.execute("""
            select f.product_id, f.week_ending, sum(f.units_sold) as units_sold,
                   sum(f.revenue) as revenue, p.category_id, p.category_name
            from fact_weekly_product_store f
            join dim_product p on f.product_id = p.product_id
            group by 1, 2, 5, 6
        """).fetchdf()
    finally:
        con.close()
    df = df[df["units_sold"] > 0].copy()
    df["avg_price"] = df["revenue"] / df["units_sold"]
    df = df[df["avg_price"] > 0]
    return df


def fit_category_elasticities(min_obs: int = 40) -> pd.DataFrame:
    panel = _load_panel()
    truth = pd.read_csv(get_path("reference") / "ground_truth_elasticity.csv")
    truth_by_cat = truth.groupby("category_name")["true_price_elasticity"].mean()

    rows = []
    for category_id, grp in panel.groupby("category_id"):
        if len(grp) < min_obs:
            continue
        category_name = grp["category_name"].iloc[0]
        # winsorize to limit leverage from extreme weeks
        lo, hi = grp["avg_price"].quantile([0.01, 0.99])
        g = grp[(grp["avg_price"] >= lo) & (grp["avg_price"] <= hi)]
        X = sm.add_constant(np.log(g["avg_price"]))
        y = np.log(g["units_sold"])
        model = sm.OLS(y, X).fit()
        est_elasticity = model.params.iloc[1]
        true_elasticity = truth_by_cat.get(category_name, np.nan)
        rows.append({
            "category_id": category_id,
            "category_name": category_name,
            "n_observations": len(g),
            "estimated_elasticity": round(float(est_elasticity), 3),
            "std_error": round(float(model.bse.iloc[1]), 3),
            "r_squared": round(float(model.rsquared), 3),
            "p_value": float(model.pvalues.iloc[1]),
            "true_elasticity_reference": round(float(true_elasticity), 3) if pd.notna(true_elasticity) else None,
            "estimation_error": round(float(est_elasticity - true_elasticity), 3) if pd.notna(true_elasticity) else None,
        })

    result = pd.DataFrame(rows).sort_values("estimated_elasticity")
    logger.info("Fitted baseline elasticity for %d categories, mean R^2=%.3f, mean abs error vs truth=%.3f",
                len(result), result["r_squared"].mean(),
                result["estimation_error"].abs().mean() if result["estimation_error"].notna().any() else float("nan"))
    return result


if __name__ == "__main__":
    out = fit_category_elasticities()
    print(out.to_string(index=False))
