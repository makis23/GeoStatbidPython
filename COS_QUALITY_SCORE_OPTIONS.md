# Quality Score: Can We Calculate It or Should We Fetch It?

## Current Data We Have

From Google Ads API (`shopping_performance_view`):
- ✅ **CTR (%)** - Actual click-through rate
- ✅ **Avg CPC (USD)** - Average cost per click
- ✅ **Impressions** - Number of times ad was shown
- ✅ **Clicks** - Number of clicks
- ✅ **Conversions** - Number of conversions
- ✅ **Cost (USD)** - Total spend

## What Quality Score Requires

Google's Quality Score (1-10 scale) is calculated from:
1. **Expected CTR** (Google's prediction, NOT actual CTR)
2. **Ad Relevance** (Above/Average/Below average rating)
3. **Landing Page Experience** (Above/Average/Below average rating)

## Option 1: Fetch Quality Score from API ✅ RECOMMENDED

**Can we fetch it?** 
- Quality Score IS available in Google Ads API
- But it's typically available at **keyword/campaign level**, not product level
- For Shopping campaigns, Quality Score might only be available at campaign level
- We'd need to query a different view (e.g., `keyword_view` or `campaign_view`)

**How to add it:**
```python
# In fetch_google_ads_shopping_performance, add:
metrics.quality_score  # If available for shopping campaigns
# Or query campaign_view separately for Quality Score
```

**Pros:**
- ✅ Official Google metric
- ✅ Most accurate
- ✅ Includes all components (Expected CTR, Ad Relevance, Landing Page Experience)

**Cons:**
- ⚠️ May not be available at product level (only campaign/keyword level)
- ⚠️ Would need separate API query or different view

## Option 2: Calculate Quality Score Approximation

**Can we approximate it?** Yes, but with limitations.

### Components We Can Approximate:

1. **CTR Component** (using Actual CTR as proxy):
   - High CTR (e.g., >5%) → High quality indicator
   - Low CTR (e.g., <1%) → Low quality indicator
   - Formula: `ctr_score = min(10, max(1, actual_ctr * 2))` (rough approximation)

2. **CPC Efficiency Component** (inferred from CPC):
   - Lower CPC relative to average → Higher quality
   - Higher CPC relative to average → Lower quality
   - Formula: `cpc_score = 10 - ((cpc / avg_cpc) - 1) * 5` (if CPC is 2x average, score drops)

3. **Performance Component** (CTR + Conversion Rate):
   - High CTR + High Conversion Rate → High quality
   - Low CTR + Low Conversion Rate → Low quality

### Approximation Formula (Proposed):

```python
def calculate_quality_score_approximation(row):
    """
    Approximate Quality Score from available metrics.
    Note: This is NOT Google's official Quality Score, but an approximation.
    """
    ctr = row.get('CTR (%)', 0) / 100  # Convert to decimal
    cpc = row.get('Avg CPC (USD)', 0)
    clicks = row.get('Clicks', 0)
    impressions = row.get('Impressions', 1)
    conversions = row.get('Conversions', 0)
    
    # Component 1: CTR Score (0-10)
    # Industry average CTR ~2-3%, high is 5%+, low is <1%
    if ctr > 0:
        if ctr >= 0.05:  # 5%+ CTR
            ctr_score = 10
        elif ctr >= 0.03:  # 3-5% CTR
            ctr_score = 7 + (ctr - 0.03) / 0.02 * 3  # 7-10
        elif ctr >= 0.02:  # 2-3% CTR
            ctr_score = 5 + (ctr - 0.02) / 0.01 * 2  # 5-7
        elif ctr >= 0.01:  # 1-2% CTR
            ctr_score = 3 + (ctr - 0.01) / 0.01 * 2  # 3-5
        else:  # <1% CTR
            ctr_score = max(1, ctr / 0.01 * 3)  # 1-3
    else:
        ctr_score = 1  # No clicks = very low quality
    
    # Component 2: CPC Efficiency Score (0-10)
    # Lower CPC relative to performance = better quality
    # If we have conversion data, factor that in
    conv_rate = conversions / clicks if clicks > 0 else 0
    
    # Normalize CPC (lower is better for same performance)
    # If CPC is high but conversion rate is high, that's acceptable
    # If CPC is high and conversion rate is low, that's bad quality
    
    if conv_rate > 0:
        # Effective CPC = CPC / Conversion Rate (cost per conversion proxy)
        # Lower effective CPC = better quality
        effective_cpc = cpc / conv_rate if conv_rate > 0 else cpc
        # Simple approximation: inverse relationship
        cpc_score = max(1, min(10, 10 - (effective_cpc / 10)))  # Rough approximation
    else:
        # No conversions, CPC alone
        cpc_score = max(1, min(10, 10 - (cpc / 5)))  # Rough approximation
    
    # Component 3: Volume Factor (has enough data?)
    # Google's Quality Score requires minimum impressions
    if impressions < 100:  # Not enough data
        volume_factor = 0.5  # Penalize low volume
    elif impressions < 1000:
        volume_factor = 0.8
    else:
        volume_factor = 1.0
    
    # Weighted average
    # Google's formula is proprietary, but typically:
    # CTR: 50% weight
    # Ad Relevance: 25% weight (we can't measure directly)
    # Landing Page: 25% weight (we can't measure directly)
    
    # Our approximation:
    quality_score = (ctr_score * 0.5 + cpc_score * 0.5) * volume_factor
    
    return max(1, min(10, round(quality_score, 1)))  # Clamp to 1-10 scale
```

### Better Approximation (Using Industry Benchmarks):

```python
def calculate_quality_score_approximation_v2(df):
    """
    More sophisticated approximation using relative performance.
    """
    # Calculate benchmarks from the data
    avg_ctr = df['CTR (%)'].median()
    avg_cpc = df['Avg CPC (USD)'].median()
    avg_conv_rate = (df['Conversions'].sum() / df['Clicks'].sum()) if df['Clicks'].sum() > 0 else 0
    
    def score_row(row):
        ctr = row['CTR (%)'] / 100
        cpc = row['Avg CPC (USD)']
        clicks = row['Clicks']
        conv_rate = row['Conversions'] / clicks if clicks > 0 else 0
        
        # CTR component (relative to median)
        if avg_ctr > 0:
            ctr_ratio = (ctr * 100) / avg_ctr
            if ctr_ratio >= 2.0:  # 2x median
                ctr_score = 10
            elif ctr_ratio >= 1.5:
                ctr_score = 8
            elif ctr_ratio >= 1.0:
                ctr_score = 6
            elif ctr_ratio >= 0.5:
                ctr_score = 4
            else:
                ctr_score = 2
        else:
            ctr_score = 5  # Average
        
        # CPC efficiency component
        if avg_cpc > 0:
            cpc_ratio = cpc / avg_cpc
            # Lower CPC relative to median = better (but adjust for performance)
            if conv_rate > 0:
                # Factor in conversion rate
                effective_cpc = cpc / conv_rate
                avg_effective_cpc = avg_cpc / avg_conv_rate if avg_conv_rate > 0 else avg_cpc
                efficiency_ratio = avg_effective_cpc / effective_cpc if effective_cpc > 0 else 1
                cpc_score = min(10, max(1, 5 + efficiency_ratio * 5))
            else:
                # No conversions, just CPC comparison
                cpc_score = max(1, min(10, 10 - (cpc_ratio - 1) * 3))
        else:
            cpc_score = 5  # Average
        
        # Volume factor (need enough data)
        impressions = row['Impressions']
        if impressions < 100:
            volume_factor = 0.7
        elif impressions < 1000:
            volume_factor = 0.9
        else:
            volume_factor = 1.0
        
        # Weighted average
        quality_score = (ctr_score * 0.6 + cpc_score * 0.4) * volume_factor
        
        return max(1, min(10, round(quality_score, 1)))
    
    return df.apply(score_row, axis=1)
```

**Pros:**
- ✅ Uses data we already have
- ✅ Can be calculated immediately
- ✅ Provides useful proxy for quality

**Cons:**
- ⚠️ Not Google's official Quality Score
- ⚠️ Doesn't include Ad Relevance or Landing Page Experience directly
- ⚠️ Approximation may not match Google's calculation
- ⚠️ Need to note in output that it's an approximation

## Option 3: Hybrid Approach

1. **Try to fetch official Quality Score** from API (if available)
2. **Fall back to approximation** if not available
3. **Label clearly** in output: "Official Quality Score" vs "Approximated Quality Score"

## Recommendation

**For Now (Immediate):**
- ✅ **Calculate Quality Score Approximation** using Option 2
- Add it to the analysis as "Approximated Quality Score"
- Clearly label it as an approximation in the output
- Use it to help prioritize recommendations

**Future Enhancement:**
- Try to fetch official Quality Score from Google Ads API
- Query `campaign_view` or `keyword_view` for Quality Score
- Replace approximation with official metric when available

## Implementation Plan

1. Add `calculate_quality_score_approximation()` function to script
2. Calculate approximated Quality Score during brand aggregation
3. Add Quality Score column to comparison results
4. Use Quality Score to enhance recommendations (prioritize quality fixes vs bid adjustments)
5. Add note in documentation that it's an approximation
