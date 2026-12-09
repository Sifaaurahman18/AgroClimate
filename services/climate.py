from __future__ import annotations

from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
import requests
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

REGION_API = "https://www.emsifa.com/api-wilayah-indonesia/api"
GEOCODING_API = "https://geocoding-api.open-meteo.com/v1/search"
ARCHIVE_API = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_API = "https://api.open-meteo.com/v1/forecast"
NASA_POWER_API = "https://power.larc.nasa.gov/api/temporal/daily/point"

def api_get(url, params=None, timeout=35):
    """Request API dengan timeout dan validasi respons."""
    try:
        response = requests.get(
            url,
            params=params,
            timeout=timeout,
            headers={"User-Agent": "AgroClimate/1.0"}
        )
        response.raise_for_status()
        return response.json(), None
    except requests.Timeout:
        return None, "Koneksi API mengalami timeout."
    except requests.HTTPError as exc:
        return None, f"API mengembalikan HTTP error: {exc}"
    except requests.RequestException as exc:
        return None, f"Koneksi API gagal: {exc}"
    except ValueError:
        return None, "Respons API bukan JSON yang valid."


def clean_name(item):
    return str(item.get("name", item.get("nama", ""))).strip()


def clean_code(item):
    return str(item.get("code", item.get("id", ""))).strip()


SUPPORTED_UPLOAD_TYPES = ("csv", "xlsx", "xls", "json", "parquet")


def read_uploaded_dataset(uploaded_file):
    """Baca dataset terupload dari format umum untuk analisis iklim."""
    if uploaded_file is None:
        raise ValueError("Dataset belum dipilih.")

    file_name = getattr(uploaded_file, "name", "") or "dataset"
    extension = Path(file_name).suffix.lower().lstrip(".")

    def parse_csv_like() -> pd.DataFrame:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        return pd.read_csv(uploaded_file)

    def parse_json_like() -> pd.DataFrame:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        return pd.read_json(uploaded_file)

    try:
        if extension == "csv":
            return parse_csv_like()
        if extension in {"xlsx", "xls"}:
            if hasattr(uploaded_file, "seek"):
                uploaded_file.seek(0)
            return pd.read_excel(uploaded_file)
        if extension == "json":
            return parse_json_like()
        if extension == "parquet":
            if hasattr(uploaded_file, "seek"):
                uploaded_file.seek(0)
            return pd.read_parquet(uploaded_file)

        # File-like uploads may not have an extension; assume CSV/JSON if the
        # content is parseable and fall back gracefully for unsupported formats.
        for parser in (parse_csv_like, parse_json_like):
            try:
                return parser()
            except Exception:
                continue

        raw_bytes = uploaded_file.getvalue() if hasattr(uploaded_file, "getvalue") else uploaded_file.read()
        if isinstance(raw_bytes, str):
            raw_bytes = raw_bytes.encode("utf-8")
        if not raw_bytes:
            raise ValueError("Dataset kosong.")

        for buffer in (BytesIO(raw_bytes),):
            try:
                return pd.read_csv(buffer)
            except Exception:
                try:
                    buffer.seek(0)
                    return pd.read_json(buffer)
                except Exception as exc:
                    raise ValueError(
                        "Format file tidak didukung. Gunakan CSV, XLSX, XLS, JSON, atau Parquet."
                    ) from exc
    except Exception as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError(
            "Dataset tidak dapat dibaca. Pastikan file berformat CSV, XLSX, XLS, JSON, atau Parquet."
        ) from exc


# =========================================================
# REGION DATA
# =========================================================

@st.cache_data(ttl=86400, show_spinner=False)
def get_provinces():
    data, error = api_get(f"{REGION_API}/provinces.json")
    if error or not isinstance(data, list):
        return []
    return data


@st.cache_data(ttl=86400, show_spinner=False)
def get_regencies(province_code):
    data, error = api_get(
        f"{REGION_API}/regencies/{province_code}.json"
    )
    if error or not isinstance(data, list):
        return []
    return data


@st.cache_data(ttl=86400, show_spinner=False)
def get_districts(regency_code):
    data, error = api_get(
        f"{REGION_API}/districts/{regency_code}.json"
    )
    if error or not isinstance(data, list):
        return []
    return data


# =========================================================
# GEOCODING
# =========================================================

@st.cache_data(ttl=86400, show_spinner=False)
def get_coordinates(district=None, regency=None, province=None):
    """
    Cari koordinat dengan verifikasi negara Indonesia.
    Koordinat hasil geocoding diberi label tingkat lokasinya.
    """

    district = (district or "").strip()
    regency = (regency or "").strip()
    province = (province or "").strip()

    if not regency and not province:
        return None

    search_names = []
    if district:
        search_names.extend([
            f"{district}, {regency}, {province}, Indonesia" if regency and province else f"{district}, Indonesia",
            f"{district}, {regency}, Indonesia" if regency else f"{district}, {province}, Indonesia" if province else f"{district}, Indonesia",
            f"{district}, Indonesia",
        ])
    if regency:
        search_names.extend([
            f"{regency}, {province}, Indonesia" if province else f"{regency}, Indonesia",
            f"{regency}, Indonesia",
        ])
    if province:
        search_names.extend([
            f"{province}, Indonesia",
        ])

    seen = set()
    ordered_searches = []
    for location_name in search_names:
        cleaned = " ".join(location_name.split())
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered_searches.append(cleaned)

    for location_name in ordered_searches:
        for params in (
            {
                "name": location_name,
                "count": 10,
                "language": "id",
                "format": "json",
            },
            {
                "name": location_name,
                "count": 10,
                "language": "en",
                "format": "json",
            },
        ):
            data, error = api_get(GEOCODING_API, params=params)
            if error or not data:
                continue

            results = data.get("results", [])
            for result in results:
                country_code = str(result.get("country_code") or "").upper()
                country_name = str(result.get("country") or "").lower()
                if country_code != "ID" and "indonesia" not in country_name:
                    continue

                latitude = result.get("latitude")
                longitude = result.get("longitude")
                if latitude is None or longitude is None:
                    continue

                name = str(result.get("name", "")).lower()
                district_match = bool(district) and district.lower() in name
                regency_match = bool(regency) and regency.lower() in name
                province_match = bool(province) and province.lower() in name

                if not any((district_match, regency_match, province_match)):
                    if district:
                        continue
                    if regency and province and regency.lower() not in name and province.lower() not in name:
                        continue

                return {
                    "latitude": float(latitude),
                    "longitude": float(longitude),
                    "name": result.get("name", location_name),
                    "level": (
                        "kecamatan" if district_match
                        else "kabupaten/kota" if regency_match
                        else "provinsi"
                    ),
                    "country": result.get("country")
                }

    return None


# =========================================================
# WEATHER DATA
# =========================================================

@st.cache_data(ttl=21600, show_spinner=False)
def get_historical_weather(latitude, longitude):
    """
    Mengambil data harian Open-Meteo Archive.
    End date diberi jeda 5 hari agar menghindari data terbaru
    yang belum selesai diproses oleh penyedia.
    """

    end_date = date.today() - timedelta(days=5)
    start_date = end_date - timedelta(days=365 * 5)

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "daily": ",".join([
            "temperature_2m_mean",
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_sum",
            "relative_humidity_2m_mean",
            "wind_speed_10m_mean"
        ]),
        "timezone": "Asia/Jakarta",
        "temperature_unit": "celsius",
        "precipitation_unit": "mm",
        "wind_speed_unit": "kmh"
    }

    data, error = api_get(
        ARCHIVE_API,
        params=params,
        timeout=60
    )

    if error:
        return pd.DataFrame(), error

    if not data or "daily" not in data:
        return pd.DataFrame(), "Struktur respons cuaca tidak valid."

    daily = data["daily"]

    if not daily.get("time"):
        return pd.DataFrame(), "API tidak mengembalikan catatan harian."

    columns = {
        "Tanggal": daily.get("time"),
        "Suhu Rata-rata (°C)": daily.get("temperature_2m_mean"),
        "Suhu Maksimum (°C)": daily.get("temperature_2m_max"),
        "Suhu Minimum (°C)": daily.get("temperature_2m_min"),
        "Curah Hujan (mm)": daily.get("precipitation_sum"),
        "Kelembapan (%)": daily.get("relative_humidity_2m_mean"),
        "Kecepatan Angin (km/jam)": daily.get("wind_speed_10m_mean")
    }

    df = pd.DataFrame(columns)

    df["Tanggal"] = pd.to_datetime(
        df["Tanggal"], errors="coerce"
    )

    climate_columns = list(columns.keys())[1:]

    for column in climate_columns:
        df[column] = pd.to_numeric(
            df[column], errors="coerce"
        )

    df = df.dropna(subset=["Tanggal"])
    df = df.sort_values("Tanggal")
    df = df.drop_duplicates(subset=["Tanggal"])

    df["Tahun"] = df["Tanggal"].dt.year
    df["Bulan"] = df["Tanggal"].dt.month

    return df.reset_index(drop=True), None


@st.cache_data(ttl=21600, show_spinner=False)
def get_nasa_power_weather(latitude, longitude):
    """
    Mengambil data harian NASA POWER (MERRA-2 + satelit IMERG), gratis
    tanpa API key. Nilai hilang NASA (-999) diubah menjadi kosong, dan
    kecepatan angin dikonversi dari m/s ke km/jam.
    """

    end_date = date.today() - timedelta(days=5)
    start_date = end_date - timedelta(days=365 * 5)

    parameters = {
        "T2M": "Suhu Rata-rata (°C)",
        "T2M_MAX": "Suhu Maksimum (°C)",
        "T2M_MIN": "Suhu Minimum (°C)",
        "PRECTOTCORR": "Curah Hujan (mm)",
        "RH2M": "Kelembapan (%)",
        "WS10M": "Kecepatan Angin (km/jam)",
    }

    data, error = api_get(
        NASA_POWER_API,
        params={
            "parameters": ",".join(parameters),
            "community": "AG",
            "latitude": latitude,
            "longitude": longitude,
            "start": start_date.strftime("%Y%m%d"),
            "end": end_date.strftime("%Y%m%d"),
            "format": "JSON",
        },
        timeout=90,
    )

    if error:
        return pd.DataFrame(), error

    try:
        values = data["properties"]["parameter"]
    except (KeyError, TypeError):
        return pd.DataFrame(), "Struktur respons NASA POWER tidak valid."

    if not isinstance(values, dict) or not values.get("T2M"):
        return pd.DataFrame(), "NASA POWER tidak mengembalikan catatan harian."

    dates = list(values["T2M"].keys())
    df = pd.DataFrame({"Tanggal": pd.to_datetime(dates, format="%Y%m%d", errors="coerce")})

    for code, label in parameters.items():
        series = values.get(code, {})
        column = pd.to_numeric(
            pd.Series([series.get(day) for day in dates]), errors="coerce"
        )
        column = column.where(column > -900)
        if code == "WS10M":
            column = column * 3.6
        df[label] = column

    df = df.dropna(subset=["Tanggal"]).sort_values("Tanggal")
    df = df.drop_duplicates(subset=["Tanggal"])

    climate_columns = list(parameters.values())
    if not df[climate_columns].notna().any().any():
        return pd.DataFrame(), "NASA POWER tidak memiliki nilai valid untuk lokasi ini."

    df["Tahun"] = df["Tanggal"].dt.year
    df["Bulan"] = df["Tanggal"].dt.month

    return df.reset_index(drop=True), None


@st.cache_data(ttl=3600, show_spinner=False)
def get_weather_forecast(latitude, longitude):
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": ",".join([
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_sum",
            "wind_speed_10m_max",
        ]),
        "forecast_days": 7,
        "timezone": "Asia/Jakarta",
        "temperature_unit": "celsius",
        "precipitation_unit": "mm",
        "wind_speed_unit": "kmh",
    }

    data, error = api_get(FORECAST_API, params=params, timeout=35)
    if error:
        return pd.DataFrame(), error

    daily = data.get("daily") if isinstance(data, dict) else None
    fields = {
        "Tanggal": "time",
        "Suhu Maksimum (°C)": "temperature_2m_max",
        "Suhu Minimum (°C)": "temperature_2m_min",
        "Curah Hujan (mm)": "precipitation_sum",
        "Kecepatan Angin Maksimum (km/jam)": "wind_speed_10m_max",
    }
    if not isinstance(daily, dict) or not daily.get("time"):
        return pd.DataFrame(), "Prakiraan tidak memiliki catatan harian."
    if any(field not in daily for field in fields.values()):
        return pd.DataFrame(), "Respons prakiraan tidak memiliki variabel lengkap."

    arrays = [daily[field] for field in fields.values()]
    if any(not isinstance(values, list) for values in arrays):
        return pd.DataFrame(), "Format variabel prakiraan tidak valid."
    lengths = {len(values) for values in arrays}
    if len(lengths) != 1 or len(daily["time"]) == 0:
        return pd.DataFrame(), "Panjang variabel prakiraan tidak konsisten."

    forecast = pd.DataFrame({
        column: daily[field]
        for column, field in fields.items()
    })
    forecast["Tanggal"] = pd.to_datetime(
        forecast["Tanggal"],
        errors="coerce",
    )
    for column in fields:
        if column != "Tanggal":
            forecast[column] = pd.to_numeric(
                forecast[column],
                errors="coerce",
            )

    forecast = forecast.dropna(subset=["Tanggal"]).sort_values("Tanggal")
    if forecast.empty:
        return pd.DataFrame(), "Prakiraan tidak memiliki tanggal yang valid."

    return forecast.reset_index(drop=True), None


# =========================================================
# DATA PREPROCESSING
# =========================================================

COLUMN_ALIASES = {
    "tanggal": "Tanggal",
    "date": "Tanggal",
    "time": "Tanggal",
    "suhu": "Suhu Rata-rata (°C)",
    "temperature": "Suhu Rata-rata (°C)",
    "temp": "Suhu Rata-rata (°C)",
    "tmean": "Suhu Rata-rata (°C)",
    "suhu rata-rata": "Suhu Rata-rata (°C)",
    "temperature_2m_mean": "Suhu Rata-rata (°C)",
    "tmax": "Suhu Maksimum (°C)",
    "suhu maksimum": "Suhu Maksimum (°C)",
    "temperature_2m_max": "Suhu Maksimum (°C)",
    "tmin": "Suhu Minimum (°C)",
    "suhu minimum": "Suhu Minimum (°C)",
    "temperature_2m_min": "Suhu Minimum (°C)",
    "rainfall": "Curah Hujan (mm)",
    "precipitation": "Curah Hujan (mm)",
    "curah hujan": "Curah Hujan (mm)",
    "rain": "Curah Hujan (mm)",
    "precipitation_sum": "Curah Hujan (mm)",
    "humidity": "Kelembapan (%)",
    "kelembapan": "Kelembapan (%)",
    "relative_humidity_2m_mean": "Kelembapan (%)",
    "wind_speed": "Kecepatan Angin (km/jam)",
    "kecepatan angin": "Kecepatan Angin (km/jam)",
    "wind_speed_10m_mean": "Kecepatan Angin (km/jam)"
}


def preprocess_csv(uploaded_file):
    """Validasi dan normalisasi dataset CSV/XLSX/XLS/JSON/Parquet."""

    try:
        raw = read_uploaded_dataset(uploaded_file)
    except ValueError as exc:
        return None, str(exc)
    except Exception as exc:
        return None, f"Dataset tidak dapat dibaca: {exc}"

    if raw.empty:
        return None, "Dataset tidak memiliki baris data."

    if len(raw.columns) > 100:
        return None, "Dataset memiliki terlalu banyak kolom."

    # Beberapa dataset memiliki dua kolom yang memetakan ke variabel yang sama
    # (misalnya "date" dan "tanggal"). Penggantian nama tanpa pemeriksaan akan
    # menghasilkan kolom kembar dan membuat pandas gagal saat parsing tanggal,
    # sehingga nama kanonik hanya diberikan pada kolom pertama yang cocok.
    taken = set()
    normalized_columns = []

    for column in raw.columns:
        key = str(column).strip().lower()
        target = COLUMN_ALIASES.get(key, column)

        if target in taken:
            target = column

        if target in taken:
            suffix = 2
            while f"{target}.{suffix}" in taken:
                suffix += 1
            target = f"{target}.{suffix}"

        taken.add(target)
        normalized_columns.append(target)

    df = raw.copy()
    df.columns = normalized_columns

    if "Tanggal" not in df.columns:
        return None, "Kolom tanggal/date wajib tersedia."

    df["Tanggal"] = pd.to_datetime(
        df["Tanggal"], errors="coerce"
    )

    numeric_columns = [
        "Suhu Rata-rata (°C)",
        "Suhu Maksimum (°C)",
        "Suhu Minimum (°C)",
        "Curah Hujan (mm)",
        "Kelembapan (%)",
        "Kecepatan Angin (km/jam)"
    ]

    available = []

    for column in numeric_columns:
        if column in df.columns:
            df[column] = pd.to_numeric(
                df[column], errors="coerce"
            )
            available.append(column)

    if not available:
        return None, "Tidak ditemukan kolom variabel iklim numerik."

    df = df.dropna(subset=["Tanggal"])
    df = df.sort_values("Tanggal")

    if df.empty:
        return None, "Tidak ada tanggal valid dalam dataset."

    if not df[available].notna().any().any():
        return None, "Tidak ditemukan nilai iklim numerik yang valid."

    if df["Tanggal"].duplicated().any():
        df = df.groupby("Tanggal", as_index=False).mean(
            numeric_only=True
        )

    if "Curah Hujan (mm)" in df:
        if (df["Curah Hujan (mm)"].dropna() < 0).any():
            return None, "Curah hujan tidak boleh negatif."

    if "Kelembapan (%)" in df:
        humidity = df["Kelembapan (%)"].dropna()
        if ((humidity < 0) | (humidity > 100)).any():
            return None, "Kelembapan harus berada pada 0–100%."

    df["Tahun"] = df["Tanggal"].dt.year
    df["Bulan"] = df["Tanggal"].dt.month

    return df.reset_index(drop=True), None


def clean_missing_values(df):
    """Interpolasi waktu hanya untuk celah internal."""
    result = df.copy()

    climate_columns = [
        "Suhu Rata-rata (°C)",
        "Suhu Maksimum (°C)",
        "Suhu Minimum (°C)",
        "Curah Hujan (mm)",
        "Kelembapan (%)",
        "Kecepatan Angin (km/jam)"
    ]
    numeric = [column for column in climate_columns if column in result]

    result = result.sort_values("Tanggal").set_index("Tanggal")

    for column in numeric:
        result[column] = result[column].interpolate(
            method="time",
            limit_area="inside"
        )

    result["Tahun"] = result.index.year
    result["Bulan"] = result.index.month

    return result.reset_index()


# =========================================================
# CLIMATE STATISTICS
# =========================================================

def annual_statistics(df):
    available = [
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

    if not available:
        return pd.DataFrame()

    result = df.groupby("Tahun").agg(
        {column: "mean" for column in available}
    ).reset_index()

    if "Curah Hujan (mm)" in df.columns:
        rainfall = df.groupby("Tahun")[
            "Curah Hujan (mm)"
        ].sum().rename("Total Hujan (mm)")

        result = result.merge(
            rainfall, on="Tahun", how="left"
        )

    return result


def calculate_linear_trend(df, column):
    valid = df[["Tanggal", column]].dropna()

    if len(valid) < 30:
        return None

    x = (
        valid["Tanggal"] - valid["Tanggal"].min()
    ).dt.days.to_numpy(dtype=float)

    y = valid[column].to_numpy(dtype=float)

    if np.ptp(x) == 0:
        return None

    slope, intercept = np.polyfit(x, y, 1)

    prediction = slope * x + intercept

    residual = np.sum((y - prediction) ** 2)
    total = np.sum((y - np.mean(y)) ** 2)

    r_squared = (
        1 - residual / total
        if total > 0 else np.nan
    )

    return {
        "slope_per_day": slope,
        "slope_per_year": slope * 365.25,
        "r_squared": r_squared,
        "prediction": prediction
    }


def find_iqr_outliers(series):
    values = series.dropna()

    if len(values) < 10:
        return pd.Series(False, index=series.index)

    q1 = values.quantile(0.25)
    q3 = values.quantile(0.75)
    iqr = q3 - q1

    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr

    return (series < lower) | (series > upper)


def monthly_statistics(df):
    numeric = [
        column for column in [
            "Suhu Rata-rata (°C)",
            "Curah Hujan (mm)",
            "Kelembapan (%)"
        ]
        if column in df.columns
    ]

    if not numeric:
        return pd.DataFrame()

    return df.groupby("Bulan")[numeric].mean().reset_index()


# =========================================================
# AGRICULTURE SCREENING
# =========================================================

# Rentang ini merupakan acuan penyaringan awal yang bersifat
# umum. Bukan standar resmi kesesuaian lahan atau varietas.
# Hasil tidak boleh ditafsirkan sebagai kepastian hasil panen.

CROP_GUIDES = {
    "Padi": {
        "temperature": (24, 30),
        "rainfall": (1500, 2500),
        "description": "Tanaman pangan yang membutuhkan air cukup, terutama pada fase pertumbuhan."
    },
    "Jagung": {
        "temperature": (21, 30),
        "rainfall": (500, 1200),
        "description": "Membutuhkan drainase baik dan pasokan air yang sesuai fase pertumbuhan."
    },
    "Kedelai": {
        "temperature": (21, 30),
        "rainfall": (600, 1200),
        "description": "Perlu pengelolaan air yang baik dan tidak tahan genangan berkepanjangan."
    },
    "Kopi": {
        "temperature": (18, 24),
        "rainfall": (1500, 2500),
        "description": "Kondisi suhu dan curah hujan perlu ditinjau bersama ketinggian serta varietas."
    },
    "Kelapa Sawit": {
        "temperature": (24, 28),
        "rainfall": (1800, 2500),
        "description": "Membutuhkan ketersediaan air yang relatif konsisten sepanjang tahun."
    },
    "Singkong": {
        "temperature": (20, 30),
        "rainfall": (500, 1500),
        "description": "Relatif toleran terhadap periode kering, tetapi produktivitas dipengaruhi tanah."
    },
    "Cabai": {
        "temperature": (21, 28),
        "rainfall": (600, 1500),
        "description": "Perlu drainase baik dan pengelolaan kelembapan untuk mengurangi penyakit."
    }
}


def range_score(value, low, high):
    """Skor kedekatan terhadap rentang, bukan probabilitas hasil."""
    if pd.isna(value):
        return None

    if low <= value <= high:
        return 100.0

    distance = low - value if value < low else value - high
    width = max(high - low, 1)

    return max(0.0, 100 - (distance / width * 100))


def crop_screening(df):
    required = [
        "Suhu Rata-rata (°C)",
        "Curah Hujan (mm)"
    ]

    if not all(column in df.columns for column in required):
        return pd.DataFrame()

    # Gunakan tahun kalender lengkap terbaru jika tersedia.
    years = sorted(df["Tahun"].dropna().unique())
    complete_year = None

    for year in reversed(years):
        year_data = df[df["Tahun"] == year]
        if (
            year_data["Tanggal"].dt.month.nunique() == 12
            and len(year_data) >= 300
        ):
            complete_year = year
            break

    if complete_year is None:
        return pd.DataFrame()

    annual = df[df["Tahun"] == complete_year]

    temperatures = annual["Suhu Rata-rata (°C)"].dropna()
    rainfall_values = annual["Curah Hujan (mm)"].dropna()

    if temperatures.empty or rainfall_values.empty:
        return pd.DataFrame()

    temperature = temperatures.mean()
    rainfall = rainfall_values.sum()

    results = []

    for crop, guide in CROP_GUIDES.items():

        t_score = range_score(
            temperature, *guide["temperature"]
        )

        r_score = range_score(
            rainfall, *guide["rainfall"]
        )

        score = np.mean([t_score, r_score])

        if score >= 85:
            label = "Lebih mendekati rentang acuan"
        elif score >= 60:
            label = "Perlu evaluasi tambahan"
        else:
            label = "Kurang mendekati rentang acuan"

        results.append({
            "Komoditas": crop,
            "Skor penyaringan (%)": round(score, 1),
            "Kategori": label,
            "Suhu acuan (°C)": (
                f"{guide['temperature'][0]}–{guide['temperature'][1]}"
            ),
            "Hujan acuan (mm/tahun)": (
                f"{guide['rainfall'][0]}–{guide['rainfall'][1]}"
            ),
            "Keterangan": guide["description"]
        })

    return pd.DataFrame(results).sort_values(
        "Skor penyaringan (%)", ascending=False
    )


# =========================================================
# CHART FUNCTIONS
# =========================================================

CHART_LAYOUT = {
    "paper_bgcolor": "#FFFFFF",
    "plot_bgcolor": "#FFFFFF",
    "font": {
        "family": "DM Sans",
        "color": "#35463A"
    },
    "margin": {
        "l": 45, "r": 20, "t": 35, "b": 45
    },
    "xaxis": {"gridcolor": "#E8EEE8", "zerolinecolor": "#DCE6DC"},
    "yaxis": {"gridcolor": "#E8EEE8", "zerolinecolor": "#DCE6DC"},
    "legend": {
        "orientation": "h",
        "y": 1.12
    },
    "hovermode": "x unified"
}


def make_time_chart(df, column, title, unit, color):
    fig = px.line(
        df,
        x="Tanggal",
        y=column,
        title=title
    )

    fig.update_traces(
        line=dict(color=color, width=2)
    )

    fig.update_layout(
        **CHART_LAYOUT,
        xaxis_title="Tanggal",
        yaxis_title=unit
    )

    return fig


def make_monthly_rain_chart(df):
    monthly = (
        df.groupby("Bulan")["Curah Hujan (mm)"]
        .sum()
        .reindex(range(1, 13))
        .fillna(0)
        .reset_index()
    )

    names = [
        "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
        "Jul", "Agu", "Sep", "Okt", "Nov", "Des"
    ]

    monthly["Nama Bulan"] = names

    fig = px.bar(
        monthly,
        x="Nama Bulan",
        y="Curah Hujan (mm)",
        title="Distribusi Curah Hujan Bulanan",
        color_discrete_sequence=["#78A987"]
    )

    fig.update_layout(
        **CHART_LAYOUT,
        xaxis_title="Bulan",
        yaxis_title="Curah hujan (mm)"
    )

    return fig


def make_correlation_chart(df):
    columns = [
        col for col in [
            "Suhu Rata-rata (°C)",
            "Curah Hujan (mm)",
            "Kelembapan (%)",
            "Kecepatan Angin (km/jam)"
        ]
        if col in df.columns
    ]

    if len(columns) < 2:
        return None

    correlation = df[columns].corr()

    fig = px.imshow(
        correlation,
        text_auto=".2f",
        color_continuous_scale="RdYlGn",
        zmin=-1,
        zmax=1,
        title="Korelasi Antarvariabel Iklim"
    )

    fig.update_layout(**CHART_LAYOUT)

    return fig


