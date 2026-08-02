"""Fast unit tests for the AI/analytics layer's standalone numerical logic
(no database dependency, so these run in well under a second).
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm

from python.models.uplift_model import qini_score
from python.models.causal_impact import _two_way_fe_design


def test_qini_score_is_positive_for_a_model_that_only_targets_true_responders():
    rng = np.random.default_rng(0)
    n = 400
    treatment = rng.integers(0, 2, n)
    true_uplift = rng.normal(0, 1, n)
    # outcome only occurs for treated units with high true uplift - a perfect model should find this
    y = ((treatment == 1) & (true_uplift > 0.5)).astype(float)
    perfect_pred = true_uplift  # perfectly ranks by true uplift
    score = qini_score(y, perfect_pred, treatment)
    assert score > 0


def test_qini_score_is_near_zero_for_random_predictions():
    rng = np.random.default_rng(1)
    n = 2000
    treatment = rng.integers(0, 2, n)
    y = rng.random(n) < (0.2 + 0.05 * treatment)
    random_pred = rng.random(n)
    score = qini_score(y.astype(float), random_pred, treatment)
    assert abs(score) < 0.05


def test_two_way_fixed_effects_recovers_a_known_coefficient():
    """The LSDV exact estimator should recover a known price elasticity
    from a small synthetic panel with product and week fixed effects."""
    rng = np.random.default_rng(7)
    n_products, n_weeks, true_beta = 8, 20, -1.4
    rows = []
    for pid in range(n_products):
        product_fe = rng.normal(3, 1)
        for wk in range(n_weeks):
            week_fe = np.sin(wk / 5)
            ln_price = rng.normal(2, 0.3)
            sibling_flag = float(rng.integers(0, 2))
            ln_units = 5 + product_fe + week_fe + true_beta * ln_price - 0.3 * sibling_flag + rng.normal(0, 0.02)
            rows.append({"product_id": f"P{pid}", "week_ending": wk, "ln_price": ln_price,
                         "sibling_promo_active": sibling_flag, "ln_units": ln_units})
    df = pd.DataFrame(rows)
    X, y = _two_way_fe_design(df, ["ln_price", "sibling_promo_active"])
    model = sm.OLS(y, X).fit()
    assert abs(model.params["ln_price"] - true_beta) < 0.1
    assert model.params["sibling_promo_active"] < 0
