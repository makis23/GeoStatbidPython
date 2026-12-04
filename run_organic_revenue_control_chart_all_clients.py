"""
Run the Weekly Organic Revenue Control Chart for all available clients.

Same data approach as for Dungarees: demo data (~2 years weekly) when no CSV exists.
When comparing methods (--method all), each client folder contains:
  - organic_revenue_control_chart.png       (combined: red if any method flags)
  - organic_revenue_control_chart_nelson.png
  - organic_revenue_control_chart_cusum.png
  - organic_revenue_control_chart_ewma.png
  - organic_revenue_control_chart_report.txt

When --method all is used (default), a cross-client reliability analysis is also
generated after all individual charts, saved to:
  - results/spc_reliability_report.txt
  - results/spc_reliability_chart.png

Data (same as Dungarees):
  - If data/organic_revenue/<ClientName>.csv exists: use it (columns: date, organic_revenue).
  - Else: use generate_demo_series(104) — ~2 years weekly revenue with trend, seasonality, and some spikes (different seed per client).

Usage:
  python run_organic_revenue_control_chart_all_clients.py
  python run_organic_revenue_control_chart_all_clients.py --clients "Dungarees,Grovemade"
  python run_organic_revenue_control_chart_all_clients.py --no-reliability   (skip reliability analysis)
"""

import argparse
from pathlib import Path

import numpy as np

# Clients we care about (use this list for control chart batch)
CLIENT_IDS = {
    "Microscope": {"merchant_id": "9032503", "customer_id": "1317845210", "ga4_id": "332946043"},
    "Simply Seattle": {"merchant_id": "145364643", "customer_id": "2230355745", "ga4_id": "314888812"},
    "Grovemade": {"merchant_id": "112090882", "customer_id": "7628371067", "ga4_id": "316843262"},
    "HockeyMonkey": {"merchant_id": "5630726", "customer_id": "8349021709", "ga4_id": "338496321"},
    "GoalieMonkey": {"merchant_id": "6027366", "customer_id": "6278923025", "ga4_id": "314709220"},
    "BaseballMonkey": {"merchant_id": "6153786", "customer_id": "8050129282", "ga4_id": "314681190"},
    "LacrosseMonkey": {"merchant_id": "5630446", "customer_id": "8730313021", "ga4_id": "314664061"},
    "HockeyMonkey CA": {"merchant_id": "123140838", "customer_id": "7378211911", "ga4_id": "314721579"},
    "Dungarees": {"merchant_id": "1162823", "customer_id": "7768735979", "ga4_id": "321286219"},
    "TackleDirect": {"merchant_id": None, "customer_id": "2535347594", "ga4_id": "306388981"},
    "Outdoor Research": {"merchant_id": "10093030", "customer_id": "3071397038", "ga4_id": "359642707"},
    "RoyalSwimmingPools.com": {"merchant_id": "385770", "customer_id": "9744442392", "ga4_id": "333681847"},
    "Skid Steer Solutions": {"merchant_id": "100003059", "customer_id": "5299282160", "ga4_id": "347386050"},
    "MojoMotoSport": {"merchant_id": "7189068", "customer_id": "4627964051", "ga4_id": "385380170"},
    "People's Choice Beef Jerky": {"merchant_id": "100835897", "customer_id": "9100328406", "ga4_id": "320579204"},
    "Weaver Leather Supply": {"merchant_id": "11022658", "customer_id": "4247630085", "ga4_id": "316832699"},
    "123Inkjets.com": {"merchant_id": "5289177", "customer_id": "2601934797", "ga4_id": "375678135"},
    "QuickShipToner.com": {"merchant_id": "2798429", "customer_id": "8793810935", "ga4_id": "376174326"},
    "orchardvalleysupply.com": {"merchant_id": "319563374", "customer_id": "4656339546", "ga4_id": "312463414"},
    "Chantelle US": {"merchant_id": "9478567", "customer_id": "7815676732", "ga4_id": "330975747"},
    "ScaffoldMart": {"merchant_id": "100542550", "customer_id": "3672071092", "ga4_id": "378355568"},
    "Daniel House Club": {"merchant_id": "528306214", "customer_id": "8879181709", "ga4_id": "341449667"},
    "Revo": {"merchant_id": "134557187", "customer_id": "4680780528", "ga4_id": "325627509"},
    "Taylor Toolworks": {"merchant_id": "142439541", "customer_id": "1908446271", "ga4_id": "343877510"},
    "Weaver Livestock": {"merchant_id": "125924953", "customer_id": "4247630085", "ga4_id": "316836036"},
    "Weaver Equine": {"merchant_id": "571127580", "customer_id": "4247630085", "ga4_id": "316893385"},
    "LocalMonkey": {"merchant_id": None, "customer_id": "1038901390", "ga4_id": None},
}
CLIENT_NAMES = sorted(CLIENT_IDS.keys())

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = BASE_DIR / "results" / "control_charts"
DATA_DIR = BASE_DIR / "data" / "organic_revenue"


def safe_folder_name(name: str) -> str:
    """Safe folder name: no slashes, minimal special chars."""
    return name.replace(" ", "_").replace("/", "_").replace("'", "").strip()


# ── Reliability analysis helpers ──────────────────────────────────────────────

def _jaccard(a: np.ndarray, b: np.ndarray) -> float:
    union = int((a | b).sum())
    return float((a & b).sum() / union) if union > 0 else 1.0


def _cohen_kappa(a: np.ndarray, b: np.ndarray) -> float:
    p_obs  = float((a == b).mean())
    p_exp  = float(a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean()))
    return float((p_obs - p_exp) / (1 - p_exp)) if (1 - p_exp) != 0 else 1.0


def _precision_vs_ewma(method_red: np.ndarray, ewma_red: np.ndarray) -> float:
    total = int(method_red.sum())
    return float((method_red & ewma_red).sum() / total) if total > 0 else float("nan")


def cusum_confirmed_reds(c_red: np.ndarray, e_red: np.ndarray, window: int = 3) -> np.ndarray:
    """
    Apply the 2-3 week waiting rule: a CUSUM red is 'confirmed' only if EWMA
    also fires red within the next `window` weeks (inclusive of same week).
    Returns a boolean array of the same length — True = confirmed CUSUM red.
    """
    n = len(c_red)
    confirmed = np.zeros(n, dtype=bool)
    for i in range(n):
        if not c_red[i]:
            continue
        lo = i
        hi = min(i + window, n)
        if e_red[lo:hi].any():
            confirmed[i] = True
    return confirmed


def decide_best_method(
    n_rate: float,
    c_rate: float,
    e_rate: float,
    kappa_ce: float,
    c_prec: float,
    n_prec: float,
) -> dict:
    """
    Per-client best method decision based on the three criteria:
      1. Is CUSUM baseline still valid? (compare c_rate vs e_rate gap)
      2. Do CUSUM and EWMA genuinely agree? (Kappa)
      3. Does Nelson add spike detection value? (n_prec)

    Returns a dict with:
      primary       – "cusum" | "ewma"
      confirmation  – "ewma" | None
      use_nelson    – True if Nelson spikes add value (n_prec >= 0.40)
      label         – human-readable label
      reason        – explanation string
      signal_basis  – which metrics to use for SIGNAL verdict
    """
    gap = c_rate - e_rate  # how much more CUSUM fires vs EWMA

    # ── Step 1: Is CUSUM baseline still valid? ────────────────────────────────
    cusum_stuck = (gap > 0.30) and (kappa_ce < 0.20)

    # ── Step 2: Agreement quality ─────────────────────────────────────────────
    if not cusum_stuck:
        if kappa_ce >= 0.40:
            agreement = "strong"
        elif kappa_ce >= 0.20:
            agreement = "moderate"
        else:
            agreement = "weak"
    else:
        agreement = "none"   # CUSUM is stuck, agreement irrelevant

    # ── Step 3: Nelson spike value ────────────────────────────────────────────
    use_nelson = (n_prec >= 0.40)

    # ── Decision ─────────────────────────────────────────────────────────────
    if cusum_stuck:
        primary = "ewma"
        confirmation = None
        label = "EWMA only"
        reason = (
            f"CUSUM fires {c_rate*100:.0f}% vs EWMA {e_rate*100:.0f}% "
            f"(gap {gap*100:.0f}pp) with Kappa {kappa_ce:.2f} — "
            "CUSUM is stuck on a stale baseline. EWMA tracks the current level."
        )
        signal_basis = "ewma_primary"
    elif agreement == "strong":
        primary = "cusum"
        confirmation = "ewma"
        label = "CUSUM confirmed by EWMA"
        reason = (
            f"Kappa {kappa_ce:.2f} (strong) — CUSUM and EWMA agree. "
            f"C-Prec {c_prec:.2f}: {c_prec*100:.0f}% of CUSUM reds confirmed. "
            "High confidence signal."
        )
        signal_basis = "cusum_ewma_both"
    elif agreement == "moderate":
        primary = "cusum"
        confirmation = "ewma"
        label = "CUSUM + EWMA (partial)"
        reason = (
            f"Kappa {kappa_ce:.2f} (moderate) — CUSUM is reliable but not all reds "
            "are confirmed. Apply 3-week waiting rule: if EWMA doesn't follow, "
            "treat CUSUM red as unconfirmed."
        )
        signal_basis = "cusum_with_waiting_rule"
    else:
        # agreement == "weak" but CUSUM not stuck (gap ≤ 30pp or kappa between weak/none boundary)
        primary = "ewma"
        confirmation = None
        label = "EWMA primary"
        reason = (
            f"Kappa {kappa_ce:.2f} (weak) — CUSUM and EWMA disagree significantly. "
            "Rely on EWMA as the more reliable signal. Use CUSUM yellows as early warnings only."
        )
        signal_basis = "ewma_primary"

    if use_nelson:
        label += " + Nelson spikes"
        reason += f" Nelson N-Prec {n_prec:.2f} ≥ 0.40: spike rule adds value."

    return {
        "primary":      primary,
        "confirmation": confirmation,
        "use_nelson":   use_nelson,
        "label":        label,
        "reason":       reason,
        "signal_basis": signal_basis,
        "kappa_ce":     kappa_ce,
        "c_prec":       c_prec,
        "n_prec":       n_prec,
        "cusum_stuck":  cusum_stuck,
        "agreement":    agreement,
    }


def compute_adaptive_signal(
    c_red: np.ndarray,
    e_red: np.ndarray,
    n_red: np.ndarray,
    method_decision: dict,
    weeks: int,
) -> dict:
    """
    Compute the final signal verdict using the per-client best method decision.
    Returns dict with signal label, counts, and explanation.
    """
    basis = method_decision["signal_basis"]
    c_rate = float(c_red.mean())
    e_rate = float(e_red.mean())
    n_rate = float(n_red.mean())
    kappa = method_decision["kappa_ce"]
    c_prec = method_decision["c_prec"]

    if basis == "ewma_primary":
        # CUSUM is stuck or weak — use EWMA as the sole judge
        active_reds = int(e_red.sum())
        active_rate = e_rate
        if active_rate >= 0.50:
            signal = "CRITICAL"
            explanation = f"EWMA fires {active_rate*100:.0f}% of weeks — sustained out-of-control."
        elif active_rate >= 0.25:
            signal = "ALARM"
            explanation = f"EWMA fires {active_rate*100:.0f}% of weeks — persistent shift detected."
        elif active_rate >= 0.10:
            signal = "CONCERN"
            explanation = f"EWMA fires {active_rate*100:.0f}% of weeks — mild trend detected."
        elif active_rate > 0.0:
            signal = "MONITOR"
            explanation = f"EWMA fires {active_rate*100:.0f}% of weeks — occasional flag, watch closely."
        else:
            signal = "STABLE"
            explanation = "EWMA silent — metric in control."

    elif basis == "cusum_ewma_both":
        # Strong Kappa — trust CUSUM confirmed by EWMA
        confirmed = cusum_confirmed_reds(c_red, e_red, window=3)
        confirmed_rate = float(confirmed.mean())
        if c_rate >= 0.50:
            signal = "CRITICAL"
            explanation = f"CUSUM {c_rate*100:.0f}% + EWMA {e_rate*100:.0f}% — both firing heavily (Kappa {kappa:.2f})."
        elif confirmed_rate >= 0.25:
            signal = "CONFIRMED"
            explanation = f"{confirmed_rate*100:.0f}% of weeks CUSUM confirmed by EWMA within 3 weeks (Kappa {kappa:.2f})."
        elif c_rate >= 0.20:
            signal = "PROBABLE"
            explanation = f"CUSUM {c_rate*100:.0f}% fires but only {confirmed_rate*100:.0f}% confirmed by EWMA."
        elif c_rate > 0.0:
            signal = "MONITOR"
            explanation = f"CUSUM fires occasionally ({c_rate*100:.0f}%) — no strong confirmation needed yet."
        else:
            signal = "STABLE"
            explanation = "All quiet."

    else:
        # basis == "cusum_with_waiting_rule" — moderate agreement
        confirmed = cusum_confirmed_reds(c_red, e_red, window=3)
        confirmed_rate = float(confirmed.mean())
        if c_rate >= 0.50 and confirmed_rate >= 0.15:
            signal = "CRITICAL"
            explanation = f"CUSUM {c_rate*100:.0f}% sustained, {confirmed_rate*100:.0f}% confirmed by EWMA."
        elif confirmed_rate >= 0.20:
            signal = "PROBABLE"
            explanation = f"{confirmed_rate*100:.0f}% of CUSUM reds confirmed by EWMA (Kappa {kappa:.2f} moderate)."
        elif c_rate >= 0.25 and confirmed_rate < 0.10:
            signal = "VOLATILE"
            explanation = f"CUSUM {c_rate*100:.0f}% fires but EWMA rarely follows — erratic pattern."
        elif c_rate > 0.0:
            signal = "MONITOR"
            explanation = f"CUSUM fires occasionally, minimal EWMA confirmation."
        else:
            signal = "STABLE"
            explanation = "All quiet."

    # Override: if Nelson spike rule fires with high precision and no other signal — add note
    nelson_note = ""
    if method_decision["use_nelson"] and n_rate > e_rate and signal in ("STABLE", "MONITOR"):
        nelson_note = f" Nelson spike rule active (N-Prec {method_decision['n_prec']:.2f}) — check for outliers."

    return {
        "signal":      signal,
        "explanation": explanation + nelson_note,
        "method_used": method_decision["label"],
        "c_rate":      c_rate,
        "e_rate":      e_rate,
        "n_rate":      n_rate,
    }


def run_reliability_analysis(data_dir: Path, output_dir: Path) -> None:
    """
    Cross-client SPC method reliability analysis.
    Runs all three methods on every available CSV, computes per-client metrics,
    writes a summary report and saves a multi-panel chart.
    Only runs when at least 3 clients have real data.
    """
    import pandas as pd
    import matplotlib.pyplot as plt
    import matplotlib.gridspec as gridspec
    from matplotlib.colors import LinearSegmentedColormap
    from organic_revenue_control_chart import load_weekly_revenue
    from nelson_rules import nelson_point_status, cusum_point_status, ewma_point_status

    rows = []
    for csv_path in sorted(data_dir.glob("*.csv")):
        client = csv_path.stem.replace("_", " ")
        try:
            df = load_weekly_revenue(csv_path, date_col="date", value_col="organic_revenue")
        except Exception:
            continue
        if len(df) < 10:
            continue

        rev = df["revenue"].values
        s_n, _, nelson_info = nelson_point_status(rev)
        mean, std = nelson_info["mean"], nelson_info["std"]
        s_c, _, _ = cusum_point_status(rev, mean=mean, std=std)
        s_e, _, _ = ewma_point_status(rev, mean=mean, std=std)

        n_red = np.array([s == "red" for s in s_n], dtype=bool)
        c_red = np.array([s == "red" for s in s_c], dtype=bool)
        e_red = np.array([s == "red" for s in s_e], dtype=bool)

        n_rate   = float(n_red.mean())
        c_rate   = float(c_red.mean())
        e_rate   = float(e_red.mean())
        n_prec   = _precision_vs_ewma(n_red, e_red)
        c_prec   = _precision_vs_ewma(c_red, e_red)
        kappa_ce = _cohen_kappa(c_red, e_red)

        method_dec = decide_best_method(
            n_rate=n_rate, c_rate=c_rate, e_rate=e_rate,
            kappa_ce=kappa_ce,
            c_prec=c_prec if c_prec == c_prec else 0.0,
            n_prec=n_prec if n_prec == n_prec else 0.0,
        )
        adaptive_sig = compute_adaptive_signal(c_red, e_red, n_red, method_dec, len(rev))

        rows.append({
            "client":         client,
            "weeks":          len(rev),
            "n_reds":         int(n_red.sum()),
            "c_reds":         int(c_red.sum()),
            "e_reds":         int(e_red.sum()),
            "n_alarm_rate":   n_rate,
            "c_alarm_rate":   c_rate,
            "e_alarm_rate":   e_rate,
            "n_prec":         n_prec,
            "c_prec":         c_prec,
            "jac_nc":         _jaccard(n_red, c_red),
            "jac_ne":         _jaccard(n_red, e_red),
            "jac_ce":         _jaccard(c_red, e_red),
            "kappa_nc":       _cohen_kappa(n_red, c_red),
            "kappa_ne":       _cohen_kappa(n_red, e_red),
            "kappa_ce":       kappa_ce,
            "best_method":    method_dec["label"],
            "signal_basis":   method_dec["signal_basis"],
            "cusum_stuck":    method_dec["cusum_stuck"],
            "adaptive_signal": adaptive_sig["signal"],
            "signal_reason":  adaptive_sig["explanation"],
        })

    if len(rows) < 3:
        print("  ⚠  Reliability analysis skipped: fewer than 3 clients with data.")
        return

    df_r = pd.DataFrame(rows)

    stable_mask = df_r["e_reds"] <= 3
    n_stable    = int(stable_mask.sum())
    if n_stable > 0:
        s = df_r[stable_mask]
        fa_n = s["n_reds"].sum() / s["weeks"].sum()
        fa_c = s["c_reds"].sum() / s["weeks"].sum()
        fa_e = s["e_reds"].sum() / s["weeks"].sum()
    else:
        fa_n = fa_c = fa_e = float("nan")

    METHODS = ["Nelson", "CUSUM", "EWMA"]
    COLORS  = ["#e07b39", "#2a6496", "#2ca089"]

    # ── text report ──────────────────────────────────────────────────────────
    sep  = "=" * 72
    sep2 = "-" * 72
    lines = [
        sep,
        "SPC METHOD RELIABILITY ANALYSIS — WEEKLY ORGANIC REVENUE",
        sep,
        f"Clients analysed : {len(df_r)}",
        f"Stable clients   : {n_stable}  (EWMA ≤ 3 reds — used as false-alarm baseline)",
        "",
        "METRIC DEFINITIONS",
        sep2,
        "  Alarm rate     : % of weeks flagged red.  Lower = less noisy.",
        "  EWMA precision : % of method's reds also confirmed by EWMA (conservative GT).",
        "                   Higher = more confirmed alarms, fewer solo false flags.",
        "  False alarm    : alarm rate on stable clients (EWMA ≤ 3 reds).",
        "                   Lower = better.",
        "  Jaccard        : intersection/union of red weeks vs another method (0–1).",
        "  Cohen's Kappa  : chance-corrected agreement.  >0.6 = substantial.",
        "",
        "AGGREGATE RESULTS (mean across all clients)",
        sep2,
        f"  {'Metric':<35} {'Nelson':>9} {'CUSUM':>9} {'EWMA':>9}",
        sep2,
    ]

    def _f(v):
        return f"{v:.3f}" if v == v else "  N/A"   # nan check

    agg = [
        ("Mean alarm rate",            df_r["n_alarm_rate"].mean(), df_r["c_alarm_rate"].mean(), df_r["e_alarm_rate"].mean()),
        ("Median alarm rate",          df_r["n_alarm_rate"].median(), df_r["c_alarm_rate"].median(), df_r["e_alarm_rate"].median()),
        ("EWMA-confirmed precision",   df_r["n_prec"].mean(skipna=True), df_r["c_prec"].mean(skipna=True), 1.0),
        ("False alarm rate (stable)",  fa_n, fa_c, fa_e),
        ("Jaccard vs CUSUM / Nelson",  df_r["jac_nc"].mean(), df_r["jac_nc"].mean(), df_r["jac_ce"].mean()),
        ("Jaccard vs EWMA",            df_r["jac_ne"].mean(), df_r["jac_ce"].mean(), 1.0),
        ("Kappa vs CUSUM / Nelson",    df_r["kappa_nc"].mean(), df_r["kappa_nc"].mean(), df_r["kappa_ce"].mean()),
        ("Kappa vs EWMA",              df_r["kappa_ne"].mean(), df_r["kappa_ce"].mean(), 1.0),
    ]
    for label, nv, cv, ev in agg:
        lines.append(f"  {label:<35} {_f(nv):>9} {_f(cv):>9} {_f(ev):>9}")

    lines += [
        "",
        "PER-CLIENT TABLE  (alarm rates | EWMA precision | Kappa | Best Method | Signal)",
        sep2,
        f"  {'Client':<30} {'N%':>5} {'C%':>5} {'E%':>5}  {'N-prec':>7} {'C-prec':>7}  {'Kappa':>7}  {'Best Method':<28} {'Signal':<12}",
        sep2,
    ]
    for _, r in df_r.iterrows():
        np_str = f"{r['n_prec']:.2f}" if r['n_prec'] == r['n_prec'] else "   N/A"
        cp_str = f"{r['c_prec']:.2f}" if r['c_prec'] == r['c_prec'] else "   N/A"
        kp_str = f"{r['kappa_ce']:.2f}"
        lines.append(
            f"  {r['client']:<30} "
            f"{r['n_alarm_rate']*100:>4.0f}% "
            f"{r['c_alarm_rate']*100:>4.0f}% "
            f"{r['e_alarm_rate']*100:>4.0f}%  "
            f"{np_str:>7} {cp_str:>7}  "
            f"{kp_str:>7}  "
            f"{r['best_method']:<28} "
            f"{r['adaptive_signal']:<12}"
        )

    # Per-client method decisions section
    lines += [
        "",
        "PER-CLIENT METHOD DECISIONS  (adaptive per-client best method)",
        sep2,
    ]
    for _, r in df_r.iterrows():
        lines.append(f"  {r['client']}")
        lines.append(f"    ► Best method : {r['best_method']}")
        lines.append(f"    ► Signal      : {r['adaptive_signal']}")
        lines.append(f"    ► Reason      : {r['signal_reason']}")
        lines.append("")

    # Count method categories
    stuck_count   = int(df_r["cusum_stuck"].sum())
    ewma_only     = int((df_r["signal_basis"] == "ewma_primary").sum())
    strong_agree  = int((df_r["signal_basis"] == "cusum_ewma_both").sum())
    moderate_agree = int((df_r["signal_basis"] == "cusum_with_waiting_rule").sum())

    lines += [
        "",
        "CONCLUSION",
        sep2,
        f"  Clients with stale CUSUM baseline (stuck):   {stuck_count}",
        f"  Clients using EWMA only:                     {ewma_only}",
        f"  Clients using CUSUM confirmed by EWMA:       {strong_agree}",
        f"  Clients using CUSUM + waiting rule:          {moderate_agree}",
        "",
        "  METHOD SELECTION LOGIC (applied per client):",
        "  • If CUSUM% >> EWMA% by >30pp AND Kappa < 0.20:",
        "      → CUSUM is stuck on a stale baseline → use EWMA only",
        "  • If Kappa ≥ 0.40 (strong agreement):",
        "      → CUSUM confirmed by EWMA — high confidence signal",
        "  • If Kappa 0.20–0.40 (moderate agreement):",
        "      → CUSUM + 3-week waiting rule (EWMA must follow within 3 weeks)",
        "  • If Kappa < 0.20 (weak, CUSUM not stuck):",
        "      → EWMA primary, CUSUM yellows as early warnings only",
        "  • Nelson spike rule added when N-Prec ≥ 0.40 (catches outliers)",
        "",
        "  WAITING RULE: A CUSUM red week is only 'confirmed' if EWMA also fires",
        "  red within the next 3 weeks. Unconfirmed CUSUM reds are treated as",
        "  preliminary alerts — investigate but do not act without EWMA confirmation.",
        sep,
    ]

    report_path = output_dir.parent / "spc_reliability_report.txt"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n  ✅ Reliability report : {report_path}")

    # ── chart ─────────────────────────────────────────────────────────────────
    clients   = df_r["client"].tolist()
    n_clients = len(clients)
    x         = np.arange(n_clients)

    fig = plt.figure(figsize=(18, 18))
    fig.patch.set_facecolor("#f7f9fb")
    gs  = gridspec.GridSpec(4, 3, figure=fig, hspace=0.60, wspace=0.38)

    # 1. Alarm rate per client
    ax1 = fig.add_subplot(gs[0, :2])
    w = 0.28
    for i, (col, key) in enumerate(zip(COLORS,
            ["n_alarm_rate", "c_alarm_rate", "e_alarm_rate"])):
        ax1.bar(x + (i-1)*w, df_r[key]*100, w, label=METHODS[i], color=col, alpha=0.85)
    ax1.set_xticks(x)
    ax1.set_xticklabels(clients, rotation=45, ha="right", fontsize=7)
    ax1.set_ylabel("% weeks flagged red")
    ax1.set_title("1. Alarm Rate per Client & Method  (lower = less noisy)", fontsize=10, fontweight="bold")
    ax1.legend(fontsize=8); ax1.set_facecolor("#f7f9fb"); ax1.grid(axis="y", alpha=0.4)

    # 2. Mean alarm rate + false alarm rate summary
    ax2 = fig.add_subplot(gs[0, 2])
    grp_labels = ["Mean\nalarm rate", "False alarm\nrate\n(stable clients)"]
    grp_vals   = [[df_r["n_alarm_rate"].mean()*100, fa_n*100 if fa_n==fa_n else 0],
                  [df_r["c_alarm_rate"].mean()*100, fa_c*100 if fa_c==fa_c else 0],
                  [df_r["e_alarm_rate"].mean()*100, fa_e*100 if fa_e==fa_e else 0]]
    x2 = np.arange(2)
    for i, (col, vals) in enumerate(zip(COLORS, grp_vals)):
        ax2.bar(x2 + (i-1)*0.25, vals, 0.25, label=METHODS[i], color=col, alpha=0.85)
    ax2.set_xticks(x2); ax2.set_xticklabels(grp_labels, fontsize=8)
    ax2.set_ylabel("% weeks"); ax2.set_title("2. Mean & False Alarm Rates\n(lower = better)", fontsize=10, fontweight="bold")
    ax2.legend(fontsize=8); ax2.set_facecolor("#f7f9fb"); ax2.grid(axis="y", alpha=0.4)

    # 3. EWMA-confirmed precision per client
    ax3 = fig.add_subplot(gs[1, :2])
    ax3.bar(x - 0.2, df_r["n_prec"].fillna(0)*100, 0.38, label="Nelson", color=COLORS[0], alpha=0.85)
    ax3.bar(x + 0.2, df_r["c_prec"].fillna(0)*100, 0.38, label="CUSUM",  color=COLORS[1], alpha=0.85)
    ax3.set_xticks(x); ax3.set_xticklabels(clients, rotation=45, ha="right", fontsize=7)
    ax3.set_ylabel("% reds confirmed by EWMA")
    ax3.set_title("3. EWMA-Confirmed Precision  (higher = more alarms independently verified)", fontsize=10, fontweight="bold")
    ax3.legend(fontsize=8); ax3.set_facecolor("#f7f9fb"); ax3.grid(axis="y", alpha=0.4)
    ax3.axhline(50, color="gray", linestyle="--", linewidth=0.8, alpha=0.5)

    # 4. Mean precision bar
    ax4 = fig.add_subplot(gs[1, 2])
    prec_vals = [df_r["n_prec"].mean(skipna=True)*100, df_r["c_prec"].mean(skipna=True)*100, 100.0]
    bars = ax4.bar(METHODS, prec_vals, color=COLORS, alpha=0.85, edgecolor="white", linewidth=1.2)
    for bar, val in zip(bars, prec_vals):
        ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                 f"{val:.1f}%", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax4.set_ylabel("Avg EWMA-confirmed precision (%)")
    ax4.set_title("4. Mean EWMA Precision\n(higher = better signal quality)", fontsize=10, fontweight="bold")
    ax4.set_facecolor("#f7f9fb"); ax4.grid(axis="y", alpha=0.4); ax4.set_ylim(0, 115)

    # 5. Jaccard heatmap
    ax5 = fig.add_subplot(gs[2, 0])
    jac = np.array([
        [1.0, df_r["jac_nc"].mean(), df_r["jac_ne"].mean()],
        [df_r["jac_nc"].mean(), 1.0, df_r["jac_ce"].mean()],
        [df_r["jac_ne"].mean(), df_r["jac_ce"].mean(), 1.0],
    ])
    cmap1 = LinearSegmentedColormap.from_list("g", ["#f7f9fb", "#2ca089"])
    im5 = ax5.imshow(jac, cmap=cmap1, vmin=0, vmax=1)
    ax5.set_xticks([0,1,2]); ax5.set_yticks([0,1,2])
    ax5.set_xticklabels(METHODS); ax5.set_yticklabels(METHODS)
    for i in range(3):
        for j in range(3):
            ax5.text(j, i, f"{jac[i,j]:.3f}", ha="center", va="center", fontsize=11,
                     fontweight="bold", color="white" if jac[i,j] > 0.5 else "#333")
    plt.colorbar(im5, ax=ax5, fraction=0.046, pad=0.04)
    ax5.set_title("5. Mean Pairwise Jaccard\n(higher = more overlap)", fontsize=10, fontweight="bold")

    # 6. Kappa heatmap
    ax6 = fig.add_subplot(gs[2, 1])
    kap = np.array([
        [1.0, df_r["kappa_nc"].mean(), df_r["kappa_ne"].mean()],
        [df_r["kappa_nc"].mean(), 1.0, df_r["kappa_ce"].mean()],
        [df_r["kappa_ne"].mean(), df_r["kappa_ce"].mean(), 1.0],
    ])
    cmap2 = LinearSegmentedColormap.from_list("b", ["#f7f9fb", "#2a6496"])
    im6 = ax6.imshow(kap, cmap=cmap2, vmin=0, vmax=1)
    ax6.set_xticks([0,1,2]); ax6.set_yticks([0,1,2])
    ax6.set_xticklabels(METHODS); ax6.set_yticklabels(METHODS)
    for i in range(3):
        for j in range(3):
            ax6.text(j, i, f"{kap[i,j]:.3f}", ha="center", va="center", fontsize=11,
                     fontweight="bold", color="white" if kap[i,j] > 0.5 else "#333")
    plt.colorbar(im6, ax=ax6, fraction=0.046, pad=0.04)
    ax6.set_title("6. Mean Cohen's Kappa\n(>0.6 = substantial agreement)", fontsize=10, fontweight="bold")

    # 7. Nelson vs CUSUM scatter coloured by EWMA
    ax7 = fig.add_subplot(gs[2, 2])
    sc = ax7.scatter(df_r["n_alarm_rate"]*100, df_r["c_alarm_rate"]*100,
                     c=df_r["e_alarm_rate"]*100, cmap="RdYlGn_r",
                     s=80, edgecolors="white", linewidths=0.8, zorder=3)
    lim = max(df_r[["n_alarm_rate","c_alarm_rate"]].max()*100) + 5
    ax7.plot([0, lim], [0, lim], "k--", linewidth=0.8, alpha=0.4)
    for _, r in df_r.iterrows():
        ax7.annotate(r["client"][:9], (r["n_alarm_rate"]*100, r["c_alarm_rate"]*100),
                     fontsize=5, ha="left", va="bottom", alpha=0.7)
    plt.colorbar(sc, ax=ax7, label="EWMA rate %", fraction=0.046, pad=0.04)
    ax7.set_xlabel("Nelson alarm rate (%)"); ax7.set_ylabel("CUSUM alarm rate (%)")
    ax7.set_title("7. Nelson vs CUSUM Alarm Rate\n(color=EWMA; above diagonal=CUSUM noisier)", fontsize=9, fontweight="bold")
    ax7.set_facecolor("#f7f9fb"); ax7.grid(alpha=0.3)

    # 8. Per-client adaptive method & signal table
    ax8 = fig.add_subplot(gs[3, :])
    ax8.axis("off")
    ax8.set_facecolor("#f7f9fb")

    SIGNAL_COLORS = {
        "CRITICAL":  "#c0392b",
        "ALARM":     "#e67e22",
        "CONFIRMED": "#e67e22",
        "PROBABLE":  "#f39c12",
        "CONCERN":   "#f39c12",
        "VOLATILE":  "#8e44ad",
        "MONITOR":   "#2980b9",
        "STABLE":    "#27ae60",
    }
    METHOD_COLORS = {
        "EWMA only":                    "#2ca089",
        "EWMA primary":                 "#2ca089",
        "CUSUM confirmed by EWMA":      "#2a6496",
        "CUSUM + EWMA (partial)":       "#5d8ab1",
    }

    col_headers = ["CLIENT", "BEST METHOD", "SIGNAL", "C%", "E%", "Kappa", "C-Prec", "N-Prec"]
    col_x       = [0.01, 0.20, 0.43, 0.57, 0.63, 0.69, 0.77, 0.85]
    col_align   = ["left", "left", "left", "center", "center", "center", "center", "center"]
    row_height  = 0.052
    header_y    = 0.97
    ax8.set_xlim(0, 1); ax8.set_ylim(0, 1)

    # Header
    ax8.add_patch(plt.Rectangle((0, header_y - 0.01), 1.0, row_height + 0.01,
                                 color="#2c3e50", zorder=2))
    for cx, ch, ca in zip(col_x, col_headers, col_align):
        ax8.text(cx, header_y + row_height * 0.3, ch, color="white",
                 fontsize=7.5, fontweight="bold", ha=ca, va="center", transform=ax8.transAxes)

    for row_i, (_, r) in enumerate(df_r.iterrows()):
        y = header_y - (row_i + 1) * row_height
        if y < 0.02:
            break
        bg = "#eaf0f6" if row_i % 2 == 0 else "#f7f9fb"
        ax8.add_patch(plt.Rectangle((0, y - 0.005), 1.0, row_height,
                                     color=bg, zorder=1))

        sig = r["adaptive_signal"]
        meth = r["best_method"]
        sig_color  = SIGNAL_COLORS.get(sig, "#555")
        meth_color = next((v for k, v in METHOD_COLORS.items() if k in meth), "#555")

        values = [
            (col_x[0], r["client"][:26],  col_align[0], "#222", 7.5),
            (col_x[1], meth[:28],          col_align[1], meth_color, 7.0),
            (col_x[2], sig,                col_align[2], sig_color, 7.5),
            (col_x[3], f"{r['c_alarm_rate']*100:.0f}%", col_align[3], "#333", 7.5),
            (col_x[4], f"{r['e_alarm_rate']*100:.0f}%", col_align[4], "#333", 7.5),
            (col_x[5], f"{r['kappa_ce']:.2f}",           col_align[5], "#333", 7.5),
            (col_x[6], f"{r['c_prec']:.2f}" if r['c_prec'] == r['c_prec'] else "N/A", col_align[6], "#333", 7.5),
            (col_x[7], f"{r['n_prec']:.2f}" if r['n_prec'] == r['n_prec'] else "N/A", col_align[7], "#333", 7.5),
        ]
        for cx, txt, ca, fc, fs in values:
            ax8.text(cx, y + row_height * 0.3, txt, color=fc,
                     fontsize=fs, ha=ca, va="center", fontweight="bold" if ca == "left" and cx == col_x[2] else "normal",
                     transform=ax8.transAxes)

    ax8.set_title(
        "8. Per-Client Adaptive Method Selection & Signal  "
        "(CUSUM stuck → EWMA only | Kappa ≥0.40 → CUSUM confirmed | 0.20–0.39 → waiting rule | <0.20 → EWMA)",
        fontsize=9, fontweight="bold", pad=6,
    )

    fig.suptitle(
        "SPC Method Reliability — Organic Revenue Monitoring\n"
        "Nelson  ·  CUSUM  ·  EWMA  |  All Clients  |  Adaptive Per-Client Method Selection",
        fontsize=13, fontweight="bold", y=0.995,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.975])

    chart_path = output_dir.parent / "spc_reliability_chart.png"
    fig.savefig(chart_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  ✅ Reliability chart  : {chart_path}")


def run_one_client(
    client_name: str,
    output_dir: Path,
    data_dir: Path,
    method: str = "all",
    forecast_weeks: int = 18,
    value_col: str = "organic_revenue",
    chart_prefix: str = "organic_revenue",
    chart_title: str = "Weekly Organic Revenue Control Chart and Forecast",
    chart_subtitle: str = "First Touch Attributed Organic Search Revenue (Google Analytics)",
) -> tuple:
    """
    Run control chart + report for one client. Returns (chart_path, report_path) or (None, error_msg).

    value_col     – CSV column holding the metric values (e.g. "organic_revenue", "organic_sessions")
    chart_prefix  – filename prefix for chart/report PNGs and TXTs
    chart_title   – main title shown on the chart
    chart_subtitle– subtitle shown below the main title
    """
    from organic_revenue_control_chart import (
        plot_control_chart,
        write_comparison_report,
        load_weekly_revenue,
        generate_demo_series,
    )
    from nelson_rules import nelson_point_status, cusum_point_status, ewma_point_status

    folder_name = safe_folder_name(client_name)
    client_dir = output_dir / folder_name
    client_dir.mkdir(parents=True, exist_ok=True)
    chart_path = client_dir / f"{chart_prefix}_control_chart.png"

    # Data: client-specific CSV if present, else demo with client-specific seed
    csv_path = data_dir / f"{folder_name}.csv"
    if csv_path.exists():
        try:
            df = load_weekly_revenue(csv_path, date_col="date", value_col=value_col)
        except Exception:
            seed = sum(ord(c) for c in client_name) % (2**32)
            df = generate_demo_series(104, seed=seed)
    else:
        seed = sum(ord(c) for c in client_name) % (2**32)
        df = generate_demo_series(104, seed=seed)

    if len(df) < 10:
        return None, f"Skip {client_name}: need at least 10 weeks (got {len(df)})"

    try:
        out_path, comparison = plot_control_chart(
            df,
            client_name=client_name,
            title=chart_title,
            subtitle=chart_subtitle,
            forecast_weeks=forecast_weeks,
            out_path=chart_path,
            method=method,
        )
    except Exception as e:
        return None, f"Chart failed for {client_name}: {e}"

    rev = df["revenue"].values
    details = None
    method_recommendation = None

    if method == "all" and comparison:
        s_n, l_n, nelson = nelson_point_status(rev)
        s_c, l_c, _ = cusum_point_status(rev, mean=nelson["mean"], std=nelson["std"])
        s_e, l_e, _ = ewma_point_status(rev, mean=nelson["mean"], std=nelson["std"])
        details = {"Nelson": (s_n, l_n), "CUSUM": (s_c, l_c), "EWMA": (s_e, l_e)}

        # ── Per-client adaptive method decision ───────────────────────────────
        n_red = np.array([s == "red" for s in s_n], dtype=bool)
        c_red = np.array([s == "red" for s in s_c], dtype=bool)
        e_red = np.array([s == "red" for s in s_e], dtype=bool)

        n_prec   = _precision_vs_ewma(n_red, e_red)
        c_prec   = _precision_vs_ewma(c_red, e_red)
        kappa_ce = _cohen_kappa(c_red, e_red)

        method_dec = decide_best_method(
            n_rate=float(n_red.mean()),
            c_rate=float(c_red.mean()),
            e_rate=float(e_red.mean()),
            kappa_ce=kappa_ce,
            c_prec=c_prec if c_prec == c_prec else 0.0,
            n_prec=n_prec if n_prec == n_prec else 0.0,
        )
        adaptive_sig = compute_adaptive_signal(c_red, e_red, n_red, method_dec, len(rev))
        method_recommendation = {
            "decision": method_dec,
            "signal":   adaptive_sig,
        }

        # Print summary to console
        print(f"    Best method : {method_dec['label']}")
        print(f"    Signal      : {adaptive_sig['signal']} — {adaptive_sig['explanation']}")

    elif method == "nelson":
        s_n, l_n, _ = nelson_point_status(rev)
        details = {"Nelson": (s_n, l_n)}
    elif method == "cusum":
        s_c, l_c, _ = cusum_point_status(rev)
        details = {"CUSUM": (s_c, l_c)}
    elif method == "ewma":
        s_e, l_e, _ = ewma_point_status(rev)
        details = {"EWMA": (s_e, l_e)}

    try:
        report_path = write_comparison_report(
            df, client_name, comparison, method, out_path,
            details=details,
            method_recommendation=method_recommendation,
        )
    except Exception as e:
        return out_path, f"Report failed for {client_name}: {e}"

    return out_path, report_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Run organic revenue control chart for all clients.")
    ap.add_argument("--output-dir", "-o", type=Path, default=DEFAULT_OUTPUT_DIR,
                    help="Base directory for client folders")
    ap.add_argument("--data-dir", "-d", type=Path, default=DATA_DIR,
                    help="Directory for per-client CSVs (optional)")
    ap.add_argument("--clients", "-c", type=str, default=None,
                    help="Comma-separated client names (default: all)")
    ap.add_argument("--method", "-m", type=str, default="all", choices=["nelson", "cusum", "ewma", "all"],
                    help="Detection method")
    ap.add_argument("--forecast-weeks", type=int, default=18, help="Weeks to forecast")
    ap.add_argument("--no-reliability", action="store_true",
                    help="Skip cross-client reliability analysis (only runs when --method all)")
    args = ap.parse_args()

    if args.clients:
        clients = [x.strip() for x in args.clients.split(",") if x.strip()]
    else:
        clients = list(CLIENT_NAMES)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.data_dir and not args.data_dir.exists():
        args.data_dir.mkdir(parents=True, exist_ok=True)

    print(f"Running organic revenue control chart for {len(clients)} client(s).")
    print(f"Output base: {args.output_dir}")
    print(f"Method: {args.method}")
    print()

    done = []
    failed = []
    for client in clients:
        result = run_one_client(
            client,
            output_dir=args.output_dir,
            data_dir=args.data_dir,
            method=args.method,
            forecast_weeks=args.forecast_weeks,
        )
        if isinstance(result[1], str) and result[0] is None:
            failed.append((client, result[1]))
            print(f"  FAILED: {client} — {result[1]}")
        else:
            chart_path, report_path = result
            done.append((client, chart_path, report_path))
            print(f"  OK: {client}  →  {chart_path.parent}")

    print()
    print("=" * 60)
    print(f"Done: {len(done)} client(s). Failed: {len(failed)}.")
    print()
    print("Per-client folders (chart + report):")
    for client, chart_path, report_path in done:
        print(f"  {chart_path.parent}")
    if failed:
        print()
        print("Failed:")
        for client, msg in failed:
            print(f"  {client}: {msg}")

    # Cross-client reliability analysis — runs automatically when method=all
    if args.method == "all" and not args.no_reliability and len(done) >= 3:
        print()
        print("=" * 60)
        print("Running cross-client reliability analysis...")
        try:
            run_reliability_analysis(args.data_dir, args.output_dir)
        except Exception as e:
            print(f"  ⚠  Reliability analysis failed: {e}")


if __name__ == "__main__":
    main()
