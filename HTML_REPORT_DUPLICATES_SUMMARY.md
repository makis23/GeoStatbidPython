# HTML report duplicate display summary

## Product report
**No duplicate displays.** Each section uses a different slice of the data:
- **Data Overview:** Totals (all products, full period).
- **Split Results:** By group (Control vs Test), full period.
- **Part 2 Baseline / Test:** By group and by period (baseline vs test).
- **Metrics table:** Account-level baseline vs test (no group split); includes change and % change.

So the same metric is not shown twice with the same aggregation.

---

## State report – where the same results appear more than once

### 1. Account-level ads totals (full period)
The **same** numbers appear in two places:
- **Data Overview:** “Total Impressions”, “Total Clicks”, “Total Ad Cost”, “Total Conversions”, “Total Conversion Value” = `baseline_imp + test_imp`, `baseline_clicks + test_clicks`, etc.
- **Split Results → Control group:** “Account (Ads): Impressions …, Clicks …, Cost …, Conv …, Conv Val … (shared)” = same totals.

So full-period account-level ads are shown both in Data Overview and in Split Results.

### 2. Part 2 – Account (Ads) under Test repeats Control
In both the **Baseline** and **Test** period cards:
- **Control** shows Revenue, Purchases, then **Account (Ads)** with Impressions, Clicks, Cost, Conversions, Conv. Value.
- **Test** then shows Revenue, Purchases, then **Account (Ads)** with the exact same numbers again (with the note “same as Control – account-level”).

So the same account-level Ads block is shown twice per card (once under Control, once under Test).

### 3. Part 2 vs metrics table
- **Part 2 Baseline card:** Control (and Test) show `baseline_imp`, `baseline_clicks`, etc.
- **Part 2 Test period card:** Control (and Test) show `test_imp`, `test_clicks`, etc.
- **Metrics table:** “Baseline” column = same `baseline_*`; “Test” column = same `test_*`.

So the baseline/test account-level ads numbers appear both in Part 2 and in the metrics table (the table adds change and % change).

---

## Optional changes to reduce duplication (state report)

1. **Part 2 – Test:** Under Test, show only:  
   `Account (Ads): same as Control (account-level).`  
   and **omit** the repeated Impressions, Clicks, Cost, Conversions, Conv. Value lines.  
   That keeps structure clarity without repeating the same five numbers.

2. **Data Overview vs Split Results:** Either:
   - Add a short note in one place, e.g. “Account-level totals below also appear in Split Results (Control).”, or
   - Remove the account-level block from Split Results and keep it only in Data Overview (or the reverse).  
   Doing one of these makes it explicit that the number is the same, or removes the duplicate.

3. **Part 2 vs metrics table:** Part 2 is “by period (Baseline / Test) with Control vs Test (Revenue/Purchases) + shared Ads.” The metrics table is “account-level baseline vs test with change and %.” Keeping both is reasonable; if you want to avoid any repetition, you could remove the Account (Ads) block from Part 2 and keep only the metrics table for ads, or add a line under Part 2 like “Account-level baseline vs test: see table below.”

If you tell me which of these you want (e.g. only 1, or 1 and 2), I can apply the edits in the code.
