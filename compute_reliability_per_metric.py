"""
Parses all SPC control chart reports, extracts per-week flag sets for each method,
then computes per-client per-metric reliability stats:
  - Nelson%, CUSUM%, EWMA%  (alarm rates)
  - C-prec  (% of CUSUM reds also flagged by EWMA)
  - Jac-CE  (Jaccard overlap between CUSUM and EWMA red weeks)
  - Final Signal  (STABLE / MONITOR / CONCERN / ALARM / CRITICAL)
Prints a CSV-friendly table for each metric.
"""
import re
from pathlib import Path
from collections import defaultdict

RESULTS_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\results\control_charts")
TOTAL_WEEKS = 105

METRIC_PATTERNS = {
    "Revenue":  "organic_revenue_control_chart_report.txt",
    "Sessions": "organic_sessions_control_chart_report.txt",
    "CVR":      "organic_conversion_rate_control_chart_report.txt",
    "AOV":      "organic_aov_control_chart_report.txt",
    "RPS":      "organic_rev_per_session_control_chart_report.txt",
}

def parse_report(path: Path) -> dict:
    """Return {nelson_red, cusum_red, ewma_red} as sets of week numbers."""
    text = path.read_text(encoding="utf-8", errors="replace")
    sections = re.split(r"={3,}", text)

    method_weeks = {"nelson": set(), "cusum": set(), "ewma": set()}
    current = None
    in_red = False

    for line in text.splitlines():
        low = line.lower()
        if "nelson" in low and "flagged" in low:
            current = "nelson"; in_red = False
        elif "cusum" in low and "flagged" in low:
            current = "cusum"; in_red = False
        elif "ewma" in low and "flagged" in low:
            current = "ewma"; in_red = False
        elif "out of control (red)" in low and current:
            in_red = True
        elif "warning (yellow)" in low and current:
            in_red = False
        elif in_red and current:
            m = re.search(r"Week\s+(\d+)", line)
            if m:
                method_weeks[current].add(int(m.group(1)))

    return method_weeks

def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    union = len(a | b)
    return len(a & b) / union if union else 0.0

def precision(primary: set, confirmer: set) -> float:
    """% of primary's flags also in confirmer."""
    if not primary:
        return None
    return len(primary & confirmer) / len(primary)

def final_signal(c_pct: float, e_pct: float, c_prec) -> str:
    """Derive a final signal label."""
    cp = c_prec if c_prec is not None else 0.0
    if c_pct >= 0.40 and e_pct >= 0.20:
        return "CRITICAL"
    if c_pct >= 0.30 and e_pct >= 0.10:
        return "ALARM"
    if c_pct >= 0.20 or e_pct >= 0.10:
        return "CONCERN"
    if c_pct >= 0.08 or e_pct >= 0.04:
        return "MONITOR"
    return "STABLE"

# ── main ──────────────────────────────────────────────────────────────────────
for metric_name, fname in METRIC_PATTERNS.items():
    rows = []
    for client_dir in sorted(RESULTS_DIR.iterdir()):
        if not client_dir.is_dir():
            continue
        rpt = client_dir / fname
        if not rpt.exists():
            continue
        weeks = parse_report(rpt)
        n_set = weeks["nelson"]
        c_set = weeks["cusum"]
        e_set = weeks["ewma"]

        n_pct = len(n_set) / TOTAL_WEEKS
        c_pct = len(c_set) / TOTAL_WEEKS
        e_pct = len(e_set) / TOTAL_WEEKS
        c_prec = precision(c_set, e_set)
        jac_ce = jaccard(c_set, e_set)
        sig = final_signal(c_pct, e_pct, c_prec)

        rows.append({
            "client":   client_dir.name,
            "N_cnt":    len(n_set),
            "C_cnt":    len(c_set),
            "E_cnt":    len(e_set),
            "N_pct":    n_pct,
            "C_pct":    c_pct,
            "E_pct":    e_pct,
            "C_prec":   c_prec,
            "Jac_CE":   jac_ce,
            "signal":   sig,
        })

    # sort by CUSUM count desc
    rows.sort(key=lambda r: r["C_cnt"], reverse=True)

    print(f"\n{'='*100}")
    print(f"METRIC: {metric_name}")
    print(f"{'='*100}")
    hdr = f"{'CLIENT':<30} {'N':>5} {'C':>5} {'E':>5}  {'N%':>6} {'C%':>6} {'E%':>6}  {'C-PREC':>7} {'JAC-CE':>7}  SIGNAL"
    print(hdr)
    print("-"*100)
    for r in rows:
        cp_str = f"{r['C_prec']:.2f}" if r["C_prec"] is not None else "  N/A"
        print(
            f"{r['client']:<30} {r['N_cnt']:>5} {r['C_cnt']:>5} {r['E_cnt']:>5}"
            f"  {r['N_pct']:>5.1%} {r['C_pct']:>5.1%} {r['E_pct']:>5.1%}"
            f"  {cp_str:>7} {r['Jac_CE']:>7.2f}  {r['signal']}"
        )
