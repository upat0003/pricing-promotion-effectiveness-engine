# Access Control Matrix

| Role | Raw customer PII (customers, campaign_exposure) | Costs & margins (finance-sensitive) | Gold facts/dims | Power BI dashboards | Recommendation engine outputs | Approve/override price changes | Model registry & config |
|---|---|---|---|---|---|---|---|
| Category Manager | No | No | Read (own category) | Read | Read | Approve/override up to medium priority | No |
| Pricing Governance Board | No | Read | Read (all) | Read | Read | Approve/override all priority levels | Read |
| Pricing Analyst | No | Read | Read/Write (features & models) | Read/Write (data exports) | Read/Write | No | Read/Write |
| Marketing Science | Read (own campaigns) | No | Read | Read | Read (uplift outputs) | No | Read (uplift model only) |
| Data Engineering | Read (pipeline execution only, not analysis) | Read | Read/Write (build) | No | No | No | Read/Write |
| Finance | No | Read/Write | Read | Read | No | No | No |
| Store Operations | No | No | Read (own store) | Read (own store) | No | No | No |
| Executive / Portfolio Viewer | No | No | No | Read (exec summary pages only) | No | No | No |

## Principles applied

1. **Least privilege by default** - no role has write access to a layer it
   does not own; Data Engineering can rebuild the warehouse but cannot
   change model logic, and Pricing Analysts can retrain models but cannot
   directly edit source data.
2. **Segregation of duties** - the role that builds a recommendation
   (Pricing Analyst) is never the same role that approves it in production
   (Category Manager / Pricing Governance Board), enforced procedurally by
   `python/governance/approval_workflow.py`.
3. **PII isolation** - only Marketing Science and Data Engineering can see
   row-level `customer_id`-keyed data; every other role only ever sees
   segment-level aggregates.
4. **Auditable elevation** - any action outside a role's default access
   (e.g. a Category Manager approving a high-priority, guardrail-breaching
   change) requires Pricing Governance Board sign-off and is logged in
   `governance/decision_audit_log.csv`.

## Technical enforcement in this project

This repository simulates the control rather than enforcing it with a live
identity provider - a production rollout on Fabric would implement the same
matrix via Microsoft Entra ID groups mapped to Fabric workspace roles and
Power BI row-level security (RLS) roles keyed on `region` / `category_id`
for Category Manager and Store Operations scoping.
