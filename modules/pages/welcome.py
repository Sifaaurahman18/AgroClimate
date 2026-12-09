from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import streamlit as st


BASE_DIR = Path(__file__).resolve().parents[2]
FIELD_IMAGE = BASE_DIR / "assets" / "agriculture-overview.jpg"


def render(on_start: Callable[[], None]) -> None:
    with st.container(key="welcome_hero"):
        intro, image = st.columns([1.15, 0.85], vertical_alignment="center")

    with intro:
        st.caption(":material/eco:  CLIMATE DATA & AGRICULTURE")
        st.title("Kenali iklimnya. Rencanakan pertaniannya.")
        st.write(
            "AgroClimate membantu Anda membaca kondisi cuaca, memahami "
            "pola iklim, dan melihat konteksnya untuk pertanian."
        )
        st.button(
            "Atur lokasi pemantauan",
            icon=":material/tune:",
            type="primary",
            on_click=on_start,
            key="open_location_settings",
        )
        st.caption(
            "Pilih wilayah dan sumber data di panel kiri, lalu mulai pencarian."
        )

    with image:
        st.image(
            str(FIELD_IMAGE),
            alt="Ragam tanaman pertanian yang tumbuh subur",
        )
        st.caption("Lanskap komoditas pertanian")

    st.markdown("### Satu ruang untuk memahami iklim dan pertanian")

    features = [
        (
            "cloud",
            "Pantau kondisi iklim",
            "Lihat suhu, curah hujan, kelembapan, dan angin untuk wilayah pilihan.",
        ),
        (
            "query_stats",
            "Baca pola dan tren",
            "Bandingkan data harian, pola bulanan, serta ringkasan statistik.",
        ),
        (
            "psychiatry",
            "Hubungkan dengan komoditas",
            "Gunakan rentang acuan iklim sebagai konteks awal perencanaan.",
        ),
    ]

    feature_columns = st.columns(3)
    for column, (icon, title, description) in zip(feature_columns, features):
        with column:
            with st.container(border=True):
                st.markdown(f":material/{icon}:  **{title}**")
                st.caption(description)

    st.markdown("### Sumber data")
    source_columns = st.columns(3)
    sources = [
        ("location_on", "Wilayah", "Seluruh Indonesia"),
        ("partly_cloudy_day", "Cuaca", "Open-Meteo & NASA POWER"),
        ("calendar_month", "Periode API", "5 tahun terakhir"),
    ]
    for column, (icon, label, value) in zip(source_columns, sources):
        with column:
            with st.container(border=True):
                st.caption(f":material/{icon}:  {label}")
                st.markdown(f"**{value}**")

    st.caption(
        "Data cuaca berasal dari Open-Meteo dan satelit NASA POWER; "
        "dataset milik pengguna juga dapat digunakan."
    )
