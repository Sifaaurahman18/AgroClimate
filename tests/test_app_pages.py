from contextlib import ExitStack
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from services import climate
from services.database import list_datasets, save_dataset
from modules.pages import climate_monitoring


class AppPageTests(unittest.TestCase):
    @staticmethod
    def main_navigation(app: AppTest):
        return next(radio for radio in app.radio if radio.key == "main_page")

    def test_initial_page_does_not_search_for_weather_or_preselect_a_region(self):
        with (
            tempfile.TemporaryDirectory() as data_dir,
            patch.dict(os.environ, {
                "AGROCLIMATE_DATA_DIR": data_dir,
                "AGROCLIMATE_DB_PATH": str(
                    Path(data_dir) / "agroclimate.sqlite3"
                ),
            }),
            patch.object(
                climate,
                "get_provinces",
                return_value=[{"code": "11", "name": "Aceh"}],
            ),
            patch.object(
                climate,
                "get_coordinates",
            ) as get_coordinates,
            patch.object(
                climate,
                "get_historical_weather",
            ) as get_historical_weather,
        ):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"),
                default_timeout=10,
            ).run()

            self.assertFalse(app.exception)
            self.assertTrue(any(
                "Kenali iklimnya" in element.value
                for element in app.title
            ))
            self.assertIsNone(next(
                widget for widget in app.selectbox
                if widget.key == "selected_province"
            ).value)
            get_coordinates.assert_not_called()
            get_historical_weather.assert_not_called()

    def test_unavailable_climate_data_shows_agriculture_guidance_and_manual_search(self):
        provider_patches = (
            patch.object(
                climate,
                "get_provinces",
                return_value=[{"code": "11", "name": "Aceh"}],
            ),
            patch.object(
                climate,
                "get_regencies",
                return_value=[{"code": "1101", "name": "Aceh Barat"}],
            ),
            patch.object(climate, "get_districts", return_value=[]),
            patch.object(climate, "get_coordinates", return_value=None),
        )

        with tempfile.TemporaryDirectory() as data_dir:
            with patch.dict(os.environ, {
                "AGROCLIMATE_DATA_DIR": data_dir,
                "AGROCLIMATE_DB_PATH": str(
                    Path(data_dir) / "agroclimate.sqlite3"
                ),
            }):
                with ExitStack() as stack:
                    for provider_patch in provider_patches:
                        stack.enter_context(provider_patch)

                    app = AppTest.from_file(
                        str(Path(__file__).resolve().parents[1] / "app.py"),
                        default_timeout=10,
                    ).run()

                    self.assertFalse(app.exception)
                    next(
                        widget for widget in app.segmented_control
                        if widget.key == "location_search_mode"
                    ).set_value("Input manual").run()
                    next(
                        widget for widget in app.text_input
                        if widget.key == "manual_province"
                    ).set_value("Aceh").run()
                    next(
                        widget for widget in app.text_input
                        if widget.key == "manual_regency"
                    ).set_value("Kabupaten Contoh").run()
                    next(
                        widget for widget in app.button
                        if widget.key == "search_climate_data"
                    ).click().run()
                    self.assertFalse(app.exception)
                    self.assertTrue(any(
                        "Informasi pertanian untuk wilayah ini"
                        in element.value
                        for element in app.markdown
                    ))
                    self.assertTrue(any(
                        "belum terhubung dengan data produksi"
                        in element.value
                        for element in app.info
                    ))

    def test_all_pages_render_with_a_supplied_dataset(self):
        dates = pd.date_range("2023-01-01", periods=365)
        dataset = pd.DataFrame({
            "Tanggal": dates,
            "Tahun": dates.year,
            "Bulan": dates.month,
            "Suhu Rata-rata (°C)": 26.0,
            "Suhu Maksimum (°C)": 30.0,
            "Suhu Minimum (°C)": 22.0,
            "Curah Hujan (mm)": 5.0,
            "Kelembapan (%)": 75.0,
            "Kecepatan Angin (km/jam)": 8.0,
        })
        providers = (
            patch.object(
                climate,
                "get_provinces",
                return_value=[{"code": "11", "name": "Aceh"}],
            ),
            patch.object(
                climate,
                "get_regencies",
                return_value=[{"code": "1101", "name": "Aceh Barat"}],
            ),
            patch.object(
                climate,
                "get_districts",
                return_value=[{"code": "110101", "name": "Arongan Lambalek"}],
            ),
        )

        with (
            tempfile.TemporaryDirectory() as data_dir,
            patch.dict(os.environ, {
                "AGROCLIMATE_DATA_DIR": data_dir,
                "AGROCLIMATE_DB_PATH": str(
                    Path(data_dir) / "agroclimate.sqlite3"
                ),
            }),
            providers[0],
            providers[1],
            providers[2],
        ):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"),
                default_timeout=10,
            )
            app.session_state["data_source"] = "Dataset CSV"
            app.session_state["uploaded_climate_data"] = dataset
            app.run()

            self.assertFalse(app.exception)
            self.assertEqual(self.main_navigation(app).value, "Overview")

            for page in (
                "Climate Monitoring",
                "Climate Analysis",
                "Agriculture Insight",
                "Data Management",
                "About AgroClimate",
            ):
                self.main_navigation(app).set_value(page).run()
                self.assertFalse(app.exception, f"{page} raised an exception")

            self.main_navigation(app).set_value("Data Management").run()
            next(
                widget for widget in app.text_input
                if widget.key == "saved_dataset_name"
            ).set_value("AppTest dataset").run()
            next(
                widget for widget in app.button
                if widget.key == "save_dataset"
            ).click().run()
            self.assertFalse(app.exception, "Saving the current dataset failed")

            next(
                widget for widget in app.selectbox
                if widget.key == "data_source"
            ).set_value("Dataset tersimpan").run()
            self.assertFalse(app.exception, "Loading a saved dataset failed")
            next(
                widget for widget in app.button
                if widget.key == "load_saved_dataset_from_source"
            ).click().run()
            self.assertFalse(app.exception, "Selecting a saved dataset failed")

            self.main_navigation(app).set_value("Data Management").run()
            first_saved = list_datasets()[0]
            second_saved = save_dataset(
                b"date,temperature\n2024-01-01,27\n",
                "AppTest dataset",
                "second.csv",
                row_count=1,
                columns=("date", "temperature"),
            )
            next(
                widget for widget in app.radio
                if widget.key == "saved_dataset_tab"
            ).set_value("Dataset tersimpan").run()
            next(
                widget for widget in app.selectbox
                if widget.key == "saved_dataset_choice"
            ).set_value(second_saved.id).run()
            next(
                widget for widget in app.button
                if widget.key == "delete_saved_dataset"
            ).click().run()
            self.assertFalse(app.exception, "Deleting a saved dataset failed")
            self.assertEqual(list_datasets(), [first_saved])

    def test_api_location_map_and_provider_forecast_render(self):
        dates = pd.date_range("2022-01-01", periods=1460)
        elapsed_years = (
            (dates - dates[0]).days.to_numpy(dtype=float) / 365.25
        )
        day_angle = 2 * np.pi * (dates.day_of_year.to_numpy() - 1) / 365.25
        history = pd.DataFrame({
            "Tanggal": dates,
            "Tahun": dates.year,
            "Bulan": dates.month,
            "Suhu Rata-rata (°C)": (
                24 + 0.2 * elapsed_years + 5 * np.sin(day_angle)
            ),
            "Suhu Maksimum (°C)": 30.0,
            "Suhu Minimum (°C)": 22.0,
            "Curah Hujan (mm)": 5.0,
            "Kelembapan (%)": 75.0,
            "Kecepatan Angin (km/jam)": 8.0,
        })
        forecast = pd.DataFrame({
            "Tanggal": pd.date_range("2026-07-01", periods=7),
            "Suhu Maksimum (°C)": 30.0,
            "Suhu Minimum (°C)": 22.0,
            "Curah Hujan (mm)": 2.0,
            "Kecepatan Angin Maksimum (km/jam)": 12.0,
        })
        provider_patches = (
            patch.object(
                climate,
                "get_provinces",
                return_value=[{"code": "11", "name": "Aceh"}],
            ),
            patch.object(
                climate,
                "get_regencies",
                return_value=[{"code": "1101", "name": "Aceh Barat"}],
            ),
            patch.object(
                climate,
                "get_districts",
                return_value=[{"code": "110101", "name": "Arongan Lambalek"}],
            ),
            patch.object(
                climate,
                "get_coordinates",
                return_value={
                    "latitude": -6.2,
                    "longitude": 106.8,
                    "level": "kecamatan",
                },
            ),
            patch.object(
                climate,
                "get_historical_weather",
                return_value=(history, None),
            ),
            patch.object(
                climate_monitoring,
                "get_weather_forecast",
                return_value=(forecast, None),
            ),
        )

        with tempfile.TemporaryDirectory() as data_dir:
            with patch.dict(os.environ, {
                "AGROCLIMATE_DATA_DIR": data_dir,
                "AGROCLIMATE_DB_PATH": str(
                    Path(data_dir) / "agroclimate.sqlite3"
                ),
            }):
                with ExitStack() as stack:
                    for provider_patch in provider_patches:
                        stack.enter_context(provider_patch)

                    app = AppTest.from_file(
                        str(Path(__file__).resolve().parents[1] / "app.py"),
                        default_timeout=10,
                    ).run()
                    self.assertFalse(
                        app.exception,
                        "API-backed Overview failed",
                    )

                    next(
                        widget for widget in app.selectbox
                        if widget.key == "selected_province"
                    ).set_value({"code": "11", "name": "Aceh"}).run()
                    next(
                        widget for widget in app.selectbox
                        if widget.key == "selected_regency"
                    ).set_value(
                        {"code": "1101", "name": "Aceh Barat"}
                    ).run()
                    next(
                        widget for widget in app.button
                        if widget.key == "search_climate_data"
                    ).click().run()
                    self.assertFalse(
                        app.exception,
                        "Explicit API location search failed",
                    )

                    self.main_navigation(app).set_value("Climate Analysis").run()
                    self.assertFalse(
                        app.exception,
                        "Seasonal projection view failed",
                    )

                    self.main_navigation(app).set_value("Climate Monitoring").run()
                    self.assertFalse(app.exception, "Forecast view failed")
                    self.assertGreaterEqual(len(app.dataframe), 2)


    def test_partial_variable_dataset_renders_overview_and_live_forecast(self):
        """Datasets without every climate column must still render.

        This also exercises the real page-level forecast wrapper instead of
        patching it away, so a self-referential wrapper would recurse.
        """
        dates = pd.date_range("2024-01-01", periods=400)
        history = pd.DataFrame({
            "Tanggal": dates,
            "Tahun": dates.year,
            "Bulan": dates.month,
            "Suhu Rata-rata (°C)": 26.0,
            "Curah Hujan (mm)": 5.0,
        })
        forecast = pd.DataFrame({
            "Tanggal": pd.date_range("2026-07-01", periods=7),
            "Suhu Maksimum (°C)": 30.0,
            "Suhu Minimum (°C)": 22.0,
            "Curah Hujan (mm)": 2.0,
            "Kecepatan Angin Maksimum (km/jam)": 12.0,
        })
        provider_patches = (
            patch.object(
                climate,
                "get_provinces",
                return_value=[{"code": "11", "name": "Aceh"}],
            ),
            patch.object(
                climate,
                "get_regencies",
                return_value=[{"code": "1101", "name": "Aceh Barat"}],
            ),
            patch.object(climate, "get_districts", return_value=[]),
            patch.object(
                climate,
                "get_coordinates",
                return_value={
                    "latitude": -6.2,
                    "longitude": 106.8,
                    "level": "kabupaten/kota",
                },
            ),
            patch.object(
                climate,
                "get_historical_weather",
                return_value=(history, None),
            ),
            patch.object(
                climate_monitoring,
                "fetch_weather_forecast",
                return_value=(forecast, None),
            ),
        )

        with tempfile.TemporaryDirectory() as data_dir:
            with patch.dict(os.environ, {
                "AGROCLIMATE_DATA_DIR": data_dir,
                "AGROCLIMATE_DB_PATH": str(
                    Path(data_dir) / "agroclimate.sqlite3"
                ),
            }):
                with ExitStack() as stack:
                    for provider_patch in provider_patches:
                        stack.enter_context(provider_patch)

                    app = AppTest.from_file(
                        str(Path(__file__).resolve().parents[1] / "app.py"),
                        default_timeout=10,
                    ).run()

                    next(
                        widget for widget in app.selectbox
                        if widget.key == "selected_province"
                    ).set_value({"code": "11", "name": "Aceh"}).run()
                    next(
                        widget for widget in app.selectbox
                        if widget.key == "selected_regency"
                    ).set_value(
                        {"code": "1101", "name": "Aceh Barat"}
                    ).run()
                    next(
                        widget for widget in app.button
                        if widget.key == "search_climate_data"
                    ).click().run()
                    self.assertFalse(
                        app.exception,
                        "Overview failed on a partial-variable dataset",
                    )

                    self.main_navigation(app).set_value(
                        "Climate Monitoring"
                    ).run()
                    self.assertFalse(
                        app.exception,
                        "Climate Monitoring failed on the live forecast path",
                    )

    def test_duplicate_alias_columns_do_not_break_preprocessing(self):
        dataset = io.BytesIO(
            b"date,tanggal,temp,rainfall\n"
            b"2024-01-01,2024-01-01,25,3\n"
            b"2024-01-02,2024-01-02,26,4\n"
        )
        dataset.name = "duplicate-aliases.csv"

        frame, error = climate.preprocess_csv(dataset)

        self.assertIsNone(error)
        self.assertIsNotNone(frame)
        self.assertEqual(
            list(frame.columns).count("Tanggal"),
            1,
            "Aliased columns must not collide into duplicate names",
        )
        self.assertIn("Suhu Rata-rata (°C)", frame.columns)
        self.assertIn("Curah Hujan (mm)", frame.columns)


if __name__ == "__main__":
    unittest.main()
