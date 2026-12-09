from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import streamlit as st

from modules.page_context import PageContext
from services.climate import (
    crop_screening,
    make_monthly_rain_chart,
    make_time_chart,
)
from utils.ui import tile_grid

FIELD_IMAGE = Path(__file__).resolve().parents[2] / "assets" / "agriculture-overview.jpg"


def render(context: PageContext) -> None:
    df = context.df
    year_df = context.year_df
    first_date = context.first_date
    last_date = context.last_date
    analysis_year = context.analysis_year
    data_source = context.data_source
    location_label_html = html.escape(context.location_label)
    latitude = context.latitude
    longitude = context.longitude
    coordinate_level = context.coordinate_level

    with st.container(key="overview_hero"):
        hero_text, hero_image = st.columns([1.3, 0.7], vertical_alignment="center")

        with hero_text:
            st.markdown(
                f"""<div class="eyebrow">RINGKASAN IKLIM</div>
<h1 class="banner-title">Halo! Ini kondisi iklim {location_label_html}.</h1>
<p class="banner-text">Data {first_date} sampai {last_date} &middot; {len(df):,} hari pengamatan &middot; sumber {html.escape(data_source)}.</p>""",
                unsafe_allow_html=True,
            )

        with hero_image:
            st.image(
                str(FIELD_IMAGE),
                alt="Ragam tanaman pertanian yang tumbuh subur",
            )

    st.markdown("### Jelajahi fitur AgroClimate")
    tile_grid([
        {
            "icon": "cloud", "tone": "green",
            "title": "Climate Monitoring",
            "note": "Pantau suhu, hujan, kelembapan, dan angin.",
        },
        {
            "icon": "chart", "tone": "mint",
            "title": "Climate Analysis",
            "note": "Tren, pola bulanan, statistik, dan korelasi.",
        },
        {
            "icon": "leaf", "tone": "lime",
            "title": "Agriculture Insight",
            "note": "Bandingkan iklim dengan rentang acuan komoditas.",
        },
        {
            "icon": "database", "tone": "sand",
            "title": "Data Management",
            "note": "Validasi, bersihkan, dan unduh dataset.",
        },
    ])

    st.write("")

    st.markdown("### Climate Overview")

    if "Curah Hujan (mm)" in year_df:
        rainfall = year_df["Curah Hujan (mm)"].sum()
        rainy_days = int(
            (year_df["Curah Hujan (mm)"] >= 1).sum()
        )
        rain_text = f"{rainfall:,.1f} mm"
        rain_note = f"{rainy_days} hari hujan ≥ 1 mm"
    else:
        rain_text = "N/A"
        rain_note = "Data curah hujan tidak tersedia"

    if "Suhu Rata-rata (°C)" in year_df:
        temperature = year_df["Suhu Rata-rata (°C)"].mean()
        temp_text = f"{temperature:.1f} °C"
        temp_note = "Rata-rata data harian"
    else:
        temp_text = "N/A"
        temp_note = "Data suhu tidak tersedia"

    if "Kelembapan (%)" in year_df:
        humidity = year_df["Kelembapan (%)"].mean()
        humidity_text = f"{humidity:.1f}%"
        humidity_note = "Rata-rata kelembapan"
    else:
        humidity_text = "N/A"
        humidity_note = "Data kelembapan tidak tersedia"

    if "Kecepatan Angin (km/jam)" in year_df:
        wind = year_df["Kecepatan Angin (km/jam)"].mean()
        wind_text = f"{wind:.1f}"
        wind_note = "Rata-rata km/jam"
    else:
        wind_text = "N/A"
        wind_note = "Data angin tidak tersedia"

    tile_grid([
        {"icon": "drop", "tone": "sky", "label": "TOTAL CURAH HUJAN",
         "value": rain_text, "note": rain_note},
        {"icon": "sun", "tone": "sand", "label": "SUHU RATA-RATA",
         "value": temp_text, "note": temp_note},
        {"icon": "cloud", "tone": "mint", "label": "KELEMBAPAN RATA-RATA",
         "value": humidity_text, "note": humidity_note},
        {"icon": "wind", "tone": "lime", "label": "KECEPATAN ANGIN",
         "value": wind_text, "note": wind_note},
    ])

    st.caption(
        f"Statistik menggunakan data tahun {analysis_year}. "
        "Jika tahun tersebut belum lengkap, hasil bukan total tahunan penuh."
    )

    st.write("")

    st.markdown("### Data availability and completeness")
    completeness_indicators = [
        column for column in [
            "Suhu Rata-rata (°C)",
            "Suhu Maksimum (°C)",
            "Suhu Minimum (°C)",
            "Curah Hujan (mm)",
            "Kelembapan (%)",
            "Kecepatan Angin (km/jam)",
        ] if column in df.columns
    ]

    completeness = pd.DataFrame({
        "indikator": completeness_indicators,
        "catatan_valid": [
            int(df[column].notna().sum())
            for column in completeness_indicators
        ],
        "persentase_kelengkapan": [
            round((df[column].notna().mean() * 100), 1)
            for column in completeness_indicators
        ],
    })

    if not completeness.empty:
        st.dataframe(
            completeness,
            hide_index=True,
            alt=f"Data completeness table for {context.location_label} and the selected indicators",
        )
    else:
        st.info("Tidak ada indikator iklim yang tersedia pada dataset saat ini.")

    st.write("")

    st.markdown("### Geocoded monitoring point")
    if latitude is not None and longitude is not None:
        st.map(
            pd.DataFrame({
                "latitude": [latitude],
                "longitude": [longitude],
            }),
            latitude="latitude",
            longitude="longitude",
            zoom=9,
            height=280,
            alt=f"Map of the geocoded monitoring point for {context.location_label}",
        )
        st.caption(
            f"Approximate Open-Meteo geocoding result at "
            f"{coordinate_level or 'unknown'} resolution. "
            "This point is not an official administrative boundary."
        )
    else:
        st.info(
            "Peta tidak tersedia untuk dataset CSV karena koordinat lokasi "
            "tidak diinferensikan."
        )

    left, right = st.columns([1.45, 1])

    with left:
        st.markdown("### Monthly Rainfall Pattern")

        if "Curah Hujan (mm)" in df:
            st.plotly_chart(
                make_monthly_rain_chart(year_df),
                width="stretch",
                alt="Monthly rainfall totals for the selected year"
            )
        else:
            st.info("Variabel curah hujan tidak tersedia.")

    with right:
        st.markdown("### Monitoring Information")

        st.markdown(
            f"""
            <div class="info-card">
                <div class="eyebrow">SELECTED LOCATION</div>
                <h4>{location_label_html}</h4>
                <p><b>Periode data</b><br>{first_date} — {last_date}</p>
                <p><b>Jumlah pengamatan</b><br>{len(df):,} hari</p>
                <p><b>Tahun statistik</b><br>{analysis_year}</p>
                <p><b>Sumber data</b><br>{data_source}</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    st.write("")

    st.markdown("### Temperature Trend")

    if "Suhu Rata-rata (°C)" in df:
        st.plotly_chart(
            make_time_chart(
                year_df,
                "Suhu Rata-rata (°C)",
                "Perubahan Suhu Rata-rata",
                "Suhu (°C)",
                "#C27B69"
            ),
            width="stretch",
            alt="Daily average temperature trend for the selected year"
        )
    else:
        st.info("Data suhu tidak tersedia.")

    st.markdown("### Agriculture Summary")

    crop_result = crop_screening(df)

    if not crop_result.empty:

        st.markdown(
            """
            <div class="insight">
                <b>Informasi kesesuaian iklim awal</b>
                <p>
                Sistem membandingkan rata-rata suhu dan total curah hujan
                tahun kalender lengkap dengan rentang acuan umum komoditas.
                Hasil ini merupakan penyaringan awal, bukan kepastian
                kesesuaian lahan atau produktivitas.
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )

        st.dataframe(
            crop_result[
                [
                    "Komoditas",
                    "Skor penyaringan (%)",
                    "Kategori"
                ]
            ],
            alt="Crop climate screening scores and categories",
            hide_index=True
        )

    else:
        st.info(
            "Analisis komoditas membutuhkan data suhu dan curah hujan "
            "serta minimal satu tahun kalender lengkap."
        )
