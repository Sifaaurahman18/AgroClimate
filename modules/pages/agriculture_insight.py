from __future__ import annotations

import plotly.express as px
import streamlit as st

from modules.page_context import PageContext
from services.climate import (
    CHART_LAYOUT,
    CROP_GUIDES,
    crop_screening,
)
from utils.ui import metric_card, show_page_heading, show_status



def render(context: PageContext) -> None:
    df = context.df
    selected_crop = context.selected_crop

    show_page_heading(
        "Agriculture Insight",
        "Penyaringan awal kondisi iklim terhadap rentang acuan umum komoditas pertanian."
    )

    st.markdown("### Selected Commodity")

    guide = CROP_GUIDES[selected_crop]

    st.markdown(
        f"""
        <div class="info-card">
            <div class="eyebrow">COMMODITY PROFILE</div>
            <h2>{selected_crop}</h2>
            <p>{guide['description']}</p>
            <p>
            <b>Rentang suhu acuan:</b>
            {guide['temperature'][0]}–{guide['temperature'][1]} °C
            </p>
            <p>
            <b>Rentang curah hujan acuan:</b>
            {guide['rainfall'][0]}–{guide['rainfall'][1]} mm/tahun
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    result = crop_screening(df)

    if result.empty:

        show_status(
            "Data belum mencukupi. Dibutuhkan suhu, curah hujan, "
            "dan satu tahun kalender lengkap.",
            "warning"
        )

    else:

        selected = result[
            result["Komoditas"] == selected_crop
        ].iloc[0]

        st.markdown("### Climate Screening Result")

        c1, c2 = st.columns(2)

        with c1:
            metric_card(
                "SKOR PENYARINGAN",
                f"{selected['Skor penyaringan (%)']:.1f}%",
                "Skor kedekatan terhadap rentang acuan"
            )

        with c2:
            metric_card(
                "KATEGORI",
                selected["Kategori"],
                "Bukan probabilitas keberhasilan panen"
            )

        st.markdown(
            f"""
            <div class="insight">
                <b>Interpretasi hasil</b>
                <p>
                Komoditas {selected_crop} memperoleh skor penyaringan
                {selected['Skor penyaringan (%)']:.1f}% berdasarkan
                suhu rata-rata dan curah hujan tahunan.
                </p>
                <p>
                Hasil ini hanya menunjukkan kedekatan dua variabel iklim
                dengan rentang acuan umum. Penilaian akhir membutuhkan
                informasi tanah, elevasi, drainase, varietas, dan
                kondisi pengelolaan pertanian.
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )

        st.markdown("### Commodity Comparison")

        st.dataframe(
            result[
                [
                    "Komoditas",
                    "Skor penyaringan (%)",
                    "Kategori",
                    "Keterangan"
                ]
            ],
            alt="Climate screening scores and reference ranges for each crop",
            hide_index=True
        )

        fig = px.bar(
            result,
            x="Komoditas",
            y="Skor penyaringan (%)",
            color="Skor penyaringan (%)",
            color_continuous_scale="Greens",
            title="Perbandingan Skor Penyaringan Komoditas"
        )

        fig.update_layout(
            **CHART_LAYOUT,
            xaxis_title="Komoditas",
            yaxis_title="Skor (%)"
        )

        st.plotly_chart(
            fig,
            width="stretch",
            alt="Comparison of climate screening scores across crops"
        )

    st.markdown("### Climate Risk Indicators")

    if "Curah Hujan (mm)" in df.columns:

        monthly_rain = (
            df.groupby(["Tahun", "Bulan"])["Curah Hujan (mm)"]
            .sum()
        )

        if not monthly_rain.empty:

            driest = monthly_rain.nsmallest(3)

            st.write("**Tiga bulan dengan curah hujan terendah dalam dataset:**")

            for (year, month), value in driest.items():
                st.write(
                    f"- {year}, bulan {month}: {value:.1f} mm"
                )

            st.caption(
                "Bulan dengan hujan rendah merupakan indikator awal "
                "untuk pemeriksaan risiko kekeringan, bukan deklarasi "
                "kekeringan meteorologis."
            )

        heavy_rain_days = int(
            (df["Curah Hujan (mm)"] >= 50).sum()
        )

        st.write(
            f"Hari dengan hujan ≥ 50 mm: **{heavy_rain_days} hari**"
        )

        st.caption(
            "Ambang 50 mm digunakan sebagai penanda hujan harian tinggi "
            "untuk pemeriksaan awal, bukan peringatan resmi."
        )

    else:
        st.info("Data curah hujan tidak tersedia.")
