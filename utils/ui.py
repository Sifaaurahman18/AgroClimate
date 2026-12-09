from __future__ import annotations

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


