# AB Testing — A/B Test Split & Monitoring

Standalone script that pulls GA4 and Google Ads data, splits entities (products or US states) into Control and Test groups using an RMSE-based balance, and produces monitoring reports with statistical tests (Welch t-test, Bayesian) and HTML/CSV/plot outputs.

---

## Overview

- **Data sources:** Google Ads (Shopping/Performance Max), GA4 (Revenue, Transactions by product and/or region), and optionally GMC (product catalog).
- **Modes:** **Per Product** (split by item name) or **Per State** (US only, split by state). Baseline = first 6 months of the selected range; Test = last 6 months.
- **Outputs:** EDA reports, merged GA4+Ads EDA, CSVs (Control/Test/Split), text and HTML reports, and period-over-period / A/B difference plots.

---

## Requirements

- **Python 3.8+**
- **Required:** `pandas`, `pyyaml`, `requests`
- **For A/B stats and plots:** `numpy`, `scipy`, `matplotlib`; `dateutil` (optional, for 6‑month split)
- **For Google Ads:** config in `google-ads.yaml` only (see below)
- **For GA4:** `google-analytics-data` and GA4 section in `google-ads.yaml`
- **For GMC:** `google-auth`, `google-api-python-client` and `gmc_credentials.json`

---

## Configuration

### 1. `google-ads.yaml` (required for Ads and GA4)

Single config file; no `credentials.json` for Ads.

- **Ads (OAuth):** Under `ads` or top-level:
  - `client_id`, `client_secret`
  - `refresh_token`, `developer_token`, `login_customer_id`
- **GA4:** Under `ga4`:
  - `refresh_token`, `client_id`, `client_secret`

Example structure:

```yaml
# Top-level or under ads:
client_id: "..."
client_secret: "..."
refresh_token: "..."
developer_token: "..."
login_customer_id: "..."

ga4:
  refresh_token: "..."
  client_id: "..."
  client_secret: "..."
```

### 2. `gmc_credentials.json` (optional, for GMC)

Service account JSON for Google Merchant Center Content API. If missing, GMC is skipped.

### 3. Cache

- **Google Ads:** `cache/<Client>_googleads_<customer_id>_<start>_<end>.pkl`
- **GMC:** `cache/<Client>_gmc_products_<merchant_id>.pkl`

---

## How to run

```bash
python abtesting.py
```

Or with a client name (skips client menu):

```bash
python abtesting.py "Simply Seattle"
```

**Optional:**

- `--no-cache` — Ignore cache for GMC; Ads still use cache if you choose “cached” in the menu.

**Interactive menus:**

1. **Client** — Choose 1–27 (default 2 = Simply Seattle), or pass client name as first argument.
2. **Mode** — 1 = Per Product (itemName), 2 = Per State (US only).
3. **Date range** — 1–9: Last 7/30/90/365 days, This/Last Month, This/Last Year, or Custom (YYYY-MM-DD). Data is used for the selected range; baseline = first 6 months, test = last 6 months.
4. **Google Ads data** — 1 = Use cached (if available for selected range), 2 = Fetch new (1 year from API, then use selected range).

---

## Output layout

All outputs are under:

```
results/
  <ClientName>/          # e.g. Simply_Seattle
    csvs/                # Control, Test, Split CSVs
    plots/               # PNGs (period totals, A/B differences)
    reports/             # EDA .txt, AB_TEST_* .txt, .html
```

- **Product mode:** `output_CONTROL_PRODUCTS_*.csv`, `output_TEST_PRODUCTS_*.csv`, `output_PRODUCT_BASED_SPLIT_*.csv`, product HTML report, period and A/B-diff plots.
- **State mode:** `output_CONTROL_STATES_*.csv`, `output_TEST_STATES_*.csv`, `output_STATE_BASED_SPLIT_*.csv`, state HTML report, period and A/B-diff plots.
- **EDA:** `abtesting_EDA_*.txt`, `ga4_ads_merged_EDA_product_*.txt`, `ga4_ads_merged_EDA_state_*.txt`, `ga4_ads_merged_EDA_full_*.txt`.

---

## Reports and statistics

- **Part 1:** Split generation (date range, baseline/test periods, data overview, balance).
- **Part 2:** Baseline period Control vs Test and Test period Control vs Test (Welch p, Sig, P(Test>Ctrl)).
- **Third table:** “Baseline vs Test period (totals)” — period-over-period totals; Welch p, Sig, and P(Test>Ctrl) are computed from **daily totals** (baseline vs test period).
- **HTML:** Client dropdown, baseline/test date dropdowns (exact dates + presets), and the same tables/plots as in the text report.

---

## Clients

The script ships with a fixed list of clients (Microscope, Simply Seattle, Grovemade, HockeyMonkey, etc.). Each has `merchant_id`, `customer_id`, and `ga4_id`; empty IDs skip that source. Client list and IDs match the COS overspender/underspender analyzer.

---

## Google Ads API

- **Version:** v23 (`https://googleads.googleapis.com/v23`).
- **Auth:** From `google-ads.yaml` only (no `credentials.json`).
- **Behavior:** FULL query by default; on 400, falls back to SIMPLIFIED. Response fields are read with both snake_case and camelCase (v23 REST uses camelCase). Numeric metrics are coerced to float before use. Some customers use 14‑day chunks (limited fields); others use 180‑day chunks. On 500/503, if cache is enabled, an existing cache for that client may be used.

---

## License and disclaimer

Use as-is. Ensure `google-ads.yaml` and any service account files are kept secure and out of version control.
