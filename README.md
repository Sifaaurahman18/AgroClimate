# AgroClimate

AgroClimate is a Streamlit application for exploring climate observations and
reviewing their relevance to agriculture. It uses Indonesian administrative
region data from Emsifa and historical weather from Open-Meteo, or a user
supplied climate dataset in CSV, XLSX, XLS, JSON, or Parquet format. With a
geocoded API location it also shows an approximate map point and a seven-day
forecast from Open-Meteo.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

The app does not require API credentials. Its location and weather features do
require an internet connection to the public provider APIs.

Lokasi dapat dipilih dari daftar provinsi dan kabupaten/kota, lalu dipersempit
ke kecamatan jika tersedia. Gunakan mode input manual bila nama wilayah tidak
muncul dalam daftar; hasil tetap bergantung pada cakupan geocoding Open-Meteo.
Saat aplikasi dibuka, halaman Beranda tampil tanpa memilih wilayah atau
mengambil data cuaca. Pencarian cuaca dimulai setelah pengguna memilih wilayah
dan menekan **Cari data iklim** di panel Lokasi pemantauan.
Jika data iklim tidak tersedia, aplikasi menampilkan profil acuan umum
komoditas pilihan. Profil tersebut bukan data produksi atau rekomendasi
kesesuaian lahan khusus untuk wilayah yang dipilih.

## Test

```bash
python -m unittest discover -s tests
```

## Project structure

- `app.py` — Streamlit entry point, location and data-source selection, and
  application-level data preparation.
- `modules/pages/` — separate view modules for the six app pages and their
  dispatcher.
- `modules/page_context.py` — typed data passed to page views.
- `services/climate.py` — provider requests, uploaded-dataset validation,
  climate calculations, crop screening, and chart construction.
- `services/database.py` — versioned SQLite schema and local dataset
  repository.
- `services/reporting.py` — downloadable HTML summaries from the selected
  dataset.
- `utils/ui.py` — shared presentation helpers.
- `tests/` — deterministic climate, repository, report, and AppTest coverage.

## Local dataset storage

The Data Management page can save the current dataset to the local library.
SQLite stores metadata and column names; dataset contents remain as separate
files under `data/datasets/`. The saved library is available through the
“Dataset tersimpan” data source and can be removed from Data Management.
Identical content is saved only once.
Uploaded datasets are validated in CSV, XLSX, XLS, JSON, and Parquet formats.
The default file-size cap is 25 MB; the uploader and saved-dataset limit must
be configured together when changing it.

The Data Management page also exports an HTML report with location, source,
date coverage, data-quality counts, and summary statistics calculated from the
selected dataset.

By default, the database is `data/agroclimate.sqlite3`. To override its
location, set `AGROCLIMATE_DB_PATH`; `AGROCLIMATE_DATA_DIR` changes the default
data directory. The default upload and saved-dataset size limit is 25 MB. To
change it, set both `AGROCLIMATE_MAX_UPLOAD_MB` and
`STREAMLIT_SERVER_MAX_UPLOAD_SIZE` to the same value. `.env.example` lists
these optional values. The app does not load `.env` automatically; set
variables in the process environment or your deployment configuration.

This is local, single-profile storage without authentication or cross-device
sync. Keep backups of files you need; deleting a library entry also deletes
its stored CSV.

## Public deployment on Vercel

The repository includes `Dockerfile.vercel` for Vercel's Container Runtime.
In Vercel, import the GitHub repository and deploy from its root. Set the
environment variable `AGROCLIMATE_ENABLE_DATA_LIBRARY=false` for Production
and redeploy. This hides shared save/load/delete controls; users can still
upload a file for analysis during their session. Vercel container files are
temporary, so the SQLite library must not be used as durable storage. If the
library is needed later, connect it to a hosted database and object storage.

Vercel's Container Runtime is currently in Beta. Validate the first deployment
and test the app's location search, upload, charts, and downloads on its public
URL before sharing it broadly. Do not upload private or sensitive datasets to
a public instance.

## Data and interpretation limits

- Provider results depend on the selected coordinates and the coverage of the
  external services. The app does not fabricate replacement weather data.
- The seven-day outlook is a provider weather-model forecast, not an
  AgroClimate-trained model.
- Climate Analysis has an experimental seasonal-regression projection. It
  requires at least 1,000 valid daily observations, is evaluated on three
  chronological 90-observation holdouts against a training-mean baseline, and only
  displays future values when its holdout MAE is lower. It is not a weather
  forecast or a trained nonlinear ML model.
- Crop screening compares annual mean temperature and total rainfall with
  broad reference ranges. It is not a probability, yield forecast, or official
  land-suitability assessment.
- Crop ranges are general heuristics, not region- or variety-specific official
  agronomic guidance. No trained machine-learning or yield predictions are
  currently provided.
