"""Run with:  python -m pytest -q"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from src import analytics, database, forecasting, pipeline, processing  # noqa: E402


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "RAW_DIR", tmp_path)
    database.init_db()


def test_long_format_cleaning_rejects_bad_rows():
    raw = pd.DataFrame({
        "Year": [2024, 2024, 2024, 2024, 2024, 2024],
        "Month": ["Jan", "1", "Feb", "Mar", "13", "Jan"],
        "Nationality": ["Korea", "PRC", "Malaysian", "Japan", "Japan", "TOTAL"],
        "Arrivals": ["1,200", 3000, 50000, -5, 10, 99999],
    })
    clean, rep = processing.clean_arrivals(raw)
    assert set(clean["country"]) == {"South Korea", "China", "Malaysia"}
    assert clean.loc[clean["country"] == "South Korea", "arrivals"].item() == 1200
    assert clean.loc[clean["country"] == "Malaysia", "visitor_type"].item() == "Domestic"
    reasons = {r for _, r in rep.rejected}
    assert "negative arrivals" in reasons and "invalid or missing month" in reasons
    assert 99999 not in clean["arrivals"].values            # total row removed


def test_wide_format_and_summary_format():
    wide = pd.DataFrame({"Country": ["China", "Brunei"], "Jan": [100, 10], "Feb": [200, 20], "Mar": [300, 30]})
    clean, _ = processing.clean_arrivals(wide, default_year=2023)
    assert len(clean) == 6 and clean["year"].eq(2023).all()

    summ = pd.DataFrame({"year": [2023, 2023], "month": [1, 2], "domestic": [5, 6], "international": [7, 8]})
    clean, _ = processing.clean_arrivals(summ)
    assert clean.groupby("visitor_type")["arrivals"].sum().to_dict() == {"Domestic": 11, "International": 15}


def test_future_periods_rejected():
    raw = pd.DataFrame({"year": [2099], "month": [1], "country": ["China"], "arrivals": [1]})
    clean, rep = processing.clean_arrivals(raw)
    assert clean.empty and rep.rejected[0][1] == "period is in the future"


def test_duplicates_skipped_and_revisions_preserved():
    raw = pd.DataFrame({"year": [2024], "month": [5], "country": ["China"], "arrivals": [1000]})
    clean, _ = processing.clean_arrivals(raw)
    assert database.upsert_arrivals(clean, "MANUAL_UPLOAD")["inserted"] == 1
    assert database.upsert_arrivals(clean, "MANUAL_UPLOAD")["skipped"] == 1     # duplicate
    clean["arrivals"] = 1100                                                     # revised figure
    assert database.upsert_arrivals(clean, "MANUAL_UPLOAD")["updated"] == 1
    rev = database.load_revisions()
    assert rev.iloc[0]["old_value"] == 1000 and rev.iloc[0]["new_value"] == 1100
    assert len(database.load_arrivals()) == 1


def test_upload_pipeline_logs():
    csv = b"year,month,country,arrivals\n2024,1,Malaysia,100\n2024,1,China,50\n2024,1,,7\n"
    r = pipeline.ingest_upload(csv, "test.csv")
    assert r["status"] == "success" and r["stats"]["inserted"] == 2 and r["stats"]["rejected"] == 1
    logs = database.load_logs()
    assert logs.iloc[0]["status"] == "success" and logs.iloc[0]["trigger_type"] == "upload"


def test_bad_upload_is_logged_not_raised():
    r = pipeline.ingest_upload(b"foo,bar\n1,2\n", "bad.csv")
    assert r["status"] == "failed"
    assert database.load_logs().iloc[0]["status"] == "failed"


OFFICIAL_DIR = Path(__file__).resolve().parents[1] / "data" / "official"


@pytest.mark.skipif(len(list(OFFICIAL_DIR.glob("visitor-*.pdf"))) < 4, reason="STB reports not in data/official")
def test_analytics_and_forecast_on_official_data():
    for f in sorted(OFFICIAL_DIR.glob("visitor-*.pdf")):
        pipeline.ingest_upload(f.read_bytes(), f.name)
    df = database.load_arrivals()
    k = analytics.kpis(df, 2024)
    assert k["total"] == k["domestic"] + k["international"] > 0
    si = analytics.seasonal_index(df)
    assert len(si) == 12 and abs(si["index"].mean() - 100) < 1
    s = analytics.monthly_totals(df)["Total"]
    scores, preds = forecasting.evaluate(s, test_months=12)
    assert scores["MAPE %"].notna().all() and len(preds) == 12
    fr = forecasting.forecast(s, horizon=6, scores=scores)
    assert len(fr.forecast) == 6 and (fr.forecast["lower"] <= fr.forecast["upper"]).all()


STB_PDF = OFFICIAL_DIR / "visitor-jan-aug-2026_gross.pdf"


def test_stb_pdf_parser_matches_report_totals():
    from src import stb_pdf
    df, notes = stb_pdf.parse_pdf(STB_PDF.read_bytes())
    assert "check: countries sum to Total International OK" in notes
    assert "check: International + Malaysian = Grand Total OK" in notes
    assert df["month"].max() == 8                                   # Sep-Dec zeros not loaded
    assert "ASIA" not in set(df["country"]) and "SOUTHEAST ASIA" not in set(df["country"])
    jan = df[df["month"] == 1].groupby("visitor_type")["arrivals"].sum()
    assert jan["International"] == 122_281 and jan["Domestic"] == 169_762
    assert df.loc[(df["country"] == "China") & (df["month"] == 2), "arrivals"].item() == 113_576


def test_stb_pdf_upload_is_idempotent():
    r = pipeline.ingest_upload(STB_PDF.read_bytes(), STB_PDF.name)
    assert r["status"] == "success", r["message"]
    df = database.load_arrivals()
    assert set(df["source_code"]) == {"STB_WEB"}
    assert int(df["arrivals"].sum()) == 2_556_823                    # GRAND TOTAL (GROSS) Jan-Aug
    assert df.loc[df["country"] == "Taiwan", "region"].iloc[0] == "Northeast Asia"
    again = pipeline.ingest_upload(STB_PDF.read_bytes(), STB_PDF.name)
    n_annual = len(database.load_table("annual_arrivals"))
    assert again["status"] == "no_change" and again["stats"]["skipped"] == len(df) + n_annual


def test_stb_pdf_previous_year_columns_become_annual_rows():
    pipeline.ingest_upload(STB_PDF.read_bytes(), STB_PDF.name)
    a = database.load_table("annual_arrivals")
    full = a[(a["year"] == 2025) & (a["months_covered"] == 12)].groupby("visitor_type")["arrivals"].sum()
    assert full["International"] == 1_498_709 and full["Domestic"] == 2_295_000
    ytd = a[(a["year"] == 2025) & (a["months_covered"] == 8)]["arrivals"].sum()
    assert ytd == 2_456_412                                          # 2025 Jan-Aug grand total in the report
    m, an = database.load_arrivals(), database.load_table("annual_arrivals")
    h = analytics.headline(m, an, 2026)
    assert round(h["total_growth"], 1) == 4.1                        # matches the report's growth column


RTSA_PDF = Path(__file__).resolve().parents[1] / "data" / "official" / "RTSA_Sabah_2024.pdf"


@pytest.mark.skipif(not RTSA_PDF.exists(), reason="RTSA report not in data/official")
def test_rtsa_report_loads_hotel_tables_and_passes_checks():
    from src import hotels
    r = pipeline.ingest_upload(RTSA_PDF.read_bytes(), RTSA_PDF.name)
    assert r["status"] == "success" and r["source"] == "DOSM_RTSA"
    assert "MISMATCH" not in r["message"] and r["message"].count("OK") >= 6
    g = hotels.guests_table(database.load_table("hotel_guests"))
    assert g.loc[2024, "Total"] == 7_393_100 and g.loc[2024, "International"] == 3_136_000
    s = hotels.supply_totals(database.load_table("hotel_supply"))
    assert (s.loc[2024, "hotels"], s.loc[2024, "rooms"]) == (424, 24_329)
    ind = database.load_table("tourism_indicators")
    assert hotels.indicator(ind, "Average length of stay")[2024] == 3.01
    a = database.load_table("annual_arrivals")
    assert a[(a["year"] == 2024)]["arrivals"].sum() == 3_147_480     # Total visitor arrivals to Sabah 2024
    assert set(a["country"]) >= {"Taiwan", "Vietnam", "United States", "UK & Ireland"}  # names harmonised


OFFICIAL = Path(__file__).resolve().parents[1] / "data" / "official"
GT_FILES = sorted(OFFICIAL.glob("*_MY_*.csv"))


@pytest.mark.skipif(len(GT_FILES) < 4, reason="Google Trends exports not in data/official")
def test_google_trends_exports_load_as_snapshot():
    from src import search
    for f in GT_FILES:
        r = pipeline.ingest_upload(f.read_bytes(), f.name)
        assert r["status"] == "success" and r["source"] == "GOOGLE_TRENDS", r["message"]
        assert "MISMATCH" not in r["message"]
    si = database.load_latest_snapshot("search_interest")
    assert len(si) == 61 and si["interest"].max() == 100
    assert si.loc[si["period"] == "2026-11-01", "partial"].item() == 1      # export ended 9 Nov 2026
    assert si.loc[si["period"] == "2021-11-01", "partial"].item() == 1      # export started 9 Nov 2021
    q = database.load_latest_snapshot("search_queries")
    assert set(q["list_type"]) == {"top", "rising"} and q["breakout"].sum() == 15
    assert q.loc[(q["list_type"] == "top") & (q["query"] == "club med sabah"), "change_pct"].item() == 1450
    s = search.series(si)
    assert search.summary(s)["peak_month"] == pd.Timestamp("2022-03-01")
    assert search.theme("homestay kundasang") == "Accommodation" and search.theme("sabah fc") == "Not tourism"
    again = pipeline.ingest_upload(GT_FILES[0].read_bytes(), GT_FILES[0].name)
    assert again["status"] == "no_change"


def test_non_trends_csv_is_not_mistaken_for_trends():
    from src import gtrends
    assert gtrends.kind_of(b"year,month,country,arrivals\n2024,1,China,5\n") is None


STB_YEARS = {2021: (363_901, 7_286), 2022: (1_447_639, 280_101), 2023: (1_754_797, 858_475),
             2024: (1_882_932, 1_264_548), 2025: (2_295_000, 1_498_709)}


@pytest.mark.parametrize("year", sorted(STB_YEARS))
def test_stb_yearly_reports_match_published_totals(year):
    """Older layouts: 'Visitors Arrival' title, Middle East without countries, N/A months (2024-2025)."""
    from src import stb_pdf
    f = OFFICIAL / f"visitor-jan-dec-{year}_gross.pdf"
    if not f.exists():
        pytest.skip(f"{f.name} not in data/official")
    df, notes = stb_pdf.parse_pdf(f.read_bytes())
    assert not any("MISMATCH" in n for n in notes), notes
    assert df["month"].nunique() == 12
    t = df.groupby("visitor_type")["arrivals"].sum()
    assert (t["Domestic"], t["International"]) == STB_YEARS[year]      # = DOSM RTSA annual figures
