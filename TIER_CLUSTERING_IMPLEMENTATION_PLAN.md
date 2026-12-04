# Tier Clustering Implementation Plan

## User Requirements

1. ✅ Remove "(All)" rows from detailed statistics - DONE
2. ⏳ Move legend above charts - IN PROGRESS
3. ⏳ Replace hardcoded tier thresholds with K-means clustering
4. ✅ Fix red line visibility - DONE (changed to brighter red, dashed line, thicker)

## K-Means Clustering Implementation

### Current Approach
- **Performance Tiers:** Hardcoded thresholds
  - High Performance: ≥ $10,000
  - Medium Performance: ≥ $1,000
  - Low Performance: < $1,000
  - No Performance: $0

### New Approach
- **Performance Tiers:** K-means clustering on revenue values
  - Determine optimal number of clusters (using elbow method or silhouette score)
  - Cluster revenue values
  - Create dynamic tier names (Tier 1, Tier 2, Tier 3, etc. or use descriptive names)
  - Round thresholds (e.g., 2345.87 → 2350)
  - Explain methodology in legend

### Implementation Steps

1. **Add K-Means Import**
   ```python
   from sklearn.cluster import KMeans
   ```

2. **Create Function to Determine Optimal Clusters**
   - Use elbow method or silhouette score
   - Try k=2 to k=5 (reasonable range for tiers)
   - Select optimal k

3. **Create Function to Cluster Revenue**
   - Filter out zero revenue (No Performance tier)
   - Cluster non-zero revenue values
   - Get cluster centroids (thresholds)
   - Round thresholds

4. **Create Dynamic Tier Names**
   - Sort clusters by revenue (ascending)
   - Name them: "Tier 1" (lowest), "Tier 2", "Tier 3", etc.
   - Or use descriptive names: "Low Performance", "Medium Performance", "High Performance" if 3 clusters

5. **Update `classify_performance_tier` Function**
   - Accept dynamic thresholds instead of hardcoded
   - Use rounded thresholds

6. **Update `add_tier_classifications` Function**
   - Calculate thresholds using K-means
   - Pass thresholds to classification function

7. **Update Legend**
   - Show actual thresholds (rounded)
   - Explain methodology: "Thresholds determined using K-means clustering on revenue values"

### Notes

- **Margin Tiers:** Keep current approach (hardcoded thresholds: 40%, 20%) OR also use K-means?
  - User didn't mention margin tiers, so keep current for now
  - Can add K-means for margin later if needed

- **Threshold Rounding:**
  - Round to nearest 50 for values < 1000
  - Round to nearest 100 for values >= 1000
  - Example: 2345.87 → 2350, 123.45 → 125

- **Legend Explanation:**
  - "Performance tiers determined using K-means clustering on revenue values"
  - "Optimal number of clusters: X (determined using [method])"
  - "Thresholds rounded to nearest [50/100]"
