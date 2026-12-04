# Target COS Calculation — Logic Overview

Short, manager-level summary of how **Target COS** is calculated (through the model), how it works with **Actual COS**, and how **ROAS buckets** are built (including elbow-based clustering). No deep statistical detail.

---

## What is Target COS?

- **Target COS** is the **cost-of-sale % we want to achieve**, calculated **through the model** from spend–revenue data (curves, holdout, etc.).
- It answers: *“At what COS % would we land if we ran at the model’s optimal spend?”*
- It is the **goal** we use for overspend/underspend and for ROAS bucketing.

---

## Variables the models use to calculate Target COS

- **Predictor (input):** **Spend** — advertising cost, e.g. **Cost (USD)** from Google Ads. Aggregated by **entity** (product or brand) and **date** (e.g. daily or weekly).
- **Response (output):** **Revenue** — the variable we model. Comes from **Conversion Value (USD)** (Google Ads), **GA4 Revenue**, or **Revenue (USD)** when present. Same aggregation: entity + date (total revenue per entity per day).
- **Granularity:** Each row for modeling is one **entity** (product or brand) on one **date**; we do **not** use date as a predictor — the relationship is **revenue = f(spend)** only.
- **How we get Target COS from this:** We fit curves (e.g. revenue as a function of spend), pick the best model per entity, then find the **spend level that maximizes profit** (revenue minus spend, possibly adjusted for COGS/expenses). **Target COS = (optimal spend ÷ predicted revenue at that spend) × 100.** So the response variable (revenue) and the predictor (spend) are exactly what drive the “optimal” point and thus the Target COS we want to achieve.

---

## How Target COS Is Calculated (Through the Model)

- **Target COS** = the COS the **model** predicts you would get if you spent at the “optimal” level.
- It is derived from spend–revenue curves (response = revenue, predictor = spend) and model selection (best method per entity); then optimal spend and predicted revenue give Target COS = optimal spend / revenue × 100.

---

## How Target COS Is Used With Actual COS

- **Actual COS** = (Spend ÷ Revenue) × 100 for each product/brand — what you actually did.
- **Target COS** = model-calculated COS we want to achieve.
- **In the report:**
  - **Status (Overspender / Underspender)** is based on **Actual vs Target COS**: Overspender = Actual > Target; Underspender = Actual < Target.
  - If the economic ceiling is 0 or missing, the entity is marked **Not Profitable** — review margin or exclude from scale decisions.
- **Summary for a manager:**  
  **Target COS** = “what the model says we should aim for.” **Actual COS** = “what we did.” We compare Actual vs Target to label overspend/underspend.

---

## ROAS Buckets (Clustering With Elbow / Silhouette)

- **Why buckets?**  
  Google Ads often can’t set a different tROAS per SKU. So we group products into a small number of **ROAS buckets**, each with one **target tROAS %** (e.g. 250%, 400%, 600%) for campaign-level bidding.

- **Step 1 — Suggested tROAS per entity:**  
  From each entity’s **Target COS**:  
  **Suggested tROAS % = 10,000 ÷ Target_COS**, capped (e.g. between 50% and 2000%).  
  (So lower Target COS → higher tROAS.)

- **Step 2 — Clustering:**  
  We run **K-means** on the list of suggested tROAS values (one value per product/brand). That groups entities into **K** clusters (e.g. “low / medium / high” tROAS).

- **Step 3 — Choosing K (elbow / silhouette):**  
  - **If data-driven K is on:**  
    - Prefer **silhouette score**: try K = 2, 3, 4, 5 and pick the K with the best silhouette.  
    - **Fallback — elbow:** Use the K where **inertia** (within-cluster variation) has the “elbow” — the biggest relative drop before the curve flattens (adding more clusters doesn’t help much).  
  - **If data-driven K is off:** Use a fixed K (e.g. 3) so you get a stable number of buckets (e.g. Low / Medium / High).

- **Step 4 — Bucket targets:**  
  Each cluster gets a **Bucket Target ROAS %** = the cluster’s center (mean tROAS) **rounded** (e.g. to nearest 50) and clipped to the allowed range. Entities in that cluster get the same **ROAS_Bucket** (1, 2, 3, …) and **Bucket_Target_ROAS_pct** for reporting and campaign setup.

- **Summary for a manager:**  
  We turn each product’s suggested tROAS (from **Target COS**) into a small set of buckets (2–5) by clustering. The number of buckets is chosen by elbow or silhouette so the groups are meaningful; then each bucket gets one target tROAS % you can use in campaigns.

---

## One-Page Cheat Sheet

| Concept | Meaning |
|--------|--------|
| **Predictor** | Spend (e.g. Cost (USD)), by entity + date. |
| **Response** | Revenue (Conversion Value, GA4 Revenue, or Revenue (USD)), by entity + date. |
| **Target COS** | Model-calculated: optimal spend ÷ predicted revenue × 100. Used for status and ROAS buckets. |
| **Actual COS** | (Spend / Revenue) × 100. What you actually did. |
| **Target vs Actual** | Compare Actual vs Target COS for Overspender/Underspender. |
| **ROAS buckets** | K-means on suggested tROAS (from Target COS); K by elbow/silhouette; one target tROAS % per bucket for campaigns. |
