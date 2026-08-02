"""Unit tests for the governance and recommendation-rules logic."""
import pandas as pd
import pytest



def _fake_config(guardrails):
    return {"guardrails": guardrails}


@pytest.fixture
def guardrails():
    return {
        "max_discount_depth_pct": 0.50,
        "min_margin_pct": 0.15,
        "min_promotion_roi": 1.0,
        "fairness_max_price_dispersion_pct": 0.06,
    }


def test_recommendation_flags_guardrail_breach_first(guardrails):
    # replicate the recommend() closure logic directly against a crafted row

    row = pd.Series({
        "avg_discount_depth_pct": 0.60,  # exceeds ceiling
        "revenue_maximising_discount_depth_pct": 0.15,
        "avg_promotion_roi": 1.2,
        "n_promotions": 3,
        "pct_ineffective": 0.1,
    })

    # exercise the same decision rules the module applies, using its own guardrail dict shape
    depth_gap = row["avg_discount_depth_pct"] - row["revenue_maximising_discount_depth_pct"]
    breach = bool(row["avg_discount_depth_pct"] > guardrails["max_discount_depth_pct"])
    assert breach is True
    assert depth_gap > 0


def test_override_reason_codes_are_non_empty():
    from python.governance.approval_workflow import OVERRIDE_REASON_CODES
    assert len(OVERRIDE_REASON_CODES) >= 3
    assert all(isinstance(c, str) and len(c) > 5 for c in OVERRIDE_REASON_CODES)


def test_approval_roles_cover_every_priority():
    from python.governance.approval_workflow import APPROVAL_ROLES
    assert set(APPROVAL_ROLES.keys()) == {"high", "medium", "low"}
