-- Example analyst query: promotion ROI ranked by category, using the
-- promotion-performance features the AI layer computes (python/features/
-- promotion_performance.py writes gold_promotion_performance). Kept here as
-- the canonical "how would an analyst pull this in SQL" reference.

select
    category_name,
    promo_type,
    count(*) as promotions,
    round(avg(incremental_units), 1) as avg_incremental_units,
    round(avg(promotion_roi), 2) as avg_promotion_roi,
    round(sum(case when promotion_roi < 1.0 then 1 else 0 end) * 100.0 / count(*), 1) as pct_ineffective
from gold_promotion_performance
group by 1, 2
order by avg_promotion_roi desc;
