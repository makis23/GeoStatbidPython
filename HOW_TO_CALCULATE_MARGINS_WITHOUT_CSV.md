# How to Calculate Margins for Clients Without Margin CSV

## Current Situation

The COS analyzer **requires margin data** to calculate ideal COS targets. Currently, margins are loaded from CSV files:
- `Daniel House Club Margin.csv`
- `Simply Seattle Margin.csv`
- `GroveMade Margin.csv`

## What Happens When Margin CSV is Missing?

The code has a **fallback mechanism**:

1. **If some brands have margins**: Uses "blended margin" (average of available margins) for missing brands
2. **If NO margin CSV exists**: The analysis will fail or use default values

## Options to Calculate Margins Without CSV

### **Option 1: Calculate from GMC Data (Price vs Cost)** ⭐ RECOMMENDED

If you have Google Merchant Center data with product prices and cost information:

```python
# Margin = (Price - Cost) / Price × 100
margin_pct = ((price - cost) / price) * 100
```

**Available GMC Fields:**
- `price.value` - Product selling price
- `salePrice.value` - Sale price (if on sale)
- Cost data might be in other GMC fields or need to be provided separately

**Implementation:**
1. Extract price from GMC data
2. Get cost data (from client, or estimate from industry averages)
3. Calculate margin per product
4. Create margin CSV automatically

### **Option 2: Use Industry Average Margins**

Use industry-standard margins based on product category:

| **Product Category** | **Typical Margin Range** | **Default** |
|---------------------|-------------------------|-------------|
| Furniture/Home Goods | 30-50% | 40% |
| Apparel/Clothing | 40-60% | 50% |
| Electronics | 10-30% | 20% |
| Accessories | 35-55% | 45% |
| Premium/Luxury | 50-70% | 60% |

**Implementation:**
1. Classify products by category (from GMC `googleProductCategory`)
2. Assign default margin based on category
3. Create margin CSV with category-based margins

### **Option 3: Calculate from Historical Revenue/Spend Data**

If you have historical revenue and cost data:

```python
# Margin = (Revenue - Cost) / Revenue × 100
# Where Cost = COGS + Shipping + Processing + Other Fees

margin_pct = ((revenue - total_cost) / revenue) * 100
```

**Available Data:**
- Revenue: From Google Ads `Conversion Value (USD)`
- Cost: Need COGS data (not directly available in Google Ads)
- Shipping: Can estimate from AOV
- Processing: Default 2.9%

**Limitation:** This requires COGS data which is usually not in Google Ads/GMC.

### **Option 4: Use Blended Margin (Current Fallback)**

The code already has this functionality:

```python
def calculate_blended_margin(cos_targets: pd.DataFrame) -> float:
    """
    Calculate blended margin based on overall catalogue.
    Used for brands missing from margin CSV.
    """
    # Weighted average by Gross_Sales (if available)
    # OR simple average if no sales data
```

**How it works:**
1. If you have margins for SOME products, calculate average
2. Use that average for products without margins
3. Weighted by sales volume if available

### **Option 5: Use Default Margin**

Set a single default margin for all products:

```python
DEFAULT_MARGIN_PCT = 35.0  # 35% default margin
```

**When to use:**
- No margin data available at all
- Client doesn't know margins
- Quick analysis needed

## Recommended Approach: Hybrid Method

**Best solution:** Combine multiple methods:

1. **Try to get actual margins from client** (most accurate)
2. **If not available, calculate from GMC price data** (if cost data available)
3. **If no cost data, use category-based defaults** (industry averages)
4. **For missing products, use blended margin** (average of known margins)
5. **As last resort, use single default margin** (e.g., 35%)

## Implementation Steps

### Step 1: Check Available Data

```python
# Check what data you have:
# - GMC price data?
# - Cost/COGS data?
# - Product categories?
# - Historical revenue/cost data?
```

### Step 2: Create Margin Calculation Function

```python
def calculate_margins_from_data(
    gmc_data: pd.DataFrame,
    cost_data: pd.DataFrame = None,
    category_defaults: Dict[str, float] = None
) -> pd.DataFrame:
    """
    Calculate margins from available data sources.
    
    Priority:
    1. Actual cost data (if available)
    2. Category-based defaults
    3. Blended margin
    4. Global default
    """
    margins = []
    
    for product in products:
        # Try method 1: Calculate from price/cost
        if cost_data and product in cost_data:
            margin = calculate_from_price_cost(product, cost_data)
        
        # Try method 2: Category default
        elif category_defaults and product.category in category_defaults:
            margin = category_defaults[product.category]
        
        # Method 3: Blended margin
        elif blended_margin:
            margin = blended_margin
        
        # Method 4: Global default
        else:
            margin = DEFAULT_MARGIN_PCT
        
        margins.append({
            'Brand': product.name,
            'Margin_Pct': margin,
            'Gross_Sales': None
        })
    
    return pd.DataFrame(margins)
```

### Step 3: Generate Margin CSV

```python
# Save calculated margins to CSV
margins_df.to_csv(f"{client_name} Margin.csv", index=False)
```

## Example: Creating Margin CSV for New Client

### Scenario: Client has GMC data but no margin CSV

```python
# 1. Load GMC data
gmc_data = load_gmc_data(client_name)

# 2. Extract product names and prices
products = gmc_data[['Product Name', 'price.value', 'googleProductCategory']]

# 3. Assign margins based on category
category_margins = {
    'Furniture': 40.0,
    'Home & Garden': 35.0,
    'Electronics': 25.0,
    # ... etc
}

# 4. Calculate margins
margins = []
for _, row in products.iterrows():
    product_name = row['Product Name']
    category = row['googleProductCategory']
    margin = category_margins.get(category, 35.0)  # Default 35%
    
    margins.append({
        'Brand': product_name,
        'Margin_Pct': margin,
        'Gross_Sales': None
    })

# 5. Save to CSV
margins_df = pd.DataFrame(margins)
margins_df.to_csv(f"{client_name} Margin.csv", index=False)
```

## Quick Start: Default Margin Approach

If you need to run analysis immediately without margin data:

1. **Create a simple CSV** with default margin:

```csv
Brand,Margin_Pct,Gross_Sales
Product 1,35,
Product 2,35,
Product 3,35,
...
```

2. **Or modify the code** to use default margin when CSV is missing:

```python
# In load_margin_data() function, add fallback:
if not file_path.exists():
    logger.warning(f"Margin file not found: {file_path}")
    logger.info(f"  Using default margin: {DEFAULT_MARGIN_PCT}%")
    # Create default margin DataFrame
    return create_default_margin_dataframe(client_name, DEFAULT_MARGIN_PCT)
```

## Current Code Behavior

**When margin CSV is missing:**
- Code logs error: `"Margin file not found"`
- Analysis may fail or skip COS target calculation
- Brands without margins won't have ideal COS targets

**When some brands are missing from CSV:**
- Code uses `calculate_blended_margin()` function
- Calculates average margin from available brands
- Applies blended margin to missing brands
- Logs: `"Found X brands without margin data - using blended margin (Y%)"`

## Recommendations

1. **Always try to get actual margins from client** (most accurate)
2. **If not available, use category-based defaults** (better than single default)
3. **Document margin source** in the CSV (add a "Source" column)
4. **Update margins periodically** as you get more accurate data
5. **Use blended margin as fallback** for missing products

## Next Steps

Would you like me to:
1. **Create a script** to automatically generate margin CSV from GMC data?
2. **Add default margin fallback** to the code when CSV is missing?
3. **Implement category-based margin assignment** from GMC categories?
4. **Create a margin estimation tool** that combines multiple methods?

Let me know which approach you prefer!
