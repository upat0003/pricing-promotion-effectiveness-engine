"""Customer-level uplift modelling for targeted promotion campaigns.

Trained on the randomised treatment/control experiment table in
data/raw/campaign_exposure.csv. A T-learner (two independent outcome
models, one per arm) estimates each customer's individual treatment effect
(CATE): the difference between their predicted purchase probability if
targeted versus if left alone. This is what promotion targeting should
actually optimise for - not "who is likely to buy" (that includes everyone
who would have bought anyway) but "who buys *because* they were targeted".
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder

from python.utils.config import get_path, load_config
from python.utils.logging_setup import get_logger

logger = get_logger("models.uplift_model")

FEATURES = ["customer_loyalty_tier", "customer_age_band", "customer_region"]


def _encode(df: pd.DataFrame, encoder: OneHotEncoder | None = None):
    if encoder is None:
        encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
        X = encoder.fit_transform(df[FEATURES])
    else:
        X = encoder.transform(df[FEATURES])
    return X, encoder


def qini_score(y_true: np.ndarray, uplift_pred: np.ndarray, treatment: np.ndarray) -> float:
    """Normalised Qini coefficient: rank customers by predicted uplift, build
    the cumulative incremental-response curve, and compare its area to the
    area under random targeting. Scaled to be roughly comparable in
    magnitude to the ATE itself (a well-targeted model should clear a
    meaningfully positive number; 0 means targeting adds nothing over
    random selection)."""
    order = np.argsort(-uplift_pred)
    y_true, treatment = y_true[order], treatment[order]
    n = len(y_true)
    cum_treat_resp = np.cumsum(y_true * treatment)
    cum_ctrl_resp = np.cumsum(y_true * (1 - treatment))
    cum_treat_n = np.cumsum(treatment)
    cum_ctrl_n = np.cumsum(1 - treatment)
    with np.errstate(divide="ignore", invalid="ignore"):
        uplift_curve = cum_treat_resp - cum_ctrl_resp * np.where(cum_ctrl_n > 0, cum_treat_n / np.maximum(cum_ctrl_n, 1), 0)
    uplift_curve = np.nan_to_num(uplift_curve)
    model_auuc = np.trapezoid(uplift_curve) / n

    total_treat = treatment.sum()
    overall_ate = y_true[treatment == 1].mean() - y_true[treatment == 0].mean()
    random_curve_end = overall_ate * total_treat  # random targeting reaches the same total uplift linearly
    random_auuc = random_curve_end / 2

    return float((model_auuc - random_auuc) / n)


def fit_uplift_model() -> dict:
    cfg = load_config()["uplift"]
    df = pd.read_csv(get_path("raw") / "campaign_exposure.csv")
    df["treatment"] = (df["group"] == "treatment").astype(int)

    train, test = train_test_split(df, test_size=cfg["test_size"], random_state=42, stratify=df["treatment"])

    X_train, encoder = _encode(train)
    X_test, _ = _encode(test, encoder)

    model_kwargs = dict(n_estimators=cfg["n_estimators"], max_depth=cfg["max_depth"],
                         min_samples_leaf=cfg["min_samples_leaf"], random_state=42, n_jobs=-1)

    treat_mask_train = train["treatment"].values == 1
    model_treat = RandomForestClassifier(**model_kwargs).fit(X_train[treat_mask_train], train.loc[treat_mask_train, "purchased_flag"])
    model_ctrl = RandomForestClassifier(**model_kwargs).fit(X_train[~treat_mask_train], train.loc[~treat_mask_train, "purchased_flag"])

    p_treat = model_treat.predict_proba(X_test)[:, 1]
    p_ctrl = model_ctrl.predict_proba(X_test)[:, 1]
    uplift_pred = p_treat - p_ctrl

    y_test = test["purchased_flag"].to_numpy(dtype=float)
    treatment_test = test["treatment"].to_numpy()

    auc_treat_arm = roc_auc_score(test.loc[treatment_test == 1, "purchased_flag"], p_treat[treatment_test == 1]) \
        if treatment_test.sum() > 10 else np.nan
    qini = qini_score(y_test, uplift_pred, treatment_test)

    # observed ATE by segment, for comparison against the true simulated effect
    seg_actuals = df.groupby(["customer_loyalty_tier", "treatment"])["purchased_flag"].mean().unstack()
    seg_actuals["observed_uplift"] = seg_actuals.get(1, np.nan) - seg_actuals.get(0, np.nan)

    truth = pd.read_csv(get_path("reference") / "ground_truth_uplift.csv")
    truth_by_tier = truth.groupby("loyalty_tier")["true_incremental_response_rate"].mean()

    segment_results = []
    for tier in seg_actuals.index:
        segment_results.append({
            "loyalty_tier": tier,
            "observed_uplift": round(float(seg_actuals.loc[tier, "observed_uplift"]), 4),
            "true_uplift_reference": round(float(truth_by_tier.get(tier, np.nan)), 4) if tier in truth_by_tier.index else None,
        })

    overall_ate = float(df.loc[df.treatment == 1, "purchased_flag"].mean() - df.loc[df.treatment == 0, "purchased_flag"].mean())

    test_out = test[["customer_id", "campaign_id", "promotion_id"]].copy()
    test_out["predicted_uplift"] = uplift_pred
    test_out["decile"] = pd.qcut(test_out["predicted_uplift"], 10, labels=False, duplicates="drop")

    metrics = {
        "n_train": len(train),
        "n_test": len(test),
        "auc_treatment_arm": round(float(auc_treat_arm), 4) if pd.notna(auc_treat_arm) else None,
        "qini_score": round(qini, 5),
        "overall_ate": round(overall_ate, 4),
        "segment_results": segment_results,
        "top_decile_uplift": round(float(test_out.sort_values("predicted_uplift", ascending=False).head(len(test_out) // 10)["predicted_uplift"].mean()), 4),
    }
    logger.info("Uplift model trained: n_train=%d n_test=%d qini=%.5f overall_ATE=%.4f",
                metrics["n_train"], metrics["n_test"], metrics["qini_score"], metrics["overall_ate"])
    return {"metrics": metrics, "scored_customers": test_out}


if __name__ == "__main__":
    result = fit_uplift_model()
    import json
    print(json.dumps(result["metrics"], indent=2, default=str))
