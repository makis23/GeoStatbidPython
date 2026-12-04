# N-grams / Expected CR Project — Data Spec

**Purpose:** Clarify what data the ngrams script needs, how we get it, and whether WastedSpend data is enough or we need to gather more.

---

## 0. Important: Two different “brand” concepts

- **Product brand (what you see in Post Join EDAs)**  
  - **Where:** GMC + Google Ads **joined** data (e.g. HockeyMonkey CA Post Join EDA).  
  - **Columns:** `brand`, `googleProductCategory` (and `productTypes`) — from the **GMC product feed**.  
  - **Meaning:** “Which brand of product” (e.g. GBC, Akiles, Dahle) — many per client.  
  - **Used in:** COS / overspend–underspend / ML pipelines (product-level).

- **Search brand vs non-brand (what ngrams needs)**  
  - **Where:** **Search term** data (query + campaign + date + metrics).  
  - **Meaning:** “Is this **search query** branded (client name, e.g. ‘mybinding’) or **generic** (‘binding machine’)?”  
  - **Current state:** There is **no** “brand” or “is_branded” column on the **search term** report.  
  - **How to get it:** Derive from **Campaign Name** (e.g. contains “Brand”/”Branded”), and/or a **per-client list of brand terms** (e.g. “mybinding”, “my binding”), or later from **campaign labels** in the API.

So: the **brand column in the EDAs is product brand (GMC)**. For ngrams we need **search intent** (branded vs generic query), which we must **derive** for search terms; it is not a column we already have there.

---

## 1. Data needed (from project brief)

| Layer / need | Purpose |
|--------------|---------|
| **Search term + metrics** | Raw query, clicks, conversions, cost, value → CR, CPC, COS |
| **Layer 1: Brand vs Non-Brand** | Isolate brand so it doesn’t skew generic baselines |
| **Layer 2: Site/Client ID** | Different sites = different baseline CR (product–market fit) |
| **Layer 3: Product Category** | AOV / purchase cycle vary by category |
| **Layer 4: N-gram length** | 1-word, 2-word, 3-word+ as intent proxy |

---

## 2. What WastedSpend already gathers (and persists)

**Source:** Google Ads `search_term_view` in `fetch_search_terms()`.  
**Stored in:** `data["search_terms_df"]` and in snapshot `.pkl` files under `data/WastedSpend_Snapshots/`.

| Field | In WastedSpend? | Notes |
|------|-----------------|--------|
| Search Term | ✅ Yes | Raw query text |
| Campaign Name | ✅ Yes | campaign.name |
| Campaign ID | ✅ Yes | campaign.id |
| Date | ✅ Yes | segments.date |
| Impressions | ✅ Yes | metrics.impressions |
| Clicks | ✅ Yes | metrics.clicks |
| Conversions | ✅ Yes | metrics.conversions |
| Conversion Value (USD) | ✅ Yes | metrics.conversions_value |
| Cost (USD) | ✅ Yes | metrics.cost_micros |
| **Site/Client** | ✅ Yes | In the snapshot: `client_label`, `customer_id` (set when you run per client) |

**Not in the search_term query:**  
- Campaign labels (e.g. "Brand", "Category: Office Supplies")  
- Ad group name/ID (could be added with same API)  
- Any explicit “brand” or “category” field from the API

---

## 3. How each layer is obtained

### 3.1 Search term + metrics — **have it**

- **From WastedSpend:** Load snapshot `.pkl` → use `data["search_terms_df"]`.  
- **Or in ngrams script:** Call the same Google Ads `search_term_view` query (same GAQL as WastedSpend) so the script can also “gather” on its own if you prefer.

**Conclusion:** No extra data source. WastedSpend data is enough; ngrams can reuse it or re-fetch the same report.

---

### 3.2 Site/Client ID — **have it**

- **From WastedSpend:** Each snapshot has `data["client_label"]` and `data["customer_id"]`.  
- When building the baseline matrix across many clients, load multiple snapshots and use `client_label` (or `customer_id`) as the Site dimension.

**Conclusion:** WastedSpend data is enough as long as we run/load multiple clients.

---

### 3.3 Brand vs Non-Brand — **derive or extend**

- **Not** in the API response for `search_term_view`.
- **Ways to get it:**
  1. **Derive from Campaign Name**  
     - Rule, e.g.: if campaign name contains "Brand" / "Branded" → Brand, else Non-Brand.  
     - No extra API, works with current WastedSpend data. Depends on naming convention.
  2. **Derive from a brand-term list**  
     - Config file (e.g. per client): list of terms/phrases that count as brand.  
     - Match normalized "Search Term" against list → Brand/Non-Brand.  
     - No extra API; uses current data + config.
  3. **From Google Ads campaign labels**  
     - If accounts use a label like "Brand" on campaigns, we can fetch `campaign.id` + labels and join to search terms.  
     - Requires one extra query in WastedSpend or in the ngrams script: campaigns resource with `campaign.id`, `campaign.name`, and label(s). Then join to search term data on Campaign ID.

**Conclusion:**  
- **WastedSpend-only is enough** if we use (1) and/or (2).  
- **More accurate/consistent** if we add (3) and persist campaign labels (either in WastedSpend snapshot or fetched inside ngrams).

---

### 3.4 Product Category — **mapping or labels**

- **Not** in `search_term_view`.  
- **Ways to get it:**
  1. **Mapping file (config)**  
     - CSV or JSON: `campaign_id` or `campaign_name` → `category`.  
     - Maintained by analysts; ngrams (or WastedSpend) joins to search terms via Campaign ID/Name.  
     - No extra API; WastedSpend data + file is enough.
  2. **Campaign labels**  
     - If accounts use labels like "Category: Binding" or "Office Supplies", same campaign fetch as in 3.3(3) gives category.  
     - Then we need to either add that fetch to WastedSpend and store labels in the snapshot, or have ngrams fetch campaigns and join.

**Conclusion:**  
- **WastedSpend data is enough** if we use a **mapping file** (campaign → category).  
- **No mapping file** → we need to **gather campaign labels** (same extra query as for Brand) and use that for category.

**Where “product category” already exists (for reference):**  
- **GMC + Google Ads joined** data (Post Join EDA, COS pipeline) has **`googleProductCategory`** and **`productTypes`** from the **product feed** — at **product** level, not at **search term** level.  
- So we **cannot** join search term rows to that category directly (search terms don’t have product_id). For **search terms**, category has to be **campaign-level**: mapping (campaign name/ID → category) or campaign labels.

---

### 3.5 N-gram length — **derive**

- **From Search Term:** e.g. `len(search_term.strip().split())` → 1-word, 2-word, 3-word+.  
- No extra data, no extra API.

**Conclusion:** WastedSpend data is enough.

---

## 4. Summary: Is WastedSpend data enough?

| Need | Enough from WastedSpend? | How |
|------|---------------------------|-----|
| Search term + metrics | ✅ Yes | `search_terms_df` in snapshot (or same fetch in ngrams) |
| Site/Client | ✅ Yes | `client_label` / `customer_id` in snapshot (multi-client snapshots) |
| Brand vs Non-Brand | ✅ Yes* | *Derive from campaign name and/or brand-term list; optional: add campaign labels |
| Product Category | ✅ Yes* | *Mapping file (campaign → category); optional: campaign labels |
| N-gram length | ✅ Yes | Derive from "Search Term" in code |

So: **yes, WastedSpend data is enough** for the ngrams project, **provided we:**

1. **Use WastedSpend data** for search terms + site (load existing snapshots and/or run WastedSpend for the same clients/dates).
2. **Derive** in the ngrams script:
   - N-gram length from "Search Term".
   - Brand/Non-Brand from campaign name and/or a **configurable brand-term list** (per client or global).
3. **Add a category dimension** via either:
   - a **mapping file** (campaign_id or campaign_name → category), or  
   - an **optional** campaign-labels fetch (in ngrams or WastedSpend) if you prefer to get category from labels.

We do **not** need a different or broader data source than what WastedSpend already uses; we may add **one optional API call** (campaigns + labels) and/or **config files** (brand list, campaign → category mapping) depending on how strict you want Brand and Category to be.

---

## 5. Recommended approach for the ngrams script

- **Gather:**  
  - **Option A (preferred for “we always gather in our script”):** In ngrams, implement the **same** search_term_view fetch as WastedSpend (reuse GAQL or a shared helper), so ngrams can run standalone and write its own snapshot/cache.  
  - **Option B:** Have ngrams **load** WastedSpend snapshot `.pkl` files only (no API); then ngrams only derives segments and builds the model.  
- **Site:** When loading multiple WastedSpend snapshots, use `client_label` (or `customer_id`) as Site. If ngrams fetches on its own, pass client/site the same way WastedSpend does.  
- **Derive in ngrams:** N-gram, Brand (campaign name + optional brand list), and Category (mapping or labels).  
- **Optional:** One extra query for campaigns with labels; join to search terms by Campaign ID. Store labels in ngrams’ own cache or request that WastedSpend persist them in its snapshot for reuse.

- **Optional:** One extra query for campaigns with labels; join to search terms by Campaign ID. Store labels in ngrams' own cache or request that WastedSpend persist them in its snapshot for reuse.

This keeps the data model clear and ensures we have the data needed for the baseline matrix (Site × Category × N-gram) and for the click-threshold / profitability-shield logic.

---

## 6. Final: All data needed for the whole project (with category)

Single list of **what** we need and **where** it comes from.

| # | Data | Used for | Source | Where it comes from |
|---|------|----------|--------|---------------------|
| 1 | Search term (query text) | Raw query, n-gram length | Google Ads API | search_term_view — WastedSpend search_terms_df or ngrams fetch |
| 2 | Clicks, Impressions, Conversions, Conversion Value, Cost | CR, CPC, COS, thresholds | Google Ads API | Same search_term_view |
| 3 | Campaign Name, Campaign ID | Category lookup | Google Ads API | Same search_term_view |
| 4 | Date | Time range, aggregation | Google Ads API | Same search_term_view |
| 5 | Site / Client | Layer 2 (Site x Category x N-gram) | WastedSpend / ngrams | client_label, customer_id in snapshot or run |
| 6 | Brand vs Non-Brand | Layer 1 | Derived in ngrams | Client name + Search Term text (no API) |
| 7 | Product Category | Layer 3 | Config or API | Mapping file (campaign to category) OR campaign labels API |
| 8 | N-gram length | Layer 4 | Derived in ngrams | Word count from Search Term (no API) |

**Summary by source:**

- **Google Ads API (search_term_view):** Search term, Campaign Name, Campaign ID, Date, metrics. Already in WastedSpend; ngrams can use snapshots or re-fetch.
- **WastedSpend snapshots / ngrams run:** Client/site (client_label, customer_id).
- **Derived in ngrams:** Brand vs non-brand (client name + search term), N-gram length (word count).
- **Category:** Mapping file (campaign to category) OR one extra Google Ads API call (campaigns + labels), join on Campaign ID.

**Whole project needs:** (1) Search term report from WastedSpend or ngrams, (2) client/site per run, (3) category via mapping file or campaign labels API. Brand and n-gram are derived in code.
