"""Recommendation engine: turns the elasticity, margin-optimisation and
promotion-performance model outputs into product-level pricing and
promotion actions a category manager can action directly, each carrying a
plain-language rationale and a guardrail-compliance flag.

This is deliberately a rules layer on top of the models, not a black box:
governance requires every automated recommendation to be traceable to the
inputs that produced it (see governance/model_card.md and
governance/access_control_matrix.md for who can override a recommendation
and how that override is logged).
"""
from __future__ import annotations

import pandas as pd

from python.features.promotion_performance import build_promotion_performance
from python.models.margin_optimizer import optimise_discounts
from python.utils.config import load_config
from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("models.recommendation_engine")


def build_recommendations() -> pd.DataFrame:
    guardrails = load_config()["guardrails"]
    perf = build_promotion_performance()
    discount_opt = optimise_discounts()

    con = get_connection()
    try:
        products = con.execute("select product_id, product_name, category_id, category_name from dim_product").fetchdf()
    finally:
        con.close()

    product_perf = perf.groupby("product_id").agg(
        n_promotions=("promotion_id", "count"),
        avg_discount_depth_pct=("discount_depth_pct", "mean"),
        avg_promotion_roi=("promotion_roi_capped", "mean"),
        pct_ineffective=("is_effective", lambda s: round(1 - s.mean(), 3)),
        total_incremental_margin=("incremental_margin", "sum"),
        total_promotion_cost=("promotion_cost", "sum"),
    ).reset_index()

    merged = product_perf.merge(products, on="product_id", how="left")
    merged = merged.merge(
        discount_opt[["category_id", "margin_maximising_discount_depth_pct", "revenue_maximising_discount_depth_pct", "estimated_elasticity"]],
        on="category_id", how="left"
    )

    def recommend(row) -> tuple[str, str, str]:
        depth_gap = row["avg_discount_depth_pct"] - row["revenue_maximising_discount_depth_pct"]
        guardrail_breach = row["avg_discount_depth_pct"] > guardrails["max_discount_depth_pct"]
        if guardrail_breach:
            return ("Reduce immediately", "high",
                    f"Average discount depth {row['avg_discount_depth_pct']:.0%} exceeds the {guardrails['max_discount_depth_pct']:.0%} guardrail ceiling.")
        if row["avg_promotion_roi"] < guardrails["min_promotion_roi"] and row["n_promotions"] >= 2:
            return ("Reduce discount depth", "high",
                    f"Average promotion ROI {row['avg_promotion_roi']:.2f} is below the {guardrails['min_promotion_roi']:.1f} floor across {row['n_promotions']} promotions; "
                    f"model-recommended depth is {row['revenue_maximising_discount_depth_pct']:.0%} vs {row['avg_discount_depth_pct']:.0%} actually run.")
        if depth_gap > 0.08:
            return ("Reduce discount depth", "medium",
                    f"Running {row['avg_discount_depth_pct']:.0%} average depth, {depth_gap:.0%} deeper than the model-recommended {row['revenue_maximising_discount_depth_pct']:.0%}.")
        if row["pct_ineffective"] > 0.5 and row["n_promotions"] >= 3:
            return ("Re-test with tighter targeting", "medium",
                    f"{row['pct_ineffective']:.0%} of this product's promotions were ineffective (ROI<1); consider targeted campaigns instead of blanket discounting.")
        if depth_gap < -0.05:
            return ("Test deeper discount", "low",
                    f"Current depth {row['avg_discount_depth_pct']:.0%} is shallower than the model-recommended {row['revenue_maximising_discount_depth_pct']:.0%}; a controlled test could capture more elastic demand.")
        return ("Maintain current approach", "low", "Promotion depth and ROI are within modelled expectations.")

    recs = merged.apply(lambda r: recommend(r), axis=1, result_type="expand")
    recs.columns = ["recommended_action", "priority", "rationale"]
    out = pd.concat([merged, recs], axis=1)
    out["guardrail_compliant"] = out["avg_discount_depth_pct"] <= guardrails["max_discount_depth_pct"]
    out = out.sort_values(["priority", "avg_promotion_roi"], key=lambda s: s if s.name != "priority" else s.map({"high": 0, "medium": 1, "low": 2}))

    logger.info("Built %d product-level recommendations (%d high priority)", len(out), (out["priority"] == "high").sum())
    return out


if __name__ == "__main__":
    df = build_recommendations()
    print(df[["product_id", "product_name", "category_name", "recommended_action", "priority", "avg_promotion_roi", "rationale"]].head(20).to_string(index=False))
