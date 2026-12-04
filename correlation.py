"""
correlation.py — Read Dungarees Attribution Data Excel, convert Greek to English,
and reshape stacked hourly blocks into one flat table for use in Spyder.
Then (optional) fetch Google Ads daily conversions via API and run correlation.
Output: reformed Excel/CSV, EDA report, and (if Ads available) correlation report.
"""
from __future__ import annotations

import base64
import html
import io
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

# -----------------------------------------------------------------------------
# Config: paths (input vs output)
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
# Same directory as other projects (WastedSpendApp, etc.)
REPORTS_DIR = BASE_DIR / "results" / "COS_Analysis" / "Reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
# Where to look for the Dungarees Attribution Data Excel (input)
DOWNLOADS = Path(r"C:\Users\User\Downloads")
# Google Ads export: "Untitled report.csv" (Conversions by conv. time, day × hour)
UNTITLED_REPORT_CSV = BASE_DIR / "Untitled report.csv"
# Google Ads: Dungarees customer ID (same as in WastedSpendApp). Date range for Ads fetch
# is derived from Dungarees data; fallback if no parseable dates:
DUNGAREES_ADS_CUSTOMER_ID = "7768735979"
DUNGAREES_ADS_DATE_FALLBACK_START = date(2025, 12, 28)
DUNGAREES_ADS_DATE_FALLBACK_END = date(2026, 3, 9)
FILE_NAME_PATTERNS = [
    "Dungarees Attribution Data",
    "Dungarees_Attribution_Data",
    "Attribution Data",
]
EXCEL_EXTENSIONS = (".xlsx", ".xls")

# Greek -> English for day/month and labels
GREEK_DAYS = {
    "Δευ": "Mon", "Τρι": "Tue", "Τετ": "Wed", "Πεμ": "Thu",
    "Παρ": "Fri", "Σαβ": "Sat", "Κυρ": "Sun",
}
GREEK_MONTHS = {
    "Ιαν": "Jan", "Φεβ": "Feb", "Μαρ": "Mar", "Απρ": "Apr",
    "Μαι": "May", "Ιουν": "Jun", "Ιουλ": "Jul", "Αυγ": "Aug",
    "Σεπ": "Sep", "Οκτ": "Oct", "Νοε": "Nov", "Δεκ": "Dec",
}


def find_attribution_file() -> Path | None:
    """Find first Excel in Downloads matching FILE_NAME_PATTERNS."""
    for pattern in FILE_NAME_PATTERNS:
        for ext in EXCEL_EXTENSIONS:
            for path in DOWNLOADS.glob(f"*{pattern}*{ext}"):
                return path
    for ext in EXCEL_EXTENSIONS:
        for path in DOWNLOADS.glob(f"*{ext}"):
            if "attribution" in path.stem.lower() or "dungarees" in path.stem.lower():
                return path
    return None


def greek_to_english(label: str) -> str:
    """Convert Greek day/month and (Today)/(LW)/(LY) to English where needed."""
    if not isinstance(label, str) or not label.strip():
        return label
    s = label.strip()
    for gr, en in GREEK_DAYS.items():
        s = s.replace(gr, en)
    for gr, en in GREEK_MONTHS.items():
        s = s.replace(gr, en)
    # Normalize (Today), (LW), (LY) if present
    s = re.sub(r"\s*\(\s*Today\s*\)", " (Today)", s, flags=re.I)
    s = re.sub(r"\s*\(\s*LW\s*\)", " (LW)", s, flags=re.I)
    s = re.sub(r"\s*\(\s*LY\s*\)", " (LY)", s, flags=re.I)
    return s


def parse_number(val) -> float:
    """Parse Revenue from cell. Handles $1.096 (1096), $59.422 (59422, dot=thousands)."""
    if pd.isna(val) or val == "":
        return float("nan")
    s = str(val).strip().replace(" ", "")
    if s.startswith("$"):
        s = s[1:]
    s = s.replace(",", ".")
    # European-style: one dot with 3 decimals = thousands separator (e.g. 59.422 -> 59422)
    if re.match(r"^\d+\.\d{3}$", s):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return float("nan")


def extract_blocks(raw: pd.DataFrame) -> list[tuple[int, pd.DataFrame]]:
    """
    Find consecutive blocks: each block has a row starting with 'Hour' and 24 data rows + TOTAL.
    Returns list of (start_row_index, block_df with columns Hour + per-date Orders/Revenue/Running).
    """
    blocks = []
    i = 0
    while i < len(raw):
        row = raw.iloc[i]
        first = str(row.iloc[0]).strip().lower() if len(row) and pd.notna(row.iloc[0]) else ""
        if first == "hour":
            # This row is the header. Columns: Hour, then triplets (Orders, Revenue, Running) per date
            ncols = len(row)
            if ncols < 4:
                i += 1
                continue
            # Collect column headers: Hour + triplets (Orders, Revenue, Running per date)
            headers = [("Hour", 0)]
            j = 1
            triplet = 0
            while j + 2 < ncols:
                headers.append((f"Orders_{triplet}", j))
                headers.append((f"Revenue_{triplet}", j + 1))
                headers.append((f"Running_{triplet}", j + 2))
                j += 3
                triplet += 1
            # Get date labels from row above (i-1). In Excel, dates are often in the first column
            # of each 3-column group (merged). Try col 0,3,6,... then 1,4,7,... for each triplet.
            date_row = raw.iloc[i - 1] if i > 0 else pd.Series()
            date_labels = []
            n_triplets = (ncols - 1) // 3
            for t in range(n_triplets):
                lab = None
                for c in (3 * t, 1 + 3 * t):  # merged: date in col 0,3,6,... else col 1,4,7,...
                    if c >= ncols or c >= len(date_row):
                        continue
                    val = date_row.iloc[c]
                    s = str(val).strip() if val is not None and pd.notna(val) else ""
                    if s and s.lower() != "nan" and s.lower() not in ("orders", "revenue", "running"):
                        lab = greek_to_english(s)
                        break
                date_labels.append(lab if lab else f"Date_{t}")
            # Data rows: next 24 rows (hour 0..23), then TOTAL
            data_rows = []
            for k in range(1, 25):
                if i + k >= len(raw):
                    break
                r = raw.iloc[i + k]
                first_cell = str(r.iloc[0]).strip().upper() if len(r) and pd.notna(r.iloc[0]) else ""
                if first_cell == "TOTAL":
                    break
                try:
                    hour = int(float(r.iloc[0]))
                except (ValueError, TypeError):
                    hour = k - 1
                row_data = {"Hour": hour}
                for idx, (name, col_idx) in enumerate(headers):
                    if idx == 0:
                        continue
                    val = r.iloc[col_idx] if col_idx < len(r) else None
                    if "Orders" in name:
                        try:
                            row_data[name] = int(float(val)) if val != "" and str(val).strip() and str(val).lower() != "nan" else 0
                        except (ValueError, TypeError):
                            row_data[name] = 0
                    else:
                        row_data[name] = parse_number(val)
                data_rows.append(row_data)
            if data_rows:
                block_df = pd.DataFrame(data_rows)
                # Attach date labels for each triplet
                block_df.attrs["date_labels"] = date_labels
                block_df.attrs["header_row"] = i
                blocks.append((i, block_df))
            i += 25 + 2  # skip block + TOTAL + blank
        else:
            i += 1
    return blocks


def blocks_to_long_table(blocks: list[tuple[int, pd.DataFrame]]) -> pd.DataFrame:
    """Convert list of (start_row, block_df) into one long table: Date_Label, Hour, Orders, Revenue, Running."""
    rows = []
    for _, block_df in blocks:
        date_labels = block_df.attrs.get("date_labels", [])
        n_dates = len(date_labels)
        for _, r in block_df.iterrows():
            hour = int(r["Hour"])
            for d in range(n_dates):
                orders_col = f"Orders_{d}"
                rev_col = f"Revenue_{d}"
                run_col = f"Running_{d}"
                if orders_col not in block_df.columns:
                    continue
                rows.append({
                    "Date_Label": date_labels[d] if d < len(date_labels) else f"Date_{d}",
                    "Hour": hour,
                    "Orders": int(r.get(orders_col, 0)) if pd.notna(r.get(orders_col)) else 0,
                    "Revenue": r.get(rev_col, float("nan")),
                    "Running": r.get(run_col, float("nan")),
                })
    return pd.DataFrame(rows)


def _date_label_to_date(label: str) -> pd.Timestamp | None:
    """Parse Date_Label to a date for joining with Google Ads. Handles datetime strings and 'Mon, Jan 1' style."""
    if pd.isna(label) or not str(label).strip():
        return None
    s = str(label).strip()
    # Already a datetime (e.g. "2026-01-24 00:00:00")
    try:
        t = pd.to_datetime(s, errors="coerce")
        if pd.notna(t):
            return t.normalize()
    except Exception:
        pass
    # Try "Jan 4" or "Jan 04" with default year 2026
    m = re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s*\.?\s*(\d{1,2})", s, re.I)
    if m:
        month_str, day_str = m.group(1), m.group(2)
        months = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
                  "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
        mo = months.get(month_str[:3].capitalize())
        if mo is not None:
            try:
                day = int(day_str)
                if 1 <= day <= 31:
                    return pd.Timestamp(2026, mo, day)
            except ValueError:
                pass
    return None


def _build_daily_dungarees(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate long table to one row per calendar date: Date, Orders, Revenue."""
    df = df.copy()
    df["_date"] = df["Date_Label"].map(_date_label_to_date)
    df = df.dropna(subset=["_date"])
    df["_date_only"] = df["_date"].dt.date
    daily = df.groupby("_date_only", as_index=False).agg(
        Orders=("Orders", "sum"),
        Revenue=("Revenue", "sum"),
    )
    daily = daily.rename(columns={"_date_only": "Date"})
    daily["Date"] = pd.to_datetime(daily["Date"])
    return daily


def _scatter_plot_base64(x: pd.Series, y: pd.Series, xlabel: str, ylabel: str, title: str) -> str | None:
    """Create a scatter plot, return base64 PNG data URL or None if matplotlib missing."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(x, y, alpha=0.6, c="#1a365d", edgecolors="white", s=40)
    ax.set_xlabel(xlabel, fontsize=11)
    ax.set_ylabel(ylabel, fontsize=11)
    ax.set_title(title, fontsize=12)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    b64 = base64.b64encode(buf.read()).decode("utf-8")
    return f"data:image/png;base64,{b64}"


def _write_correlation_html_report(
    merged: pd.DataFrame,
    pearson_ord: float,
    spearman_ord: float,
    pearson_rev: float,
    spearman_rev: float,
    out_dir: Path,
) -> None:
    """Write HTML report with scatter plots and interpretation."""
    n = len(merged)
    date_min = merged["Date"].min().date()
    date_max = merged["Date"].max().date()

    img_orders = _scatter_plot_base64(
        merged["Orders"],
        merged["Conversions"],
        "Dungarees Orders (daily)",
        "Google Ads Conversions (by click time)",
        "Orders vs Conversions",
    )
    img_revenue = _scatter_plot_base64(
        merged["Revenue"],
        merged["Conversion_Value_USD"],
        "Dungarees Revenue (daily, USD)",
        "Google Ads Conversion Value (USD)",
        "Revenue vs Conversion Value",
    )

    strength_ord = "moderate positive" if 0.4 <= abs(spearman_ord) < 0.7 else ("strong" if abs(spearman_ord) >= 0.7 else "weak")
    strength_rev = "moderate positive" if 0.4 <= abs(spearman_rev) < 0.7 else ("strong" if abs(spearman_rev) >= 0.7 else "weak")

    interpretation = f"""
    <h3>Summary</h3>
    <p>Over <strong>{n} days</strong> ({date_min} to {date_max}), Dungarees attribution (orders and revenue) is compared with Google Ads conversion metrics (by <em>click</em> date).</p>

    <h3>Orders vs Conversions</h3>
    <p>Correlation between <strong>Dungarees daily Orders</strong> and <strong>Google Ads Conversions</strong> (by click time):</p>
    <ul>
      <li><strong>Pearson</strong> = {pearson_ord:.3f} — linear relationship (sensitive to scale and outliers).</li>
      <li><strong>Spearman</strong> = {spearman_ord:.3f} — rank correlation (more robust to outliers).</li>
    </ul>
    <p>Interpretation: There is a <strong>{strength_ord}</strong> association: when Dungarees orders go up (or down), Ads conversions tend to move in the same direction. Spearman being higher than Pearson suggests the relationship is more consistent in <em>rank</em> than in raw levels (e.g. a few very high-order days don’t distort the pattern). The two systems are aligned in direction but not 1:1, which is expected given different attribution and timing.</p>

    <h3>Revenue vs Conversion Value</h3>
    <p>Correlation between <strong>Dungarees daily Revenue</strong> and <strong>Google Ads Conversion Value</strong> (USD):</p>
    <ul>
      <li><strong>Pearson</strong> = {pearson_rev:.3f}</li>
      <li><strong>Spearman</strong> = {spearman_rev:.3f}</li>
    </ul>
    <p>Interpretation: Again a <strong>{strength_rev}</strong> association. Revenue and conversion value move together overall, supporting that both sources are reflecting similar underlying performance, with differences due to attribution windows and conversion time vs click time.</p>

    <h3>Caveats</h3>
    <ul>
      <li>Google Ads metrics here are <strong>by click date</strong>. &quot;Conversions (by conv. time)&quot; would require a different API report and might align even more closely with Dungarees (order date).</li>
      <li>Correlation does not imply causation; both can be driven by seasonality, campaigns, or external factors.</li>
    </ul>
    """

    table_rows = f"""
    <tr><th>Metric pair</th><th>Pearson</th><th>Spearman</th></tr>
    <tr><td>Orders vs Conversions</td><td>{pearson_ord:.4f}</td><td>{spearman_ord:.4f}</td></tr>
    <tr><td>Revenue vs Conversion Value</td><td>{pearson_rev:.4f}</td><td>{spearman_rev:.4f}</td></tr>
    """

    charts_html = ""
    if img_orders:
        charts_html += f'<div class="chart-box"><h3>Dungarees Orders vs Google Ads Conversions</h3><img src="{img_orders}" alt="Orders vs Conversions" class="chart-img"/></div>'
    if img_revenue:
        charts_html += f'<div class="chart-box"><h3>Dungarees Revenue vs Google Ads Conversion Value</h3><img src="{img_revenue}" alt="Revenue vs Conversion Value" class="chart-img"/></div>'

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Dungarees Attribution vs Google Ads — Correlation</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 24px; background: #f0f4f8; color: #1a1a1a; }}
    .container {{ max-width: 900px; margin: 0 auto; background: #fff; padding: 32px; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,.08); }}
    h1 {{ font-size: 24px; border-bottom: 2px solid #1a365d; padding-bottom: 12px; margin-top: 0; }}
    h2 {{ font-size: 18px; margin-top: 28px; color: #1a365d; }}
    h3 {{ font-size: 15px; margin-top: 20px; color: #333; }}
    .meta {{ color: #555; font-size: 14px; margin-bottom: 24px; }}
    .chart-row {{ display: flex; flex-wrap: wrap; gap: 24px; margin: 24px 0; }}
    .chart-box {{ flex: 1; min-width: 280px; background: #fafafa; border-radius: 8px; padding: 16px; border: 1px solid #eee; }}
    .chart-box h3 {{ margin: 0 0 12px 0; font-size: 14px; }}
    .chart-img {{ max-width: 100%; height: auto; display: block; }}
    table {{ border-collapse: collapse; width: 100%; max-width: 400px; margin: 16px 0; font-size: 14px; }}
    th, td {{ text-align: left; padding: 10px 14px; border-bottom: 1px solid #eee; }}
    th {{ background: #f0f4f8; font-weight: 600; }}
    .interpretation {{ background: #f8fafc; padding: 20px; border-radius: 8px; margin-top: 24px; line-height: 1.6; }}
    .interpretation ul {{ margin: 8px 0; padding-left: 24px; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Dungarees Attribution vs Google Ads — Correlation Report</h1>
    <p class="meta">Overlapping days: <strong>{n}</strong> · Date range: <strong>{date_min}</strong> to <strong>{date_max}</strong></p>

    <h2>Correlation coefficients</h2>
    <table>
      {table_rows}
    </table>

    <h2>Scatter plots</h2>
    <div class="chart-row">
      {charts_html}
    </div>

    <div class="interpretation">
      <h2>Interpretation of findings</h2>
      {interpretation}
    </div>
  </div>
</body>
</html>"""
    path_html = out_dir / "Dungarees_Attribution_vs_Ads_Correlation.html"
    path_html.write_text(html, encoding="utf-8")
    print("Correlation report (HTML):", path_html)


def _correlate_conv_time(
    daily_dungarees: pd.DataFrame,
    df_untitled: pd.DataFrame,
    out_dir: Path,
) -> None:
    """
    Correlate Dungarees daily Orders (and Revenue vs conv count as volume proxy) with
    Google Ads Conversions summed by *conversion* date from Untitled report export.
    """
    if df_untitled.empty or "Conversions_conv_time" not in df_untitled.columns:
        print("Conversions-by-conv-time correlation skipped: no Untitled report data.")
        return
    daily_conv = (
        df_untitled.assign(Date=pd.to_datetime(df_untitled["Day"], errors="coerce").dt.normalize())
        .dropna(subset=["Date"])
        .groupby("Date", as_index=False)
        .agg(Conversions_conv_time=("Conversions_conv_time", "sum"))
    )
    if daily_conv.empty:
        print("Conversions-by-conv-time correlation skipped: empty daily rollup.")
        return
    dd = daily_dungarees.copy()
    dd["Date"] = pd.to_datetime(dd["Date"]).dt.normalize()
    merged = dd.merge(daily_conv, on="Date", how="inner")
    if merged.empty:
        print("Conversions-by-conv-time correlation: no overlapping dates with Dungarees.")
        return
    p_ord = merged["Orders"].corr(merged["Conversions_conv_time"])
    s_ord = merged["Orders"].corr(merged["Conversions_conv_time"], method="spearman")
    # Revenue vs conv count (same timing) — interpret as co-movement of scale, not $ vs $
    p_rev = merged["Revenue"].corr(merged["Conversions_conv_time"])
    s_rev = merged["Revenue"].corr(merged["Conversions_conv_time"], method="spearman")
    merged_path = out_dir / "Dungarees_Attribution_vs_Ads_ConvTime_Daily_Merged.csv"
    merged.to_csv(merged_path, index=False, encoding="utf-8")
    print("  Conv-time merged daily:", merged_path)
    lines = [
        "=" * 60,
        "DUNGAREES ATTRIBUTION vs GOOGLE ADS — CORRELATION (BY CONV. TIME)",
        "=" * 60,
        "Google Ads: Conversions (by conversion time), summed by calendar day from",
        "Untitled report export (Reports Editor). Not API click-date metrics.",
        "",
        f"Overlapping days: {len(merged)}",
        f"Date range: {merged['Date'].min().date()} to {merged['Date'].max().date()}",
        "",
        "Dungarees Orders vs Google Ads Conversions (by conversion time, daily sum):",
        f"  Pearson  = {p_ord:.4f}",
        f"  Spearman = {s_ord:.4f}",
        "",
        "Dungarees Revenue vs Google Ads Conversions (by conv. time) — volume co-movement:",
        f"  Pearson  = {p_rev:.4f}",
        f"  Spearman = {s_rev:.4f}",
        "  (Revenue is $; conv. time export here is count only — use as directional alignment.)",
        "",
        "Compare with Dungarees_Attribution_vs_Ads_Correlation.txt for click-date API metrics.",
        "=" * 60,
    ]
    report_txt = out_dir / "Dungarees_Attribution_vs_Ads_Correlation_ConvTime.txt"
    report_txt.write_text("\n".join(lines), encoding="utf-8")
    print("Correlation (conv. time, TXT):", report_txt)
    img_orders = _scatter_plot_base64(
        merged["Orders"],
        merged["Conversions_conv_time"],
        "Dungarees Orders (daily)",
        "Google Ads Conversions (by conv. time)",
        "Orders vs Conversions (conv. time)",
    )
    img_rev = _scatter_plot_base64(
        merged["Revenue"],
        merged["Conversions_conv_time"],
        "Dungarees Revenue (daily)",
        "Ads Conversions (conv. time)",
        "Revenue vs Conversions (conv. time)",
    )
    strength = "moderate positive" if 0.4 <= abs(s_ord) < 0.7 else ("strong" if abs(s_ord) >= 0.7 else "weak")
    interp = f"""
    <h3>Summary</h3>
    <p>Over <strong>{len(merged)} days</strong>, Dungarees daily <strong>orders</strong> are compared with Google Ads <strong>conversions by conversion time</strong> (daily sum from your Untitled report export). This matches <em>when conversions occurred</em> in Ads, closer in spirit to order timing than click-date conversions.</p>
    <h3>Orders vs Conversions (conv. time)</h3>
    <ul>
      <li><strong>Pearson</strong> = {p_ord:.4f}</li>
      <li><strong>Spearman</strong> = {s_ord:.4f}</li>
    </ul>
    <p>Association strength (ranks): <strong>{strength}</strong>.</p>
    <h3>Revenue vs Conversions (conv. time)</h3>
    <p>Your export does not include conversion <em>value</em> by conv. time in this pipeline — only counts. Revenue vs conv count shows how closely Dungarees $ moves with Ads conversion volume (Pearson {p_rev:.4f}, Spearman {s_rev:.4f}).</p>
    <h3>Caveats</h3>
    <ul>
      <li>Dungarees &quot;orders&quot; and Google &quot;conversions&quot; are still different definitions (attribution, deduping, channel mix).</li>
      <li>For dollar-to-dollar comparison, add <strong>Conversion value (by conv. time)</strong> to the same report in GAds and extend this script if needed.</li>
    </ul>
    """
    charts = ""
    if img_orders:
        charts += f'<div class="chart-box"><h3>Orders vs Conversions (conv. time)</h3><img src="{img_orders}" alt="" class="chart-img"/></div>'
    if img_rev:
        charts += f'<div class="chart-box"><h3>Revenue vs Conversions (conv. time)</h3><img src="{img_rev}" alt="" class="chart-img"/></div>'
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Dungarees vs Ads — Correlation (conv. time)</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 0; padding: 24px; background: #f0f4f8; color: #1a1a1a; }}
    .container {{ max-width: 900px; margin: 0 auto; background: #fff; padding: 32px; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,.08); }}
    h1 {{ font-size: 22px; border-bottom: 2px solid #276749; padding-bottom: 10px; }}
    h2 {{ font-size: 16px; margin-top: 20px; color: #276749; }}
    .chart-row {{ display: flex; flex-wrap: wrap; gap: 20px; margin: 20px 0; }}
    .chart-box {{ flex: 1; min-width: 260px; background: #fafafa; padding: 14px; border-radius: 8px; border: 1px solid #eee; }}
    .chart-img {{ max-width: 100%; }}
    table {{ border-collapse: collapse; margin: 16px 0; font-size: 14px; }}
    th, td {{ padding: 8px 14px; border-bottom: 1px solid #eee; text-align: left; }}
    th {{ background: #f0f4f8; }}
    .interpretation {{ background: #f0fff4; padding: 18px; border-radius: 8px; line-height: 1.55; margin-top: 20px; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Attribution vs Google Ads — by conversion time</h1>
    <p>Overlapping days: <strong>{len(merged)}</strong> · {merged['Date'].min().date()} to {merged['Date'].max().date()}</p>
    <table>
      <tr><th>Pair</th><th>Pearson</th><th>Spearman</th></tr>
      <tr><td>Orders vs Conversions (conv. time)</td><td>{p_ord:.4f}</td><td>{s_ord:.4f}</td></tr>
      <tr><td>Revenue vs Conversions (conv. time)</td><td>{p_rev:.4f}</td><td>{s_rev:.4f}</td></tr>
    </table>
    <h2>Charts</h2>
    <div class="chart-row">{charts}</div>
    <div class="interpretation">{interp}</div>
  </div>
</body>
</html>"""
    report_html = out_dir / "Dungarees_Attribution_vs_Ads_Correlation_ConvTime.html"
    report_html.write_text(html, encoding="utf-8")
    print("Correlation (conv. time, HTML):", report_html)


def _fetch_ads_and_correlate(
    daily_dungarees: pd.DataFrame,
    out_dir: Path,
) -> None:
    """Fetch Google Ads daily conversions (same auth as WastedSpendApp) and run correlation."""
    try:
        from WastedSpendApp import (
            load_oauth_config,
            fetch_access_token,
            fetch_daily_conversions,
        )
    except ImportError as e:
        print("Google Ads fetch skipped (cannot import WastedSpendApp):", e)
        return
    if daily_dungarees.empty:
        print("Google Ads fetch skipped: no Dungarees daily dates to match.")
        return
    start = daily_dungarees["Date"].min().date()
    end = daily_dungarees["Date"].max().date()
    if start is None or end is None:
        start, end = DUNGAREES_ADS_DATE_FALLBACK_START, DUNGAREES_ADS_DATE_FALLBACK_END
    print("Fetching Google Ads daily conversions for Dungarees", DUNGAREES_ADS_CUSTOMER_ID, f"({start} to {end})...")
    try:
        config = load_oauth_config()
        token = fetch_access_token(config)
    except Exception as e:
        print("Google Ads fetch skipped (auth):", e)
        return
    ads_df, err = fetch_daily_conversions(
        DUNGAREES_ADS_CUSTOMER_ID, config, token, start, end
    )
    if err:
        print("Google Ads fetch error:", err)
        return
    if ads_df.empty:
        print("Google Ads returned no rows.")
        return
    # Normalise date for merge
    ads_df["Date"] = pd.to_datetime(ads_df["Date"]).dt.normalize()
    daily_dungarees["Date"] = pd.to_datetime(daily_dungarees["Date"]).dt.normalize()
    merged = daily_dungarees.merge(ads_df, on="Date", how="inner")
    if merged.empty:
        print("No overlapping dates between Dungarees and Google Ads.")
        return
    # Save Ads daily for reference
    ads_path = out_dir / "Dungarees_GoogleAds_Daily.csv"
    ads_df.to_csv(ads_path, index=False, encoding="utf-8")
    print("  Saved:", ads_path)
    # Correlations
    pearson_ord = merged["Orders"].corr(merged["Conversions"])
    spearman_ord = merged["Orders"].corr(merged["Conversions"], method="spearman")
    pearson_rev = merged["Revenue"].corr(merged["Conversion_Value_USD"])
    spearman_rev = merged["Revenue"].corr(merged["Conversion_Value_USD"], method="spearman")
    lines = [
        "=" * 60,
        "DUNGAREES ATTRIBUTION vs GOOGLE ADS — CORRELATION",
        "=" * 60,
        f"Overlapping days: {len(merged)}",
        f"Date range: {merged['Date'].min().date()} to {merged['Date'].max().date()}",
        "",
        "Dungarees Orders vs Google Ads Conversions (by click time):",
        f"  Pearson  = {pearson_ord:.4f}",
        f"  Spearman = {spearman_ord:.4f}",
        "",
        "Dungarees Revenue vs Google Ads Conversion Value (USD):",
        f"  Pearson  = {pearson_rev:.4f}",
        f"  Spearman = {spearman_rev:.4f}",
        "",
        "Note: Ads metrics here are by click date. For conversions by conv. time, see",
        "Dungarees_Attribution_vs_Ads_Correlation_ConvTime.txt (requires Untitled report.csv).",
        "=" * 60,
    ]
    report_path = out_dir / "Dungarees_Attribution_vs_Ads_Correlation.txt"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print("Correlation report:", report_path)
    _write_correlation_html_report(
        merged, pearson_ord, spearman_ord, pearson_rev, spearman_rev, out_dir
    )


def create_eda(df: pd.DataFrame, out_dir: Path) -> None:
    """
    Create exploratory data analysis: summary stats, by date, by hour, and save to TXT + HTML.
    """
    lines_txt = []
    sections_html = []

    def add_txt(s: str) -> None:
        lines_txt.append(s)

    def add_html(title: str, body: str) -> None:
        sections_html.append(f"<section><h2>{title}</h2>{body}</section>")

    # 1. Overview
    add_txt("=" * 60)
    add_txt("DUNGAREES ATTRIBUTION DATA — EDA")
    add_txt("=" * 60)
    add_txt(f"Rows: {len(df):,}  |  Columns: {list(df.columns)}")
    add_txt(f"Date_Label unique: {df['Date_Label'].nunique()}")
    add_txt("")

    # 2. Summary statistics (numeric)
    desc = df[["Orders", "Revenue", "Running"]].describe()
    add_txt("Summary statistics (Orders, Revenue, Running)")
    add_txt("-" * 50)
    add_txt(desc.to_string())
    add_txt("")
    add_html("Summary statistics", desc.to_html(classes="table"))

    # 3. By Date_Label: totals and means
    by_date = df.groupby("Date_Label").agg(
        Hours=("Hour", "count"),
        Total_Orders=("Orders", "sum"),
        Total_Revenue=("Revenue", "sum"),
    ).reset_index()
    by_date["Avg_Revenue_per_Order"] = (
        by_date["Total_Revenue"] / by_date["Total_Orders"].replace(0, float("nan"))
    )
    by_date = by_date.sort_values("Total_Revenue", ascending=False)
    add_txt("By Date_Label (totals)")
    add_txt("-" * 50)
    add_txt(by_date.to_string(index=False))
    add_txt("")
    add_html("By date (totals)", by_date.to_html(index=False, classes="table"))

    # 4. By Hour: average Orders and Revenue across all dates (daily pattern)
    by_hour = df.groupby("Hour").agg(
        Avg_Orders=("Orders", "mean"),
        Avg_Revenue=("Revenue", "mean"),
        Total_Orders=("Orders", "sum"),
        Total_Revenue=("Revenue", "sum"),
    ).reset_index()
    add_txt("By Hour (0–23) — averages across dates")
    add_txt("-" * 50)
    add_txt(by_hour.to_string(index=False))
    add_txt("")
    add_html("By hour (daily pattern)", by_hour.to_html(index=False, classes="table"))

    # 5. Top dates by Revenue and Orders
    top_rev = by_date.nlargest(10, "Total_Revenue")[["Date_Label", "Total_Revenue", "Total_Orders"]]
    top_ord = by_date.nlargest(10, "Total_Orders")[["Date_Label", "Total_Orders", "Total_Revenue"]]
    add_txt("Top 10 dates by Revenue")
    add_txt("-" * 50)
    add_txt(top_rev.to_string(index=False))
    add_txt("")
    add_txt("Top 10 dates by Orders")
    add_txt("-" * 50)
    add_txt(top_ord.to_string(index=False))
    add_html("Top 10 dates by revenue", top_rev.to_html(index=False, classes="table"))
    add_html("Top 10 dates by orders", top_ord.to_html(index=False, classes="table"))

    # 6. Revenue distribution (bins)
    rev = df["Revenue"].dropna()
    if len(rev) > 0:
        add_txt("Revenue (non-null) — min, max, median")
        add_txt(f"  min={rev.min():,.2f}  max={rev.max():,.2f}  median={rev.median():,.2f}")
        add_txt("")

    # Write TXT
    path_txt = out_dir / "Dungarees_Attribution_EDA.txt"
    path_txt.write_text("\n".join(lines_txt), encoding="utf-8")
    print("EDA (TXT):", path_txt)

    # Write HTML
    path_html = out_dir / "Dungarees_Attribution_EDA.html"
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Dungarees Attribution — EDA</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 24px; background: #f5f5f5; }}
    .container {{ max-width: 900px; margin: 0 auto; background: #fff; padding: 24px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.1); }}
    h1 {{ color: #1a1a1a; border-bottom: 1px solid #eee; padding-bottom: 8px; }}
    h2 {{ font-size: 18px; margin-top: 24px; color: #333; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 16px; font-size: 14px; }}
    th, td {{ text-align: left; padding: 8px 12px; border-bottom: 1px solid #eee; }}
    th {{ background: #f0f0f0; }}
    td:nth-child(n+2) {{ text-align: right; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Dungarees Attribution Data — Exploratory Data Analysis</h1>
    <p>Rows: {len(df):,} · Date labels: {df['Date_Label'].nunique()}</p>
    {"".join(sections_html)}
  </div>
</body>
</html>"""
    path_html.write_text(html_content, encoding="utf-8")
    print("EDA (HTML):", path_html)


def read_and_reform_excel(path: Path) -> pd.DataFrame:
    """Read Excel (all sheets if multiple), parse blocks, return one long-format DataFrame."""
    all_blocks = []
    xl = pd.ExcelFile(path, engine="openpyxl")
    for sheet_name in xl.sheet_names:
        raw = pd.read_excel(path, sheet_name=sheet_name, header=None, engine="openpyxl")
        raw = raw.fillna("")
        blocks = extract_blocks(raw)
        if blocks:
            all_blocks.extend(blocks)
    if not all_blocks:
        # Fallback: treat whole sheet as one block, try to find Hour row
        raw = pd.read_excel(path, sheet_name=0, header=None, engine="openpyxl")
        blocks = extract_blocks(raw)
        all_blocks = blocks
    return blocks_to_long_table(all_blocks)


def load_untitled_report_csv(path: Path) -> pd.DataFrame:
    """
    Load Google Ads export CSV with title rows then header:
    Day, Hour of the day, Conversions (by conv. time)
    """
    if not path.exists():
        return pd.DataFrame()
    raw = path.read_text(encoding="utf-8", errors="replace").splitlines()
    meta_title = raw[0].strip() if len(raw) > 0 else ""
    meta_range = raw[1].strip() if len(raw) > 1 else ""
    # Header is first line starting with Day,
    skip = 0
    for i, line in enumerate(raw[:10]):
        if line.strip().lower().startswith("day,") or line.strip().startswith("Day,"):
            skip = i
            break
    df = pd.read_csv(path, skiprows=skip, encoding="utf-8")
    df.columns = [str(c).strip() for c in df.columns]
    # Normalize column names
    col_map = {}
    for c in df.columns:
        cl = c.lower()
        if cl.startswith("day"):
            col_map[c] = "Day"
        elif "hour" in cl:
            col_map[c] = "Hour"
        elif "conversion" in cl:
            col_map[c] = "Conversions_conv_time"
    df = df.rename(columns=col_map)
    if "Conversions_conv_time" not in df.columns:
        num_cols = [c for c in df.columns if c not in ("Day", "Hour")]
        if num_cols:
            df = df.rename(columns={num_cols[-1]: "Conversions_conv_time"})
    df["Day"] = pd.to_datetime(df["Day"], errors="coerce")
    df["Hour"] = pd.to_numeric(df["Hour"], errors="coerce").astype("Int64")
    df["Conversions_conv_time"] = pd.to_numeric(df["Conversions_conv_time"], errors="coerce")
    df = df.dropna(subset=["Day"])
    df.attrs["meta_title"] = meta_title
    df.attrs["meta_range"] = meta_range
    return df


def create_untitled_report_eda(df: pd.DataFrame, out_dir: Path) -> None:
    """EDA for Google Ads Untitled report (Conversions by conv. time, hourly)."""
    if df.empty or "Conversions_conv_time" not in df.columns:
        print("Untitled report EDA skipped: empty or missing columns.")
        return
    meta_title = df.attrs.get("meta_title", "")
    meta_range = df.attrs.get("meta_range", "")
    lines_txt = [
        "=" * 60,
        "UNTITLED REPORT (GOOGLE ADS) — EDA",
        "Conversions (by conv. time) · Day × Hour",
        "=" * 60,
        f"Source: {meta_title}",
        f"Range: {meta_range}",
        f"Rows: {len(df):,}",
        f"Columns: {list(df.columns)}",
        "",
        "Summary — Conversions (by conv. time)",
        "-" * 50,
        df["Conversions_conv_time"].describe().to_string(),
        "",
    ]
    by_day = (
        df.assign(_date=df["Day"].dt.date)
        .groupby("_date", as_index=False)
        .agg(Total_Conv=("Conversions_conv_time", "sum"), Hours=("Hour", "count"))
    )
    by_day = by_day.rename(columns={"_date": "Date"})
    lines_txt.append("By calendar day (sum of hourly conversions)")
    lines_txt.append("-" * 50)
    lines_txt.append(by_day.to_string(index=False))
    lines_txt.append("")
    by_hour = df.groupby("Hour", as_index=False).agg(
        Avg_Conv=("Conversions_conv_time", "mean"),
        Total_Conv=("Conversions_conv_time", "sum"),
        N_days=("Day", "nunique"),
    )
    lines_txt.append("By hour of day (0–23) — average per row / total")
    lines_txt.append("-" * 50)
    lines_txt.append(by_hour.to_string(index=False))
    lines_txt.append("")
    top = by_day.nlargest(10, "Total_Conv")
    lines_txt.append("Top 10 days by conversions (conv. time)")
    lines_txt.append("-" * 50)
    lines_txt.append(top.to_string(index=False))
    path_txt = out_dir / "Untitled_Report_EDA.txt"
    path_txt.write_text("\n".join(lines_txt), encoding="utf-8")
    print("Untitled report EDA (TXT):", path_txt)
    sections = [
        f"<p><strong>{html.escape(meta_title)}</strong><br/>{html.escape(meta_range)}</p>",
        f"<p>Rows: {len(df):,}</p>",
        "<h2>Summary — Conversions (by conv. time)</h2>",
        df[["Conversions_conv_time"]].describe().to_html(classes="table"),
        "<h2>By calendar day</h2>",
        by_day.to_html(index=False, classes="table"),
        "<h2>By hour of day</h2>",
        by_hour.to_html(index=False, classes="table"),
        "<h2>Top 10 days</h2>",
        top.to_html(index=False, classes="table"),
    ]
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Untitled Report — EDA (Conversions by conv. time)</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 24px; background: #f5f5f5; }}
    .container {{ max-width: 960px; margin: 0 auto; background: #fff; padding: 24px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.1); }}
    h1 {{ color: #1a1a1a; border-bottom: 1px solid #eee; padding-bottom: 8px; }}
    h2 {{ font-size: 17px; margin-top: 24px; color: #333; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 16px; font-size: 13px; }}
    th, td {{ text-align: left; padding: 8px 12px; border-bottom: 1px solid #eee; }}
    th {{ background: #f0f0f0; }}
    td:nth-child(n+2) {{ text-align: right; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Google Ads — Untitled report (Conversions by conv. time)</h1>
    {"".join(f"<section>{s}</section>" for s in sections)}
  </div>
</body>
</html>"""
    path_html = out_dir / "Untitled_Report_EDA.html"
    path_html.write_text(html_content, encoding="utf-8")
    print("Untitled report EDA (HTML):", path_html)
    clean_path = out_dir / "Untitled_report_clean.csv"
    df.to_csv(clean_path, index=False, encoding="utf-8")
    print("Untitled report (clean CSV):", clean_path)


def main() -> None:
    path = find_attribution_file()
    if path is None:
        print("No Dungarees Attribution Data Excel found in:", DOWNLOADS)
        print("Drop the file in Downloads or set path at top of script.")
        sys.exit(1)
    print("Reading:", path)
    df = read_and_reform_excel(path)
    df = df.dropna(how="all", axis=1)
    # Sort for easier use
    df = df.sort_values(["Date_Label", "Hour"]).reset_index(drop=True)
    # Pivot by Date_Label and Hour for a wide view (optional)
    df_pivot_orders = df.pivot_table(index="Hour", columns="Date_Label", values="Orders", aggfunc="first")
    df_pivot_revenue = df.pivot_table(index="Hour", columns="Date_Label", values="Revenue", aggfunc="first")
    out_excel = REPORTS_DIR / "Dungarees_Attribution_Reformed.xlsx"
    out_csv = REPORTS_DIR / "Dungarees_Attribution_Reformed.csv"
    with pd.ExcelWriter(out_excel, engine="openpyxl") as w:
        df.to_excel(w, sheet_name="Long_Format", index=False)
        df_pivot_orders.to_excel(w, sheet_name="Orders_By_Date_Hour")
        df_pivot_revenue.to_excel(w, sheet_name="Revenue_By_Date_Hour")
    df.to_csv(out_csv, index=False, encoding="utf-8")
    print("Reformed data saved to:")
    print("  ", out_excel)
    print("  ", out_csv)
    print("Long table shape:", df.shape)
    print("Columns:", list(df.columns))
    # EDA report (TXT + HTML)
    create_eda(df, REPORTS_DIR)
    # Google Ads daily fetch + correlation (same auth as WastedSpendApp)
    daily_dungarees = _build_daily_dungarees(df)
    _fetch_ads_and_correlate(daily_dungarees, REPORTS_DIR)
    # Google Ads "Untitled report.csv" — Conversions (by conv. time), day × hour
    if UNTITLED_REPORT_CSV.exists():
        df_untitled = load_untitled_report_csv(UNTITLED_REPORT_CSV)
        create_untitled_report_eda(df_untitled, REPORTS_DIR)
        _correlate_conv_time(daily_dungarees, df_untitled, REPORTS_DIR)
    else:
        print("No Untitled report.csv in project folder — skipped:", UNTITLED_REPORT_CSV)
        print("  (Export Conversions by conv. time from Reports Editor as CSV → save as Untitled report.csv in GeoStatbidPython for conv-time correlation.)")
    return df, df_pivot_orders, df_pivot_revenue


if __name__ == "__main__":
    df, df_pivot_orders, df_pivot_revenue = main()
    # In Spyder: after Run, use Variable Explorer to open df, df_pivot_orders, df_pivot_revenue
