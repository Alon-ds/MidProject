"""Offline synthetic benchmark. Never writes production occupancy."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, mean_absolute_error

FEATURES = [
    "hour_sin",
    "hour_cos",
    "weekday",
    "nightlife",
    "office",
    "culture",
    "holiday",
    "event",
    "closure",
    "neighbor_pressure",
]


def generate(seed: int = 42, days: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for day in range(days):
        holiday = int(day % 23 == 0)
        for hour in range(24):
            for lot in range(12):
                nightlife, office, culture = [int(lot % 3 == i) for i in range(3)]
                weekday = day % 7
                evening = np.exp(-(((hour - 21) / 3) ** 2))
                business = np.exp(-(((hour - 12) / 4) ** 2))
                event = float(rng.random() < 0.08) * evening * rng.uniform(0.2, 1)
                closure = int(rng.random() < 0.025)
                neighbor = rng.uniform(0, 1)
                demand = (
                    0.18
                    + nightlife * evening * (0.45 + 0.23 * (weekday in [3, 4, 5]))
                    + office * business * (0.65 if weekday < 5 else 0.15)
                    + culture * evening * 0.35
                    + holiday * (0.12 - 0.25 * office)
                    + 0.4 * event
                    + 0.12 * closure
                    + 0.12 * neighbor
                    + rng.normal(0, 0.07)
                )
                occupancy = float(np.clip(demand, 0, 1))
                rows.append(
                    [
                        day,
                        lot,
                        hour,
                        np.sin(hour * np.pi / 12),
                        np.cos(hour * np.pi / 12),
                        weekday,
                        nightlife,
                        office,
                        culture,
                        holiday,
                        event,
                        closure,
                        neighbor,
                        occupancy,
                        int(occupancy < 1),
                    ]
                )
    return pd.DataFrame(rows, columns=["day", "lot", "hour", *FEATURES, "occupancy", "available"])


def tournament(frame: pd.DataFrame) -> dict:
    train = frame[frame.day < 80]
    calibration = frame[(frame.day >= 80) & (frame.day < 100)]
    test = frame[frame.day >= 100]
    results: dict = {}
    for name, cols in [
        ("temporal", FEATURES[:3]),
        ("urban", FEATURES[:6]),
        ("full", FEATURES),
    ]:
        model = HistGradientBoostingRegressor(max_iter=80, random_state=42).fit(
            train[cols], train.occupancy
        )
        pred = np.clip(model.predict(test[cols]), 0, 1)
        classifier = HistGradientBoostingClassifier(max_iter=80, random_state=42).fit(
            train[cols], train.available
        )
        raw = classifier.predict_proba(calibration[cols])[:, 1]
        calibrator = LogisticRegression().fit(raw.reshape(-1, 1), calibration.available)
        prob = classifier.predict_proba(test[cols])[:, 1]
        calibrated = calibrator.predict_proba(prob.reshape(-1, 1))[:, 1]
        results[name] = {
            "mae_pp": float(100 * mean_absolute_error(test.occupancy, pred)),
            "brier_raw": float(brier_score_loss(test.available, prob)),
            "brier_calibrated": float(brier_score_loss(test.available, calibrated)),
        }
    # Group by integer hour to avoid float-equality hazards on real GIS data (B3 fix)
    baseline = train.groupby(["lot", "weekday", "hour"]).occupancy.mean()
    keys = pd.MultiIndex.from_frame(test[["lot", "weekday", "hour"]])
    results["seasonal_mean"] = {
        "mae_pp": float(
            100
            * mean_absolute_error(
                test.occupancy, baseline.reindex(keys).fillna(train.occupancy.mean())
            )
        )
    }
    return results


if __name__ == "__main__":
    data = generate()
    report = {"synthetic_only": True, "rows": len(data), "results": tournament(data)}
    Path("synthetic_results.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
