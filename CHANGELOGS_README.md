# changelogs.py

A standalone script that loads Google Ads change history CSV exports, runs exploratory data analysis (EDA), and statistically tests whether specific account changes (bids, budgets, targeting, etc.) had a measurable impact on key performance outcomes like Revenue, Clicks, Impressions, and Cost.

---

## What It Does

1. **Loads** two Google Ads change history CSV files and merges them into a single united dataset
2. **Runs EDA** on each individual CSV and the united result (shape, column types, nulls, sample values, numeric summaries)
3. **Optionally merges** the change log with saved COS Analyzer data (from `COS_OVERSEND_UNDERSPEND_ANALYZER`) to enrich each change event with actual revenue and spend context
4. **Runs three statistical tests** on change days vs. non-change days:
   - **Same-day t-test** — are metrics higher/lower on days when changes were made?
   - **Before/After analysis (±7 days)** — did metrics shift in the 7 days following a change vs. the 7 days before?
   - **OLS regression** — is `Change_Description` (the type of change) a statistically significant factor for any outcome?
5. **Outputs** a plain-text EDA report and a clean HTML report showing only statistically significant findings (p < 0.05)

---

## Outcome Metrics Analyzed

| Metric | Source |
|---|---|
| Revenue (USD) | COS joined data / GA4 |
| Impressions | Google Ads |
| Clicks | Google Ads |
| Cost (USD) | Google Ads |
| Conversions | Google Ads |
| Conversion Value (USD) | Google Ads |

---

## Key Outputs

| File | Location | Description |
|---|---|---|
| `changelogs_EDA_<timestamp>.txt` | `GeoStatbidPython/` | Full EDA report (all datasets, column stats) |
| `google_ads_change_history_united_<timestamp>.csv` | `GeoStatbidPython/` | Combined change log from both input CSVs |
| `<client>_stats_results.txt` | `results/merged_change_log/` | Statistical analysis results per client |
| `<client>_stats_results.html` | `results/merged_change_log/` | HTML report — significant findings only, with bar charts |

---

## How to Run

```python
# In Spyder or terminal from the project directory:
python changelogs.py
# or
%runfile changelogs.py --wdir
```

The script runs interactively. When prompted:
- **Skip merge** — run EDA on the change log only, no COS data needed
- **Select a specific client** — merge and analyze one client
- **0 / All** — run analysis separately for every client with saved COS data
- **W / Wholistic** — merge all clients together into one unified dataset for a single cross-client report

---

## Configuration

All configuration is at the top of the file:

```python
FILES = [
    "google_ads_change_history_2026-01-19_to_2026-02-16.csv",
    "google_ads_change_history_2026-01-27_to_2026-02-24.csv",
]

BEFORE_AFTER_WINDOW_DAYS = 7   # days before and after each change to compare
SIG_P = 0.05                   # significance threshold for all tests
```

To update the input files, change the `FILES` list to match your exported CSV filenames. The CSVs must be in the same directory as the script (`GeoStatbidPython/`).

---

## How the HTML Report Works

The HTML report only shows outcomes where at least one test reached p < 0.05. It includes:

- **Significant findings summary** — bullet list of what changed and in which direction
- **Impact table** — effect size, p-value, and importance level (High / Medium / Not significant) for each significant outcome
- **Bar charts** — same-day comparison (change vs. no-change days) and before/after comparison
- **Reliability table** — whether same-day and before/after tests agree in direction
- **By change type** — mean values and mean differences broken down by the specific type of change (e.g. bid adjustment, budget change, targeting update)

---

## Dependencies

```
pandas, scipy, statsmodels (optional — for OLS regression)
```

The COS merge requires previously saved results from `COS_OVERSEND_UNDERSPEND_ANALYZER` (`.pkl` files in `results/COS_Analysis/Reports/saved_cos_results/`). If no saved COS data is found, the script still runs EDA on the change log alone.
