"""Demand simulation engine backing the synthetic transaction feed.

The simulator ties together price, promotion, markdown and cost histories
into one economically consistent weekly demand process per product/store,
then samples individual basket lines from it. Two effects are deliberately
kept distinguishable so downstream modelling has something real to recover:

1. **Price elasticity** - realised units respond to the ratio of paid price
   to list price via ``(price_ratio) ** true_elasticity``, using a
   category-level elasticity that is perturbed per product and stored in
   ``data/reference/ground_truth_elasticity.csv``.
2. **Promotional halo and cannibalisation** - promotions add demand beyond
   what price alone explains (advertised placement, end-caps, bundling) and
   pull some demand from other products in the same category. This is what
   makes "genuine incremental lift" a real, non-trivial estimation problem
   rather than something you could read off the discount depth alone.

Customer-level marketing campaigns are simulated as a separate randomised
treatment/control experiment table (``campaign_exposure.csv``) with its own
ground-truth heterogeneous treatment effect, which is the standard shape of
data an uplift model is trained on.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from python.utils.logging_setup import get_logger

logger = get_logger("ingestion.simulate_transactions")

PROMO_TYPE_HALO = {
    "Price Cut": 0.02,
    "Multibuy": 0.10,
    "BOGO": 0.22,
    "Bundle": 0.16,
    "Loyalty Exclusive": 0.08,
}
FUNDING_HALO = {"Vendor Funded": 0.05, "Co-Funded": 0.02, "Self Funded": 0.0}


def _week_bounds(history_start: dt.date, weeks: int) -> list[tuple[dt.date, dt.date]]:
    return [
        (history_start + dt.timedelta(weeks=w), history_start + dt.timedelta(weeks=w, days=6))
        for w in range(weeks)
    ]


def _price_timeline(prices: pd.DataFrame) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Pre-sort each product's price history into numpy arrays once, so
    per-week lookups are a cheap ``searchsorted`` instead of a fresh
    ``pd.to_datetime`` pass over the whole history every call."""
    out = {}
    for pid, grp in prices.groupby("product_id"):
        grp = grp.sort_values("effective_date")
        dates = pd.to_datetime(grp["effective_date"]).values.astype("datetime64[D]")
        out[pid] = (dates, grp["list_price"].to_numpy(dtype=float))
    return out


def _lookup_price(timeline: tuple[np.ndarray, np.ndarray], as_of: dt.date, fallback: float) -> float:
    dates, values = timeline
    idx = np.searchsorted(dates, np.datetime64(as_of, "D"), side="right") - 1
    if idx < 0:
        return float(values[0]) if len(values) else fallback
    return float(values[idx])


def simulate_all(categories, products, stores, customers, prices, promotions, markdowns,
                  costs, history_start: dt.date, weeks: int, avg_txn_per_store_week: int,
                  rng: np.random.Generator):
    logger.info("Simulating demand for %d products across %d stores over %d weeks",
                len(products), len(stores), weeks)

    week_bounds = _week_bounds(history_start, weeks)
    price_timelines = _price_timeline(prices)
    products = products.reset_index(drop=True).copy()
    products["_popularity"] = rng.lognormal(mean=0.0, sigma=0.8, size=len(products))
    launch_dates = pd.to_datetime(products["launch_date"]).dt.date.values
    discontinued_mask = products["status"].values == "Discontinued"
    discontinue_date = np.array([
        history_start + dt.timedelta(days=int(rng.uniform(0.55, 0.98) * weeks * 7)) if d else None
        for d in discontinued_mask
    ])

    approved_promos = promotions[promotions["approval_status"] == "Approved"].copy()
    approved_promos["start_date"] = pd.to_datetime(approved_promos["start_date"]).dt.date
    approved_promos["end_date"] = pd.to_datetime(approved_promos["end_date"]).dt.date
    markdowns = markdowns.copy()
    markdowns["start_date"] = pd.to_datetime(markdowns["start_date"]).dt.date
    markdowns["end_date"] = pd.to_datetime(markdowns["end_date"]).dt.date

    store_size_factor = (stores["size_sqm"] / stores["size_sqm"].mean()).values
    store_ids = stores["store_id"].values
    product_ids = products["product_id"].values
    n_products = len(products)
    pid_to_idx = {pid: i for i, pid in enumerate(product_ids)}
    base_list_prices = products["base_list_price"].to_numpy(dtype=float)
    true_elasticities = products["_true_price_elasticity"].to_numpy(dtype=float)
    category_ids = products["category_id"].to_numpy()

    loyalty_customers = customers[customers["loyalty_tier"] != "None"].reset_index(drop=True)
    customer_id_arr = customers["customer_id"].to_numpy()
    store_zone_arr = stores["price_zone_multiplier"].to_numpy(dtype=float)

    txn_rows = []
    txn_seq = 1

    for w_idx, (wk_start, wk_end) in enumerate(week_bounds):
        if w_idx % 10 == 0:
            logger.info("Simulating week %d/%d (%s)", w_idx + 1, weeks, wk_end.isoformat())
        # ---- active promotions this week, by product ----
        active = approved_promos[(approved_promos["start_date"] <= wk_end) & (approved_promos["end_date"] >= wk_start)]
        promo_by_product = {}
        for _, p in active.iterrows():
            promo_by_product.setdefault(p["product_id"], []).append(p)

        active_categories_promoted = set(active["category_id"].unique())

        seasonality = 1.0 + 0.10 * np.sin(2 * np.pi * (w_idx / 52.0)) + 0.06 * np.sin(2 * np.pi * (w_idx / 26.0))

        launched_mask = launch_dates <= wk_end
        alive_mask = launched_mask & ~(discontinued_mask & np.array([
            dd is not None and wk_start > dd for dd in discontinue_date
        ]))

        elasticity_mult = np.ones(n_products)
        halo_mult = np.ones(n_products)
        cannib_mult = np.ones(n_products)
        discount_depth = np.zeros(n_products)
        list_price_now_arr = np.empty(n_products)
        promo_id_map = {}
        markdown_id_map = {}

        # markdowns active this week, grouped by product once (not re-filtered per product)
        md_active_week = markdowns[(markdowns["start_date"] <= wk_end) & (markdowns["end_date"] >= wk_start)]
        md_by_product = {pid: grp.iloc[0] for pid, grp in md_active_week.groupby("product_id")}

        for i, pid in enumerate(product_ids):
            list_price_now = _lookup_price(price_timelines[pid], wk_end, base_list_prices[i])
            list_price_now_arr[i] = list_price_now
            depth = 0.0
            if pid in promo_by_product:
                promo_row = max(promo_by_product[pid], key=lambda r: r["discount_depth_pct"])
                depth = float(promo_row["discount_depth_pct"])
                promo_id_map[pid] = promo_row["promotion_id"]
                halo_mult[i] = 1 + PROMO_TYPE_HALO.get(promo_row["promo_type"], 0.05) + FUNDING_HALO.get(promo_row["funding_source"], 0.0)
            if pid in md_by_product:
                md_row = md_by_product[pid]
                depth = max(depth, float(md_row["markdown_pct"]))
                markdown_id_map[pid] = md_row["markdown_id"]
            discount_depth[i] = depth
            price_ratio = max(0.05, (1 - depth))
            elasticity_mult[i] = price_ratio ** true_elasticities[i]
            if category_ids[i] in active_categories_promoted and pid not in promo_by_product:
                cannib_mult[i] = 0.94  # sibling in a promoted category loses some share

        weight = (products["_popularity"].values * seasonality * elasticity_mult * halo_mult * cannib_mult)
        weight = np.where(alive_mask, weight, 0.0)
        weight_sum = weight.sum()
        if weight_sum <= 0:
            continue
        probs = weight / weight_sum

        for s_idx, store_id in enumerate(store_ids):
            n_lines = rng.poisson(avg_txn_per_store_week * store_size_factor[s_idx])
            if n_lines <= 0:
                continue
            sampled_products = rng.choice(product_ids, size=n_lines, p=probs)
            zone_mult = float(store_zone_arr[s_idx])
            days_offset = rng.integers(0, 7, size=n_lines)
            channels = rng.choice(["In Store", "Online"], size=n_lines, p=[0.78, 0.22])
            has_customer = rng.random(n_lines) > 0.35
            cust_idx = rng.integers(0, len(customer_id_arr), size=n_lines)
            quantities = 1 + rng.poisson(0.4, size=n_lines)

            for j in range(n_lines):
                pid = sampled_products[j]
                row_i = pid_to_idx[pid]
                list_price_now = list_price_now_arr[row_i]
                depth = discount_depth[row_i]
                unit_price = round(list_price_now * zone_mult * (1 - depth), 2)
                txn_date = wk_start + dt.timedelta(days=int(days_offset[j]))
                cust_id = customer_id_arr[cust_idx[j]] if has_customer[j] else None
                txn_rows.append({
                    "transaction_id": f"TXN-{txn_seq:08d}",
                    "basket_id": f"BSK-{txn_seq:08d}",
                    "transaction_date": txn_date.isoformat(),
                    "store_id": store_id,
                    "customer_id": cust_id,
                    "product_id": pid,
                    "quantity": int(quantities[j]),
                    "unit_price_paid": unit_price,
                    "promotion_id": promo_id_map.get(pid),
                    "markdown_id": markdown_id_map.get(pid),
                    "channel": channels[j],
                })
                txn_seq += 1

    transactions = pd.DataFrame(txn_rows)
    transactions = _inject_transaction_dq_issues(transactions, product_ids, rng)

    campaign_exposure, coupons, uplift_truth = _simulate_campaigns(
        promotions=promotions, customers=loyalty_customers, categories=categories, products=products, rng=rng
    )

    sales_outcomes, margins = _build_reconciliation_feeds(transactions, products, costs, rng)

    # persist heterogeneous treatment-effect ground truth for model validation
    from python.utils.config import get_path
    ref_path = get_path("reference")
    ref_path.mkdir(parents=True, exist_ok=True)
    uplift_truth.to_csv(ref_path / "ground_truth_uplift.csv", index=False)

    return transactions, campaign_exposure, coupons, sales_outcomes, margins


def _inject_transaction_dq_issues(transactions: pd.DataFrame, product_ids, rng: np.random.Generator) -> pd.DataFrame:
    df = transactions.copy()
    n = len(df)

    # duplicate ~0.12% of rows (double-scanned baskets)
    dup_n = max(1, int(n * 0.0012))
    dup_rows = df.sample(n=dup_n, random_state=int(rng.integers(0, 1_000_000)))
    df = pd.concat([df, dup_rows], ignore_index=True)

    # price entry errors: ~0.3% negative/zero price
    err_idx = df.sample(frac=0.003, random_state=int(rng.integers(0, 1_000_000))).index
    df.loc[err_idx, "unit_price_paid"] = -abs(df.loc[err_idx, "unit_price_paid"])

    # orphan product references: ~0.4% point at a non-existent product_id
    orphan_idx = df.sample(frac=0.004, random_state=int(rng.integers(0, 1_000_000))).index
    df.loc[orphan_idx, "product_id"] = "PRD-99999"

    # inconsistent channel casing/spacing
    messy_idx = df.sample(frac=0.02, random_state=int(rng.integers(0, 1_000_000))).index
    df.loc[messy_idx, "channel"] = df.loc[messy_idx, "channel"].map(
        {"In Store": "in_store", "Online": "ONLINE "}
    ).fillna(df.loc[messy_idx, "channel"])

    return df.sample(frac=1.0, random_state=1).reset_index(drop=True)


def _simulate_campaigns(promotions, customers, categories, products, rng: np.random.Generator):
    targeted = promotions[promotions["is_targeted_campaign"]]
    tier_effect = {"Gold": 0.16, "Silver": 0.10, "Bronze": 0.05}
    age_bonus = {"25-34": 0.03, "35-44": 0.03}
    base_prob = 0.16

    exposure_rows, coupon_rows, truth_rows = [], [], []
    coupon_seq, campaign_seq = 1, 1

    for _, promo in targeted.iterrows():
        n_targets = min(len(customers), int(rng.integers(1500, 3500)))
        target_customers = customers.sample(n=n_targets, random_state=int(rng.integers(0, 1_000_000)))
        groups = rng.choice(["treatment", "control"], size=n_targets, p=[0.5, 0.5])
        exposed_date = pd.to_datetime(promo["start_date"]).date() - dt.timedelta(days=int(rng.integers(1, 4)))
        campaign_id = f"CMP-{campaign_seq:05d}"
        campaign_seq += 1

        for (_, cust), group in zip(target_customers.iterrows(), groups):
            tier = cust["loyalty_tier"]
            age = cust["age_band"]
            effect = (tier_effect.get(tier, 0.03) + age_bonus.get(age, 0.0)) if group == "treatment" else 0.0
            true_prob = min(0.92, base_prob + effect + rng.normal(0, 0.02))
            purchased = rng.random() < max(0.01, true_prob)
            opened = clicked = False
            channel = rng.choice(["Email", "App Push", "In-Store Signage"], p=[0.55, 0.30, 0.15])
            if group == "treatment":
                opened = rng.random() < 0.55
                clicked = opened and (rng.random() < 0.32)

            exposure_rows.append({
                "campaign_id": campaign_id,
                "promotion_id": promo["promotion_id"],
                "customer_id": cust["customer_id"],
                "group": group,
                "channel": channel if group == "treatment" else None,
                "exposed_date": exposed_date.isoformat() if group == "treatment" else None,
                "opened_flag": bool(opened) if group == "treatment" else None,
                "clicked_flag": bool(clicked) if group == "treatment" else None,
                "customer_loyalty_tier": tier,
                "customer_age_band": age,
                "customer_region": cust["region"],
                "purchased_flag": bool(purchased),
                "purchase_amount": round(float(rng.uniform(4, 42)), 2) if purchased else 0.0,
            })

            if group == "treatment" and (opened or clicked):
                redeem_p = 0.38 if clicked else 0.10
                if purchased:
                    redeem_p += 0.25
                redeemed = rng.random() < min(0.9, redeem_p)
                coupon_rows.append({
                    "coupon_id": f"CPN-{coupon_seq:06d}",
                    "promotion_id": promo["promotion_id"],
                    "campaign_id": campaign_id,
                    "customer_id": cust["customer_id"],
                    "issued_date": exposed_date.isoformat(),
                    "discount_value": round(float(rng.uniform(2, 6)), 2),
                    "redeemed_flag": bool(redeemed),
                    "redeemed_date": (exposed_date + dt.timedelta(days=int(rng.integers(1, 12)))).isoformat() if redeemed else None,
                })
                coupon_seq += 1

        for tier, eff in tier_effect.items():
            truth_rows.append({"promotion_id": promo["promotion_id"], "loyalty_tier": tier, "true_incremental_response_rate": eff})

    return pd.DataFrame(exposure_rows), pd.DataFrame(coupon_rows), pd.DataFrame(truth_rows)


def _build_reconciliation_feeds(transactions: pd.DataFrame, products: pd.DataFrame, costs: pd.DataFrame,
                                 rng: np.random.Generator):
    clean_txn = transactions[transactions["unit_price_paid"] > 0].copy()
    clean_txn["transaction_date"] = pd.to_datetime(clean_txn["transaction_date"])
    clean_txn["week_ending"] = (clean_txn["transaction_date"] + pd.to_timedelta(
        6 - clean_txn["transaction_date"].dt.weekday, unit="D")).dt.date
    clean_txn["revenue"] = clean_txn["quantity"] * clean_txn["unit_price_paid"]

    weekly = clean_txn.groupby(["product_id", "store_id", "week_ending"], as_index=False).agg(
        units_sold=("quantity", "sum"), revenue=("revenue", "sum")
    )

    noise = rng.normal(1.0, 0.02, size=len(weekly))
    incident_idx = weekly.sample(frac=0.01, random_state=42).index  # simulated extract-gap incident weeks
    sales_outcomes = weekly.copy()
    sales_outcomes["units_sold"] = (sales_outcomes["units_sold"] * noise).round(0).clip(lower=0)
    sales_outcomes.loc[incident_idx, "units_sold"] = (sales_outcomes.loc[incident_idx, "units_sold"] * rng.uniform(0.5, 0.8)).round(0)
    sales_outcomes["revenue"] = (weekly["revenue"] * noise).round(2)
    sales_outcomes["source_system"] = "POS_WEEKLY_EXTRACT"
    sales_outcomes = sales_outcomes[["product_id", "store_id", "week_ending", "units_sold", "revenue", "source_system"]]

    cost_lookup = costs.dropna(subset=["unit_cost"]).sort_values("effective_date")
    cost_map = {}
    for pid, grp in cost_lookup.groupby("product_id"):
        cost_map[pid] = grp[["effective_date", "unit_cost"]].reset_index(drop=True)

    def unit_cost_asof(pid, week_end):
        tl = cost_map.get(pid)
        if tl is None or len(tl) == 0:
            base = products.loc[products["product_id"] == pid, "base_unit_cost"]
            return float(base.iloc[0]) if len(base) else 1.0
        dates = pd.to_datetime(tl["effective_date"]).dt.date.values
        idx = np.searchsorted(dates, np.datetime64(pd.Timestamp(week_end).date()), side="right") - 1
        idx = max(0, idx)
        return float(tl.iloc[idx]["unit_cost"])

    weekly["unit_cost"] = [unit_cost_asof(r.product_id, r.week_ending) for r in weekly.itertuples()]
    weekly["gross_margin_value"] = weekly["revenue"] - weekly["units_sold"] * weekly["unit_cost"]
    weekly["gross_margin_pct"] = (weekly["gross_margin_value"] / weekly["revenue"].replace(0, np.nan)).fillna(0)

    margin_noise = rng.normal(1.0, 0.015, size=len(weekly))
    margins = weekly[["product_id", "store_id", "week_ending"]].copy()
    margins["gross_margin_value"] = (weekly["gross_margin_value"] * margin_noise).round(2)
    margins["gross_margin_pct"] = (weekly["gross_margin_pct"] * margin_noise).round(4)
    margins["source_system"] = "FINANCE_MART"

    return sales_outcomes, margins
