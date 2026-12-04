##############################################################################
# PRODUCT-BASED CATALOG TEST MONITORING - SIMPLY SEATTLE (Python)
# Uses itemName GA4 Monitoring
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import os
import matplotlib.pyplot as plt
from scipy import stats
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle
import glob

# Import seasonality and lifecycle utilities
import seasonality_utils as seasonality
import lifecycle_utils as lifecycle

##############################################################################
# CONFIGURATION
##############################################################################

output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
simplyseattle_dir = os.path.join(output_dir, "SIMPLYSEATTLE")
splits_dir  = os.path.join(simplyseattle_dir, "product_splits")
reports_dir = os.path.join(simplyseattle_dir, "reports")
plots_dir   = os.path.join(simplyseattle_dir, "plots")

os.makedirs(splits_dir,  exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir,   exist_ok=True)

client_name = "Simply Seattle"
test_name_split = "Product-Based Catalog Split"   # name used in ab_tests (from script 01)
test_name = "Product-Based Catalog Monitoring (GA4)"
ga4id = "314888812"
channel = "Sitewide"

# ── DB config ──────────────────────────────────────────────────────────────
# Set DB_ENABLED = False to skip all database writes (file-only mode).
DB_ENABLED = True
ARGOS_USER_EMAIL = "efthymios@statbid.com"
# ──────────────────────────────────────────────────────────────────────────

# VALIDATION MODE: Use 2024 dates (April-October 2024) to match Script 3
validation_end_date = date(2024, 10, 28) - timedelta(days=1)
validation_start_date = validation_end_date - relativedelta(months=6)

# Split the 6 months into two periods for comparison (3 + 3)
split_point = validation_end_date - relativedelta(months=3)
baseline_start = validation_start_date
baseline_end = split_point - timedelta(days=1)
test_start = split_point
test_end = validation_end_date

script_start_time = datetime.now()

print("\n" + "="*80)
print("PRODUCT-BASED CATALOG TEST MONITORING - SIMPLY SEATTLE (GA4)")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# STEP 1: LOAD SPLIT ASSIGNMENT (DB preferred, CSV fallback)
##############################################################################

print("STEP 1: Loading split assignment...\n")

# Shared DB state — populated here if DB_ENABLED, reused in STEP 9
_db_conn = None
_ab_test_id = _gen_id = _ctrl_gid = _test_gid = None
control_products = test_products = set()
split_file = None  # set to CSV path if CSV fallback is used

if DB_ENABLED:
    try:
        from ab_testing_db import get_db_connection, get_website_id, get_launched_generation_and_groups
        _db_conn = get_db_connection()

        _website_id = get_website_id(_db_conn, client_name)
        if not _website_id:
            raise ValueError(f"No website found for '{client_name}'")

        _cur = _db_conn.cursor()
        _cur.execute(
            "SELECT id FROM ab_tests WHERE website_id = %s AND name = %s LIMIT 1",
            (_website_id, test_name_split),
        )
        _row = _cur.fetchone()
        _cur.close()
        if not _row:
            raise ValueError(f"No ab_test found for '{test_name_split}'. Run script 01 first.")
        _ab_test_id = int(_row[0])

        _gen_id, _ctrl_gid, _test_gid, = get_launched_generation_and_groups(_db_conn, _ab_test_id)

        # Load product assignments from DB
        _cur = _db_conn.cursor()
        _cur.execute("SELECT unit_value FROM ab_test_units WHERE group_id = %s", (_ctrl_gid,))
        control_products = {r[0] for r in _cur.fetchall()}
        _cur.execute("SELECT unit_value FROM ab_test_units WHERE group_id = %s", (_test_gid,))
        test_products = {r[0] for r in _cur.fetchall()}
        _cur.close()

        print(f"  ✓ Loaded from DB (ab_test_id={_ab_test_id}, generation_id={_gen_id})")
        print(f"  ✓ Control products: {len(control_products)}")
        print(f"  ✓ Test products: {len(test_products)}\n")

    except Exception as _db_load_err:
        print(f"  ⚠️  DB load failed, falling back to CSV: {_db_load_err}")
        _db_conn = None

# CSV fallback
if not control_products:
    split_files = sorted(glob.glob(os.path.join(splits_dir, "simplyseattle-products-*_split.csv")))
    # Also search the csvs_dir for files written by script 01
    split_files += sorted(glob.glob(os.path.join(
        simplyseattle_dir, "csvs", "01_SIMPLYSEATTLE_PRODUCT_SPLIT_*.csv"
    )))
    if not split_files:
        print("ERROR: No split file found. Run script 01 or ab_split_runner.py first.")
        exit(1)

    split_file = sorted(split_files)[-1]
    print(f"  Loading from CSV: {os.path.basename(split_file)}")
    product_split = pd.read_csv(split_file)
    product_split['Test'] = product_split['Group']
    control_products = set(product_split[product_split['Test'] == 'Control Group']['Product'].values)
    test_products    = set(product_split[product_split['Test'] == 'Test Group 1']['Product'].values)
    print(f"  ✓ Control products: {len(control_products)}")
    print(f"  ✓ Test products: {len(test_products)}\n")

##############################################################################
# STEP 2: AUTHENTICATE & FETCH DATA
##############################################################################

print("STEP 2: Authenticating and fetching GA4 data...\n")

def ga4_authenticate():
    """Authenticate with GA4 API"""
    SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
    creds = None
    
    secrets_dir = os.path.join(r"C:\Users\User\Documents\GeoStatbid", ".secrets")
    os.makedirs(secrets_dir, exist_ok=True)
    python_token_path = os.path.join(secrets_dir, 'python_ga4_token.pickle')
    
    if os.path.exists(python_token_path):
        with open(python_token_path, 'rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            client_secrets = os.path.join(
                r"C:\Users\User\Documents\GeoStatbid",
                "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
            )
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets, SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open(python_token_path, 'wb') as token:
            pickle.dump(creds, token)
    
    return BetaAnalyticsDataClient(credentials=creds)

client = ga4_authenticate()

print(f"  Baseline period: {baseline_start.strftime('%B %d, %Y')} to {baseline_end.strftime('%B %d, %Y')}")
print(f"  Test period: {test_start.strftime('%B %d, %Y')} to {test_end.strftime('%B %d, %Y')}\n")

# Fetch BASELINE data
print("  Fetching baseline data (itemName)...")
request_baseline = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemName")
    ],
    metrics=[
        Metric(name="itemRevenue"),
        Metric(name="itemsPurchased")
    ],
    date_ranges=[DateRange(
        start_date=baseline_start.strftime("%Y-%m-%d"),
        end_date=baseline_end.strftime("%Y-%m-%d")
    )],
    limit=100000
)

response_baseline = client.run_report(request_baseline)
baseline_rows = []
for row in response_baseline.rows:
    baseline_rows.append({
        'date': row.dimension_values[0].value,
        'product': row.dimension_values[1].value,
        'revenue': float(row.metric_values[0].value),
        'purchases': float(row.metric_values[1].value)
    })

baseline_df = pd.DataFrame(baseline_rows)
baseline_df['date'] = pd.to_datetime(baseline_df['date'])

print(f"  ✓ Baseline: {len(baseline_df):,} rows\n")

# Fetch TEST period data
print("  Fetching test period data (itemName)...")
request_test = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemName")
    ],
    metrics=[
        Metric(name="itemRevenue"),
        Metric(name="itemsPurchased")
    ],
    date_ranges=[DateRange(
        start_date=test_start.strftime("%Y-%m-%d"),
        end_date=test_end.strftime("%Y-%m-%d")
    )],
    limit=100000
)

response_test = client.run_report(request_test)
test_rows = []
for row in response_test.rows:
    test_rows.append({
        'date': row.dimension_values[0].value,
        'product': row.dimension_values[1].value,
        'revenue': float(row.metric_values[0].value),
        'purchases': float(row.metric_values[1].value)
    })

test_df = pd.DataFrame(test_rows)
test_df['date'] = pd.to_datetime(test_df['date'])

print(f"  ✓ Test: {len(test_df):,} rows\n")

##############################################################################
# STEP 3: SEGMENT BY GROUP
##############################################################################

print("STEP 3: Segmenting data by control/test groups...\n")

# Clean products
baseline_df['product'] = baseline_df['product'].fillna('(not set)').replace('', '(not set)')
test_df['product'] = test_df['product'].fillna('(not set)').replace('', '(not set)')

# Assign groups
baseline_df['group'] = baseline_df['product'].apply(
    lambda x: 'Control' if x in control_products else ('Test' if x in test_products else 'Other')
)
test_df['group'] = test_df['product'].apply(
    lambda x: 'Control' if x in control_products else ('Test' if x in test_products else 'Other')
)

# Remove "Other" (uncategorized)
baseline_df = baseline_df[baseline_df['group'] != 'Other']
test_df = test_df[test_df['group'] != 'Other']

print(f"Baseline Period:")
print(f"  {len(baseline_df):,} rows")

print(f"\nTest Period:")
print(f"  {len(test_df):,} rows\n")

##############################################################################
# STEP 4: AGGREGATE BY GROUP
##############################################################################

print("STEP 4: Aggregating by group and date...\n")

# Aggregate baseline by group and date
baseline_daily = baseline_df.groupby(['date', 'group']).agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

# Aggregate test by group and date
test_daily = test_df.groupby(['date', 'group']).agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

# Summary statistics
baseline_summary = baseline_df.groupby('group').agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

test_summary = test_df.groupby('group').agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

print(f"BASELINE PERIOD SUMMARY")
print(f"========================")
for _, row in baseline_summary.iterrows():
    print(f"{row['group']}:")
    print(f"  • Total Revenue: ${row['revenue']:,.0f}")
    print(f"  • Total Purchases: {row['purchases']:,.0f}")
    print(f"  • Daily Avg Revenue: ${row['revenue'] / (baseline_end - baseline_start).days:,.0f}")
    print(f"  • Daily Avg Purchases: {row['purchases'] / (baseline_end - baseline_start).days:,.0f}\n")

print(f"TEST PERIOD SUMMARY")
print(f"===================")
for _, row in test_summary.iterrows():
    print(f"{row['group']}:")
    print(f"  • Total Revenue: ${row['revenue']:,.0f}")
    print(f"  • Total Purchases: {row['purchases']:,.0f}")
    print(f"  • Daily Avg Revenue: ${row['revenue'] / (test_end - test_start).days:,.0f}")
    print(f"  • Daily Avg Purchases: {row['purchases'] / (test_end - test_start).days:,.0f}\n")

# ── Daily group series (needed by Steps 4.5-6) ───────────────────────────────
baseline_daily_ctrl_rev   = baseline_df[baseline_df['group']=='Control'].groupby('date')['revenue'].sum()
baseline_daily_test_rev   = baseline_df[baseline_df['group']=='Test'   ].groupby('date')['revenue'].sum()
test_daily_ctrl_rev       = test_df[test_df['group']=='Control'        ].groupby('date')['revenue'].sum()
test_daily_test_rev       = test_df[test_df['group']=='Test'           ].groupby('date')['revenue'].sum()

baseline_daily_ctrl_purch = baseline_df[baseline_df['group']=='Control'].groupby('date')['purchases'].sum()
baseline_daily_test_purch = baseline_df[baseline_df['group']=='Test'   ].groupby('date')['purchases'].sum()
test_daily_ctrl_purch     = test_df[test_df['group']=='Control'        ].groupby('date')['purchases'].sum()
test_daily_test_purch     = test_df[test_df['group']=='Test'           ].groupby('date')['purchases'].sum()

# Per-product aggregates (CUPED covariate)
baseline_prod_rev = (baseline_df.groupby(['product', 'group'])['revenue']
                     .sum().reset_index().rename(columns={'revenue': 'rev_baseline'}))
test_prod_rev     = (test_df.groupby(['product', 'group'])['revenue']
                     .sum().reset_index().rename(columns={'revenue': 'rev_test'}))

##############################################################################
# STEP 4.5: CUPED ADJUSTMENT
##############################################################################

print("STEP 4.5: CUPED adjustment...\n")

def _cuped_theta(y_test, y_covariate):
    """theta = Cov(Y_test, Y_cov) / Var(Y_cov)."""
    y_t = np.asarray(y_test,      dtype=float)
    y_c = np.asarray(y_covariate, dtype=float)
    mask = np.isfinite(y_t) & np.isfinite(y_c)
    if mask.sum() < 3:
        return 0.0
    cov = np.cov(y_t[mask], y_c[mask])
    return float(cov[0, 1] / cov[1, 1]) if cov[1, 1] > 0 else 0.0

prod_cuped = test_prod_rev.merge(
    baseline_prod_rev[['product', 'rev_baseline']], on='product', how='left'
).copy()
prod_cuped['rev_baseline'] = prod_cuped['rev_baseline'].fillna(0)

cuped_results = {}
for grp in ['Control', 'Test']:
    g     = prod_cuped[prod_cuped['group'] == grp].copy()
    theta = _cuped_theta(g['rev_test'], g['rev_baseline'])
    mean_bl = g['rev_baseline'].mean()
    g['rev_cuped'] = g['rev_test'] - theta * (g['rev_baseline'] - mean_bl)
    std_raw   = g['rev_test'].std()
    std_cuped = g['rev_cuped'].std()
    var_red   = 1.0 - (std_cuped / std_raw) ** 2 if std_raw > 0 else 0.0
    cuped_results[grp] = {
        'theta':       theta,
        'sum_cuped':   float(g['rev_cuped'].sum()),
        'std_cuped':   float(std_cuped),
        'n':           len(g),
        'var_reduction': float(var_red),
    }
    print(f"  {grp}: theta={theta:.3f}  var_reduction={var_red:.1%}  "
          f"adjusted_total=${g['rev_cuped'].sum():,.0f}")

bl_days = max((baseline_end - baseline_start).days, 1)
te_days_count = max((test_end - test_start).days, 1)

bl_ctrl_day_avg = baseline_prod_rev[baseline_prod_rev['group']=='Control']['rev_baseline'].sum() / bl_days
bl_test_day_avg = baseline_prod_rev[baseline_prod_rev['group']=='Test'   ]['rev_baseline'].sum() / bl_days
te_ctrl_day_avg_cuped = cuped_results['Control']['sum_cuped'] / te_days_count
te_test_day_avg_cuped = cuped_results['Test'   ]['sum_cuped'] / te_days_count

did_cuped = (
    (te_test_day_avg_cuped / bl_test_day_avg if bl_test_day_avg > 0 else 1.0) -
    (te_ctrl_day_avg_cuped / bl_ctrl_day_avg if bl_ctrl_day_avg > 0 else 1.0)
)

# CUPED SE: scale the blended SE by sqrt(1 - avg_var_reduction)
# This correctly represents the CI width reduction from CUPED
_avg_var_red = (cuped_results['Control']['var_reduction'] +
                cuped_results['Test'   ]['var_reduction']) / 2.0
se_cuped_raw = None  # computed after blended SE is known; placeholder
print(f"\n  CUPED DiD: {did_cuped:+.1%}  (avg var reduction: {_avg_var_red:.1%})\n")

##############################################################################
# STEP 4.6: PARALLEL TRENDS TEST
##############################################################################

print("STEP 4.6: Parallel trends test (baseline period)...\n")

_pt = pd.DataFrame({
    'ctrl': baseline_daily_ctrl_rev,
    'tst':  baseline_daily_test_rev,
}).dropna()
_pt.index = pd.DatetimeIndex(_pt.index)
_pt_weekly = _pt.resample('W').sum()
_pt_weekly['ratio'] = _pt_weekly['tst'] / _pt_weekly['ctrl'].replace(0, np.nan)
_pt_weekly = _pt_weekly.dropna(subset=['ratio'])

if len(_pt_weekly) > 4:
    _x = np.arange(len(_pt_weekly), dtype=float)
    pt_slope, _, _, pt_pval, _ = stats.linregress(_x, _pt_weekly['ratio'].values)
    parallel_ok = pt_pval > 0.10
else:
    pt_slope, pt_pval, parallel_ok = 0.0, 1.0, True

flag_pt = '[PASS]' if parallel_ok else '[WARN — DiD may carry bias]'
print(f"  Weekly ratio slope: {pt_slope:+.5f}/week  p={pt_pval:.3f}  {flag_pt}\n")

##############################################################################
# STEP 4.7: SAMPLE RATIO MISMATCH (SRM) CHECK
##############################################################################

print("STEP 4.7: SRM check (revenue balance during test period)...\n")

srm_ctrl  = float(test_daily_ctrl_rev.sum())
srm_test  = float(test_daily_test_rev.sum())
srm_total = srm_ctrl + srm_test
srm_ctrl_pct = srm_ctrl / srm_total if srm_total > 0 else 0.5

from scipy.stats import chisquare as _chisquare
_chi2_stat, chi2_pval = _chisquare([srm_ctrl, srm_test], [srm_total * 0.5, srm_total * 0.5])
srm_flag = chi2_pval < 0.01

print(f"  Control: {srm_ctrl_pct:.1%}  Test: {1 - srm_ctrl_pct:.1%}  "
      f"(chi² p={chi2_pval:.4f})  {'[SRM DETECTED]' if srm_flag else '[PASS]'}\n")

##############################################################################
# STEP 5: STATISTICAL ANALYSIS
# DiD · CUPED CI · weekly paired t-test · blended SE · Bonferroni
##############################################################################

print("STEP 5: Statistical analysis...\n")

def _did_stats(bl_ctrl, bl_test, te_ctrl, te_test):
    """Full DiD analysis for one metric. All inputs are daily pd.Series."""
    avg_bl_c = bl_ctrl.mean(); avg_bl_t = bl_test.mean()
    avg_te_c = te_ctrl.mean(); avg_te_t = te_test.mean()
    if avg_bl_c == 0 or avg_bl_t == 0:
        return None

    ctrl_lift = avg_te_c / avg_bl_c - 1.0
    test_lift = avg_te_t / avg_bl_t - 1.0
    did       = test_lift - ctrl_lift

    # Normalised daily DiD → weekly for t-test
    norm_c = (te_ctrl / avg_bl_c).dropna()
    norm_t = (te_test / avg_bl_t).dropna()
    daily_s = (norm_t - norm_c).dropna()
    daily_s.index = pd.DatetimeIndex(daily_s.index)
    weekly_s = daily_s.resample('W').mean().dropna()
    n_w = len(weekly_s)

    if n_w > 1:
        t_stat, p_raw = stats.ttest_1samp(weekly_s, 0)
        se_t = float(weekly_s.std(ddof=1) / np.sqrt(n_w))
        weekly_std = float(weekly_s.std(ddof=1))
    else:
        t_stat, p_raw, se_t, weekly_std = 0.0, 1.0, np.inf, np.inf

    return {
        'ctrl_lift':  ctrl_lift, 'test_lift': test_lift, 'did': did,
        'se_t':       se_t,      'p_raw':     p_raw,     't_stat': t_stat,
        'weekly_did': weekly_s,  'n_weeks':   n_w,       'weekly_std': weekly_std,
    }

rev_st   = _did_stats(baseline_daily_ctrl_rev,   baseline_daily_test_rev,
                       test_daily_ctrl_rev,        test_daily_test_rev)
purch_st = _did_stats(baseline_daily_ctrl_purch, baseline_daily_test_purch,
                       test_daily_ctrl_purch,      test_daily_test_purch)

# Bonferroni (2 metrics)
p_bonf_rev   = min((rev_st  ['p_raw'] if rev_st   else 1.0) * 2, 1.0)
p_bonf_purch = min((purch_st['p_raw'] if purch_st else 1.0) * 2, 1.0)

# Bootstrap SE from most recent split report
def _read_moe(rpts_dir):
    import glob as _glob
    files = sorted(_glob.glob(os.path.join(rpts_dir, "simplyseattle-products-*.txt")))
    if not files:
        return 0.094
    try:
        with open(files[-1]) as _f:
            for _line in _f:
                if '30-day test:' in _line:
                    return float(_line.split('±')[1].strip().rstrip('%')) / 100
    except Exception:
        pass
    return 0.094

se_boot = _read_moe(reports_dir) / 1.96

# Blended SE (spec §7.1)  bootweight = 1 at day 0 → 0 at TARGET_DAYS
TARGET_DAYS = 90
te_days_el  = (test_end - test_start).days
bootweight  = max(0.0, 1.0 - te_days_el / TARGET_DAYS)

def _se_blend(se_t_val, bw):
    st = se_t_val if np.isfinite(se_t_val) else se_boot
    return bw * se_boot + (1 - bw) * st

se_bl_rev   = _se_blend(rev_st  ['se_t'] if rev_st   else se_boot, bootweight)
se_bl_purch = _se_blend(purch_st['se_t'] if purch_st else se_boot, bootweight)
# CUPED CI: same blended SE scaled by sqrt(1 - avg_var_reduction)
se_bl_cuped = se_bl_rev * float(np.sqrt(max(0.01, 1.0 - _avg_var_red)))

def _ci95(center, se):
    return center - 1.96 * se, center + 1.96 * se

ci_rev   = _ci95(rev_st  ['did'] if rev_st   else 0.0, se_bl_rev)
ci_purch = _ci95(purch_st['did'] if purch_st else 0.0, se_bl_purch)
ci_cuped = _ci95(did_cuped, se_bl_cuped)

# Status labels (spec §7.2)
TARGET_LIFT = 0.10

def _status(lo, hi, days_el, tgt_days=TARGET_DAYS, tgt_lift=TARGET_LIFT):
    if days_el < 14:
        return 'Insufficient data'
    if (hi - lo) > 2 * tgt_lift:
        return 'Within margin of error'
    reached = days_el >= tgt_days
    if lo > 0:
        return 'Statistically significant' if reached else 'Trending positive'
    if hi < 0:
        return 'Statistically significant (negative)' if reached else 'Trending negative'
    return 'Within margin of error'

status_rev   = _status(*ci_rev,   te_days_el)
status_purch = _status(*ci_purch, te_days_el)

print(f"  Days elapsed: {te_days_el}d / {TARGET_DAYS}d  |  bootweight: {bootweight:.2f}  "
      f"|  SE_boot: {se_boot:.4f}\n")

for label, st, ci, p_raw, p_bonf, status in [
    ('Revenue',   rev_st,   ci_rev,   rev_st  ['p_raw'] if rev_st   else 1.0,
     p_bonf_rev,   status_rev),
    ('Purchases', purch_st, ci_purch, purch_st['p_raw'] if purch_st else 1.0,
     p_bonf_purch, status_purch),
]:
    if st is None:
        continue
    print(f"  {label}:")
    print(f"    Control lift:    {st['ctrl_lift']:+.1%}")
    print(f"    Test lift:       {st['test_lift']:+.1%}")
    print(f"    DiD (raw):       {st['did']:+.1%}    CI: [{ci[0]:+.1%}, {ci[1]:+.1%}]")
    print(f"    p (raw):         {p_raw:.4f}   p (Bonferroni): {p_bonf:.4f}")
    print(f"    t-stat:          {st['t_stat']:+.3f}   weeks: {st['n_weeks']}")
    print(f"    Status:          {status}\n")

print(f"  Revenue CUPED-adj DiD: {did_cuped:+.1%}   CI: [{ci_cuped[0]:+.1%}, {ci_cuped[1]:+.1%}]")
print(f"  Parallel trends:  {'PASS' if parallel_ok else 'WARN'}")
print(f"  SRM check:        {'WARN' if srm_flag else 'PASS'}\n")

##############################################################################
# STEP 6: POWER CURVE
##############################################################################

print("STEP 6: Power curve...\n")

_weekly_std_rev = (rev_st['weekly_std'] if rev_st and np.isfinite(rev_st['weekly_std'])
                   else se_boot * 2.0)

def _power(d, tgt_lift, weekly_std, se_boot_v, tgt_d=TARGET_DAYS):
    bw  = max(0.0, 1.0 - d / tgt_d)
    n_w = max(d / 7.0, 1.0)
    st  = weekly_std / np.sqrt(n_w) if weekly_std > 0 and np.isfinite(weekly_std) else se_boot_v
    se  = bw * se_boot_v + (1 - bw) * st
    if se <= 0 or not np.isfinite(se):
        return 0.0
    ncp = tgt_lift / se
    return float(np.clip(stats.norm.cdf(ncp - 1.96) + stats.norm.cdf(-ncp - 1.96), 0, 1))

day_range    = list(range(7, TARGET_DAYS + 1, 7))
target_lifts = [0.05, 0.10, 0.15, 0.20]
power_curves = {
    tl: [_power(d, tl, _weekly_std_rev, se_boot) for d in day_range]
    for tl in target_lifts
}

header = f"  {'Days':>5}  " + "  ".join(f"{tl:>6.0%}" for tl in target_lifts)
print(header)
print("  " + "-" * (len(header) - 2))
for i, d in enumerate(day_range):
    row = f"  {d:>4}d  " + "  ".join(f"  {power_curves[tl][i]:>5.0%}" for tl in target_lifts)
    print(row)
print()

for tl in target_lifts:
    for i, d in enumerate(day_range):
        if power_curves[tl][i] >= 0.80:
            print(f"  80% power @ {tl:.0%} lift → Day {d}")
            break
    else:
        print(f"  80% power @ {tl:.0%} lift → beyond {TARGET_DAYS}d")
print()

##############################################################################
# STEP 7: VISUALIZATIONS
##############################################################################

print("STEP 7: Creating visualizations...\n")

fig, axes = plt.subplots(2, 3, figsize=(18, 10))
fig.suptitle(f'{client_name} — Product A/B Test Monitoring', fontsize=14, fontweight='bold')

# ── Plot 1: Daily revenue by group ───────────────────────────────────────────
ax = axes[0, 0]
for grp, col in [('Control', '#2196F3'), ('Test', '#FF9800')]:
    bl_s = baseline_daily[baseline_daily['group'] == grp].sort_values('date')
    te_s = test_daily[test_daily['group'] == grp].sort_values('date')
    ax.plot(bl_s['date'], bl_s['revenue'], color=col, alpha=0.5, lw=1.5, label=f'{grp} (baseline)')
    ax.plot(te_s['date'], te_s['revenue'], color=col, lw=2,   label=f'{grp} (test)', linestyle='--')
ax.axvline(test_start, color='gray', linestyle=':', alpha=0.7, label='Test start')
ax.set_title('Daily Revenue by Group')
ax.set_ylabel('Revenue ($)')
ax.legend(fontsize=7)
ax.grid(True, alpha=0.3)

# ── Plot 2: Daily purchases by group ─────────────────────────────────────────
ax = axes[0, 1]
for grp, col in [('Control', '#2196F3'), ('Test', '#FF9800')]:
    bl_s = baseline_daily[baseline_daily['group'] == grp].sort_values('date')
    te_s = test_daily[test_daily['group'] == grp].sort_values('date')
    ax.plot(bl_s['date'], bl_s['purchases'], color=col, alpha=0.5, lw=1.5, label=f'{grp} (baseline)')
    ax.plot(te_s['date'], te_s['purchases'], color=col, lw=2, linestyle='--', label=f'{grp} (test)')
ax.axvline(test_start, color='gray', linestyle=':', alpha=0.7)
ax.set_title('Daily Purchases by Group')
ax.set_ylabel('Purchases')
ax.legend(fontsize=7)
ax.grid(True, alpha=0.3)

# ── Plot 3: Weekly DiD with 95% CI band ──────────────────────────────────────
ax = axes[0, 2]
if rev_st and rev_st['n_weeks'] > 0:
    wd = rev_st['weekly_did']
    x_dates = wd.index  # DatetimeIndex after resample('W')
    ax.plot(x_dates, wd.values * 100, color='#9C27B0', lw=2, marker='o', markersize=4, label='Weekly DiD')
    _roll_se = rev_st['weekly_std'] / np.sqrt(max(1, rev_st['n_weeks']))
    ax.fill_between(x_dates,
                    (wd.values - 1.96 * _roll_se) * 100,
                    (wd.values + 1.96 * _roll_se) * 100,
                    alpha=0.2, color='#9C27B0', label='95% CI band')
ax.axhline(0, color='black', lw=1, linestyle='--')
ax.set_title('Weekly DiD — Revenue\n(test_lift − control_lift, normalised)')
ax.set_ylabel('DiD (%)')
ax.legend(fontsize=7)
ax.grid(True, alpha=0.3)

# ── Plot 4: Revenue balance ratio (SRM view) ─────────────────────────────────
ax = axes[1, 0]
_ratio_df = pd.DataFrame({
    'ctrl': pd.concat([baseline_daily_ctrl_rev, test_daily_ctrl_rev]),
    'tst':  pd.concat([baseline_daily_test_rev, test_daily_test_rev]),
}).dropna()
_ratio_df.index = pd.DatetimeIndex(_ratio_df.index)
_ratio_wk = _ratio_df.resample('W').sum()
_ratio_wk['ratio'] = _ratio_wk['tst'] / _ratio_wk['ctrl'].replace(0, np.nan)
ax.plot(_ratio_wk.index, _ratio_wk['ratio'], color='#4CAF50', lw=2)
ax.axhline(1.0, color='black', lw=1, linestyle='--', label='Perfect balance')
ax.axvline(pd.Timestamp(test_start), color='gray', linestyle=':', alpha=0.7, label='Test start')
ax.set_title('Revenue Balance Ratio (Test / Control)\n— SRM monitor')
ax.set_ylabel('Ratio')
ax.legend(fontsize=7)
ax.grid(True, alpha=0.3)

# ── Plot 5: Power curve ───────────────────────────────────────────────────────
ax = axes[1, 1]
colors_p = ['#F44336', '#FF9800', '#4CAF50', '#2196F3']
for tl, col in zip(target_lifts, colors_p):
    ax.plot(day_range, [p * 100 for p in power_curves[tl]], color=col, lw=2, label=f'{tl:.0%} lift')
ax.axhline(80, color='black', lw=1, linestyle='--', label='80% power')
ax.axvline(te_days_el, color='gray', linestyle=':', lw=1.5, label=f'Today (d={te_days_el})')
ax.set_title('Statistical Power by Test Duration')
ax.set_xlabel('Test days elapsed')
ax.set_ylabel('Power (%)')
ax.set_ylim(0, 105)
ax.legend(fontsize=7)
ax.grid(True, alpha=0.3)

# ── Plot 6: CUPED variance reduction ─────────────────────────────────────────
ax = axes[1, 2]
grps = ['Control', 'Test']
var_reds = [cuped_results[g]['var_reduction'] * 100 for g in grps]
bars = ax.bar(grps, var_reds, color=['#2196F3', '#FF9800'], alpha=0.8)
for bar, val in zip(bars, var_reds):
    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
            f'{val:.1f}%', ha='center', va='bottom', fontweight='bold')
ax.set_title('CUPED Variance Reduction\n(% of variance removed by covariate)')
ax.set_ylabel('Variance reduction (%)')
ax.set_ylim(0, max(var_reds) * 1.3 + 5)
ax.grid(True, alpha=0.3, axis='y')

plt.tight_layout()

timestamp = script_start_time.strftime("%Y%m%d_%H%M%S")
plot_path = os.path.join(plots_dir, f"02_SIMPLYSEATTLE_MONITORING_{timestamp}.png")
plt.savefig(plot_path, dpi=150, bbox_inches='tight')
print(f"  Plot saved: {plot_path}\n")

##############################################################################
# STEP 8: REPORT
##############################################################################

print("STEP 8: Writing report...\n")

def _fmt_pct(v):
    return f"{v:+.1%}" if v is not None else "N/A"

def _fmt_ci(lo, hi):
    return f"[{lo:+.1%}, {hi:+.1%}]"

report = f"""================================================================================
SIMPLY SEATTLE — PRODUCT A/B TEST MONITORING REPORT
================================================================================

Generated:      {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
Baseline:       {baseline_start.strftime('%Y-%m-%d')} to {baseline_end.strftime('%Y-%m-%d')}  ({bl_days}d)
Test period:    {test_start.strftime('%Y-%m-%d')} to {test_end.strftime('%Y-%m-%d')}  ({te_days_count}d)
Days elapsed:   {te_days_el}d of {TARGET_DAYS}d target
Split source:   {f"DB (ab_test_id={_ab_test_id}, generation_id={_gen_id})" if split_file is None else os.path.basename(split_file)}

RAW GROUP TOTALS
================================================================================
  Baseline Control: ${baseline_summary[baseline_summary['group']=='Control']['revenue'].values[0]:,.0f} rev  |  {baseline_summary[baseline_summary['group']=='Control']['purchases'].values[0]:,.0f} purch
  Baseline Test:    ${baseline_summary[baseline_summary['group']=='Test'   ]['revenue'].values[0]:,.0f} rev  |  {baseline_summary[baseline_summary['group']=='Test'   ]['purchases'].values[0]:,.0f} purch
  Test period Control: ${test_summary[test_summary['group']=='Control']['revenue'].values[0]:,.0f} rev  |  {test_summary[test_summary['group']=='Control']['purchases'].values[0]:,.0f} purch
  Test period Test:    ${test_summary[test_summary['group']=='Test'   ]['revenue'].values[0]:,.0f} rev  |  {test_summary[test_summary['group']=='Test'   ]['purchases'].values[0]:,.0f} purch

DIFFERENCE-IN-DIFFERENCES (DiD)
================================================================================
  Revenue:
    Control lift:        {_fmt_pct(rev_st['ctrl_lift'] if rev_st else None)}
    Test lift:           {_fmt_pct(rev_st['test_lift'] if rev_st else None)}
    DiD (raw):           {_fmt_pct(rev_st['did']       if rev_st else None)}
    DiD (CUPED-adj):     {_fmt_pct(did_cuped)}
    95% CI (blended SE): {_fmt_ci(*ci_rev)}
    CUPED CI:            {_fmt_ci(*ci_cuped)}
    p-value (raw):       {(f"{rev_st['p_raw']:.4f}") if rev_st else 'N/A'}
    p-value (Bonferroni):{p_bonf_rev:.4f}
    Weeks of test data:  {rev_st['n_weeks'] if rev_st else 0}
    Status:              {status_rev}

  Purchases:
    Control lift:        {_fmt_pct(purch_st['ctrl_lift'] if purch_st else None)}
    Test lift:           {_fmt_pct(purch_st['test_lift'] if purch_st else None)}
    DiD (raw):           {_fmt_pct(purch_st['did']       if purch_st else None)}
    95% CI (blended SE): {_fmt_ci(*ci_purch)}
    p-value (raw):       {(f"{purch_st['p_raw']:.4f}") if purch_st else 'N/A'}
    p-value (Bonferroni):{p_bonf_purch:.4f}
    Status:              {status_purch}

CUPED VARIANCE REDUCTION
================================================================================
  Control: theta={cuped_results['Control']['theta']:.3f}  var_reduction={cuped_results['Control']['var_reduction']:.1%}
  Test:    theta={cuped_results['Test'   ]['theta']:.3f}  var_reduction={cuped_results['Test'   ]['var_reduction']:.1%}
  Avg var reduction: {_avg_var_red:.1%}

BLENDED SE BREAKDOWN (Spec §7.1)
================================================================================
  Bootstrap SE (30d MOE / 1.96):  {se_boot:.4f}
  bootweight:                      {bootweight:.2f}  (day {te_days_el} of {TARGET_DAYS})
  Blended SE — revenue:            {se_bl_rev:.4f}
  Blended SE — purchases:          {se_bl_purch:.4f}
  Blended SE — CUPED:              {se_bl_cuped:.4f}

PRE-TEST DIAGNOSTICS
================================================================================
  Parallel trends (baseline): {'PASS' if parallel_ok else 'WARN'}  (slope={pt_slope:+.5f}/wk, p={pt_pval:.3f})
  SRM (revenue balance):      {'WARN' if srm_flag else 'PASS'}
    Control {srm_ctrl_pct:.1%} / Test {1-srm_ctrl_pct:.1%}  (chi² p={chi2_pval:.4f})

POWER CURVE
================================================================================
  Days    5%     10%    15%    20%"""

for i, d in enumerate(day_range):
    report += f"\n  {d:>3}d   " + "   ".join(f"{power_curves[tl][i]:>5.0%}" for tl in target_lifts)

report += f"""

  80% power thresholds:"""
for tl in target_lifts:
    for i, d in enumerate(day_range):
        if power_curves[tl][i] >= 0.80:
            report += f"\n    {tl:.0%} lift → Day {d}"
            break
    else:
        report += f"\n    {tl:.0%} lift → beyond {TARGET_DAYS}d"

report += f"""

================================================================================
Generated: {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
================================================================================
"""

report_path = os.path.join(reports_dir, f"02_SIMPLYSEATTLE_MONITORING_{timestamp}.txt")
with open(report_path, 'w', encoding='utf-8') as f:
    f.write(report)
print(f"  Report saved: {report_path}\n")

##############################################################################
# STEP 9: WRITE TO ARGOS DATABASE (Section 8 schema)
##############################################################################

if DB_ENABLED:
    print("STEP 9: Writing monitoring data to Argos database...\n")
    try:
        from ab_testing_db import (
            get_db_connection, get_website_id,
            get_launched_generation_and_groups,
            upsert_monitoring_snapshot, upsert_moe, upsert_test_result,
        )

        conn = get_db_connection()

        # ── Find the ab_test for this client ──────────────────────────────
        website_id = get_website_id(conn, client_name)
        if not website_id:
            raise ValueError(f"No website found in Argos for '{client_name}'.")

        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM ab_tests WHERE website_id = %s AND name = %s LIMIT 1",
            (website_id, test_name_split),
        )
        row = cursor.fetchone()
        cursor.close()
        if not row:
            raise ValueError(
                f"No ab_test row found for '{test_name_split}'. Run script 01 first."
            )
        ab_test_id = int(row[0])

        # ── Get launched snapshot's generation + group ids ─────────────────
        generation_id, ctrl_group_id, test_group_id = get_launched_generation_and_groups(
            conn, ab_test_id
        )
        if not generation_id:
            raise ValueError("ab_tests.launched_snapshot_id is NULL. Run script 01 first.")

        print(f"  ab_test_id={ab_test_id}  generation_id={generation_id}")
        print(f"  ctrl_group_id={ctrl_group_id}  test_group_id={test_group_id}")

        # ── Update MOE from the actual se_boot value ───────────────────────
        _moe_30_actual = float(se_boot * 1.96 * 100)
        import math as _math
        upsert_moe(conn, generation_id, 30, "revenue", round(_moe_30_actual, 4))
        upsert_moe(conn, generation_id, 60, "revenue", round(_moe_30_actual * _math.sqrt(30/60), 4))
        upsert_moe(conn, generation_id, 90, "revenue", round(_moe_30_actual * _math.sqrt(30/90), 4))
        print(f"  MOE updated: 30d={_moe_30_actual:.2f}%")

        # ── ab_monitoring_snapshots ────────────────────────────────────────
        # Align control and test daily series on the test period dates.
        _ctrl_rev_s  = test_daily_ctrl_rev.copy()
        _test_rev_s  = test_daily_test_rev.copy()
        _ctrl_purch_s = test_daily_ctrl_purch.copy()
        _test_purch_s = test_daily_test_purch.copy()

        # Per-day product counts for units_reporting
        _ctrl_products_per_day = (
            test_df[test_df["group"] == "Control"]
            .groupby("date")["product"].nunique()
        )
        _test_products_per_day = (
            test_df[test_df["group"] == "Test"]
            .groupby("date")["product"].nunique()
        )

        _ctrl_units_total = len(control_products)
        _test_units_total = len(test_products)

        _all_dates = sorted(set(_ctrl_rev_s.index) | set(_test_rev_s.index))
        snap_count = 0
        for _d in _all_dates:
            _d_key = _d if hasattr(_d, "date") else _d
            upsert_monitoring_snapshot(
                conn,
                ab_test_id=ab_test_id,
                generation_id=generation_id,
                group_id=ctrl_group_id,
                snapshot_date=_d_key,
                sessions=0.0,
                transactions=float(_ctrl_purch_s.get(_d, 0.0)),
                revenue=float(_ctrl_rev_s.get(_d, 0.0)),
                units_reporting=int(_ctrl_products_per_day.get(_d, 0)),
                units_total=_ctrl_units_total,
            )
            upsert_monitoring_snapshot(
                conn,
                ab_test_id=ab_test_id,
                generation_id=generation_id,
                group_id=test_group_id,
                snapshot_date=_d_key,
                sessions=0.0,
                transactions=float(_test_purch_s.get(_d, 0.0)),
                revenue=float(_test_rev_s.get(_d, 0.0)),
                units_reporting=int(_test_products_per_day.get(_d, 0)),
                units_total=_test_units_total,
            )
            snap_count += 1
        print(f"  Inserted/updated {snap_count} snapshot dates ({snap_count * 2} rows)")

        # ── ab_test_results ────────────────────────────────────────────────
        # Write final results for Revenue and Purchases (Transactions).
        if rev_st and test_group_id:
            _ctrl_rev_total = float(test_summary[test_summary["group"] == "Control"]["revenue"].values[0])
            _test_rev_total = float(test_summary[test_summary["group"] == "Test"   ]["revenue"].values[0])
            _lift_rev = float(rev_st["did"] * 100)
            upsert_test_result(
                conn,
                ab_test_id=ab_test_id,
                group_id=test_group_id,
                metric="revenue",
                control_total=_ctrl_rev_total,
                test_total=_test_rev_total,
                lift_pct=round(_lift_rev, 4),
                ci_lower_pct=round(float(ci_rev[0] * 100), 4),
                ci_upper_pct=round(float(ci_rev[1] * 100), 4),
                status_label=status_rev,
                is_significant=1 if status_rev == "Statistically significant" else 0,
                days_in_test=te_days_el,
            )

        if purch_st and test_group_id:
            _ctrl_purch_total = float(test_summary[test_summary["group"] == "Control"]["purchases"].values[0])
            _test_purch_total = float(test_summary[test_summary["group"] == "Test"   ]["purchases"].values[0])
            upsert_test_result(
                conn,
                ab_test_id=ab_test_id,
                group_id=test_group_id,
                metric="transactions",
                control_total=_ctrl_purch_total,
                test_total=_test_purch_total,
                lift_pct=round(float(purch_st["did"] * 100), 4),
                ci_lower_pct=round(float(ci_purch[0] * 100), 4),
                ci_upper_pct=round(float(ci_purch[1] * 100), 4),
                status_label=status_purch,
                is_significant=1 if status_purch == "Statistically significant" else 0,
                days_in_test=te_days_el,
            )
        print(f"  ✅ DB writes complete\n")
        conn.close()

    except Exception as _db_err:
        print(f"  ⚠️  DB write failed (file output is unaffected): {_db_err}\n")

##############################################################################
# COMPLETION
##############################################################################

script_end_time = datetime.now()
elapsed_time = (script_end_time - script_start_time).total_seconds()

print("=" * 80)
print("COMPLETE")
print("=" * 80)
print(f"  Elapsed: {elapsed_time:.1f}s")
print(f"  Plot:    {plot_path}")
print(f"  Report:  {report_path}\n")
