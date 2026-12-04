from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

# Brand colors
DARK_BG    = RGBColor(0x1A, 0x1A, 0x2E)
ACCENT     = RGBColor(0x00, 0xB4, 0xD8)
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GRAY = RGBColor(0xCC, 0xCC, 0xCC)
YELLOW     = RGBColor(0xFF, 0xD6, 0x00)
RED        = RGBColor(0xFF, 0x4D, 0x4D)
GREEN      = RGBColor(0x4D, 0xFF, 0x91)

SLIDE_W = Inches(13.33)
SLIDE_H = Inches(7.5)


def set_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_textbox(slide, text, left, top, width, height,
                font_size=18, bold=False, color=WHITE,
                align=PP_ALIGN.LEFT, wrap=True):
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    return txBox


def add_rect(slide, left, top, width, height, fill_color, transparency=0):
    shape = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        left, top, width, height
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.fill.background()
    return shape


def add_slide(prs, run_num, title, subtitle, method,
              groups, holdout_text, moe_lines,
              problem, decision, accent_color):

    slide_layout = prs.slide_layouts[6]  # blank
    slide = prs.slides.add_slide(slide_layout)
    set_bg(slide, DARK_BG)

    # Top accent bar
    add_rect(slide, 0, 0, SLIDE_W, Inches(0.08), accent_color)

    # Run badge
    add_rect(slide, Inches(0.4), Inches(0.25), Inches(0.85), Inches(0.55), accent_color)
    add_textbox(slide, f'RUN {run_num}', Inches(0.4), Inches(0.25),
                Inches(0.85), Inches(0.55), font_size=14, bold=True,
                color=DARK_BG, align=PP_ALIGN.CENTER)

    # Title
    add_textbox(slide, title, Inches(1.4), Inches(0.22),
                Inches(9), Inches(0.6), font_size=28, bold=True,
                color=WHITE)

    # Subtitle / method tag
    add_textbox(slide, method, Inches(1.4), Inches(0.78),
                Inches(9), Inches(0.35), font_size=13, bold=False,
                color=accent_color)

    # Divider line
    add_rect(slide, Inches(0.4), Inches(1.2), SLIDE_W - Inches(0.8),
             Inches(0.03), RGBColor(0x33, 0x33, 0x55))

    # --- LEFT COLUMN: Groups & Holdout ---
    add_textbox(slide, 'GROUP BALANCE', Inches(0.4), Inches(1.35),
                Inches(4.2), Inches(0.35), font_size=11, bold=True,
                color=accent_color)

    y = Inches(1.75)
    for label, revenue, pct, color in groups:
        add_rect(slide, Inches(0.4), y, Inches(0.18), Inches(0.28), color)
        add_textbox(slide, f'{label}   {revenue}   ({pct})',
                    Inches(0.68), y - Inches(0.02),
                    Inches(3.9), Inches(0.35), font_size=13, color=WHITE)
        y += Inches(0.42)

    y += Inches(0.1)
    add_textbox(slide, 'HOLDOUT', Inches(0.4), y,
                Inches(4.2), Inches(0.35), font_size=11, bold=True,
                color=LIGHT_GRAY)
    y += Inches(0.38)
    add_textbox(slide, holdout_text, Inches(0.4), y,
                Inches(4.3), Inches(0.9), font_size=12, color=LIGHT_GRAY)

    # --- MIDDLE COLUMN: MOE ---
    add_textbox(slide, 'MARGIN OF ERROR', Inches(5.0), Inches(1.35),
                Inches(3.5), Inches(0.35), font_size=11, bold=True,
                color=accent_color)

    y = Inches(1.75)
    for duration, moe, ok in moe_lines:
        col = GREEN if ok else RED
        add_rect(slide, Inches(5.0), y + Inches(0.05),
                 Inches(0.12), Inches(0.22), col)
        add_textbox(slide, f'{duration}   {moe}',
                    Inches(5.22), y, Inches(3.1), Inches(0.35),
                    font_size=13, color=col)
        y += Inches(0.42)

    # MOE explanation box
    add_rect(slide, Inches(4.9), Inches(3.3), Inches(3.7), Inches(0.9),
             RGBColor(0x0D, 0x0D, 0x1E))
    add_textbox(slide, 'MOE = minimum detectable lift at this duration',
                Inches(5.0), Inches(3.35), Inches(3.5), Inches(0.8),
                font_size=11, color=LIGHT_GRAY, wrap=True)

    # --- RIGHT COLUMN: Problem & Decision ---
    add_rect(slide, Inches(8.9), Inches(1.2), Inches(0.03),
             Inches(5.8), RGBColor(0x33, 0x33, 0x55))

    add_textbox(slide, 'WHY IT FAILED / LIMITATION',
                Inches(9.1), Inches(1.35), Inches(3.9), Inches(0.35),
                font_size=11, bold=True, color=RED)
    add_textbox(slide, problem, Inches(9.1), Inches(1.75),
                Inches(3.9), Inches(2.1), font_size=12, color=WHITE, wrap=True)

    add_textbox(slide, 'DECISION',
                Inches(9.1), Inches(4.0), Inches(3.9), Inches(0.35),
                font_size=11, bold=True, color=YELLOW)
    add_textbox(slide, decision, Inches(9.1), Inches(4.4),
                Inches(3.9), Inches(1.8), font_size=12, color=WHITE, wrap=True)

    # Bottom bar
    add_rect(slide, 0, SLIDE_H - Inches(0.35), SLIDE_W,
             Inches(0.35), RGBColor(0x0D, 0x0D, 0x1E))
    add_textbox(slide, 'Simply Seattle — A/B Test Design  |  StatBid  |  May 2026',
                Inches(0.4), SLIDE_H - Inches(0.33), Inches(8), Inches(0.3),
                font_size=10, color=LIGHT_GRAY)
    add_textbox(slide, f'{run_num} / 4', SLIDE_W - Inches(1.2),
                SLIDE_H - Inches(0.33), Inches(0.8), Inches(0.3),
                font_size=10, color=LIGHT_GRAY, align=PP_ALIGN.RIGHT)

    return slide


# ── Build presentation ──────────────────────────────────────────────────────

prs = Presentation()
prs.slide_width  = SLIDE_W
prs.slide_height = SLIDE_H

# RUN 1 — State Geo
add_slide(
    prs, 1,
    'State-Level Geo Split',
    'Units = US States  |  May 7, 2026',
    'Method: GA4 region dimension  •  53-week analysis  •  89-day bootstrap',
    groups=[
        ('Control', '$661,971', '50.5%', GREEN),
        ('Test',    '$649,649', '49.5%', ACCENT),
    ],
    holdout_text='Washington  $2,456,562\nCalifornia    $798,724\n+ 7 small states',
    moe_lines=[
        ('30 days', '±5.2%',  True),
        ('60 days', '±3.5%',  True),
        ('90 days', 'n/a',    False),
    ],
    problem=(
        'Washington ($2.46M) represents ~60% of total revenue. '
        'The algorithm correctly flags it as an outlier — impossible to balance '
        'across two groups. California ($798K) also excluded. '
        'The two biggest markets are out of the test entirely.'
    ),
    decision=(
        'State split is usable for the 42 remaining states (MOE ±3.5% at 60d). '
        'But excluding Washington — the core market for a Seattle brand — '
        'is a fundamental limitation. Shilo suggested also running a '
        'WA-specific split simultaneously.'
    ),
    accent_color=ACCENT,
)

# RUN 2 — WA City Split
add_slide(
    prs, 2,
    'Washington City-Level Split',
    'Units = WA Cities  |  May 9, 2026',
    'Method: GA4 city dimension  •  53-week analysis  •  89-day bootstrap',
    groups=[
        ('Control', '$704,043', '48.4%', GREEN),
        ('Test',    '$751,060', '51.6%', ACCENT),
    ],
    holdout_text='Seattle  $879,822\n+ 32 small cities',
    moe_lines=[
        ('30 days', '±21.4%', False),
        ('60 days', '±9.5%',  False),
        ('90 days', 'n/a',    False),
    ],
    problem=(
        'Seattle city alone = $879K (~40% of WA revenue). '
        'Same outlier problem one level down — excluded again. '
        'MOE of ±21.4% at 30 days is too wide to detect anything meaningful. '
        'Would need a very long test to reach reliable precision.'
    ),
    decision=(
        'Two problems: Seattle still excluded, and MOE too high. '
        'Decided to try metro clustering — group nearby cities into '
        'named clusters (King County, Snohomish Co., etc.) to reduce '
        'unit count and improve balance quality.'
    ),
    accent_color=RGBColor(0xFF, 0x99, 0x00),
)

# RUN 3 — WA Metro Cluster
add_slide(
    prs, 3,
    'Washington Metro Cluster Split',
    'Units = 9 Metro Clusters + Small Cities  |  May 9, 2026',
    'Method: City → cluster aggregation  •  18-month fetch  •  181-day bootstrap',
    groups=[
        ('Control', '$483,752', '51.1%', GREEN),
        ('Test',    '$462,149', '48.9%', ACCENT),
    ],
    holdout_text='Seattle Metro (King Co.)  $1,356,756\n+ 9 small cities',
    moe_lines=[
        ('30 days', '±10.7%', False),
        ('60 days', '±5.4%',  True),
        ('90 days', '±4.5%',  True),
    ],
    problem=(
        'Seattle Metro (all of King County) = $1.36M — still 56% of WA revenue. '
        'Mathematically impossible to include in a balanced 2-group split '
        'regardless of how cities are grouped. Seattle will always be holdout '
        'in any WA geo-based test.'
    ),
    decision=(
        'Accept Seattle Metro in holdout. MOE ±4.5% at 90 days is usable. '
        'This WA test is valid for measuring lift outside Seattle. '
        'But the Seattle exclusion is permanent for geo splits — '
        'led to exploring a product-based split instead.'
    ),
    accent_color=RGBColor(0xAA, 0x00, 0xFF),
)

# RUN 4 — Product Catalog
add_slide(
    prs, 4,
    'Product Catalog Split',
    'Units = Products (National, No Geo Filter)  |  May 9, 2026',
    'Method: GA4 itemName dimension  •  18-month fetch  •  181-day bootstrap',
    groups=[
        ('Control', '$2,331,284', '49.4%', GREEN),
        ('Test',    '$2,391,513', '50.6%', ACCENT),
    ],
    holdout_text='151 products (low revenue / invalid names)\nSeattle customers included automatically',
    moe_lines=[
        ('30 days', '±19.1%', False),
        ('60 days', '±12.1%', False),
        ('90 days', '±4.1%',  True),
    ],
    problem=(
        'MOE is wide at 30–60 days (±19% / ±12%). '
        'Need 90 days to detect lifts smaller than ~4%. '
        'Tests "does this treatment lift revenue on these products?" '
        'rather than "does it lift revenue in this region?" — '
        'a slightly different question.'
    ),
    decision=(
        'Best balance achieved (0 outliers trimmed). Seattle revenue '
        'included naturally — customers buy products regardless of location. '
        'National scope. MOE ±4.1% at 90d matches WA metro precision. '
        'Strong candidate for the primary test split.'
    ),
    accent_color=GREEN,
)

out_path = r'C:\Users\User\Documents\GeoStatbidPython\SIMPLYSEATTLE\SimplySeattle_AB_Test_Design.pptx'
prs.save(out_path)
print(f'Saved: {out_path}')
