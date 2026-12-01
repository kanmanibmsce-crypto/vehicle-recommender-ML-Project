"""Generate the original DriveMatch capstone deck (python-pptx).

Writes a FRESH deck to DriveMatch_Final_Capstone_Presentation.pptx (or the path
given as the first argument). It never touches "DriveMatch Presentation.pptx",
the hand-edited copy with screenshots added in PowerPoint.

Needs: pip install python-pptx pillow   (not in requirements.txt on purpose)
Uses local screenshots toyota_results.png and dashboard_full.png (gitignored).
Run:   python -m scripts.build_presentation [out.pptx]
"""
import sys
import tempfile
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_TICK_LABEL_POSITION, XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

PROJ = Path(__file__).resolve().parent.parent
WORK = Path(tempfile.mkdtemp(prefix="drivematch_deck_"))  # converted/cropped images
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJ / "DriveMatch_Final_Capstone_Presentation.pptx"

# ---- template palette ------------------------------------------------------
BG = RGBColor(0xF4, 0xF8, 0xF9)
NAVY = RGBColor(0x17, 0x32, 0x4D)
TEAL = RGBColor(0x16, 0x7D, 0x7B)
TEXT = RGBColor(0x24, 0x32, 0x3D)
BORDER = RGBColor(0xD8, 0xE2, 0xE7)
MUTED = RGBColor(0x7A, 0x87, 0x91)
PANEL = RGBColor(0xED, 0xF4, 0xF8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
AMBER = RGBColor(0xE3, 0xA2, 0x3B)
AMBER_BG = RGBColor(0xFF, 0xF6, 0xE8)
RED = RGBColor(0xC8, 0x4B, 0x4B)
RED_BG = RGBColor(0xFC, 0xE8, 0xE8)
BLUE = RGBColor(0x4F, 0x6D, 0x9A)
GREEN_BG = RGBColor(0xE8, 0xF3, 0xEE)
GREEN = RGBColor(0x2E, 0x8B, 0x57)
FONT = "Calibri"
FOOTER = "IIT Madras · Product Management with AI · Capstone"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# ---- primitives ------------------------------------------------------------
def box(sl, x, y, w, h, fill=WHITE, line=BORDER, shape=MSO_SHAPE.RECTANGLE, lw=0.75):
    s = sl.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.shadow.inherit = False
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid(); s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line; s.line.width = Pt(lw)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.12
    return s


def text(sl, x, y, w, h, runs, size=12, color=TEXT, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, italic=False, margin=0.0, spacing=0):
    """runs: str, or list of paragraphs; each paragraph str or list of (txt, opts) tuples."""
    tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, Inches(margin))
    paras = runs if isinstance(runs, list) else [runs]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        if spacing:
            para.space_after = Pt(spacing)
        segs = p if isinstance(p, list) else [(p, {})]
        for seg, o in segs:
            r = para.add_run(); r.text = seg
            f = r.font; f.name = FONT
            f.size = Pt(o.get("size", size)); f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.color.rgb = o.get("color", color)
    return tb


def arrow(sl, x1, y1, x2, y2, color=TEAL):
    c = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color; c.line.width = Pt(1.5)
    ln = c.line._get_or_add_ln()
    from lxml import etree
    tail = etree.SubElement(ln, "{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd")
    tail.set("type", "triangle")
    return c


def pill(sl, x, y, w, h, label, fill, color=WHITE, size=9, bold=True):
    b = box(sl, x, y, w, h, fill=fill, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    b.adjustments[0] = 0.5
    text(sl, x, y, w, h, label, size=size, color=color, bold=bold, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE)
    return b


def card(sl, x, y, w, h, stripe=None, fill=WHITE, line=BORDER):
    box(sl, x, y, w, h, fill=fill, line=line)
    if stripe is not None:
        box(sl, x, y, 0.06, h, fill=stripe, line=None)


def picture(sl, path, x, y, w=None, h=None, border=True):
    p = Path(path)
    if p.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        conv = WORK / (p.stem.replace(" ", "_") + ".png")
        Image.open(p).convert("RGB").save(conv)
        p = conv
    pic = sl.shapes.add_picture(str(p), Inches(x), Inches(y),
                                Inches(w) if w else None, Inches(h) if h else None)
    if border:
        pic.line.color.rgb = BORDER; pic.line.width = Pt(0.75)
    return pic


def crop_png(src, box_px, name):
    out = WORK / name
    Image.open(src).convert("RGB").crop(box_px).save(out)
    return out


N = [0]


def content_slide(kicker, title):
    N[0] += 1
    sl = prs.slides.add_slide(BLANK)
    sl.background.fill.solid(); sl.background.fill.fore_color.rgb = BG
    box(sl, 0, 0, 13.333, 0.06, fill=TEAL, line=None)
    text(sl, 0.45, 0.22, 1.4, 0.25, "DRIVEMATCH", size=9, color=NAVY, bold=True)
    text(sl, 1.55, 0.22, 5, 0.25, "AI Vehicle Recommender for Toyota Dealerships", size=8, color=MUTED)
    text(sl, 0.45, 0.62, 8, 0.25, kicker.upper(), size=8, color=TEAL, bold=True)
    text(sl, 0.45, 0.85, 12.4, 0.55, title, size=24, color=NAVY, bold=True)
    text(sl, 8.8, 7.08, 4.1, 0.25, f"{FOOTER}   {N[0]}", size=7, color=MUTED, align=PP_ALIGN.RIGHT)
    return sl


def note(sl, s):
    text(sl, 0.45, 6.7, 12.4, 0.3, s, size=9, color=MUTED, italic=True, align=PP_ALIGN.CENTER)


# =========================================================================== 1
N[0] += 1
sl = prs.slides.add_slide(BLANK)
sl.background.fill.solid(); sl.background.fill.fore_color.rgb = BG
box(sl, 0, 0, 0.12, 7.5, fill=TEAL, line=None)
box(sl, 0, 7.38, 13.333, 0.12, fill=TEAL, line=None)
text(sl, 0.85, 1.05, 7, 0.8, "DriveMatch", size=44, color=NAVY, bold=True)
text(sl, 0.85, 1.85, 7.2, 0.5, "AI Vehicle Recommender for Toyota Dealerships", size=22, color=TEAL)
text(sl, 0.85, 2.7, 7, 0.35, "Final Capstone Presentation", size=14, color=TEXT, bold=True)
text(sl, 0.85, 3.08, 7, 0.3, "IIT Madras · Product Management with AI", size=11, color=MUTED)
box(sl, 8.4, 1.0, 3.9, 3.6, fill=NAVY, line=None)
for i, (n, lbl) in enumerate([("80", "Toyota vehicle variants"), ("28", "feature dimensions per car"),
                              ("1", "sales officer decides")]):
    yy = 1.35 + i * 1.05
    text(sl, 8.75, yy, 0.9, 0.7, n, size=36, color=WHITE, bold=True, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE)
    text(sl, 9.75, yy, 2.4, 0.7, lbl, size=12, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
text(sl, 0.85, 5.35, 11, 0.4, "DriveMatch recommends and explains. The customer and sales officer decide.",
     size=18, color=NAVY, bold=True)
text(sl, 0.85, 6.0, 11, 0.3, "Capstone prototype · illustrative Toyota catalog data · synthetic offline evaluation"
     " · not a production pricing source", size=9, color=MUTED)

# =========================================================================== 2
sl = content_slide("Why DriveMatch", "The problem: buyers can't map their needs to the right car")
text(sl, 0.55, 1.5, 12.2, 0.4, "A showroom visitor brings many overlapping needs. A sales officer has to match them "
     "against 80 Toyota variants — usually from memory.", size=14)
items = [("01", "Budget", "What fits between my min and max — including on-road stretch?"),
         ("02", "Body type & seats", "Hatchback, SUV, MPV? Do I need 7 seats?"),
         ("03", "Fuel & transmission", "Petrol, diesel, CNG, hybrid or EV? Manual or automatic?"),
         ("04", "Must-have features", "Sunroof, 6 airbags, ADAS, 360° camera, connected car…"),
         ("05", "Priorities", "Safety, performance, space or fuel efficiency first?")]
for i, (num, h, d) in enumerate(items):
    x = 0.55 + i * 2.48
    card(sl, x, 2.2, 2.28, 2.2, fill=PANEL if i == 4 else WHITE)
    text(sl, x + 0.2, 2.35, 1, 0.3, num, size=10, color=TEAL, bold=True)
    text(sl, x + 0.2, 2.8, 1.95, 0.5, h, size=13, color=NAVY, bold=True)
    text(sl, x + 0.2, 3.45, 1.95, 0.85, d, size=10.5, color=TEXT)
text(sl, 0.65, 4.9, 6, 0.3, "Product opportunity", size=11, color=TEAL, bold=True)
text(sl, 0.65, 5.25, 11.8, 0.9, "Encode every vehicle and every customer into the same feature space, rank by fit, and "
     "explain every result — so the officer spends time on test drives, not on searching.",
     size=16, color=NAVY, bold=True)

# =========================================================================== 3
sl = content_slide("Product vision", "DriveMatch turns a customer conversation into a ranked, explained shortlist")
steps = [("1 · Profile", "Explicit form choices (or a typed sentence) blend with implicit behaviour into one preference vector.", TEAL),
         ("2 · Filter", "Hard limits remove cars over budget (+10% tolerance), under min budget, too few seats or strict fuel mismatch.", BLUE),
         ("3 · Score", "70% cosine similarity + 25% budget fit + 5% popularity produce a match %.", AMBER),
         ("4 · Diversify", "Maximal Marginal Relevance stops the top 10 being five trims of one model.", BLUE),
         ("5 · Explain", "Each result gets data-backed reasons and honest warnings about unmet needs.", TEAL)]
pos = [(0.75, 1.65), (4.75, 1.65), (8.75, 1.65), (2.75, 3.55), (6.75, 3.55)]
for (h, d, c), (x, y) in zip(steps, pos):
    card(sl, x, y, 3.75, 1.5, stripe=c)
    text(sl, x + 0.25, y + 0.15, 3.3, 0.3, h, size=13, color=NAVY, bold=True)
    text(sl, x + 0.25, y + 0.55, 3.35, 0.9, d, size=11, color=TEXT)
b = box(sl, 3.6, 5.55, 6.1, 0.65, fill=NAVY, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(sl, 3.6, 5.55, 6.1, 0.65, "Content-based by design · Explainable by design", size=14, color=WHITE,
     bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# =========================================================================== 4
sl = content_slide("Feature space", "Every car becomes a 28-dimension weighted vector")
blocks = [("01", "Body type", "one-hot · 7 dims", "hatchback, sedan, micro / compact / midsize / large SUV, MPV", "× 2.0"),
          ("02", "Fuel", "one-hot · 5 dims", "petrol, diesel, CNG, hybrid, electric", "× 1.5"),
          ("03", "Transmission", "one-hot · 2 dims", "manual vs automatic (AMT / CVT / DCT → automatic)", "× 1.5"),
          ("04", "Features", "multi-hot · 10 dims", "sunroof, 6 airbags, ADAS, 360° camera, ventilated seats…", "× 1.0"),
          ("05", "Numeric", "min-max · 4 dims", "power (bhp), seats, boot (litres), safety rating", "× 1.0")]
for i, (num, h, enc, d, wgt) in enumerate(blocks):
    x = 0.55 + i * 2.48
    card(sl, x, 1.6, 2.28, 3.4, fill=PANEL if i == 4 else WHITE)
    text(sl, x + 0.2, 1.75, 1, 0.3, num, size=10, color=TEAL, bold=True)
    text(sl, x + 0.2, 2.15, 1.95, 0.35, h, size=14, color=NAVY, bold=True)
    text(sl, x + 0.2, 2.55, 1.95, 0.3, enc, size=10, color=MUTED, bold=True)
    text(sl, x + 0.2, 2.95, 1.95, 1.2, d, size=10.5, color=TEXT)
    pill(sl, x + 0.45, 4.35, 1.38, 0.38, "WEIGHT " + wgt, fill=BLUE if i == 4 else TEAL)
text(sl, 0.65, 5.35, 12, 0.35, "Each block × its group weight → L2-normalised → compared with the customer vector by cosine similarity",
     size=13, color=NAVY, bold=True)
text(sl, 0.65, 5.8, 12, 0.35, "Price is deliberately NOT in the vector: “closer in price” is not the same as “similar”. "
     "Budget is handled by the hard filter and a separate budget-fit score.", size=11, color=TEAL)
note(sl, "All weights live in app/config.py so an A/B test only changes one file.")

# =========================================================================== 5
sl = content_slide("End-to-end flow", "How a customer request moves through DriveMatch")
flow = [("Customer\nCriteria / Search", WHITE, BORDER), ("Profile\nVector", WHITE, BORDER),
        ("Hard\nFilters", WHITE, BORDER), ("Score\nsim + budget", WHITE, BORDER),
        ("MMR\nDiversity", AMBER_BG, AMBER), ("Explain\nreasons", WHITE, BORDER),
        ("Book\nTest Drive", GREEN_BG, GREEN)]
bw, gap, x0, y0 = 1.32, 0.42, 0.6, 2.2
for i, (lbl, f, l) in enumerate(flow):
    x = x0 + i * (bw + gap)
    box(sl, x, y0, bw, 1.0, fill=f, line=l, lw=1.25)
    text(sl, x, y0, bw, 1.0, lbl.split("\n"), size=11, color=NAVY, bold=True,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < len(flow) - 1:
        arrow(sl, x + bw + 0.05, y0 + 0.5, x + bw + gap - 0.05, y0 + 0.5)
box(sl, 7.9, 4.15, 3.6, 1.05, fill=PANEL, line=BLUE, lw=1.25)
text(sl, 7.9, 4.25, 3.6, 0.4, "SQLite Event Log", size=12, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
text(sl, 7.9, 4.65, 3.6, 0.45, "impressions · clicks · saves · compares · test drives · feedback",
     size=9.5, color=TEXT, align=PP_ALIGN.CENTER)
arrow(sl, x0 + 6 * (bw + gap) + bw / 2, y0 + 1.05, 11.3, 4.12, color=BLUE)
arrow(sl, 7.85, 4.7, x0 + 1 * (bw + gap) + bw / 2, y0 + 1.05, color=BLUE)
text(sl, 0.6, 4.95, 6.8, 0.4, "Behaviour feeds back into the implicit profile and the analytics dashboard",
     size=10, color=BLUE, italic=True, align=PP_ALIGN.CENTER)
text(sl, 0.6, 5.75, 12.1, 0.35, "FastAPI backend · vanilla HTML/CSS/JS front end · JWT login · deployed on Vercel",
     size=12, color=NAVY, bold=True, align=PP_ALIGN.CENTER)

# =========================================================================== 6
sl = content_slide("Ranking architecture", "Why DriveMatch needs both a score and a diversity step")
for x, lvl, h, d, ex, f, l, kc in [
    (0.75, "STEP A", "Relevance score",
     "Blends how similar the car is to the customer with how well it fits the budget.",
     ["score = 0.70 · cosine similarity", "          + 0.25 · budget fit", "          + 0.05 · popularity",
      "budget fit = 1.0 inside [min, max], Gaussian fall-off outside (width 15% of max)"],
     WHITE, BORDER, TEAL),
    (6.85, "STEP B", "MMR diversity re-rank",
     "Picks the next car by trading relevance against similarity to cars already chosen.",
     ["next = argmax  λ · score − (1 − λ) · max cos(vᵢ, vⱼ)", "λ = 0.85  (1.0 = pure relevance)",
      "Up to 3 variants per model in the final list"],
     AMBER_BG, AMBER, AMBER)]:
    box(sl, x, 1.6, 5.75, 4.2, fill=f, line=l)
    text(sl, x + 0.35, 1.85, 3, 0.3, lvl, size=10, color=kc, bold=True)
    text(sl, x + 0.35, 2.2, 5, 0.45, h, size=18, color=NAVY, bold=True)
    text(sl, x + 0.35, 2.85, 5.1, 0.8, d, size=12, color=TEXT)
    text(sl, x + 0.35, 3.8, 5.1, 1.8, ex, size=11.5, color=NAVY, spacing=4)
note(sl, "Step A finds the best fits. Step B makes sure the shortlist gives the customer real choices.")

# =========================================================================== 7
sl = content_slide("Hero demo scenario", "One sentence in, ranked Toyota matches out")
pill(sl, 0.6, 1.6, 1.5, 0.36, "TYPED QUERY", fill=RED)
text(sl, 0.6, 2.1, 5.4, 0.6, "“Toyota large SUV diesel automatic”", size=18, color=NAVY, bold=True)
text(sl, 0.6, 2.85, 5.4, 0.3, "Rule-based query parser extracts:", size=11, color=MUTED)
for i, t in enumerate(["Large SUV", "Diesel", "Automatic"]):
    pill(sl, 0.6 + i * 1.45, 3.2, 1.3, 0.34, t, fill=TEAL)
arrow(sl, 2.6, 3.7, 2.6, 4.15)
box(sl, 0.6, 4.2, 2.0, 1.4, fill=WHITE, line=TEAL, lw=1.5, shape=MSO_SHAPE.OVAL)
text(sl, 0.6, 4.3, 2.0, 0.8, "77%", size=30, color=NAVY, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
text(sl, 0.6, 5.0, 2.0, 0.3, "Toyota Hilux", size=10, color=TEAL, align=PP_ALIGN.CENTER)
box(sl, 2.95, 4.2, 2.95, 1.4, fill=GREEN_BG, line=GREEN, lw=1.25)
text(sl, 3.1, 4.3, 2.7, 1.25, ["Next: Toyota Fortuner 76%", "Then Legender, LC…",
                                "Same 28-dim scoring as the form — search is just a faster input"],
     size=10.5, color=TEXT, spacing=3)
text(sl, 0.6, 5.85, 5.4, 0.6, "Also understands budgets: “under 15 lakh”, “10–15 lakh”, “with sunroof”, “7 seater”.",
     size=11, color=NAVY, bold=True)
img = crop_png(PROJ / "toyota_results.png", (735, 50, 1400, 720), "hero_crop.png")
picture(sl, img, 7.3, 1.55, h=5.0)
note(sl, "This is the strongest 60–90 second live-demo story.")

# =========================================================================== 8
sl = content_slide("Explainability", "Every match explains itself — including what it lacks")
cols = [("Reasons  ✓", "Built from facts and sorted by per-group cosine contribution", TEAL,
         ["₹11.0L — within your ₹10–300L budget", "Compact SUV body type, as you preferred",
          "Petrol fuel, as you preferred", "Similar to the car you test-drove"]),
        ("Warnings  !", "Unmet preferences are shown, not hidden", AMBER,
         ["Missing: Sunroof", "12% above your max budget", "No published crash-test rating in our data"]),
        ("The maths", "Cosine similarity splits exactly by feature group", BLUE,
         ["contrib_g = (u_g · v_g) / (‖u‖ ‖v‖)", "Largest contributions become the first reasons",
          "Never claim what an attribute doesn't support"])]
for i, (h, sub, c, lines) in enumerate(cols):
    x = 0.6 + i * 4.1
    card(sl, x, 1.6, 3.85, 3.9, stripe=c)
    text(sl, x + 0.3, 1.8, 3.4, 0.35, h, size=14, color=NAVY, bold=True)
    text(sl, x + 0.3, 2.2, 3.4, 0.55, sub, size=10, color=MUTED)
    for j, ln in enumerate(lines):
        y = 2.9 + j * 0.62
        box(sl, x + 0.3, y, 3.3, 0.5, fill=GREEN_BG if i == 0 else (AMBER_BG if i == 1 else PANEL),
            line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        text(sl, x + 0.42, y, 3.1, 0.5, ln, size=10.5, color=TEXT, anchor=MSO_ANCHOR.MIDDLE)
text(sl, 0.6, 5.8, 12.1, 0.5, "Showing trade-offs builds trust: the customer sees why a car ranked where it did.",
     size=14, color=NAVY, bold=True, align=PP_ALIGN.CENTER)

# =========================================================================== 9
sl = content_slide("Learning from behaviour", "The profile shifts from what customers say to what they do")
cd = CategoryChartData()
cd.categories = ["Click", "Save", "Compare", "Test drive", "Purchase"]
cd.add_series("Event weight", (1, 2, 3, 5, 6))
gf = sl.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.55), Inches(6.2), Inches(4.4), cd)
ch = gf.chart
ch.has_title = True
ch.chart_title.text_frame.text = "Implicit-feedback weight per event"
tp = ch.chart_title.text_frame.paragraphs[0].runs[0].font
tp.size, tp.bold, tp.color.rgb, tp.name = Pt(12), True, NAVY, FONT
ch.has_legend = False
pl = ch.plots[0]; pl.gap_width = 70
pl.has_data_labels = True
dl = pl.data_labels; dl.position = XL_LABEL_POSITION.OUTSIDE_END
dl.font.size, dl.font.color.rgb, dl.font.bold, dl.font.name = Pt(11), NAVY, True, FONT
ser = pl.series[0]; ser.format.fill.solid(); ser.format.fill.fore_color.rgb = TEAL
for idx in (3, 4):
    pt = ser.points[idx]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = NAVY
va = ch.value_axis; va.tick_label_position = XL_TICK_LABEL_POSITION.NONE; va.format.line.fill.background(); va.has_major_gridlines = False
va.maximum_scale = 7
ca = ch.category_axis; ca.tick_labels.font.size = Pt(10); ca.tick_labels.font.color.rgb = TEXT
ca.tick_labels.font.name = FONT; ca.format.line.color.rgb = BORDER
facts = [("Recency decay", "Each event's weight halves every 7 days, so last week's browsing outweighs last month's."),
         ("Explicit ↔ implicit blend", "α = 0.85 for a new customer, falling to 0.55 after 15 interactions."),
         ("Cold start handled", "No form input? α = 0 — ranking runs purely on behaviour (and vice versa).")]
for i, (h, d) in enumerate(facts):
    y = 1.6 + i * 1.45
    card(sl, 7.2, y, 5.55, 1.25, stripe=[TEAL, BLUE, AMBER][i])
    text(sl, 7.5, y + 0.15, 5.1, 0.3, h, size=13, color=NAVY, bold=True)
    text(sl, 7.5, y + 0.52, 5.1, 0.7, d, size=11, color=TEXT)
note(sl, "profile = α · explicit + (1 − α) · implicit — both live in the same 28-dimension space.")

# =========================================================================== 10
sl = content_slide("Human-in-the-loop", "The system recommends — the showroom team acts")
text(sl, 0.8, 1.6, 3, 0.3, "SYSTEM", size=10, color=TEAL, bold=True)
text(sl, 7.3, 1.6, 3, 0.3, "HUMAN", size=10, color=TEAL, bold=True)
box(sl, 0.8, 1.95, 5.0, 2.9, fill=WHITE, line=BORDER)
text(sl, 1.15, 2.2, 4.4, 0.4, "DriveMatch recommendation", size=16, color=NAVY, bold=True)
text(sl, 1.15, 2.85, 4.4, 1.8, ["Ranked shortlist with match %", "Reasons and warnings", "Compare up to 3 cars side-by-side",
                                "Saved customer profiles"], size=13, color=TEAL, bold=True, spacing=4)
arrow(sl, 5.95, 3.4, 7.15, 3.4)
box(sl, 7.3, 1.95, 5.2, 2.9, fill=GREEN_BG, line=BORDER)
text(sl, 7.65, 2.2, 4.6, 0.4, "Sales officer action", size=16, color=NAVY, bold=True)
text(sl, 7.65, 2.85, 4.6, 1.8, ["Book test drive (date, slot, route)", "Assign sales officer",
                                "Mark test drive taken", "Track leads to purchase"],
     size=13, color=GREEN, bold=True, spacing=4)
text(sl, 0.8, 5.25, 11.7, 0.8, "Every action — click, save, compare, booking, 👍/👎 feedback — is logged with its "
     "recommendation ID and position, so the team can measure which recommendations actually led to test drives.",
     size=13, color=NAVY, bold=True, align=PP_ALIGN.CENTER)

# =========================================================================== 11
sl = content_slide("Client-ready experience", "Built for a showroom sales officer, not a developer")
tabs = ["Toyota AI Recommender", "Showroom Leads", "Test Drive Fleet", "Drive Calendar", "Dealership Analytics"]
for i, t in enumerate(tabs):
    pill(sl, 0.6 + i * 2.48, 1.55, 2.3, 0.36, t, fill=TEAL if i == 0 else BORDER,
         color=WHITE if i == 0 else NAVY, size=9)
feats = [("Quick profiles first", "Saved customer profiles (name, phone, enquiry date, budget, needs) reload a "
          "walk-in's preferences in one click.", TEAL),
         ("Detail on demand", "Match %, reasons, warnings and specs on each card; compare view for up to 3 cars.", BLUE),
         ("Conversion is prominent", "“Schedule Drive” on every card feeds the leads inbox and drive calendar.", GREEN)]
for i, (h, d, c) in enumerate(feats):
    y = 2.2 + i * 1.4
    card(sl, 0.6, y, 4.6, 1.22, stripe=c)
    text(sl, 0.9, y + 0.12, 4.2, 0.3, h, size=13, color=NAVY, bold=True)
    text(sl, 0.9, y + 0.48, 4.2, 0.72, d, size=10.5, color=TEXT)
picture(sl, PROJ / "dashboard_full.png", 5.55, 2.2, h=4.1)
note(sl, "Toyota-branded UI with real vehicle photos · JWT login · no front-end build step.")

# =========================================================================== KEY FEATURES
from pptx.enum.dml import MSO_LINE


def shot(sl, x, y, w, h, caption):
    b = box(sl, x, y, w, h, fill=WHITE, line=MUTED, lw=1.25)
    b.line.dash_style = MSO_LINE.DASH
    b.name = "Screenshot placeholder"
    text(sl, x, y + h / 2 - 0.45, w, 0.4, "Insert screenshot here", size=14, color=MUTED, bold=True,
         align=PP_ALIGN.CENTER)
    text(sl, x + 0.3, y + h / 2 + 0.0, w - 0.6, 0.6, caption, size=11, color=MUTED, italic=True,
         align=PP_ALIGN.CENTER)


def feature_slide(kicker, title, points, why, shots, accent=TEAL):
    """points: list of (heading, detail). shots: list of captions (1 or 2)."""
    sl = content_slide(kicker, title)
    for i, (h, d) in enumerate(points):
        y = 1.6 + i * 1.08
        card(sl, 0.6, y, 4.5, 0.92, stripe=accent)
        text(sl, 0.85, y + 0.1, 4.1, 0.3, h, size=12.5, color=NAVY, bold=True)
        text(sl, 0.85, y + 0.42, 4.1, 0.5, d, size=10.5, color=TEXT)
    yw = 1.6 + len(points) * 1.08 + 0.05
    text(sl, 0.6, yw, 4.5, 0.3, "Why it matters", size=10, color=TEAL, bold=True)
    text(sl, 0.6, yw + 0.3, 4.5, 0.8, why, size=11.5, color=NAVY, bold=True)
    if len(shots) == 1:
        shot(sl, 5.45, 1.6, 7.3, 4.95, shots[0])
    else:
        shot(sl, 5.45, 1.6, 7.3, 2.35, shots[0])
        shot(sl, 5.45, 4.2, 7.3, 2.35, shots[1])
    return sl


# ---- overview -------------------------------------------------------------
sl = content_slide("Key features", "Eight capabilities cover the full showroom journey")
feats = [("01", "Secure login", "JWT sign-in for the dealership team"),
         ("02", "AI Recommender", "Criteria form → ranked, explained matches"),
         ("03", "Natural-language search", "“automatic SUV under 15 lakh with sunroof”"),
         ("04", "Customer profiles", "Save walk-ins with phone & enquiry date"),
         ("05", "Compare", "Up to 3 cars side-by-side"),
         ("06", "Schedule test drive", "Licence check, route, date and slot"),
         ("07", "Leads, fleet & calendar", "Track bookings, officers and drive schedule"),
         ("08", "Dealership analytics", "CTR, test-drive rate, conversion, CSAT")]
for i, (n, h, d) in enumerate(feats):
    x = 0.6 + (i % 4) * 3.1
    y = 1.65 + (i // 4) * 2.35
    card(sl, x, y, 2.85, 2.05, fill=PANEL if i in (1, 2) else WHITE)
    box(sl, x + 0.25, y + 0.25, 0.55, 0.55, fill=TEAL if i % 2 == 0 else NAVY, line=None, shape=MSO_SHAPE.OVAL)
    text(sl, x + 0.25, y + 0.25, 0.55, 0.55, n, size=12, color=WHITE, bold=True, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE)
    text(sl, x + 0.25, y + 0.95, 2.4, 0.35, h, size=13, color=NAVY, bold=True)
    text(sl, x + 0.25, y + 1.33, 2.4, 0.65, d, size=10.5, color=TEXT)
note(sl, "One slide per feature follows — each with space for a live screenshot from the app.")

# ---- feature slides -------------------------------------------------------
feature_slide("Feature 1 · Secure login & AI Recommender",
              "Sign in, enter criteria, get ranked Toyota matches",
              [("JWT login", "Only the dealership team can open the tool; sessions expire after 8 hours."),
               ("Customer Criteria panel", "Budget, fuel, body type, transmission, seats, must-have features, priorities."),
               ("Optimal Vehicles list", "Match %, reasons, warnings, price, photo and Top Match badge per car."),
               ("Strict / flexible filters", "Officer chooses whether fuel and transmission are hard limits.")],
              "A walk-in's needs become a ranked shortlist in seconds.",
              ["Login page (Toyota logo + sign-in form)", "Toyota AI Recommender — Customer Criteria + Optimal Vehicles"])

feature_slide("Feature 2 · Natural-language search",
              "Type what the customer says — DriveMatch fills the form",
              [("Free-text box", "“diesel sedan 10–15 lakh family car” or “electric hatchback with ADAS”."),
               ("Parsed into tags", "Budget, body type, fuel, transmission and features shown as chips."),
               ("Same ranking engine", "Search feeds the identical 28-dimension scoring as the form.")],
              "No dropdown hunting while the customer is talking.",
              ["Search bar with typed query, the parsed tags and results"], accent=BLUE)

feature_slide("Feature 3 · Customer profiles",
              "Save a walk-in once, reload their needs in one click",
              [("Add Customer Profile", "Name, phone number, enquiry date, budget, fuel, body, seats, features."),
               ("Quick Profile Selector", "Saved profiles appear as buttons above the criteria panel."),
               ("Profile detail popup", "Click a name to see every saved field; × deletes a profile.")],
              "Repeat visits and follow-up calls start from what the customer already told us.",
              ["Add Customer Profile modal", "Quick Profile Selector bar / profile detail popup"])

feature_slide("Feature 4 · Compare",
              "Put up to three shortlisted cars side-by-side",
              [("⇄ Compare on every card", "Officer adds 2–3 cars from the recommendation list."),
               ("Side-by-side grid", "Price, match %, fuel, transmission, power, seats, boot, safety, features."),
               ("Logged as intent", "Each compare counts 3× in the customer's implicit profile.")],
              "Helps the customer decide between close options without leaving the screen.",
              ["Compare modal with 2–3 vehicles side-by-side"], accent=AMBER)

feature_slide("Feature 5 · Schedule test drive",
              "Turn a match into a booked test drive",
              [("Schedule Drive button", "Available on every recommended vehicle card."),
               ("Booking form", "Customer details, date and time slot, licence-scan check."),
               ("Route selection", "Officer picks the test-drive route before confirming."),
               ("Instant lead", "Booking appears in Showroom Leads with car photo and price.")],
              "The recommendation's real goal — a test drive — is one click away.",
              ["Schedule Test Drive form (licence scan + route selection)"], accent=GREEN)

feature_slide("Feature 6 · Leads, fleet & calendar",
              "Follow every booking from lead to completed drive",
              [("Showroom Leads inbox", "All bookings with vehicle thumbnail, price and customer."),
               ("Assign & close", "Assign a sales officer and mark the test drive as taken (Done)."),
               ("Test Drive Fleet", "Fleet totals, booked cars and catalogue highlights by fuel."),
               ("Drive Calendar", "Day-by-day test-drive schedule for the showroom.")],
              "Nothing booked through DriveMatch gets lost between shifts.",
              ["Showroom Leads — Test Drive Leads & Bookings table", "Test Drive Fleet / Drive Calendar"], accent=BLUE)

feature_slide("Feature 7 · Dealership analytics",
              "Measure whether recommendations actually sell cars",
              [("KPI tiles", "Recommendation CTR, test-drive rate, lead conversion, CSAT."),
               ("Lead-to-sale funnel", "Impressions → clicks → test drives → purchases."),
               ("CTR by position", "Shows ranking quality and position bias across ranks 1–10."),
               ("👍 / 👎 feedback", "Customer satisfaction captured on every result card.")],
              "Management sees the funnel, not just page views — and can A/B test changes.",
              ["Dealership Analytics — KPI tiles, conversion funnel, CTR by position"], accent=AMBER)

# =========================================================================== 12
sl = content_slide("Offline evaluation", "Content-based ranking beats simple baselines by 2–4×")
cd = CategoryChartData()
cd.categories = ["Precision@5", "Recall@10", "NDCG@10"]
cd.add_series("DriveMatch (content-based)", (0.649, 0.866, 0.814))
cd.add_series("Closest price in budget", (0.296, 0.527, 0.427))
cd.add_series("Random within budget", (0.130, 0.248, 0.193))
gf = sl.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.55), Inches(7.6), Inches(4.7), cd)
ch = gf.chart
ch.has_title = True
ch.chart_title.text_frame.text = "Ranking quality on 499 synthetic users (higher is better)"
tp = ch.chart_title.text_frame.paragraphs[0].runs[0].font
tp.size, tp.bold, tp.color.rgb, tp.name = Pt(12), True, NAVY, FONT
ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False
ch.legend.font.size = Pt(10); ch.legend.font.color.rgb = TEXT; ch.legend.font.name = FONT
pl = ch.plots[0]; pl.gap_width = 60; pl.overlap = -10
pl.has_data_labels = True
dl = pl.data_labels; dl.position = XL_LABEL_POSITION.OUTSIDE_END; dl.number_format = "0.00"
dl.number_format_is_linked = False
dl.font.size, dl.font.color.rgb, dl.font.name = Pt(10), NAVY, FONT
for ser, c in zip(pl.series, (TEAL, AMBER, BORDER)):
    ser.format.fill.solid(); ser.format.fill.fore_color.rgb = c
va = ch.value_axis; va.tick_label_position = XL_TICK_LABEL_POSITION.NONE; va.format.line.fill.background(); va.has_major_gridlines = False; va.maximum_scale = 1.0; va.minimum_scale = 0
ca = ch.category_axis; ca.tick_labels.font.size = Pt(10); ca.tick_labels.font.color.rgb = TEXT
ca.tick_labels.font.name = FONT; ca.format.line.color.rgb = BORDER
card(sl, 8.6, 1.6, 4.15, 4.6, fill=WHITE)
text(sl, 8.9, 1.8, 3.7, 0.3, "How the test works", size=13, color=NAVY, bold=True)
text(sl, 8.9, 2.25, 3.65, 3.9,
     ["Synthetic users get hidden “true” preferences.",
      "The recommender only sees a noisy, incomplete version — like a real customer.",
      "Ground truth = top 5 cars by hidden utility within budget.",
      "100% catalog coverage for every system.",
      [("Command: ", {"bold": True}), ("python -m scripts.evaluate --users 500", {})]],
     size=11, color=TEXT, spacing=8)
note(sl, "Synthetic results prove the pipeline works, not real-world quality. Real logs → time-split evaluation next.")

# =========================================================================== 13
sl = content_slide("Quality", "Built commit-by-commit and protected by automated tests")
stats = [("25", "automated tests passing", TEAL), ("16", "REST API endpoints", NAVY),
         ("27", "git commits", AMBER), ("80", "catalog variants", TEAL)]
for i, (n, l, c) in enumerate(stats):
    x = 0.6 + i * 3.1
    text(sl, x, 1.75, 2.9, 0.9, n, size=48, color=c, bold=True, align=PP_ALIGN.CENTER)
    text(sl, x, 2.7, 2.9, 0.3, l, size=12, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
checks = ["✓  Recommender unit tests", "✓  Budget / seat hard filters", "✓  API + Pydantic schemas",
          "✓  Event logging & metrics", "✓  Offline eval vs baselines", "✓  Browser UI verification"]
for i, c in enumerate(checks):
    x = 1.35 + (i % 3) * 3.75
    y = 3.75 + (i // 3) * 0.65
    pill(sl, x, y, 3.3, 0.45, c, fill=GREEN_BG, color=GREEN, size=10.5)
text(sl, 0.6, 5.35, 12.1, 0.6, "Every ranking change is gated by pytest and a before/after offline evaluation run.",
     size=14, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
note(sl, "No test-coverage percentage is claimed because coverage was not measured.")

# =========================================================================== 14
sl = content_slide("Honest boundaries", "What is prototype scope — and what comes next")
text(sl, 0.6, 1.55, 5.5, 0.3, "CURRENT LIMITATIONS", size=11, color=RED, bold=True)
text(sl, 6.95, 1.55, 5.5, 0.3, "FUTURE ROADMAP", size=11, color=TEAL, bold=True)
lim = ["Illustrative catalog: prices & specs approximate, not on-road",
       "Offline evaluation uses synthetic users only",
       "Rule-based NL parser, not an LLM",
       "Single-admin login; no role-based access",
       "No CRM link — purchases are not yet fed back",
       "Content-based only; no collaborative filtering yet"]
road = ["Verified catalog with city-wise on-road prices",
        "Time-split evaluation on real logs + online A/B tests",
        "LLM query parsing and fact-grounded LLM explanations",
        "Customer accounts with consent; dealer roles",
        "CRM/DMS integration for purchase events",
        "Hybrid recommender, then learning-to-rank (LambdaMART)"]
for i, (a, b) in enumerate(zip(lim, road)):
    y = 2.0 + i * 0.68
    card(sl, 0.6, y, 5.9, 0.55, fill=WHITE)
    text(sl, 0.8, y, 5.6, 0.55, a, size=11.5, color=TEXT, anchor=MSO_ANCHOR.MIDDLE)
    arrow(sl, 6.55, y + 0.27, 6.9, y + 0.27)
    card(sl, 6.95, y, 5.8, 0.55, fill=PANEL)
    text(sl, 7.15, y, 5.5, 0.55, b, size=11.5, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)

# =========================================================================== 15
sl = content_slide("Why it matters", "Success is measured in test drives and sales, not clicks alone")
vals = [("Recommendation CTR", "Clicks ÷ impressions — are results relevant enough to engage?", TEAL),
        ("Test-drive rate", "Customers who book ≥1 test drive — the strongest intent signal.", BLUE),
        ("Lead conversion", "Purchases ÷ test drives — did recommendations produce real sales?", AMBER),
        ("CSAT", "👍 ÷ all feedback — perceived quality of the shortlist.", TEAL),
        ("CTR by position", "Click rate at rank 1…10 — ranking quality and position bias.", BLUE),
        ("A/B-ready", "Every tunable number lives in one config file; experiments change only that.", AMBER)]
for i, (h, d, c) in enumerate(vals):
    x = 0.6 + (i % 3) * 4.1
    y = 1.6 + (i // 3) * 2.05
    card(sl, x, y, 3.85, 1.8, stripe=c)
    text(sl, x + 0.3, y + 0.2, 3.4, 0.35, h, size=13, color=NAVY, bold=True)
    text(sl, x + 0.3, y + 0.65, 3.4, 1.05, d, size=11, color=TEXT)
note(sl, "All five metrics are computed live by /api/metrics and shown on the Dealership Analytics tab. No ROI figure is claimed.")

# =========================================================================== 16
N[0] += 1
sl = prs.slides.add_slide(BLANK)
sl.background.fill.solid(); sl.background.fill.fore_color.rgb = NAVY
text(sl, 0.9, 0.85, 8, 0.6, "DriveMatch", size=30, color=WHITE, bold=True)
text(sl, 0.9, 1.9, 10.5, 1.2, ["From guessing in the showroom", "to a ranked, explained shortlist in seconds."],
     size=26, color=WHITE, bold=True)
box(sl, 0.9, 3.35, 2.8, 0.04, fill=TEAL, line=None)
text(sl, 0.9, 3.75, 11.5, 0.4, "28-dim feature vectors  ·  Cosine + budget fit  ·  MMR diversity  ·  "
     "Explanations with warnings  ·  Behaviour learning  ·  Test-drive funnel", size=13, color=BORDER)
text(sl, 0.9, 4.75, 11.5, 0.5, "DriveMatch recommends and explains. The customer and sales officer decide.",
     size=18, color=WHITE, bold=True)
text(sl, 0.9, 5.85, 4, 0.5, "Thank you", size=20, color=TEAL, bold=True)
text(sl, 8.3, 6.05, 4.2, 0.3, FOOTER, size=9, color=BORDER, align=PP_ALIGN.RIGHT)

# =========================================================================== LAST: WHAT / HOW / IMPACT
sl = content_slide("My contribution", "What I did, how I did it, and the impact it created")
cols = [
    ("1", "WHAT I DID", TEAL, WHITE, [
        "Built DriveMatch end-to-end: an AI vehicle recommender for a Toyota showroom",
        "Created an 80-variant Toyota catalog (13 models, 5 fuels, 6 body types)",
        "Added NL search, customer profiles, compare, test-drive booking",
        "Built leads inbox, fleet, drive calendar and analytics dashboard",
        "Added secure login and deployed the app on Vercel",
    ]),
    ("2", "HOW I DID IT", BLUE, PANEL, [
        "Content-based filtering: 28-dim weighted vectors + cosine similarity",
        "Score = 70% similarity + 25% budget fit + 5% popularity; MMR for variety",
        "Explanations from per-feature cosine contributions — data-backed only",
        "Python · FastAPI · pandas · NumPy · SQLite event log · vanilla JS UI",
        "Built iteratively with Claude Code; pytest + offline eval on every change",
    ]),
    ("3", "IMPACT", AMBER, AMBER_BG, [
        "2.2× the precision of a closest-price baseline (P@5 0.65 vs 0.30)",
        "5× better than random picks; NDCG@10 of 0.81",
        "Shortlist in seconds instead of searching 80 variants from memory",
        "Every match explained — reasons plus honest warnings",
        "Full funnel tracked: CTR → test drive → lead conversion → CSAT",
    ]),
]
for i, (n, head, c, fill, lines) in enumerate(cols):
    x = 0.6 + i * 4.1
    box(sl, x, 1.55, 3.85, 4.45, fill=fill, line=BORDER)
    box(sl, x + 0.25, 1.75, 0.5, 0.5, fill=c, line=None, shape=MSO_SHAPE.OVAL)
    text(sl, x + 0.25, 1.75, 0.5, 0.5, n, size=14, color=WHITE, bold=True,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(sl, x + 0.9, 1.75, 2.8, 0.5, head, size=15, color=NAVY, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    for j, ln in enumerate(lines):
        y = 2.5 + j * 0.69
        box(sl, x + 0.25, y + 0.09, 0.1, 0.1, fill=c, line=None, shape=MSO_SHAPE.OVAL)
        text(sl, x + 0.48, y, 3.2, 0.66, ln, size=10.5, color=TEXT)
stats = [("80", "vehicle variants"), ("8", "app features"), ("25", "tests passing"),
         ("27", "commits"), ("Live", "on Vercel")]
for i, (n, l) in enumerate(stats):
    x = 0.6 + i * 2.48
    text(sl, x, 6.08, 2.4, 0.5, [[(n + "  ", {"size": 20, "color": TEAL, "bold": True}),
                                  (l, {"size": 11, "color": NAVY, "bold": True})]], anchor=MSO_ANCHOR.MIDDLE)
note(sl, "Impact figures are from offline evaluation on 499 synthetic users; real sales impact needs live A/B data.")

prs.save(OUT)
print("saved", OUT)
