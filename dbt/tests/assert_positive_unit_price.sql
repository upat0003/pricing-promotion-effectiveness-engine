-- dbt test: fails the build if any staged transaction still carries a
-- non-positive price after conformance (would indicate the staging model's
-- filter regressed).
select * from {{ ref('stg_transactions') }}
where unit_price_paid <= 0
