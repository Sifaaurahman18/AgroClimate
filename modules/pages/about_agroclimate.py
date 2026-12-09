from __future__ import annotations

import streamlit as st

from utils.ui import show_page_heading



def render() -> None:

    show_page_heading(
        "About AgroClimate",
        "Mengenal tujuan, pendekatan, sumber data, dan keterbatasan platform."
    )

    st.markdown("""
    <div class="hero">
        <div class="eyebrow">OUR PURPOSE</div>
        <h1>Climate Intelligence<br>for Agriculture.</h1>
        <p>
        AgroClimate dikembangkan sebagai platform informasi dan analisis
        iklim yang membantu pengguna memahami hubungan kondisi lingkungan
        dengan kebutuhan perencanaan pertanian.
        </p>
    </div>
    """, unsafe_allow_html=True)

    about_cols = st.columns(3)

    about_items = [
        (
            "01",
            "Climate Understanding",
            "Menyajikan data suhu, curah hujan, kelembapan, dan angin."
        ),
        (
            "02",
            "Scientific Analysis",
            "Menyediakan statistik, tren, korelasi, dan pemeriksaan anomali."
        ),
        (
            "03",
            "Agricultural Support",
            "Menyediakan penyaringan awal kondisi iklim untuk komoditas."
        )
    ]

    for col, item in zip(about_cols, about_items):
        with col:
            st.markdown(
                f"""
                <div class="info-card">
                    <div class="eyebrow">{item[0]}</div>
                    <h4>{item[1]}</h4>
                    <p>{item[2]}</p>
                </div>
                """,
                unsafe_allow_html=True
            )

    st.markdown("### Data Sources")

    st.markdown("""
    **Open-Meteo Historical Weather API**

    Digunakan untuk mengambil data historis harian. Data dapat berupa
    hasil pemodelan atau reanalisis, bukan pengukuran langsung dari
    stasiun cuaca pada setiap kecamatan. [Dokumentasi historis](https://open-meteo.com/en/docs/historical-weather-api).

    **Open-Meteo Forecast API**

    Menyediakan prakiraan model cuaca tujuh hari untuk lokasi yang berhasil
    digeocode. Prakiraan adalah keluaran model penyedia, bukan prediksi ML
    AgroClimate atau prakiraan hasil panen. [Dokumentasi forecast](https://open-meteo.com/en/docs).

    **Open-Meteo Geocoding API**

    Digunakan untuk mendapatkan titik koordinat. Hasilnya merupakan titik
    perkiraan, bukan batas resmi administrasi. [Dokumentasi geocoding](https://open-meteo.com/en/docs/geocoding-api).

    **Emsifa Indonesia Region API**

    Digunakan untuk mendapatkan daftar administratif provinsi,
    kabupaten/kota, dan kecamatan.

    **User CSV Dataset**

    Pengguna dapat mengimpor dataset pengamatan sendiri selama
    memenuhi format validasi.
    """)

    st.markdown("### Technology Stack")

    tech_cols = st.columns(4)

    for col, name in zip(
        tech_cols,
        ["Python", "Streamlit", "Pandas & NumPy", "Plotly"]
    ):
        with col:
            st.markdown(
                f"""
                <div class="info-card">
                    <h4>{name}</h4>
                    <p>Teknologi pengembangan AgroClimate.</p>
                </div>
                """,
                unsafe_allow_html=True
            )

    st.markdown("### Scientific Limitations")

    st.warning("""
    - Koordinat hasil geocoding tidak selalu tepat pada batas kecamatan.
    - Data historis API tidak otomatis mewakili pengukuran stasiun lokal.
    - Tren lima tahun tidak cukup untuk menyimpulkan perubahan iklim jangka panjang.
    - Penyaringan komoditas hanya memakai suhu dan curah hujan.
    - Skor komoditas bukan probabilitas hasil panen.
    - Rentang penyaringan komoditas bersifat umum dan bukan acuan resmi varietas atau wilayah.
    - Proyeksi regresi musiman memerlukan minimal 1.000 catatan harian dan hanya ditampilkan jika mengungguli baseline pada pengujian kronologis.
    - Proyeksi regresi bukan prakiraan cuaca; prakiraan tujuh hari berasal dari Open-Meteo.
    - AgroClimate belum menyediakan model ML non-linear terlatih atau prediksi hasil panen.
    """)
