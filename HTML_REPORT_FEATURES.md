# HTML Report Features

## What the HTML Report Includes:

### 1. **Interactive Product Selector**
- Dropdown menu to select any product/brand
- Dynamically populates with all available products
- Shows product-specific analysis when selected

### 2. **Dynamic Parameter Controls**
- **AOV (Average Order Value)**: Input field with default value
- **COGS (Cost of Goods Sold)**: Input field with default value
- **LTV (Lifetime Value)**: Input field with default value
- **Shipping %**: Input field with default value (auto-calculated from AOV if empty)
- **LTV Multiplier**: Auto-calculated from margin if empty
- All inputs trigger automatic recalculation when changed

### 3. **Real-Time Recalculation**
- When any input changes, the entire report updates:
  - Summary metrics (Total Money Left, Total Excess Spend, Total Opportunity, Overall COS)
  - Detailed statistics table
  - Product-specific report
  - Tier group analysis

### 4. **Comparison Badges (Red/Green)**
- Shows changes when inputs are modified:
  - **Green badges**: Values increased (improved)
  - **Red badges**: Values decreased (worsened)
  - Displays the difference amount next to each metric

### 5. **Visualizations**
- **Time Series Chart**: COS over time by tier group (shows actual COS vs ideal COS target line)
- **Tier Group Performance Chart**: Bar charts showing actual vs ideal COS by tier
- **Money Impact Chart**: Visual representation of money left on table and excess spend

### 6. **Tier Group Analysis Table**
- Shows tier groups with:
  - Number of brands in each tier
  - Total revenue and spend
  - Average actual vs ideal COS
  - Money left on table
  - Excess spend

### 7. **Key Recommendations**
- Top priority actions:
  - Top overspender (with excess spend amount)
  - Top underspender (with money left on table)
  - Reliability warnings for unreliable calculations

### 8. **Data Sparsity Diagnostics** (if available)
- Observations per brand distribution
- Temporal coverage (date range, days span)
- Brand revenue concentration
- Recommendations for data collection

### 9. **Summary Metrics Box**
- Total Money Left on Table
- Total Excess Spend
- Total Opportunity
- Overall COS

### 10. **Product-Specific Report Section**
- Shows detailed analysis for selected product:
  - Actual vs Ideal COS
  - All three methods (Mathematical, ML-Optimized, Hybrid)
  - Money impact analysis
  - Recommendations

### 11. **Tier Group Definitions (Legend)**
- Explains margin tiers (Low/Medium/High Margin)
- Explains performance tiers (Low/Medium/High Performance)
- Shows methodology (K-means clustering thresholds)

### 12. **Auto-Calculations**
- **Dynamic Shipping**: Automatically estimated from AOV if input is empty
- **Margin-Based LTV Multiplier**: Automatically calculated from margin if input is empty
- These are defaults but can be overridden by user input

### 13. **Diagnostics Panel**
- Shows execution flow for debugging
- Displays brandData initialization status
- Shows product selector population status
- Helps identify where issues occur if interactivity fails

### 14. **Responsive Design**
- Clean, modern UI with gradient backgrounds
- Color-coded sections
- Hover effects on tables
- Professional styling

## Technical Implementation:
- **JavaScript**: Handles all interactivity (product selection, recalculation, updates)
- **JSON Data**: Brand data embedded in HTML for client-side processing
- **Event Listeners**: Attached to input fields and dropdown for real-time updates
- **DOM Manipulation**: Dynamically updates tables, metrics, and charts
- **Error Handling**: Robust error handling with diagnostics panel
