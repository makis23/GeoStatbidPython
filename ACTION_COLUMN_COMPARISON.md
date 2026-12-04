# Why the Suggested actions (measurable) table works — and how the group tables match

## Per-product table ("Suggested actions (measurable)")

**Data flow**

1. **Build** (`build_suggested_actions`, ~7567–7605):  
   - Filters comparison_df to Overspenders/Underspenders, sorts by excess / money left.  
   - For each row it gets **Actual_COS**, **Expected_COS**, **Excess_Spend** (or Money_Left_on_Table) from the comparison dataframe.  
   - **tROAS**: `_troas_from_cos(exp)` = 10000 ÷ Expected COS, capped 50–2000%; N/A when Expected COS < 2%.  
   - **Action text** is built once per row and stored in the list:
     - Overspender: `action` = "Raise tROAS to X%" or "Reduce budget (excess below); tROAS N/A when Expected COS < 2%"; `action_alt` = "Or reduce budget by $X" (X = Excess_Spend).  
     - Underspender: same idea with "Lower tROAS" / "Add budget" and "Or add budget (headroom ~$X…)".  

2. **Render** (`_render_suggested_actions_html`, ~7626–7645):  
   - Table has a dedicated column `<th>Action</th>`.  
   - For each row it outputs: `action + ". " + action_alt` (both html-escaped).  
   - So the cell is exactly the precomputed string, e.g.  
     `"Reduce budget (excess below); tROAS N/A when Expected COS < 2%. Or reduce budget by $396"`.

**Why it works**

- Action text is computed in one place when building the list, then the HTML only has to output it in the Action column.  
- Same wording and logic (tROAS from Expected COS, N/A when < 2%, dollar amounts from excess/money left).

---

## Group summary tables (price band K-Means & product type PT1)

**Same logic, different inputs**

- Group rows don’t have a precomputed **Excess_Spend** or **Money_Left_on_Table** column.  
- They have **Actual_COS**, **Expected_COS**, and **Total_Revenue** per group.  
- So the **same** action text is derived by:
  - **Excess** (overspend) = (Actual_COS − Expected_COS) / 100 × Total_Revenue  
  - **Money left** (underspend) = (Expected_COS − Actual_COS) / 100 × Total_Revenue  
  - tROAS = 10000 ÷ Expected COS (capped 50–2000%), N/A when Expected COS < 2%.

That’s exactly what `_group_row_action_text(actual_cos, expected_cos, total_revenue)` does (~7680). It returns the same kind of string as the per-product table:  
e.g. `"Reduce budget (excess below); tROAS N/A when Expected COS < 2%. Or reduce budget by $396"`.

**What the group tables need**

- When building the **cluster** and **PT1** summary tables in `generate_html_report`:
  - For each row, call `_action = _group_row_action_text(actual_cos, expected_cos, total_revenue)`.
  - Add an 11th column: `<th>Action</th>` in the header and `<td>…{html.escape(_action)}…</td>` in each data row.
  - Use `colspan="11"` (not 10) for the "No clusters" / "No product types" placeholder row.

So the **logic** is the same as the per-product table; the only difference is that the per-product table uses precomputed Excess_Spend/Money_Left_on_Table from the comparison dataframe, while the group table computes the same thing from (Actual_COS, Expected_COS, Total_Revenue) via `_group_row_action_text`. The wording and rules (tROAS N/A when Expected COS < 2%, "Or reduce budget by $X", etc.) are identical.
