"""One-off: Grovemade Branded Mobile Shopping paid snapshot for a fixed window."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from grovemade_incrementality_analysis_complete import (
    GROVEMADE_CUSTOMER_ID,
    CONFIG_PATH,
    fetch_google_ads_mobile_shopping_campaign,
    get_access_token,
    google_ads_request,
)

CAMPAIGN_FILTER = "Branded Mobile Shopping Test"
START = date(2026, 5, 13)
END = date(2026, 7, 12)


def fetch_campaign_impression_share() -> dict:
    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f)
    access_token = get_access_token(config)
    if not access_token:
        return {}

    customer_path = GROVEMADE_CUSTOMER_ID.replace("-", "")
    # Impression-share metrics generally cannot be segmented by device.
    # Pull at campaign level for the same date window.
    query = f"""
        SELECT
          campaign.name,
          metrics.clicks,
          metrics.impressions,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value,
          metrics.search_impression_share,
          metrics.search_rank_lost_impression_share,
          metrics.search_budget_lost_impression_share
        FROM campaign
        WHERE segments.date >= '{START:%Y-%m-%d}'
          AND segments.date <= '{END:%Y-%m-%d}'
          AND campaign.name LIKE '%{CAMPAIGN_FILTER}%'
    """
    payload = {"query": query}
    data = google_ads_request(
        f"customers/{customer_path}/googleAds:search",
        access_token,
        config["developer_token"],
        config.get("login_customer_id"),
        payload,
    )
    rows = data.get("results") or []
    if not rows:
        return {}

    totals = {
        "clicks": 0.0,
        "impressions": 0.0,
        "cost": 0.0,
        "conversions": 0.0,
        "revenue": 0.0,
        "imp_share_weighted": 0.0,
        "rank_lost_weighted": 0.0,
        "budget_lost_weighted": 0.0,
    }
    for r in rows:
        m = r.get("metrics", {})
        imp = float(m.get("impressions") or 0)
        totals["clicks"] += float(m.get("clicks") or 0)
        totals["impressions"] += imp
        totals["cost"] += float(m.get("costMicros") or 0) / 1e6
        totals["conversions"] += float(m.get("conversions") or 0)
        totals["revenue"] += float(m.get("conversionsValue") or 0)
        if imp > 0:
            for key, field in [
                ("imp_share_weighted", "searchImpressionShare"),
                ("rank_lost_weighted", "searchRankLostImpressionShare"),
                ("budget_lost_weighted", "searchBudgetLostImpressionShare"),
            ]:
                v = m.get(field)
                if v is not None:
                    totals[key] += float(v) * imp

    if totals["impressions"] > 0:
        totals["search_impression_share"] = totals["imp_share_weighted"] / totals["impressions"]
        totals["search_rank_lost"] = totals["rank_lost_weighted"] / totals["impressions"]
        totals["search_budget_lost"] = totals["budget_lost_weighted"] / totals["impressions"]
    return totals


def main() -> None:
    days = (END - START).days + 1
    print(f"Grovemade paid snapshot: {START} -> {END} ({days} days)")
    print(f"Campaign: {CAMPAIGN_FILTER}\n")

    df = fetch_google_ads_mobile_shopping_campaign(
        GROVEMADE_CUSTOMER_ID, START, END, campaign_name_filter=CAMPAIGN_FILTER
    )
    if df.empty:
        print("No shopping_performance_view rows.")
        return

    clicks = int(df["Clicks"].sum())
    impressions = int(df["Impressions"].sum())
    spend = float(df["Cost (USD)"].sum())
    conv = float(df["Conversions"].sum())
    rev = float(df["Conversion Value (USD)"].sum())

    roas = rev / spend if spend else 0
    cos = spend / rev * 100 if rev else 0
    cpc = spend / clicks if clicks else 0
    ctr = clicks / impressions * 100 if impressions else 0

    out_lines = [
        f"window: {START} -> {END} ({days} days)",
        f"impressions: {impressions}",
        f"impressions_per_day: {impressions/days:.1f}",
        f"clicks: {clicks}",
        f"clicks_per_day: {clicks/days:.1f}",
        f"spend: {spend:.2f}",
        f"spend_per_day: {spend/days:.2f}",
        f"conversions: {conv:.2f}",
        f"revenue: {rev:.2f}",
        f"roas: {roas:.2f}",
        f"cos_pct: {cos:.2f}",
        f"cpc: {cpc:.2f}",
        f"ctr_pct: {ctr:.2f}",
    ]

    print("=== shopping_performance_view (mobile) ===")
    print(f"  Impressions:  {impressions:,}  ({impressions/days:,.1f}/day)")
    print(f"  Clicks:       {clicks:,}  ({clicks/days:,.1f}/day)")
    print(f"  Spend:        ${spend:,.2f}  (${spend/days:,.2f}/day)")
    print(f"  Conversions:  {conv:,.2f}  ({conv/days:,.2f}/day)")
    print(f"  Revenue:      ${rev:,.2f}")
    print(f"  ROAS:         {roas:.2f}x")
    print(f"  COS:          {cos:.2f}%")
    print(f"  Avg CPC:      ${cpc:.2f}")
    print(f"  CTR:          {ctr:.2f}%")

    try:
        ish = fetch_campaign_impression_share()
        if ish:
            sis = ish.get("search_impression_share", 0) * 100
            rank = ish.get("search_rank_lost", 0) * 100
            budget = ish.get("search_budget_lost", 0) * 100
            out_lines.extend([
                f"search_impression_share_pct: {sis:.1f}",
                f"lost_to_rank_pct: {rank:.1f}",
                f"lost_to_budget_pct: {budget:.1f}",
            ])
            print("\n=== campaign impression share (mobile, impression-weighted daily avg) ===")
            print(f"  Search impression share:       {sis:.1f}%")
            print(f"  Lost to rank:                  {rank:.1f}%")
            print(f"  Lost to budget:                {budget:.1f}%")
    except Exception as e:
        out_lines.append(f"impression_share_error: {e}")
        print(f"\n  Impression share pull failed: {e}")

    out_path = Path(__file__).parent / "Grovemade_GSC_Analysis" / "grovemade_paid_snapshot_20260713.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(out_lines), encoding="utf-8")
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
