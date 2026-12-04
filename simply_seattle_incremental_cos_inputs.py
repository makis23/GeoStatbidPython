"""
Simply Seattle — Incremental COS inputs (WS1, items 5 & 6 of the Confluence scope doc).

Pulls Google Ads SPEND and PLATFORM-ATTRIBUTED REVENUE for the channel-incrementality
geo holdout, aggregated into the test-design groups (Test Group 1 = ads-OFF,
Control Group = ads-ON, Holdout = excluded).

These are the denominators for the iROAS / iCOS / multiplier(M) math in WS1:
    iROAS = incremental_revenue / control_group_spend
    iCOS  = control_group_spend / incremental_revenue        (= 1 / iROAS)
    M     = incremental_revenue / control_group_attributed_revenue
where incremental_revenue is the sitewide test-vs-control DiD from GA4/Shopify
(NOT produced here — this script only supplies the Google Ads spend + attributed rev).

Granularity note: the Google Ads API exposes CITY / region geo, NOT ZIP.
The LIVE Argos test is a US **state** split (21 control + 21 test states) — use --state-split.
The WA city CSV and Dec ZIP design are NOT the live test. See --campaign-level fallback.

Read-only. No writes to Google Ads.
"""
import os
import sys
import argparse
import yaml
import requests
import pandas as pd
from pathlib import Path
from datetime import date

BASE = Path(r"C:\Users\User\Documents\GeoStatbidPython")
CFG_PATH = BASE / "google-ads.yaml"
CITY_SPLIT = BASE / "SIMPLYSEATTLE" / "wa_city_splits" / "simplyseattle-wa-cities-20260509_split.csv"
GEO_LOOKUP = BASE / "Simply_Seattle_Incrementality" / "GeoTargetConstant_Lookup.csv"
CUSTOMER_ID = "2230355745"        # Simply Seattle
API_VERSIONS = ("v21", "v22", "v20")

# Live Argos test: Simply Seattle Channel Incrementality Test (May 18 2026) — state split
CONTROL_STATES = {
    "nevada", "texas", "idaho", "colorado", "new york", "virginia", "utah", "montana",
    "pennsylvania", "georgia", "tennessee", "indiana", "new mexico", "missouri", "minnesota",
    "kansas", "nebraska", "maryland", "oklahoma", "alabama", "arkansas",
}
TEST_STATES = {
    "oregon", "arizona", "florida", "illinois", "hawaii", "north carolina", "ohio", "michigan",
    "alaska", "iowa", "massachusetts", "new jersey", "south carolina", "kentucky", "wisconsin",
    "louisiana", "connecticut", "district of columbia", "wyoming", "north dakota", "mississippi",
}

# ----------------------------------------------------------------------------
def load_config():
    cfg = yaml.safe_load(open(CFG_PATH))
    if "refresh_token" not in cfg and "ads" in cfg:   # tolerate nested layout
        cfg.update(cfg["ads"])
    return cfg

def get_token(cfg):
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
        "refresh_token": cfg["refresh_token"], "grant_type": "refresh_token"}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]

def pick_version(cfg, token):
    for v in API_VERSIONS:
        r = _search(v, cfg, token, "SELECT customer.id FROM customer LIMIT 1")
        if r.status_code == 200:
            return v
    raise RuntimeError("No working Google Ads API version (v19 is sunset).")

def _search(ver, cfg, token, query, page_token=None):
    url = f"https://googleads.googleapis.com/{ver}/customers/{CUSTOMER_ID}/googleAds:search"
    h = {"Authorization": f"Bearer {token}", "developer-token": cfg["developer_token"],
         "Content-Type": "application/json"}
    if cfg.get("login_customer_id"):
        h["login-customer-id"] = str(cfg["login_customer_id"]).replace("-", "")
    body = {"query": query}
    if page_token:
        body["pageToken"] = page_token
    return requests.post(url, json=body, headers=h, timeout=180)

def search_all(ver, cfg, token, query):
    rows, page = [], None
    while True:
        r = _search(ver, cfg, token, query, page)
        r.raise_for_status()
        j = r.json()
        rows.extend(j.get("results", []))
        page = j.get("nextPageToken")
        if not page:
            break
    return rows

# ----------------------------------------------------------------------------
def city_to_group():
    """Map lowercase WA city name -> normalized group (TEST / CONTROL / HOLDOUT)."""
    df = pd.read_csv(CITY_SPLIT)
    def norm(g):
        g = str(g).strip().lower()
        if g.startswith("test"):    return "TEST"      # Test Group 1 = ads OFF
        if g.startswith("control"): return "CONTROL"   # Control Group = ads ON
        return "HOLDOUT"
    return {str(c).strip().lower(): norm(g) for c, g in zip(df["City"], df["Group"])}

def geo_id_to_city(ver, cfg, token, geo_ids):
    """Resolve geoTargetConstants/<id> -> city name. Prefer cached lookup, else fetch."""
    mapping = {}
    if GEO_LOOKUP.exists():
        lk = pd.read_csv(GEO_LOOKUP)
        for _, r in lk.iterrows():
            mapping[str(r["resource_name"])] = (str(r["name"]), str(r.get("target_type", "")))
    missing = [g for g in geo_ids if g and g not in mapping]
    for i in range(0, len(missing), 150):
        chunk = missing[i:i + 150]
        inlist = ",".join(f"'{g}'" for g in chunk)
        q = (f"SELECT geo_target_constant.resource_name, geo_target_constant.name, "
             f"geo_target_constant.target_type FROM geo_target_constant "
             f"WHERE geo_target_constant.resource_name IN ({inlist})")
        for row in search_all(ver, cfg, token, q):
            g = row["geoTargetConstant"]
            mapping[g["resourceName"]] = (g.get("name", ""), g.get("targetType", ""))
    return mapping

# ----------------------------------------------------------------------------
def pull_geo_region(ver, cfg, token, start, end):
    """Per-region (state) spend + attributed revenue via user_location_view."""
    q = (f"SELECT segments.geo_target_region, metrics.cost_micros, metrics.conversions, "
         f"metrics.conversions_value FROM user_location_view "
         f"WHERE segments.date BETWEEN '{start}' AND '{end}'")
    rows = search_all(ver, cfg, token, q)
    recs = []
    for r in rows:
        seg, m = r.get("segments", {}), r.get("metrics", {})
        recs.append({
            "geo_id": seg.get("geoTargetRegion"),
            "cost": int(m.get("costMicros", 0)) / 1e6,
            "conv": float(m.get("conversions", 0)),
            "rev": float(m.get("conversionsValue", 0)),
        })
    df = pd.DataFrame(recs)
    gmap = geo_id_to_city(ver, cfg, token, df["geo_id"].dropna().unique().tolist())
    df["region"] = df["geo_id"].map(lambda g: gmap.get(g, ("", ""))[0])
    df["region_l"] = df["region"].str.strip().str.lower()

    def state_group(name):
        n = (name or "").strip().lower()
        n = n.split(",")[0].strip()  # "Florida, United States" -> "florida"
        if n in TEST_STATES:
            return "TEST"
        if n in CONTROL_STATES:
            return "CONTROL"
        return "HOLDOUT_OR_OTHER"

    df["group"] = df["region_l"].map(state_group)
    return df

def pull_geo(ver, cfg, token, start, end):
    """Per-city spend + attributed revenue via user_location_view (physical location)."""
    q = (f"SELECT segments.geo_target_city, metrics.cost_micros, metrics.conversions, "
         f"metrics.conversions_value FROM user_location_view "
         f"WHERE segments.date BETWEEN '{start}' AND '{end}'")
    rows = search_all(ver, cfg, token, q)
    recs = []
    for r in rows:
        seg, m = r.get("segments", {}), r.get("metrics", {})
        recs.append({
            "geo_id": seg.get("geoTargetCity"),
            "cost": int(m.get("costMicros", 0)) / 1e6,
            "conv": float(m.get("conversions", 0)),
            "rev": float(m.get("conversionsValue", 0)),
        })
    df = pd.DataFrame(recs)
    gmap = geo_id_to_city(ver, cfg, token, df["geo_id"].dropna().unique().tolist())
    df["city"] = df["geo_id"].map(lambda g: gmap.get(g, ("", ""))[0])
    df["city_l"] = df["city"].str.strip().str.lower()
    grp = city_to_group()
    df["group"] = df["city_l"].map(grp).fillna("OUT_OF_SPLIT")
    return df

def pull_campaign(ver, cfg, token, start, end):
    q = (f"SELECT campaign.name, metrics.cost_micros, metrics.conversions, "
         f"metrics.conversions_value FROM campaign "
         f"WHERE segments.date BETWEEN '{start}' AND '{end}'")
    rows = search_all(ver, cfg, token, q)
    cost = sum(int(r["metrics"].get("costMicros", 0)) for r in rows) / 1e6
    rev = sum(float(r["metrics"].get("conversionsValue", 0)) for r in rows)
    conv = sum(float(r["metrics"].get("conversions", 0)) for r in rows)
    return len(rows), cost, conv, rev

# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default=os.getenv("SS_TEST_START", "2026-05-12"))
    ap.add_argument("--end", default=os.getenv("SS_TEST_END", "2026-07-05"))
    ap.add_argument("--campaign-level", action="store_true",
                    help="Print account/campaign-level totals (all geos).")
    ap.add_argument("--state-split", action="store_true",
                    help="Use live US state split (Channel Incrementality Test, May 2026).")
    ap.add_argument("--city-split", action="store_true",
                    help="Legacy WA city split (NOT the live Argos test).")
    args = ap.parse_args()

    cfg = load_config()
    token = get_token(cfg)
    ver = pick_version(cfg, token)
    print(f"Simply Seattle {CUSTOMER_ID} | API {ver} | window {args.start}..{args.end}\n")

    if args.campaign_level:
        n, cost, conv, rev = pull_campaign(ver, cfg, token, args.start, args.end)
        print(f"[campaign-level] {n} campaigns | spend ${cost:,.0f} | conv {conv:,.0f} | attributed rev ${rev:,.0f}\n")

    use_state = args.state_split or not args.city_split
    if use_state:
        print("Split: US state geo (live Channel Incrementality Test — 21 control + 21 test states)\n")
        df = pull_geo_region(ver, cfg, token, args.start, args.end)
        order = ["TEST", "CONTROL", "HOLDOUT_OR_OTHER"]
    else:
        print("Split: WA city CSV (legacy — not live test)\n")
        df = pull_geo(ver, cfg, token, args.start, args.end)
        order = ["TEST", "CONTROL", "HOLDOUT", "OUT_OF_SPLIT"]

    agg = df.groupby("group")[["cost", "conv", "rev"]].sum().reindex(order).fillna(0)

    print("Spend & platform-attributed revenue by test-design group (physical user location):")
    print(f"{'GROUP':<14}{'SPEND':>14}{'CONV':>10}{'ATTRIB REV':>16}{'ROAS':>8}")
    for g, row in agg.iterrows():
        roas = row["rev"] / row["cost"] if row["cost"] else 0
        print(f"{g:<14}{row['cost']:>14,.0f}{row['conv']:>10,.0f}{row['rev']:>16,.0f}{roas:>8.1f}")

    ctrl = agg.loc["CONTROL"]
    test = agg.loc["TEST"]
    print("\nWS1 inputs (feed the iROAS/iCOS/M math once incremental_revenue is known):")
    print(f"  Input 5  control-cell spend (ads-on)      = ${ctrl['cost']:,.0f}")
    print(f"  Input 5  test-cell spend (ads-off, ~0)    = ${test['cost']:,.0f}")
    print(f"  Input 6  control-cell attributed revenue  = ${ctrl['rev']:,.0f}")
    print(f"  Input 6  test-cell attributed revenue   = ${test['rev']:,.0f}")
    if test["cost"] > 0.05 * ctrl["cost"]:
        print("  ⚠️  Test-group spend is not ~0 — ads may not be fully OFF in test states.")
        print("      Verify Google Ads location exclusions. If ads ARE on in both groups,")
        print("      use --campaign-level totals for WS1 denominators (draft only).")
    else:
        print("  ✓  Test-group spend near zero — consistent with ads-OFF in Test Group 1 states.")

if __name__ == "__main__":
    main()
