# COS Overspend / Underspend Analyzer

**Canonical script:** `COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py` — this is the correct/main analyzer script to use and to align with (client list, cache paths, fetch logic).

---

A Python script that identifies which Google Shopping brands are **overspending** (COS too high, eroding margin) or **underspending** (COS too low, leaving revenue on the table) by pulling live data from three sources and calculating an **ideal COS target** for each brand.

---

## What It Does

For each client it:
1. Fetches spend, revenue, and product data from **Google Merchant Center**, **Google Ads**, and **GA4**
2. Joins the three sources into a single brand-level dataset
3. Calculates the **actual COS** (spend ÷ revenue) per brand
4. Computes an **ideal COS target** using up to three methods and picks the best one:
   - **Mathematical** — margin-based ceiling derived from business metrics (COGS, shipping, overhead, LTV multiplier)
   - **ML / Multivariate** — regression + clustering models (linear, quadratic, log, power-law, sigmoid, Random Forest, Ridge) trained on historical spend/revenue pairs
   - **Hybrid** — weighted blend of the two above
5. Flags each brand as **Overspender**, **Underspender**, or **On Target** with a recommended budget action
6. Generates an **HTML report** per client with sortable tables, weekly trend charts, brand-level breakdowns, and a statistical methods appendix

---

## Data Sources

| Source | What it provides | Auth |
|---|---|---|
| Google Merchant Center (GMC) | Product feed, prices, brand mapping | `gmc_credentials.json` |
| Google Ads | Daily spend, impressions, clicks per brand | `google-ads.yaml` (OAuth2) |
| GA4 | Revenue, transactions, AOV per brand/date | `credentials.json` |

---

## Key Outputs

| Output | Location |
|---|---|
| HTML report per client | `results/COS_Analysis/Reports/` |
| Excel summary | `results/COS_Analysis/Excel/` |
| Cached API data (pickle) | `cache/` |
| Saved analysis results | `results/COS_Analysis/Reports/saved_cos_results/` |
| Wholistic cross-client report | `All_Clients_Wholistic_cos_results.pkl` |

---

## How to Run

```python
# In Spyder or a Python console — run for a single client:
main("HockeyMonkey")

# Use cached data (default — faster, reuses last API fetch):
main("HockeyMonkey", use_cache=True)

# Force fresh API fetch (no cache):
main("HockeyMonkey", use_cache=False)

# Regenerate HTML only from last saved results (no API calls):
main("HockeyMonkey", load_existing=True)

# Run cross-client wholistic analysis across all clients:
run_wholistic_analysis()
```

---

## Configuration Files Required

| File | Purpose |
|---|---|
| `credentials.json` | GA4 OAuth2 service account key |
| `gmc_credentials.json` | Google Merchant Center service account key |
| `google-ads.yaml` | Google Ads API config (developer token, refresh token, client ID/secret) |
| `margin_data/` (optional) | Per-client margin/COGS CSV files for mathematical COS calculation |

---

## Dependencies

```
pandas, numpy, scipy, scikit-learn, matplotlib, seaborn,
google-auth, google-api-python-client, google-analytics-data,
requests, pyyaml
```

---

## Supported Clients

27 clients are pre-configured in `CLIENT_IDS`, each with a `merchant_id`, `customer_id` (Google Ads), and `ga4_id`. Add new clients by appending to that dictionary.
