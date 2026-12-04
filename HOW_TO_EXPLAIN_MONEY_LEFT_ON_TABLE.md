# How to Explain the "Money Left on Table" Calculation

**Last Updated:** January 10, 2026  
**Note:** This calculation now uses statistically selected models (per-case analysis) before falling back to the squared relationship.

---

## Quick Answer (for Impulse Brand Example)

**Question:** "How do you arrive at this calculation? Impulse: Actual 0.88%, Ideal 28.05%, Money Left on Table: $419,481"

**Answer:**

We use a **statistically selected model** based on 1.5 years of historical data (Linear, Quadratic, Logarithmic, or Power Law), with a **squared relationship** as fallback from StatBid's COS Budget Calculator. Here's the step-by-step:

**Step 1: Calculate Required Spend**
- Current spend: $119.41 at 0.88% COS
- To reach 28.05% COS, we need: (28.05% / 0.88%)² × $119.41 = **$121,477**

**Step 2: Calculate Expected Revenue**
- If we spend $121,477 at 28.05% COS: $121,477 / 28.05% = **$433,075**

**Step 3: Calculate Money Left on Table**
- Current revenue: $13,594 (from actual performance data)
- Money left on table: $433,075 - $13,594 = **$419,481**

**Why statistical model selection? (NEW - January 10, 2026)**
- We test 4 model types (Linear, Quadratic, Logarithmic, Power Law) for each brand/category
- Select the best model based on statistical criteria (AIC, R², p-values)
- Use squared relationship as fallback when insufficient historical data is available
- This provides more accurate predictions when we have enough historical data

**Why the squared relationship (fallback)?**
- This models diminishing returns: as you spend more, each additional dollar generates less revenue
- If you want 2x the COS, you need 4x the spend (2² = 4)
- This is the same formula used in StatBid's Hypothetical COS Budget Calculator
- Used when we don't have enough historical data for statistical model selection

**What this means:**
- Impulse is severely underspending ($119 vs $121K needed)
- They're missing out on $419K in potential revenue by not bidding aggressively enough
- This is a massive opportunity to scale spend profitably

---

## Alternative Shorter Answer

"We use a statistically selected model (Linear, Quadratic, Logarithmic, or Power Law) based on 1.5 years of historical data, with a squared relationship as fallback:

1. **Select best model** for the brand/category based on statistical criteria (AIC, R², p-values)
2. **Calculate required spend** to reach ideal COS using the selected model (or squared relationship if insufficient data)
3. **Calculate expected revenue** at that spend using the selected model
4. **Money left on table** = Expected revenue - Current revenue

For Impulse (using squared relationship fallback):
- Required spend: (28.05% / 0.88%)² × $119 = $121,477
- Expected revenue: $121,477 / 28.05% = $433,075
- Money left on table: $433,075 - $13,594 = **$419,481**

The model accounts for diminishing returns - as spend increases, efficiency decreases. Check the `Spend_Revenue_Model_Used` column to see which model was applied."

---

## Key Points to Emphasize

1. **Statistically validated** (NEW - January 10, 2026) - Uses statistically selected models (Linear, Quadratic, Logarithmic, Power Law) based on 1.5 years of historical data
2. **Mathematically calculated** - Not arbitrary, based on actual performance data and statistical criteria (AIC, R², p-values)
3. **Uses diminishing returns model** - Realistic for advertising (more spend = lower efficiency)
4. **Transparent model selection** - Check `Spend_Revenue_Model_Used` column to see which model was applied (brand-specific, category-specific, global, or squared fallback)
5. **Same formula as your calculator** - Falls back to squared relationship from StatBid's COS Budget Calculator when insufficient data
6. **Based on actual data** - Current revenue ($13,594) comes from Google Ads/GA4 performance
7. **Shows real opportunity** - This is potential revenue if they scale to ideal COS using the most statistically appropriate model
8. **Complete documentation** - See Statistical Methods Report for all tested models and selection rationale
