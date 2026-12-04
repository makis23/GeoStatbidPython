#!/usr/bin/env python3
"""
EDA: tROAS Performance Deviation Alert
Explores campaign bidding data across all active Google Ads accounts to
validate alert design thresholds and data availability before implementation.

Usage:
    python troas_deviation_eda.py              # scans all active accounts
    python troas_deviation_eda.py 1234567890   # override: specific account(s)

Credentials: reads from C:/Users/User/argos_v2/apps/server/.env
DB: connects to Argos MySQL via 127.0.0.1:3307 (SSH tunnel must be active)
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

# Load Argos env vars (GOOGLE_ADS_* + ARGOS_DB_*)
env_path = Path(r"C:\Users\User\argos_v2\apps\server\.env")
if env_path.exists():
    from dotenv import load_dotenv
    load_dotenv(env_path)
    print(f"Loaded env from {env_path}")
else:
    print(f"Warning: {env_path} not found — set GOOGLE_ADS_* / ARGOS_DB_* env vars manually")

# ── CONFIG ────────────────────────────────────────────────────────────────────
LOOKBACK_DAYS        = 28   # 4 weeks: campaigns need time to stabilize
MIN_CONVERSIONS      = 15   # minimum conversions to qualify (per spec)
DEVIATION_PCT_LOW    = 15   # flag if actual ROAS is >15% below target
DEVIATION_PCT_HIGH   = 15   # flag if actual ROAS is >15% above target
# ─────────────────────────────────────────────────────────────────────────────


def get_accounts_from_db() -> list[dict]:
    """Pull all active Google Ads accounts from argos.google_accounts."""
    try:
        import pymysql
    except ImportError:
        print("ERROR: pymysql not installed. Run: pip install pymysql")
        sys.exit(1)

    conn = pymysql.connect(
        host=os.getenv("ARGOS_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("ARGOS_DB_PORT", "3307")),
        user=os.getenv("ARGOS_DB_USER"),
        password=os.getenv("ARGOS_DB_PASSWORD"),
        database=os.getenv("ARGOS_DB_NAME"),
        cursorclass=pymysql.cursors.DictCursor,
    )
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT ga.id AS customer_id, w.name AS site_name
                FROM google_accounts ga
                JOIN websites w ON w.id = ga.site_id
                WHERE ga.start_date IS NOT NULL AND ga.end_date IS NULL
                ORDER BY w.name
            """)
            return cur.fetchall()
    finally:
        conn.close()


def get_client():
    try:
        from google.ads.googleads.client import GoogleAdsClient
    except ImportError:
        print("ERROR: google-ads library not installed. Run: pip install google-ads")
        sys.exit(1)

    creds = {
        "developer_token":   os.getenv("GOOGLE_ADS_DEVELOPER_TOKEN"),
        "client_id":         os.getenv("GOOGLE_ADS_CLIENT_ID"),
        "client_secret":     os.getenv("GOOGLE_ADS_CLIENT_SECRET"),
        "refresh_token":     os.getenv("GOOGLE_ADS_REFRESH_TOKEN"),
        "login_customer_id": os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID", "").replace("-", ""),
        "use_proto_plus":    True,
    }
    missing = [k for k, v in creds.items() if not v and k != "use_proto_plus"]
    if missing:
        print(f"ERROR: Missing credentials: {missing}")
        sys.exit(1)
    return GoogleAdsClient.load_from_dict(creds)


def fetch_campaigns(client, customer_id: str, start_date: str, end_date: str) -> pd.DataFrame:
    """
    Fetch all MAXIMIZE_CONVERSION_VALUE campaigns with performance data.
    Handles both campaign-level tROAS and portfolio bid strategy tROAS.
    """
    svc = client.get_service("GoogleAdsService")

    # bidding_strategy.* fields are only populated when the campaign uses a
    # portfolio bid strategy. For campaign-level tROAS on MCV campaigns, use
    # campaign.maximize_conversion_value.target_roas (renamed in API v14+).
    query = f"""
        SELECT
            campaign.id,
            campaign.name,
            campaign.status,
            campaign.bidding_strategy_type,
            campaign.maximize_conversion_value.target_roas,
            campaign.bidding_strategy,
            bidding_strategy.name,
            bidding_strategy.target_roas.target_roas,
            metrics.cost_micros,
            metrics.conversions_value,
            metrics.conversions,
            metrics.impressions,
            metrics.clicks
        FROM campaign
        WHERE campaign.bidding_strategy_type = MAXIMIZE_CONVERSION_VALUE
            AND campaign.status = ENABLED
            AND segments.date BETWEEN '{start_date}' AND '{end_date}'
    """

    rows = []
    try:
        for batch in svc.search_stream(customer_id=customer_id, query=query):
            for row in batch.results:
                c  = row.campaign
                bs = row.bidding_strategy
                m  = row.metrics

                campaign_target  = float(c.maximize_conversion_value.target_roas or 0)
                portfolio_target = float(bs.target_roas.target_roas if bs else 0)
                effective_target = campaign_target if campaign_target > 0 else portfolio_target

                cost    = m.cost_micros / 1e6
                revenue = float(m.conversions_value)
                actual_roas = (revenue / cost) if cost > 0 else None

                rows.append({
                    "campaign_id":             str(c.id),
                    "campaign_name":           c.name,
                    "bidding_strategy_type":   str(c.bidding_strategy_type.name),
                    "portfolio_strategy_name": bs.name if (bs and bs.name) else None,
                    "uses_portfolio":          bool(c.bidding_strategy),
                    "target_roas_campaign":    campaign_target,
                    "target_roas_portfolio":   portfolio_target,
                    "target_roas_effective":   effective_target,
                    "cost":                    cost,
                    "revenue":                 revenue,
                    "conversions":             float(m.conversions),
                    "impressions":             int(m.impressions),
                    "clicks":                  int(m.clicks),
                    "actual_roas":             actual_roas,
                })
    except Exception as ex:
        print(f"  [ERROR] {customer_id}: {ex}")

    return pd.DataFrame(rows) if rows else pd.DataFrame()


def analyze(df: pd.DataFrame, customer_id: str, site_name: str = "") -> dict:
    """Run EDA analysis and print findings."""
    sep = "=" * 65
    label = f"{site_name} ({customer_id})" if site_name else customer_id
    print(f"\n{sep}")
    print(f"  Account: {label}")
    print(sep)

    if df.empty:
        print("  No MAXIMIZE_CONVERSION_VALUE campaigns found.")
        return {}

    print(f"\n  [1] COVERAGE")
    print(f"      Total tROAS campaigns:   {len(df)}")
    print(f"      Total spend:             ${df['cost'].sum():>12,.0f}")
    print(f"      Total revenue:           ${df['revenue'].sum():>12,.0f}")

    # ── Target availability ───────────────────────────────────────────────────
    has_campaign_target  = (df['target_roas_campaign'] > 0).sum()
    has_portfolio_target = (df['target_roas_portfolio'] > 0).sum()
    has_any_target       = (df['target_roas_effective'] > 0).sum()
    uses_portfolio       = df['uses_portfolio'].sum()

    print(f"\n  [2] TARGET ROAS AVAILABILITY")
    print(f"      Campaign-level target set:   {has_campaign_target} / {len(df)}")
    print(f"      Portfolio-level target set:  {has_portfolio_target} / {len(df)}")
    print(f"      Uses portfolio bid strategy: {uses_portfolio} / {len(df)}")
    print(f"      Effective target available:  {has_any_target} / {len(df)}")
    if has_any_target < len(df):
        no_target = df[df['target_roas_effective'] == 0]
        print(f"      ! {len(no_target)} campaign(s) have NO target set — will be excluded from alert:")
        for _, r in no_target.iterrows():
            print(f"        - {r['campaign_name']}")

    df_t = df[df['target_roas_effective'] > 0].copy()
    if df_t.empty:
        print("\n  No campaigns with target ROAS — cannot compute deviations.")
        return {}

    # ── Conversion volume ─────────────────────────────────────────────────────
    df_q = df_t[df_t['conversions'] >= MIN_CONVERSIONS].copy()
    df_low_vol = df_t[df_t['conversions'] < MIN_CONVERSIONS]

    print(f"\n  [3] CONVERSION VOLUME FILTER (>={MIN_CONVERSIONS} conversions)")
    print(f"      Qualified:    {len(df_q)} campaigns")
    print(f"      Excluded:     {len(df_low_vol)} campaigns (insufficient volume)")

    if df_q.empty:
        print("\n  No campaigns with sufficient conversion volume.")
        return {}

    # ── ROAS deviation distribution ───────────────────────────────────────────
    df_q['roas_deviation_pct'] = (
        (df_q['actual_roas'] - df_q['target_roas_effective'])
        / df_q['target_roas_effective'] * 100
    )

    print(f"\n  [4] ROAS DEVIATION DISTRIBUTION (qualified campaigns)")
    print(f"      Mean:    {df_q['roas_deviation_pct'].mean():+.1f}%")
    print(f"      Median:  {df_q['roas_deviation_pct'].median():+.1f}%")
    print(f"      Min:     {df_q['roas_deviation_pct'].min():+.1f}%")
    print(f"      Max:     {df_q['roas_deviation_pct'].max():+.1f}%")
    print(f"      Std dev: {df_q['roas_deviation_pct'].std():.1f}%")

    buckets = {
        "Critically below (< -30%)":   df_q[df_q['roas_deviation_pct'] < -30],
        "Below target (-30% to -15%)":  df_q[(df_q['roas_deviation_pct'] >= -30) & (df_q['roas_deviation_pct'] < -15)],
        "Near target (+/-15%)":         df_q[df_q['roas_deviation_pct'].abs() <= 15],
        "Above target (+15% to +30%)":  df_q[(df_q['roas_deviation_pct'] > 15) & (df_q['roas_deviation_pct'] <= 30)],
        "Significantly above (> +30%)": df_q[df_q['roas_deviation_pct'] > 30],
    }
    print(f"\n      Distribution by bucket:")
    for label_b, subset in buckets.items():
        bar = "#" * len(subset)
        print(f"        {label_b:<36} {len(subset):>3}  {bar}")

    # ── Flag candidates ───────────────────────────────────────────────────────
    below = df_q[df_q['roas_deviation_pct'] < -DEVIATION_PCT_LOW]
    above = df_q[df_q['roas_deviation_pct'] >  DEVIATION_PCT_HIGH]

    print(f"\n  [5] ALERT CANDIDATES (>{DEVIATION_PCT_LOW}% deviation)")
    print(f"      Below target: {len(below)} campaign(s)")
    print(f"      Above target: {len(above)} campaign(s)")

    for lbl, subset in [("BELOW TARGET", below), ("ABOVE TARGET", above)]:
        if not subset.empty:
            print(f"\n      {lbl}:")
            print(f"      {'Campaign':<45} {'Target':>8} {'Actual':>8} {'Dev':>8} {'Spend':>10} {'Conv':>6}")
            print(f"      {'-'*95}")
            for _, r in subset.sort_values('roas_deviation_pct').iterrows():
                print(
                    f"      {r['campaign_name'][:44]:<45} "
                    f"{r['target_roas_effective']:>7.2f}x "
                    f"{r['actual_roas']:>7.2f}x "
                    f"{r['roas_deviation_pct']:>+7.1f}% "
                    f"${r['cost']:>9,.0f} "
                    f"{r['conversions']:>6.0f}"
                )

    return {
        "site":          site_name or customer_id,
        "customer_id":   customer_id,
        "total_mcv":     len(df),
        "with_target":   len(df_t),
        "qualified":     len(df_q),
        "below_target":  len(below),
        "above_target":  len(above),
    }


def main():
    end_date   = (datetime.today() - timedelta(days=1)).strftime("%Y-%m-%d")
    start_date = (datetime.today() - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d")

    # CLI args override DB lookup (useful for spot-checking a single account)
    if len(sys.argv) > 1:
        accounts = [
            {"customer_id": a.replace("-", ""), "site_name": ""}
            for a in sys.argv[1:]
        ]
        print(f"Using {len(accounts)} account(s) from CLI args")
    else:
        print("Fetching active accounts from argos.google_accounts ...")
        accounts = get_accounts_from_db()
        print(f"Found {len(accounts)} active account(s)")

    print("\ntROAS Performance Deviation — EDA")
    print(f"Period:              {start_date} -> {end_date} ({LOOKBACK_DAYS} days)")
    print(f"Min conversions:     {MIN_CONVERSIONS}")
    print(f"Deviation threshold: +/-{DEVIATION_PCT_LOW}%")
    print(f"Accounts to scan:    {len(accounts)}")

    client  = get_client()
    results = []

    for acct in accounts:
        cid       = str(int(float(acct["customer_id"]))).replace("-", "")
        site_name = acct.get("site_name", "")
        df        = fetch_campaigns(client, cid, start_date, end_date)
        stats     = analyze(df, cid, site_name)
        if stats:
            results.append(stats)

    if results:
        sep = "=" * 65
        print(f"\n{sep}")
        print("  CROSS-ACCOUNT SUMMARY")
        print(sep)
        summary = pd.DataFrame(results)
        print(summary.to_string(index=False))
        print(f"\n  Total below-target alert candidates: {summary['below_target'].sum()}")
        print(f"  Total above-target alert candidates: {summary['above_target'].sum()}")
        pct_no_mcv = 100 * (summary['total_mcv'] == 0).mean()
        print(f"  Accounts with no MCV campaigns:      {(summary['total_mcv'] == 0).sum()} ({pct_no_mcv:.0f}%)")


if __name__ == "__main__":
    main()
