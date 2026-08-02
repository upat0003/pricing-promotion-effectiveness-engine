"""Experiment registry for targeted marketing campaigns.

Every randomised treatment/control campaign run through campaign_exposure.csv
is registered here with its hypothesis, sample sizes, and headline result,
the same way a marketing science team would track A/B tests in a
lightweight experiment catalogue rather than leaving results scattered
across ad hoc analyses.
"""
from __future__ import annotations

import pandas as pd

from python.utils.config import get_path
from python.utils.logging_setup import get_logger

logger = get_logger("governance.experiment_registry")


def build_experiment_registry() -> pd.DataFrame:
    exposure = pd.read_csv(get_path("raw") / "campaign_exposure.csv")

    rows = []
    for campaign_id, grp in exposure.groupby("campaign_id"):
        treat = grp[grp["group"] == "treatment"]
        ctrl = grp[grp["group"] == "control"]
        if len(treat) == 0 or len(ctrl) == 0:
            continue
        treat_rate = treat["purchased_flag"].mean()
        ctrl_rate = ctrl["purchased_flag"].mean()
        ate = treat_rate - ctrl_rate
        se = ((treat_rate * (1 - treat_rate) / len(treat)) + (ctrl_rate * (1 - ctrl_rate) / len(ctrl))) ** 0.5
        z = ate / se if se > 0 else 0
        rows.append({
            "campaign_id": campaign_id,
            "promotion_id": grp["promotion_id"].iloc[0],
            "hypothesis": "Targeted promotional exposure increases purchase probability versus a randomised control group",
            "n_treatment": len(treat),
            "n_control": len(ctrl),
            "treatment_response_rate": round(float(treat_rate), 4),
            "control_response_rate": round(float(ctrl_rate), 4),
            "estimated_ate": round(float(ate), 4),
            "z_score": round(float(z), 2),
            "significant_at_95pct": bool(abs(z) >= 1.96),
            "registered_by": "Marketing Science",
            "status": "Completed",
        })

    registry = pd.DataFrame(rows).sort_values("estimated_ate", ascending=False)
    logger.info("Experiment registry: %d campaigns, %d statistically significant at 95%%",
                len(registry), registry["significant_at_95pct"].sum() if len(registry) else 0)
    return registry


if __name__ == "__main__":
    df = build_experiment_registry()
    print(df.to_string(index=False))
