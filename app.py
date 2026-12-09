
from __future__ import annotations

import hashlib
import html
import io
from pathlib import Path
import pandas as pd
import streamlit as st
from modules.pages import PageContext, render_page
from modules.pages import welcome
from services.climate import (
    CROP_GUIDES,
    clean_code,
    clean_name,
    get_coordinates,
    get_districts,
    get_historical_weather,
    get_nasa_power_weather,
    get_provinces,
    get_regencies,
    preprocess_csv,
)
from services.database import (
    DATA_LIBRARY_ENABLED,
    DatasetRecord,
    list_datasets,
    load_dataset_bytes,
)
from utils.ui import show_page_heading, show_status

# =========================================================
# AGROCLIMATE | CLIMATE INTELLIGENCE FOR AGRICULTURE
# =========================================================

API_SOURCES = ("Open-Meteo API", "NASA POWER (satelit)")

BASE_DIR = Path(__file__).resolve().parent
ASSET_DIR = BASE_DIR / "assets"
LOGO = ASSET_DIR / "agroclimate-logo.jpg"


def _open_location_settings() -> None:
    st.session_state["location_settings_open"] = True
    st.session_state["close_sidebar_on_mobile"] = False


def _close_sidebar_on_mobile() -> None:
    """Tutup sidebar otomatis di layar HP agar hasil pencarian terlihat."""
    script = """
    <script>
    (function () {
        if (window.innerWidth > 768) { return; }
        var tries = 0;
        var timer = setInterval(function () {
            var holder = document.querySelector(
                '[data-testid="stSidebarCollapseButton"]'
            );
            var button = holder && (holder.querySelector("button") || holder);
            tries += 1;
            if (button) {
                button.click();
                clearInterval(timer);
            } else if (tries > 20) {
                clearInterval(timer);
            }
        }, 100);
    })();
    </script>
    """
    try:
        st.html(script, unsafe_allow_javascript=True)
    except TypeError:
        # Versi Streamlit lama tanpa dukungan JavaScript di st.html.
        pass


def _load_sidebar_dataset(saved_records: list[DatasetRecord]) -> None:
    selected_id = st.session_state["selected_saved_dataset"]
    selected_record = next(
        record for record in saved_records
        if record.id == selected_id
    )
    payload = load_dataset_bytes(selected_record.id)
    loaded, error = preprocess_csv(io.BytesIO(payload))
    if error:
        st.session_state["saved_dataset_load_error"] = error
        return
    st.session_state["uploaded_climate_data"] = loaded
    st.session_state["data_source"] = "Dataset CSV"
    st.session_state["saved_dataset_load_message"] = (
        f"Dataset '{selected_record.display_name}' berhasil dimuat."
    )


st.set_page_config(
    page_title="AgroClimate | Climate Intelligence",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =========================================================
# DESIGN SYSTEM
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:wght@400&display=swap');

:root {
    --bg: #F4F7F2;
    --white: #FFFFFF;
    --green: #246B4B;
    --green-dark: #18543A;
    --green-soft: #E8F2EA;
    --ink: #1D2A22;
    --text: #35463A;
    --muted: #5B6B60;
    --border: #DCE6DC;
    --earth: #B27E50;
}

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif !important;
}

.stApp {
    background: var(--bg);
    color: var(--ink);
}

[data-testid="stAppViewContainer"],
[data-testid="stMain"] {
    background: var(--bg) !important;
}

.block-container {
    max-width: 1500px;
    padding: 1.6rem 2rem 2.5rem;
}

h1, h2, h3, h4, h5, h6 {
    color: var(--ink) !important;
    font-weight: 800 !important;
}

p, li, label {
    color: var(--text);
}

[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p {
    color: var(--muted) !important;
}

[data-testid="stSidebar"] {
    background: #FFFFFF !important;
    border-right: 1px solid var(--border);
}

[data-testid="stSidebar"] * {
    color: var(--ink);
}

[data-testid="stSidebar"] details {
    border: 1px solid var(--border);
    border-radius: 10px;
    background: white;
}

[data-testid="stSidebar"] details > summary {
    background: #246B4B;
    color: white !important;
    border-radius: 9px;
    font-weight: 800;
    padding: 9px 10px;
}

/* Pertahankan warna hijau di semua kondisi (hover, klik, fokus, terbuka) */
[data-testid="stSidebar"] details > summary,
[data-testid="stSidebar"] details > summary:focus,
[data-testid="stSidebar"] details > summary:focus-visible,
[data-testid="stSidebar"] details > summary:active,
[data-testid="stSidebar"] details[open] > summary {
    background: #246B4B !important;
    background-color: #246B4B !important;
}

[data-testid="stSidebar"] details > summary:hover {
    background: #18543A !important;
    background-color: #18543A !important;
}

[data-testid="stSidebar"] details > summary,
[data-testid="stSidebar"] details > summary *,
[data-testid="stSidebar"] details > summary p,
[data-testid="stSidebar"] details > summary span,
[data-testid="stSidebar"] details > summary [data-testid="stMarkdownContainer"],
[data-testid="stSidebar"] details > summary [data-testid="stMarkdownContainer"] p {
    color: white !important;
    -webkit-text-fill-color: white !important;
}

[data-testid="stSidebar"] label p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
    color: var(--ink) !important;
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] p {
    color: var(--ink) !important;
}

.brand {
    font-size: 26px;
    font-weight: 800;
    color: var(--ink);
    letter-spacing: -1px;
}

.brand span {
    color: var(--green);
}

.eyebrow {
    color: var(--green) !important;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1.6px;
    text-transform: uppercase;
}

.hero {
    background: linear-gradient(118deg, #E6F1E8 0%, #F8F5EC 100%);
    border: 1px solid #D7E5D8;
    border-radius: 22px;
    padding: 34px;
    margin: 8px 0 25px;
}

.hero h1 {
    font-size: clamp(28px, 4vw, 43px);
    line-height: 1.15;
    letter-spacing: -1.4px;
    margin: 10px 0;
}

.hero p {
    color: #435347 !important;
    max-width: 720px;
    line-height: 1.8;
    font-size: 15px;
}

.page-title {
    font-size: 32px;
    font-weight: 800;
    letter-spacing: -1px;
    color: var(--ink);
}

.page-description {
    color: var(--muted);
    font-size: 14px;
    line-height: 1.7;
    margin-bottom: 23px;
}

.section-title {
    font-size: 19px;
    font-weight: 800;
    color: var(--ink);
}

.section-description {
    color: var(--muted);
    font-size: 13px;
    margin: 4px 0 15px;
}

.metric-card {
    background: white;
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 20px;
    min-height: 143px;
    box-shadow: 0 8px 24px rgba(29, 42, 34, .035);
}

.metric-label {
    color: #45564A;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: .5px;
}

.metric-value {
    color: var(--ink);
    font-size: 29px;
    font-weight: 800;
    margin: 12px 0 5px;
}

.metric-note {
    color: var(--muted);
    font-size: 12px;
}

.info-card {
    background: white;
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 19px;
    height: 100%;
    box-shadow: 0 8px 24px rgba(29, 42, 34, .035);
    transition: transform 160ms ease, box-shadow 160ms ease;
}

.info-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 12px 28px rgba(29, 42, 34, .08);
}

.info-card h4 {
    font-size: 16px;
    margin: 9px 0;
}

.info-card p {
    color: #4C5B50;
    font-size: 13px;
    line-height: 1.7;
}

.insight {
    background: #EAF2E8;
    border: 1px solid #D2E2CF;
    border-radius: 16px;
    padding: 19px;
    margin: 10px 0;
}

.insight p, .insight li {
    color: #304435 !important;
    font-size: 13px;
    line-height: 1.8;
}

.status-box {
    border-radius: 12px;
    padding: 14px 17px;
    margin: 12px 0;
}

.status-success {
    background: #E7F3E9;
    border: 1px solid #BBD9C1;
}

.status-warning {
    background: #FFF4DE;
    border: 1px solid #EAD5A8;
}

.status-error {
    background: #FBE9E7;
    border: 1px solid #E8C0BB;
}

.stSelectbox div[data-baseweb="select"],
.stMultiSelect div[data-baseweb="select"] {
    background: white !important;
    border-color: #B9C8BA !important;
    border-radius: 10px !important;
}

.stSelectbox div[data-baseweb="select"] *,
.stMultiSelect div[data-baseweb="select"] * {
    color: var(--ink) !important;
}

[data-baseweb="popover"],
[data-baseweb="menu"] {
    background: white !important;
}

[role="option"] {
    color: var(--ink) !important;
    background: white !important;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] > label {
    display: none;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 5px;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 9px 12px;
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 42px;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label p {
    color: var(--ink) !important;
    font-weight: 700;
    font-size: 13px;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"]
label:has(input:checked) {
    background: var(--green) !important;
    border-color: var(--green) !important;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"]
label:has(input:checked) p {
    color: white !important;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label {
    position: relative;
    transition: background-color 160ms ease, transform 160ms ease;
}

/* sembunyikan bulatan radio bawaan */
[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label > div:first-child {
    display: none !important;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"]
label:hover:not(:has(input:checked)) {
    background: rgba(35, 107, 77, 0.10) !important;
    transform: translateX(2px);
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label p {
    display: flex;
    align-items: center;
    gap: 12px;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label span[data-testid="stIconMaterial"] {
    color: var(--green) !important;
    font-size: 22px !important;
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"]
label:has(input:checked) {
    box-shadow: 0 6px 14px rgba(35, 107, 77, 0.28);
}

[data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"]
label:has(input:checked) span[data-testid="stIconMaterial"] {
    color: white !important;
}

.stButton button, .stDownloadButton button {
    background: var(--green) !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    min-height: 43px;
    font-weight: 700;
    transition: background-color 140ms ease, transform 140ms ease;
}

.stButton button *,
.stDownloadButton button * ,
.stButton button p,
.stDownloadButton button p,
.stButton button span,
.stDownloadButton button span {
    color: white !important;
    -webkit-text-fill-color: white !important;
}

[data-testid="stSidebar"] .stButton button,
[data-testid="stSidebar"] .stButton button *,
[data-testid="stSidebar"] .stButton button p,
[data-testid="stSidebar"] .stButton button span,
[data-testid="stSidebar"] .stButton button [data-testid="stMarkdownContainer"],
[data-testid="stSidebar"] .stButton button [data-testid="stIconMaterial"] {
    color: white !important;
    -webkit-text-fill-color: white !important;
}

.stButton button:hover, .stDownloadButton button:hover {
    background: var(--green-dark) !important;
    color: white !important;
    transform: translateY(-1px);
}

.stButton button:focus-visible, .stDownloadButton button:focus-visible {
    outline: 3px solid #8FC5A1 !important;
    outline-offset: 2px;
}

[data-testid="stDataFrame"] {
    background: white !important;
    border: 1px solid var(--border);
    border-radius: 12px;
}

hr {
    border-color: var(--border);
}

.footer {
    text-align: center;
    color: var(--muted);
    font-size: 12px;
    padding: 20px;
}

@media(max-width: 768px) {
    .block-container {
        padding: 1rem .8rem 2rem;
    }

    .hero {
        padding: 22px;
    }

    .page-title {
        font-size: 27px;
    }

    .metric-value {
        font-size: 24px;
    }
}

/* ---------- Gaya kartu lembut: banner hero, ubin ikon, langkah ---------- */
.st-key-welcome_hero,
.st-key-overview_hero {
    background: linear-gradient(120deg, #DDF0E3 0%, #EAF6EE 48%, #F7F4E4 100%);
    border: 1px solid #D3E6D8;
    border-radius: 28px;
    padding: 26px 32px;
    margin: 4px 0 26px;
    box-shadow: 0 14px 34px rgba(36, 107, 75, 0.10);
}

.st-key-welcome_hero img,
.st-key-overview_hero img {
    border-radius: 22px;
    box-shadow: 0 10px 26px rgba(29, 42, 34, 0.16);
}

.st-key-welcome_hero h1 {
    font-size: clamp(28px, 3.6vw, 42px) !important;
    letter-spacing: -1px;
}

.banner-title {
    font-size: clamp(24px, 3vw, 36px) !important;
    line-height: 1.2 !important;
    letter-spacing: -0.8px;
    margin: 8px 0 10px !important;
}

.banner-text {
    color: #435347 !important;
    font-size: 15px;
    line-height: 1.7;
    margin: 0;
}

.tile-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 14px;
    margin: 6px 0 26px;
}

.tile {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 16px 18px;
    border-radius: 20px;
    border: 1px solid rgba(29, 42, 34, 0.06);
    transition: transform 160ms ease, box-shadow 160ms ease;
}

.tile:hover {
    transform: translateY(-2px);
    box-shadow: 0 12px 26px rgba(29, 42, 34, 0.09);
}

.tile-icon {
    width: 48px;
    height: 48px;
    flex: none;
    border-radius: 50%;
    background: #FFFFFF;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 12px rgba(29, 42, 34, 0.08);
}

.tile-body { min-width: 0; }

.tile-label {
    color: #45564A;
    font-size: 10.5px;
    font-weight: 800;
    letter-spacing: 0.8px;
}

.tile-value {
    color: var(--ink);
    font-size: 25px;
    font-weight: 800;
    line-height: 1.2;
}

.tile-title {
    color: var(--ink);
    font-size: 15px;
    font-weight: 800;
    line-height: 1.3;
}

.tile-note {
    color: var(--muted);
    font-size: 12.5px;
    line-height: 1.5;
}

.tone-green { background: #E3F2E7; }
.tone-green .tile-icon { color: #246B4B; }
.tone-mint  { background: #DEF3EE; }
.tone-mint .tile-icon  { color: #1F8A78; }
.tone-lime  { background: #EDF4D8; }
.tone-lime .tile-icon  { color: #6F8F1F; }
.tone-sand  { background: #F8EEDB; }
.tone-sand .tile-icon  { color: #B27E50; }
.tone-sky   { background: #E1EFF6; }
.tone-sky .tile-icon   { color: #3B84A8; }

.steps-card {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 14px;
    background: #FFFFFF;
    border: 1px solid var(--border);
    border-radius: 22px;
    padding: 18px 20px;
    margin: 6px 0 26px;
    box-shadow: 0 10px 28px rgba(29, 42, 34, 0.05);
}

.step {
    display: flex;
    align-items: center;
    gap: 13px;
}

.step-no {
    width: 38px;
    height: 38px;
    flex: none;
    border-radius: 50%;
    background: var(--green);
    color: #FFFFFF;
    font-weight: 800;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 6px 14px rgba(36, 107, 75, 0.28);
}

[data-testid="stPlotlyChart"] {
    background: #FFFFFF;
    border: 1px solid var(--border);
    border-radius: 22px;
    padding: 10px;
    box-shadow: 0 10px 28px rgba(29, 42, 34, 0.05);
}

/* ---------- Tampilan HP & tablet kecil (desktop tidak berubah) ---------- */
@media (max-width: 768px) {
    .block-container {
        padding: 3.4rem 1rem 2rem !important;
    }

    h1 { font-size: 1.85rem !important; line-height: 1.2 !important; }
    h2 { font-size: 1.45rem !important; line-height: 1.25 !important; }
    h3 { font-size: 1.2rem !important; line-height: 1.3 !important; }
    h4 { font-size: 1.05rem !important; }

    .brand { font-size: 22px; }

    .area-box {
        text-align: left !important;
        padding-top: 0 !important;
    }

    .st-key-welcome_hero,
    .st-key-overview_hero {
        padding: 18px 16px;
        border-radius: 22px;
    }

    .tile-grid,
    .steps-card {
        grid-template-columns: 1fr;
    }

    .hero {
        padding: 22px 18px;
        border-radius: 18px;
        margin: 4px 0 18px;
    }

    .hero h1 {
        font-size: 26px !important;
        letter-spacing: -0.8px;
    }

    .hero p {
        font-size: 14px;
        line-height: 1.7;
    }

    .page-description { font-size: 13px; margin-bottom: 16px; }

    .metric-card,
    .info-card,
    .insight {
        padding: 16px;
        min-height: 0;
    }

    [data-testid="stMetricValue"] { font-size: 1.5rem !important; }

    [data-testid="stHorizontalBlock"] { gap: 0.75rem !important; }

    .stButton button,
    .stDownloadButton button {
        width: 100%;
    }

    [data-testid="stSidebar"] img {
        max-width: 210px;
        display: block;
        margin: 0 auto;
    }

    [data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] label {
        min-height: 46px;
    }

    [data-testid="stPlotlyChart"],
    [data-testid="stDataFrame"] {
        max-width: 100%;
    }

    /* Grafik tidak bisa di-zoom/geser di HP; sentuhan dipakai untuk scroll halaman */
    [data-testid="stPlotlyChart"] {
        touch-action: pan-y;
    }

    [data-testid="stPlotlyChart"] .draglayer,
    [data-testid="stPlotlyChart"] .modebar-container {
        pointer-events: none !important;
    }

    [data-testid="stPlotlyChart"] .modebar-container {
        display: none !important;
    }
}

/* Di HP, kolom bertumpuk: gambar hero tampil lebih dulu di atas judul */
@media (max-width: 640px) {
    .st-key-welcome_hero [data-testid="stColumn"]:nth-child(2) {
        order: -1;
    }

    .st-key-welcome_hero img {
        border-radius: 16px;
    }
}

/* Layar sentuh (HP/tablet): sembunyikan toolbar zoom grafik dan matikan geser/zoom */
@media (max-width: 768px), (hover: none) and (pointer: coarse) {
    .js-plotly-plot .modebar-container,
    .js-plotly-plot .modebar,
    .js-plotly-plot .modebar-group,
    .js-plotly-plot .modebar-btn {
        display: none !important;
        visibility: hidden !important;
    }

    .js-plotly-plot .draglayer {
        pointer-events: none !important;
    }

    [data-testid="stPlotlyChart"] {
        touch-action: pan-y !important;
    }
}

@media (max-width: 480px) {
    .block-container { padding-left: 0.75rem !important; padding-right: 0.75rem !important; }
    h1 { font-size: 1.6rem !important; }
    .hero h1 { font-size: 23px !important; }
}

@media(prefers-reduced-motion: reduce) {
    *, *::before, *::after {
        scroll-behavior: auto !important;
        transition-duration: .01ms !important;
        animation-duration: .01ms !important;
        animation-iteration-count: 1 !important;
    }
}
</style>
""", unsafe_allow_html=True)


# =========================================================
# UTILITIES
# =========================================================

# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    if LOGO.exists():
        st.image(
            str(LOGO),
            width="stretch",
            alt="AgroClimate climate intelligence for agriculture"
        )
    else:
        st.markdown(
            '<div class="brand">Agro<span>Climate</span></div>',
            unsafe_allow_html=True
        )

    st.caption("CLIMATE INTELLIGENCE FOR AGRICULTURE")
    st.divider()

    with st.expander(
        ":material/location_on: Lokasi pemantauan",
        expanded=st.session_state.get("location_settings_open", False),
    ):
        location_search_mode = st.segmented_control(
            "Metode pencarian wilayah",
            ["Daftar wilayah", "Input manual"],
            default="Daftar wilayah",
            key="location_search_mode",
        )

        if location_search_mode == "Input manual":
            province_name = st.text_input(
                "Provinsi",
                placeholder="Contoh: Aceh",
                key="manual_province",
            ).strip()
            regency_name = st.text_input(
                "Kabupaten/kota",
                placeholder="Contoh: Aceh Barat",
                key="manual_regency",
            ).strip()
            district_name = st.text_input(
                "Kecamatan (opsional)",
                placeholder="Contoh: Johan Pahlawan",
                key="manual_district",
            ).strip()
        else:
            provinces = get_provinces()
            province = None
            regency = None
            district = None

            if not provinces:
                st.error(
                    "Daftar provinsi gagal dimuat. Coba gunakan input manual "
                    "atau periksa koneksi internet."
                )
            else:
                provinces = sorted(provinces, key=clean_name)
                province = st.selectbox(
                    "Provinsi",
                    provinces,
                    index=None,
                    placeholder="Pilih provinsi",
                    format_func=clean_name,
                    key="selected_province",
                )
                if province is not None:
                    regencies = sorted(
                        get_regencies(clean_code(province)),
                        key=clean_name,
                    )
                    if not regencies:
                        st.error(
                            "Daftar kabupaten/kota gagal dimuat. "
                            "Coba gunakan input manual."
                        )
                    else:
                        regency = st.selectbox(
                            "Kabupaten/kota",
                            regencies,
                            index=None,
                            placeholder="Pilih kabupaten/kota",
                            format_func=clean_name,
                            key="selected_regency",
                        )
                        if regency is not None:
                            districts = sorted(
                                get_districts(clean_code(regency)),
                                key=clean_name,
                            )
                            district = st.selectbox(
                                "Kecamatan (opsional)",
                                districts,
                                index=None,
                                placeholder="Seluruh kabupaten/kota",
                                format_func=clean_name,
                                key="selected_district",
                            )

            province_name = clean_name(province) if province else ""
            regency_name = clean_name(regency) if regency else ""
            district_name = clean_name(district) if district else ""

        if st.button(
            "Cari data iklim",
            icon=":material/search:",
            type="primary",
            width="stretch",
            key="search_climate_data",
        ):
            if province_name and regency_name:
                st.session_state["submitted_location"] = (
                    province_name,
                    regency_name,
                    district_name,
                )
                st.session_state["location_settings_open"] = False
                st.session_state["close_sidebar_on_mobile"] = True
            else:
                st.session_state.pop("submitted_location", None)
                st.warning(
                    "Pilih atau isi provinsi dan kabupaten/kota sebelum mencari."
                )

    with st.expander(":material/database: Sumber data", expanded=False):
        data_sources = [*API_SOURCES, "Dataset CSV"]
        if DATA_LIBRARY_ENABLED:
            data_sources.append("Dataset tersimpan")
        data_source = st.selectbox(
            "Pilih sumber data",
            data_sources,
            key="data_source",
        )

        if data_source not in API_SOURCES:
            st.session_state.pop("submitted_location", None)

    if data_source == "Dataset CSV":
        uploaded = st.file_uploader(
            "Upload dataset iklim",
            type=["csv", "xlsx", "xls", "json", "parquet"],
            help="Dataset harus memiliki kolom tanggal dan minimal satu variabel iklim. Format didukung: CSV, XLSX, XLS, JSON, Parquet."
        )

        if uploaded is not None:
            df_uploaded, upload_error = preprocess_csv(uploaded)

            if upload_error:
                st.error(upload_error)
                st.session_state.pop("uploaded_climate_data", None)
            else:
                st.session_state["uploaded_climate_data"] = df_uploaded
                st.success("Dataset berhasil divalidasi.")

    if data_source == "Dataset tersimpan" and DATA_LIBRARY_ENABLED:
        saved_records = list_datasets()
        if not saved_records:
            st.info("Belum ada dataset tersimpan di pustaka lokal.")
        else:
            records_by_id = {record.id: record for record in saved_records}
            selected_saved = st.selectbox(
                "Pilih dataset tersimpan",
                list(records_by_id),
                format_func=lambda dataset_id: (
                    f"{records_by_id[dataset_id].display_name} — "
                    f"{records_by_id[dataset_id].original_filename} — "
                    f"{dataset_id[:8]}"
                ),
                key="selected_saved_dataset",
            )
            st.button(
                "Gunakan dataset tersimpan",
                key="load_saved_dataset_from_source",
                on_click=_load_sidebar_dataset,
                args=(saved_records,),
            )

    saved_dataset_message = st.session_state.pop(
        "saved_dataset_load_message",
        None,
    )
    if saved_dataset_message:
        st.success(saved_dataset_message)
    saved_dataset_error = st.session_state.pop(
        "saved_dataset_load_error",
        None,
    )
    if saved_dataset_error:
        st.error(saved_dataset_error)

    with st.expander(":material/grass: Komoditas", expanded=False):
        selected_crop = st.selectbox(
            "Komoditas pilihan",
            list(CROP_GUIDES.keys()),
            key="selected_crop",
        )

    st.divider()
    st.markdown("#### Navigasi")

    pages = [
        "Overview",
        "Climate Monitoring",
        "Climate Analysis",
        "Agriculture Insight",
        "Data Management",
        "About AgroClimate"
    ]

    NAV_ICONS = {
        "Overview": ":material/space_dashboard:",
        "Climate Monitoring": ":material/thermostat:",
        "Climate Analysis": ":material/monitoring:",
        "Agriculture Insight": ":material/agriculture:",
        "Data Management": ":material/database:",
        "About AgroClimate": ":material/info:",
    }

    page = st.radio(
        "Main navigation",
        pages,
        label_visibility="collapsed",
        key="main_page",
        format_func=lambda p: f"{NAV_ICONS[p]} {p}",
    )


if st.session_state.pop("close_sidebar_on_mobile", False):
    _close_sidebar_on_mobile()

# =========================================================
# LOCATION AND DATA LOADING
# =========================================================

submitted_location = st.session_state.get("submitted_location")
current_location = (province_name, regency_name, district_name)
location_search_submitted = (
    data_source in API_SOURCES
    and submitted_location == current_location
    and bool(province_name and regency_name)
)

if data_source == "Dataset CSV":

    df = st.session_state.get("uploaded_climate_data")

    if df is None:
        df = pd.DataFrame()
        data_error = "Belum ada dataset CSV yang valid."
    else:
        data_error = None

    coordinate = None

elif location_search_submitted:

    with st.spinner("Mencari koordinat lokasi..."):
        coordinate = get_coordinates(
            district_name,
            regency_name,
            province_name
        )

    if coordinate is None:
        df = pd.DataFrame()
        data_error = (
            "Koordinat wilayah tidak ditemukan. "
            "Coba wilayah lain atau gunakan dataset CSV."
        )
    else:
        with st.spinner("Mengambil data historis iklim..."):
            fetch_history = (
                get_nasa_power_weather
                if data_source == "NASA POWER (satelit)"
                else get_historical_weather
            )
            df, data_error = fetch_history(
                coordinate["latitude"],
                coordinate["longitude"]
            )
else:
    df = pd.DataFrame()
    coordinate = None
    data_error = (
        "Pilih provinsi dan kabupaten/kota, lalu tekan Cari data iklim."
    )

location_label = (
    ", ".join(
        part for part in (district_name, regency_name, province_name) if part
    )
    or "Pilih wilayah untuk memulai"
)
location_label_html = html.escape(location_label)

if data_source == "Dataset CSV":
    location_label = "Lokasi dataset pengguna"
    location_label_html = html.escape(location_label)

# =========================================================
# TOP HEADER
# =========================================================

left, right = st.columns([1.5, 1])

with left:
    st.markdown(
        '<div class="brand">Agro<span>Climate</span></div>',
        unsafe_allow_html=True
    )
    st.caption("CLIMATE DATA & AGRICULTURE INTELLIGENCE")

with right:
    st.markdown(
        f"""
        <div class="area-box" style="text-align:right;padding-top:10px">
            <div class="eyebrow">CURRENT MONITORING AREA</div>
            <b style="color:#1D2A22">{location_label_html}</b>
        </div>
        """,
        unsafe_allow_html=True
    )

st.divider()

# =========================================================
# NO DATA STATE
# =========================================================

if df.empty:

    if page == "Overview" and not location_search_submitted:
        welcome.render(_open_location_settings)
        st.stop()

    show_page_heading(
        "Climate Data Unavailable",
        "Sistem belum memperoleh data yang dapat digunakan untuk lokasi atau sumber yang dipilih."
    )

    show_status(
        f"<b>Informasi:</b> {data_error or 'Dataset kosong.'}",
        "warning"
    )

    st.markdown("""
    ### Apa yang dapat dilakukan?

    1. Periksa koneksi internet.
    2. Jika wilayah tidak ada di daftar, pilih **Input manual** dan isi nama provinsi serta kabupaten/kota.
    3. Gunakan sumber dataset CSV/XLSX/XLS/JSON/Parquet jika memiliki data pengamatan sendiri.
    4. Pastikan file dataset memiliki kolom tanggal dan variabel iklim numerik.

    **AgroClimate tidak akan membuat angka cuaca pengganti ketika sumber data gagal.**
    """)

    st.markdown("### Informasi pertanian untuk wilayah ini")
    st.caption(f"Wilayah terpilih: {location_label}")
    st.info(
        "AgroClimate belum terhubung dengan data produksi atau luas panen "
        "tingkat kabupaten. Informasi berikut adalah acuan umum komoditas, "
        "bukan bukti bahwa komoditas tersebut dibudidayakan di wilayah ini."
    )

    crop_guide = CROP_GUIDES[selected_crop]
    with st.container(border=True):
        st.markdown(f"#### Profil umum: {selected_crop}")
        st.write(crop_guide["description"])
        temperature_col, rainfall_col = st.columns(2)
        temperature_col.metric(
            "Rentang suhu acuan",
            f"{crop_guide['temperature'][0]}–{crop_guide['temperature'][1]} °C",
        )
        rainfall_col.metric(
            "Rentang curah hujan acuan",
            f"{crop_guide['rainfall'][0]}–{crop_guide['rainfall'][1]} mm/tahun",
        )

    st.caption(
        "Rentang ini merupakan penyaringan awal dan tidak menggantikan "
        "kajian tanah, elevasi, varietas, maupun data pertanian resmi setempat."
    )
    st.markdown("**Acuan komoditas lainnya**")
    st.dataframe(
        pd.DataFrame([
            {
                "Komoditas": crop,
                "Suhu acuan (°C)": (
                    f"{guide['temperature'][0]}–{guide['temperature'][1]}"
                ),
                "Curah hujan acuan (mm/tahun)": (
                    f"{guide['rainfall'][0]}–{guide['rainfall'][1]}"
                ),
                "Catatan": guide["description"],
            }
            for crop, guide in CROP_GUIDES.items()
        ]),
        hide_index=True,
        alt="General crop reference ranges, not location-specific agricultural production data",
    )

    st.stop()


# =========================================================
# DATA AVAILABILITY
# =========================================================

available_variables = [
    column for column in [
        "Suhu Rata-rata (°C)",
        "Suhu Maksimum (°C)",
        "Suhu Minimum (°C)",
        "Curah Hujan (mm)",
        "Kelembapan (%)",
        "Kecepatan Angin (km/jam)"
    ]
    if column in df.columns
]

df = df.sort_values("Tanggal").reset_index(drop=True)

if df.empty:
    st.error("Tidak ada data valid untuk dianalisis.")
    st.stop()

dataset_signature = hashlib.sha256(
    pd.util.hash_pandas_object(df, index=True).values.tobytes()
).hexdigest()

if st.session_state.get("cleaned_data_signature") != dataset_signature:
    st.session_state.pop("cleaned_climate_data", None)
    st.session_state["cleaned_data_signature"] = dataset_signature

first_date = df["Tanggal"].min().date()
last_date = df["Tanggal"].max().date()

latest_years = sorted(df["Tahun"].unique())
complete_years = []

for year in latest_years:
    year_data = df[df["Tahun"] == year]

    if (
        year_data["Tanggal"].dt.month.nunique() == 12
        and len(year_data) >= 300
    ):
        complete_years.append(int(year))

analysis_year = (
    complete_years[-1]
    if complete_years
    else int(df["Tahun"].max())
)

year_df = df[df["Tahun"] == analysis_year].copy()

if data_source in API_SOURCES:
    source_name = (
        "NASA POWER (MERRA-2 + satelit IMERG)"
        if data_source == "NASA POWER (satelit)"
        else "Open-Meteo Historical Weather API"
    )
    st.caption(
        f"Sumber: {source_name} · "
        f"Koordinat: {coordinate['latitude']:.4f}, "
        f"{coordinate['longitude']:.4f} · "
        f"Resolusi lokasi: {coordinate['level']}"
    )

st.caption(
    f"Rentang data: {first_date} sampai {last_date} · "
    f"{len(df):,} catatan harian · "
    f"Variabel tersedia: {len(available_variables)}"
)


render_page(
    page,
    PageContext(
        df=df,
        year_df=year_df,
        first_date=first_date,
        last_date=last_date,
        available_variables=available_variables,
        analysis_year=analysis_year,
        location_label=location_label,
        data_source=data_source,
        selected_crop=selected_crop,
        latitude=(coordinate["latitude"] if coordinate else None),
        longitude=(coordinate["longitude"] if coordinate else None),
        coordinate_level=(coordinate["level"] if coordinate else None),
    ),
)
