"""
Central configuration for the Sabah Tourism Analytics system.

Edit the values here (data source URLs, schedule, forecast settings) instead of
hard-coding them inside the modules.
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"            # untouched copies of every downloaded / uploaded file
OFFICIAL_DIR = DATA_DIR / "official"  # drop official STB PDFs / CSV / XLSX here; loaded on start-up
DB_PATH = DATA_DIR / "sabah_tourism.db"

for _d in (DATA_DIR, RAW_DIR, OFFICIAL_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Data sources
# ---------------------------------------------------------------------------
# Each source has a unique code. `method` tells the pipeline how to collect it:
#   api      -> JSON API (requests)
#   web      -> HTML page containing statistics tables (pandas.read_html)
#   file     -> CSV / XLSX loaded from data/official
DATA_SOURCES = {
    "STB_WEB": {
        "name": "Sabah Tourism Board - Visitor Arrivals By Nationality (PDF reports)",
        "organisation": "Sabah Tourism Board (STB)",
        "url": "https://www.sabahtourism.com/statistics/",
        "method": "web",
        "frequency": "Monthly",
        "description": "Monthly visitor arrivals by nationality (PDF reports, source: Immigration Dept Sabah).",
    },
    "DOSM_RTSA": {
        "name": "DOSM - Regional Tourism Satellite Account (RTSA) Sabah",
        "organisation": "Department of Statistics Malaysia (DOSM), with NAPIC, MOTAC and STB",
        "url": "https://www.dosm.gov.my",
        "method": "file",
        "frequency": "Annual",
        "description": "Hotels & rooms (NAPIC), hotel guests (MOTAC), domestic tourism, length of stay, "
                       "accommodation spending and annual visitor arrivals by nationality.",
    },
    "GOOGLE_TRENDS": {
        "name": "Google Trends - search interest for 'sabah' (Tourist destinations)",
        "organisation": "Google Trends",
        "url": "https://trends.google.com/trends/explore?geo=MY&q=sabah",
        "method": "file",
        "frequency": "On demand (export)",
        "description": "Relative search interest (0-100) over time, by state, and top / rising related "
                       "searches made in Malaysia.",
    },
    "DOSM_API": {
        "name": "OpenDOSM / data.gov.my - Tourism datasets",
        "organisation": "Department of Statistics Malaysia (DOSM)",
        # data.gov.my public API. The dataset id is configurable below.
        "url": "https://api.data.gov.my/data-catalogue",
        "method": "api",
        "frequency": "Annual / Monthly",
        "description": "Supporting statistics (domestic tourism by state, national arrivals).",
    },
    "MANUAL_UPLOAD": {
        "name": "Manual upload (CSV / Excel)",
        "organisation": "Project team",
        "url": "",
        "method": "file",
        "frequency": "Ad hoc",
        "description": "Officially published files uploaded when automatic retrieval is unavailable.",
    },
}

# Direct links to STB "Visitor Arrivals By Nationality" PDF reports. The automatic
# collector downloads these AND any 'visitor...pdf' linked from the statistics page.
# Paste the link of each report here (right-click the PDF on sabahtourism.com -> Copy link).
STB_PDF_URLS: list[str] = []

# data.gov.my dataset ids queried by the API collector. A dataset is filtered to
# Sabah when it has a `state` column.
DOSM_DATASETS = {
    "domestic_tourism": "domestic_tourism_state",   # adjust if DOSM renames the dataset
}

# Google Trends: term used when an export file does not name it (related-queries files)
GTRENDS_KEYWORD = "sabah"

HTTP_TIMEOUT = 30
HTTP_HEADERS = {"User-Agent": "SabahTourismAnalytics/1.0 (university project)"}

# ---------------------------------------------------------------------------
# Scheduler
# ---------------------------------------------------------------------------
# Cron-style schedule for the automatic update (default: 02:00 on the 5th of every month).
SCHEDULE = {"day": "5", "hour": "2", "minute": "0"}
SCHEDULER_TIMEZONE = "Asia/Kuching"

# ---------------------------------------------------------------------------
# Forecasting
# ---------------------------------------------------------------------------
FORECAST_HORIZON = 12         
TEST_MONTHS = 12               
SEASONAL_PERIOD = 12

COVID_START = "2020-03-01"
COVID_END = "2022-03-31"       
