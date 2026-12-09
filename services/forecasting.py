from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


MIN_TRAIN_OBSERVATIONS = 730
VALIDATION_FOLDS = 3
VALIDATION_WINDOW_DAYS = 90
PROJECTION_HORIZON_DAYS = 90


@dataclass(frozen=True)
class ProjectionEvaluation:
    variable: str
    mae: float
    rmse: float
    baseline_mae: float
    baseline_rmse: float
    validation_observations: int
    validation_predictions: pd.DataFrame
    projection: pd.DataFrame

    @property
    def beats_baseline(self) -> bool:
        return self.mae < self.baseline_mae


def _features(dates: pd.Series, origin: pd.Timestamp) -> np.ndarray:
    elapsed_years = (dates - origin).dt.days.to_numpy(dtype=float) / 365.25
    day_angle = 2 * np.pi * (dates.dt.day_of_year.to_numpy() - 1) / 365.25
    return np.column_stack((
        np.ones(len(dates)),
        elapsed_years,
        np.sin(day_angle),
        np.cos(day_angle),
    ))


def _fit_predict(
    train: pd.DataFrame,
    target: str,
    target_dates: pd.Series,
) -> np.ndarray:
    features = _features(target_dates, train["Tanggal"].min())
    train_features = _features(train["Tanggal"], train["Tanggal"].min())
    coefficients, _, _, _ = np.linalg.lstsq(
        train_features,
        train[target].to_numpy(dtype=float),
        rcond=None,
    )
    return features @ coefficients


def _constrain_predictions(variable: str, values: np.ndarray) -> np.ndarray:
    if variable == "Curah Hujan (mm)":
        return np.maximum(values, 0)
    if variable == "Kelembapan (%)":
        return np.clip(values, 0, 100)
    return values


def evaluate_seasonal_projection(
    df: pd.DataFrame,
    variable: str,
    *,
    horizon_days: int = PROJECTION_HORIZON_DAYS,
) -> ProjectionEvaluation:
    if horizon_days < 1:
        raise ValueError("Projection horizon must be at least one day.")
    if "Tanggal" not in df.columns or variable not in df.columns:
        raise ValueError("The dataset must contain the selected variable and dates.")

    valid = df[["Tanggal", variable]].copy()
    valid["Tanggal"] = pd.to_datetime(valid["Tanggal"], errors="coerce")
    valid[variable] = pd.to_numeric(valid[variable], errors="coerce")
    valid = (
        valid.dropna()
        .groupby("Tanggal", as_index=False)[variable]
        .mean()
        .sort_values("Tanggal")
        .reset_index(drop=True)
    )

    minimum_observations = (
        MIN_TRAIN_OBSERVATIONS
        + VALIDATION_FOLDS * VALIDATION_WINDOW_DAYS
    )
    if len(valid) < minimum_observations:
        raise ValueError(
            "At least 1,000 valid daily observations are required for a "
            "730-observation training window and three 90-observation tests."
        )

    actual_parts = []
    model_parts = []
    baseline_parts = []

    for fold in range(VALIDATION_FOLDS):
        test_start = len(valid) - (
            VALIDATION_FOLDS - fold
        ) * VALIDATION_WINDOW_DAYS
        test_end = test_start + VALIDATION_WINDOW_DAYS
        train = valid.iloc[:test_start]
        test = valid.iloc[test_start:test_end]

        model_prediction = _constrain_predictions(
            variable,
            _fit_predict(train, variable, test["Tanggal"]),
        )
        baseline_prediction = np.full(
            len(test),
            train[variable].mean(),
        )
        actual_parts.append(test[variable].to_numpy(dtype=float))
        model_parts.append(model_prediction)
        baseline_parts.append(baseline_prediction)

    actual = np.concatenate(actual_parts)
    model = np.concatenate(model_parts)
    baseline = np.concatenate(baseline_parts)
    validation = valid.iloc[
        len(valid) - VALIDATION_FOLDS * VALIDATION_WINDOW_DAYS:
    ].copy()
    validation["Aktual"] = actual
    validation["Proyeksi model"] = model
    validation["Baseline rata-rata latih"] = baseline

    model_error = actual - model
    baseline_error = actual - baseline
    future_dates = pd.date_range(
        valid["Tanggal"].max() + pd.Timedelta(days=1),
        periods=horizon_days,
    )
    final_prediction = _constrain_predictions(
        variable,
        _fit_predict(valid, variable, pd.Series(future_dates)),
    )

    return ProjectionEvaluation(
        variable=variable,
        mae=float(np.mean(np.abs(model_error))),
        rmse=float(np.sqrt(np.mean(model_error ** 2))),
        baseline_mae=float(np.mean(np.abs(baseline_error))),
        baseline_rmse=float(np.sqrt(np.mean(baseline_error ** 2))),
        validation_observations=len(validation),
        validation_predictions=validation.reset_index(drop=True),
        projection=pd.DataFrame({
            "Tanggal": future_dates,
            "Proyeksi": final_prediction,
        }),
    )
