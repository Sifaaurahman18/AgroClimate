from __future__ import annotations

from datetime import datetime, timezone
import html

import pandas as pd


CLIMATE_VARIABLES = (
    "Suhu Rata-rata (°C)",
    "Suhu Maksimum (°C)",
    "Suhu Minimum (°C)",
    "Curah Hujan (mm)",
    "Kelembapan (%)",
    "Kecepatan Angin (km/jam)",
)


def build_html_report(
    df: pd.DataFrame,
    location_label: str,
    data_source: str,
) -> str:
    if df.empty or "Tanggal" not in df.columns:
        raise ValueError("A non-empty dataset with dates is required.")

    dates = pd.to_datetime(df["Tanggal"], errors="coerce").dropna()
    if dates.empty:
        raise ValueError("The dataset does not contain valid dates.")

    summaries = []
    for column in CLIMATE_VARIABLES:
        if column not in df.columns:
            continue
        values = pd.to_numeric(df[column], errors="coerce").dropna()
        summary = {
            "Variabel": column,
            "Valid": len(values),
            "Kosong": len(df) - len(values),
            "Rata-rata": f"{values.mean():.2f}" if not values.empty else "N/A",
            "Minimum": f"{values.min():.2f}" if not values.empty else "N/A",
            "Maksimum": f"{values.max():.2f}" if not values.empty else "N/A",
        }
        if column == "Curah Hujan (mm)":
            summary["Total"] = (
                f"{values.sum():.2f}" if not values.empty else "N/A"
            )
        summaries.append(summary)

    summary_table = pd.DataFrame(summaries).to_html(
        index=False,
        border=0,
        classes="summary",
        escape=True,
    )
    location = html.escape(location_label)
    source = html.escape(data_source)
    start = dates.min().date().isoformat()
    end = dates.max().date().isoformat()
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return f"""<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AgroClimate analysis report</title>
  <style>
    body {{ color: #1D2A22; background: #F4F7F2; font: 16px/1.55 sans-serif;
           margin: 0; padding: 2rem; }}
    main {{ background: white; border: 1px solid #DCE6DC; border-radius: 12px;
            margin: 0 auto; max-width: 1000px; padding: 2rem; }}
    h1, h2 {{ color: #18543A; }}
    .metadata {{ color: #46564B; display: grid; gap: .5rem; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border-bottom: 1px solid #DCE6DC; padding: .65rem;
              text-align: left; }}
    th {{ background: #EAF1E9; }}
    .note {{ background: #F4F7F2; border-left: 4px solid #246B4B;
             padding: .8rem 1rem; }}
    @media (max-width: 640px) {{
      body {{ padding: .75rem; }}
      main {{ padding: 1rem; overflow-x: auto; }}
    }}
  </style>
</head>
<body>
  <main>
    <h1>AgroClimate analysis report</h1>
    <div class="metadata">
      <div><strong>Lokasi:</strong> {location}</div>
      <div><strong>Sumber data:</strong> {source}</div>
      <div><strong>Periode:</strong> {start} hingga {end}</div>
      <div><strong>Jumlah catatan:</strong> {len(df):,}</div>
      <div><strong>Dibuat:</strong> {generated}</div>
    </div>
    <h2>Ringkasan variabel iklim</h2>
    {summary_table}
    <p class="note">
      Ringkasan ini menggambarkan dataset yang dipilih, bukan prakiraan.
      Penyaringan komoditas AgroClimate adalah pemeriksaan awal dan bukan
      rekomendasi agronomi resmi atau jaminan hasil panen.
    </p>
  </main>
</body>
</html>"""
