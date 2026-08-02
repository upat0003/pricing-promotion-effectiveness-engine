-- Gold layer: conformed dimensions for the pricing and promotion star schema.

create or replace table dim_category as
    select category_id, category_name, department, category_manager, target_margin_pct
    from silver_categories;

create or replace table dim_product as
    select
        p.product_id, p.sku, p.product_name, p.brand, p.pack_size, p.status,
        p.launch_date, p.base_list_price, p.base_unit_cost,
        c.category_id, c.category_name, c.department, c.target_margin_pct
    from silver_products p
    left join dim_category c on p.category_id = c.category_id
    where not p.is_duplicate_sku;

create or replace table dim_store as
    select store_id, store_name, region, city, format, size_sqm, urban_rural,
           price_zone_multiplier, opened_date
    from silver_stores;

create or replace table dim_customer as
    select customer_id, loyalty_tier, region, age_band, email_opt_in, join_date, churned_flag
    from silver_customers;

create or replace table dim_promotion as
    select promotion_id, product_id, category_id, promotion_name, promo_type,
           start_date, end_date, date_diff('day', start_date, end_date) + 1 as duration_days,
           discount_depth_pct, funding_source, approval_status, is_live, is_targeted_campaign
    from silver_promotions;

create or replace table dim_date as
    with bounds as (
        select min(transaction_date) as min_d, max(transaction_date) as max_d from silver_transactions
    )
    select
        d::date as date_key,
        extract(year from d) as year,
        extract(quarter from d) as quarter,
        extract(month from d) as month,
        extract(week from d) as iso_week,
        strftime(d::date, '%A') as day_name,
        (date_trunc('week', d::date) + interval 6 day)::date as week_ending
    from bounds, generate_series(bounds.min_d, bounds.max_d, interval 1 day) as t(d);
