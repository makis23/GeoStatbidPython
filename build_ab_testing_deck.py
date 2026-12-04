"""
Build A/B Testing Tool improvements deck.
StatBid brand: #346ED9 primary, Inter font.
"""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
import copy

# ── Brand colours ──────────────────────────────────────────────────────────────
BLUE       = RGBColor(0x34, 0x6E, 0xD9)   # StatBid primary
DARK       = RGBColor(0x1A, 0x1A, 0x2E)   # Near-black
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_BG   = RGBColor(0xF5, 0xF7, 0xFC)   # Very light blue-grey
AMBER      = RGBColor(0xF5, 0xA6, 0x23)   # Warning colour
GREEN      = RGBColor(0x27, 0xAE, 0x60)   # Pass colour
RED        = RGBColor(0xE7, 0x4C, 0x3C)   # Fail / block colour
MID_GREY   = RGBColor(0x5A, 0x6A, 0x85)
LIGHT_BLUE = RGBColor(0xE8, 0xF0, 0xFB)

SLIDE_W = Inches(13.33)
SLIDE_H = Inches(7.5)

prs = Presentation()
prs.slide_width  = SLIDE_W
prs.slide_height = SLIDE_H

BLANK = prs.slide_layouts[6]   # completely blank


# ── Helpers ────────────────────────────────────────────────────────────────────

def add_rect(slide, l, t, w, h, fill=None, line=None):
    shape = slide.shapes.add_shape(1, l, t, w, h)  # MSO_SHAPE_TYPE.RECTANGLE
    shape.line.fill.background()
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    else:
        shape.fill.background()
    if line:
        shape.line.color.rgb = line
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    return shape


def add_text(slide, text, l, t, w, h,
             size=18, bold=False, color=DARK, align=PP_ALIGN.LEFT,
             wrap=True, italic=False):
    txb = slide.shapes.add_textbox(l, t, w, h)
    txb.word_wrap = wrap
    tf = txb.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = "Calibri"
    return txb


def add_para(tf, text, size=14, bold=False, color=DARK, align=PP_ALIGN.LEFT,
             space_before=0, italic=False):
    from pptx.util import Pt as _Pt
    p = tf.add_paragraph()
    p.alignment = align
    p.space_before = _Pt(space_before)
    run = p.add_run()
    run.text = text
    run.font.size = _Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = "Calibri"
    return p


def slide_header(slide, title, subtitle=None, accent=BLUE):
    # Top bar
    add_rect(slide, 0, 0, SLIDE_W, Inches(1.1), fill=accent)
    add_text(slide, title,
             Inches(0.4), Inches(0.15), Inches(12.5), Inches(0.6),
             size=28, bold=True, color=WHITE)
    if subtitle:
        add_text(slide, subtitle,
                 Inches(0.4), Inches(0.72), Inches(12.5), Inches(0.35),
                 size=14, color=RGBColor(0xCC, 0xDD, 0xF8))
    # Bottom bar
    add_rect(slide, 0, SLIDE_H - Inches(0.35), SLIDE_W, Inches(0.35), fill=accent)
    add_text(slide, "StatBid — A/B Testing Tool",
             Inches(0.3), SLIDE_H - Inches(0.32), Inches(6), Inches(0.3),
             size=9, color=WHITE)


def pill(slide, text, l, t, fill=BLUE, text_color=WHITE, width=None):
    w = width or Inches(1.8)
    h = Inches(0.32)
    add_rect(slide, l, t, w, h, fill=fill)
    add_text(slide, text, l, t, w, h,
             size=10, bold=True, color=text_color, align=PP_ALIGN.CENTER)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 1 — TITLE
# ══════════════════════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(BLANK)

# Full background
add_rect(sl, 0, 0, SLIDE_W, SLIDE_H, fill=DARK)

# Blue accent strip
add_rect(sl, 0, Inches(2.8), SLIDE_W, Inches(0.06), fill=BLUE)

add_text(sl, "A/B Testing Tool",
         Inches(1), Inches(1.3), Inches(11), Inches(1),
         size=40, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

add_text(sl, "Data Validation & Statistical Improvements",
         Inches(1), Inches(2.35), Inches(11), Inches(0.6),
         size=22, color=BLUE, align=PP_ALIGN.CENTER)

add_text(sl, "StatBid  ·  May 2026",
         Inches(1), Inches(3.1), Inches(11), Inches(0.5),
         size=14, color=MID_GREY, align=PP_ALIGN.CENTER)

add_text(sl, "16 improvements across two categories: pre-test data quality and in-test statistical rigour",
         Inches(1.5), Inches(4.0), Inches(10), Inches(0.8),
         size=15, color=RGBColor(0xAA, 0xBB, 0xCC),
         align=PP_ALIGN.CENTER, italic=True)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 2 — OVERVIEW
# ══════════════════════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(BLANK)
add_rect(sl, 0, 0, SLIDE_W, SLIDE_H, fill=LIGHT_BG)
slide_header(sl, "Overview", "Two categories — 9 validation checks + 7 statistical methods")

# Left box
add_rect(sl, Inches(0.4), Inches(1.3), Inches(5.9), Inches(5.6), fill=WHITE, line=BLUE)
add_rect(sl, Inches(0.4), Inches(1.3), Inches(5.9), Inches(0.55), fill=BLUE)
add_text(sl, "DATA VALIDATION  (§5)",
         Inches(0.5), Inches(1.32), Inches(5.7), Inches(0.5),
         size=14, bold=True, color=WHITE)

checks = [
    ("BLOCKING", RED, [
        "Minimum data history (90 days)",
        "Minimum unit count (10+ units)",
        "Revenue floor ($1,000+)",
    ]),
    ("WARNING", AMBER, [
        "Dominant unit ≥ 25% of revenue",
        "Post-holdout coverage < 50%",
        "Stale data > 7 days",
        "Tracking gap > 7 days",
        "itemId coverage < 80%",
    ]),
]

y = Inches(2.05)
for label, col, items in checks:
    pill(sl, label, Inches(0.55), y, fill=col, width=Inches(1.2))
    y += Inches(0.38)
    for item in items:
        add_text(sl, f"• {item}",
                 Inches(0.65), y, Inches(5.5), Inches(0.32),
                 size=12, color=DARK)
        y += Inches(0.32)
    y += Inches(0.1)

# Right box
add_rect(sl, Inches(7.0), Inches(1.3), Inches(5.9), Inches(5.6), fill=WHITE, line=BLUE)
add_rect(sl, Inches(7.0), Inches(1.3), Inches(5.9), Inches(0.55), fill=BLUE)
add_text(sl, "STATISTICAL ANALYSIS  (§7)",
         Inches(7.1), Inches(1.32), Inches(5.7), Inches(0.5),
         size=14, bold=True, color=WHITE)

methods = [
    "§7.2  Difference-in-Differences (DiD)",
    "§7.3  CUPED — Variance Reduction",
    "§7.4  Sample Ratio Mismatch (SRM)",
    "§7.5  Parallel Trends Test",
    "§7.6  Multiple Metric Correction",
    "§7.7  Weekly DiD Trend",
    "§7.8  Power Curve",
]
y = Inches(2.05)
for m in methods:
    add_rect(sl, Inches(7.15), y, Inches(0.06), Inches(0.28), fill=BLUE)
    add_text(sl, m, Inches(7.35), y, Inches(5.4), Inches(0.32),
             size=12, color=DARK)
    y += Inches(0.55)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 3 — BLOCKING CHECKS
# ══════════════════════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(BLANK)
add_rect(sl, 0, 0, SLIDE_W, SLIDE_H, fill=LIGHT_BG)
slide_header(sl, "Data Validation — Blocking Checks",
             "These stop the optimizer from running. Must be resolved before proceeding.", accent=RED)

blocking = [
    (
        "Minimum Data History",
        "90 days minimum in both analysis and bootstrap windows.",
        "The split optimizer scores balance across 52 weeks of weekly data. With less than 90 days of history the bootstrap window is too short to produce reliable MOE estimates — the confidence intervals will be artificially narrow and misleading."
    ),
    (
        "Minimum Unit Count",
        "At least 10 eligible units required after revenue filtering.",
        "A balanced 2-group split needs enough units to distribute revenue evenly. Below 10 units the optimizer has too few combinations to find a genuinely balanced split — RMSE will be high regardless of how many iterations it runs."
    ),
    (
        "Revenue Floor",
        "Each unit must have at least $1,000 revenue in the analysis window.",
        "Units with near-zero revenue are statistical noise — they add assignment slots without adding measurable signal. Including them inflates unit count while making MOE worse because their weekly data is mostly zeros."
    ),
]

y = Inches(1.3)
for i, (title, trigger, why) in enumerate(blocking):
    add_rect(sl, Inches(0.4), y, Inches(12.4), Inches(1.6), fill=WHITE, line=RED)
    add_rect(sl, Inches(0.4), y, Inches(0.15), Inches(1.6), fill=RED)

    pill(sl, "BLOCKING", Inches(0.7), y + Inches(0.12), fill=RED, width=Inches(1.3))
    add_text(sl, title,
             Inches(2.2), y + Inches(0.08), Inches(10), Inches(0.4),
             size=15, bold=True, color=DARK)
    add_text(sl, f"Trigger: {trigger}",
             Inches(2.2), y + Inches(0.5), Inches(10.3), Inches(0.3),
             size=11, color=MID_GREY, italic=True)
    add_text(sl, f"Why it matters: {why}",
             Inches(2.2), y + Inches(0.85), Inches(10.3), Inches(0.65),
             size=11, color=DARK)
    y += Inches(1.75)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 4 — WARNING CHECKS
# ══════════════════════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(BLANK)
add_rect(sl, 0, 0, SLIDE_W, SLIDE_H, fill=LIGHT_BG)
slide_header(sl, "Data Validation — Warning Checks",
             "These allow the analysis to proceed but surface advisory banners the analyst must acknowledge.", accent=AMBER)

warnings = [
    ("Dominant Unit ≥ 25%",
     "One unit represents 25%+ of total revenue.",
     "The optimizer will almost certainly put this unit in holdout. Analysts need to know upfront that a large fraction of revenue is excluded from the test."),
    ("Post-Holdout Coverage < 50%",
     "After exclusions, the active split covers less than half of total client revenue.",
     "Results will reflect a subset of the business. Lifting products that represent 30% of revenue says nothing about the other 70%."),
    ("Stale Data > 7 Days",
     "Most recent data point is more than 7 days old.",
     "Stale data suggests a tracking outage. Running a split on data that doesn't reflect current behaviour produces an imbalanced assignment."),
    ("Tracking Gap > 7 Days",
     "One or more gaps of 7+ consecutive zero-revenue days in the analysis window.",
     "A gap distorts the weekly balance scores the optimizer uses. The split will look balanced on paper but the missing period creates a hidden imbalance."),
    ("itemId Coverage < 80%",
     "Fewer than 80% of catalog rows have a populated itemId.",
     "Group assignments are keyed to itemId. If 25% of products are identified by name only, those products may drift between groups as names change — silently corrupting the test."),
]

cols = [
    (Inches(0.3),  Inches(1.2)),
    (Inches(5.15), Inches(1.2)),
    (Inches(9.95), Inches(1.2)),
    (Inches(0.3),  Inches(3.85)),
    (Inches(5.15), Inches(3.85)),
]

for i, ((title, trigger, why), (lx, ty)) in enumerate(zip(warnings, cols)):
    w = Inches(4.6)
    h = Inches(2.4)
    add_rect(sl, lx, ty, w, h, fill=WHITE, line=AMBER)
    add_rect(sl, lx, ty, w, Inches(0.38), fill=AMBER)
    add_text(sl, title, lx + Inches(0.12), ty + Inches(0.04), w - Inches(0.2), Inches(0.32),
             size=12, bold=True, color=WHITE)
    add_text(sl, f"Trigger: {trigger}",
             lx + Inches(0.15), ty + Inches(0.45), w - Inches(0.2), Inches(0.35),
             size=10, italic=True, color=MID_GREY)
    add_text(sl, why,
             lx + Inches(0.15), ty + Inches(0.85), w - Inches(0.2), Inches(1.4),
             size=10, color=DARK)


# ══════════════════════════════════════════════════════════════════════════════
# Helper — stat improvement slide
# ══════════════════════════════════════════════════════════════════════════════
def stat_slide(title, section, what, why, how, ui, result=None):
    sl = prs.slides.add_slide(BLANK)
    add_rect(sl, 0, 0, SLIDE_W, SLIDE_H, fill=LIGHT_BG)
    slide_header(sl, title, f"Statistical Analysis  ·  {section}")

    # What
    add_rect(sl, Inches(0.4), Inches(1.25), Inches(5.85), Inches(2.55), fill=WHITE, line=BLUE)
    add_rect(sl, Inches(0.4), Inches(1.25), Inches(5.85), Inches(0.38), fill=BLUE)
    add_text(sl, "WHAT IT IS", Inches(0.5), Inches(1.27), Inches(5.6), Inches(0.34),
             size=11, bold=True, color=WHITE)
    add_text(sl, what, Inches(0.55), Inches(1.72), Inches(5.65), Inches(1.9),
             size=12, color=DARK)

    # Why
    add_rect(sl, Inches(0.4), Inches(3.95), Inches(5.85), Inches(2.55), fill=WHITE, line=GREEN)
    add_rect(sl, Inches(0.4), Inches(3.95), Inches(5.85), Inches(0.38), fill=GREEN)
    add_text(sl, "WHY IT MATTERS", Inches(0.5), Inches(3.97), Inches(5.6), Inches(0.34),
             size=11, bold=True, color=WHITE)
    add_text(sl, why, Inches(0.55), Inches(4.42), Inches(5.65), Inches(1.9),
             size=12, color=DARK)

    # How / formula
    add_rect(sl, Inches(6.55), Inches(1.25), Inches(6.35), Inches(2.55), fill=DARK)
    add_rect(sl, Inches(6.55), Inches(1.25), Inches(6.35), Inches(0.38), fill=BLUE)
    add_text(sl, "FORMULA / METHOD", Inches(6.65), Inches(1.27), Inches(6.1), Inches(0.34),
             size=11, bold=True, color=WHITE)
    add_text(sl, how, Inches(6.65), Inches(1.72), Inches(6.1), Inches(1.9),
             size=11, color=RGBColor(0xCC, 0xDD, 0xFF))

    # UI
    add_rect(sl, Inches(6.55), Inches(3.95), Inches(6.35), Inches(2.55), fill=WHITE, line=BLUE)
    add_rect(sl, Inches(6.55), Inches(3.95), Inches(6.35), Inches(0.38), fill=BLUE)
    add_text(sl, "WHAT TO SHOW IN THE UI", Inches(6.65), Inches(3.97), Inches(6.1), Inches(0.34),
             size=11, bold=True, color=WHITE)
    label = ui
    if result:
        label = f"{ui}\n\nSimply Seattle test run: {result}"
    add_text(sl, label, Inches(6.65), Inches(4.42), Inches(6.1), Inches(1.9),
             size=11, color=DARK)

    return sl


# ══════════════════════════════════════════════════════════════════════════════
# SLIDES 5-11 — Statistical improvements
# ══════════════════════════════════════════════════════════════════════════════

stat_slide(
    "Difference-in-Differences (DiD)",
    "§7.2 — Primary Effect Estimand",
    what=(
        "DiD measures the test group's lift minus the control group's lift over the same "
        "period. It removes the effect of any external factor — seasonality, promotions, "
        "market trends — that affected both groups equally."
    ),
    why=(
        "Raw lift compares each group against its own baseline in isolation. If control "
        "went up +5% for external reasons and test went up +9%, the true test effect is "
        "+4% — not +9%. Without DiD, results are routinely overstated."
    ),
    how=(
        "ctrl_lift = (test_period_ctrl / baseline_ctrl) − 1\n"
        "test_lift = (test_period_test / baseline_test) − 1\n"
        "DiD = test_lift − ctrl_lift\n\n"
        "P(TEST > CONTROL) and all CIs are computed on DiD, not raw lift."
    ),
    ui=(
        "Replace raw lift % with DiD as the headline number in the Statistical Summary. "
        "Show ctrl_lift and test_lift as supporting context."
    ),
    result="Control +41.1%  /  Test +30.9%  →  DiD = −10.1%"
)

stat_slide(
    "CUPED — Variance Reduction",
    "§7.3 — Controlled-experiment Using Pre-Experiment Data",
    what=(
        "CUPED uses each unit's pre-test behaviour as a covariate to remove noise that "
        "is predictable from history. The result is a tighter confidence interval and "
        "faster decisions — without changing the test design or running it longer."
    ),
    why=(
        "If Control has a noisy unit that historically overspends in Q4, that noise shows "
        "up in the test period too. CUPED projects it out. On average it reduces variance "
        "by 20-30%, which is equivalent to running the test ~25% longer — for free."
    ),
    how=(
        "theta = Cov(Y_test, Y_baseline) / Var(Y_baseline)\n"
        "Y_cuped = Y_test − theta × (Y_baseline − mean(Y_baseline))\n"
        "var_reduction = 1 − Var(Y_cuped) / Var(Y_test)\n\n"
        "Applied per group using per-unit baseline totals as covariate."
    ),
    ui=(
        "Show CUPED-adjusted DiD as 'Adjusted Estimate' alongside raw DiD. "
        "Display variance reduction badge (e.g. '24% noise reduction applied')."
    ),
    result="Control: 29.1% var reduction  /  Test: 19.0%  →  CUPED DiD = −6.7%"
)

stat_slide(
    "Sample Ratio Mismatch (SRM)",
    "§7.4 — Data Quality Flag",
    what=(
        "SRM checks whether the revenue split between groups during the test period "
        "matches the intended 50/50 design. A significant mismatch means something is "
        "wrong with the data — a tracking outage, deployment error, or group contamination."
    ),
    why=(
        "If one group is receiving 55% of revenue when it should receive 50%, all "
        "statistical results are biased. Calling a test significant under SRM conditions "
        "is worse than not running the test — it produces a confident wrong answer."
    ),
    how=(
        "chi²(\n"
        "  observed = [ctrl_rev, test_rev],\n"
        "  expected = [total/2, total/2]\n"
        ")\n\n"
        "Flag if p < 0.01.\n"
        "Uses revenue as balance metric, consistent with split optimizer."
    ),
    ui=(
        "Warning banner at the top of the report when detected:\n\n"
        "⚠ Data Quality Warning — Revenue allocation does not match expected split "
        "(Control X% / Test Y%). Results may be unreliable."
    ),
    result="Control 53.8% / Test 46.2%  →  SRM DETECTED (expected on validation data)"
)

stat_slide(
    "Parallel Trends Test",
    "§7.5 — Pre-Test Validity Check",
    what=(
        "The parallel trends test checks whether Control and Test were trending in a "
        "similar direction before the test started, using the baseline period. DiD is "
        "only valid if the two groups were moving together pre-intervention."
    ),
    why=(
        "If Test was already outpacing Control before the test launched, the DiD result "
        "will look positive even with zero treatment effect. Running the test on a broken "
        "split is the most common source of false positives in geo experiments."
    ),
    how=(
        "Weekly ratio = test_rev_week / ctrl_rev_week\n"
        "(baseline period only)\n\n"
        "Linear regression of ratio over time.\n\n"
        "PASS if slope p-value > 0.10\n"
        "(i.e. no significant pre-existing trend)"
    ),
    ui=(
        "Small indicator on the report header alongside day count:\n\n"
        "✓ Pre-test trends aligned — DiD results are interpretable\n\n"
        "⚠ Pre-test trends diverged — interpret with caution"
    ),
    result="Slope +0.00148/week  /  p = 0.967  →  PASS"
)

stat_slide(
    "Multiple Metric Correction",
    "§7.6 — Bayesian Threshold Adjustment",
    what=(
        "When the Statistical Summary shows Revenue, Transactions, and Sessions "
        "simultaneously, checking three metrics at once raises the probability of "
        "a false positive. The correction adjusts the significance threshold to "
        "account for this."
    ),
    why=(
        "With 3 metrics each tested at P > 0.95, the probability of at least one "
        "false positive is ~14%. Raising the threshold to P > 0.975 per metric "
        "brings the family-wise false positive rate back down to ~5%. Without this, "
        "the tool will overcount significant results."
    ),
    how=(
        "In the Bayesian framework already in use:\n\n"
        "2 metrics:  require P > 0.95 per metric\n"
        "3+ metrics: require P > 0.975 per metric\n\n"
        "Maintains ~5% family-wise false positive rate.\n"
        "Applied internally — no UI label change needed."
    ),
    ui=(
        "No change to status labels. Applied internally to the posterior threshold.\n\n"
        "Footnote at bottom of Statistical Summary:\n\n"
        "Thresholds adjusted for simultaneous evaluation of 3 metrics."
    ),
    result="Revenue p_raw=0.382  →  Bonferroni-adj=0.764\nPurchases p_raw=0.350  →  adj=0.700"
)

stat_slide(
    "Weekly DiD Trend",
    "§7.7 — Stability Monitor",
    what=(
        "The weekly DiD trend chart shows whether the measured effect is stable and "
        "consistent across the test period, or volatile and driven by one or two "
        "outlier weeks. A single DiD number hides this."
    ),
    why=(
        "A test that shows DiD = +8% overall but swings from +25% to −10% week to week "
        "is not a reliable result — it's noise. Equally, a test that starts at −2% and "
        "steadily climbs to +8% is a very different signal from one that was always +8%. "
        "The trend chart makes this visible."
    ),
    how=(
        "norm_ctrl = daily_ctrl / baseline_ctrl_avg\n"
        "norm_test = daily_test / baseline_test_avg\n"
        "daily_DiD = norm_test − norm_ctrl\n"
        "weekly_DiD = resample to weekly mean\n"
        "CI band = weekly_DiD ± 1.96 × rolling std"
    ),
    ui=(
        "Line chart below the existing time series charts. Weekly DiD with shaded "
        "95% credible interval band.\n\n"
        "Flat stable band above zero = clean positive signal.\n"
        "Oscillating/widening band = extend the test."
    ),
    result="10 weeks of weekly DiD computed  /  weekly std = 0.348 (high — validation data)"
)

stat_slide(
    "Power Curve",
    "§7.8 — Expected Time to Decision",
    what=(
        "The power curve shows the probability of detecting a given target lift at the "
        "current noise level, as a function of days elapsed. It directly answers the "
        "question clients ask most: how long does this test need to run?"
    ),
    why=(
        "Without a power curve, duration estimates are based only on the pre-test MOE. "
        "As the test runs, actual noise may be higher or lower than expected. The power "
        "curve updates in real time using observed weekly DiD variance, giving a live "
        "estimate of when the test will be conclusive."
    ),
    how=(
        "SE_blended(d) = bw × SE_boot + (1−bw) × SE_weekly_DiD\n"
        "  bw = max(0, 1 − d / TARGET_DAYS)\n"
        "  SE_boot = MOE_30d / 1.96\n\n"
        "ncp = target_lift / SE_blended(d)\n"
        "power = Φ(ncp−1.96) + Φ(−ncp−1.96)"
    ),
    ui=(
        "Chart with 4 lines (5%, 10%, 15%, 20% target lift), 80% power threshold, "
        "and today marker.\n\n"
        "Plain-language summary below chart:\n"
        "'A +10% lift detectable with 80% confidence after ~N days.'"
    ),
    result="80% power not reached within 90d for any lift target\n(high noise in 2024 validation period — expected)"
)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 12 — SUMMARY TABLE
# ══════════════════════════════════════════════════════════════════════════════
sl = prs.slides.add_slide(BLANK)
add_rect(sl, 0, 0, SLIDE_W, SLIDE_H, fill=LIGHT_BG)
slide_header(sl, "Summary — All 16 Improvements at a Glance")

headers = ["#", "Improvement", "Category", "Purpose", "Where in UI"]
col_widths = [Inches(0.45), Inches(2.6), Inches(1.7), Inches(5.0), Inches(3.3)]
col_starts = [Inches(0.2)]
for w in col_widths[:-1]:
    col_starts.append(col_starts[-1] + w)

row_h = Inches(0.38)
header_y = Inches(1.2)

# Header row
add_rect(sl, Inches(0.2), header_y, sum(col_widths), row_h, fill=BLUE)
for txt, lx, w in zip(headers, col_starts, col_widths):
    add_text(sl, txt, lx + Inches(0.05), header_y + Inches(0.04), w - Inches(0.05), row_h,
             size=11, bold=True, color=WHITE)

rows = [
    ("1",  "Min Data History",          "Blocking",  "Prevents unreliable MOE from short windows",          "Error state on Run Analysis"),
    ("2",  "Min Unit Count",            "Blocking",  "Ensures optimizer has enough combinations",            "Error state on Run Analysis"),
    ("3",  "Revenue Floor",             "Blocking",  "Removes noise units with near-zero data",              "Error state on Run Analysis"),
    ("4",  "Dominant Unit ≥ 25%",       "Warning",   "Flags large holdout before analyst commits",           "Amber banner, pre-run"),
    ("5",  "Post-Holdout Coverage",     "Warning",   "Warns if test covers < 50% of revenue",                "Amber banner, Split Preview"),
    ("6",  "Stale Data > 7d",           "Warning",   "Flags possible tracking outage",                       "Amber banner, pre-run"),
    ("7",  "Tracking Gap > 7d",         "Warning",   "Flags data gaps that distort balance scores",          "Amber banner, pre-run"),
    ("8",  "itemId Coverage < 80%",     "Warning",   "Prevents group drift from name-based assignment",      "Amber banner, pre-run"),
    ("9",  "Custom List Validation",    "Blocking",  "Catches unmatched / duplicate product IDs",            "Error state on Run Analysis"),
    ("10", "DiD — Primary Estimand",    "Stats §7.2","Removes external market movement from result",         "Headline number, Statistical Summary"),
    ("11", "CUPED Variance Reduction",  "Stats §7.3","Tightens CI 20-30% using pre-test covariate",          "Adjusted Estimate row + variance badge"),
    ("12", "SRM Check",                 "Stats §7.4","Catches tracking / deployment errors mid-test",        "Warning banner when detected"),
    ("13", "Parallel Trends",           "Stats §7.5","Validates DiD assumption before test launches",        "Pass/Warn indicator on report header"),
    ("14", "Multiple Metric Correction","Stats §7.6","Prevents false positives across 3 metrics",            "Internal threshold; footnote only"),
    ("15", "Weekly DiD Trend Chart",    "Stats §7.7","Shows whether effect is stable or volatile",           "New chart below time series"),
    ("16", "Power Curve",               "Stats §7.8","Live estimate of days to 80% power",                   "New chart with plain-language summary"),
]

cat_colours = {
    "Blocking": RED,
    "Warning":  AMBER,
}

for i, row in enumerate(rows):
    y = header_y + row_h + i * row_h
    bg = WHITE if i % 2 == 0 else LIGHT_BLUE
    add_rect(sl, Inches(0.2), y, sum(col_widths), row_h, fill=bg)
    for j, (txt, lx, w) in enumerate(zip(row, col_starts, col_widths)):
        if j == 2:  # category pill
            cat = txt.split(" ")[0]
            col = cat_colours.get(cat, BLUE)
            add_rect(sl, lx + Inches(0.05), y + Inches(0.05),
                     Inches(1.5), row_h - Inches(0.1), fill=col)
            add_text(sl, txt, lx + Inches(0.05), y + Inches(0.05),
                     Inches(1.5), row_h - Inches(0.1),
                     size=9, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        else:
            add_text(sl, txt, lx + Inches(0.05), y + Inches(0.04),
                     w - Inches(0.08), row_h,
                     size=9, color=DARK)


# ══════════════════════════════════════════════════════════════════════════════
# SAVE
# ══════════════════════════════════════════════════════════════════════════════
out = r"C:\Users\User\Documents\GeoStatbidPython\AB_Testing_Tool_Improvements.pptx"
prs.save(out)
print(f"Saved: {out}")
