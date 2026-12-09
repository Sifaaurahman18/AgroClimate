from __future__ import annotations

import streamlit as st

from modules.page_context import PageContext
from services.climate import (
    get_weather_forecast as fetch_weather_forecast,
)
from services.climate import make_time_chart
from utils.ui import show_page_heading


# Page-level indirection so tests and app-level integrations can patch the
# forecast call. The service function is imported under a separate name so this
# wrapper never calls itself.
def get_weather_forecast(latitude, longitude):
    return fetch_weather_forecast(latitude, longitude)


# Compatibility alias kept for callers that expect the older helper name.
def get_weather_forecast_for_page(latitude, longitude):
    return get_weather_forecast(latitude, longitude)



def render(context: PageContext) -> None:
    df = context.df
    first_date = context.first_date
    last_date = context.last_date
    available_variables = context.available_variables

    show_page_heading(
        "Climate Monitoring",
        "Eksplorasi kondisi iklim harian berdasarkan lokasi dan periode pengamatan."
    )

    left, right = st.columns(2)

    with left:
        start_date = st.date_input(
            "Tanggal awal",
            value=first_date,
            min_value=first_date,
            max_value=last_date,
            key="monitor_start"
        )

    with right:
        end_date = st.date_input(
            "Tanggal akhir",
            value=last_date,
            min_value=first_date,
            max_value=last_date,
            key="monitor_end"
        )

    if start_date is None or end_date is None:
        st.info("Pilih tanggal awal dan tanggal akhir untuk menampilkan data.")
        st.stop()

    if start_date > end_date:
        st.error("Tanggal awal tidak boleh melewati tanggal akhir.")
        st.stop()

    filtered = df[
        (df["Tanggal"].dt.date >= start_date)
        & (df["Tanggal"].dt.date <= end_date)
    ].copy()

    selected_variables = st.multiselect(
        "Variabel iklim",
        available_variables,
        default=available_variables,
        key="monitor_variables"
    )

    st.markdown("### Monitoring Summary")

    st.write(f"Total pengamatan: **{len(filtered):,} hari**")

    chart_options = [
        ("Suhu Maksimum (°C)", "#B27E50", "°C"),
        ("Suhu Rata-rata (°C)", "#C27B69", "°C"),
        ("Suhu Minimum (°C)", "#A58AB8", "°C"),
        ("Curah Hujan (mm)", "#5D9C76", "mm"),
        ("Kelembapan (%)", "#4C94A0", "%"),
        ("Kecepatan Angin (km/jam)", "#687A9D", "km/jam")
    ]

    if filtered.empty:
        st.info("Tidak ada pengamatan pada rentang tanggal yang dipilih.")

    for variable, color, unit in chart_options:
        if variable in selected_variables and not filtered.empty:
            st.plotly_chart(
                make_time_chart(
                    filtered,
                    variable,
                    variable,
                    unit,
                    color
                ),
                width="stretch",
                alt=f"Daily {variable.lower()} over the selected date range"
            )

    st.markdown("### Daily Data")

    displayed_columns = ["Tanggal", *selected_variables]
    st.dataframe(
        filtered[displayed_columns],
        alt="Daily climate observations for the selected dates and variables",
        hide_index=True
    )

    if context.data_source in ("Open-Meteo API", "NASA POWER (satelit)") and context.latitude is not None and context.longitude is not None:
        forecast, forecast_error = get_weather_forecast(context.latitude, context.longitude)
        if forecast is not None and not forecast.empty:
            st.markdown("### 7-Day Forecast")
            st.dataframe(
                forecast,
                alt="Seven-day weather forecast for the selected location",
                hide_index=True
            )
        elif forecast_error:
            st.caption(f"Prakiraan cuaca tidak tersedia: {forecast_error}")

    st.download_button(
        "Download Monitoring CSV",
        data=filtered[displayed_columns].to_csv(index=False).encode("utf-8-sig"),
        file_name="agroclimate_monitoring.csv",
        mime="text/csv"
    )
