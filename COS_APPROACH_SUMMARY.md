# COS-Based Overspend/Underspend Analysis - Approach Summary

## Core Principle

**Ideal COS targets are MATHEMATICALLY CALCULATED, not set by humans.**

We do NOT compare against existing human-set COS targets. Instead:
1. We calculate the IDEAL COS target mathematically from margin data
2. We compare actual COS vs this ideal target
3. We SUGGEST the ideal target to clients

## The Approach

### Step 1: Calculate Ideal COS Target (Mathematical)
- **Formula**: `ideal_cos = ((1 - total_expenses) * revenue_basis) / 2`
- **Inputs**:
  - Margin % (from margin CSV)
  - COGS % (derived from margin)
  - Shipping % (default or client-provided)
  - Processing fees % (default or client-provided)
  - LTV (if available, otherwise use default 1.25x AOV)
  - AOV (calculated from performance data)

- **Output**: Ideal COS % per brand (e.g., "Brand X should target 21.9% COS")

### Step 2: Compare Actual vs Ideal
- **Actual COS**: `(Actual Spend / Actual Revenue) * 100`
- **Ideal COS**: Mathematically calculated from margin
- **Difference**: Shows where actual deviates from optimal

### Step 3: Identify Opportunities
- **Overspenders**: Actual COS > Ideal COS
  - Recommendation: "Reduce spend to reach ideal COS target of X%"
  
- **Underspenders**: Actual COS < Ideal COS
  - Recommendation: "Increase spend (bid more) to reach ideal COS target of X%"
  - Calculate money left on table using diminishing returns model

### Step 4: Suggest Ideal Targets to Clients
**We provide clients with:**
- "Based on your margin data, Brand X should target **21.9% COS**"
- NOT: "Your current target is X%, we suggest Y%"
- Instead: "Mathematically, the optimal COS for Brand X is 21.9%"

## Key Differences from Old Approach

### Old Approach (NOT what we're doing):
- ❌ Compare actual COS vs human-set target from invoice
- ❌ Adjust existing targets
- ❌ Work with what clients currently have

### New Approach (What we're doing):
- ✅ Calculate ideal COS mathematically from margin
- ✅ Compare actual vs ideal (not vs existing target)
- ✅ Suggest optimal targets to clients
- ✅ Provide data-driven recommendations

## What We Don't Need

- ❌ **Current COS target from invoice/system** - We calculate ideal, not compare to existing
- ❌ **Human-set targets** - Everything is mathematical
- ❌ **Historical target changes** - We calculate optimal, not track what was set

## What We Do Need

- ✅ **Margin data** (from CSV) - To calculate ideal COS
- ✅ **Actual performance data** (Google Ads, GA4) - To compare vs ideal
- ✅ **AOV/LTV data** (if available) - To refine ideal COS calculation
- ✅ **Fee data** (shipping, processing) - Or use defaults

## Client Recommendation Format

Instead of:
> "Your current COS target is 45%, but it should be 35%"

We say:
> "Based on your margin data (23.56% average margin), we've calculated that **Brand X should optimally target 21.9% COS**. Currently, you're at 28.5% COS, which is above optimal. We recommend reducing spend to reach the 21.9% ideal target."

This is more prescriptive and data-driven, not just adjusting existing targets.
