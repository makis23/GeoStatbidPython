# Simply Seattle - Incrementality Test Design
## Executive Summary for Management

---

## 1. Introduction: What We're Trying to Answer

**The Big Question:**
Are our Google Ads actually creating new sales, or are we just paying for sales that would have happened anyway?

This is called an **incrementality test**. We want to know if turning ads OFF in some areas causes sales to drop. If sales drop → ads are working. If sales stay the same → we're wasting money.

**Why This Matters:**
- If ads are truly incremental, we should keep investing in them
- If ads aren't incremental, we're cannibalizing our own organic sales and wasting budget
- This test will give us a clear, data-driven answer

---

## 2. How We Designed the Test

### The Simple Idea
We're going to divide the United States into ZIP codes and split them into two groups:
- **Test Group (ADS OFF):** Turn ads OFF in these ZIP codes
- **Control Group (ADS ON):** Keep ads ON in these ZIP codes

After the test runs, we compare: Did sales drop in the Test group compared to Control? That tells us if ads are incremental.

### Why ZIP Codes?
- ZIP codes are small enough to split cleanly
- We have good sales data by ZIP from Shopify
- We can easily control which ZIPs see ads in Google Ads location targeting

---

## 3. The Challenge: Making Groups Comparable

**The Problem:**
If we randomly split ZIP codes, one group might have more sales naturally. Then we can't tell if a sales difference is from turning ads off, or just because that group was already different.

**Our Solution:**
We balanced the groups so they're nearly identical in historical performance:
- Same total historical sales (within $0.01)
- Same total historical orders (within 1 order)
- This ensures any difference we see is from the ads change, not pre-existing differences

**How We Did It:**
1. We looked at 1 year of Shopify sales data (Dec 2024 - Nov 2025)
2. We calculated total sales for each ZIP code
3. We used a balancing algorithm to split ZIPs into Test and Control groups
4. The algorithm tries thousands of combinations to find the most balanced split

---

## 4. Data Sources

We used two main data sources:

1. **Shopify Sales Data**
   - Daily sales by ZIP code
   - Includes total sales dollars and order counts
   - Date range: December 2024 - November 2025 (1 year of history)

2. **Google Ads Data**
   - Cost and conversion value by ZIP code
   - Shows how much we're spending and earning in each ZIP
   - Used to understand current ad performance

**The Process:**
- We matched ZIP codes between Shopify and Google Ads
- We found 5,721 ZIP codes with sales in Shopify
- Of those, 5,085 ZIP codes had Google Ads spending
- We focused on the 3,019 ZIPs with meaningful sales ($100+) for the test split

---

## 5. Results: Our Balanced Split

### Final Group Assignment
- **ADS_OFF_TEST:** 1,510 ZIP codes (ads will be turned OFF)
- **ADS_ON_CONTROL:** 1,509 ZIP codes (ads will stay ON)
- **EXCLUDED:** 2,702 ZIP codes (low volume, left unchanged)

### Balance Check (This Proves Our Split Works)
- **Test Group Sales:** $1,385,272.72
- **Control Group Sales:** $1,385,272.73
- **Difference:** $0.01 (0.00% difference) ✅

- **Test Group Orders:** 17,699 orders
- **Control Group Orders:** 17,700 orders
- **Difference:** 1 order (0.01% difference) ✅

**Why This Matters:**
These groups are nearly identical in historical performance. If we see a difference after turning ads off, we can confidently say it's because of the ads change, not because the groups were already different.

---

## 6. How Long Should the Test Run?

### Statistical Requirements
Based on our calculations, we need at least **7 days** to detect an effect (assuming ads are 100% incremental).

However, we recommend running the test for **30 days** because:
- Real-world noise (seasonality, random fluctuations)
- Attribution delays (sales might take time to show up)
- More robust statistical results

**Important Note:**
The 7-day minimum assumes ads are 100% incremental (best-case scenario). In reality, ads might only be 50% incremental. In that case:
- Minimum test length: ~28 days
- Recommended test length: ~60 days

We recommend starting with **30 days** and extending if needed.

---

## 7. How to Run the Script

### Prerequisites
You need two CSV files saved in: `C:\Users\User\Documents\GeoStatbidPython\`

1. **Shopify Export:**
   - Export from Shopify: "Sales by shipping postal code"
   - Must include: Date, Postal Code, Total Sales, Orders
   - Save with a name like: "Total sales by shipping postal code - 2024-12-15 - 2025-12-14.csv"

2. **Google Ads Export:**
   - From Google Ads API or manual export
   - Location-level data with Postal Code, Cost, Conversion Value
   - Save with a name like: "Simply_Seattle_PostalCode_Location_Data_YYYYMMDD_HHMMSS.csv"

### Running the Script

1. Open Command Prompt or PowerShell
2. Navigate to the folder:
   ```powershell
   cd C:\Users\User\Documents\GeoStatbidPython
   ```

3. Run the script:
   ```powershell
   python simply_seattle_incrementality_test_design.py
   ```

4. The script will:
   - Auto-detect your CSV files (or use manual file paths if specified)
   - Load and clean the data
   - Balance ZIP codes into Test/Control groups
   - Generate reports

### Output Files
The script creates files in: `C:\Users\User\Documents\GeoStatbidPython\Simply_Seattle_Incrementality\`

1. **Text Report:** `Simply_Seattle_Incrementality_Test_Design_YYYYMMDD_HHMMSS.txt`
   - Full methodology and results
   - Balance checks
   - Test duration recommendations

2. **Excel File:** `Simply_Seattle_ZIP_Summary_YYYYMMDD_HHMMSS.xlsx`
   - Sheet 1: All ZIPs (joined Shopify + Google Ads data)
   - Sheet 2: ADS_OFF_TEST (ZIPs where ads should be turned OFF)
   - Sheet 3: ADS_ON_CONTROL (ZIPs where ads should stay ON)
   - Sheet 4: EXCLUDED_UNCHANGED (low-volume ZIPs, no changes)

---

## 8. Implementation: What to Do Next

### Step 1: Apply ZIP Targeting in Google Ads
1. Open the Excel file created by the script
2. Go to the "ADS_ON_CONTROL" sheet
3. Copy the list of ZIP codes from the "Postal Code" column
4. In Google Ads, go to your campaign settings
5. Add these ZIP codes to Location Targeting (Target only these locations)
6. This automatically excludes the Test ZIPs (ads won't show there)

### Step 2: Verify the Split
After applying targeting:
- Check Google Ads location reports: Test ZIPs should show $0 cost
- Monitor Shopify sales by ZIP for both groups

### Step 3: Run the Test
- Keep ads OFF in Test ZIPs for the recommended duration (30 days minimum)
- Don't make other changes to campaigns during this time
- Monitor both groups daily

### Step 4: After the Test Ends
1. Export updated Shopify data (sales by ZIP, by day) for the test period
2. Export updated Google Ads Postal Code report for the test period
3. Re-run the script with the new data
4. The script will compare Test vs Control and tell you if ads are incremental

---

## 9. What the Results Will Tell Us

After the test, we'll know:

**If Sales Drop in Test Group:**
- Ads ARE incremental (they create new sales)
- We should continue investing in ads
- The size of the drop tells us how much value ads create

**If Sales Stay the Same in Test Group:**
- Ads are NOT incremental (cannibalization)
- Sales would happen anyway
- We're wasting money on ads that don't add value
- We should reduce or eliminate ad spending

**If Sales Increase in Test Group:**
- This is unexpected but possible (rare)
- Could indicate ads were actually hurting sales
- Would need further investigation

---

## 10. Conclusion

### Summary
We've designed a scientifically rigorous test to determine if Google Ads are creating incremental sales for Simply Seattle. The test uses:
- Geographic split (ZIP codes)
- Balanced groups (nearly identical historical performance)
- Simple methodology (turn ads OFF vs ON)
- Statistical rigor (proper test duration calculations)

### Next Steps
1. ✅ **Done:** Test design complete, groups balanced
2. ⏭️ **Next:** Apply ZIP targeting in Google Ads (Step 1 above)
3. ⏭️ **Next:** Run test for 30 days
4. ⏭️ **Next:** Re-run script with test results
5. ⏭️ **Next:** Make data-driven decision about ad investment

### Expected Timeline
- **Test Setup:** 1 day (apply targeting in Google Ads)
- **Test Duration:** 30 days minimum (recommended)
- **Analysis:** 1 day (run script, review results)
- **Total:** ~32-35 days from start to decision

### Risk Assessment
- **Low Risk:** Test ZIPs are balanced with Control, so we're not losing a disproportionate amount of revenue
- **Reversible:** We can turn ads back on anytime if needed
- **Scientific:** Methodology follows best practices for incrementality testing

---

## Technical Notes (For Reference)

### Script Location
`C:\Users\User\Documents\GeoStatbidPython\simply_seattle_incrementality_test_design.py`

### Key Parameters (Can Be Adjusted in Script)
- `MIN_SHOPIFY_TOTAL_SALES_FOR_SPLIT = 100.0` - Minimum sales threshold for ZIP inclusion
- `BACKTEST_TEST_DAYS = 30` - Historical comparison window
- `BACKTEST_BASELINE_DAYS = 60` - Baseline period for comparison
- `SIGNIFICANCE_ALPHA = 0.05` - Statistical significance level (5%)
- `POWER_LEVELS = (0.80, 0.90)` - Statistical power levels (80% and 90%)

### Algorithm Details
- Uses greedy optimization with random swaps to balance groups
- Minimizes difference in total sales and total orders between groups
- Objective function: weighted sum of sales difference and orders difference

---

**Questions?** Contact the analytics team for support with implementation or interpretation.

**Last Updated:** December 22, 2025



