"""Guardrail monitoring: checks realised promotions, prices and margins
against the thresholds in configs/config.yml + configs/monitoring.yml and
produces a breach ledger that feeds the Governance and Guardrails dashboard
page and governance/risk_register.md.
"""
from __future__ import annotations

import pandas as pd

from python.utils.config import load_config
from python.utils.db import get_connection
from python.utils.logging_setup import get_logger

logger = get_logger("monitoring.guardrail_monitor")


def check_guardrails() -> pd.DataFrame:
    guardrails = load_config()["guardrails"]
    con = get_connection()
    try:
        promos = con.execute("select * from dim_promotion where is_live").fetchdf()
        margins = con.execute("""
            select p.category_id, p.category_name, f.week_ending,
                   sum(f.gross_margin_value) / nullif(sum(f.revenue), 0) as margin_pct
            from fact_weekly_product_store f join dim_product p on f.product_id = p.product_id
            group by 1, 2, 3
        """).fetchdf()
        price_dispersion = con.execute("""
            select pr.product_id,
                   (max(pr.list_price * s.price_zone_multiplier) - min(pr.list_price * s.price_zone_multiplier))
                   / nullif(avg(pr.list_price * s.price_zone_multiplier), 0) as price_dispersion_pct
            from silver_prices pr cross join silver_stores s
            group by 1
        """).fetchdf()
    finally:
        con.close()

    breaches = []

    depth_breach = promos[promos["discount_depth_pct"] > guardrails["max_discount_depth_pct"]]
    for _, r in depth_breach.iterrows():
        breaches.append({"control": "discount_ceiling", "severity": "high", "entity": r["promotion_id"],
                          "detail": f"Discount depth {r['discount_depth_pct']:.0%} exceeds ceiling {guardrails['max_discount_depth_pct']:.0%}"})

    margin_breach = margins[margins["margin_pct"] < guardrails["min_margin_pct"]]
    for _, r in margin_breach.iterrows():
        breaches.append({"control": "margin_floor", "severity": "high", "entity": f"{r['category_name']} / {r['week_ending']}",
                          "detail": f"Weekly gross margin {r['margin_pct']:.1%} below floor {guardrails['min_margin_pct']:.0%}"})

    fairness_breach = price_dispersion[price_dispersion["price_dispersion_pct"] > guardrails["fairness_max_price_dispersion_pct"]]
    for _, r in fairness_breach.iterrows():
        breaches.append({"control": "fairness_price_dispersion", "severity": "medium", "entity": r["product_id"],
                          "detail": f"Price dispersion across store zones {r['price_dispersion_pct']:.1%} exceeds {guardrails['fairness_max_price_dispersion_pct']:.0%} threshold"})

    result = pd.DataFrame(breaches)
    logger.info("Guardrail monitoring: %d breaches (%d high severity)", len(result),
                (result["severity"] == "high").sum() if len(result) else 0)
    return result


if __name__ == "__main__":
    df = check_guardrails()
    print(df["control"].value_counts() if len(df) else "No breaches found")
