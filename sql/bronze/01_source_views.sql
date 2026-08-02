-- Bronze layer: typed, renamed pass-through views over the raw source-system
-- extracts. Nothing is cleaned or deduplicated here - bronze exists to give
-- every later layer one stable, typed entry point per source file, exactly
-- as it would land from Fabric OneLake / a Lakehouse shortcut in production.
-- {{raw_dir}} is substituted with the absolute path to data/raw at run time.

create or replace view bronze_categories as
    select * from read_csv_auto('{{raw_dir}}/categories.csv', header=true);

create or replace view bronze_products as
    select * from read_csv_auto('{{raw_dir}}/products.csv', header=true);

create or replace view bronze_stores as
    select * from read_csv_auto('{{raw_dir}}/stores.csv', header=true);

create or replace view bronze_customers as
    select * from read_csv_auto('{{raw_dir}}/customers.csv', header=true);

create or replace view bronze_costs as
    select * from read_csv_auto('{{raw_dir}}/costs.csv', header=true);

create or replace view bronze_prices as
    select * from read_csv_auto('{{raw_dir}}/prices.csv', header=true);

create or replace view bronze_promotions as
    select * from read_csv_auto('{{raw_dir}}/promotions.csv', header=true);

create or replace view bronze_markdowns as
    select * from read_csv_auto('{{raw_dir}}/markdowns.csv', header=true);

create or replace view bronze_competitor_prices as
    select * from read_csv_auto('{{raw_dir}}/competitor_prices.csv', header=true, all_varchar=true);

create or replace view bronze_inventory as
    select * from read_csv_auto('{{raw_dir}}/inventory.csv', header=true);

create or replace view bronze_transactions as
    select * from read_csv_auto('{{raw_dir}}/transactions.csv', header=true);

create or replace view bronze_campaign_exposure as
    select * from read_csv_auto('{{raw_dir}}/campaign_exposure.csv', header=true);

create or replace view bronze_coupons as
    select * from read_csv_auto('{{raw_dir}}/coupons.csv', header=true);

create or replace view bronze_sales_outcomes as
    select * from read_csv_auto('{{raw_dir}}/sales_outcomes.csv', header=true);

create or replace view bronze_margins as
    select * from read_csv_auto('{{raw_dir}}/margins.csv', header=true);
