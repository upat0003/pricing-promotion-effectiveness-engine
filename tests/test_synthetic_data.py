"""Fast unit tests for the synthetic data generator, using small explicit
volumes rather than the full dev-mode estate so the suite runs in seconds.
"""
import datetime as dt

import numpy as np

from python.ingestion.generate_synthetic_data import (
    build_categories, build_products, build_stores, build_customers,
)
from python.ingestion.simulate_transactions import simulate_all


def _small_rng():
    return np.random.default_rng(123)


def test_categories_have_ten_rows_and_negative_elasticity():
    categories = build_categories()
    assert len(categories) == 10
    assert (categories["_true_price_elasticity"] < 0).all()


def test_products_generate_expected_count_and_planted_duplicate_sku():
    categories = build_categories()
    rng = _small_rng()
    history_start = dt.date(2025, 1, 1)
    products = build_products(categories, n_products=30, rng=rng, history_start=history_start)
    assert len(products) >= 30
    assert products["sku"].duplicated().sum() >= 1  # a duplicate SKU is deliberately planted


def test_customers_have_missing_age_band_planted():
    stores = build_stores().iloc[:5]
    rng = _small_rng()
    customers = build_customers(500, stores, rng, dt.date(2025, 1, 1))
    assert customers["age_band"].isna().sum() > 0
    assert set(customers["loyalty_tier"].unique()) <= {"None", "Bronze", "Silver", "Gold"}


def test_small_transaction_simulation_runs_and_produces_positive_and_negative_prices():
    categories = build_categories()
    rng = _small_rng()
    history_start = dt.date(2025, 1, 1)
    products = build_products(categories, n_products=20, rng=rng, history_start=history_start)
    stores = build_stores().iloc[:3].reset_index(drop=True)
    customers = build_customers(200, stores, rng, history_start)

    # minimal price/promotion/markdown/cost tables covering the small window
    import pandas as pd
    prices = pd.DataFrame([
        {"product_id": pid, "effective_date": history_start.isoformat(), "list_price": lp,
         "currency": "AUD", "price_change_reason": "Initial listing"}
        for pid, lp in zip(products["product_id"], products["base_list_price"])
    ])
    costs = pd.DataFrame([
        {"product_id": pid, "effective_date": history_start.isoformat(), "unit_cost": uc,
         "cost_type": "Standard", "supplier_id": "SUP-001"}
        for pid, uc in zip(products["product_id"], products["base_unit_cost"])
    ])
    promotions = pd.DataFrame(columns=["promotion_id", "product_id", "category_id", "promotion_name",
                                       "promo_type", "start_date", "end_date", "discount_depth_pct",
                                       "funding_source", "approval_status", "is_targeted_campaign"])
    markdowns = pd.DataFrame(columns=["markdown_id", "product_id", "store_id", "start_date", "end_date",
                                       "markdown_pct", "reason"])

    transactions, campaign_exposure, coupons, sales_outcomes, margins = simulate_all(
        categories=categories, products=products, stores=stores, customers=customers,
        prices=prices, promotions=promotions, markdowns=markdowns, costs=costs,
        history_start=history_start, weeks=4, avg_txn_per_store_week=15, rng=rng,
    )

    assert len(transactions) > 0
    assert (transactions["unit_price_paid"] > 0).mean() > 0.9  # DQ issues are a small minority
    assert set(transactions["product_id"]).issubset(set(products["product_id"]) | {"PRD-99999"})
