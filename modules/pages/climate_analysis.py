from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from modules.page_context import PageContext
from services.climate import (
    CHART_LAYOUT,
    annual_statistics,
    calculate_linear_trend,
    find_iqr_outliers,
    make_correlation_chart,
)
from services.forecasting import evaluate_seasonal_projection
from utils.ui import show_page_heading



def render(context: PageContext) -> None:
    df = context.df

    show_page_heading(
        "Climate Analysis",
        "Analisis statistik, pola temporal, hubungan antarvariabel, dan tren iklim."
    )

    st.markdown("### Descriptive Statistics")

    numeric_columns = df.select_dtypes(
        include=np.number
    ).columns.tolist()

    if numeric_columns:
        stats = df[numeric_columns].describe().T
        stats.index.name = "Variabel"

        st.dataframe(
            stats.round(3),
            alt="Descriptive statistics for available climate variables"
        )

    st.markdown("### Annual Climate Comparison")

    annual = annual_statistics(df)

    if not annual.empty:
        st.dataframe(
            annual.round(2),
            alt="Annual climate averages and rainfall totals",
            hide_index=True
        )

    st.markdown("### Trend Analysis")

    trend_variables = [
        column for column in [
            "Suhu Rata-rata (°C)",
            "Curah Hujan (mm)",
            "Kelembapan (%)"
        ]
        if column in df.columns
    ]

    for variable in trend_variables:

        trend = calculate_linear_trend(df, variable)

        if trend is None:
            st.info(
                f"Data {variable} belum cukup untuk analisis tren."
            )
            continue

        st.markdown(f"#### {variable}")

        trend_text = (
            f"{trend['slope_per_year']:+.3f} "
            f"unit per tahun"
        )

        st.metric(
            "Kemiringan tren linear",
            trend_text
        )

        st.caption(
            f"R² = {trend['r_squared']:.3f}. "
            "Tren adalah ringkasan statistik, bukan bukti sebab-akibat."
        )

        valid = df[["Tanggal", variable]].dropna()

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                x=valid["Tanggal"],
                y=valid[variable],
                mode="lines",
                name="Data aktual",
                line=dict(color="#34734A", width=1.5)
            )
        )

        fig.add_trace(
            go.Scatter(
                x=valid["Tanggal"],
                y=trend["prediction"],
                mode="lines",
                name="Tren linear",
                line=dict(color="#C27B69", dash="dash")
            )
        )

        fig.update_layout(
            **CHART_LAYOUT,
            xaxis_title="Tanggal",
            yaxis_title=variable
        )

        st.plotly_chart(
            fig,
            width="stretch",
            alt=f"Observed {variable.lower()} and fitted linear trend"
        )

    st.markdown("### Correlation Analysis")

    corr_fig = make_correlation_chart(df)

    if corr_fig is not None:
        st.plotly_chart(
            corr_fig,
            width="stretch",
            alt="Correlation matrix for available climate variables"
        )
        st.caption(
            "Korelasi menunjukkan hubungan statistik, bukan sebab-akibat."
        )
    else:
        st.info(
            "Dibutuhkan minimal dua variabel iklim numerik."
        )

    st.markdown("### Experimental seasonal projection")
    projection_variables = [
        column for column in [
            "Suhu Rata-rata (°C)",
            "Curah Hujan (mm)",
            "Kelembapan (%)",
        ]
        if column in df.columns
    ]

    if not projection_variables:
        st.info("Tidak ada variabel yang didukung untuk proyeksi.")
    else:
        projection_variable = st.selectbox(
            "Variabel proyeksi",
            projection_variables,
            key="projection_variable",
        )
        try:
            evaluation = evaluate_seasonal_projection(
                df,
                projection_variable,
            )
        except ValueError as exc:
            st.info(str(exc))
        else:
            metric_columns = st.columns(3)
            with metric_columns[0]:
                st.metric("Model MAE", f"{evaluation.mae:.2f}")
            with metric_columns[1]:
                st.metric("Baseline MAE", f"{evaluation.baseline_mae:.2f}")
            with metric_columns[2]:
                st.metric(
                    "Evaluated days",
                    str(evaluation.validation_observations),
                )

            st.caption(
                "Evaluasi kronologis 3 × 90 observasi tanpa pengacakan data. "
                "Model memakai tren linear dan pola musiman tahunan; "
                "proyeksi 90 hari bukan prakiraan cuaca harian."
            )

            if evaluation.beats_baseline:
                history = (
                    df[["Tanggal", projection_variable]]
                    .dropna()
                    .sort_values("Tanggal")
                    .tail(365)
                )
                figure = go.Figure()
                figure.add_trace(go.Scatter(
                    x=history["Tanggal"],
                    y=history[projection_variable],
                    mode="lines",
                    name="Data historis",
                ))
                figure.add_trace(go.Scatter(
                    x=evaluation.projection["Tanggal"],
                    y=evaluation.projection["Proyeksi"],
                    mode="lines",
                    name="Proyeksi 90 hari",
                    line=dict(color="#C27B69", dash="dash"),
                ))
                figure.update_layout(
                    **CHART_LAYOUT,
                    xaxis_title="Tanggal",
                    yaxis_title=projection_variable,
                )
                st.plotly_chart(
                    figure,
                    width="stretch",
                    alt=f"Historical data and experimental 90-day projection for {projection_variable}",
                )
                projection_table = evaluation.projection.copy()
                projection_table["Proyeksi"] = (
                    projection_table["Proyeksi"].round(2)
                )
                st.dataframe(
                    projection_table,
                    alt="Experimental 90-day seasonal regression projection",
                    hide_index=True,
                )
            else:
                st.warning(
                    "Model tidak mengungguli baseline rata-rata pada data "
                    "uji; proyeksi ke depan disembunyikan."
                )

    st.markdown("### Outlier Detection (IQR)")

    outlier_variables = [
        column for column in numeric_columns
        if column not in ["Tahun", "Bulan"]
    ]

    for variable in outlier_variables:

        flags = find_iqr_outliers(df[variable])
        count = int(flags.sum())

        st.write(
            f"**{variable}:** {count} nilai terdeteksi "
            "di luar batas IQR."
        )

    st.caption(
        "Deteksi IQR menandai nilai yang perlu diperiksa. "
        "Nilai ekstrem tidak otomatis dihapus karena bisa merupakan "
        "kejadian cuaca nyata."
    )
