import re
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image
from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

rl_config.useA85 = 0
import os
import sys

import pypdfium2 as pdf

g = Path(sys.argv[1])
font_path = Path(os.environ.get("ELECTROBOT_FONTS", "/System/Library/Fonts/Supplemental"))
for face, file in [("A", "Arial"), ("B", "Arial Bold")]:
    fm.registerFont(TTFont(face, str(font_path / (file + ".ttf"))))
fm.registerFontFamily("A", normal="A", bold="B")
W, H = A4
M = 36
B = W - 2 * M
name = "Electrobot-rack-setup.pdf"
c = canvas.Canvas(str(g / name), pagesize=A4, pageCompression=1)
c.setTitle("Electrobot | Setting up modular racks")
c.setAuthor("Electrobot")
ink = "#123446"
muted = "#456472"
teal = "#006D65"
gold = "#9B491C"
light = "#E6F4F1"
edge = "#C8D9DF"
url = "https://github.com/aalto-ema/electrobot"
md = [
    "# Electrobot · Setting up modular racks",
    "[Print the eight-page guide](Electrobot-rack-setup.pdf) · [First-run tutorial](FIRST_RUN.md)",
]
imgs = []


def text(x, y, t, size=11, face="A", col=ink, right=False):
    c.setFillColor(HexColor(col))
    c.setFont(face, size)
    (c.drawRightString if right else c.drawString)(x, H - y, t)


def rect(x, y, w, h, fill=None, border=None, r=0):
    c.setLineWidth(0.65)
    if fill:
        c.setFillColor(HexColor(fill))
    if border:
        c.setStrokeColor(HexColor(border))
    c.roundRect(x, H - y - h, w, h, r, fill=int(bool(fill)), stroke=int(bool(border)))


def par(t, x, y, width, size=11.2, lead=15, col=ink):
    t = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", escape(t))
    st = ParagraphStyle("text", fontName="A", fontSize=size, leading=lead, textColor=HexColor(col))
    f = Paragraph(t, st)
    _, h = f.wrap(width, 700)
    f.drawOn(c, x, H - y - h)
    return y + h


def page(n, title, desc):
    global y, colour
    colour = teal if n < 6 else gold
    md.extend([f"## {n}. {title}", desc])
    c.bookmarkPage("page" + str(n))
    c.addOutlineEntry(title, "page" + str(n))
    text(M, 34, "electrobot", 16, "B", ink)
    text(
        W - M,
        34,
        ("RACK LAYOUT    /    SIMULATION" if n < 6 else "RACK LAYOUT    /    VERIFICATION")
        + f"      {n:02d} / 08",
        9,
        "B",
        colour,
        True,
    )
    rect(M, 44, B, 1.5, edge)
    rect(M, 44, B * n / 8, 1.5, colour)
    text(M, 79, title, 24, "B")
    y = par(desc, M, 90, B, 11.4, 15.2, muted) + 13
    rect(M, 803, B, 0.7, edge)
    text(
        M,
        821,
        "ELECTROBOT     /     RACK SETUP                                      13 DEC 2026     •     WORKFLOW",
        8,
        "B",
        muted,
    )
    text(W - M, 821, "Dimensions in mm     /     A4", 8.5, "B", colour, True)
    c.linkURL(url, (M, H - 830, M + 287, H - 805), relative=0)


def end():
    print("Content bottom", round(y))
    c.showPage()


def step(t, s, space=11):
    global y
    md.append("**" + t + "**\n\n" + s)
    text(M, y + 11, t, 12.3, "B", colour)
    y = par(s, M, y + 16, B) + space


def para(s):
    global y
    md.append(s)
    y = par(s, M, y, B) + 10


def note(t, s):
    global y
    md.append("> **" + t + "**  \n> " + s)
    rect(M, y, B, 55, "#ECF6F4" if colour == teal else "#FFF1E7", None, 5)
    rect(M, y, 3, 55, colour)
    text(M + 12, y + 15, t, 10.6, "B", colour)
    bot = par(s, M + 12, y + 20, B - 23, 10.4, 13.4)
    if bot > y + 54:
        print("LONG NOTE", t)
    y += 63


def table(rows, widths):
    global y
    md.append(
        "\n".join(
            ["| " + " | ".join(rows[0]) + " |", "| " + " | ".join("---" for _ in widths) + " |"]
            + ["| " + " | ".join(row) + " |" for row in rows[1:]]
        )
    )
    for j, row in enumerate(rows):
        rect(M, y, B, 21, ink if not j else "#EDF4F6" if j % 2 else "#F6F9FA")
        x = M
        for t, ww in zip(row, widths):
            if fm.stringWidth(t, "B", 10) > ww - 9:
                print("LONG CELL", t)
            text(x + 7, y + 14, t, 10.1, "B" if j == 0 else "A", "#FFFFFF" if j == 0 else ink)
            x += ww
        y += 21
    y += 10


def shot(pic, alt, width=None, marks=(), x=None, top=None):
    global y
    md.append(f"![{alt}](rack-setup/{pic}.png)")
    imgs.append(pic)
    path = g / "details" / (pic + ".png")
    w, h = Image.open(path).size
    scale = (width or B) / w
    xx = x if x != None else (W - scale * w) / 2
    yy = top or y
    c.drawImage(str(path), xx, H - yy - scale * h, scale * w, scale * h)
    rect(xx, yy, scale * w, scale * h, None, edge, 2)
    for n, a, b, d, e in marks:
        left = xx + a * scale
        upper = yy + b * scale
        rect(left, upper, d * scale, e * scale, None, "#D06013", 2)
        cx = left
        cy = upper
        c.setFillColor(HexColor("#A3450D"))
        c.circle(cx, H - cy, 7.3, fill=1, stroke=0)
        text(cx - 2.6, cy + 3, str(n), 9, "B", "#FFFFFF")
    if top is None:
        y += h * scale + 13


def side(pic, alt, width, marks, steps):
    global y
    a = y
    shot(pic, alt, width, marks, M, a)
    w, h = Image.open(g / "details" / (pic + ".png")).size
    for t, s in steps:
        md.append("**" + t + "**\n\n" + s)
        xx = M + width + 17
        text(xx, y + 11, t, 11.7, "B", colour)
        y = par(s, xx, y + 17, B - width - 17, 10.9, 14.4) + 13
    y = max(y, a + h / w * width + 13)


def code(lines):
    global y
    md.append("```powershell\n" + "\n".join(lines) + "\n```")
    rect(M, y, B, 14 + 14 * len(lines), "#EDF4F6", None, 3)
    for i, t in enumerate(lines):
        text(M + 10, y + 16 + i * 14, t, 10, "Courier")
    y += 24 + 14 * len(lines)


def link(t, path):
    global y
    text(M, y + 11, t, 10.6, "B", teal)
    c.linkURL(path, (M, H - y - 15, W - M, H - y + 2))
    y += 23


def drawdeck():
    global c
    original = c
    c = canvas.Canvas(str(g / "diagram.pdf"), pagesize=(W, 240))
    c.translate(0, 240 - H)

    def line(x, y, a, b, col=muted, d=1):
        c.setLineWidth(d)
        c.setStrokeColor(HexColor(col))
        c.line(x, H - y, a, H - b)

    def arrow(x, y, v):
        line(x, y, x - 3, y - v * 5, teal, 1.3)
        line(x, y, x + 3, y - v * 5, teal, 1.3)

    def dim(a, b, q, r, t):
        line(a, b, q, r)
        if b == r:
            for x in (a, q):
                line(x, b - 4, x, b + 4)
            text((a + q) / 2 - fm.stringWidth(t, "B", 10) / 2, b - 5, t, 10, "B")
        else:
            for i in (b, r):
                line(a - 4, i, a + 4, i)
            text(a - 7, (b + r) / 2 + 4, t, 10, "B", ink, True)

    rect(0, 0, W, 240, "#F5F9FA")
    rect(55, 51, 281.6, 140.8, "#FFFFFF", ink, 3)
    dim(55, 26, 336.6, 26, "176 mm")
    dim(37, 51, 37, 191.8, "88")
    for j in (0, 1):
        v = 1 - 2 * j
        for i in range(4):
            x = 55 + (28 + i * 40) * 1.6
            yy = 153.4 - j * 64
            rect(x - 8, yy if not j else 51, 16, 38.4, light)
            line(x, yy, x, yy + 64 * v, teal, 1.4)
            arrow(x, yy + 64 * v, v)
            c.setFillColor(HexColor(light))
            c.setStrokeColor(HexColor(teal))
            c.circle(x, H - yy, 15.36, fill=1)
            text(x - 7, yy + 4, "A" + str(1 + i + j * 4), 11, "B", teal)
    dim(99.8, 123, 163.8, 123, "40")
    dim(320, 89.4, 320, 153.4, "40")
    line(190, 121.4, 202, 121.4, gold, 1.5)
    line(196, 115.4, 196, 127.4, gold, 1.5)
    text(205, 125, "centre", 10, "B", gold)
    text(365, 29, "Rack A at 0°", 16, "B")
    text(365, 50, "+X right      +Y up", 11, "B", teal)
    for k, (t, s) in enumerate(
        [
            ("Seat centres", "28 from each short end"),
            ("Row centres", "24 from each long edge"),
            ("Outward slide", "40 from the seat centre"),
            ("Rod and slot", "Ø6 rod in a 10 wide opening"),
        ]
    ):
        text(365, 83 + k * 42, t, 11, "B")
        text(365, 98 + k * 42, s, 11, "A", muted)
    c.showPage()
    c.save()
    c = original
    doc = pdf.PdfDocument(g / "diagram.pdf")
    doc[0].render(scale=3).to_pil().save(g / "details/module.png")


drawdeck()
page(
    1,
    "How many racks do you need?",
    "Each rectangular rack holds eight electrodes. Set the number of racks bolted to the plate in Settings. Choose which electrodes to run separately in Experiment.",
)
step(
    "1    Protect your lab settings",
    "Copy **settings.json** to a named backup before experimenting. Choose **Simulation** at the top right. Loading a file keeps the active device mode. The examples replace the full configuration, including method and station settings.",
)
step(
    "2    Load a starting layout",
    "Click **Load configuration…** and open the matching JSON file in **profiles/racks**. Each example selects all installed slots for simulation. Before reducing capacity set First rack slot and Electrodes to 1. Open **Platform**, choose **Rack modules** and follow pages 2–5. For a legacy layout, first click **Set up modular platform**.",
)
shot(
    "studio4",
    "Platform editor with four racks, the two stations and the shared height line",
    434,
    [(1, 19, 220, 298, 75), (2, 19, 351, 295, 140), (3, 21, 810, 295, 29)],
)
para(
    "**1** Choose count and frame height. **2** Select a rack and enter its centre and orientation. **3** Check the selected routes. The green arrows show which way each holder leaves its seat."
)
md.append(
    " · ".join(
        f"[{i} rack{'s' if i > 1 else ''} / {i * 8} seats](../profiles/racks/{i}-rack-simulation.json)"
        for i in range(1, 5)
    )
)
for i in range(1, 5):
    x = M + (i - 1) * 131
    rect(x, y, 123, 27, light, None, 4)
    text(x + 10, y + 17, f"{i} rack{'s' if i > 1 else ''}   /   {i * 8} seats", 10.7, "B", teal)
    c.linkURL(
        url + f"/blob/main/profiles/racks/{i}-rack-simulation.json", (x, H - y - 27, x + 123, H - y)
    )
y += 37
note(
    "Practise in Simulation first",
    "Open a profile above and download the raw JSON if needed. Start with one electrode. These examples have only been tested in Simulation.",
)
end()
page(
    2,
    "Measure one rack and its exits",
    "Use the same deck for every module. The app fixes the deck size and seat spacing. Adjust the centre and rotation of each assembled rack, then choose one frame height for the entire plate.",
)
shot(
    "module",
    "Top view of the 176 × 88 mm deck. A1 to A4 slide down, A5 to A8 slide up. The amber cross marks the centre.",
)
step(
    "1    Mark the centre on the plate",
    "At 0°, measure **88 mm** in from the left end and **44 mm** up from the bottom edge. Enter this point as **Centre X** and **Centre Y**. From the centre, columns lie at −60, −20, +20 and +60 mm. Slots 1–4 and 5–8 lie at −20 and +20 mm respectively.",
)
table(
    [
        ["Orientation", "Width × depth", "Slot 1 corner", "Slots 1–4 exit", "Slots 5–8 exit"],
        ["0°", "176 × 88", "Lower left", "Down", "Up"],
        ["90°", "88 × 176", "Lower right", "Right", "Left"],
        ["180°", "176 × 88", "Upper right", "Up", "Down"],
        ["270°", "88 × 176", "Upper left", "Left", "Right"],
    ],
    [92, 110, 110, 106, 105],
)
step(
    "2    Leave both long edges open",
    "The gripper lifts the holder to free its pilot, slides the upright rod out through the slot, then rises to Travel Z. With a **40 mm** slide from the seat centre, the rod finishes **16 mm beyond the deck**. Keep the whole path clear on both sides, including the return.",
)
step(
    "3    Check the space to the next fixture",
    "For an obstruction directly across an exit, allow **more than 30 mm** from the deck edge in this model. That is 16 mm of overhang plus the planner’s 14 mm margin. A 50 mm aisle leaves 20 mm beyond that calculation. Measure the open fingers, wiring and mounting hardware too.",
)
note(
    "Why two modules can sit end to end",
    "The 30 mm gap on page 4 separates the short ends. No rods slide into that gap. Putting the long edges together would block an entire row on each rack.",
)
end()
page(
    3,
    "Set the common height and stations",
    "In Settings → Platform, choose each item under Edit component. Start with the values below in Simulation. At the bench, measure from the same support surface for all fixtures.",
)
side(
    "holder",
    "Holder and exit settings with the 100 mm frame selected",
    145,
    [],
    [
        (
            "1    Holder and exit",
            "Measure **Flange to tip** from the underside of the seated flange to the lowest tip on the longest assembled electrode. Here it is **76 mm**.",
        ),
        (
            "2    Frame height",
            "The deck adds **6 mm**. Allow at least **10 mm** below the tip. With 100 mm frames you have 106 − 76 = **30 mm**. The 80 mm frames give 10 mm but leave the example cell too tall.",
        ),
        (
            "3    Lift and slide",
            "Start with **Unseat lift 15** and **Exit length 40**. Check with an unpowered dummy that the collar and washer clear the deck before the slide. Increasing the slide also increases the aisle you need.",
        ),
    ],
)
table(
    [
        ["Frame", "Seat above plate", "Maximum drop", "95 mm cell", "85 mm rinse"],
        ["80", "86", "76", "9 too tall", "1 mm support"],
        ["100", "106", "96", "11 mm support", "21 mm support"],
    ],
    [76, 123, 124, 99, 101],
)
step(
    "4    Robot base",
    "Use **Centre X 0, Centre Y 0, Plate angle 90°, Width 185, Depth 170, Pedestal 20**. Replace these assumptions with your base footprint and mounting height. Pedestal height changes the drawing. Teach the actual tool Z separately.",
)
step(
    "5    Cell and rinse",
    "Set both **Diameter** fields to **110** for these layouts. Use **Cell → Foot to seat 95** and **Rinse → Foot to rim 85**. Subtract each height from 106 to size the supports. Check that the side view shows +11 and +21 mm. Use the XY centres on page 4 or 5.",
)
step(
    "6    Check the travel height in Calibration",
    "Travel Z must be at least the higher of **rack grip Z + lift** and **the higher station Z + drop + 5**. With all three Z values at −40, the minimum is 41 mm. The examples use 50 mm. Check actual reach at that height.",
)
note(
    "Centre the cell on the working electrode (WE) opening",
    "Include the cap, clamps and offset in the envelope. For a Ø92 mm cap with its WE port 9 mm off centre, 92 + 2 × 9 = 110 mm just covers the cap. Add space for protruding fittings and recheck.",
)
end()
page(
    4,
    "One or two racks in a straight row",
    "In Platform, +X points right and +Y points up. All centres below are plate coordinates in mm, measured from the centre of the base. Enter negative signs exactly as shown.",
)
step(
    "1    Start with eight positions",
    "Choose **1 × 8** and **100 mm frames**. Select **Rack A** and enter the first row. Set **Cell** and **Rinse** using the last two rows. A sits left of the base centreline to leave space for B.",
)
table(
    [
        ["Edit component", "Centre X", "Centre Y", "Orientation", "When to enter"],
        ["Rack A", "−103", "−190", "0°", "Always"],
        ["Rack B", "+103", "−190", "0°", "Two racks only"],
        ["Cell", "+272", "−155", "—", "Both layouts"],
        ["Rinse", "−272", "−155", "—", "Both layouts"],
    ],
    [124, 84, 86, 96, 133],
)
side(
    "plan1",
    "One rack to the left of the centreline with room to add B",
    300,
    [],
    [
        (
            "Eight seats  /  A1–A8",
            "Check that **A1** is bottom left. Its plate XY is (−163, −210). Its exit ends at (−163, −250). The aisle between A and the base measures 61 mm.",
        ),
        (
            "Space used",
            "The modelled fixtures span 654 × 319 mm. Leave additional space for exits, cables and mounting.",
        ),
    ],
)
side(
    "plan2",
    "Two racks end to end with the cell on the right and rinse on the left",
    300,
    [],
    [
        (
            "2    Expand to 16 seats",
            "Choose **2 × 8**. Under **Edit component**, select **Rack B** and enter its row above. Leave A, Cell and Rinse in place.",
        ),
        (
            "Check the gap",
            "Centre spacing is 206 mm. Subtract the 176 mm deck length to get **30 mm** between the short ends. Check B1 is bottom left on B.",
        ),
    ],
)
note(
    "Changing the module count",
    "Lowering the count removes the last racks. Adding them back creates default positions. Record your centres first and check every new rack, even if it appeared in the correct place before.",
)
end()
page(
    5,
    "Three or four racks around the base",
    "For 24 electrodes on an existing four-rack plate, keep all four racks in the model and run slots 1–24. If you have only three physical racks, use the separate U-shaped layout below.",
)
side(
    "plan3",
    "Three modules with A centred in front, B on the left and C on the right",
    312,
    [],
    [
        (
            "Three racks  /  24 seats",
            "Choose **3 × 8**. Move A to the centre, turn B and C to **270°** and move both vessels inward. Slots B1 and C1 sit at the upper left of their decks.",
        ),
        (
            "Allow 488 × 389 mm",
            "This is the fixture span alone. One route point is only 4.8 mm inside the 340 mm maximum radius. Check reach before committing to this layout.",
        ),
    ],
)
table(
    [
        ["Three racks", "A", "B", "C", "Cell", "Rinse"],
        ["Centre X", "0", "−200", "+200", "+170", "−170"],
        ["Centre Y", "−260", "−35", "−35", "−225", "−225"],
        ["Orientation", "0°", "270°", "270°", "—", "—"],
    ],
    [113, 82, 82, 82, 82, 82],
)
side(
    "plan4",
    "Four modules with A and B in front and C and D on the sides",
    312,
    [],
    [
        (
            "Four racks  /  32 seats",
            "Choose **4 × 8**. Keep the two-rack front row and stations from page 4. Set **both** side racks to **90°**. C1 and D1 are now bottom right.",
        ),
        (
            "Allow 654 × 322 mm",
            "The side decks start 68.5 mm from the base sides. Check both the inward and outward slides with a dummy.",
        ),
    ],
)
table(
    [
        ["Four racks", "A", "B", "C", "D", "Cell", "Rinse"],
        ["Centre X", "−103", "+103", "−205", "+205", "+272", "−272"],
        ["Centre Y", "−190", "−190", "0", "0", "−155", "−155"],
        ["Orientation", "0°", "0°", "90°", "90°", "—", "—"],
    ],
    [109, 69, 69, 69, 69, 69, 69],
)
note(
    "Recheck after removing any fixture",
    "The planner can pick a different path through the new space. In simulation, simply removing D from a four-rack layout could send a transfer behind the robot. Recheck the entire route.",
)
end()
page(
    6,
    "Select the right electrodes",
    "Open Experiment → Batch. For consecutive seats, enter First rack slot and the count in Electrodes. For gaps or a custom order, see page 8.",
)
side(
    "batch",
    "Experiment batch set to all 16 positions on a two-rack plate",
    162,
    [],
    [
        (
            "Example  /  test B before running both racks",
            "For B1 alone, enter **First rack slot 9** and **Electrodes 1**. Confirm B1 in the queue. Then try 9 and 8 for all of B. The screenshot shows 1 and 16 for both racks. Name each run so you can trace the samples.",
        )
    ],
)
table(
    [
        ["Rack", "A", "B", "C", "D", "E", "F"],
        ["Slots", "1–8", "9–16", "17–24", "25–32", "33–40", "41–48"],
        ["First slot", "1", "9", "17", "25", "33", "41"],
    ],
    [103, 70, 70, 70, 70, 70, 70],
)
step(
    "What if you need 40 or 48 positions?",
    "You can select **5 × 8** or **6 × 8** in Platform. For an offline comparison, start with page 5’s four-rack layout. Add E at (−103, +190, 0°) and optionally F at (+103, +190, 0°). Select all slots and check the route. **Do not use this rear row for hardware.**",
)
side(
    "plan6",
    "Rejected six-rack example with E and F behind the base",
    290,
    [],
    [
        (
            "Why the rear row fails",
            "The model flags a reach warning. Transfers behind the base reach a tool direction of 180°. That exceeds the published ±135° first-axis range for a centred tool, even within the 340 mm maximum radius.",
        )
    ],
)
spec = "https://jp.dobot-robots.com/products/education/magician-lite.html"
link("Dobot Magician Lite • Manufacturer’s reach and joint specifications", spec)
md.append("[Dobot Magician Lite specifications](" + spec + ")")
table(
    [
        [
            "Samples",
            "Installed",
            "Run 1 • first / count",
            "Run 2 • first / count",
            "Reload for run 2",
        ],
        ["40", "4 racks", "1 / 32", "1 / 8", "A"],
        ["48", "4 racks", "1 / 32", "1 / 16", "A and B"],
    ],
    [80, 85, 120, 125, 113],
)
note(
    "Use two runs on a verified four-rack plate",
    "Wait until the run finishes and the gripper is empty. Secure the robot against movement before reloading. Keep the mounts fixed, record the new sample IDs, rename the run and recheck the route.",
)
end()
page(
    7,
    "Verify before fixing anything in place",
    "Leave the plate adjustable. Check the real gripper and cables before fixing the mounts.",
)
step(
    "1    Check the full batch in Simulation",
    "In **Settings → Platform**, choose **Check all seats**. Select the full queue and click **Check layout from Home**. Resolve warnings, then run **Experiment → Robot rehearsal**. Check pickup, cell, rinse and return for both rows. Repeat for the actual batch.",
)
table(
    [
        ["If you see…", "What to change"],
        ["Fixtures overlap", "Check centre versus corner, rotation and vessel diameter."],
        ["Exit blocked", "Follow the named slot’s arrow. Move the obstruction or rotate the rack."],
        [
            "Transfer lacks clearance",
            "Widen the aisle beyond the exit. Check the station and base corners.",
        ],
        [
            "Station too tall",
            "Choose taller frames or recess the station. Recheck under-tip space.",
        ],
        ["Travel Z warning", "Check tool Z and measured drop. Recheck reach at the new height."],
    ],
    [149, 374],
)
step(
    "2    Verify scale and orientation",
    "Click **Export placement PDF…**. Print the actual-size tiles at **100%** and measure the **50 mm** line. These use robot XY. With the example 90° base angle, rotate the screen plan 90° counterclockwise to match the paper. Plate (−163, −210) becomes robot (210, −163).",
)
table(
    [
        ["Simulated robot XY", "A1", "A4", "Cell", "Rinse"],
        ["1, 2 or 4 racks", "210, −163", "210, −43", "155, 272", "155, −272"],
        ["3 racks", "280, −60", "280, 60", "225, 170", "225, −170"],
    ],
    [141, 96, 95, 95, 96],
)
step(
    "3    Build and align",
    "Use **Export rack print package…**. Count one deck and two matching end frames per rack. Dry-fit the longest dummy and both stations. Update Platform. Follow the first-run tutorial to connect and home. In **Calibration → Rack & stations**, use **1 Capture A1** and **2 Align from A4** on rack A. Check 120 mm between them and equal Z within 2 mm. Verify both rows of every other rack.",
)
step(
    "4    Teach the stations and check reach",
    "In **Manual robot → Teach station**, teach cell seating, rinse dipping and travel height from the measured tool poses. With the arm homed, select one slot and run **Settings → Calibration → Readiness → Check planned route · no motion**. This samples reach from the current pose. Check clearances separately.",
)
step(
    "5    Start with one dummy",
    "Verify the readiness items before ticking them. Save the verified configuration. Rehearse one dry slot at a time under supervision. Stop on interference or an alarm. Repeat the controller check and rehearsal for the intended queue before adding liquid or starting a measurement.",
)
link(
    "Open the illustrated first-run tutorial for teaching and commissioning",
    url + "/blob/main/docs/FIRST_RUN.md",
)
md.append("[First-run tutorial](FIRST_RUN.md)")
note(
    "Evidence for these examples",
    "All four supplied profiles completed full simulated rehearsals from the example Home. Maximum planned XY radii were 323.2 mm for 1, 2 and 4 racks and 335.2 mm for 3. No hardware was tested.",
)
end()

page(
    8,
    "Pick seats across several racks",
    "Load the four-rack simulation profile. Keep all four racks installed in the plan even if only four samples will run. This example alternates controls and test samples.",
)
shot("plate", "Map of installed racks with four selected seats and a table of sample details", 395)
step(
    "1    Choose the physical seats",
    "On **Experiment**, click **Samples…**. Click **Clear**, then click A1, B1, A3 and B6 on the map in that order. The table shows the corresponding order numbers. Tap a seat twice to move it to the end.",
)
step(
    "2    Identify the samples",
    "Click **Auto IDs**. Enter control for A1 and A3 in Group and test for B1 and B6. Fill the optional area in cm² and mass in mg. Click **Export CSV…** to keep a copy, then **Use batch**.",
)
step(
    "3    Verify the actual order",
    "The queue should read 1, 9, 3, 14. Open **Order…** to edit it again. Changing First rack slot or Electrodes restores a consecutive selection. Use **Library… → Batch** to save this custom order.",
)
step(
    "4    Check the planned methods",
    "Click the coloured summary above the plot. A CV row for * and a CA row for @test give six traces with CA only on B1 and B6. Check this exact queue from Home and rehearse in Simulation before changing devices.",
)
note(
    "CSV import",
    "Use the header slot,id,material,area,group,replicate,mass. Only slot is required. Use one distinct address or absolute number per row. Import replaces the table. The order of the rows sets the queue.",
)
end()

c.save()
(g / "RACK_SETUP.md").write_text("\n\n".join(md).replace("  \n", "\n") + "\n")
(g / "files").write_text(" ".join(imgs))
doc = pdf.PdfDocument(g / name)
for i, page in enumerate(doc):
    page.render(scale=0.85).to_pil().save(g / "review" / f"page-{i + 1}.png")
