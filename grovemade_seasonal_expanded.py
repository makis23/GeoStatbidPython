"""Grovemade — expanded / seasonally-isolated incrementality (same test dates: May 13 - Jul 5).
Read-only. Organic branded-mobile via GSC (server-side query filter, no truncation);
branded-test paid via the existing Google Ads helper.
"""
import sys, pandas as pd
from datetime import date
sys.path.insert(0, r"C:\Users\User\Documents\GeoStatbidPython")
import grovemade_incrementality_analysis_complete as inc
# get_gsc_service is re-exported by the incrementality module (from gsc_export_grovemade when
# present locally, else its env-var fallback) — keeps this script self-contained on the branch.
from grovemade_incrementality_analysis_complete import get_gsc_service, GROVEMADE_GSC_URL

TEST_START, TEST_END = date(2026, 5, 13), date.today()          # test window extended to today
LONG_START, LONG_END = date(2025, 3, 1), date.today()           # ~16 mo for trend + YoY
END25 = date(TEST_END.year - 1, TEST_END.month, TEST_END.day)   # same window end, prior year

svc = get_gsc_service()

def gsc_daily(op, expr):
    """Daily clicks for mobile queries where query <op> <expr>, over the long window."""
    rows, start_row = [], 0
    while True:
        body = {
            "startDate": LONG_START.strftime("%Y-%m-%d"),
            "endDate": LONG_END.strftime("%Y-%m-%d"),
            "dimensions": ["date", "device"],
            "dimensionFilterGroups": [{"groupType": "and", "filters": [
                {"dimension": "query", "operator": op, "expression": expr}]}],
            "rowLimit": 25000, "startRow": start_row,
        }
        resp = svc.searchanalytics().query(siteUrl=GROVEMADE_GSC_URL, body=body).execute()
        r = resp.get("rows", [])
        if not r:
            break
        for row in r:
            d, dev = row["keys"]
            rows.append({"date": d, "device": dev, "clicks": row.get("clicks", 0)})
        if len(r) < 25000:
            break
        start_row += len(r)
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.Series(dtype=float)
    df = df[df["device"] == "MOBILE"]
    df["date"] = pd.to_datetime(df["date"])
    return df.groupby("date")["clicks"].sum()

print("Fetching GSC (contains grovemade, mobile)...")
incl = gsc_daily("contains", "grovemade")
print("Fetching bare-brand terms to exclude...")
bare = gsc_daily("equals", "grovemade").add(gsc_daily("equals", "grovemade.com"), fill_value=0)
branded = incl.subtract(bare, fill_value=0).clip(lower=0)   # branded PRODUCT mobile, daily
branded.index = pd.to_datetime(branded.index)

def avg(s, a, b):
    m = s[(s.index >= pd.Timestamp(a)) & (s.index <= pd.Timestamp(b))]
    return (m.mean() if len(m) else float("nan")), len(m)

# Windows
t26, n26 = avg(branded, "2026-05-13", TEST_END.strftime("%Y-%m-%d"))         # 2026 test window
t25, n25 = avg(branded, "2025-05-13", END25.strftime("%Y-%m-%d"))            # 2025 same window (YoY)
pre26, _ = avg(branded, "2026-04-13", "2026-05-12")     # 30d pre-launch 2026
pre25, _ = avg(branded, "2025-04-13", "2025-05-12")     # 30d pre-launch 2025
base12, nb = avg(branded, "2025-05-13", "2026-05-12")   # 12-mo baseline ending day before test

print(f"\n== ORGANIC branded-mobile clicks/day  (test window May 13 -> {TEST_END:%b %d %Y}) ==")
print(f"  2026 test window: {t26:.1f}/day  ({n26}d)")
print(f"  2025 same window: {t25:.1f}/day  ({n25}d)  <- YoY (to {END25:%b %d})")
print(f"  YoY change in this window:     {(t26/t25-1)*100:+.1f}%")
print(f"  2026 pre-launch 30d run-rate:  {pre26:.1f}/day")
print(f"  2025 pre-launch 30d run-rate:  {pre25:.1f}/day")
print(f"  12-month baseline avg:         {base12:.1f}/day  ({nb}d)")

print("\n== monthly organic branded-mobile avg/day ==")
mon = branded.groupby(branded.index.to_period("M")).mean()
for p, v in mon.items():
    print(f"    {p}: {v:.1f}")

# Seasonal multiplier from last year: how organic moved pre->test in 2025, applied to 2026 pre.
seasonal_mult = (t25 / pre25) if pre25 else float("nan")
expected_seasonal = pre26 * seasonal_mult
print("\n== seasonally-adjusted counterfactual (YoY) ==")
print(f"  2025 seasonal factor (test/pre): {seasonal_mult:.3f}")
print(f"  Expected 2026 organic if only seasonal: {expected_seasonal:.1f}/day  (= pre26 {pre26:.1f} x {seasonal_mult:.3f})")

# Branded-test paid
ads = inc.fetch_google_ads_mobile_shopping_campaign(
    inc.GROVEMADE_CUSTOMER_ID, TEST_START, TEST_END, campaign_name_filter="Branded Mobile Shopping Test")
days = (TEST_END - TEST_START).days + 1
paid_clicks = ads["Clicks"].sum(); paid_ppd = paid_clicks / days
paid_cost = ads["Cost (USD)"].sum(); paid_rev = ads["Conversion Value (USD)"].sum(); paid_conv = ads["Conversions"].sum()
print(f"\n== BRANDED-TEST PAID ({days}d) ==")
print(f"  {paid_clicks:.0f} clicks ({paid_ppd:.1f}/day)  ${paid_cost:,.0f}  {paid_conv:.0f} conv  ${paid_rev:,.0f} rev  ROAS {paid_rev/paid_cost:.1f}x")

def line(label, exp):
    cann = max(0.0, exp - t26); pct = cann / paid_ppd * 100 if paid_ppd else 0
    print(f"  vs {label:34} exp={exp:5.1f}  cannibalized={cann:4.1f}/day = {pct:4.0f}% of paid -> {100-pct:.0f}% incremental")

print("\n== NON-SEASONAL (raw, vs pre-test baselines) ==")
line("12-mo baseline (incl. holiday peak)", base12)
line("pre-launch 30d run-rate", pre26)
print("\n== SEASONAL (isolates seasonality) ==")
line("YoY same window (prior year)", t25)
line("YoY seasonally-adjusted expectation", expected_seasonal)
