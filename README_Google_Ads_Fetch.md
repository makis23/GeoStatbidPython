# Google Ads data fetch in the COS script

The COS script now uses **the same fetch logic as abtestingJ** for both cached and new-data (fresh) Google Ads pulls.

---

## Single fetch path (aligned with abtestingJ)

Both **Cached** and **Fresh (New data)** use `fetch_google_ads_shopping_performance_standalone`; only `use_cache` differs. Behavior matches **abtestingJ**:

| When | What we pull |
|------|----------------|
| **Cached** | Load from cache when available. On cache miss, same API logic as fresh. |
| **Fresh / New data** | Try **FULL** query for non–limited-fields accounts; on **400** switch to **SIMPLIFIED**. Limited-fields: **SIMPLIFIED** (or probe FULL for 1 day). Chunk **180 days** (or **14** for limited). **Retries 500/503** (up to 4 attempts, exponential backoff). Campaign/customer fallback when shopping returns 0 rows. |

So new-data fetch uses the same function and logic as abtestingJ (FULL→SIMPLIFIED on 400, retries, chunk sizes, fallbacks).

---

## What the EDAs report about Google Ads

The **pre-join EDA** (when enabled) documents: Google Ads DataFrame row/column counts, **query type** (FULL or SIMPLIFIED), **Cost (USD)** and **Conversion Value (USD)** coverage, product/date columns, and COS impact when Ads is empty.

---

## Why new-data fetch failed and what changed

- **Before**: Fresh fetch used a **different** function (`fetch_google_ads_eda_style`) with different chunking (186 days), no FULL→SIMPLIFIED on 400, and no 500/503 retry. A 500 on the first chunk aborted the run.
- **Now**: Fresh fetch uses **the same** `fetch_google_ads_shopping_performance_standalone` as abtestingJ: FULL then SIMPLIFIED on 400, 180-day chunks (14 for limited), **_post_retry** on 500/503 (up to 4 attempts), and campaign/customer fallbacks.

---

## Summary table

| Topic | Detail |
|--------|--------|
| **Query** | Non-limited: try FULL, then SIMPLIFIED on 400. Limited: SIMPLIFIED (or probe FULL 1 day). |
| **Chunking** | 180 days (14 for limited-fields). |
| **Retry** | 500/503 retried up to 4 times with exponential backoff. |
| **Fallback** | Campaign/customer-level when shopping_performance_view returns 0 rows. |
