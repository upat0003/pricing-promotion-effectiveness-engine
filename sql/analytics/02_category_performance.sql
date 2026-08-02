-- Example analyst query: category-level revenue, margin and promotion
-- intensity for the executive dashboard's category comparison view.

select
    d.category_name,
    d.department,
    round(sum(f.revenue), 0) as revenue,
    round(sum(f.gross_margin_value), 0) as gross_margin_value,
    round(sum(f.gross_margin_value) / nullif(sum(f.revenue), 0), 4) as blended_margin_pct,
    round(sum(f.promoted_units) * 100.0 / nullif(sum(f.units_sold), 0), 1) as pct_units_on_promotion,
    d.target_margin_pct,
    round((sum(f.gross_margin_value) / nullif(sum(f.revenue), 0)) - d.target_margin_pct, 4) as margin_gap_vs_target
from fact_weekly_product_store f
join dim_product p on f.product_id = p.product_id
join dim_category d on p.category_id = d.category_id
group by 1, 2, d.target_margin_pct
order by revenue desc;
