-- Example analyst query: which product/store/weeks fail reconciliation
-- against the independent finance and POS-extract feeds, and the
-- data-quality exception ledger populated during silver conformance.

select 'units_reconciliation' as check_name, count(*) as breach_count
from fact_reconciliation where units_reconciliation_breach
union all
select 'margin_reconciliation', count(*)
from fact_reconciliation where margin_reconciliation_breach
union all
select 'rule: ' || rule_name, count(*)
from silver_data_quality_exceptions
group by rule_name
order by breach_count desc;
