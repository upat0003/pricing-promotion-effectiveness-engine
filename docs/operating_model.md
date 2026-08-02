# Target Operating Model

```mermaid
flowchart TD
    A[Pipeline run: elasticity, uplift, margin models] --> B[Recommendation engine\nproduct-level action + rationale]
    B --> C{Guardrail check}
    C -->|Compliant, low priority| D[Auto-approved]
    C -->|Medium priority| E[Category Manager review]
    C -->|High priority / guardrail breach| F[Pricing Governance Board review]
    E -->|Approve| G[Actioned]
    E -->|Override| H[Logged with reason code]
    F -->|Approve| G
    F -->|Override| H
    D --> I[Decision audit log]
    G --> I
    H --> I
    I --> J[Governance and Guardrails dashboard]
```

## Cadence

| Activity | Frequency | Owner |
|---|---|---|
| Pipeline run (data refresh, model scoring, recommendations) | Weekly | Data Engineering |
| Recommendation review and approval | Weekly, same day as pipeline run | Category Manager / Pricing Governance Board |
| Guardrail and drift monitoring review | Weekly | Pricing Analytics |
| Experiment registry review | Per campaign completion | Marketing Science |
| Threshold and guardrail review | Quarterly | Pricing Governance Board |
| Model retraining | Quarterly, or on critical drift | Pricing Analytics |

## Decision rights

See `governance/access_control_matrix.md` for the full matrix. In brief:
low-priority guardrail-compliant recommendations auto-approve; medium
priority requires a Category Manager; high priority or any guardrail
breach requires the Pricing Governance Board. Every override - at any
level - is captured with a reason code in `governance/decision_audit_log.csv`.

## Escalation

A guardrail breach that is not resolved within 2 business days escalates
automatically to the Pricing Governance Board's weekly review, and any risk
register item moving to "Escalated" status is raised at the same forum
(see `governance/risk_register.md`).
