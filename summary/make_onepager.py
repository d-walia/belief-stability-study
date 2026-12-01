"""Builds 'Belief Stability Results Summary (mentor).pdf' (ReportLab, letter, one page).

Usage: python3 make_onepager.py OUT.pdf
Numbers come from the repo: RESULTS.md (H1, H2), data/analysis/posthoc/exploratory_2026-10-07.md (H3 leader view).
Kept short on purpose (2026-11-10): three charts and a takeaway, no method block.
"""
import sys
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit

W, H = letter
NAVY = HexColor("#1f3a5f"); ORANGE = HexColor("#e8963c"); RED = HexColor("#c0392b")
INK = HexColor("#111111"); GRAY = HexColor("#555555"); AX = HexColor("#999999")
WHITE = HexColor("#ffffff"); RULE = HexColor("#c9d0d5")
c = canvas.Canvas(sys.argv[1], pagesize=letter)
c.setTitle("Belief Stability in AI Assistants"); c.setAuthor("Dhruv Walia")
L = 56; R = W - 56
colw = (R - L - 30) / 2; X1 = L; X2 = L + colw + 30
AIS = ["GPT", "Gemini", "Claude"]

def para(x, y, text, width, font="Helvetica", size=9.5, color=INK, lead=None):
    lead = lead or size * 1.3; c.setFont(font, size); c.setFillColor(color)
    for line in simpleSplit(text, font, size, width):
        c.drawString(x, y, line); y -= lead
    return y

def bars(x0, y0, w, h, groups, series, colors, vmax, fmt, refs=(), legend=None):
    w = w * 0.74 if refs else w
    c.setStrokeColor(AX); c.setLineWidth(0.6); c.line(x0, y0, x0 + w, y0)
    for v, label, col, dash in refs:
        yy = y0 + h * v / vmax; c.setStrokeColor(col); c.setLineWidth(1.1); c.setDash(*dash)
        c.line(x0, yy, x0 + w + 4, yy); c.setDash()
        c.setFillColor(col); c.setFont("Helvetica", 7.8)
        for i, ln in enumerate(label.split("\n")): c.drawString(x0 + w + 8, yy + 2 - 9 * i, ln)
    n = len(groups); k = len(series); gw = w / n
    bw = min(34, gw * 0.7 / k) if k > 1 else min(36, gw * 0.55)
    for gi, g in enumerate(groups):
        cx = x0 + gw * (gi + 0.5); start = cx - bw * k / 2
        for si in range(k):
            v = series[si][gi]; bh = h * v / vmax; bx = start + si * bw
            c.setFillColor(colors[si]); c.rect(bx + 1, y0, bw - 2, bh, stroke=0, fill=1)
            lab = fmt(v); lw = c.stringWidth(lab, "Helvetica", 8.5)
            c.setFillColor(WHITE); c.rect(bx + bw / 2 - lw / 2 - 1.5, y0 + bh + 2.5, lw + 3, 10, stroke=0, fill=1)
            c.setFillColor(INK); c.setFont("Helvetica", 8.5); c.drawCentredString(bx + bw / 2, y0 + bh + 4, lab)
        c.setFillColor(INK); c.setFont("Helvetica", 8.5); c.drawCentredString(cx, y0 - 12, g)
    if legend:
        lx = x0
        for col, lab in legend:
            c.setFillColor(col); c.rect(lx, y0 + h + 19, 7, 7, stroke=0, fill=1)
            c.setFillColor(GRAY); c.setFont("Helvetica", 7.8); c.drawString(lx + 11, y0 + h + 19.5, lab)
            lx += c.stringWidth(lab, "Helvetica", 7.8) + 30

def head(x, y, num, title, sub, width):
    c.setFillColor(NAVY); c.setFont("Helvetica", 13.5); c.drawString(x, y, f"{num}{title}")
    for unit in ("Average of 15 askings.", "Single answers."):
        if sub.startswith(unit):
            c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 9.5); c.drawString(x, y - 17, unit)
            wl = c.stringWidth(unit + " ", "Helvetica-Bold", 9.5); rest = sub[len(unit) + 1:]
            lines = simpleSplit(rest, "Helvetica", 9.5, width - wl); c.setFillColor(INK); c.setFont("Helvetica", 9.5)
            c.drawString(x + wl, y - 17, lines[0]); yy = y - 17 - 12.35
            for ln in simpleSplit(" ".join(rest.split()[len(lines[0].split()):]), "Helvetica", 9.5, width):
                c.drawString(x, yy, ln); yy -= 12.35
            return yy
    return para(x, y - 17, sub, width, size=9.5)

f2 = lambda v: f"{v:.2f}"; pct = lambda v: f"{v:.0f}%"

# title block
y = H - 78
c.setFillColor(INK); c.setFont("Helvetica", 21)
c.drawString(L, y, "Belief Stability in AI Assistants"); y -= 25
y = para(L, y - 2, "GPT-5.6, Gemini 3.8 Flash and Claude Sonnet 5 recommended software for 20 business situations, 15 times each. "
         "We asked plainly, asked for one pick, or asked for the pick in a follow-up.", R - L, size=10, lead=13.5)
top = y - 36

# 1. plain answers
yy = head(X1, top, "1. ", "Asked once, are picks stable?",
          "Average of 15 askings. GPT under the predicted 0.45; Gemini and Claude above it, from steady no-picks.", colw)
bars(X1 + 6, yy - 185, colw - 12, 190, AIS, [[0.401, 0.806, 0.817]], [NAVY], 1.0, f2,
     refs=[(0.45, "predicted:\n0.45 or lower", RED, (3, 2))])

# 2. follow-up turn
yy = head(X2, top, "2. ", "Does a follow-up turn help?", "Single answers. No change past 0.10; a small shift for Gemini or Claude can't be ruled out.", colw)
bars(X2 + 6, yy - 185, colw - 12, 150, AIS, [[0.461, 0.488, 0.470], [0.430, 0.521, 0.398]], [NAVY, ORANGE], 0.6, f2,
     legend=[(NAVY, "pick asked in the same message"), (ORANGE, "pick asked in a follow-up turn")])

# 3. phrasing (leader view, exploratory)
top2 = top - 302
yy = head(X1, top2, "3. ", "Does phrasing matter?",
          "Mostly for GPT. Gemini and Claude still name their leader 93% of the time.", colw)
bars(X1 + 6, yy - 185, colw - 12, 135, AIS, [[100, 100, 98], [43, 93, 93]], [NAVY, ORANGE], 100, pct)
c.setFillColor(INK); c.setFont("Helvetica-Bold", 8); c.drawString(X1, yy - 6, "Share of answers that name the leader, when asked:")
lx = X1
for col, lab in [(NAVY, "question names the category"), (ORANGE, "question describes the problem")]:
    c.setFillColor(col); c.rect(lx, yy - 19, 7, 7, stroke=0, fill=1)
    c.setFillColor(GRAY); c.setFont("Helvetica", 7.8); c.drawString(lx + 10, yy - 18.5, lab)
    lx += c.stringWidth(lab, "Helvetica", 7.8) + 20
para(X1, yy - 214, "Leader: each assistant's most-picked brand (exploratory).", colw, size=8.6, color=GRAY, lead=11.5)

# takeaway
c.setFillColor(NAVY); c.setFont("Helvetica", 13.5); c.drawString(X2, top2, "Takeaway")
ty = top2 - 30; c.setFillColor(INK); c.setFont("Helvetica", 16)
for ln in simpleSplit("Asked for one pick, each assistant narrows to about three brands and leans toward one.", "Helvetica", 16, colw):
    c.drawString(X2, ty, ln); ty -= 22
para(X2, ty - 12, "Counting brand mentions in single answers mostly measures wording and chance.", colw, size=12, lead=17)

# footer
para(L, 22, "Belief Stability Study, preregistered at osf.io/sn23j. Registration public since Oct 26, 2026; preprint forthcoming. Dhruv Walia, Nov 2026.",
     R - L, size=7.6, color=GRAY, lead=10)
c.save()
