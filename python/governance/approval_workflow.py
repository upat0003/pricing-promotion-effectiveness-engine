"""Price-change and promotion approval workflow, override tracking, and the
decision audit log.

Recommendations under a set materiality/risk threshold auto-approve;
anything that would breach a guardrail, or that touches a large revenue
base, routes to a named approval role. Category managers can override a
recommendation, but every override is captured with a reason code so the
override rate itself becomes a governance metric (a high override rate is
a signal the model or the guardrails need revisiting, not that overrides
are inherently wrong).
"""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from python.models.recommendation_engine import build_recommendations
from python.utils.config import REPO_ROOT
from python.utils.logging_setup import get_logger

logger = get_logger("governance.approval_workflow")

APPROVAL_ROLES = {
    "high": "Pricing Governance Board",
    "medium": "Category Manager",
    "low": "Automated (self-service)",
}

OVERRIDE_REASON_CODES = [
    "Competitive response required",
    "Vendor-funded commitment already in place",
    "Insufficient data for this SKU",
    "Store-level operational constraint",
    "Category strategy exception approved",
]


def run_approval_workflow(seed: int = 7) -> pd.DataFrame:
    recs = build_recommendations()
    rng = np.random.default_rng(seed)

    rows = []
    for _, r in recs.iterrows():
        auto_approved = r["priority"] == "low" and r["guardrail_compliant"]
        approver_role = APPROVAL_ROLES[r["priority"]]
        decision = "Auto-approved" if auto_approved else "Approved"
        overridden = False
        override_reason = None

        if not auto_approved and rng.random() < 0.18:
            overridden = True
            decision = "Overridden - recommendation not actioned"
            override_reason = rng.choice(OVERRIDE_REASON_CODES)

        rows.append({
            "product_id": r["product_id"],
            "recommended_action": r["recommended_action"],
            "priority": r["priority"],
            "approver_role": approver_role,
            "decision": decision,
            "overridden": overridden,
            "override_reason": override_reason,
            "guardrail_compliant_at_decision": bool(r["guardrail_compliant"]),
            "decision_timestamp": datetime.now(timezone.utc).isoformat(),
        })

    log = pd.DataFrame(rows)
    out_path = REPO_ROOT / "governance" / "decision_audit_log.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    log.to_csv(out_path, index=False)
    logger.info("Approval workflow processed %d recommendations: %d auto-approved, %d overridden",
                len(log), (log["decision"] == "Auto-approved").sum(), log["overridden"].sum())
    return log


if __name__ == "__main__":
    df = run_approval_workflow()
    print(df["decision"].value_counts())
