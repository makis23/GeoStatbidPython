# COS Analyzer: Main Goal, Target vs Expected COS, and What We Learn

## 1. Main goal of the script

The script’s main goal is to **compare how much you *should* spend on ads (target/expected COS) with how much you *actually* spend (actual COS)**, so you can:

- See which brands/products are **overspending** (actual > benchmark → discounts/refunds).
- See which are **underspending** (actual < benchmark → money left on the table).
- Get **dollar impact** (excess spend, money left on table) to prioritize actions.
- Use a **data-driven benchmark** (not a random number) for that comparison.

So the “comparison of target with expected COS” is really: **we compute two kinds of benchmarks (Target and Expected), and we compare *Actual* COS to the right one to decide status and money impact.**

---

## 2. The three COS numbers

| Name | What it is | How it’s used |
|------|------------|----------------|
| **Actual COS** | Real spend ÷ real revenue (from Google Ads + GA4). | What we compare *against* the benchmark. |
| **Target COS** (same as **Ideal_COS** in the code) | **Economic ceiling**: max COS that stays profitable. From a **formula** (margin, shipping, fees, LTV). | Shown in the report; in the current logic, **status and money impact use Expected COS**, not Target. |
| **Expected COS** | **Model benchmark**: “optimal” COS from **ML / multivariate models** (spend–revenue curves). | **This is the benchmark we compare Actual to** for Overspender/Underspender and for Excess_Spend / Money_Left_on_Table. |

So in practice:

- **Target COS** = “how much we can afford to spend (economics).”
- **Expected COS** = “how much the data says we *should* spend (model).”
- **Actual COS** = “what we did spend.”
- The **comparison** that drives the report is: **Actual vs Expected COS** (and when Expected is missing, we fall back to Target/Ideal for money impact).

---

## 3. How Target COS is calculated (Mathematical / Ideal)

Target COS is the same as **Mathematical_COS** and **Ideal_COS** in the script. It comes from a **formula**, not from a model.

**Formula:**

```text
Target COS = ((1 - Total_Expenses) × Revenue_Basis) / 2  ×  100   (%)
```

- **Total_Expenses** = COGS% + Shipping% + Processing% + Other%
  - COGS% from margin: `(100 - Margin%) / 100`
  - Shipping, processing, other from settings (e.g. 12%, 2.9%, 0%).
- **Revenue_Basis** = LTV multiplier (e.g. 1.25) when using lifetime value; otherwise 1.0.
- **The `/2`** = split available margin 50/50: half for profit, half for ad spend.

So **Target COS** answers: *“Given our costs and margin, what’s the maximum COS we can afford and still be profitable?”* It’s the **economic ceiling**.

---

## 4. How Expected COS is calculated (model benchmark)

**Expected COS** is **not** from the formula. It comes from **statistical/ML models** (and sometimes multivariate) that fit **spend vs revenue**:

- The script fits several model types (e.g. linear, quadratic, power law, etc.) per brand or globally.
- It picks the **best model** (e.g. by confidence/R²) and that model’s **optimal COS** (the spend level that maximizes profit or fits the curve best) becomes **Expected_COS** for that brand/product.
- If no model is good enough, Expected_COS is left empty and we use **Ideal_COS (Target)** for money impact.

So **Expected COS** answers: *“Given our *actual* spend–revenue data, what COS does the model say we should aim for?”* It’s the **data-driven benchmark** used for the comparison in the report.

---

## 5. What we compare and how status is set

- **Comparison used for status and money:**
  - **Actual COS** is compared to **Expected COS** (when present).
  - If Expected COS is missing or not usable, the script falls back to **Ideal_COS (Target)** for “ideal spend” in the money calculations.

- **Status rules (from the code):**
  - **Overspender:** Actual COS **>** benchmark (Expected, or Ideal when Expected is missing).
  - **Underspender:** Actual COS **<** benchmark.
  - **Not Profitable:** No valid benchmark (e.g. no Expected and no positive Ideal), so we can’t classify.

So the “comparison of target with expected COS” in practice is:

- We **have** both Target (economic) and Expected (model).
- We **use Expected** as the main benchmark for “are we over or under?” and for dollar impact.
- We **use Target** as the economic ceiling and as fallback when Expected isn’t there.

---

## 6. What we get to know (what the report tells you)

From this comparison we learn:

1. **Who is over/under**
   - **Overspenders:** Actual > Expected (or Ideal) → spending too much vs the benchmark; risk of discounts/refunds.
   - **Underspenders:** Actual < Expected (or Ideal) → spending too little; leaving money on the table.

2. **Dollar impact (prioritization)**
   - **Excess_Spend** (overspenders): how much extra we spent above the benchmark spend.
   - **Money_Left_on_Table** (underspenders): how much we *could* have spent (and expected to gain) if we had been at the benchmark COS.

3. **Headroom**
   - **Headroom = Expected_COS − Actual_COS**
   - Positive = actual is below expected (room to spend / underspender).
   - Negative = actual is above expected (overspender).

4. **Benchmarks in one place**
   - **Target COS (Ideal_COS):** economic max COS.
   - **Expected COS:** model-recommended COS used for the comparison and for ideal spend in money impact.

So the **main goal** is: use **Target** (formula) and **Expected** (model) to compare with **Actual** COS, then learn **who** is over/under, **by how much in dollars**, and **how much headroom** they have—all so you can act on overspend and underspend in a data-driven way.
