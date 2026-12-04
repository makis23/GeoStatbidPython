# COS Overspend/Underspend Analyzer — Methodology Comparison

This document (1) records your **definitions** for Target COS, Target ROAS, Average Target ROAS, and Actual ROAS; (2) compares **Gemini’s feedback** to what the **script actually does**; and (3) summarizes **cadence best practices** (Observer / Micro-adjustment / Macro re-clustering) that the script supports but does not enforce.

---

## 1. Your Definitions (for clarity)

### 1.1 Target COS (Cost of Sale)
**Definition:** The agreed-upon percentage of revenue spent on advertising to acquire a sale (Ad Spend / Revenue).

**Your methodology:** The final Target COS is agreed with the client; you recommend it via the Cost of Sale Calculator. You subtract COGS, shipping, merchant fees, and other variable costs from price to get gross margin, and typically allocate 50% of that gross profit to marketing acquisition. The goal is to find the optimal Target COS by testing controllable variables (e.g. scaling ad spend, adjusting pricing) to maximize total profit. Incentives are aligned to this metric (e.g. discount invoice if Target COS is missed).

### 1.2 Target ROAS (Return on Ad Spend)
**Definition:** The inverse of COS (Revenue / Ad Spend), expressed as a percentage. Dominant Smart Bidding strategy in Google Ads.

**Your methodology:** To protect margins and avoid overspending, Target ROAS is set **higher** than the baseline (e.g. Target COS 20% → baseline ROAS 500%; setting tROAS 400% would allow less efficient traffic and higher COS). Account managers adjust Target ROAS up (restrict spend, improve efficiency) or down (spend more budget, drive volume).

### 1.3 Average Target ROAS (Google Ads interface)
**Definition:** Volume-weighted average of the Target ROAS goals the campaign was optimizing toward over the selected date range.

**Why it matters:** When tROAS changes mid-month or there are device/ad-group-level adjustments, this column shows what the algorithm was actually aiming for, so you can fairly compare Actual ROAS to the target the machine had.

### 1.4 Actual ROAS (Google Ads interface)
**Definition:** Conv. Value / Cost in Google Ads — the realized return on ad spend over the period.

---

## 2. Script vs. Gemini Feedback — Comparison

### 2.1 Target COS calculation (Revenue = f(Spend), optimal spend)

| Topic | Gemini feedback | What the script does | Alignment / gap |
|--------|------------------|----------------------|------------------|
| **Logic** | Model revenue as f(spend), find profit-max spend, then Target COS at that spend. | Script does exactly this: 7 curves (see below), best by AIC; optimal spend = argmax profit over a **bounded search range** (0.1× to 3× current spend, or revenue-based); Target COS = optimal_spend / predicted_revenue × 100. | **Aligned.** |
| **Diminishing returns** | Use non-linear, diminishing-return curves (e.g. logarithmic, Michaelis–Menten); avoid linear so the model doesn’t suggest “infinite” or “zero” spend. | Script fits **7 models**: linear, quadratic, logarithmic, power_law, exponential_decay, hill_function, sigmoid. **Linear is included** and can win by AIC. Optimal spend is **bounded** (search range), so we don’t literally get infinite/zero, but a linear winner can still push optimal to the **top of the range** (e.g. 3× current spend). | **Gap:** Script does **not** exclude linear or require diminishing-returns shape. Consider adding a rule or validation that rejects linear when a non-linear curve is valid, or document that linear is allowed but may suggest aggressive scale. |
| **Data variance** | If an entity has no historical spend variance (e.g. always $15/day), the model can’t confidently predict at $50/day; default to **baseline Target COS** (e.g. from COS Calculator). | Script requires **min n = 8** observations and validates “revenue increases with spend.” It does **not** check for **spend variance** (e.g. coefficient of variation or range of spend). Entities with constant spend can still get a modeled Target COS (e.g. linear fit with slope from that one level). When **no valid model** is found, the pipeline falls back to **Mathematical COS** (formula from margin/expenses), which acts as the baseline. | **Gap:** No explicit “if spend variance is too low, use baseline (Mathematical) Target COS.” Adding a variance threshold and defaulting to Mathematical for low-variance entities would match Gemini’s recommendation. |

### 2.2 ROAS bucketing (clustering, K, bucket targets)

| Topic | Gemini feedback | What the script does | Alignment / gap |
|--------|------------------|----------------------|------------------|
| **Formula** | Suggested tROAS % = 10,000 ÷ Target_COS; 25% COS → 400% ROAS. | Script uses 10,000 / Expected_COS (or Ideal_COS), capped; same idea. | **Aligned.** |
| **Outliers before clustering** | Cap suggested tROAS (e.g. 50–2000%) **before** K-means so outliers don’t skew cluster centers. | **Suggested_tROAS_pct** is computed and **clipped to 50–2000** (and to valid range in `compute_roas_buckets_kmeans` via `valid_mask`) **before** building the matrix X for K-means. Only valid, capped values are clustered. | **Aligned.** |
| **Choosing K** | Elbow or Silhouette; if data-driven off, use fixed K (e.g. 3). | Script: if `ROAS_BUCKET_USE_DATA_DRIVEN_K` then `_choose_roas_bucket_k` (silhouette preferred, elbow fallback) for K in 2..5; else fixed `ROAS_BUCKET_N_CLUSTERS` (e.g. 3). | **Aligned.** |
| **Bucket target = center** | Round and clip cluster center to allowed range. | Script uses **cluster center** = `km.cluster_centers_.flatten()` (mean of each cluster), then rounds to `ROAS_BUCKET_ROUND_TO` (e.g. 50) and clips to MIN/MAX. | **Aligned.** |
| **Volume weighting** | Prefer **revenue-weighted** average of cluster (not simple mean) for bucket target when a bucket has mixed volume. | Script uses **simple mean** of the cluster (K-means center). No revenue weighting. | **Gap:** Script does not volume-weight bucket targets. Adding an option to set Bucket Target ROAS % = revenue-weighted mean of suggested tROAS in the cluster would match Gemini. |

### 2.3 Order of operations (ROAS bucketing)

| Step | Your/Gemini order | Script | Match |
|------|-------------------|--------|--------|
| 1. Data prep | Suggested tROAS = 10,000 ÷ Target_COS; **cap (e.g. 50–2000%) now** to remove outliers. | Suggested_tROAS_pct computed and clipped (50–2000) before K-means; only valid capped values go into clustering. | Yes |
| 2. Choose K | If data-driven: try K=2..5, pick by silhouette (or elbow). Else fixed K. | Same. | Yes |
| 3. Final clustering | Run K-means with chosen K; assign each entity to a bucket. | Same. | Yes |
| 4. Bucket targets | Center = mean (or revenue-weighted mean); round; clip to range. | Mean, round, clip. No revenue weighting. | Partial |

---

## 3. What the script does today (concise)

- **Target COS (model):** Revenue = f(Spend) with 7 curves (linear, quadratic, log, power_law, exponential_decay, hill, sigmoid). Best by AIC; optimal spend in a bounded range maximizes profit (with optional total_expenses); Target COS = optimal spend / predicted revenue × 100. When no valid model, **Mathematical COS** (1 − total_expenses)×100 from margin/expenses is used as baseline.
- **Target ROAS:** Suggested tROAS % = 10,000 / Target_COS (capped 50–2000%); used for ROAS buckets and reporting. Script does not set Google Ads targets; it outputs bucket targets for campaign setup.
- **ROAS buckets:** Suggested tROAS (already capped) → K-means (K by silhouette/elbow or fixed) → bucket target = rounded mean of cluster center, clipped. No volume weighting.
- **Actual COS / Actual ROAS:** Script computes Actual COS = (Spend/Revenue)×100 from your data; Actual ROAS is the inverse. “Actual ROAS (Google Ads interface)” and “Average Target ROAS” are interface metrics; the script’s logic is consistent with comparing Actual ROAS to the bucket target you push to Google.

---

## 4. Cadence (Observer / Micro / Macro) — not in the script

Your cadence framework is **process**, not something the script enforces:

1. **Observer (weekly):** Run the model weekly; **don’t** push to Google. Use as early warning (Actual vs Target COS).
2. **Micro-adjustment (every 10–14 days):** If you need to steer budget or correct overspend/opportunity, adjust tROAS by **≤10–15%** at a time to avoid algorithm whiplash.
3. **Macro re-clustering (monthly):** Re-run K-means and move products between ROAS buckets; push new bucket targets to Google. Monthly aligns with conversion lag, significance, and invoicing.
4. **Exceptions:** Major promotions (e.g. Black Friday) or COGS/pricing shifts may require immediate re-run and application.

The script is **agnostic** to how often you run it or push to Google; it supports this cadence by producing the same outputs (Target COS, Suggested tROAS, ROAS buckets) whenever you run it.

---

## 5. Summary: alignments and suggested enhancements

| Area | Status | Possible enhancement |
|------|--------|----------------------|
| Target COS = f(spend), optimal spend, profit-max | Aligned | — |
| Diminishing-returns curves | Linear allowed; optimal bounded | Prefer or require non-linear when valid; or document linear behavior |
| No spend variance → baseline Target COS | Not implemented | Add spend-variance check; if below threshold, use Mathematical COS only |
| ROAS formula 10,000 ÷ COS, cap before K-means | Aligned | — |
| K by silhouette/elbow or fixed | Aligned | — |
| Bucket target = mean, rounded, clipped | Aligned | Add **revenue-weighted** bucket target option |
| Cadence (weekly observe, bi-weekly nudge, monthly re-cluster) | Process only | Document in README or runbook; script unchanged |

---

## 6. Where this is documented in the repo

- **Logic overview (Target COS, variables, ROAS buckets):** `README_Target_COS_Logic.md`
- **Google Ads fetch (v23, single yaml):** `README_Google_Ads_Fetch.md`
- **This comparison (definitions, Gemini vs script, cadence):** `README_COS_Methodology_Comparison.md`

If you want, the next step can be: (a) updating `README_Target_COS_Logic.md` to include your four definitions and a short link to this comparison, and/or (b) adding optional script behavior (e.g. spend-variance gate, linear downgrade, revenue-weighted bucket targets) as configurable or documented options.
