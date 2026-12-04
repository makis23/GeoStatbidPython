"""
Weekly Organic Revenue Control Chart and Forecast.

Recreates the Dungarees-style chart:
- Historical weekly organic revenue with detection (Nelson, CUSUM, or EWMA).
  Colored points: blue = in control, yellow = warning, red = out of control.
- Control limits (light blue band) and center line (dashed green).
- ARIMA-enhanced forecast with confidence interval (light green band).

Use --method nelson | cusum | ewma | all to choose detection (default: all for comparison).
When method is 'all', four charts are saved: one combined + one per method (nelson, cusum, ewma) for visual comparison.
"""

import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, Dict

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.colors import to_rgba

# Nelson rules: per-point status; CUSUM and EWMA for comparison
from nelson_rules import nelson_point_status, cusum_point_status, ewma_point_status

# ARIMA: prefer SARIMAX (recommended), fallback to ARIMA
try:
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    _SARIMAX_AVAILABLE = True
except ImportError:
    _SARIMAX_AVAILABLE = False
try:
    from statsmodels.tsa.arima.model import ARIMA
    _ARIMA_AVAILABLE = True
except ImportError:
    _ARIMA_AVAILABLE = False
HAS_ARIMA = _SARIMAX_AVAILABLE or _ARIMA_AVAILABLE


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = BASE_DIR / "results" / "control_charts"


def load_weekly_revenue(
    path: Path,
    date_col: str = "date",
    value_col: str = "organic_revenue",
) -> pd.DataFrame:
    """Load CSV with date and revenue; normalize to weekly (one row per week)."""
    df = pd.read_csv(path)
    for c in [date_col, value_col]:
        if c not in df.columns:
            raise ValueError(f"Column {c!r} not in {list(df.columns)}")
    df[date_col] = pd.to_datetime(df[date_col])
    df = df.sort_values(date_col).drop_duplicates(subset=[date_col]).reset_index(drop=True)
    df = df.rename(columns={date_col: "date", value_col: "revenue"})
    return df[["date", "revenue"]]


def generate_demo_series(weeks: int = 104, seed: Optional[int] = None) -> pd.DataFrame:
    """Generate ~2 years of weekly revenue with trend and some spikes (for demo).
    If seed is provided, use it so each client gets different data; else seed=42 for reproducible default."""
    np.random.seed(seed if seed is not None else 42)
    t = np.arange(weeks, dtype=float)
    # Base level + seasonality + trend + noise
    base = 50_000 + 0.5 * t + 8_000 * np.sin(2 * np.pi * t / 52)
    noise = np.random.randn(weeks) * 6_000
    revenue = base + noise
    # Spikes (out of control)
    revenue[20] = 120_000
    revenue[45] = 160_000
    revenue[46] = 155_000
    revenue[70] = 95_000
    revenue[85:92] = 52_000 + np.arange(7) * 2_000  # 6+ increasing → Rule 3
    revenue[95] = 35_000
    dates = pd.date_range(start="2024-04-01", periods=weeks, freq="W-MON")
    return pd.DataFrame({"date": dates, "revenue": revenue})


def fit_forecast(
    revenue: np.ndarray,
    steps: int = 18,
    order: Tuple[int, int, int] = (1, 1, 1),
    alpha: float = 0.05,
):
    """Fit SARIMAX/ARIMA and return forecast mean and confidence interval."""
    if not HAS_ARIMA:
        return None, None, None
    pred_mean, pred_lower, pred_upper = None, None, None
    if _SARIMAX_AVAILABLE:
        try:
            model = SARIMAX(revenue, order=order, trend="c")
            res = model.fit(disp=False)
            f = res.get_forecast(steps=steps)
            pred_mean = f.predicted_mean.values
            conf = f.conf_int(alpha=alpha)
            pred_lower = conf.iloc[:, 0].values
            pred_upper = conf.iloc[:, 1].values
            return pred_mean, pred_lower, pred_upper
        except Exception:
            pass
    if _ARIMA_AVAILABLE:
        try:
            model = ARIMA(revenue, order=order)
            res = model.fit()
            f = res.get_forecast(steps=steps)
            pred_mean = f.predicted_mean.values
            conf = f.conf_int(alpha=alpha)
            pred_lower = conf.iloc[:, 0].values
            pred_upper = conf.iloc[:, 1].values
            return pred_mean, pred_lower, pred_upper
        except Exception:
            pass
    return None, None, None


def plot_control_chart(
    df: pd.DataFrame,
    client_name: str = "Client",
    title: str = "Weekly Organic Revenue Control Chart and Forecast",
    subtitle: str = "First Touch Attributed Organic Search Revenue (Google Analytics)",
    center_rolling: Optional[int] = 8,
    sigma_control: float = 3.0,
    forecast_weeks: int = 18,
    out_path: Optional[Path] = None,
    method: str = "nelson",
) -> Tuple[Path, dict]:
    """
    Build the control chart. method: 'nelson' | 'cusum' | 'ewma' | 'all'.
    For 'all', point is red if any method flags red, yellow if any flags yellow; comparison summary is printed and shown on chart.
    """
    dates = df["date"].values
    revenue = df["revenue"].values
    n = len(revenue)

    # Get statuses from selected method(s)
    comparison = {}  # method -> {red: count, yellow: count}
    if method == "nelson":
        statuses, labels, nelson = nelson_point_status(revenue)
        mean, std = nelson["mean"], nelson["std"]
        comparison["Nelson"] = {"red": sum(1 for s in statuses if s == "red"), "yellow": sum(1 for s in statuses if s == "yellow")}
    elif method == "cusum":
        statuses, labels, info = cusum_point_status(revenue)
        mean, std = info["mean"], info["std"]
        comparison["CUSUM"] = {"red": sum(1 for s in statuses if s == "red"), "yellow": sum(1 for s in statuses if s == "yellow")}
    elif method == "ewma":
        statuses, labels, info = ewma_point_status(revenue)
        mean, std = info["mean"], info["std"]
        comparison["EWMA"] = {"red": sum(1 for s in statuses if s == "red"), "yellow": sum(1 for s in statuses if s == "yellow")}
    else:  # all
        s_n, l_n, nelson = nelson_point_status(revenue)
        s_c, l_c, _ = cusum_point_status(revenue, mean=nelson["mean"], std=nelson["std"])
        s_e, l_e, _ = ewma_point_status(revenue, mean=nelson["mean"], std=nelson["std"])
        mean, std = nelson["mean"], nelson["std"]
        comparison["Nelson"] = {"red": sum(1 for s in s_n if s == "red"), "yellow": sum(1 for s in s_n if s == "yellow")}
        comparison["CUSUM"] = {"red": sum(1 for s in s_c if s == "red"), "yellow": sum(1 for s in s_c if s == "yellow")}
        comparison["EWMA"] = {"red": sum(1 for s in s_e if s == "red"), "yellow": sum(1 for s in s_e if s == "yellow")}
        # Combine: red if any red, else yellow if any yellow
        statuses = []
        labels = []
        for i in range(n):
            r = (s_n[i] == "red") or (s_c[i] == "red") or (s_e[i] == "red")
            y = (s_n[i] == "yellow") or (s_c[i] == "yellow") or (s_e[i] == "yellow")
            if r:
                statuses.append("red")
                parts = [x for x in [l_n[i], l_c[i], l_e[i]] if x]
                labels.append("; ".join(parts[:2]) if parts else "Out of control")
            elif y:
                statuses.append("yellow")
                parts = [x for x in [l_n[i], l_c[i], l_e[i]] if x]
                labels.append("; ".join(parts[:2]) if parts else "Warning")
            else:
                statuses.append("in_control")
                labels.append("")
    if std == 0 or np.isnan(std):
        std = np.nanstd(revenue) if n > 1 else 0.0

    # Center line: rolling mean or constant mean
    if center_rolling and center_rolling < n:
        center = pd.Series(revenue).rolling(window=center_rolling, min_periods=1).mean().values
    else:
        center = np.full(n, mean)

    # Control limits (same length as history)
    ucl = mean + sigma_control * std
    lcl = mean - sigma_control * std
    ucl_line = np.full(n, ucl)
    lcl_line = np.full(n, lcl)

    # ARIMA forecast
    forecast_mean, forecast_lower, forecast_upper = fit_forecast(revenue, steps=forecast_weeks)
    if forecast_mean is not None and forecast_lower is not None and forecast_upper is not None:
        last_date = pd.Timestamp(dates[-1])
        forecast_dates = pd.date_range(
            start=last_date + pd.Timedelta(weeks=1),
            periods=forecast_weeks,
            freq="W-MON",
        )
    else:
        forecast_dates = np.array([])
        forecast_mean = np.array([])
        forecast_lower = np.array([])
        forecast_upper = np.array([])

    # --- Plot ---
    fig, ax = plt.subplots(figsize=(14, 7))
    ax.set_title(f"{title}\n{subtitle} — {client_name}", fontsize=12)

    # Historical: control band (light blue)
    ax.fill_between(
        dates,
        lcl_line,
        ucl_line,
        color=to_rgba("steelblue", 0.25),
        label="Control limits (±{}σ)".format(int(sigma_control)),
    )
    # Center line (dashed green)
    ax.plot(dates, center, color="green", linestyle="--", linewidth=1.5, label="Center / forecast model")
    # Actual revenue line (blue)
    ax.plot(dates, revenue, color="steelblue", linewidth=1.2, zorder=2)
    # Points colored by status
    for i in range(n):
        c = "blue" if statuses[i] == "in_control" else "gold" if statuses[i] == "yellow" else "red"
        ax.scatter(dates[i], revenue[i], c=c, s=28, zorder=3, edgecolors="white", linewidths=0.5)
    # Forecast band and line
    if len(forecast_dates) > 0:
        ax.axvline(x=pd.Timestamp(dates[-1]), color="gray", linestyle=":", alpha=0.8)
        ax.fill_between(
            forecast_dates,
            forecast_lower,
            forecast_upper,
            color=to_rgba("green", 0.2),
            label="Forecast interval",
        )
        ax.plot(forecast_dates, forecast_mean, color="green", linestyle="--", linewidth=1.5)

    ax.set_ylabel("Organic Revenue ($)")
    ax.set_xlabel("")
    # Legend: get existing handles/labels and add point-color proxies
    from matplotlib.lines import Line2D
    handles, labels_curr = ax.get_legend_handles_labels()
    method_label = {"nelson": "Nelson 1–3", "cusum": "CUSUM", "ewma": "EWMA", "all": "Any method"}.get(method, "Out of control")
    handles += [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="blue", markersize=7, label="In control"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="gold", markersize=7, label="Warning"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="red", markersize=7, label=f"Out of control ({method_label})"),
    ]
    ax.legend(handles=handles, loc="upper right", fontsize=8)
    # Comparison summary text when method=all
    if method == "all" and comparison:
        lines = ["Detection comparison (violations):"]
        for name, counts in comparison.items():
            lines.append(f"  {name}: {counts['red']} red, {counts['yellow']} yellow")
        text = "\n".join(lines)
        ax.text(0.02, 0.02, text, transform=ax.transAxes, fontsize=7, verticalalignment="bottom",
                bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.8))
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f"${x/1000:.0f}k"))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    plt.xticks(rotation=25)
    plt.tight_layout()

    if out_path is None:
        out_path = DEFAULT_OUTPUT_DIR / f"{client_name.replace(' ', '_')}_organic_revenue_control_chart.png"
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close()
    # When comparing methods, also save one chart per method so you can compare visually
    if method == "all":
        base = out_path.parent / out_path.stem
        suffix = out_path.suffix
        for m in ("nelson", "cusum", "ewma"):
            extra_path = Path(f"{base}_{m}{suffix}")
            plot_control_chart(
                df,
                client_name=client_name,
                title=title,
                subtitle=subtitle,
                center_rolling=center_rolling,
                sigma_control=sigma_control,
                forecast_weeks=forecast_weeks,
                out_path=extra_path,
                method=m,
            )
    return out_path, comparison


def write_comparison_report(
    df: pd.DataFrame,
    client_name: str,
    comparison: dict,
    method: str,
    chart_path: Path,
    details: Optional[Dict[str, Tuple[list, list]]] = None,
    method_recommendation: Optional[dict] = None,
) -> Path:
    """Write detection comparison report to a .txt file next to the chart."""
    report_path = chart_path.parent / (chart_path.stem + "_report.txt")
    dates = df["date"]
    revenue = df["revenue"].values
    n = len(df)
    date_min = pd.Timestamp(dates.min()).strftime("%Y-%m-%d")
    date_max = pd.Timestamp(dates.max()).strftime("%Y-%m-%d")

    lines = [
        "=" * 70,
        "WEEKLY ORGANIC REVENUE CONTROL CHART — DETECTION COMPARISON REPORT",
        "=" * 70,
        "",
        f"Client:           {client_name}",
        f"Date range:       {date_min} to {date_max}",
        f"Number of weeks:  {n}",
        f"Detection:        {method.upper()}",
        "",
        "=" * 70,
        "SUMMARY (violations by method)",
        "=" * 70,
        "",
    ]
    for name, counts in comparison.items():
        lines.append(f"  {name}:  {counts['red']} out of control (red),  {counts['yellow']} warning (yellow)")
    lines.extend(["", ""])

    # ── Adaptive method recommendation block ──────────────────────────────────
    if method_recommendation:
        dec = method_recommendation["decision"]
        sig = method_recommendation["signal"]
        lines.extend([
            "=" * 70,
            "ADAPTIVE METHOD RECOMMENDATION  (per-client decision)",
            "=" * 70,
            "",
            f"  ► Best method  : {dec['label']}",
            f"  ► Signal       : {sig['signal']}",
            f"  ► Explanation  : {sig['explanation']}",
            "",
            "  Decision criteria:",
            f"    CUSUM alarm rate : {sig['c_rate']*100:.0f}%   "
            f"EWMA alarm rate : {sig['e_rate']*100:.0f}%   "
            f"Kappa C↔E : {dec['kappa_ce']:.2f}   "
            f"C-Prec : {dec['c_prec']:.2f}   "
            f"N-Prec : {dec['n_prec']:.2f}",
            "",
            f"  Reason : {dec['reason']}",
            "",
            "  Waiting rule: CUSUM reds are only 'confirmed' if EWMA fires within 3 weeks.",
            "  Unconfirmed CUSUM reds = preliminary alert — investigate, do not act alone.",
            "",
            f"  Nelson spike detection : {'ACTIVE (N-Prec ≥ 0.40)' if dec['use_nelson'] else 'INACTIVE (N-Prec < 0.40 — run rules dominate)'}",
            "",
        ])

    if details:
        for method_name, (statuses, labels) in details.items():
            lines.extend([
                "=" * 70,
                f"{method_name} — FLAGGED POINTS",
                "=" * 70,
                "",
            ])
            red_list = [(i, dates.iloc[i], revenue[i], labels[i] or "—") for i in range(n) if statuses[i] == "red"]
            yellow_list = [(i, dates.iloc[i], revenue[i], labels[i] or "—") for i in range(n) if statuses[i] == "yellow"]
            if red_list:
                lines.append("  Out of control (red):")
                for i, d, v, lbl in red_list:
                    ds = pd.Timestamp(d).strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d)
                    lines.append(f"    Week {i+1}:  {ds}  Revenue ${v:,.0f}  —  {lbl}")
                lines.append("")
            if yellow_list:
                lines.append("  Warning (yellow):")
                for i, d, v, lbl in yellow_list:
                    ds = pd.Timestamp(d).strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d)
                    lines.append(f"    Week {i+1}:  {ds}  Revenue ${v:,.0f}  —  {lbl}")
                lines.append("")
            if not red_list and not yellow_list:
                lines.append("  No violations.")
                lines.append("")
    # Reference section: what each method does (static)
    lines.extend([
        "",
        "=" * 70,
        "METHOD REFERENCE",
        "=" * 70,
        "",
        "  Nelson  — Catches single spikes (>3σ), long runs (9+ same side of mean),",
        "            trends (6+ consecutive up/down). High sensitivity, more false alarms.",
        "  CUSUM   — Detects sustained level shifts by accumulating deviations from baseline.",
        "            Good for gradual drift. Can become stale if baseline is not recalibrated.",
        "  EWMA    — Exponentially weighted moving average. Most conservative.",
        "            Best for small persistent shifts; slowest to react to spikes.",
        "",
        "  WAITING RULE: CUSUM red is 'confirmed' only if EWMA fires within 3 weeks.",
        "  KAPPA thresholds: ≥0.40 strong, 0.20–0.39 moderate, <0.20 weak.",
        "  C-PREC thresholds: ≥0.60 high confidence, 0.30–0.59 moderate, <0.30 low.",
        "",
        f"  See ADAPTIVE METHOD RECOMMENDATION section above for {client_name}'s specific verdict.",
        "",
    ])
    lines.append("=" * 70)
    lines.append(f"Report generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 70)

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Weekly Organic Revenue Control Chart with Nelson rules and ARIMA forecast.")
    ap.add_argument("--file", "-f", type=Path, help="CSV with date and revenue columns")
    ap.add_argument("--client", "-C", type=str, default="Dungarees", help="Client name for title and output file")
    ap.add_argument("--date-col", type=str, default="date", help="Date column name")
    ap.add_argument("--value-col", type=str, default="organic_revenue", help="Revenue column name")
    ap.add_argument("--demo", action="store_true", help="Use generated demo data (~2 years)")
    ap.add_argument("--output", "-o", type=Path, help="Output image path")
    ap.add_argument("--forecast-weeks", type=int, default=18, help="Weeks to forecast")
    ap.add_argument("--method", "-m", type=str, default="all", choices=["nelson", "cusum", "ewma", "all"],
                    help="Detection method: nelson, cusum, ewma, or all (compare)")
    args = ap.parse_args()

    if args.demo:
        df = generate_demo_series(weeks=104)
        client = args.client
    elif args.file is not None:
        path = Path(args.file)
        if not path.exists():
            raise SystemExit(f"File not found: {path}")
        df = load_weekly_revenue(path, date_col=args.date_col, value_col=args.value_col)
        client = args.client
    else:
        # Default: run demo so script works with just --wdir
        df = generate_demo_series(weeks=104)
        client = args.client
        print("No --file or --demo given; using demo data (~2 years). Use --file <csv> for your own data.")

    if len(df) < 10:
        raise SystemExit("Need at least 10 weeks of data.")

    out, comparison = plot_control_chart(
        df,
        client_name=client,
        forecast_weeks=args.forecast_weeks,
        out_path=args.output,
        method=args.method,
    )
    print(f"Chart saved: {out}")
    if args.method == "all" and comparison:
        print("Detection comparison:")
        for name, counts in comparison.items():
            print(f"  {name}: {counts['red']} out of control, {counts['yellow']} warning")

    # Write comparison report to .txt (same stem as chart, _report.txt)
    rev = df["revenue"].values
    details = None
    if args.method == "nelson":
        s, l, _ = nelson_point_status(rev)
        details = {"Nelson": (s, l)}
    elif args.method == "cusum":
        s, l, _ = cusum_point_status(rev)
        details = {"CUSUM": (s, l)}
    elif args.method == "ewma":
        s, l, _ = ewma_point_status(rev)
        details = {"EWMA": (s, l)}
    elif args.method == "all" and comparison:
        s_n, l_n, nelson = nelson_point_status(rev)
        s_c, l_c, _ = cusum_point_status(rev, mean=nelson["mean"], std=nelson["std"])
        s_e, l_e, _ = ewma_point_status(rev, mean=nelson["mean"], std=nelson["std"])
        details = {"Nelson": (s_n, l_n), "CUSUM": (s_c, l_c), "EWMA": (s_e, l_e)}
    if comparison is not None:
        report_path = write_comparison_report(
            df, client, comparison, args.method, out, details=details
        )
        print(f"Report saved: {report_path}")


if __name__ == "__main__":
    main()
