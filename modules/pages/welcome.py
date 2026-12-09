from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import streamlit as st

from utils.ui import steps_card, tile_grid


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

    st.markdown("### Mulai dalam 3 langkah")
    steps_card([
        ("Pilih wilayah", "Provinsi hingga kecamatan"),
        ("Pilih sumber data", "Open-Meteo, NASA POWER, atau CSV"),
        ("Cari data iklim", "Lihat hasilnya seketika"),
    ])

    st.markdown("### Satu ruang untuk memahami iklim dan pertanian")
    tile_grid([
        {
            "icon": "cloud", "tone": "green",
            "title": "Pantau kondisi iklim",
            "note": "Suhu, curah hujan, kelembapan, dan angin untuk wilayah pilihan.",
        },
        {
            "icon": "chart", "tone": "mint",
            "title": "Baca pola dan tren",
            "note": "Data harian, pola bulanan, dan ringkasan statistik.",
        },
        {
            "icon": "leaf", "tone": "lime",
            "title": "Hubungkan dengan komoditas",
            "note": "Rentang acuan iklim sebagai konteks awal perencanaan.",
        },
    ])

    st.markdown("### Sumber data")
    tile_grid([
        {"icon": "pin", "tone": "sky", "title": "Seluruh Indonesia", "note": "Wilayah"},
        {"icon": "sun", "tone": "sand", "title": "Open-Meteo", "note": "Cuaca"},
        {"icon": "globe", "tone": "green", "title": "NASA POWER", "note": "Data satelit"},
        {"icon": "calendar", "tone": "lime", "title": "5 tahun terakhir", "note": "Periode API"},
    ])

    st.caption(
        "Data cuaca berasal dari Open-Meteo dan satelit NASA POWER; "
        "dataset milik pengguna juga dapat digunakan."
    )
