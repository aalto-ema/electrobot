import os
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

import pypdf
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

g = Path(sys.argv[1])
font_path = Path(os.environ.get("ELECTROBOT_FONTS", "/System/Library/Fonts/Supplemental"))
for face, file in [("A", "Arial"), ("B", "Arial Bold")]:
    fm.registerFont(TTFont(face, str(font_path / (file + ".ttf"))))
fm.registerFontFamily("A", normal="A", bold="B")
W, H = A4
M = 36
B = W - 2 * M
name = "Electrobot-first-run.pdf"
c = canvas.Canvas(str(g / name), pagesize=A4, pageCompression=1)
c.setTitle("Electrobot | Your first cyclic voltammogram")
c.setAuthor("Electrobot")
ink = "#123446"
muted = "#456472"
teal = "#006D65"
gold = "#9B491C"
light = "#E6F4F1"
edge = "#C8D9DF"
url = "https://github.com/aalto-ema/electrobot"
profile = url + "/raw/refs/heads/main/profiles/A1-simulation.json"
md = [
    "# Electrobot · Your first cyclic voltammogram",
    "[Print the seven-page PDF](Electrobot-first-run.pdf) · [Download the simulation profile](../profiles/A1-simulation.json)",
    "Follow steps 1–5 in Simulation before commissioning hardware in steps 6–7.",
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
        ("SIMULATION    /    NO DEVICES" if n < 6 else "HARDWARE    /    WINDOWS LAB")
        + f"      {n:02d} / 07",
        9,
        "B",
        colour,
        True,
    )
    rect(M, 44, B, 1.5, edge)
    rect(M, 44, B * n / 7, 1.5, colour)
    text(M, 79, title, 24, "B")
    y = par(desc, M, 90, B, 11.4, 15.2, muted) + 13
    rect(M, 803, B, 0.7, edge)
    text(
        M,
        821,
        "ELECTROBOT     /     FIRST RUN                                      13 DEC 2026     •     WORKFLOW",
        8,
        "B",
        muted,
    )
    text(W - M, 821, "Simulation  1–5     /     Lab  6–7", 8.5, "B", colour, True)
    c.linkURL(url, (M, H - 830, M + 287, H - 805), relative=0)


def end():
    print("Content bottom", round(y))
    c.showPage()


def step(t, s, space=11):
    global y
    md.append("**" + t + "**  \n" + s)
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
    md.append(f"![{alt}](first-run/{pic}.png)")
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
        md.append("**" + t + "**  \n" + s)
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


page(
    1,
    "Run your first cyclic voltammogram",
    "Start with one working electrode in slot A1. You will build a small layout, teach its positions, rehearse the transfer and save one simulated cyclic voltammetry (CV) scan.",
)
step(
    "Open Electrobot",
    "Double-click **Start Electrobot.bat** on Windows or **Start Electrobot.command** on macOS. Already installed? Skip the commands. For a new installation, open a terminal with Git and Python 3.11–3.14 available.",
)
code(
    [
        "git clone https://github.com/aalto-ema/electrobot.git",
        "cd electrobot",
        "python -m venv .venv",
        ".venv\\Scripts\\python.exe -m pip install -r requirements.txt",
        "python run_app.py",
    ]
)
para(
    "On macOS, use **python3** for python and **.venv/bin/python** in place of .venv\\Scripts\\python.exe. The launcher uses the project environment."
)
shot(
    "experiment",
    "Simulation mode, batch of one electrode and CV settings",
    marks=[(1, 985, 15, 222, 48), (2, 12, 164, 285, 182), (3, 309, 164, 287, 182)],
)
step(
    "1    Check the mode before entering values",
    "Open **Experiment**. Confirm **Simulation** at the top right. Leave the camera disconnected. If you have a lab setup, copy settings.json to a separate file before saving any tutorial changes.",
)
step(
    "2    Queue a single electrode",
    "Name the run **A1 first CV**. Set **First rack slot**, **Electrodes** and **CV cycles** to **1** each. The queue should contain only A1. Leave Protocol empty so the main CV fields apply.",
)
step(
    "3    Enter the simulation method",
    "Use **0.00 V** start/end, **+0.50 V** upper vertex, **−0.50 V** lower vertex and **0.1000 V/s**. Use **2 s** settling, **3** rinse dips and **1 s** dwell. Under **Settings → Measurement → Defaults**, set the potential step to **0.0050 V**.",
)
note(
    "Prefer to start with a working example?",
    "In Settings → Load configuration, open profiles/A1-simulation.json. Check Simulation after loading. Go to page 3 to practise teaching or page 5 to run.",
)
text(M, y + 4, "Download the A1 simulation profile", 10.4, "B", teal)
c.linkURL(profile, (M, H - y - 8, M + 190, H - y + 10), relative=0)
y += 10
end()

page(
    2,
    "Build the one-rack layout",
    "Open Settings → Platform. These are plate coordinates in millimetres. Use the example only in Simulation. Use Setup guide for the teaching steps. Confirm reach separately.",
)
shot(
    "platform",
    "One rack, Dobot base, rinse on the left and measurement cell on the right",
    421,
    [(1, 19, 218, 305, 81), (2, 18, 348, 307, 47), (3, 21, 807, 306, 39)],
)
step(
    "1    Choose one module",
    "Select **1 × 8 / 8 positions** and **100 mm frames**. For a legacy setup, use **Set up modular platform** first. If a saved plan blocks the switch, back it up and load the tutorial profile from page 1.",
)
step(
    "2    Choose each item under Edit component",
    "Enter the values below in order. The plan updates after each edit. Finish the whole table before investigating temporary overlap warnings.",
)
table(
    [
        ["Component", "Centre X", "Centre Y", "Other fields in mm unless marked"],
        ["Robot base", "0", "0", "90° plate angle, 185 × 170, pedestal 20"],
        ["Rack A", "−103", "−190", "Orientation 0°"],
        ["Cell", "272", "−155", "Diameter 110, foot to seat 95"],
        ["Rinse", "−272", "−155", "Diameter 110, foot to rim 85"],
        ["Holder and exit", "—", "—", "Flange to tip 76, lift 15, exit 40"],
    ],
    [116, 73, 73, 261],
)
step(
    "3    Click Check layout from Home",
    "Look for **106 mm seat**, **30 mm under tip** and support heights of **11 mm** for the cell and **21 mm** for the rinse. The check tests the selected route against the model. The real controller has not been queried.",
)
end()

page(
    3,
    "Teach the two rack references",
    "Stay in Simulation. From here on, X, Y and Z are robot tool coordinates in mm. R is rotation in degrees. Use the table below only with the simulated robot.",
)
table(
    [
        ["Rack reference", "X", "Y", "Z", "R", "Position on Rack A"],
        ["A1", "210", "−163", "−40", "0°", "First seat in the near row"],
        ["A4", "210", "−43", "−40", "0°", "Last seat in the same row"],
    ],
    [105, 56, 60, 55, 45, 202],
)
side(
    "manual",
    "Manual robot showing the reported A1 pose and target controls",
    291,
    [(1, 120, 91, 117, 47), (2, 399, 308, 343, 228)],
    [
        (
            "1    Home the simulator",
            "Open **Manual robot**. Click **Home robot** and wait for the displayed pose to settle.",
        ),
        (
            "2    Move to A1",
            "Under **Move to target**, type all four A1 values. Click **Move to XYZ/R**. Check the large reported values at the top before capturing.",
        ),
    ],
)
side(
    "align",
    "Capture A1 and Align from A4 buttons in Rack and stations",
    270,
    [(3, 25, 102, 122, 38), (4, 25, 140, 140, 35)],
    [
        (
            "3    Capture A1",
            "Go to **Settings → Calibration → Rack & stations**. Click **1 Capture A1**. The status bar should confirm the capture.",
        ),
        (
            "4    Align from A4",
            "Return to **Manual robot**. Enter the A4 row and move. Back in the same calibration section, click **2 Align from A4**.",
        ),
    ],
)
step(
    "Check the alignment",
    "A1 and A4 should be 120 mm apart at the same Z. A successful capture updates the status bar to **Aligned to A1 and A4**. If alignment fails, check the minus signs in Y and Z, read the reported pose, and capture both references again. A1 and A4 must belong to the same module.",
)
note(
    "Why do this before teaching the beakers?",
    "Alignment moves the rack and both station coordinates together. Recheck the cell, rinse and travel height whenever you repeat the alignment.",
)
end()

page(
    4,
    "Teach the cell, rinse and travel height",
    "Continue in Manual robot. These three simulated moves show how to save a reported pose. Direct moves between low targets are for the simulator only.",
)
table(
    [
        ["Teach station choice", "X", "Y", "Z", "R", "What it stores"],
        ["Cell seating pose", "155", "272", "−40", "0°", "Holder seated in the cell"],
        ["Rinse dipping pose", "155", "−272", "−40", "0°", "Bottom of each rinse dip"],
        ["Travel height", "155", "−272", "50", "0°", "Only the transfer Z value"],
    ],
    [149, 49, 60, 45, 43, 177],
)
side(
    "teach",
    "Move to target, select Cell seating pose and use current pose",
    185,
    [(1, 19, 218, 334, 47), (2, 19, 320, 334, 45), (3, 19, 365, 334, 44)],
    [
        (
            "1    Move to the first row",
            "Enter the cell values in **Move to target**, then click **Move to XYZ/R**. Wait until the large reported pose matches. Typing in the fields alone does not move the tool.",
        ),
        (
            "2    Choose the station",
            "Below the target fields, open **Teach station** and choose **Cell seating pose**.",
        ),
        (
            "3    Copy the reported position",
            "Click **Use current pose**. Repeat steps 1–3 with **Rinse dipping pose**, then with **Travel height**. The orange marker follows the simulated tool.",
        ),
    ],
)
side(
    "calibration",
    "Station coordinates and tool settings after teaching",
    251,
    [],
    [
        (
            "4    Check the saved values",
            "Open **Settings → Calibration → Rack & stations**. Compare both station rows with the table. Check **Rack grip Z = −40**, **Travel Z = 50** and **Carrier rotation = 0°**.",
        ),
        (
            "5    Save the setup",
            "In **Platform**, click **Check layout from Home** again. Resolve any errors, then click **Save configuration**.",
        ),
    ],
)
note(
    "Check the right height",
    "The rack seat is 106 mm above the bench. The simulated pickup Z is −40 mm in robot coordinates. Entering 106 as the grip Z would change the motion.",
)
end()

page(
    5,
    "Rehearse, then run one CV",
    "Return to Experiment. Confirm Simulation, slot 1, one electrode and one CV cycle. Leave the two hardware readiness boxes unchecked.",
)
step(
    "1    Click Robot rehearsal",
    "Watch the orange tool marker and follow **Activity**. Expect A1 pickup, outward slide, cell placement, retrieval, three dips and return to A1. Wait for **Completed**. A rehearsal creates a run folder without a measurement CSV.",
)
step(
    "2    Click Start batch",
    "Click the green summary and verify one CV at A1. Close the preview and start. Wait for the simulated CV curve and the return to A1. The finished screen should show **Completed**, **1 / 1** and **Done** beside A1. The camera can remain disconnected. The plotted current is synthetic.",
)
shot(
    "result",
    "Finished synthetic CV with A1 marked Done and the Run folder button",
    marks=[(1, 127, 9, 142, 42), (2, 10, 9, 113, 42), (3, 799, 9, 91, 42)],
)
step(
    "3    Open Run folder after the batch",
    "Each run gets its own timestamped folder under **runs/**. Open **electrode-001.csv** in the latest one. The verified example produced **401 data rows** plus the header. Check that the first and last potentials are 0 V and that the time column runs from 0 to 20 s.",
)
table(
    [
        ["What to inspect", "Expected result for this simulation"],
        ["electrode-001.csv", "potential_V, current_uA and synthetic = True"],
        ["summary.json", "status = completed, measurement_performed = true"],
        ["settings.json", "The run’s configuration, including slot 1 and one cycle"],
    ],
    [159, 364],
)
note(
    "If the plot stays empty",
    "Choose Start batch after rehearsal. Click Run review for the timeline and timing. Analyse opens the saved traces. On failure check Run status before using any partial data.",
)
end()

page(
    6,
    "Prepare the Windows lab computer",
    "Switch to the physical platform only after the simulation works. Use measured lab settings and the lab’s approved method. Keep the potentiostat disconnected during the first dry setup.",
)
step(
    "1    Install the hardware packages once",
    "Complete the Windows setup on page 1. In the Electrobot folder run the command below. Install the matching **.NET Desktop Runtime 10.0**, PalmSens USB drivers and DobotLink. Close PSTrace.",
)
code([".venv\\Scripts\\python.exe -m pip install -r requirements-hardware.txt"])
step(
    "2    Replace the demonstration geometry",
    "With the robot off, lay out one rack and both vessels away from the homing sweep. Secure all fixtures before use. In **Platform**, enter actual centres, base size and orientation, frame height, and the longest measured flange-to-tip drop. Keep both long rack edges clear for the slide. Measure the cell to the holder seat and rinse to the rim. Confirm the tip hangs freely and the computed support heights match the bench.",
)
step(
    "3    Set the device connection",
    "Connect the MagicBox by USB and start **DobotLink**. In **Settings → Devices**, use **auto** if only one robot port is available. Otherwise enter its COM port. For local DobotLink use **localhost** and **9090**. Leave **Potentiostat ID** blank for one instrument.",
)
shot(
    "devices",
    "DobotLink port, host and WebSocket settings, plus the PalmSens ID field",
    marks=[(3, 120, 67, 290, 94)],
)
step(
    "4    Connect the robot only",
    "Open **Experiment**. Confirm that only A1 is queued. Select **Hardware** at the top right and click **Connect robot**. Check for a connected robot before continuing. Connection does not home the arm.",
)
shot(
    "connect",
    "Hardware mode before connection, with both connection buttons visible",
    marks=[(4, 737, 65, 136, 47)],
)
step(
    "5    Inspect before homing",
    "Review **Settings → Calibration → Home**. This sets the final pose. The firmware controls the sweep. Inspect it before fixing a rack in place. Ensure the gripper is empty and the full homing path is clear. Then click **Manual robot → Home robot** and wait for the reported pose.",
)
note(
    "Do not copy the example moves to the robot",
    "The numbers on pages 2–4 exercise the simulator. The geometry check cannot confirm joint reach or protect against an obstruction. The physical setup still needs commissioning.",
)
end()

page(
    7,
    "Verify the real setup and run A1",
    "Work with one dummy holder first. Keep the cell output off during handling checks. If the potentiostat is independently controlled, disconnect its working-electrode lead for the dry rehearsal.",
)
step(
    "1    Teach measured positions",
    "Use **Manual robot → Jog** with small steps and a clear approach. Read the actual pose at the gripping height over A1, then capture A1 as on page 3. Retract clear of the rack before crossing to A4. Capture A4. Check the mapped positions against the physical seats.",
)
step(
    "2    Teach the three stations",
    "Use page 4 with measured poses. Lift vertically clear before each transfer. Centre the holder on the **working-electrode opening**, which may be offset from the glass centre. Verify seating and tip clearance. Set the rinse dip using the intended water level. Choose Travel Z with clearance for the hanging tip, cap, leads and neighbouring holders.",
)
step(
    "3    Check the route and the dry contact",
    "On **Experiment**, select slot 1 and one electrode. Open **Settings → Calibration → Readiness** and click **Check planned route · no motion**. This samples reach only. With the setup de-energized, verify grip, retention, release, seating and electrical continuity to the working electrode after release.",
)
shot(
    "readiness",
    "Hardware readiness controls before connection. The route button activates after connection and homing.",
    marks=[(3, 11, 36, 231, 38), (4, 264, 99, 36, 54)],
)
step(
    "4    Rehearse with the dummy",
    "The screenshot shows a disconnected system. Once homed, tick each readiness box only after verifying it. Save the configuration. Click **Experiment → Robot rehearsal**. Observe pickup, slide, release, retrieval, dips and return. Stop if anything binds, slips or comes close to an obstruction.",
)
step(
    "5    Run the approved CV",
    "With motion stopped, prepare the cell and rinse, place the real electrode in A1 and verify the working, reference and counter leads. Connect the EmStat4S LR by USB and click **Connect potentiostat** on Experiment. Enter the lab-approved potential limits, scan rate and cycle count. Verify the reference, step and current range in **Measurement → Defaults**. Recheck readiness after edits.",
)
step(
    "6    Start and inspect",
    "Click **Start batch**. Watch the entire first run. Confirm physical return, **Done** and a completed summary. Check **synthetic = False** in the measurement CSV. Confirm cell output is off and the gripper empty before disconnecting.",
)
note(
    "If motion stops",
    "For a rejected target with homing retained, adjust and recheck. For a real alarm, stop, inspect and secure the electrode. Use Manual robot → Clear controller alarms, then home with an empty gripper and recheck.",
)
end()
c.save()
assert len(pypdf.PdfReader(g / name).pages) == 7
mdtext = (
    "\n\n".join(md)
    .replace("  \n", "\n")
    .replace("page 1", "section 1")
    .replace("page 3", "section 3")
    .replace("page 4", "section 4")
    .replace("page 5", "section 5")
    .replace("pages 2–4", "sections 2–4")
)
(g / "FIRST_RUN.md").write_text(mdtext + "\n")
(g / "files").write_text(" ".join(imgs))
