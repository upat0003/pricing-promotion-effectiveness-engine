"""Generate the synthetic source-system estate for the pricing and promotion
effectiveness engine.

This module plays the role of the upstream systems a retailer would actually
integrate with: a merchandising system (products, categories, prices, costs),
a POS/e-commerce platform (transactions), a CRM/loyalty platform (customers,
campaign exposure, coupons), a competitive-intelligence feed (competitor
prices), a supply-chain system (inventory), and finance (margins). Each
dataset is generated from one shared, internally consistent demand model so
that downstream elasticity, uplift and causal-impact models recover
economically sensible parameters — but every file also carries the kind of
messiness real source extracts have: missing values, duplicate rows,
inconsistent casing, mixed date formats, orphan keys and a handful of
planted outliers.

Run directly:
    python -m python.ingestion.generate_synthetic_data
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from python.utils.config import load_config, get_path
from python.utils.logging_setup import get_logger

logger = get_logger("ingestion.generate_synthetic_data")

# ---------------------------------------------------------------------------
# Reference domain data
# ---------------------------------------------------------------------------

CATEGORIES = [
    # category_name, department, true_elasticity, target_margin_pct, base_price_point
    ("Beverages",              "Grocery",       -1.65, 0.24, 4.20),
    ("Snacks & Confectionery",  "Grocery",       -1.35, 0.28, 3.60),
    ("Dairy & Chilled",         "Fresh",         -0.90, 0.22, 5.10),
    ("Bakery",                  "Fresh",         -0.80, 0.30, 4.50),
    ("Frozen Foods",            "Frozen",        -1.10, 0.26, 7.80),
    ("Health & Beauty",         "Health",        -0.60, 0.42, 12.50),
    ("Household & Cleaning",    "Home",          -0.70, 0.34, 9.20),
    ("Pet Care",                "Home",          -0.90, 0.32, 15.00),
    ("Baby Care",               "Health",        -0.50, 0.30, 18.50),
    ("General Merchandise",     "Non-Food",      -1.20, 0.36, 22.00),
]

BRANDS = ["EverydayValue (Own Brand)", "Northfield", "Solstice Foods", "Harvest Co",
          "PureLine", "BlueRidge"]

AU_STORES = [
    # store_name, region(state), city, format, size_sqm, urban_rural
    ("Melbourne CBD Flagship", "VIC", "Melbourne", "Flagship", 3400, "Urban"),
    ("Richmond Central", "VIC", "Melbourne", "Standard", 2100, "Urban"),
    ("Box Hill Metro", "VIC", "Melbourne", "Standard", 1950, "Urban"),
    ("Geelong Waterfront", "VIC", "Geelong", "Standard", 1800, "Regional"),
    ("Ballarat West", "VIC", "Ballarat", "Express", 950, "Regional"),
    ("Sydney Harbour Flagship", "NSW", "Sydney", "Flagship", 3600, "Urban"),
    ("Parramatta Square", "NSW", "Sydney", "Standard", 2200, "Urban"),
    ("Newcastle East", "NSW", "Newcastle", "Standard", 1750, "Regional"),
    ("Wollongong Central", "NSW", "Wollongong", "Express", 900, "Regional"),
    ("Brisbane City Flagship", "QLD", "Brisbane", "Flagship", 3100, "Urban"),
    ("South Bank Metro", "QLD", "Brisbane", "Standard", 2000, "Urban"),
    ("Gold Coast Central", "QLD", "Gold Coast", "Standard", 2050, "Urban"),
    ("Cairns Tropics", "QLD", "Cairns", "Express", 880, "Regional"),
    ("Adelaide CBD", "SA", "Adelaide", "Standard", 1900, "Urban"),
    ("Perth Riverside", "WA", "Perth", "Flagship", 2950, "Urban"),
    ("Fremantle Village", "WA", "Perth", "Express", 870, "Urban"),
    ("Hobart Waterfront", "TAS", "Hobart", "Standard", 1600, "Regional"),
    ("Canberra Civic", "ACT", "Canberra", "Standard", 1850, "Urban"),
]

REGION_PRICE_ZONE = {"VIC": 1.00, "NSW": 1.02, "QLD": 0.98, "SA": 0.97, "WA": 1.03, "TAS": 0.96, "ACT": 1.01}

LOYALTY_TIERS = ["None", "Bronze", "Silver", "Gold"]
LOYALTY_WEIGHTS = [0.30, 0.35, 0.25, 0.10]
AGE_BANDS = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]


def _rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def build_categories() -> pd.DataFrame:
    rows = []
    for i, (name, dept, elasticity, margin, price_point) in enumerate(CATEGORIES, start=1):
        rows.append({
            "category_id": f"CAT-{i:02d}",
            "category_name": name,
            "department": dept,
            "category_manager": f"{name.split()[0]} Category Lead",
            "target_margin_pct": margin,
            "_true_price_elasticity": elasticity,   # retained for simulation, not a real retail field
            "_base_price_point": price_point,
        })
    return pd.DataFrame(rows)


def build_products(categories: pd.DataFrame, n_products: int, rng: np.random.Generator,
                    history_start: dt.date) -> pd.DataFrame:
    rows = []
    per_cat = max(n_products // len(categories), 5)
    product_seq = 1
    for _, cat in categories.iterrows():
        n_here = per_cat
        for _ in range(n_here):
            if product_seq > n_products:
                break
            brand = rng.choice(BRANDS, p=[0.30, 0.16, 0.14, 0.14, 0.13, 0.13])
            pack_size = rng.choice(["Single", "Multipack 4", "Multipack 6", "Family 12", "Bulk 24"],
                                    p=[0.42, 0.24, 0.18, 0.10, 0.06])
            price_point = cat["_base_price_point"] * rng.uniform(0.65, 1.55)
            cost_ratio = rng.uniform(0.55, 0.78)
            launch_offset_days = int(rng.uniform(0, 3 * 365))
            launch_date = history_start + dt.timedelta(days=launch_offset_days) if launch_offset_days < (dt.date.today() - history_start).days else history_start
            # ~85% launched before the analysis window starts; rest launch mid-window
            if rng.random() < 0.85:
                launch_date = history_start - dt.timedelta(days=int(rng.uniform(30, 900)))
            status = "Discontinued" if rng.random() < 0.05 else "Active"
            brand_val = brand if rng.random() > 0.03 else None  # planted missingness
            rows.append({
                "product_id": f"PRD-{product_seq:05d}",
                "sku": f"SKU{100000 + product_seq}",
                "product_name": f"{cat['category_name'].split()[0]} {pack_size} #{product_seq}",
                "category_id": cat["category_id"],
                "brand": brand_val,
                "pack_size": pack_size,
                "base_list_price": round(price_point, 2),
                "base_unit_cost": round(price_point * cost_ratio, 2),
                "launch_date": launch_date.isoformat(),
                "status": status,
                "_true_price_elasticity": cat["_true_price_elasticity"] * rng.uniform(0.85, 1.15),
            })
            product_seq += 1
    df = pd.DataFrame(rows)
    # Plant one duplicate SKU across two product_ids, a realistic master-data slip
    if len(df) > 10:
        dup_row = df.iloc[3].copy()
        dup_row["product_id"] = f"PRD-{len(df)+1:05d}"
        df = pd.concat([df, pd.DataFrame([dup_row])], ignore_index=True)
    return df


def build_stores() -> pd.DataFrame:
    rows = []
    for i, (name, region, city, fmt, size, urban) in enumerate(AU_STORES, start=1):
        rows.append({
            "store_id": f"STR-{i:03d}",
            "store_name": name,
            "region": region,
            "city": city,
            "format": fmt,
            "size_sqm": size,
            "urban_rural": urban,
            "price_zone_multiplier": REGION_PRICE_ZONE[region],
            "opened_date": (dt.date(2010, 1, 1) + dt.timedelta(days=int(np.random.default_rng(i).uniform(0, 5000)))).isoformat(),
        })
    return pd.DataFrame(rows)


def build_customers(n_customers: int, stores: pd.DataFrame, rng: np.random.Generator,
                     history_start: dt.date) -> pd.DataFrame:
    regions = stores["region"].unique()
    tiers = rng.choice(LOYALTY_TIERS, size=n_customers, p=LOYALTY_WEIGHTS)
    age_bands = rng.choice(AGE_BANDS, size=n_customers)
    missing_age_mask = rng.random(n_customers) < 0.045
    age_bands = age_bands.astype(object)
    age_bands[missing_age_mask] = None
    join_offsets = rng.uniform(-1200, (dt.date.today() - history_start).days, size=n_customers)
    churn = rng.random(n_customers) < 0.08
    df = pd.DataFrame({
        "customer_id": [f"CUS-{i:06d}" for i in range(1, n_customers + 1)],
        "loyalty_tier": tiers,
        "region": rng.choice(regions, size=n_customers),
        "age_band": age_bands,
        "email_opt_in": rng.random(n_customers) < 0.62,
        "join_date": [(history_start + dt.timedelta(days=int(d))).isoformat() for d in join_offsets],
        "churned_flag": churn,
    })
    return df


def build_costs(products: pd.DataFrame, rng: np.random.Generator, history_start: dt.date,
                 history_end: dt.date) -> pd.DataFrame:
    rows = []
    suppliers = [f"SUP-{i:03d}" for i in range(1, 26)]
    for _, prod in products.iterrows():
        n_changes = rng.integers(3, 7)
        current_cost = prod["base_unit_cost"]
        change_days = sorted(rng.integers(0, (history_end - history_start).days, size=n_changes))
        supplier = rng.choice(suppliers)
        for i, day in enumerate(change_days):
            eff_date = history_start + dt.timedelta(days=int(day))
            drift = rng.uniform(-0.06, 0.09)
            current_cost = max(0.35, current_cost * (1 + drift))
            rows.append({
                "product_id": prod["product_id"],
                "effective_date": eff_date.isoformat(),
                "unit_cost": round(current_cost, 4),
                "cost_type": "Landed" if rng.random() < 0.7 else "Standard",
                "supplier_id": supplier,
            })
    df = pd.DataFrame(rows)
    # a small share of cost rows missing unit_cost (supplier invoice pending)
    mask = rng.random(len(df)) < 0.01
    df.loc[mask, "unit_cost"] = np.nan
    return df


def build_prices(products: pd.DataFrame, rng: np.random.Generator, history_start: dt.date,
                  history_end: dt.date) -> pd.DataFrame:
    rows = []
    reasons = ["Cost pass-through", "Competitive reset", "Category review", "Annual uplift", "Initial listing"]
    for _, prod in products.iterrows():
        n_changes = rng.integers(4, 8)
        current_price = prod["base_list_price"]
        change_days = sorted(rng.integers(0, (history_end - history_start).days, size=n_changes))
        change_days[0] = 0
        for i, day in enumerate(change_days):
            eff_date = history_start + dt.timedelta(days=int(day))
            if i > 0:
                current_price = max(0.5, current_price * (1 + rng.uniform(-0.03, 0.05)))
            currency = rng.choice(["AUD", "aud", "Aud"], p=[0.94, 0.04, 0.02])
            rows.append({
                "product_id": prod["product_id"],
                "effective_date": eff_date.isoformat(),
                "list_price": round(current_price, 2),
                "currency": currency,
                "price_change_reason": reasons[i % len(reasons)] if i > 0 else "Initial listing",
            })
    return pd.DataFrame(rows)


def build_promotions(products: pd.DataFrame, rng: np.random.Generator, history_start: dt.date,
                      history_end: dt.date, n_promotions: int) -> pd.DataFrame:
    promo_types = ["Price Cut", "Multibuy", "BOGO", "Bundle", "Loyalty Exclusive"]
    funding = ["Vendor Funded", "Self Funded", "Co-Funded"]
    approvals = ["Approved", "Approved", "Approved", "Pending", "Rejected"]
    rows = []
    span_days = (history_end - history_start).days
    for i in range(1, n_promotions + 1):
        prod = products.sample(1, random_state=int(rng.integers(0, 1_000_000))).iloc[0]
        start_offset = int(rng.uniform(0, span_days - 21))
        start = history_start + dt.timedelta(days=start_offset)
        duration = int(rng.choice([7, 14, 21], p=[0.55, 0.30, 0.15]))
        end = start + dt.timedelta(days=duration)
        depth = round(float(rng.choice([0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40],
                                        p=[0.18, 0.22, 0.22, 0.16, 0.12, 0.06, 0.04])), 2)
        promo_type = rng.choice(promo_types, p=[0.42, 0.22, 0.14, 0.12, 0.10])
        approval = rng.choice(approvals, p=[0.62, 0.16, 0.10, 0.07, 0.05])
        rows.append({
            "promotion_id": f"PROMO-{i:05d}",
            "product_id": prod["product_id"],
            "category_id": prod["category_id"],
            "promotion_name": f"{promo_type} - {prod['product_name']}",
            "promo_type": promo_type,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "discount_depth_pct": depth,
            "funding_source": rng.choice(funding, p=[0.40, 0.45, 0.15]),
            "approval_status": approval,
            "requested_by": "Category Buyer",
            "approved_by": "Pricing Governance Board" if approval == "Approved" else None,
            "is_targeted_campaign": False,
        })
    df = pd.DataFrame(rows)
    # mark ~9% as targeted CRM campaigns (used for uplift/treatment design)
    targeted_idx = df.sample(frac=0.09, random_state=7).index
    df.loc[targeted_idx, "is_targeted_campaign"] = True
    return df


def build_markdowns(products: pd.DataFrame, stores: pd.DataFrame, rng: np.random.Generator,
                     history_start: dt.date, history_end: dt.date, n_markdowns: int) -> pd.DataFrame:
    reasons = ["Clearance", "Seasonal Run-off", "Damaged Packaging", "Range Exit"]
    rows = []
    span_days = (history_end - history_start).days
    for i in range(1, n_markdowns + 1):
        prod = products.sample(1, random_state=int(rng.integers(0, 1_000_000))).iloc[0]
        store = stores.sample(1, random_state=int(rng.integers(0, 1_000_000))).iloc[0]
        start_offset = int(rng.uniform(0, span_days - 14))
        start = history_start + dt.timedelta(days=start_offset)
        end = start + dt.timedelta(days=int(rng.choice([7, 14, 28])))
        rows.append({
            "markdown_id": f"MKD-{i:05d}",
            "product_id": prod["product_id"],
            "store_id": store["store_id"],
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "markdown_pct": round(float(rng.uniform(0.20, 0.60)), 2),
            "reason": rng.choice(reasons),
        })
    return pd.DataFrame(rows)


def build_competitor_prices(products: pd.DataFrame, rng: np.random.Generator,
                             history_start: dt.date, weeks: int) -> pd.DataFrame:
    tracked = products.sample(frac=0.6, random_state=11)
    competitors = ["MartCo", "ValueBasket"]
    rows = []
    for _, prod in tracked.iterrows():
        for w in range(weeks):
            week_date = history_start + dt.timedelta(weeks=w)
            for comp in competitors:
                noise = rng.uniform(0.88, 1.10)
                price = round(prod["base_list_price"] * noise, 2)
                # planted data quality issue: ~0.4% erroneous negative reads
                if rng.random() < 0.004:
                    price = -abs(price)
                # ~5% of rows use a DD/MM/YYYY string instead of ISO (manual upload quirk)
                date_str = week_date.strftime("%d/%m/%Y") if rng.random() < 0.05 else week_date.isoformat()
                rows.append({
                    "product_id": prod["product_id"],
                    "competitor_name": comp,
                    "observed_date": date_str,
                    "competitor_price": price,
                })
    return pd.DataFrame(rows)


def _week_dates(history_start: dt.date, weeks: int) -> list[dt.date]:
    return [history_start + dt.timedelta(weeks=w, days=6) for w in range(weeks)]  # week-ending (Sunday)


def build_inventory(products: pd.DataFrame, stores: pd.DataFrame, rng: np.random.Generator,
                     history_start: dt.date, weeks: int) -> pd.DataFrame:
    week_ends = _week_dates(history_start, weeks)
    rows = []
    for _, prod in products.iterrows():
        base_stock = rng.uniform(80, 600)
        for _, store in stores.iterrows():
            stock = base_stock * rng.uniform(0.7, 1.3)
            for wk in week_ends:
                draw = rng.uniform(0.85, 1.15)
                stock = max(0, stock * draw - rng.uniform(5, 40))
                stockout = stock < 15
                rows.append({
                    "product_id": prod["product_id"],
                    "store_id": store["store_id"],
                    "week_ending": wk.isoformat(),
                    "on_hand_units": round(stock, 1),
                    "stockout_flag": bool(stockout),
                })
                if stock < 60:
                    stock += rng.uniform(80, 260)  # simulated replenishment
    df = pd.DataFrame(rows)
    mask = rng.random(len(df)) < 0.012
    df.loc[mask, "on_hand_units"] = np.nan
    return df


def main() -> dict:
    cfg = load_config()
    vol = cfg["volumes_active"]
    seed = cfg["random_seed"]
    rng = _rng(seed)

    history_end = dt.date(2026, 7, 26)
    weeks = vol["weeks_of_history"]
    history_start = history_end - dt.timedelta(weeks=weeks)

    raw_path = get_path("raw")
    raw_path.mkdir(parents=True, exist_ok=True)

    logger.info("Generating synthetic estate: dev_mode=%s stores=%s products=%s customers=%s weeks=%s",
                cfg["dev_mode"], vol["stores"], vol["products"], vol["customers"], weeks)

    categories = build_categories()
    products = build_products(categories, vol["products"], rng, history_start)
    stores = build_stores().iloc[: vol["stores"]].reset_index(drop=True)
    customers = build_customers(vol["customers"], stores, rng, history_start)
    costs = build_costs(products, rng, history_start, history_end)
    prices = build_prices(products, rng, history_start, history_end)
    promotions = build_promotions(products, rng, history_start, history_end, n_promotions=max(60, weeks * 6))
    markdowns = build_markdowns(products, stores, rng, history_start, history_end, n_markdowns=max(30, weeks * 2))
    competitor_prices = build_competitor_prices(products, rng, history_start, weeks)
    inventory = build_inventory(products, stores, rng, history_start, weeks)

    from python.ingestion.simulate_transactions import simulate_all  # local import: heavy demand model

    transactions, campaign_exposure, coupons, sales_outcomes, margins = simulate_all(
        categories=categories, products=products, stores=stores, customers=customers,
        prices=prices, promotions=promotions, markdowns=markdowns, costs=costs,
        history_start=history_start, weeks=weeks, avg_txn_per_store_week=vol["avg_transactions_per_store_week"],
        rng=rng,
    )

    # drop internal simulation-only columns before writing "source system" extracts
    products_out = products.drop(columns=["_true_price_elasticity"])
    categories_out = categories.drop(columns=["_true_price_elasticity", "_base_price_point"])

    outputs = {
        "categories.csv": categories_out,
        "products.csv": products_out,
        "stores.csv": stores,
        "customers.csv": customers,
        "costs.csv": costs,
        "prices.csv": prices,
        "promotions.csv": promotions,
        "markdowns.csv": markdowns,
        "competitor_prices.csv": competitor_prices,
        "inventory.csv": inventory,
        "transactions.csv": transactions,
        "campaign_exposure.csv": campaign_exposure,
        "coupons.csv": coupons,
        "sales_outcomes.csv": sales_outcomes,
        "margins.csv": margins,
    }

    for filename, df in outputs.items():
        out_path = raw_path / filename
        df.to_csv(out_path, index=False)
        logger.info("Wrote %s rows=%d cols=%d -> %s", filename, len(df), df.shape[1], out_path)

    # also persist the ground-truth elasticity/margin reference used for validation
    reference_path = get_path("reference")
    reference_path.mkdir(parents=True, exist_ok=True)
    truth = products[["product_id", "category_id", "_true_price_elasticity"]].merge(
        categories[["category_id", "category_name"]], on="category_id", how="left"
    ).rename(columns={"_true_price_elasticity": "true_price_elasticity"})
    truth.to_csv(reference_path / "ground_truth_elasticity.csv", index=False)

    summary = {name: len(df) for name, df in outputs.items()}
    summary["history_start"] = history_start.isoformat()
    summary["history_end"] = history_end.isoformat()
    logger.info("Synthetic data generation complete: %s", summary)
    return summary


if __name__ == "__main__":
    main()
