from __future__ import annotations

import io

import pandas as pd
import streamlit as st

from modules.page_context import PageContext
from services.climate import clean_missing_values, preprocess_csv
from services.database import (
    DATA_LIBRARY_ENABLED,
    DatasetRecord,
    delete_dataset,
    list_datasets,
    load_dataset_bytes,
    save_dataset,
)
from utils.ui import metric_card, show_page_heading


def _load_saved_dataset(record: DatasetRecord) -> None:
    payload = load_dataset_bytes(record.id)
    loaded, error = preprocess_csv(io.BytesIO(payload))
    if error:
        st.session_state["saved_dataset_load_error"] = error
        return

    st.session_state["uploaded_climate_data"] = loaded
    st.session_state["data_source"] = "Dataset CSV"
    st.session_state["saved_dataset_load_message"] = (
        f"Dataset '{record.display_name}' berhasil dimuat."
    )



def render(context: PageContext) -> None:
    df = context.df
    available_variables = context.available_variables

    show_page_heading(
        "Data Management",
        "Kelola, validasi, periksa, dan ekspor dataset iklim."
    )

    load_error = st.session_state.pop("saved_dataset_load_error", None)
    if load_error:
        st.error(load_error)

    load_message = st.session_state.pop("saved_dataset_load_message", None)
    if load_message:
        st.success(load_message)

    if DATA_LIBRARY_ENABLED:
        st.radio(
            "Pustaka dataset",
            ["Dataset saat ini", "Dataset tersimpan"],
            horizontal=True,
            key="saved_dataset_tab",
        )

    if (
        DATA_LIBRARY_ENABLED
        and st.session_state.get("saved_dataset_tab") == "Dataset tersimpan"
    ):
        saved_records = list_datasets()

        if not saved_records:
            st.info("Belum ada dataset yang tersimpan di pustaka lokal.")
        else:
            records_by_id = {record.id: record for record in saved_records}
            selected_id = st.selectbox(
                "Dataset tersimpan",
                list(records_by_id),
                format_func=lambda dataset_id: (
                    f"{records_by_id[dataset_id].display_name} — "
                    f"{records_by_id[dataset_id].original_filename} — "
                    f"{dataset_id[:8]}"
                ),
                key="saved_dataset_choice",
            )
            selected_record = records_by_id[selected_id]

            st.caption(
                f"{selected_record.original_filename} • "
                f"{selected_record.row_count:,} baris • "
                f"{selected_record.size_bytes:,} bytes"
            )

            st.button(
                "Muat dataset terpilih",
                key="load_saved_dataset",
                on_click=_load_saved_dataset,
                args=(selected_record,),
            )

            if st.button("Hapus dataset terpilih", key="delete_saved_dataset"):
                if delete_dataset(selected_record.id):
                    st.success(f"Dataset '{selected_record.display_name}' dihapus.")
                    st.rerun()

    st.markdown("### Dataset Information")

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        metric_card(
            "JUMLAH DATA",
            f"{len(df):,}",
            "Baris pengamatan"
        )

    with c2:
        metric_card(
            "JUMLAH VARIABEL",
            str(len(available_variables)),
            "Variabel iklim"
        )

    with c3:
        metric_card(
            "MISSING VALUES",
            f"{int(df[available_variables].isna().sum().sum()):,}",
            "Sel kosong pada variabel iklim"
        )

    with c4:
        metric_card(
            "DUPLIKASI TANGGAL",
            str(int(df["Tanggal"].duplicated().sum())),
            "Tanggal duplikat"
        )

    st.markdown("### Missing Value Inspection")

    missing = df[available_variables].isna().sum()

    missing_table = pd.DataFrame({
        "Variabel": missing.index,
        "Missing Values": missing.values,
        "Persentase (%)": (
            missing.values / max(len(df), 1) * 100
        ).round(2)
    })

    st.dataframe(
        missing_table,
        alt="Missing value count and percentage by climate variable",
        hide_index=True
    )

    st.markdown("### Dataset Preview")

    st.dataframe(
        df.head(100),
        alt="Preview of the first 100 climate observations",
        hide_index=True
    )

    if DATA_LIBRARY_ENABLED:
        st.markdown("### Simpan Dataset")
        saved_name = st.text_input(
            "Nama dataset",
            key="saved_dataset_name",
            value=(context.location_label if context.location_label else "Dataset AgroClimate"),
        )

        if st.button("Simpan dataset saat ini", key="save_dataset"):
            dataset_bytes = df.to_csv(index=False).encode("utf-8-sig")
            try:
                saved = save_dataset(
                    dataset_bytes,
                    saved_name.strip() or "Dataset AgroClimate",
                    f"{(saved_name.strip() or 'agroclimate').replace(' ', '_')}.csv",
                    row_count=len(df),
                    columns=list(df.columns),
                )
                st.success(f"Dataset '{saved.display_name}' disimpan ke pustaka lokal.")
            except ValueError as exc:
                st.error(str(exc))
    else:
        st.info(
            "Penyimpanan dataset dinonaktifkan untuk instance publik. "
            "File yang diunggah tetap dapat dianalisis selama sesi aktif."
        )

    st.markdown("### Preprocessing")

    if st.button("Bersihkan Missing Values"):

        cleaned = clean_missing_values(df)

        st.session_state["cleaned_climate_data"] = cleaned

        st.success(
            "Interpolasi berhasil dijalankan pada celah internal. "
            "Nilai di awal dan akhir seri tidak diisi secara paksa."
        )

    if "cleaned_climate_data" in st.session_state:

        cleaned = st.session_state["cleaned_climate_data"]

        st.markdown("#### Preview Hasil Preprocessing")

        st.dataframe(
            cleaned.head(100),
            alt="Preview of the first 100 cleaned climate observations",
            hide_index=True
        )

        st.download_button(
            "Download Cleaned CSV",
            data=cleaned.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="agroclimate_cleaned.csv",
            mime="text/csv"
        )

    st.download_button(
        "Download Dataset Asli",
        data=df.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="agroclimate_dataset.csv",
        mime="text/csv"
    )
