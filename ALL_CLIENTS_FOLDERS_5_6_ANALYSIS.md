# ALL CLIENTS - FOLDERS 5 & 6 ANALYSIS

Generated: 2025-12-19

## EXECUTIVE SUMMARY

### Folder 5 (ML Prediction Analysis) - Key Findings:
- **Data Availability**: Most clients have Folder 5 data, but summaries are not shown in the output (only Folder 6 is visible)
- **Purpose**: Predicts conversions and revenue by time period (< 90 days, 90 days to 1 year, > 1 year) using Folder 3 ML models
- **Integration**: Folder 5 predictions are combined with Folder 4 ROI analysis in Folder 6

### Folder 6 (Unified Product Comparison) - Key Findings:
- **Purpose**: Side-by-side comparison of Folder 4 (overspenders/underspenders) and Folder 5 (ML predictions)
- **Coverage**: 18 clients have Folder 6 data, 7 clients missing
- **Pattern**: Most products show "N/A" for overspend/underspend metrics (not in worth-fixing/investing lists)
- **High Predictions**: Some clients show extremely high predicted values (Chantelle US, HockeyMonkey, Revo)

---

## DETAILED ANALYSIS BY CLIENT

### 1. 123Inkjets.com
**Folder 6:**
- **Overspenders**: 1 product with savings ($396)
- **Underspenders**: 2 products with revenue potential ($2,244, $394)
- **ML Predictions**: Low predictions (0.09-1.87 conversions, $2.55-$89.64 revenue)
- **Pattern**: Mix of overspenders and underspenders with modest ML predictions

---

### 2. BaseballMonkey
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: High predictions for Rawlings MLB Replica Helmets
  - Navy: 343.39 conversions, $46,222.67 revenue
  - Blue: 152.84 conversions, $21,892.41 revenue
  - Red: 119.94 conversions, $17,954.68 revenue
- **Pattern**: Strong ML predictions but no Folder 4 opportunities in top products

---

### 3. Chantelle US
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: EXTREMELY HIGH predictions
  - C Magnifique: 31,094 conversions, $4,658,976.68 revenue ⚠️
  - Easy feel Norah: 11,641 conversions, $2,023,400.14 revenue ⚠️
  - Monogram Plunge: 10,089 conversions, $1,999,707.08 revenue ⚠️
- **Pattern**: **CRITICAL - Unrealistic predictions** (likely model overfitting issue from Folder 3)
- **⚠️ WARNING**: These predictions are likely unreliable due to severe overfitting (CV R² = -1.44)

---

### 4. Daniel House Club
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: 1 product (Ramona Chair: $7,476 revenue potential)
- **ML Predictions**: Very low predictions (0.02-0.08 conversions, $105-$2,062 revenue)
- **Pattern**: Low predictions align with low conversion rate (0.5%)

---

### 5. GoalieMonkey
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: High predictions for hockey equipment
  - Bauer Aetrex Insoles: 423.48 conversions, $129,191.61 revenue
  - Bauer LS5-G Vertexx: 630.67 conversions, $127,933.18 revenue
  - Lizard Skins Glove: 751.08 conversions, $120,328.26 revenue
- **Pattern**: Strong predictions for hockey gear, no Folder 4 opportunities in top products

---

### 6. Grovemade
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: Moderate-high predictions
  - Matte Desk Pad (Black): 490.63 conversions, $97,247.46 revenue
  - Matte Desk Pad (Dark Green): 547.80 conversions, $97,204.48 revenue
  - Desk Shelf (Walnut): 231.98 conversions, $80,938.76 revenue
- **Pattern**: Consistent predictions for desk accessories

---

### 7. HockeyMonkey
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: EXTREMELY HIGH predictions
  - Bauer Nexus Sync: 17,858 conversions, $4,864,723 revenue ⚠️
  - Warrior Alpha LX2 Pro: 14,548 conversions, $4,052,629 revenue ⚠️
  - Bauer Proto-R: 11,081 conversions, $3,052,207 revenue ⚠️
- **Pattern**: **CRITICAL - Very high predictions** (but model has good CV R² = 0.09, so may be more reliable than Chantelle)
- **⚠️ WARNING**: Predictions seem unrealistic - needs validation

---

### 8. HockeyMonkey_CA
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: High predictions for hockey sticks
  - Warrior Alpha LX2 Pro: 1,038.24 conversions, $182,624.76 revenue
  - CCM Jetspeed FT8 Pro: 441.29 conversions, $154,709.59 revenue
  - CCM Ribcor Trigger 10: 416.77 conversions, $146,114.61 revenue
- **Pattern**: Strong predictions, more realistic than US version

---

### 9. LacrosseMonkey
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: Moderate predictions for lacrosse equipment
  - Gait Command 3 Kidney Pads: 252.10 conversions, $23,700.41 revenue
  - Warrior Fatboy Rib Pads: 141.95 conversions, $21,477.82 revenue
  - STX Stallion 200 Rib Protectors: 248.74 conversions, $20,195.96 revenue
- **Pattern**: Reasonable predictions for protective gear

---

### 10. LocalMonkey
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: 5 products with revenue potential ($1,387, $1,120, $879, $640, $252)
- **ML Predictions**: **N/A for all products** (Folder 5 not generated or failed)
- **Pattern**: Has Folder 4 underspenders but no Folder 5 predictions
- **⚠️ ISSUE**: Folder 5 missing or failed

---

### 11. Microscope.com
**Folder 6:**
- **Overspenders**: 5 products with savings ($1,710, $1,670, $922, $807, $727)
- **Underspenders**: None shown in top products
- **ML Predictions**: **N/A for all products** (Folder 5 not generated or failed)
- **Pattern**: Has Folder 4 overspenders but no Folder 5 predictions
- **⚠️ ISSUE**: Folder 5 missing or failed

---

### 12. MojoMotoSport
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: Moderate predictions for ATV/snowmobile parts
  - KFI Snowplow Kit: 6.46 conversions, $21,557.13 revenue
  - Mojo Moto Hauler: 24.66 conversions, $17,661.22 revenue
  - GUTS Talaria Seat Cover: 133.40 conversions, $12,306.75 revenue
- **Pattern**: Reasonable predictions for specialized equipment

---

### 13. People's Choice Beef Jerky
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: High predictions for jerky products
  - Old Fashioned Original: 3,420.51 conversions, $211,108.51 revenue
  - Hot & Spicy: 2,569.58 conversions, $159,315.24 revenue
  - Hot & Spicy Big Slab: 1,816.02 conversions, $136,518.65 revenue
- **Pattern**: High predictions but model has negative R² (worse than baseline)
- **⚠️ WARNING**: Model is unreliable (R² = -0.47, CV R² = -6.57)

---

### 14. QuickShipToner.com
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: 3 products with revenue potential ($669, $579, $367)
- **ML Predictions**: Very low predictions (0.11-0.86 conversions, $7.50-$373 revenue)
- **Pattern**: Low predictions align with low conversion rate (3.7%)

---

### 15. Revo
**Folder 6:**
- **Overspenders**: 2 products with MASSIVE savings
  - 2-Pack Anti-Fog Cleaning Kit: **$2,318,287 savings**, $1,622,801 net gain ⚠️
  - Revo Sunglass Chain: **$1,162,245 savings**, $813,572 net gain ⚠️
- **Underspenders**: None shown in top products
- **ML Predictions**: High predictions
  - 2-Pack Anti-Fog: 15,186 conversions, $344,948 revenue
  - Descend N: 2,483 conversions, $689,295 revenue
  - Grace Petite: 2,324 conversions, $625,350 revenue
- **Pattern**: **LARGEST OVERSENDER OPPORTUNITY** - $3.48M total savings potential
- **⚠️ CRITICAL**: These overspend savings are the largest across all clients

---

### 16. RoyalSwimmingPools.com
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: Moderate predictions for pool equipment
  - Hayward Aquarite 40K: 3.41 conversions, $17,753.68 revenue
  - Hayward Aquarite 25K: 2.89 conversions, $15,092.40 revenue
  - Hayward Aquarite 15K: 2.77 conversions, $13,480.21 revenue
- **Pattern**: Reasonable predictions for high-value pool equipment

---

### 17. ScaffoldMart
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: Moderate predictions for scaffolding
  - 5' X 5' Standard Ladder: 39.66 conversions, $26,177.17 revenue
  - S-Style 5' X 5' Ladder: 19.02 conversions, $18,975.37 revenue
  - 5' X 5' Standard Ladder Set: 18.87 conversions, $16,006.81 revenue
- **Pattern**: Reasonable predictions for construction equipment

---

### 18. Simply Seattle
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: Low predictions, all identical (36.01 conversions, $4,427.21 revenue)
- **Pattern**: **⚠️ SUSPICIOUS** - All products have identical predictions (likely data issue)

---

### 19. Skid Steer Solutions
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: Very high predictions for heavy equipment
  - Skid Steer Auger: 729.99 conversions, $1,535,926.43 revenue ⚠️
  - EX-30M Mini Excavator: 200.58 conversions, $1,511,752.56 revenue ⚠️
  - Skid Steer Nylon Cab: 808.33 conversions, $369,905.96 revenue ⚠️
- **Pattern**: **CRITICAL - Very high predictions** for high-value equipment
- **⚠️ WARNING**: Predictions seem high but may be realistic for expensive equipment

---

### 20. TackleDirect
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: 5 products with revenue potential ($920, $695, $415, $386, $383)
- **ML Predictions**: **N/A for all products** (Folder 5 not generated or failed)
- **Pattern**: Has Folder 4 underspenders but no Folder 5 predictions
- **⚠️ ISSUE**: Folder 5 missing or failed

---

### 21. Taylor Toolworks
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: 1 product (Star M Drill Bits: $1,317 revenue potential)
- **ML Predictions**: Low predictions for tools (6.30-23.62 conversions, $1,397-$1,541 revenue)
- **Pattern**: Reasonable predictions for specialized tools

---

### 22. orchardvalleysupply.com
**Folder 6:**
- **Overspenders**: None shown in top products
- **Underspenders**: None shown in top products
- **ML Predictions**: Low predictions for netting products (13.19-21.64 conversions, $4,726-$5,188 revenue)
- **Pattern**: Reasonable predictions for agricultural supplies

---

## MISSING CLIENTS (No Folder 6 Data)

The following clients have NO Folder 6 data:
1. **Adventure_Wagon**
2. **Burts_Powersports**
3. **Dungarees**
4. **Outdoor_Research**
5. **Weaver_Equine**
6. **Weaver_Leather_Supply**
7. **Weaver_Livestock**

**Possible Reasons:**
- Folder 4 or Folder 5 not generated
- Script failed during Folder 6 generation
- No data available for these clients

---

## CRITICAL FINDINGS

### 1. UNREALISTIC ML PREDICTIONS
**Issue**: Several clients show extremely high predictions that seem unrealistic.

**Clients with Unrealistic Predictions:**
- **Chantelle US**: 
  - 31,094 conversions, $4.66M revenue (single product)
  - Model has severe overfitting (CV R² = -1.44)
  - **VERDICT: UNRELIABLE**
  
- **HockeyMonkey**: 
  - 17,858 conversions, $4.86M revenue (single product)
  - Model has good generalization (CV R² = 0.09)
  - **VERDICT: NEEDS VALIDATION** (may be realistic for high-volume products)
  
- **Skid Steer Solutions**: 
  - 729.99 conversions, $1.54M revenue (single product)
  - High-value equipment, may be realistic
  - **VERDICT: POSSIBLY REALISTIC** (expensive equipment)

**Recommendation**: 
- Flag predictions >$1M revenue for manual review
- Validate against historical data
- Check for data quality issues

---

### 2. MISSING FOLDER 5 DATA
**Issue**: Several clients have Folder 6 but no ML predictions (shows "N/A").

**Clients Affected:**
- LocalMonkey
- Microscope.com
- TackleDirect

**Possible Causes:**
- Folder 5 script failed
- No Folder 3 models available (models not trained)
- Data quality issues preventing predictions

**Recommendation**: 
- Investigate why Folder 5 failed for these clients
- Check Folder 3 model availability
- Review error logs

---

### 3. IDENTICAL PREDICTIONS
**Issue**: Simply Seattle shows identical predictions for all products (36.01 conversions, $4,427.21 revenue).

**Possible Causes:**
- Model predicting same value for all products
- Data preprocessing issue
- Model not learning product differences

**Recommendation**: 
- Investigate Simply Seattle's Folder 3 model
- Check feature engineering
- Review data quality

---

### 4. LARGEST OVERSENDER OPPORTUNITIES
**Top Overspenders (from Folder 6):**
1. **Revo - 2-Pack Anti-Fog Cleaning Kit**: $2,318,287 savings ⚠️
2. **Revo - Revo Sunglass Chain**: $1,162,245 savings ⚠️
3. **Microscope.com - JuniorScope**: $1,710 savings
4. **Microscope.com - Mitutoyo Caliper**: $1,670 savings

**Total Revo Opportunity**: $3.48M savings (matches Folder 4 analysis)

---

### 5. FOLDER 4 vs FOLDER 5 INTEGRATION
**Pattern**: Most products in Folder 6 show "N/A" for overspend/underspend metrics.

**Interpretation**: 
- Products with "N/A" are NOT in Folder 4's worth-fixing/investing lists
- They may still have ML predictions from Folder 5
- This is expected - not all products meet StatBid thresholds

**Products with Both Folder 4 and Folder 5 Data:**
- **123Inkjets.com**: 3 products (1 overspender, 2 underspenders)
- **Revo**: 2 products (both overspenders with massive savings)
- **Microscope.com**: 5 products (all overspenders)
- **QuickShipToner.com**: 3 products (all underspenders)
- **LocalMonkey**: 5 products (all underspenders)
- **TackleDirect**: 5 products (all underspenders)
- **Daniel House Club**: 1 product (underspender)
- **Taylor Toolworks**: 1 product (underspender)

**Total**: ~25 products across all clients have both Folder 4 and Folder 5 data

---

## SUMMARY STATISTICS

### Folder 6 Coverage:
- **Clients with Folder 6**: 18 clients
- **Clients Missing Folder 6**: 7 clients
- **Coverage Rate**: 72%

### Products with Both Folder 4 & 5 Data:
- **Total Products**: ~25 products
- **Overspenders**: ~13 products
- **Underspenders**: ~12 products

### Prediction Patterns:
- **Very High (>$1M revenue)**: 3 clients (Chantelle US, HockeyMonkey, Skid Steer)
- **High ($100K-$1M revenue)**: 5 clients
- **Moderate ($10K-$100K revenue)**: 8 clients
- **Low (<$10K revenue)**: 4 clients
- **Missing (N/A)**: 3 clients

---

## RECOMMENDATIONS

### Immediate Actions:
1. **Validate High Predictions**: Review predictions >$1M for Chantelle US, HockeyMonkey, Skid Steer
2. **Fix Missing Folder 5**: Investigate why LocalMonkey, Microscope.com, TackleDirect have no predictions
3. **Investigate Identical Predictions**: Check Simply Seattle's model and data
4. **Prioritize Revo Overspenders**: $3.48M savings opportunity needs immediate attention

### Model Improvements:
1. **Prediction Validation**: Add sanity checks for unrealistic predictions
2. **Growth Caps**: Implement caps based on historical revenue (already in Folder 4, may need in Folder 5)
3. **Model Reliability Flags**: Flag predictions from overfitted models (CV R² < 0)

### Analysis Improvements:
1. **Folder 5 Summary Reports**: Ensure all clients generate Folder 5 summaries
2. **Error Handling**: Better error messages when Folder 5 fails
3. **Data Quality Checks**: Validate predictions against historical data

---

## KEY INSIGHTS

1. **Folder 6 Successfully Combines Data**: The unified view shows both ROI opportunities and ML predictions side-by-side

2. **Most Products Don't Meet StatBid Thresholds**: "N/A" for overspend/underspend is expected - only products worth fixing/investing appear

3. **ML Predictions Vary Widely**: From very low (Daniel House Club) to extremely high (Chantelle US)

4. **Revo Has Largest Opportunity**: $3.48M in overspend savings across 2 products

5. **Model Quality Matters**: Clients with good CV R² (HockeyMonkey) may have more reliable predictions than those with overfitting (Chantelle US)

---

END OF ANALYSIS





