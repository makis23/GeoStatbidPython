# GeoStatbidPython — Master project inventory

One-page reference: **purpose**, **data in**, **data out**, **dependencies**.  
Base folder: `GeoStatbidPython` (same directory as these scripts).

---

## 1. `COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py`

| | |
|--|--|
| **Purpose** | Shopping **Cost of Sale (COS)** pipeline: join GMC + Google Ads + GA4, margin/rawdata, model spend→revenue, flag overspend/underspend, tROAS buckets, HTML/Excel/stats. |
| **Data in** | **APIs:** GMC (Content API + `gmc_credentials.json`), Google Ads v23 (`google-ads.yaml`), GA4 Data API. **Local:** margin CSV / product feed, `*_rawdata.txt`, `*_business_metrics.json` / menu inputs. **Cache:** `cache/*.pkl`. **Reload:** `saved_cos_results/*_cos_results.pkl`. |
| **Data out** | `results/COS_Analysis/Reports/` — HTML, `*_Statistical_Methods_Report_*.txt`, EDA txts (`*_Pre_Join_EDA_*`, `*_Post_Join_EDA_*`, `*_Post_Join_With_Rawdata_EDA_*` when enabled), run summaries. `results/COS_Analysis/Excel/` — multi-sheet workbooks. `results/COS_Analysis/Reports/saved_cos_results/` — `{Client}_cos_results.pkl`, `All_Clients_Wholistic_cos_results.pkl`, JSON run summaries. `cache/` — pickled pulls and joins. |
| **Depends on** | Standalone (no imports of other project `.py` modules). Needs creds + client files beside script. |

---

## 2. `changelogs.py`

| | |
|--|--|
| **Purpose** | Merge **Google Ads change-history CSVs** with **saved COS `joined_df`**; EDA; stats (same-day / OLS / optional before-after); significant-only HTML; optional multivariate HTML. |
| **Data in** | **Local CSVs** listed in `FILES` (e.g. `google_ads_change_history_*.csv` in project root). **Pickles:** `results/COS_Analysis/Reports/saved_cos_results/{Client}_cos_results.pkl` → `joined_df`. Optional: `google_ads_change_history_eda` module for full stats `.txt`. |
| **Data out** | Project root: `changelogs_EDA_*.txt`, united change log CSV. `results/merged_change_log/` — `{Client}_stats_results.txt`, `.html`, `{Client}_multivariate.html`, wholistic variants. |
| **Depends on** | **Requires COS runs** (saved pickles) for merged analysis. Optional import: `google_ads_change_history_eda.py`. |

---

## 3. `abtesting.py`

| | |
|--|--|
| **Purpose** | **A/B-style monitoring:** fetch Ads + GMC + GA4; EDA; merge GA4+Ads by product/state; **RMSE-balanced** 50/50 splits (product or US state); baseline vs test period stats (Welch, Bayesian). |
| **Data in** | **APIs:** Google Ads v23, GMC, GA4 (`google-ads.yaml`, `gmc_credentials.json`). **Cache:** `cache/{Client}_googleads_*.pkl`, `cache/{Client}_gmc_products_*.pkl`. |
| **Data out** | `results/{ClientName}/reports/` — `abtesting_EDA_*.txt`, `ga4_ads_merged_EDA_*`, `AB_TEST_PRODUCT_REPORT_*.{txt,html}`, `AB_TEST_STATE_REPORT_*.{txt,html}`. `results/{ClientName}/csvs/` — control/test/split CSVs. `results/{ClientName}/plots/` — PNGs when matplotlib runs. Sometimes `results/abtesting_EDA_*` at `results/` root if CWD differed. |
| **Depends on** | Standalone. No COS pickles. |

---

## 4. `WastedSpendApp.py`

| | |
|--|--|
| **Purpose** | **Wasted spend** from four Ads views: Rule A search terms (statistical min-clicks), Rule B geo, Rule C low-ROAS keywords, Rule D zero-conv Shopping products; EDA + dashboards + CSVs + wholistic rollup. |
| **Data in** | **API:** Google Ads v23 (`google-ads.yaml`). **Optional:** `data/geotargets.csv` or downloaded geotargets zip for postal→state. **Snapshots:** `data/WastedSpend_Snapshots/*.pkl`. **Clients:** `ALLCLIENTS` or inline map. |
| **Data out** | `results/COS_Analysis/Reports/` — `WastedSpend_EDA_*`, `WastedSpend_Summary_*`, `WastedSpend_DrillDown_*`, `WastedSpend_Report_*.{html}`, rule CSVs, `WastedSpend_Wholistic_*`. |
| **Depends on** | Standalone. Shares Shopping cache path pattern with COS for Rule D when present. |

---

## 5. `ngrams.py`

| | |
|--|--|
| **Purpose** | Search-term **CR / n-gram / brand vs non-brand**; **Q1** baseline band, **Q2** brand delta, **Q4** hard-fail min clicks via **sample-size rule** (one-sided α≈0.05, power, MDE vs segment baseline). **Q3** multivariate Target COS: code present but **commented out** in `main` / reports. |
| **Data in** | **API:** Google Ads v23 — `search_term_view`, Search **campaigns** list. **`shopping_performance_view` fetch disabled** in `gather_data` (empty `shopping_performance_df`; EDA notes “skipped”). **Snapshots:** `data/Ngrams_Snapshots/*.pkl`. |
| **Data out** | `results/Ngrams/Reports/` — `Ngrams_EDA_*`, `Ngrams_Analysis_Report_*.{txt,html}`; optional `Ngrams_Baseline_Q1_*`, `Ngrams_Q3_*` if re-enabled. |
| **Depends on** | Standalone. |

---

## 6. `pmax_channel_report.py`

| | |
|--|--|
| **Purpose** | **PMax channel mix** by `ad_network_type` (Search, YouTube, CONTENT, Discover, Gmail, Search Partners, Maps); Display/YouTube skew check; Search **product vs non-product** ad-type split; **asset group × channel**; **asset × channel**; portfolio or single client. **Heatmap:** **Cost ÷ conversion value** (Actual COS %) with **portfolio percentile** coloring among cells with CV≥threshold; color legend. Scatter (cost vs CV) with zoom/pan. **Suggested-actions table (tiered COS + channel bullets): code retained but commented out** — not in HTML/TXT/EDA until re-enabled. |
| **Data in** | **API:** Google Ads v23 (`google-ads.yaml`). Dates ≥ **2025-06-01**. **Clients:** `ALLCLIENTS` or inline map. **Snapshots:** `data/PMax_Snapshots/*.pkl` (fetch or `--load` replay). |
| **Data out** | `results/PMax/Reports/` — `PMax_Channel_Report_*.{txt,html}`, `PMax_EDA_Portfolio_*.txt`, `PMax_EDA_<Client>_*.txt`, `PMax_Channel_Data_*.csv`, `PMax_AdType_Data_*.csv`, `PMax_AssetGroup_Data_*.csv`, `PMax_AssetLevel_Data_*.csv`. |
| **Depends on** | Standalone. |

---

## 7. `export_search_terms_for_engineer.py`

| | |
|--|--|
| **Purpose** | **Mini export** of `search_term_view` (same GAQL/columns as `ngrams.py`) → CSV; documents pull for engineers. Optional `export_search_terms_config.json` (customer_id, days) for Spyder `%runfile`. |
| **Data in** | `google-ads.yaml`; optional env `GOOGLE_ADS_CUSTOMER_ID` or config JSON. |
| **Data out** | `search_terms_export.csv` (or `-o` path), project root. |
| **Depends on** | Standalone; `requests`, `pyyaml`, `pandas`. |

---

## 8. `two_boxes.py`

| | |
|--|--|
| **Purpose** | Interactive **Customer acquisition “two boxes”** incremental value: `Incremental = LTV − first order`, optional PV discount, optional conservative `× (1 − target COS)`. |
| **Data in** | **Interactive only.** Optional: median target COS from `saved_cos_results/{Client}_cos_results.pkl` (`Expected_COS` / related columns). |
| **Data out** | **Console only** — no report files written. |
| **Depends on** | Optional read of COS saved pickle for target COS. |

---

## 9. `correlation.py`

| | |
|--|--|
| **Purpose** | **Dungarees attribution Excel** (hourly blocks, Greek→English) → long table; EDA; **daily** join to Google Ads (fetched or from sheet); Pearson/Spearman + HTML report; optional **Untitled report.csv** (conversions by conv. time) EDA. |
| **Data in** | **Excel:** `C:\Users\User\Downloads\*Dungarees*Attribution*.xlsx` (patterns in script). **Optional:** `Untitled report.csv` in project root. **API:** Dungarees customer ID + `google-ads.yaml` for daily pull. |
| **Data out** | `results/COS_Analysis/Reports/` — `Dungarees_Attribution_Reformed.xlsx`, `Dungarees_Attribution_Reformed.csv`, `Dungarees_Attribution_EDA.{txt,html}`, `Dungarees_GoogleAds_Daily.csv`, `Dungarees_Attribution_vs_Ads_Correlation.{txt,html}`, `Untitled_Report_EDA.{txt,html}`, `Untitled_report_clean.csv`. |
| **Depends on** | Needs attribution Excel in Downloads to run. Correlation path needs valid Ads auth. |

---

## 10. `panorama_one_client.py`

| | |
|--|--|
| **Purpose** | **One-client data panorama:** runs all main Google Ads download methods (WastedSpend views, ngrams campaigns, PMax channel) for a single client, then writes one combined EDA so you see a full picture of that client's data. |
| **Data in** | **API:** Google Ads v23 via shared `google-ads.yaml`. **Client:** name or 10-digit customer ID; uses same client list as WastedSpend/PMax (`ALLCLIENTS` or inline). **Optional:** `--load` to skip fetch and regenerate EDA from last snapshot. |
| **Data out** | `data/Panorama_Snapshots/` — `Panorama_<Client>_<start>_<end>_<ts>.pkl` (raw datasets). `results/Panorama_OneClient/` — `Panorama_EDA_<Client>_<ts>.txt` (single combined EDA). |
| **Depends on** | Imports `WastedSpendApp` (gather_all_data, auth), `ngrams` (fetch_campaigns, add_derived_columns), `pmax_channel_report` (run_portfolio, build_pmax_eda_text, _pmax_filter_by_client). |

---

## Cross-project dependency map

```
COS analyzer ──writes──► saved_cos_results/*.pkl
                              │
                              ▼
                        changelogs.py (merged_change_log)

two_boxes.py ──optional read──► saved_cos_results/*.pkl

WastedSpendApp ◄──may reuse──► cache/*_googleads_* (same pattern as COS Rule D)

correlation.py ──independent──► Dungarees Excel + Ads API (+ optional Untitled CSV)

abtesting.py, ngrams.py, pmax_channel_report.py, export_search_terms_for_engineer.py
    ──no COS pickle requirement──►

panorama_one_client.py ──imports──► WastedSpendApp (gather + auth), ngrams (campaigns + derived), pmax_channel_report (run_portfolio + EDA)
```

---

## Shared config / secrets (typical)

| File | Used by |
|------|---------|
| `google-ads.yaml` | COS, abtesting, WastedSpend, ngrams, pmax_channel_report, correlation, export_search_terms_for_engineer, panorama_one_client |
| `gmc_credentials.json` | COS, abtesting |
| Margin / rawdata / business metrics files | COS only |

---

## Quick output directory cheat sheet

| Path | Projects |
|------|----------|
| `results/COS_Analysis/Reports/` | COS, WastedSpend, correlation |
| `results/COS_Analysis/Excel/` | COS |
| `results/COS_Analysis/Reports/saved_cos_results/` | COS pickles, changelogs input, two_boxes optional |
| `results/merged_change_log/` | changelogs |
| `results/{Client}/` | abtesting |
| `results/Ngrams/Reports/` | ngrams |
| `results/PMax/Reports/` | pmax_channel_report (+ PMax_EDA_*.txt) |
| `cache/` | COS, abtesting, WastedSpend (partial) |
| `data/WastedSpend_Snapshots/` | WastedSpend |
| `data/Ngrams_Snapshots/` | ngrams |
| `data/PMax_Snapshots/` | pmax_channel_report |
| `data/Panorama_Snapshots/` | panorama_one_client |
| `results/Panorama_OneClient/` | panorama_one_client (Panorama_EDA_*.txt) |

---

*Update when you add scripts or change output paths. Last reviewed: panorama_one_client added; PMax suggested-actions off; ngrams shopping pull off; Q3 off in ngrams main.*
