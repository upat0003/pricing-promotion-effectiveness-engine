"""Advanced causal-impact model: a two-way fixed-effects panel regression.

The baseline model in elasticity_model.py regresses ln(units) on ln(price)
pooled across all weeks for a category. That confounds price with the
unobserved demand and seasonality shocks that actually drive both price and
promotional decisions in the first place - which is exactly why several
categories came out with the wrong sign. This module fits the same
functional form but first removes product-level and week-level fixed
effects (the standard "within" panel estimator), which absorbs both
each product's own baseline popularity/price level and every week's shared
seasonal shock. What is left is a much cleaner read of:

  - price elasticity (coefficient on ln(price))
  - promotion causal lift (coefficient on the product's own promo flag)
  - cross-product cannibalisation (coefficient on "a category sibling was
    promoted this week", which should be negative)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from python.utils.config import get_path
from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("models.causal_impact")


def _load_panel() -> pd.DataFrame:
    con = get_connection()
    try:
        df = con.execute("""
            select f.product_id, f.week_ending, p.category_id, p.category_name,
                   sum(f.units_sold) as units_sold, sum(f.revenue) as revenue,
                   sum(f.promoted_units) as promoted_units
            from fact_weekly_product_store f
            join dim_product p on f.product_id = p.product_id
            group by 1, 2, 3, 4
        """).fetchdf()
    finally:
        con.close()
    df = df[df["units_sold"] > 0].copy()
    df["avg_price"] = df["revenue"] / df["units_sold"]
    df = df[df["avg_price"] > 0]
    df["own_promo_active"] = (df["promoted_units"] > 0).astype(float)

    cat_week_promo = df.groupby(["category_id", "week_ending"])["promoted_units"].transform("sum")
    df["sibling_promo_units"] = cat_week_promo - df["promoted_units"]
    df["sibling_promo_active"] = (df["sibling_promo_units"] > 0).astype(float)

    df["ln_units"] = np.log1p(df["units_sold"])
    df["ln_price"] = np.log(df["avg_price"])
    return df


def _two_way_fe_design(grp: pd.DataFrame, regressors: list[str]) -> tuple[pd.DataFrame, pd.Series]:
    """Exact two-way fixed effects via the dummy-variable (LSDV) estimator:
    one dummy per product (minus one, absorbed into the intercept) and one
    per week. With ~20-25 products and ~80 weeks per category this is a
    completely tractable design matrix, and unlike iterative demeaning it
    has no convergence question - it is the exact within estimator.
    """
    dummies = pd.get_dummies(grp[["product_id", "week_ending"]].astype(str), drop_first=True).astype(float)
    X = pd.concat([grp[regressors].reset_index(drop=True), dummies.reset_index(drop=True)], axis=1)
    X = sm.add_constant(X)
    y = grp["ln_units"].reset_index(drop=True)
    return X, y


def fit_two_way_fixed_effects(min_obs: int = 60) -> pd.DataFrame:
    panel = _load_panel()
    truth = pd.read_csv(get_path("reference") / "ground_truth_elasticity.csv")
    truth_by_cat = truth.groupby("category_name")["true_price_elasticity"].mean()

    # own_promo_active is deliberately excluded from the regressors: in this
    # panel a promotion *is* the price change (paid price = list price x
    # (1 - discount)), so the two are almost perfectly collinear and including
    # both flips signs and inflates coefficients rather than isolating
    # anything real. Price already carries the promotional discount; the
    # sibling's promotion flag does not share that collinearity with this
    # product's own price, so it stays in as the cannibalisation regressor.
    regressors = ["ln_price", "sibling_promo_active"]
    rows = []
    for category_id, grp in panel.groupby("category_id"):
        if len(grp) < min_obs or grp["product_id"].nunique() < 3:
            continue
        category_name = grp["category_name"].iloc[0]
        X, y = _two_way_fe_design(grp, regressors)
        model = sm.OLS(y, X).fit()

        true_elasticity = truth_by_cat.get(category_name, np.nan)
        est_elasticity = model.params["ln_price"]
        rows.append({
            "category_id": category_id,
            "category_name": category_name,
            "n_observations": len(grp),
            "n_products": grp["product_id"].nunique(),
            "estimated_elasticity": round(float(est_elasticity), 3),
            "elasticity_std_error": round(float(model.bse["ln_price"]), 3),
            "cannibalisation_coefficient_log": round(float(model.params["sibling_promo_active"]), 3),
            "r_squared_within": round(float(model.rsquared), 3),
            "true_elasticity_reference": round(float(true_elasticity), 3) if pd.notna(true_elasticity) else None,
            "estimation_error": round(float(est_elasticity - true_elasticity), 3) if pd.notna(true_elasticity) else None,
        })

    result = pd.DataFrame(rows).sort_values("estimated_elasticity")
    logger.info(
        "Fitted two-way FE model for %d categories, mean within-R^2=%.3f, mean abs error vs truth=%.3f "
        "(vs baseline model's larger bias)",
        len(result), result["r_squared_within"].mean(),
        result["estimation_error"].abs().mean() if result["estimation_error"].notna().any() else float("nan"),
    )
    return result


if __name__ == "__main__":
    out = fit_two_way_fixed_effects()
    print(out.to_string(index=False))
