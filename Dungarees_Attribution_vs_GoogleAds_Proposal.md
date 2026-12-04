# Correlation: Dungarees Attribution vs Google Ads Conversion Metrics

## Objective
Correlate **Dungarees attribution data** (Orders, and optionally Revenue) with **Google Ads conversion metrics** to see whether the attribution tool produces meaningfully different data from Ads. Compare:
- **Conversions** (by click time) — conversions attributed to the day of the click  
- **Conversions (by conv. time)** — conversions attributed to the day the conversion occurred  

We will test which Ads metric aligns better with Dungarees Orders (hypothesis: conv. time may align better, since Orders are when the order happened).

---

## 1. Data We Have (Dungarees)

| Source | Grain | Metrics | Status |
|--------|--------|---------|--------|
| Reformed Excel/CSV from `correlation.py` | Hour × Date_Label | Orders, Revenue, Running | **Issue:** EDA showed **Date_Label unique: 1** — all rows share the same label, so “by date” is collapsed. |

**Required fix:** Ensure the parser reads the **date row** correctly so each block’s columns get **distinct Date_Label** values (e.g. “Sun, Jan 4 (Today)”, “Sat, Jan 3”, …, “Sun, Dec 28 (LW)”, “Sun, Jan 5 (LY)”). Then we can aggregate to **daily** totals: one row per date with `Orders_day`, `Revenue_day`.

**Output we need:** Daily Dungarees table, e.g.:

| Date (parsed) or Date_Label | Orders | Revenue |
|-----------------------------|--------|--------|
| 2025-01-04 (or "Sun, Jan 4 (Today)") | 584 | 59422 |
| … | … | … |

If we only have labels (no ISO dates), we can still correlate by **matching date labels** to Ads dates (e.g. map “Sun, Jan 4 (Today)” to a specific date from the report context).

---

## 2. Google Ads Data We Need

We need **daily** (and optionally hourly) metrics for the Dungarees account:

| Metric | Meaning |
|--------|--------|
| **Conversions** | Count attributed to the **click date** (default in Ads). |
| **Conversions (by conv. time)** | Count attributed to the **conversion date**. |

**Two ways to get this:**

### Option A — Export from Google Ads (recommended for speed)
1. In Google Ads: **Reports** → **Predefined reports** (or Custom) → **Time** → **Day** (or create a custom report).
2. Dimensions: **Date** (day).
3. Metrics: **Conversions**, **Conversions (by conv. time)**. Optionally **Conversion value**.
4. Date range: same as Dungarees data (e.g. Jan–Mar 2025 or as per your Excel).
5. Export as **CSV** or **Excel** and save to a known path (e.g. `Downloads` or `GeoStatbidPython`).

We then add a small loader in the correlation script that reads this file and normalizes column names (e.g. `Date`, `Conversions`, `Conversions (by conv. time)`).

### Option B — Google Ads API
- Reuse existing auth and customer ID (e.g. Dungarees) from this project.
- Run an account- or campaign-level report with `segments.date` and metrics: `conversions`, and (if available) conversions by conversion date.  
- Not all API report types expose “by conv. time” in the same way as the UI; the export (Option A) guarantees we get both metrics.

**Recommendation:** Start with **Option A** (export). Add Option B later if we want automation.

---

## 3. Alignment (Grain and Join)

- **Grain:** One row per **day**.
- **Join key:** **Date**.
  - From Dungarees: we need to derive a date per row. If the Excel has real dates in the header or we can infer them from “Sun, Jan 4 (Today)” and the report’s anchor date, we parse to `date`. Otherwise we use **Date_Label** and match to Ads by aligning the first day in each dataset (manual or heuristic).
- **Aggregation for Dungarees:** For each date (or date label), sum `Orders` and `Revenue` over all hours → `Orders_day`, `Revenue_day`.

---

## 4. Analysis Plan

1. **Merge:** Left join Dungarees daily totals to Google Ads daily report on date (or on a common index if we only have labels).
2. **Correlations (primary):**
   - **Dungarees Orders** vs **Google Ads Conversions** (click time) → Pearson + Spearman.
   - **Dungarees Orders** vs **Google Ads Conversions (by conv. time)** → Pearson + Spearman.
3. **Compare:** Which Ads metric correlates more strongly with Dungarees Orders? If “by conv. time” is clearly higher, that supports the idea that Dungarees is closer to conversion-time attribution.
4. **Scatter plots (optional):** Orders vs Conversions; Orders vs Conversions (by conv. time). Helps spot outliers and linearity.
5. **Optional:** Same for **Revenue** vs **Conversion value** in Ads if available.

---

## 5. Deliverables (How We Proceed)

| Step | Action |
|------|--------|
| 1 | **Fix Dungarees date labels** in `correlation.py` so each block’s columns get correct, distinct Date_Label (and optionally parsed date). Re-run and confirm EDA shows multiple dates. |
| 2 | **Define Ads input:** Path and format for the Google Ads daily export (CSV/Excel). Add config in script (e.g. `GOOGLE_ADS_DAILY_EXPORT_PATH`). |
| 3 | **Add loader** in `correlation.py` (or a small `correlation_ads.py`): read Ads export, normalize columns, ensure Date is datetime. |
| 4 | **Add merge:** Build a daily Dungarees table (sum by date/label), join to Ads on date. |
| 5 | **Add correlation analysis:** Compute Pearson/Spearman, print or save to a small report (TXT/HTML). Optionally add scatter plots (matplotlib) if desired. |
| 6 | **Wire into run:** When both Dungarees and Ads files are present, run correlation and write “Correlation report” next to EDA. |

---

## 6. Summary

- **Dungarees:** Fix parsing so we have **per-date** (or per–date-label) Orders and Revenue.  
- **Google Ads:** Get a **daily** export with **Conversions** and **Conversions (by conv. time)** (Option A); optionally add API later (Option B).  
- **Analysis:** Join on date → correlate Orders with both Ads metrics → compare which aligns better and report results.

If you confirm Option A (export path and date range), next step is fixing the Date_Label parsing and adding the Ads loader + correlation block to the script.
