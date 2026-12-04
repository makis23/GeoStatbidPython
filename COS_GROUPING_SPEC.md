# COS Overspend/Underspend — Grouping Spec (Manager Decision)

**Date:** 2026-02-13  
**Source:** Manager response on how to group products in reports.

---

## Primary view: **By entity**

> "By entity is almost always the most useful, because that's the one that we have an active ability to change bids for / group around."

- **Entity** = the unit we can act on (product name / product title when available; otherwise brand in Option 3).
- Reports and overspend/underspend analysis should prioritize the **entity** level so we can change bids and group around it.

---

## Common groupings to support

1. **Price ranges**  
   - Example: under $100 vs over $100.  
   - Use product price (e.g. GMC `price.value` or equivalent) to bucket entities into bands (e.g. &lt;$100, $100–250, &gt;$250).  
   - Enables overspend/underspend by price tier.

2. **Brand**  
   - Group/segment by brand (already in pipeline from GMC/join).  
   - Reports and filters by brand.

3. **Product type (4-level hierarchy)**  
   - Structure: **PT1 → PT2 → PT3 → PT4** (e.g. Category → Subcategory → Type → Variant).  
   - **Source (from EDAs):** GMC has two candidate columns, both in joined data:
     - **`productTypes`** — custom hierarchy string, e.g. `Equipment > Hockey Pants > Ice Hockey Pants > Junior Ice Hockey Pants` (HockeyMonkey) or `Equipment > All Bats > Baseball Bats > Youth Baseball Bats (Little League)` (BaseballMonkey). Split on `" > "` to get PT1, PT2, PT3, PT4. Coverage in joined: ~85%+.
     - **`googleProductCategory`** — Google’s category, e.g. `Sporting Goods > Athletics > Figure Skating & Hockey > Hockey Protective Gear > Hockey Pants`. Same split for levels. Coverage in joined: ~84%+.
   - Prefer **`productTypes`** for PT1–PT4 if it matches the manager’s “product type” (four levels); use **`googleProductCategory`** as fallback or alternative dimension.

---

## Implementation notes (for COS pipeline)

- **Entity:** Already in use (product-level when available; Option 3 = brand). Keep entity as primary key for aggregation and for “change bids / group around.”
- **Brand:** Already available; ensure it is carried in aggregated output and in exports for grouping/filtering.
- **Price range:** Add a derived column from product price (e.g. `price.value`) with configurable breakpoints (e.g. 100, 250); optional column for grouping/filtering.
- **Product type (PT1–PT4):** Use GMC columns **`productTypes`** or **`googleProductCategory`** (both present in joined data per Post-Join EDA). Parse the `"Level1 > Level2 > Level3 > Level4"` string into PT1, PT2, PT3, PT4 and add to aggregated output.

---

## Summary

| Dimension    | Purpose                          | Status in pipeline     |
|-------------|-----------------------------------|------------------------|
| **Entity**  | Primary; bid/group actions        | In use (product/brand)  |
| **Brand**   | Grouping / filtering              | In use                 |
| **Price range** | e.g. &lt;$100 vs &gt;$100     | To add (from price)    |
| **Product type** | PT1 → PT2 → PT3 → PT4        | To add (parse from `productTypes` or `googleProductCategory`) |
