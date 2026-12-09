from io import BytesIO, StringIO
import json
import unittest
from unittest.mock import patch

import pandas as pd

from services import climate
from services.climate import (
    clean_missing_values,
    crop_screening,
    get_weather_forecast,
    preprocess_csv,
)


class ClimateDataTests(unittest.TestCase):
    def test_csv_aliases_dates_and_duplicate_rows_are_normalized(self):
        data, error = preprocess_csv(StringIO(
            "date,temperature,rainfall\n"
            "2024-01-02,20,2\n"
            "2024-01-01,18,0\n"
            "2024-01-02,22,4\n"
        ))

        self.assertIsNone(error)
        self.assertEqual(data["Tanggal"].dt.strftime("%Y-%m-%d").tolist(), [
            "2024-01-01",
            "2024-01-02",
        ])
        self.assertEqual(data["Suhu Rata-rata (°C)"].tolist(), [18, 21])
        self.assertEqual(data["Curah Hujan (mm)"].tolist(), [0, 3])
        self.assertEqual(data["Tahun"].tolist(), [2024, 2024])

    def test_csv_rejects_negative_rainfall(self):
        data, error = preprocess_csv(StringIO(
            "date,temperature,rainfall\n2024-01-01,25,-1\n"
        ))

        self.assertIsNone(data)
        self.assertIn("tidak boleh negatif", error)

    def test_uploaded_datasets_support_json_and_parquet(self):
        payload = pd.DataFrame({
            "date": ["2024-01-01", "2024-01-02"],
            "temperature": [20.0, 22.0],
            "rainfall": [1.0, 2.0],
        })

        json_buffer = BytesIO()
        json_buffer.name = "sample.json"
        json_buffer.write(json.dumps(payload.to_dict(orient="records")).encode("utf-8"))
        json_buffer.seek(0)
        json_data, json_error = preprocess_csv(json_buffer)
        self.assertIsNone(json_error)
        self.assertEqual(list(json_data.columns[:3]), ["Tanggal", "Suhu Rata-rata (°C)", "Curah Hujan (mm)"])

        parquet_buffer = BytesIO()
        parquet_buffer.name = "sample.parquet"
        payload.to_parquet(parquet_buffer, index=False)
        parquet_buffer.seek(0)
        parquet_data, parquet_error = preprocess_csv(parquet_buffer)
        self.assertIsNone(parquet_error)
        self.assertEqual(len(parquet_data), 2)

    def test_cleaning_interpolates_only_internal_missing_values(self):
        dates = pd.date_range("2024-01-01", periods=4)
        frame = pd.DataFrame({
            "Tanggal": dates,
            "Suhu Rata-rata (°C)": [None, 10.0, None, 40.0],
        })

        cleaned = clean_missing_values(frame)

        self.assertTrue(pd.isna(cleaned.loc[0, "Suhu Rata-rata (°C)"]))
        self.assertEqual(cleaned.loc[2, "Suhu Rata-rata (°C)"], 25.0)
        self.assertEqual(cleaned.loc[3, "Suhu Rata-rata (°C)"], 40.0)

    def test_crop_screening_requires_a_complete_year(self):
        dates = pd.date_range("2023-01-01", periods=365)
        complete_year = pd.DataFrame({
            "Tanggal": dates,
            "Tahun": dates.year,
            "Suhu Rata-rata (°C)": 26.0,
            "Curah Hujan (mm)": 5.0,
        })
        incomplete_year = complete_year.iloc[:150]

        result = crop_screening(complete_year)

        self.assertFalse(result.empty)
        rice = result.loc[result["Komoditas"] == "Padi"].iloc[0]
        self.assertEqual(rice["Skor penyaringan (%)"], 100.0)
        self.assertTrue(crop_screening(incomplete_year).empty)

    def test_coordinates_fallback_allows_indonesian_regency_lookup(self):
        calls = []

        def fake_api_get(url, params=None, timeout=35):
            calls.append(params["name"])
            if params["name"] == "Aceh Barat, Aceh, Indonesia":
                return ({
                    "results": [{
                        "name": "Aceh Barat",
                        "latitude": -4.1,
                        "longitude": 96.1,
                        "country_code": "ID",
                        "country": "Indonesia",
                    }],
                }, None)
            return ({"results": []}, None)

        with patch.object(climate, "api_get", side_effect=fake_api_get):
            result = climate.get_coordinates("", "Aceh Barat", "Aceh")

        self.assertIsNotNone(result)
        self.assertEqual(result["latitude"], -4.1)
        self.assertEqual(result["longitude"], 96.1)
        self.assertIn("Aceh Barat, Aceh, Indonesia", calls)

    def test_coordinates_can_fall_back_to_province_resolution(self):
        def fake_api_get(url, params=None, timeout=35):
            if params["name"] == "Aceh, Indonesia":
                return ({
                    "results": [{
                        "name": "Aceh",
                        "latitude": 4.7,
                        "longitude": 96.7,
                        "country_code": "ID",
                        "country": "Indonesia",
                    }],
                }, None)
            return ({"results": []}, None)

        with patch.object(climate, "api_get", side_effect=fake_api_get):
            result = climate.get_coordinates(
                "", "Kabupaten Tidak Ditemukan", "Aceh"
            )

        self.assertIsNotNone(result)
        self.assertEqual(result["level"], "provinsi")

    def test_forecast_uses_provider_daily_data_and_validates_shape(self):
        response = {
            "daily": {
                "time": ["2026-07-01", "2026-07-02"],
                "temperature_2m_max": [31.0, 30.0],
                "temperature_2m_min": [24.0, 23.0],
                "precipitation_sum": [2.0, 0.0],
                "wind_speed_10m_max": [12.0, 11.0],
            }
        }

        with patch.object(
            climate,
            "api_get",
            return_value=(response, None),
        ) as request:
            forecast, error = get_weather_forecast(-7.1234, 110.1234)

        self.assertIsNone(error)
        self.assertEqual(len(forecast), 2)
        self.assertEqual(forecast.iloc[0]["Curah Hujan (mm)"], 2.0)
        params = request.call_args.kwargs["params"]
        self.assertEqual(params["forecast_days"], 7)
        self.assertIn("temperature_2m_max", params["daily"])

        with patch.object(
            climate,
            "api_get",
            return_value=({"daily": {"time": ["2026-07-01"]}}, None),
        ):
            _, error = get_weather_forecast(-7.1235, 110.1235)
        self.assertIn("variabel lengkap", error)


if __name__ == "__main__":
    unittest.main()
