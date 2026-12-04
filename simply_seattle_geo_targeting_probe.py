"""
Simply Seattle — geo targeting vs spend probe (read-only).

Investigates Q2: why ~$9.7k spend appears in Test Group 1 states when ads should be OFF.

Checks:
  1. Campaign location criteria (positive targets + negative exclusions)
  2. Spend by state via geographic_view (where ads served) vs user_location_view (user physical)
  3. Top states and unmapped geo IDs
"""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd
import requests
import yaml

BASE = Path(r"C:\Users\User\Documents\GeoStatbidPython")
CFG_PATH = BASE / "google-ads.yaml"
GEO_LOOKUP = BASE / "Simply_Seattle_Incrementality" / "GeoTargetConstant_Lookup.csv"
CUSTOMER_ID = "2230355745"
API_VERSIONS = ("v21", "v22", "v20")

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

# US state name by 2-letter code (for geographic_view region_code)
US_STATE_CODE_TO_NAME = {
    "AL": "alabama", "AK": "alaska", "AZ": "arizona", "AR": "arkansas", "CA": "california",
    "CO": "colorado", "CT": "connecticut", "DE": "delaware", "DC": "district of columbia",
    "FL": "florida", "GA": "georgia", "HI": "hawaii", "ID": "idaho", "IL": "illinois",
    "IN": "indiana", "IA": "iowa", "KS": "kansas", "KY": "kentucky", "LA": "louisiana",
    "ME": "maine", "MD": "maryland", "MA": "massachusetts", "MI": "michigan", "MN": "minnesota",
    "MS": "mississippi", "MO": "missouri", "MT": "montana", "NE": "nebraska", "NV": "nevada",
    "NH": "new hampshire", "NJ": "new jersey", "NM": "new mexico", "NY": "new york",
    "NC": "north carolina", "ND": "north dakota", "OH": "ohio", "OK": "oklahoma", "OR": "oregon",
    "PA": "pennsylvania", "RI": "rhode island", "SC": "south carolina", "SD": "south dakota",
    "TN": "tennessee", "TX": "texas", "UT": "utah", "VT": "vermont", "VA": "virginia",
    "WA": "washington", "WV": "west virginia", "WI": "wisconsin", "WY": "wyoming",
}


def load_config():
    cfg = yaml.safe_load(open(CFG_PATH))
    if "refresh_token" not in cfg and "ads" in cfg:
        cfg.update(cfg["ads"])
    return cfg


def get_token(cfg):
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
        "refresh_token": cfg["refresh_token"], "grant_type": "refresh_token"}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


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
        if r.status_code != 200:
            raise RuntimeError(f"Query failed ({r.status_code}): {r.text[:800]}")
        j = r.json()
        rows.extend(j.get("results", []))
        page = j.get("nextPageToken")
        if not page:
            break
    return rows


def pick_version(cfg, token):
    for v in API_VERSIONS:
        r = _search(v, cfg, token, "SELECT customer.id FROM customer LIMIT 1")
        if r.status_code == 200:
            return v
    raise RuntimeError("No working Google Ads API version.")


def norm_state(name):
    n = (name or "").strip().lower()
    return n.split(",")[0].strip()


def state_group(name):
    n = norm_state(name)
    if n in TEST_STATES:
        return "TEST"
    if n in CONTROL_STATES:
        return "CONTROL"
    return "HOLDOUT_OR_OTHER"


def resolve_geo_constants(ver, cfg, token, resource_names):
    mapping = {}
    if GEO_LOOKUP.exists():
        lk = pd.read_csv(GEO_LOOKUP)
        for _, r in lk.iterrows():
            mapping[str(r["resource_name"])] = str(r["name"])
    missing = [g for g in resource_names if g and g not in mapping]
    for i in range(0, len(missing), 150):
        chunk = missing[i:i + 150]
        inlist = ",".join(f"'{g}'" for g in chunk)
        q = (f"SELECT geo_target_constant.resource_name, geo_target_constant.name, "
             f"geo_target_constant.target_type, geo_target_constant.canonical_name "
             f"FROM geo_target_constant WHERE geo_target_constant.resource_name IN ({inlist})")
        for row in search_all(ver, cfg, token, q):
            g = row["geoTargetConstant"]
            mapping[g["resourceName"]] = g.get("name", "")
    return mapping


def pull_location_criteria(ver, cfg, token):
    q = """
        SELECT
          campaign.id,
          campaign.name,
          campaign.status,
          campaign_criterion.criterion_id,
          campaign_criterion.negative,
          campaign_criterion.location.geo_target_constant,
          campaign_criterion.type
        FROM campaign_criterion
        WHERE campaign_criterion.type = 'LOCATION'
          AND campaign.status != 'REMOVED'
    """
    return search_all(ver, cfg, token, q)


def pull_spend_by_view(ver, cfg, token, view, start, end):
    if view == "geographic_view":
        q = (f"SELECT geographic_view.location_type, geographic_view.country_criterion_id, "
             f"segments.geo_target_region, metrics.cost_micros, metrics.conversions, "
             f"metrics.conversions_value FROM geographic_view "
             f"WHERE segments.date BETWEEN '{start}' AND '{end}'")
    else:
        q = (f"SELECT segments.geo_target_region, metrics.cost_micros, metrics.conversions, "
             f"metrics.conversions_value FROM user_location_view "
             f"WHERE segments.date BETWEEN '{start}' AND '{end}'")
    rows = search_all(ver, cfg, token, q)
    recs = []
    for r in rows:
        seg, m = r.get("segments", {}), r.get("metrics", {})
        geo = r.get("geographicView", {})
        recs.append({
            "geo_id": seg.get("geoTargetRegion"),
            "location_type": geo.get("locationType"),
            "cost": int(m.get("costMicros", 0)) / 1e6,
            "conv": float(m.get("conversions", 0)),
            "rev": float(m.get("conversionsValue", 0)),
        })
    df = pd.DataFrame(recs)
    if df.empty:
        return df
    gmap = resolve_geo_constants(ver, cfg, token, df["geo_id"].dropna().unique().tolist())
    df["region"] = df["geo_id"].map(gmap).fillna("")
    df["state"] = df["region"].map(norm_state)
    df["group"] = df["state"].map(state_group)
    return df


def summarize_groups(df, label):
    if df.empty:
        print(f"\n{label}: no rows")
        return
    agg = df.groupby("group")[["cost", "conv", "rev"]].sum()
    print(f"\n{label} — spend by test-design group:")
    for g in ["TEST", "CONTROL", "HOLDOUT_OR_OTHER"]:
        if g in agg.index:
            row = agg.loc[g]
            print(f"  {g:<18} spend ${row['cost']:,.0f}  conv {row['conv']:,.0f}  rev ${row['rev']:,.0f}")
    unmapped = df[df["state"] == ""]
    if len(unmapped):
        print(f"  (unmapped geo rows: {len(unmapped)}, spend ${unmapped['cost'].sum():,.0f})")


def main():
    start = os.getenv("SS_TEST_START", "2026-05-18")
    end = os.getenv("SS_TEST_END", "2026-07-13")
    cfg = load_config()
    token = get_token(cfg)
    ver = pick_version(cfg, token)
    print(f"Simply Seattle geo targeting probe | API {ver} | {start}..{end}\n")

    # --- 1. Campaign location criteria ---
    print("=" * 60)
    print("1. CAMPAIGN LOCATION CRITERIA (targets + exclusions)")
    crit_rows = pull_location_criteria(ver, cfg, token)
    geo_refs = []
    for r in crit_rows:
        loc = r.get("campaignCriterion", {}).get("location", {})
        ref = loc.get("geoTargetConstant")
        if ref:
            geo_refs.append(ref)
    gmap = resolve_geo_constants(ver, cfg, token, list(set(geo_refs)))

    by_campaign = defaultdict(lambda: {"target": [], "exclude": []})
    for r in crit_rows:
        cc = r["campaignCriterion"]
        camp = r["campaign"]["name"]
        ref = cc.get("location", {}).get("geoTargetConstant", "")
        name = gmap.get(ref, ref)
        entry = (name, ref)
        if cc.get("negative"):
            by_campaign[camp]["exclude"].append(entry)
        else:
            by_campaign[camp]["target"].append(entry)

    test_in_exclusions = []
    control_in_targets_only = []
    for camp, parts in sorted(by_campaign.items()):
        ex_names = [norm_state(n) for n, _ in parts["exclude"]]
        tg_names = [norm_state(n) for n, _ in parts["target"]]
        test_ex = sorted({n for n in ex_names if n in TEST_STATES})
        if test_ex:
            test_in_exclusions.append((camp, test_ex))
        print(f"\n  Campaign: {camp}")
        if parts["target"]:
            print(f"    Targets ({len(parts['target'])}): {', '.join(n for n, _ in parts['target'][:8])}"
                  + (" ..." if len(parts["target"]) > 8 else ""))
        else:
            print("    Targets: (none — likely all-US or inherited)")
        if parts["exclude"]:
            print(f"    Exclusions ({len(parts['exclude'])}): {', '.join(n for n, _ in parts['exclude'][:12])}"
                  + (" ..." if len(parts["exclude"]) > 12 else ""))
        else:
            print("    Exclusions: (none)")

    print("\n  Summary:")
    if test_in_exclusions:
        print(f"    {len(test_in_exclusions)} campaign(s) exclude at least one TEST state")
        for camp, states in test_in_exclusions[:5]:
            print(f"      - {camp}: {len(states)} test states excluded")
    else:
        print("    ⚠️  NO campaign excludes any Test Group 1 state in location criteria")

    # --- 2. Spend: geographic_view vs user_location_view ---
    print("\n" + "=" * 60)
    print("2. SPEND BY VIEW (test window)")
    geo_df = pull_spend_by_view(ver, cfg, token, "geographic_view", start, end)
    user_df = pull_spend_by_view(ver, cfg, token, "user_location_view", start, end)
    summarize_groups(geo_df, "geographic_view (where ads matched/served)")
    summarize_groups(user_df, "user_location_view (user physical location)")

    if not geo_df.empty and "location_type" in geo_df.columns:
        lt = geo_df.groupby("location_type")["cost"].sum().sort_values(ascending=False)
        print("\n  geographic_view by location_type:")
        for k, v in lt.items():
            print(f"    {k or '(blank)'}: ${v:,.0f}")

    # --- 3. Top test-state spend ---
    print("\n" + "=" * 60)
    print("3. TOP TEST-STATE SPEND (user_location_view)")
    if not user_df.empty:
        test_only = user_df[user_df["group"] == "TEST"].groupby("region")[["cost", "rev"]].sum()
        test_only = test_only.sort_values("cost", ascending=False).head(10)
        for region, row in test_only.iterrows():
            print(f"  {region:<35} ${row['cost']:>10,.0f}  rev ${row['rev']:,.0f}")

    # --- 4. Verdict ---
    print("\n" + "=" * 60)
    print("4. INTERPRETATION")
    test_user = user_df[user_df["group"] == "TEST"]["cost"].sum() if not user_df.empty else 0
    test_geo = geo_df[geo_df["group"] == "TEST"]["cost"].sum() if not geo_df.empty else 0
    if not test_in_exclusions and test_user > 1000:
        print("  → Test states are NOT excluded in campaign criteria AND spend shows there.")
        print("    Likely cause: geo exclusions were never applied (or only in UI experiment layer).")
    elif test_in_exclusions and test_geo < 500 and test_user > 1000:
        print("  → Exclusions ARE configured; low geographic_view spend in test states but")
        print("    user_location_view still shows spend (users physically in test states")
        print("    seeing ads targeted to broader US / other geos).")
    elif test_in_exclusions and test_geo > 1000:
        print("  → Exclusions configured but geographic_view still shows material test-state spend.")
        print("    Possible leakage, broad match, or exclusions not on all campaigns.")
    else:
        print("  → Review campaign list and exclusion coverage above.")

    out = BASE / "simply_seattle_geo_targeting_probe.json"
    payload = {
        "window": {"start": start, "end": end},
        "campaigns_with_test_exclusions": [
            {"campaign": c, "test_states_excluded": s} for c, s in test_in_exclusions
        ],
        "spend_user_location": user_df.groupby("group")["cost"].sum().to_dict() if not user_df.empty else {},
        "spend_geographic_view": geo_df.groupby("group")["cost"].sum().to_dict() if not geo_df.empty else {},
    }
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
