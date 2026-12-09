from __future__ import annotations

import html

import streamlit as st

def show_page_heading(title, description):
    st.title(title)
    st.markdown(f'<div class="page-description">{description}</div>', unsafe_allow_html=True)


def metric_card(label, value, note):
    st.metric(label, value, border=True, help=note)
    st.caption(note)


def show_status(message, kind="success"):
    st.markdown(
        f'<div class="status-box status-{kind}">{message}</div>',
        unsafe_allow_html=True
    )




# Ikon SVG Material (inline agar selalu tampil, tanpa bergantung pada font).
ICON_PATHS = {
    "cloud": "M19.35 10.04C18.67 6.59 15.64 4 12 4 9.11 4 6.6 5.64 5.35 8.04 2.34 8.36 0 10.91 0 14c0 3.31 2.69 6 6 6h13c2.76 0 5-2.24 5-5 0-2.64-2.05-4.78-4.65-4.96z",
    "drop": "M12 2c-5.33 4.55-8 8.48-8 11.8 0 4.98 3.8 8.2 8 8.2s8-3.22 8-8.2c0-3.32-2.67-7.25-8-11.8z",
    "sun": "M6.76 4.84l-1.8-1.79-1.41 1.41 1.79 1.79 1.42-1.41zM4 10.5H1v2h3v-2zm9-9.95h-2V3.5h2V.55zm7.45 3.91l-1.41-1.41-1.79 1.79 1.41 1.41 1.79-1.79zm-3.21 13.7l1.79 1.8 1.41-1.41-1.8-1.79-1.4 1.4zM20 10.5v2h3v-2h-3zm-8-5c-3.31 0-6 2.69-6 6s2.69 6 6 6 6-2.69 6-6-2.69-6-6-6zm-1 16.95h2V19.5h-2v2.95zm-7.45-3.91l1.41 1.41 1.79-1.8-1.41-1.41-1.79 1.8z",
    "wind": "M14.5 17c0 1.65-1.35 3-3 3s-3-1.35-3-3h2c0 .55.45 1 1 1s1-.45 1-1-.45-1-1-1H2v-2h9.5c1.65 0 3 1.35 3 3zM19 6.5C19 4.57 17.43 3 15.5 3S12 4.57 12 6.5h2c0-.83.67-1.5 1.5-1.5s1.5.67 1.5 1.5S16.33 8 15.5 8H2v2h13.5c1.93 0 3.5-1.57 3.5-3.5zm-.5 4.5H2v2h16.5c.83 0 1.5.67 1.5 1.5s-.67 1.5-1.5 1.5v2c1.93 0 3.5-1.57 3.5-3.5S20.43 11 18.5 11z",
    "pin": "M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5c-1.38 0-2.5-1.12-2.5-2.5s1.12-2.5 2.5-2.5 2.5 1.12 2.5 2.5-1.12 2.5-2.5 2.5z",
    "chart": "M5 9.2h3V19H5zM10.6 5h2.8v14h-2.8zm5.6 8H19v6h-2.8z",
    "leaf": "M6.05 8.05c-2.73 2.73-2.73 7.15-.02 9.88 1.47-3.4 4.09-6.24 7.36-7.93-2.77 2.34-4.71 5.61-5.39 9.32 2.6 1.23 5.8.78 7.95-1.37C19.43 14.47 20 4 20 4S9.53 4.57 6.05 8.05z",
    "database": "M12 3C7.58 3 4 4.79 4 7s3.58 4 8 4 8-1.79 8-4-3.58-4-8-4zM4 9v3c0 2.21 3.58 4 8 4s8-1.79 8-4V9c0 2.21-3.58 4-8 4S4 11.21 4 9zm0 5v3c0 2.21 3.58 4 8 4s8-1.79 8-4v-3c0 2.21-3.58 4-8 4s-8-1.79-8-4z",
    "calendar": "M19 3h-1V1h-2v2H8V1H6v2H5c-1.11 0-1.99.9-1.99 2L3 19c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 16H5V8h14v11z",
    "globe": "M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 17.93c-3.95-.49-7-3.85-7-7.93 0-.62.08-1.21.21-1.79L9 15v1c0 1.1.9 2 2 2v1.93zm6.9-2.54c-.26-.81-1-1.39-1.9-1.39h-1v-3c0-.55-.45-1-1-1H8v-2h2c.55 0 1-.45 1-1V7h2c1.1 0 2-.9 2-2v-.41c2.93 1.19 5 4.06 5 7.41 0 2.08-.8 3.97-2.1 5.39z",
}


def icon_svg(name, size=24):
    path = ICON_PATHS[name]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" '
        f'height="{size}" viewBox="0 0 24 24" fill="currentColor" '
        f'aria-hidden="true"><path d="{path}"/></svg>'
    )


def tile_grid(items):
    """Ubin berwarna lembut dengan ikon bulat, responsif (auto-fit).

    Tiap item: dict(icon, tone, title, note, label=None, value=None).
    Teks di-escape; HTML dibuat satu baris agar tidak dibaca sebagai kode.
    """
    parts = []
    for item in items:
        label = (
            f'<div class="tile-label">{html.escape(item["label"])}</div>'
            if item.get("label") else ""
        )
        value = (
            f'<div class="tile-value">{html.escape(item["value"])}</div>'
            if item.get("value") else ""
        )
        title = (
            f'<div class="tile-title">{html.escape(item["title"])}</div>'
            if item.get("title") else ""
        )
        note = (
            f'<div class="tile-note">{html.escape(item["note"])}</div>'
            if item.get("note") else ""
        )
        parts.append(
            f'<div class="tile tone-{item.get("tone", "green")}">'
            f'<div class="tile-icon">{icon_svg(item["icon"])}</div>'
            f'<div class="tile-body">{label}{value}{title}{note}</div>'
            f'</div>'
        )
    st.markdown(
        f'<div class="tile-grid">{"".join(parts)}</div>',
        unsafe_allow_html=True,
    )


def steps_card(steps):
    """Kartu langkah bernomor (gaya 'continue learning')."""
    parts = []
    for number, (title, note) in enumerate(steps, start=1):
        parts.append(
            f'<div class="step"><div class="step-no">{number}</div>'
            f'<div><div class="tile-title">{html.escape(title)}</div>'
            f'<div class="tile-note">{html.escape(note)}</div></div></div>'
        )
    st.markdown(
        f'<div class="steps-card">{"".join(parts)}</div>',
        unsafe_allow_html=True,
    )
