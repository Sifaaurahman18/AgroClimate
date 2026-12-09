import unittest

import pandas as pd

from services.reporting import build_html_report


class AnalysisReportTests(unittest.TestCase):
    def test_report_summarizes_real_dataset_and_escapes_labels(self):
        frame = pd.DataFrame({
            "Tanggal": pd.to_datetime(["2024-01-01", "2024-01-02"]),
            "Suhu Rata-rata (°C)": [20.0, 22.0],
            "Curah Hujan (mm)": [1.0, 3.0],
        })

        report = build_html_report(
            frame,
            '<img src=x onerror="alert(1)">',
            "Dataset CSV",
        )

        self.assertIn("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", report)
        self.assertNotIn('<img src=x onerror="alert(1)">', report)
        self.assertIn("2024-01-01 hingga 2024-01-02", report)
        self.assertIn("Suhu Rata-rata (°C)", report)
        self.assertIn("4.00", report)
        self.assertIn("bukan prakiraan", report)

    def test_report_rejects_empty_or_undated_data(self):
        with self.assertRaisesRegex(ValueError, "non-empty dataset"):
            build_html_report(pd.DataFrame(), "Test", "CSV")

        with self.assertRaisesRegex(ValueError, "valid dates"):
            build_html_report(
                pd.DataFrame({"Tanggal": ["not-a-date"]}),
                "Test",
                "CSV",
            )


if __name__ == "__main__":
    unittest.main()
