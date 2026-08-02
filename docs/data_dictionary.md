# Data Dictionary

Column-level reference for the gold-layer star schema and the primary raw
datasets. See `governance/data_catalogue.md` for dataset-level ownership
and sensitivity.

## dim_product

| Column | Type | Description |
|---|---|---|
| product_id | varchar | Surrogate key, `PRD-#####` |
| sku | varchar | Merchandising SKU code |
| product_name | varchar | Display name |
| brand | varchar | Brand; `Unknown Brand` when not supplied |
| pack_size | varchar | Single / Multipack 4 / Multipack 6 / Family 12 / Bulk 24 |
| status | varchar | Active / Discontinued |
| launch_date | date | First date the SKU was available |
| base_list_price | double | Reference list price at launch |
| base_unit_cost | double | Reference unit cost at launch |
| category_id, category_name, department | varchar | Category hierarchy |
| target_margin_pct | double | Category's target gross margin |

## dim_store

| Column | Type | Description |
|---|---|---|
| store_id | varchar | Surrogate key, `STR-###` |
| store_name, city, region | varchar | Location attributes (Australian states/cities) |
| format | varchar | Flagship / Standard / Express |
| size_sqm | int | Store footprint |
| urban_rural | varchar | Urban / Regional |
| price_zone_multiplier | double | Regional pricing zone factor applied to list price |

## dim_customer

| Column | Type | Description |
|---|---|---|
| customer_id | varchar | Surrogate key, `CUS-######` |
| loyalty_tier | varchar | None / Bronze / Silver / Gold |
| region | varchar | Home region |
| age_band | varchar | 6-band bracket; `Unknown` when not supplied |
| email_opt_in | boolean | Marketing consent flag |
| churned_flag | boolean | Simulated churn indicator |

## dim_promotion

| Column | Type | Description |
|---|---|---|
| promotion_id | varchar | Surrogate key |
| product_id, category_id | varchar | Scope of the promotion |
| promo_type | varchar | Price Cut / Multibuy / BOGO / Bundle / Loyalty Exclusive |
| start_date, end_date, duration_days | date/int | Promotion window |
| discount_depth_pct | double | Discount depth (0-1) |
| funding_source | varchar | Vendor Funded / Self Funded / Co-Funded |
| approval_status | varchar | Approved / Pending / Rejected |
| is_live | boolean | `approval_status = 'Approved'` |
| is_targeted_campaign | boolean | Whether this promotion was also run as a randomised CRM experiment |

## fact_transactions (grain: 1 row per basket line)

| Column | Type | Description |
|---|---|---|
| transaction_id, basket_id | varchar | Identifiers |
| transaction_date | date | Date of sale |
| store_id, customer_id, product_id | varchar | Foreign keys (customer_id nullable) |
| quantity | int | Units sold on this line |
| unit_price_paid | double | Actual price paid per unit, after discount |
| unit_cost | double | Cost as-of the transaction date (ASOF join to `silver_costs`) |
| revenue, gross_margin_value, gross_margin_pct | double | Derived |
| promotion_id, markdown_id | varchar | Nullable - which mechanic, if any, applied |
| is_promoted, is_markdown | boolean | Convenience flags |
| channel | varchar | In Store / Online |

## fact_weekly_product_store (grain: 1 row per product/store/week)

| Column | Type | Description |
|---|---|---|
| product_id, store_id, week_ending | varchar/date | Grain |
| units_sold, revenue, gross_margin_value | double | Aggregated from `fact_transactions` |
| promoted_units, markdown_units | int | Units sold under a promotion/markdown that week |
| transaction_count, distinct_customers | int | Volume/traffic indicators |

## fact_reconciliation (grain: 1 row per product/store/week)

| Column | Type | Description |
|---|---|---|
| pos_transaction_units, pos_extract_units | double | Same-week units from two independent sources |
| units_variance_pct, margin_variance_pct | double | Absolute percentage variance |
| units_reconciliation_breach, margin_reconciliation_breach | boolean | True if variance exceeds 5% |

## Raw source datasets (data/raw/)

| File | Grain | Key columns |
|---|---|---|
| products.csv | 1/SKU | product_id, sku, category_id, brand, base_list_price, base_unit_cost |
| categories.csv | 1/category | category_id, department, target_margin_pct |
| stores.csv | 1/store | store_id, region, format, price_zone_multiplier |
| customers.csv | 1/customer | customer_id, loyalty_tier, age_band, region |
| prices.csv | 1/product price change | product_id, effective_date, list_price, currency |
| costs.csv | 1/product cost change | product_id, effective_date, unit_cost, supplier_id |
| promotions.csv | 1/promotion | promotion_id, product_id, discount_depth_pct, approval_status |
| markdowns.csv | 1/markdown event | markdown_id, product_id, store_id, markdown_pct |
| competitor_prices.csv | 1/product/competitor/date | product_id, competitor_name, observed_date, competitor_price |
| inventory.csv | 1/product/store/week | product_id, store_id, week_ending, on_hand_units, stockout_flag |
| transactions.csv | 1/basket line | transaction_id, product_id, store_id, customer_id, quantity, unit_price_paid |
| campaign_exposure.csv | 1/customer/campaign | campaign_id, customer_id, group (treatment/control), purchased_flag |
| coupons.csv | 1/coupon issued | coupon_id, campaign_id, customer_id, redeemed_flag |
| sales_outcomes.csv | 1/product/store/week | units_sold, revenue, source_system=POS_WEEKLY_EXTRACT |
| margins.csv | 1/product/store/week | gross_margin_value, gross_margin_pct, source_system=FINANCE_MART |

Full column-by-column type detail is enforced in `sql/bronze/01_source_views.sql`
and `sql/silver/01_cleaned_conformed.sql`, which are the executable source
of truth - this document should always match them.
