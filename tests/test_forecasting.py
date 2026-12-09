import unittest

import numpy as np
import pandas as pd

from services.forecasting import evaluate_seasonal_projection


class SeasonalProjectionTests(unittest.TestCase):
    def test_projection_uses_chronological_holdouts_and_baseline_metrics(self):
        dates = pd.date_range("2020-01-01", periods=1460)
        elapsed_years = (
            (dates - dates[0]).days.to_numpy(dtype=float) / 365.25
        )
        day_angle = 2 * np.pi * (dates.day_of_year.to_numpy() - 1) / 365.25
        frame = pd.DataFrame({
            "Tanggal": dates,
            "Suhu Rata-rata (°C)": (
                24 + 0.2 * elapsed_years + 5 * np.sin(day_angle)
            ),
        })

        result = evaluate_seasonal_projection(
            frame,
            "Suhu Rata-rata (°C)",
        )

        self.assertEqual(result.validation_observations, 270)
        self.assertLess(result.mae, result.baseline_mae)
        self.assertEqual(
            result.validation_predictions["Tanggal"].min(),
            dates[-270],
        )
        self.assertEqual(
            result.projection.iloc[0]["Tanggal"],
            dates[-1] + pd.Timedelta(days=1),
        )
        self.assertEqual(len(result.projection), 90)

    def test_projection_refuses_insufficient_history(self):
        frame = pd.DataFrame({
            "Tanggal": pd.date_range("2024-01-01", periods=999),
            "Curah Hujan (mm)": 4.0,
        })

        with self.assertRaisesRegex(ValueError, "1,000 valid daily observations"):
            evaluate_seasonal_projection(frame, "Curah Hujan (mm)")


if __name__ == "__main__":
    unittest.main()
