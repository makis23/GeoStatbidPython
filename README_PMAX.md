# PMax Channel Report (`pmax_channel_report.py`)

Portfolio-level **Performance Max** reporting using the **Google Ads API (REST v23)**. Pulls channel segmentation (`segments.ad_network_type`) for all **PERFORMANCE_MAX** campaigns so you can see cost and conversions by surface (e.g. YouTube, Display, Search, Discover, Gmail, Maps).

This is **not** the same as **WastedSpend**’s PMax slice: `WastedSpendApp.py` uses **asset group** stats for waste/investigation; this script focuses on **where PMax spend and conversions land by network/channel** and ships an interactive HTML dashboard plus CSV extracts.

---

## Requirements

| Item | Notes |
|------|--------|
| **Python 3** | 3.9+ recommended |
| **`pandas`**, **`PyYAML`**, **`requests`** | `pip install pandas pyyaml requests` (or use project `requirements.txt`) |
| **`google-ads.yaml`** | In the **same directory** as `pmax_channel_report.py` (sibling of this README). Must include valid OAuth + Ads credentials. **Do not commit** this file to git. |

Optional:

- **`ALLCLIENTS.py`** with `CLIENTS_LIST` — if present, the client menu uses it; otherwise the script falls back to a built-in name → customer ID map inside the file.

---

## Important: date range

Google only exposes **PMax channel segmentation** for dates **on or after 2025-06-01**. The script sets the default start date to that minimum and the end date to **yesterday** (conversion lag).

---

## How to run

From the folder that contains `pmax_channel_report.py`:

```bash
python pmax_channel_report.py
```

**Interactive flow:** choose single client vs wholistic (all clients), then choose **fetch from API** or **load a saved snapshot** (unless you pass `--load`).

### CLI shortcuts

| Example | Effect |
|---------|--------|
| `python pmax_channel_report.py` | Prompts for mode + data source (if no `--load`) |
| `python pmax_channel_report.py all` | Wholistic (all clients in the client list) |
| `python pmax_channel_report.py wholistic` | Same as `all` |
| `python pmax_channel_report.py "Simply Seattle"` | Single client by **name** (must match menu / list) |
| `python pmax_channel_report.py 2230355745` | Single client by **customer ID** (digits, dashes optional) |
| `python pmax_channel_report.py --load "C:\path\to\snapshot.pkl"` | Skip fetch; build reports from snapshot (still pick client vs all unless args pin mode) |

---

## Outputs

| Location | What |
|----------|------|
| **`results/PMax/Reports/`** | **HTML** channel report, **CSV** data extracts |
| **`data/PMax_Snapshots/`** | **`.pkl`** snapshot of fetched DataFrames + **`.json`** metadata (after a successful fetch) |

Typical filenames (timestamp varies):

- `PMax_Channel_Report_<Portfolio|Client>_<timestamp>.html` — main dashboard (charts, tables, Display/YouTube checks, heatmap-style views where implemented)
- `PMax_Channel_Report_<Portfolio|Client>_<timestamp>.txt` — plain-text channel report (same run as HTML)
- `PMax_EDA_Portfolio_<timestamp>.txt` — wholistic: combined portfolio EDA (dataset shape / notes)
- `PMax_EDA_<Client>_<timestamp>.txt` — per-client EDA (wholistic) or single-client EDA
- `PMax_Channel_Data_*.csv` — campaign × channel
- `PMax_AdType_Data_*.csv` — ad-type segment (e.g. Search product vs non-product)
- `PMax_AssetGroup_Data_*.csv` — asset group × channel
- `PMax_AssetLevel_Data_*.csv` — asset-level × channel

---

## `google-ads.yaml` (minimal checklist)

The loader expects (at minimum) a valid **developer token**, **refresh token**, **OAuth client id/secret**, and **login customer id** (MCC or same account), consistent with other tools in this repo (e.g. WastedSpend). Exact key layout is read by `load_oauth_config()` in the script — keep the same structure as your working WastedSpend config.

---

## Using from other code

`panorama_one_client.py` imports helpers from this module (e.g. portfolio run + EDA **text** builders) to merge PMax context with other downloads. Running **`python pmax_channel_report.py`** does not require WastedSpend.

---

## Troubleshooting

| Issue | What to check |
|--------|----------------|
| **401 / auth errors** | Refresh token, client id/secret, developer token approval |
| **Empty or tiny data** | Account has no PMax, date range before 2025-06-01, or filters |
| **Timeouts on large portfolios** | Script chunks requests (`CHUNK_DAYS`); retry or narrow date range via snapshot workflow |
| **Wrong client** | Name must match `ALLCLIENTS` / built-in map, or use numeric customer ID |

---

## File reference

| File | Role |
|------|------|
| `pmax_channel_report.py` | Entry point + fetch, snapshot I/O, HTML/CSV writers |
| `README_PMAX.md` | This document |

For wasted-spend rules and **asset group** tables, use **`WastedSpendApp.py`** and its HTML/CSV outputs under `results/COS_Analysis/Reports/`.
