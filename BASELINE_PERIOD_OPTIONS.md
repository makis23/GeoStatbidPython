# BASELINE PERIOD OPTIONS - EXPLAINED

## THE ISSUE

**Current Setup:**
- Baseline: 16 months (480 days) 
- Test Period: 30 days
- **Ratio: 16:1 (baseline is 16x longer!)**

This seems unbalanced. Here are your options:

---

## OPTION 1: LONG BASELINE (16 months) - CURRENT DEFAULT

**Why use it:**
- ✅ More statistically reliable
- ✅ Accounts for seasonality (holidays, trends)
- ✅ Less affected by outliers
- ✅ Industry standard for incrementality analysis

**Why it might be too long:**
- ❌ Very different from test period length
- ❌ May include old data that's not relevant
- ❌ Harder to compare directly

**Best for:** When you want the most reliable baseline

---

## OPTION 2: MEDIUM BASELINE (3 months) - RECOMMENDED

**Why use it:**
- ✅ More balanced (3 months vs 1 month = 3:1 ratio)
- ✅ Recent data (more relevant)
- ✅ Still enough data for reliability
- ✅ Easier to compare

**Why it might not be enough:**
- ⚠️ Less data = slightly less reliable
- ⚠️ May miss some seasonality

**Best for:** Balanced comparison (RECOMMENDED)

---

## OPTION 3: SAME LENGTH (30 days) - MOST BALANCED

**Why use it:**
- ✅ Perfect 1:1 comparison
- ✅ Most balanced
- ✅ Same time period length

**Why it might not be ideal:**
- ❌ Less data = less reliable baseline
- ❌ One month might be an outlier
- ❌ Harder to establish "normal" performance

**Best for:** When you want the most direct comparison

---

## COMPARISON TABLE

| Option | Baseline Length | Test Period | Ratio | Reliability | Balance |
|--------|----------------|-------------|-------|-------------|---------|
| **Option 1** | 16 months | 30 days | 16:1 | ⭐⭐⭐⭐⭐ | ⭐ |
| **Option 2** | 3 months | 30 days | 3:1 | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| **Option 3** | 30 days | 30 days | 1:1 | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |

---

## RECOMMENDATION

**Use Option 2 (3 months baseline)** because:
1. More balanced (3:1 ratio vs 16:1)
2. Still reliable (90 days of data)
3. Recent data (more relevant)
4. Easier to understand and explain

---

## HOW TO CHANGE IN SCRIPT

In `grovemade_incrementality_analysis_complete.py`, find:

```python
# OPTION 1: Long baseline (16 months)
# BASELINE_START = datetime.now().date() - timedelta(days=480)

# OPTION 2: Shorter baseline (3 months) - RECOMMENDED
BASELINE_START = TEST_PERIOD_START - timedelta(days=90)

# OPTION 3: Same length as test period (30 days)
# BASELINE_START = TEST_PERIOD_START - timedelta(days=30)
```

Uncomment the option you want and comment out the others.

---

## CURRENT SETTING

**Script is now set to Option 2 (3 months baseline)** for a more balanced comparison.

This means:
- Baseline: 3 months before test period starts
- Test Period: 30 days during ads
- Ratio: 3:1 (much more balanced!)





