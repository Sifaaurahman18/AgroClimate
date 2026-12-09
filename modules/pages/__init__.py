from __future__ import annotations

import streamlit as st

from modules.page_context import PageContext
from . import (
    about_agroclimate,
    agriculture_insight,
    climate_analysis,
    climate_monitoring,
    data_management,
    overview,
)

_RENDERERS = {
    'Overview': overview.render,
    'Climate Monitoring': climate_monitoring.render,
    'Climate Analysis': climate_analysis.render,
    'Agriculture Insight': agriculture_insight.render,
    'Data Management': data_management.render,
}


def render_page(page: str, context: PageContext) -> None:
    if page == "About AgroClimate":
        about_agroclimate.render()
        st.divider()
        return

    try:
        renderer = _RENDERERS[page]
    except KeyError as exc:
        raise ValueError(f"Unknown AgroClimate page: {page}") from exc

    renderer(context)
    st.divider()


__all__ = ["PageContext", "render_page"]
