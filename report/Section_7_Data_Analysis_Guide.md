# Section 7.0 – Data Analysis: Screenshot Map and Report Text

**How to use this file**
- Lines starting with 📸 are instructions for you: what to screenshot and where to put it.
- Everything in the normal paragraphs and tables is report text. You can paste it into the report.
- Every number here comes from the executed notebook `notebooks/stage6_data_analysis.ipynb`.

---

## 0. Before you screenshot (one-time setup)

1. Open `notebooks/stage6_data_analysis.ipynb` in VS Code.
2. Top-right **Select Kernel** → **Python Environments** → choose `.venv` (the project's environment). I installed `ipykernel` into `.venv` for this.
3. Click **Run All**. Each code cell then shows its execution number `[1]`, `[2]`, … on the left. Keep that number visible in every screenshot, because it proves the code was executed.
4. Every notebook cell starts with a comment such as `# Figure 7.13 - ...`. That comment is the figure number to use in the report.
5. For screenshots of the source modules (`src/*.py`):
   - Keep the editor tab with the file name and the line numbers visible.
   - Use `Ctrl + -` to zoom out until the whole function fits.
   - Your lecturer wants whole functions, so use the full line ranges given below. Split a long range over two screenshots rather than cropping it.
6. Use `Win + Shift + S` (Snipping Tool) and save as PNG. Before snipping a wide output table (Figures 7.7, 7.22), collapse the left sidebar with `Ctrl + B`.

**Figures in total: 46** (14 source-code screenshots + 2 setup cells + 30 notebook cells with code and output).

| Figure | What to screenshot | Goes in |
|---|---|---|
| 7.1–7.2 | Notebook: setup cells | 7.0 intro |
| 7.3–7.5 | `src/analytics.py` lines 13–37, 172–201, 204–266 | 7.1.2 |
| 7.6–7.10 | Notebook: cells "Figure 7.6" to "Figure 7.10" | 7.1.2 |
| 7.11–7.12 | `src/analytics.py` lines 76–98, 269–281 | 7.2.2 |
| 7.13–7.17 | Notebook cells | 7.2.2 |
| 7.18 | `src/analytics.py` lines 101–134 | 7.3.2 |
| 7.19–7.23 | Notebook cells | 7.3.2 |
| 7.24–7.25 | `src/hotels.py` lines 1–47, 50–112 | 7.4.2 |
| 7.26–7.29 | Notebook cells | 7.4.2 |
| 7.30–7.32 | `src/search.py` lines 1–48, 51–94, 97–155 | 7.5.2 |
| 7.33–7.36 | Notebook cells | 7.5.2 |
| 7.37 | `config.py` lines 95–105 | 7.6.2 |
| 7.38–7.40 | `src/forecasting.py` lines 1–67, 70–133, 136–216 | 7.6.2 |
| 7.41–7.46 | Notebook cells | 7.6.2 |

For notebook figures, one screenshot contains the code cell **and** its output directly underneath. That matches what the template asks for ("code and executed output"). Under each "Analysis Output" heading (7.x.3), retype the summary table given here as a proper Word/Docs table so the key numbers are easy to read.

---

## 7.0 Opening paragraph (new, place directly under the "7.0 STAGE 6: DATA ANALYSIS" heading)

The analysis was executed in a Jupyter notebook (`stage6_data_analysis.ipynb`). The notebook imports the same Python modules that drive the Streamlit dashboard, so every value reported in this chapter can be traced to executed code and matches the dashboard. Data manipulation and aggregation use **pandas** and **NumPy**. Statistical testing, regression and correlation use **SciPy** (`scipy.stats`). Time-series decomposition and the statistical forecasting models use **statsmodels**. The machine-learning model and the error metrics use **scikit-learn**. Figure 7.1 shows the libraries and versions. Figure 7.2 shows the cleaned datasets being loaded from the project's SQLite database, which the extraction stage (Section 5.0) populated.

📸 **Figure 7.1:** Notebook cell `# Figure 7.1` (libraries and versions) with its output.
📸 **Figure 7.2:** Notebook cell `# Figure 7.2` (loading datasets) with its output.

Seven tables are loaded:
- monthly visitor arrivals by nationality (2,496 records);
- annual and year-to-date arrivals (244);
- hotel guests (20);
- hotel supply (65);
- other tourism indicators (119);
- Google Trends interest over time (61);
- related search queries (100).

---

## 7.1 Visitor Arrival Analysis

### 7.1.2 Code Execution

📸 **Figure 7.3:** `src/analytics.py` lines **13–37** (`monthly_totals`, `yearly_totals`)
📸 **Figure 7.4:** `src/analytics.py` lines **172–201** (`yearly_combined`)
📸 **Figure 7.5:** `src/analytics.py` lines **204–266** (`same_period_previous`, `headline`). This is long, so use two screenshots.
📸 **Figures 7.6 – 7.10:** notebook cells `# Figure 7.6` to `# Figure 7.10`, each with its output.

**Code explanation (paste):**

*Data loading and structure.* The arrivals table is stored in long format: one row per month, visitor type and country. Figure 7.6 checks the quality of this table before any calculation is made:
- **No missing values** in any column.
- **No duplicates** on the composite key (period, visitor type, country).
- **No negative values.**
- **187 zero-arrival rows**, retained as genuine observations. Many come from the 2021 border-closure period and from very small markets, so replacing them would distort the analysis.
- **Coverage:** complete years from 2021 to 2025, and January–August only for 2026.
- **Market list:** grows from 32 to 42 labels in 2024 because the Sabah Tourism Board report started listing several Middle-East countries individually. Before 2024 they were reported as a single "Middle East (all)" line, and the two forms never appear in the same year, so no double-counting occurs.

*Aggregation.* `monthly_totals()` (Figure 7.3) uses `pivot_table(aggfunc="sum")` to turn the long table into one row per month, with Domestic and International columns and a derived Total. The call `asfreq("MS")` forces a continuous monthly index, so any missing month would appear explicitly instead of being skipped.

`yearly_combined()` (Figure 7.4) builds one row per year and records the basis of each figure:
- monthly data when all 12 months exist;
- the DOSM RTSA annual report for 2020, for which no monthly file is available;
- "Jan–Aug (YTD)" for the incomplete 2026 year.

Year-on-year growth is calculated only when both years are complete (`np.where(full & full.shift(1))`). The 2026 YoY value is therefore deliberately left blank instead of comparing 8 months with 12.

*Period selection and percentages.* `same_period_previous()` (Figure 7.5) uses `isin()` to restrict the previous year to the months present in the current year. This gives a like-for-like comparison of January–August 2026 against January–August 2025.

`headline()` calculates:
- growth as (current ÷ previous − 1) × 100, returning *None* when the denominator is zero or unavailable;
- the international share as international ÷ total × 100.

When it identifies the top market, it excludes aggregate labels ("Others…", "(all)"). It looks for the fastest-growing market only among markets with at least 5,000 arrivals in the base period, so very small bases do not produce misleading percentages.

*Descriptive statistics.* Figure 7.7 applies `describe()`, skewness and the coefficient of variation (CV = standard deviation ÷ mean) to the monthly totals. It does this for the full period and for the period after Malaysia reopened its borders on 1 April 2022. The statistics are computed on monthly totals rather than raw rows, because a raw row can be a single small country and would distort the distribution.

*Statistical test.* Figure 7.10 tests whether the 2026 change is statistically meaningful. It uses a paired t-test (`scipy.stats.ttest_rel`) and the non-parametric Wilcoxon signed-rank test (`scipy.stats.wilcoxon`). Each month of 2026 is paired with the same month of 2025, which removes the seasonal effect from the comparison.

### 7.1.3 Analysis Output

**Table 7.1: Visitor arrival results (Jan–Aug 2026 vs Jan–Aug 2025)**

| Indicator | Jan–Aug 2025 | Jan–Aug 2026 | Change | Growth % | Share of 2026 total |
|---|---|---|---|---|---|
| Domestic (Malaysian) | 1,426,548 | 1,456,277 | +29,729 | +2.08% | 56.96% |
| International | 1,029,864 | 1,100,546 | +70,682 | +6.86% | 43.04% |
| **Total** | **2,456,412** | **2,556,823** | **+100,411** | **+4.09%** | 100% |

**Table 7.2: Yearly arrivals and composition**

| Year | Basis | Domestic | International | Total | International share | YoY growth |
|---|---|---|---|---|---|---|
| 2020 | Annual report | 797,176 | 180,284 | 977,460 | 18.44% | – |
| 2021 | Monthly data | 363,901 | 7,286 | 371,187 | 1.96% | −62.03% |
| 2022 | Monthly data | 1,447,639 | 280,101 | 1,727,740 | 16.21% | +365.46% |
| 2023 | Monthly data | 1,754,797 | 858,475 | 2,613,272 | 32.85% | +51.25% |
| 2024 | Monthly data | 1,882,932 | 1,264,548 | 3,147,480 | 40.18% | +20.44% |
| 2025 | Monthly data | 2,295,000 | 1,498,709 | 3,793,709 | 39.51% | +20.53% |
| 2026 | Jan–Aug (YTD) | 1,456,277 | 1,100,546 | 2,556,823 | 43.04% | not comparable |

Paired tests, Jan–Aug 2026 vs 2025 (total arrivals): t = 0.44, p = 0.67; Wilcoxon p = 0.74. Only 2 of the 8 months were higher than in 2025.

### 7.1.4 Explanation of Results

**Overall scale and recovery.** Annual arrivals rose about tenfold, from 371,187 in 2021 to 3,793,709 in 2025. The +365% growth recorded in 2022 is a base effect from the reopening of borders and should not be read as normal growth. The more representative figures are 2024 and 2025, when arrivals grew by about 20% each year.

**Composition.** Malaysian visitors remain the larger segment, at 56.96% of arrivals in January–August 2026. However, the international segment is growing faster: +6.86% against +2.08% for domestic visitors. International visitors supplied 70.4% of the additional 100,411 arrivals. The international share rose from 1.96% in 2021 to 43.04% in 2026. This illustrates the distinction made in Section 7.1.1: the smaller segment is the faster-growing one.

**Volatility.** After reopening, the coefficient of variation is 22% for domestic arrivals and 48% for international arrivals. International demand therefore fluctuates far more from month to month, making it harder to plan for than domestic demand.

**Strength of the 2026 growth.** The +4.09% year-to-date growth is **not statistically significant**: paired t-test p = 0.67 and Wilcoxon p = 0.74, both well above the 0.05 threshold. Total arrivals were higher than in 2025 in only 2 of the 8 months (February +19.6% and April +76.3%). January, March and May–August were lower. The 2026 performance is therefore better described as stable with modest growth, driven by a small number of strong months, than as broad-based expansion.

**Data validity.** The year-to-date figures match the growth rates printed in the official STB report (+6.9% international, +2.1% Malaysian, +4.1% total). This confirms that the extraction and aggregation steps reproduced the source correctly.

---

## 7.2 Source-Market Analysis

### 7.2.2 Code Execution

📸 **Figure 7.11:** `src/analytics.py` lines **76–98** (`nationality_table`, `region_table`, `market_growth`)
📸 **Figure 7.12:** `src/analytics.py` lines **269–281** (`markets_by_year`)
📸 **Figures 7.13 – 7.17:** notebook cells `# Figure 7.13` to `# Figure 7.17`, each with its output.

**Code explanation (paste):**

*Market selection.* Figure 7.13 filters the arrivals table to `visitor_type == "International"` for the latest year (January–August 2026).

*Exclusion of summary rows.* Aggregate labels are not countries, so they are removed from the ranking with a text filter (`str.startswith("Other")` and `str.contains("(all)")`). In 2026 these labels are "Others", "Others Europe" and "Others Middle East". The aggregate rows are still kept in the **denominator** (1,100,546 arrivals), so each share is a share of *all* international arrivals and is not inflated.

*Grouping and ranking.* Arrivals are summed with `groupby(["country", "region"])` and sorted in descending order. Two columns are derived: share = market ÷ total international × 100, and the cumulative share.

*Concentration.* Figure 7.14 measures how concentrated demand is:
- **Herfindahl–Hirschman Index:** HHI = Σ(sᵢ²) × 10,000, where sᵢ is each named market's share. Values above 2,500 indicate a highly concentrated market.
- **Effective number of markets:** 1 ÷ Σ(sᵢ²), the number of equal-sized markets that would give the same concentration.

*Growth on comparable months.* `market_growth()` (Figure 7.11) builds a country × year pivot that uses only the months available in 2026, so January–August is compared with January–August. Growth is calculated with `np.where(previous > 0, …)` to avoid division by zero. Figure 7.16 keeps markets with at least 5,000 arrivals in the base period. It also adds each market's **contribution to growth**: its change ÷ the net change in international arrivals.

*Change over time.* `markets_by_year()` (Figure 7.12) combines the annual-report year (2020) with the monthly years (2021–2026) into one table. Figure 7.17 then calculates each top market's share year by year.

### 7.2.3 Analysis Output

**Table 7.3: Top international source markets, Jan–Aug 2026**

| Rank | Market | Region | Arrivals | Share of international | Cumulative |
|---|---|---|---|---|---|
| 1 | China | Northeast Asia | 578,681 | 52.58% | 52.58% |
| 2 | Brunei | Southeast Asia | 130,201 | 11.83% | 64.41% |
| 3 | South Korea | Northeast Asia | 91,074 | 8.28% | 72.69% |
| 4 | Indonesia | Southeast Asia | 81,860 | 7.44% | 80.13% |
| 5 | UK & Ireland | Europe | 26,868 | 2.44% | 82.57% |
| 6 | Singapore | Southeast Asia | 26,603 | 2.42% | 84.98% |
| 7 | Taiwan | Northeast Asia | 21,155 | 1.92% | 86.91% |
| 8 | Philippines | Southeast Asia | 18,698 | 1.70% | 88.61% |
| 9 | Australia | Oceania | 17,436 | 1.58% | 90.19% |
| 10 | United States | North America | 14,123 | 1.28% | 91.47% |

Concentration: HHI = **3,137** (highly concentrated); effective number of markets = **3.19**. Regions: Northeast Asia 64.06%, Southeast Asia 23.84%, Europe 7.11%, Oceania 1.80%, North America 1.74%.

**Table 7.4: Market growth, Jan–Aug 2026 vs Jan–Aug 2025 (selected markets)**

| Market | 2025 | 2026 | Change | Growth | Contribution to net international growth |
|---|---|---|---|---|---|
| China | 476,079 | 578,681 | +102,602 | +21.55% | 148.6% |
| Japan | 11,042 | 14,106 | +3,064 | +27.75% | 4.4% |
| Australia | 14,545 | 17,436 | +2,891 | +19.88% | 4.2% |
| Singapore | 22,803 | 26,603 | +3,800 | +16.66% | 5.5% |
| Brunei | 137,781 | 130,201 | −7,580 | −5.50% | −11.0% |
| Indonesia | 90,654 | 81,860 | −8,794 | −9.70% | −12.7% |
| Taiwan | 26,031 | 21,155 | −4,876 | −18.73% | −7.1% |
| South Korea | 122,606 | 91,074 | −31,532 | −25.72% | −45.7% |

### 7.2.4 Explanation of Results

**High dependence on one market.** International arrivals to Sabah are highly concentrated:
- China alone supplies 52.58% of international arrivals.
- The top four markets (China, Brunei, South Korea and Indonesia) supply 80.13%.
- The HHI of 3,137 is well above the 2,500 threshold for a highly concentrated market.
- The effective number of markets is 3.19, so Sabah's international demand behaves as if it came from only about three equal-sized markets.

By region, Northeast Asia accounts for 64% and Southeast Asia for 24%. Long-haul regions (Europe, Oceania and North America) together account for only about 10.6%.

**Growth rests on China.** China added 102,602 arrivals, which is **148.6% of the net international increase**. Without China, international arrivals would have *fallen*. South Korea (−25.7%, −31,532 arrivals), Indonesia (−9.7%), Taiwan (−18.7%) and Brunei (−5.5%) all declined. Several smaller markets grew strongly but from low bases: Japan +27.7%, France +21.0%, Australia +19.9%, Singapore +16.7%, India +14.6% and Germany +14.2%.

**The concentration has increased over time** (Figure 7.17):
- China's share rose from 2.31% in 2022 to 9.17% (2023), 35.87% (2024), 43.87% (2025) and 52.58% (2026 YTD).
- Brunei fell from 27.37% in 2022 to 11.83%.
- South Korea fell from 23.15% in 2023 to 8.28%.

The international recovery is therefore increasingly exposed to conditions in a single market, such as flight capacity, visa policy or economic changes. A downturn in China would affect Sabah far more than a downturn in any other market.

**Limitation.** These figures measure arrivals, not spending or length of stay by nationality. A large market is not necessarily the most valuable one, and profitability cannot be inferred without additional financial data.

---

## 7.3 Tourism Trend Analysis

### 7.3.2 Code Execution and Explanation

📸 **Figure 7.18:** `src/analytics.py` lines **101–134** (`seasonal_index`, `stl_decompose`, `heatmap_matrix`)
📸 **Figures 7.19 – 7.23:** notebook cells `# Figure 7.19` to `# Figure 7.23`, each with its output.

**Code explanation (paste):**

*Ordering and missing observations.* The monthly series from `monthly_totals()` is sorted chronologically and covers 68 consecutive months (January 2021 – August 2026) with no gaps. Placeholder zeros for September–December 2026 in the STB report were rejected during extraction (Section 5.0). As a result, months that have not yet been published are never treated as zero arrivals.

*Growth measures.* Figure 7.19 derives three measures:
- **month-on-month growth:** `pct_change()`;
- **year-on-year growth:** `pct_change(12)`, which compares each month with the same month a year earlier and so removes seasonality;
- **12-month rolling average:** `rolling(12).mean()`, which smooths seasonality to show the underlying level.

*Highest and lowest periods.* Figure 7.20 uses `idxmax()` and `idxmin()` to find the highest and lowest months for each series. It does this for the full period and for the period after borders reopened (April 2022 onward).

*Seasonal index.* `seasonal_index()` (Figure 7.18) uses the ratio-to-yearly-mean method. Each month is divided by the average month of its own year and multiplied by 100, then the ratios are averaged across years. Because each year is measured against its own mean, the strong growth between years does not distort the seasonal pattern. Only complete years are used, and the COVID years 2020–2021 are excluded. As a robustness check, a second column also excludes 2022, when borders were closed from January to March.

*Trend tests.* Figure 7.22 fits an ordinary least-squares trend line with `scipy.stats.linregress`, giving the slope, R² and p-value. It also applies the non-parametric Kendall's tau test (`scipy.stats.kendalltau`) for a consistent upward or downward movement. Both are run for the recovery period (April 2022 onward) and for the recent period (2024 onward).

*Decomposition.* Figure 7.23 applies STL (Seasonal-Trend decomposition using LOESS) from **statsmodels** with `period = 12`. It splits the series into trend, seasonal and residual components. `robust=True` reduces the influence of outliers on the trend. The strength of each component is measured as F = max(0, 1 − Var(residual) ÷ Var(component + residual)), where 0 means no effect and 1 a very strong effect. Months whose residual z-score is above 2.5 are flagged as unusual.

### 7.3.3 Analysis Output

**Table 7.5: Trend analysis results**

| Measure | Result |
|---|---|
| Highest month (total) | April 2026: 447,860 arrivals (domestic 296,159) |
| Highest month (international) | August 2026: 181,954 |
| Lowest month (whole period) | June 2021: 5,897 (border closure) |
| Lowest month after reopening | April 2022: 89,104 (first month after reopening) |
| Trend, Apr 2022 – Aug 2026 | +3,861 arrivals per month (≈ +46,300 per year), R² = 0.67, p < 0.001, Kendall τ = 0.68 |
| Trend, Jan 2024 – Aug 2026 | +2,844 arrivals per month (≈ +34,100 per year), R² = 0.22, p = 0.01, Kendall τ = 0.34 |
| 12-month rolling average | 296,478 (Sep 2025) → 333,070 (Apr 2026) → 324,510 (Aug 2026) |
| STL strength | Trend 0.92; Seasonal 0.35 |
| Unusual month | April 2026 (residual +207,345; z = 6.64) |
| Peak seasons (index) | Dec 133.7, Sep 115.9, Aug 113.0 |
| Quietest months (index) | Apr 81.1, Jan 86.6, Feb 89.1 |

**Table 7.6: Seasonal index (100 = average month)**

| | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Total | 86.6 | 89.1 | 94.0 | 81.1 | 91.6 | 99.3 | 106.2 | 113.0 | 115.9 | 97.5 | 92.1 | 133.7 |
| Domestic | 87.0 | 92.4 | 102.0 | 87.1 | 98.7 | 100.6 | 99.2 | 97.1 | 117.4 | 101.1 | 95.9 | 121.5 |
| International | 75.1 | 73.3 | 68.7 | 65.6 | 69.8 | 91.7 | 120.4 | 146.9 | 119.0 | 95.0 | 93.3 | 181.3 |

### 7.3.4 Explanation of Results

**Direction of the trend.** Arrivals show a clear and statistically significant upward trend since borders reopened. The trend adds about 3,861 arrivals per month (R² = 0.67, p < 0.001, Kendall's τ = 0.68). Since 2024 the slope has fallen to about 2,844 arrivals per month and the fit is much weaker (R² = 0.22). Growth is still positive (p = 0.01) but slowing. The 12-month rolling average confirms the plateau: it peaked at 333,070 in April 2026 and eased to 324,510 by August 2026. The recovery phase has ended and Sabah is now in a slower, mature growth phase.

**Trend versus seasonality.** STL gives a trend strength of 0.92 and a seasonal strength of only 0.35. Over 2021–2026, the long-run recovery explains far more of the movement in arrivals than the seasonal cycle.

**Seasonal pattern.** December is the strongest month (index 133.7, i.e. about 34% above an average month), followed by September (115.9) and August (113.0). April (81.1), January (86.6) and February (89.1) are the quietest. Excluding 2022 gives the same ranking: December, August and September highest; April and May lowest. International arrivals are far more seasonal than domestic ones:
- **International:** ranges from 65.6 in April to 181.3 in December, with strong peaks in July–September and December.
- **Domestic:** much flatter, from 87 to 122, peaking in September and December.

The peak-season pressure on capacity therefore comes mainly from international visitors.

**Highest and lowest observed periods.** The lowest month on record is June 2021 (5,897 arrivals), during the COVID-19 movement restrictions. The lowest month after reopening is April 2022 (89,104), the first month borders were open. The highest month on record is April 2026 (447,860). This is notable because April is historically the *quietest* month (index 81.1), and STL flags it as the only unusual observation (z = 6.64). The value was checked against the official STB report and is a genuine published figure, not an extraction error. The dataset does not record its cause, for example a festive holiday or a major event. Because the observation does not follow the usual seasonal pattern, it should be treated with caution in forecasting (see 7.6).

---

## 7.4 Hotel Analysis

### 7.4.2 Code Execution

📸 **Figure 7.24:** `src/hotels.py` lines **1–47** (module notes, star groups, `guests_table`, `supply_totals`, `supply_by`)
📸 **Figure 7.25:** `src/hotels.py` lines **50–112** (`indicator`, `demand_supply`, `indexed`, `guests_per_arrival`, `project_guests`)
📸 **Figures 7.26 – 7.29:** notebook cells `# Figure 7.26` to `# Figure 7.29`, each with its output.

**Code explanation (paste):**

*Observational units.* The hotel data come from the DOSM Regional Tourism Satellite Account (RTSA) Sabah 2024, which compiles MOTAC and NAPIC statistics. Two different units are used and are never mixed:
- **hotel guests:** check-ins per year by guest type, from MOTAC;
- **hotel supply:** the number of hotels and rooms by star rating and by location, from NAPIC.

Individual bookings and occupancy rates are not published in this source.

*Selected fields and filters.* `guests_table()` filters `area == "Sabah"` and pivots guests by year and guest type (Domestic / International). It then derives the total, the international share and year-on-year growth.

`supply_totals()` uses **only** the `star_rating` dimension. The same 424 hotels are also listed under the `location` dimension, so adding both would double-count them. Figure 7.27 confirms this: the location categories sum to the same 424 hotels and 24,329 rooms.

`supply_by()` adds each category's share of rooms and its average rooms per hotel.

*Integration and calculations.* `demand_supply()` joins guests and supply on **year** with an inner join, so only years present in both tables are kept. It then derives **guests per room** as a measure of utilisation pressure.

Because guests and rooms are in different units, `indexed()` rescales both to 2022 = 100 so their growth can be compared on one scale. Figure 7.28 also calculates the compound annual growth rate: (end ÷ start)^(1/years) − 1.

`guests_per_arrival()` joins hotel guests with full-year visitor arrivals (`Months == 12`) by year to measure how many hotel check-ins each arrival generates.

Figure 7.29 measures the relationship between yearly arrivals and hotel guests with a Pearson correlation and its p-value (`scipy.stats.pearsonr`).

### 7.4.3 Analysis Output

**Table 7.7: Hotel demand and supply in Sabah**

| Year | Hotel guests | Intl share of guests | Hotels | Rooms | Guests per room | Guests per arrival | Avg length of stay (nights) |
|---|---|---|---|---|---|---|---|
| 2020 | 1,797,700 | 27.05% | 408 | 22,549 | 79.7 | 1.84 | 1.96 |
| 2021 | 1,259,200 | 0.25% | 409 | 22,799 | 55.2 | 3.39 | 2.31 |
| 2022 | 5,409,100 | 12.52% | 415 | 23,402 | 231.1 | 3.13 | 3.06 |
| 2023 | 6,711,000 | 33.10% | 416 | 23,420 | 286.6 | 2.57 | 2.67 |
| 2024 | 7,393,100 | 42.42% | 424 | 24,329 | 303.9 | 2.35 | 3.01 |

Growth 2022–2024: guests **+16.9% per year**, rooms **+2.0% per year** (index 2024: guests 136.7, rooms 104.0, with 2022 = 100). Correlation between arrivals and hotel guests: r = 0.970, p = 0.006, n = 5 years.

Room supply in 2024:
- **By location:** City/Town 80.2%, Beach 11.7%, Hill 4.1%, Others 3.9%.
- **By rating:** 5-star 16.6%, 4-star 12.6%, 3-star 17.7%, 2-star 11.8%, 1-star 5.5%, Orchid (budget) 12.3%, Unrated 23.5% (145 hotels).

### 7.4.4 Explanation of Results

**Demand is growing much faster than supply.** Hotel guests in Sabah rose from 5.41 million in 2022 to 7.39 million in 2024, a compound growth of 16.9% per year. Room supply grew by only 2.0% per year, from 23,402 to 24,329 rooms. As a result, guests per room increased from 231 to 304 (+31%). This indicates rising pressure on existing accommodation capacity, particularly in the peak months identified in 7.3.

Guests per room is a utilisation *proxy*, not an occupancy rate. The source does not publish room-nights sold.

**Guest mix follows arrivals.** The international share of hotel guests rose from 12.52% in 2022 to 42.42% in 2024. This closely mirrors the international share of arrivals (40.18% in 2024). Yearly arrivals and hotel guests are strongly and significantly correlated (r = 0.97, p = 0.006). Arrivals can therefore serve as a practical indicator of hotel demand, and this relationship is used for the hotel-guest estimate in 7.6. The correlation is based on only five years, two of which are pandemic years, so it should be read as supporting evidence rather than a precise model.

**Guests per arrival.** Each arrival generated 2.35 hotel check-ins in 2024, down from 3.13 in 2022. A ratio above 1 is expected: visitors often stay in more than one establishment (for example Kota Kinabalu and then Kundasang or Semporna), and Sabah residents also check into hotels. The falling ratio means arrivals have grown faster than hotel check-ins. The average length of stay remained around 3 nights (3.01 in 2024).

**Supply structure.**
- **By location:** 80.2% of rooms are in cities and towns, while hill locations hold only 4.1% (1,006 rooms). This is relevant because Kundasang, a hill destination, is the most searched place in Sabah (see 7.5), which points to a possible supply gap.
- **By rating:** mid-range 3- and 4-star hotels provide 30.3% of rooms, and 23.5% of rooms are in unrated establishments.

**Limitation.** The published hotel data are annual and end in 2024, so they cannot show monthly occupancy or the 2025–2026 situation directly.

---

## 7.5 Search-Trend Analysis

### 7.5.2 Code Execution

📸 **Figure 7.30:** `src/search.py` lines **1–48** (index definition, theme rules, place list, `theme()`)
📸 **Figure 7.31:** `src/search.py` lines **51–94** (`series`, `summary`, `seasonal_profile`, `heatmap`)
📸 **Figure 7.32:** `src/search.py` lines **97–155** (`queries`, `theme_share`, `places`, `annual_vs_arrivals`, `lag_correlation`)
📸 **Figures 7.33 – 7.36:** notebook cells `# Figure 7.33` to `# Figure 7.36`, each with its output.

**Code explanation (paste):**

*Provider, query, geography and period.* The data are exports from **Google Trends** for the search term **"sabah"**, restricted to searches made in **Malaysia (geo = MY)**. The window runs from 9 November 2021 to 9 November 2026, at a monthly frequency.

*Index definition.* Google Trends values are relative, from 0 to 100. A value of 100 marks the month in which "sabah" had its highest **share of all Google searches** in Malaysia within the export window. A falling index can therefore mean that other topics grew faster, not necessarily that fewer people searched.

*Processing.* `series()` (Figure 7.31) parses the dates, sorts the series, and would convert weekly data to monthly with `resample("MS")` if needed. It then adds a 12-month rolling mean and the year-on-year change in index points. Google marks incomplete months as *partial* (November 2021 and November 2026). These are excluded from all summary statistics so an unfinished month is not mistaken for a drop.

`summary()` compares the latest 12 complete months with the previous 12. It also fits a linear trend with `np.polyfit`, expressed in index points per year.

`seasonal_profile()` applies the same ratio-to-yearly-mean method used for arrivals in 7.3.

*Query themes.* `theme()` (Figure 7.30) classifies each related query with regular-expression rules, applied in order (first match wins):
- **Not tourism**, which filters out queries about the football club and universities;
- **Parks & bookings**;
- **Accommodation**;
- **Trip planning**;
- **Places & nature**.

`places()` matches queries to named places in Sabah.

*Link with arrivals.* `annual_vs_arrivals()` averages search interest over complete years and joins it to yearly arrivals. `lag_correlation()` correlates search interest in month *t* with Malaysian arrivals in month *t + k*, for k = 0 to 3. This tests whether searches *lead* arrivals. Figure 7.36 adds p-values with `scipy.stats.pearsonr`.

### 7.5.3 Analysis Output

**Table 7.8: Search-interest results ("sabah", Malaysia)**

| Measure | Result |
|---|---|
| Yearly average index | 2022: 83.8 → 2023: 72.6 → 2024: 61.9 → 2025: 56.8 → 2026 (Jan–Oct): 57.7 |
| Latest 12 months vs previous 12 | 58.2 vs 57.7 (+0.9%) |
| Peak / lowest month | March 2022 = 100 / April 2025 = 50 |
| Linear trend | −6.96 index points per year |
| Highest search months (seasonal) | Jan (112.1), Dec (104.3), Nov (104.3) |
| Lowest search months (seasonal) | Apr (90.6), Aug (95.0), Sep (95.2) |
| Top query themes (share of interest) | Places & nature 51.8%, Accommodation 24.9%, Trip planning 13.2%, Parks & bookings 6.3%, Not tourism 3.9% |
| Most searched places | Kundasang (100), Kota Kinabalu (37), Semporna (24), Club Med Borneo (21), Mabul Island (10) |
| Rising places | Kota Kinabalu, Semporna, Club Med Borneo, Lok Kawi Zoo, Kinabalu Park |
| Correlation with Malaysian arrivals, yearly | r = −0.95, p = 0.053, n = 4 |
| Correlation with Malaysian arrivals, monthly (lags 0–3) | r = −0.55, −0.56, −0.58, −0.52 (all p < 0.001, n ≈ 55) |

### 7.5.4 Explanation of Results

**Online interest has settled at a lower level.** Relative search interest in "sabah" fell from an average of 83.8 in 2022 to 56.8 in 2025, a trend of −6.96 points per year. It has been stable since: the last 12 months average 58.2 against 57.7 in the previous 12 (+0.9%). The highest value (100) occurred in March 2022, the month before Malaysia reopened its international borders on 1 April 2022. This is consistent with a burst of travel planning around reopening.

**When people search.** Interest is highest in January, November and December, around the year-end holidays when trips are planned. It is lowest in April and August–September. The December search peak coincides with the December arrivals peak identified in 7.3.

**What people search for.**
- **Places and nature** account for 51.8% of the interest in the top related searches.
- **Accommodation** accounts for 24.9%, dominated by homestays ("homestay sabah", "homestay kundasang").
- **Kundasang** is by far the most searched place, with eight related queries and the maximum index. It is followed by Kota Kinabalu and Semporna.

Online demand therefore focuses on highland nature tourism and homestay-style accommodation. This contrasts with room supply, which is concentrated in cities and towns, with only 4.1% of rooms in hill areas (7.4).

**Search interest does not predict arrivals in this dataset.** Search interest and arrivals moved in *opposite* directions: the yearly correlation is r = −0.95, and the monthly correlations range from r = −0.52 to −0.58. The yearly result is not significant at the 5% level (p = 0.053, only four years). The monthly correlations are significant, but they reflect two opposite long-run trends — the search share declining while arrivals recovered — not a causal link. Possible reasons include:
- the index measures a *share* of all searches, not a volume;
- the term "sabah" also captures non-travel searches;
- part of the post-reopening interest was curiosity rather than travel.

For these reasons, search interest was **not** used as an input to the forecasting model. It is more useful for understanding *what* attracts visitors (destinations and accommodation types) than for predicting *how many* will arrive.

---

## 7.6 Statistical or Predictive Analysis (Forecasting)

### 7.6.2 Code Execution

📸 **Figure 7.37:** `config.py` lines **95–105** (forecast horizon, test window, seasonal period, COVID dates)
📸 **Figure 7.38:** `src/forecasting.py` lines **1–67** (model overview, libraries, COVID dummy, prediction interval, Seasonal Naive)
📸 **Figure 7.39:** `src/forecasting.py` lines **70–133** (Holt-Winters, SARIMAX, Random Forest features and recursive forecasting)
📸 **Figure 7.40:** `src/forecasting.py` lines **136–216** (metrics, evaluation, final forecast, demand outlook, annual projection)
📸 **Figures 7.41 – 7.46:** notebook cells `# Figure 7.41` to `# Figure 7.46`, each with its output.

**Code explanation (paste):**

*Problem definition (Figure 7.41).*
- **Target:** total monthly visitor arrivals to Sabah.
- **Horizon:** 12 months ahead.
- **Evaluation:** a hold-out test on the last 12 observed months. The models are trained on January 2021 – August 2025 (56 months) and tested on September 2025 – August 2026 (12 months) that they have not seen. Only information available before each predicted month is used.
- **COVID dummy:** an intervention variable equal to 1 from March 2020 to March 2022 (the border-closure period) and 0 otherwise.

*Models compared (Figures 7.38 – 7.39).*
1. **Seasonal Naive** (baseline): each month is forecast with the value of the same month one year earlier. A useful model must beat this.
2. **Holt-Winters exponential smoothing** (`statsmodels.ExponentialSmoothing`): additive damped trend, multiplicative seasonality and a 12-month seasonal period. It is trained only on data after borders reopened, so the closure period does not distort the estimated seasonality.
3. **SARIMAX(1,1,1)(0,1,1,12) with the COVID dummy** (`statsmodels.SARIMAX`): fitted on log(1 + arrivals) to stabilise the variance. The dummy is an external regressor, and forecasts are transformed back with `expm1`. Its 80% intervals come from `conf_int(alpha = 0.2)`.
4. **Random Forest regressor** (`sklearn.ensemble.RandomForestRegressor`, 400 trees, `min_samples_leaf = 2`, `random_state = 42` for reproducibility). The features are built by `_features()`:
   - lags of 1, 2, 3 and 12 months;
   - a 3-month rolling mean, shifted by one month so the current value is never used (no data leakage);
   - the calendar month;
   - the COVID dummy;
   - a time index.

   Because the forecast covers several months, it is produced **recursively**: each predicted month is added to the history and used to build the lags for the next month.

*Evaluation (Figure 7.40, `evaluate()`).* Each model forecasts the 12 hold-out months and is scored with three metrics:
- **MAE**, `sklearn.metrics.mean_absolute_error`;
- **RMSE**, the square root of `mean_squared_error`;
- **MAPE**, the mean absolute percentage error.

The model with the lowest MAPE is selected. `forecast()` then **refits** it on all available data and produces the 12-month forecast. The Random Forest's 80% prediction interval is ±1.2816 × residual standard deviation × √h, where h is the step ahead. The residual standard deviation is inflated by 1.5 because in-sample errors understate real forecast error.

*Feature importance (Figure 7.44).* The Random Forest is fitted with the same settings to report `feature_importances_`, which shows which inputs drive the predictions.

*Outlook and projection.* `demand_outlook()` compares each forecast month with the same month a year earlier and labels it:
- **Decrease:** below −5%;
- **Stable:** between −5% and +5%;
- **Increase:** above +5%.

`annual_projection()` (Figure 7.46) estimates the full 2026 total with the seasonal-ratio method: projected 2026 = Jan–Aug 2026 × (full-year 2025 ÷ Jan–Aug 2025). This assumes the rest of 2026 follows the 2025 seasonal pattern. Hotel guests are then estimated as projected arrivals × the 2024 guests-per-arrival ratio.

### 7.6.3 Analysis Output

**Table 7.9: Model comparison on the 12-month hold-out (Sep 2025 – Aug 2026)**

| Rank | Model | Library | MAE | RMSE | MAPE | vs baseline |
|---|---|---|---|---|---|---|
| 1 | **Random Forest** | scikit-learn | **46,107** | **59,086** | **13.58%** | **2.77 pts better** |
| 2 | Seasonal Naive (baseline) | – | 57,570 | 77,344 | 16.34% | – |
| 3 | SARIMAX + COVID dummy | statsmodels | 60,371 | 85,607 | 16.87% | 0.52 pts worse |
| 4 | Holt-Winters | statsmodels | 55,006 | 67,351 | 17.06% | 0.72 pts worse |

**Table 7.10: Random Forest feature importance**

| Feature | lag_12 | t (time) | lag_1 | lag_3 | roll_3 | lag_2 | month | covid |
|---|---|---|---|---|---|---|---|---|
| Importance | 50.9% | 16.8% | 10.2% | 9.6% | 6.3% | 3.6% | 2.5% | 0.2% |

**Table 7.11: Forecast and projection**

| Output | Result |
|---|---|
| 12-month forecast, Sep 2026 – Aug 2027 (Random Forest) | 3,938,826 arrivals; 312,519 – 348,258 per month |
| 80% interval | Sep 2026: 311,041 – 385,476 → Aug 2027: 194,615 – 452,465 (widens with horizon) |
| Full-year 2026 projection (seasonal ratio) | 3,944,396 arrivals (+3.97% vs 2025): Domestic 2,342,827 (+2.08%), International 1,601,569 (+6.86%) |
| Estimated 2026 hotel guests | 9.27 million (vs 7.39 million actual in 2024) |

### 7.6.4 Explanation of Results

**Model performance.** The Random Forest was the most accurate model, with a MAPE of 13.58% (MAE 46,107 arrivals per month). It was also the **only** model to beat the seasonal naive baseline (16.34%). SARIMAX (16.87%) and Holt-Winters (17.06%) did slightly worse than the baseline. This shows how difficult forecasting is with a short series that contains a structural break: there are only about 41 months of stable post-reopening data, which limits how reliably the classical models can estimate trend and seasonality.

**What drives the forecast.** The value from the same month last year (lag_12) accounts for 50.9% of the Random Forest's importance, and the time trend (t) for 16.8%. The model therefore relies mainly on seasonality plus the underlying growth trend, which is consistent with the findings of 7.3. The COVID dummy contributes only 0.2%. Building lag_12 removes the first 12 months, so the training rows start in January 2022, and only three of them (January–March 2022) fall inside the closure period.

**Behaviour on the hold-out period.**
- 4 of the 12 test months were predicted within ±10%.
- The average bias is −10,444 arrivals, a slight under-prediction.
- The largest errors are the peak months: April 2026 (−28.5%, the anomaly identified in 7.3) and December 2025 (−24.3%).
- May and June 2026 were over-predicted (+24.9% and +23.2%).

The Random Forest forecast is smoother than reality. It captures the overall *level* of demand well but understates seasonal peaks and troughs. Its monthly values should therefore be used for the overall level of demand, not as exact month-by-month figures. For the same reason, the Increase/Decrease labels for individual months mostly reflect how high or low the same month was last year. For example, the "Decrease" labels for December 2026 and April 2027 are caused by the unusually high comparison months, not by a predicted collapse in demand.

**Expected demand.** Two independent methods point to the same volume:
- the Random Forest forecasts **3.94 million** arrivals for September 2026 – August 2027;
- the seasonal-ratio method projects **3.94 million** for calendar year 2026, +3.97% on 2025's 3.79 million.

The two cover different 12-month periods, but their agreement increases confidence that Sabah is heading for about **3.9–4.0 million arrivals a year**. This is roughly 4% growth, a clear slowdown from the 20% growth of 2024 and 2025. In the projection, international arrivals grow faster (+6.86%) than domestic arrivals (+2.08%). The projection reproduces the January–August growth rates by design: the seasonal-ratio method assumes September–December grow at the same rate as January–August.

**Implication for accommodation.** Applying the 2024 guests-per-arrival ratios to the 2026 projection gives about **9.27 million hotel guests**, compared with 7.39 million in 2024. Room supply grew by only about 2% per year (7.4), so this points to increasing pressure on capacity, especially in December and August–September. The estimate assumes the 2024 ratios stay constant, and that ratio has been falling since 2022 (7.4).

**Limitations of the method.**
- The history is short and includes the pandemic break.
- The models use no external drivers, such as flight capacity, exchange rates or events.
- The 2026 figures are preliminary.
- The 80% intervals widen considerably beyond six months, from about ±37,000 in September 2026 to about ±129,000 by August 2027.

The forecast should be updated each month as new STB reports are published. The project's pipeline and scheduler are designed to support this.

---

## Tips for full marks in this section

- **Keep the execution numbers `[n]` visible** in every notebook screenshot. The rubric asks for *executed* code, and the numbers show it.
- **Caption every figure** exactly as listed (e.g. "Figure 7.42: Model comparison on the 12-month hold-out – code and executed output").
- Each subsection already names its libraries (pandas, NumPy, SciPy, statsmodels, scikit-learn). Do not cut these sentences, because the rubric checks for "ML/stats libraries".
- For the **video**, run the same notebook top to bottom. Cells 7.42–7.45, which show the model comparison, feature importance and forecast, are the strongest part to demonstrate for the "Code Demo & Technical Walkthrough" mark.
- Section 4.5 (Table 4.0) and Section 6.3 can reuse evidence from here. Figure 7.6 shows 0 missing values, 0 duplicate keys, 0 negative values and 187 retained zeros. The match with the STB report's own growth rates is good evidence of successful validation.
