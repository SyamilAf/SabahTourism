# Sabah Tourism Analytics

A Streamlit website and data pipeline for analysing tourism in Sabah, Malaysia. It collects official statistics, validates them against each publication's own totals, stores them in SQLite, and presents visitor arrivals, hotel demand and supply, Google search interest, and tourism demand forecasts.

Built for the Big Data Analytics assignment (KP44702), Topic 10: Tourism Analytics in Sabah.

## Data sources

| Source | Publisher | What it provides |
|---|---|---|
| Visitor Arrivals By Nationality (PDF) | Sabah Tourism Board (STB) | Monthly arrivals by nationality, 2021 to Aug 2026 |
| Regional Tourism Satellite Account Sabah 2024 (PDF) | DOSM, with NAPIC, MOTAC and STB | Hotels and rooms, hotel guests, domestic tourism, length of stay, spending |
| Google Trends exports (CSV) | Google | Search interest in "sabah" over time, by state, and related queries |
| OpenDOSM API | DOSM (data.gov.my) | Domestic tourism by state |

The official files are in [`data/official/`](data/official/). The database is built from them automatically the first time the website starts.

## Website pages

- **Home**: headline figures for Sabah tourism
- **Visitors**: source markets by nationality and region, and their growth
- **Trends**: monthly patterns, seasonality, yearly growth, domestic tourism
- **Hotels**: hotel guests, room supply, length of stay and spending
- **Search trends**: Google search interest, top places and themes
- **Outlook**: full-year projection and model-based forecasts
- **About**: sources, quality checks and methodology

## Getting started

Requires Python 3.11 or newer (developed on 3.14).

```bash
git clone https://github.com/SyamilAf/SabahTourism.git
cd SabahTourism
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

Run the website:

```bash
python -m streamlit run app.py
```

It opens at http://localhost:8501. On first start it creates `data/sabah_tourism.db` from the files in `data/official/` and starts a background job that checks the official sources for updates every month.

## Backend commands

```bash
python manage.py status       # row counts per table and last update per source
python manage.py load         # load every file in data/official/
python manage.py load FILE    # load specific PDF / CSV / XLSX files
python manage.py update       # collect from the online sources now
python manage.py logs 20      # last 20 update log entries
python manage.py reset        # delete the database and rebuild it from data/official/
python manage.py scheduler    # run the monthly update in the foreground
```

There is also an admin console for uploading files and viewing logs:

```bash
python -m streamlit run admin.py --server.port 8502
```

> **Note:** the admin console checks the password against `config.ADMIN_PASSWORD`, which is not yet defined in `config.py`. Add it before signing in.

## How it works

```
collect -> save raw copy -> clean and validate -> load (upsert) -> log
```

1. **Collect** ([`src/collectors.py`](src/collectors.py)): download from the STB website and the DOSM API, or read files from `data/official/`. A timestamped copy of every raw file goes to `data/raw/`.
2. **Parse** ([`src/stb_pdf.py`](src/stb_pdf.py), [`src/rtsa_pdf.py`](src/rtsa_pdf.py), [`src/gtrends.py`](src/gtrends.py)): extract tables from the PDFs and Google Trends exports. Each table is checked against its published "Total" row.
3. **Clean** ([`src/processing.py`](src/processing.py)): standardise months, nationalities and numbers, and reject invalid rows.
4. **Load** ([`src/database.py`](src/database.py)): upsert into SQLite. When a source revises a published figure, the old value is kept in `data_revisions`.
5. **Schedule** ([`src/scheduler.py`](src/scheduler.py)): APScheduler runs the pipeline at 02:00 on the 5th of each month (Asia/Kuching time).

### Forecasting

[`src/forecasting.py`](src/forecasting.py) compares four models on the last 12 months of data and uses the one with the lowest MAPE for the forecast:

- Seasonal naive (same month last year, as a baseline)
- Holt-Winters exponential smoothing, trained on data after the borders reopened
- SARIMAX with a COVID border-closure dummy variable
- Random forest on lag and calendar features

The COVID period (March 2020 to March 2022) and forecast settings are in [`config.py`](config.py).

## Project structure

```
app.py                 public website (Streamlit)
admin.py               admin console
manage.py              backend command-line tool
config.py              data sources, schedule and forecast settings
src/                   pipeline, parsers, analytics and forecasting
views/                 website pages
static/                logo and map files
data/official/         official source files (PDF, CSV)
data/raw/              timestamped raw copies (not committed)
notebooks/             analysis notebooks
report/                report notes
tests/                 pytest tests
```

## Notebooks and tests

```bash
pip install -r requirements-dev.txt
jupyter notebook notebooks/stage6_data_analysis.ipynb
python -m pytest -q
```
