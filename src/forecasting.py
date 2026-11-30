"""
Tourism demand forecasting.

Models compared on a hold-out window (last `config.TEST_MONTHS` months):
  1. Seasonal Naive        - same month last year (baseline)
  2. Holt-Winters          - exponential smoothing, damped trend + seasonality
                             (trained on post-border-reopening data only)
  3. SARIMAX + COVID dummy - seasonal ARIMA on log arrivals with an intervention
                             variable for the border-closure months
  4. Random Forest         - scikit-learn regressor on lag / calendar features,
                             forecast recursively

The model with the lowest MAPE on the hold-out window is refitted on all data
and used for the future forecast.
"""
from __future__ import annotations
import warnings
from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX
import config
warnings.filterwarnings("ignore")
Z80 = 1.2816  
@dataclass
class ForecastResult:
    model: str
    forecast: pd.DataFrame       
    fitted_test: pd.Series | None = None
def covid_dummy(index: pd.DatetimeIndex) -> pd.Series:
    return pd.Series(((index >= config.COVID_START) & (index <= config.COVID_END)).astype(float), index=index)
def _future_index(series: pd.Series, h: int) -> pd.DatetimeIndex:
    return pd.date_range(series.index[-1] + pd.offsets.MonthBegin(1), periods=h, freq="MS")
def _interval(fc: pd.Series, resid_std: float, h_scale=True) -> pd.DataFrame:
    steps = np.arange(1, len(fc) + 1)
    width = Z80 * resid_std * (np.sqrt(steps) if h_scale else 1)
    return pd.DataFrame({"forecast": fc.values, "lower": np.maximum(fc.values - width, 0),
                         "upper": fc.values + width}, index=fc.index)
def seasonal_naive(series: pd.Series, h: int) -> pd.DataFrame:
    idx = _future_index(series, h)
    vals = [series.get(d - pd.DateOffset(years=1), series.iloc[-1]) for d in idx]
    vals = [series.iloc[-12 + (i % 12)] if i >= 12 else v for i, v in enumerate(vals)]
    fc = pd.Series(vals, index=idx, dtype=float)
    resid = (series - series.shift(12)).dropna()
    resid = resid[~covid_dummy(resid.index).astype(bool)]
    return _interval(fc, resid.std() if len(resid) else 0, h_scale=False)


def holt_winters(series: pd.Series, h: int) -> pd.DataFrame:
    s = series[series.index > config.COVID_END]          
    if len(s) < 2 * config.SEASONAL_PERIOD + 2:
        s = series[~covid_dummy(series.index).astype(bool)]
    s = s.clip(lower=1)
    model = ExponentialSmoothing(s, trend="add", damped_trend=True, seasonal="mul",
                                 seasonal_periods=config.SEASONAL_PERIOD,
                                 initialization_method="estimated").fit(optimized=True)
    idx = _future_index(series, h)
    
    steps = len(pd.date_range(s.index[-1] + pd.offsets.MonthBegin(1), idx[-1], freq="MS"))
    fc = model.forecast(steps)
    fc.index = pd.date_range(s.index[-1] + pd.offsets.MonthBegin(1), periods=steps, freq="MS")
    fc = fc.reindex(idx)
    return _interval(fc, np.std(model.resid))
def sarimax(series: pd.Series, h: int) -> pd.DataFrame:
    y = np.log1p(series)
    exog = covid_dummy(series.index)
    model = SARIMAX(y, exog=exog, order=(1, 1, 1), seasonal_order=(0, 1, 1, config.SEASONAL_PERIOD),
                    enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)
    idx = _future_index(series, h)
    pred = model.get_forecast(h, exog=covid_dummy(idx).values.reshape(-1, 1))
    ci = pred.conf_int(alpha=0.2)
    cap = np.log1p(series.max() * 5)          
    return pd.DataFrame({"forecast": np.expm1(np.minimum(pred.predicted_mean.values, cap)),
                         "lower": np.maximum(np.expm1(np.minimum(ci.iloc[:, 0].values, cap)), 0),
                         "upper": np.expm1(np.minimum(ci.iloc[:, 1].values, cap))}, index=idx)
def _features(series: pd.Series) -> pd.DataFrame:
    df = pd.DataFrame({"y": series})
    for lag in (1, 2, 3, 12):
        df[f"lag_{lag}"] = df["y"].shift(lag)
    df["roll_3"] = df["y"].shift(1).rolling(3).mean()
    df["month"] = df.index.month
    df["covid"] = covid_dummy(df.index)
    df["t"] = np.arange(len(df))
    return df
def random_forest(series: pd.Series, h: int) -> pd.DataFrame:
    df = _features(series).dropna()
    X, y = df.drop(columns="y"), df["y"]
    rf = RandomForestRegressor(n_estimators=400, min_samples_leaf=2, random_state=42).fit(X, y)
    resid_std = np.std(y - rf.predict(X)) * 1.5   
    hist = series.copy()
    preds = []
    for d in _future_index(series, h):
        hist.loc[d] = np.nan
        row = _features(hist).iloc[[-1]].drop(columns="y")
        p = float(rf.predict(row)[0])
        hist.loc[d] = p
        preds.append(p)
    return _interval(pd.Series(preds, index=_future_index(series, h)), resid_std)
MODELS = {
    "Seasonal Naive": seasonal_naive,
    "Holt-Winters": holt_winters,
    "SARIMAX (COVID dummy)": sarimax,
    "Random Forest": random_forest,
}

# ---------------------------------------------------------------------------
# Evaluation and final forecast
# ---------------------------------------------------------------------------
def metrics(actual: pd.Series, pred: pd.Series) -> dict:
    a, p = actual.values.astype(float), pred.values.astype(float)
    return {
        "MAE": mean_absolute_error(a, p),
        "RMSE": float(np.sqrt(mean_squared_error(a, p))),
        "MAPE %": float(np.mean(np.abs((a - p) / np.where(a == 0, np.nan, a))) * 100),
    }
def evaluate(series: pd.Series, test_months: int = config.TEST_MONTHS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train on all but the last `test_months`, score each model on the hold-out."""
    series = series.asfreq("MS").fillna(0).astype(float)
    train, test = series.iloc[:-test_months], series.iloc[-test_months:]
    rows, preds = [], {"Actual": test}
    for name, fn in MODELS.items():
        try:
            fc = fn(train, test_months)["forecast"]
            fc.index = test.index
            preds[name] = fc
            rows.append({"Model": name, **metrics(test, fc)})
        except Exception as exc:  
            rows.append({"Model": name, "MAE": np.nan, "RMSE": np.nan, "MAPE %": np.nan, "Error": str(exc)})
    scores = pd.DataFrame(rows).sort_values("MAPE %").reset_index(drop=True)
    return scores, pd.DataFrame(preds)


def forecast(series: pd.Series, model: str | None = None, horizon: int = config.FORECAST_HORIZON,
             scores: pd.DataFrame | None = None) -> ForecastResult:
    """Forecast `horizon` months with the chosen (or best-scoring) model, refitted on all data."""
    series = series.asfreq("MS").fillna(0).astype(float)
    if model is None:
        scores = scores if scores is not None else evaluate(series)[0]
        model = scores.dropna(subset=["MAPE %"]).iloc[0]["Model"]
    return ForecastResult(model=model, forecast=MODELS[model](series, horizon))
def demand_outlook(series: pd.Series, fc: pd.DataFrame) -> pd.DataFrame:
    """Compare each forecast month with the same month a year earlier (actual or forecast)."""
    combined = pd.concat([series, fc["forecast"]])
    out = fc[["forecast"]].copy()
    out["same_month_last_year"] = [combined.get(d - pd.DateOffset(years=1), np.nan) for d in fc.index]
    out["change %"] = (out["forecast"] / out["same_month_last_year"] - 1) * 100
    out["outlook"] = pd.cut(out["change %"], [-np.inf, -5, 5, np.inf],
                            labels=["Decrease", "Stable", "Increase"])
    return out


def annual_projection(monthly: pd.DataFrame, annual: pd.DataFrame, year: int) -> dict | None:
    """
    Full-year projection for a partial year with the seasonal-ratio method:
        projected = YTD(year) x  FullYear(year-1) / YTD(year-1, same months)
    i.e. assume the rest of the year follows last year's seasonal pattern.
    Returns per visitor type: ytd, projected, previous full year, growth %.
    """
    cur = monthly[monthly["year"] == year]
    n = cur["month"].nunique()
    if n == 0 or n == 12:
        return None
    prev_m = monthly[monthly["year"] == year - 1]
    out = {}
    for vt in ("Domestic", "International"):
        ytd = cur.loc[cur["visitor_type"] == vt, "arrivals"].sum()
        if prev_m["month"].nunique() == 12:
            p = prev_m[prev_m["visitor_type"] == vt]
            prev_full, prev_ytd = p["arrivals"].sum(), p.loc[p["month"] <= n, "arrivals"].sum()
        else:
            a = annual[(annual["year"] == year - 1) & (annual["visitor_type"] == vt)]
            prev_full = a.loc[a["months_covered"] == 12, "arrivals"].sum()
            prev_ytd = a.loc[a["months_covered"] == n, "arrivals"].sum()
        if not prev_full or not prev_ytd:
            return None
        proj = ytd * prev_full / prev_ytd
        out[vt] = {"ytd": ytd, "projected": proj, "previous": prev_full,
                   "growth %": (proj / prev_full - 1) * 100, "ratio": prev_full / prev_ytd}
    out["Total"] = {k: out["Domestic"][k] + out["International"][k] for k in ("ytd", "projected", "previous")}
    out["Total"]["growth %"] = (out["Total"]["projected"] / out["Total"]["previous"] - 1) * 100
    out["months"] = n
    return out
