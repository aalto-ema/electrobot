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
name = "Electrobot-manual.pdf"
c = canvas.Canvas(str(g / name), pagesize=A4, pageCompression=1)
c.setTitle("Electrobot | Operator manual")
c.setAuthor("Electrobot")
ink = "#123446"
muted = "#456472"
teal = "#006D65"
gold = "#9B491C"
light = "#E6F4F1"
edge = "#C8D9DF"
url = "https://github.com/aalto-ema/electrobot"
import json

md = [
    "# Electrobot operator manual",
    "[Printable PDF](Electrobot-manual.pdf) · [First run](FIRST_RUN.md) · [Rack setup](RACK_SETUP.md) · [Three-slot simulation](../profiles/three-slot-methods-simulation.json)",
    "13 December 2026 · Workflow edition. The examples use synthetic data.",
]
titles = [
    "Operator manual",
    "Install and manage profiles",
    "Run one cyclic voltammogram",
    "Arrange the modular platform",
    "Teach the robot and stations",
    "Connect the lab devices",
    "Verify and tune robot motion",
    "Build a protocol",
    "Run four methods on three slots",
    "Screen open-circuit potential",
    "Connect a camera and save images",
    "Calibrate pickup comparisons",
    "Analyse traces and export reports",
    "Read the run folder",
    "Recover after an interruption",
    "Set bounds and check a route",
    "Scan the workspace",
    "Apply a map and fit a rack",
    "Try presets and legacy layouts",
    "Find a radial layout",
    "Design a cap and carrier",
    "Print a socket or lattice rack",
    "Troubleshoot a blocked run",
    "Batch and device fields",
    "Calibration and home fields",
    "Workspace and quality fields",
    "Cap and socket fields",
    "Holder and lattice fields",
    "Platform and dialog limits",
]
titles += [
    "Save reusable profiles",
    "Commission the platform",
    "Prepare a custom queue",
    "Review method assignments",
    "Calibrate images in the app",
    "Prepare remaining samples",
    "Compare screening results",
    "Map peaks and fit a sweep",
    "Measure throughput",
]
N = len(titles)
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


def page(n, desc):
    global y, colour, num
    num = n
    title = titles[n - 1]
    colour = gold if n in (6, 7, 12, 15, 16, 17, 20, 23) else teal
    section = next(
        t
        for lim, t in [
            (3, "START"),
            (7, "PLATFORM"),
            (10, "METHODS"),
            (12, "CAMERA"),
            (15, "RESULTS & RECOVERY"),
            (18, "WORKSPACE"),
            (22, "LEGACY TOOLS"),
            (23, "HELP"),
            (29, "FIELD INDEX"),
            (38, "WORKFLOWS"),
        ]
        if n <= lim
    )
    md.extend([f'<a id="p{n}"></a>', f"## {n}. {title}", desc])
    c.bookmarkPage("page" + str(n))
    c.addOutlineEntry(title, "page" + str(n))
    text(M, 34, "electrobot", 16, "B", ink)
    text(W - M, 34, section + f"      {n:02d} / {N}", 9, "B", colour, True)
    rect(M, 44, B, 1.5, edge)
    rect(M, 44, B * n / N, 1.5, colour)
    text(M, 79, title if n != 1 else "Electrobot operator manual", 24, "B")
    y = par(desc, M, 90, B, 11.4, 15.2, muted) + 13
    rect(M, 803, B, 0.7, edge)
    text(
        M,
        821,
        "ELECTROBOT     /     USER GUIDE                                      13 DEC 2026     •     WORKFLOW",
        8,
        "B",
        muted,
    )
    text(W - M, 821, "Return to contents     /     01", 8.5, "B", colour, True)
    c.linkRect("", "page1", (W - 169, H - 830, W - 28, H - 805), relative=0, thickness=0)
    c.linkURL(url, (M, H - 830, M + 287, H - 805), relative=0)


def end():
    print(num, round(y), "OVER" if y > 799 else "")
    c.showPage()


def step(t, s, space=11):
    global y
    md.append("### " + t + "\n\n" + s)
    text(M, y + 11, t, 12.3, "B", colour)
    y = par(s, M, y + 16, B) + space


def para(s):
    global y
    md.append(s)
    y = par(s, M, y, B) + 10


def note(t, s):
    global y
    md.append("> **" + t + "**  \n> " + s)
    height = 69 if num >= 30 else 55
    rect(M, y, B, height, "#ECF6F4" if colour == teal else "#FFF1E7", None, 5)
    rect(M, y, 3, height, colour)
    text(M + 12, y + 15, t, 10.6, "B", colour)
    bot = par(s, M + 12, y + 20, B - 23, 10.4, 13.4)
    if bot > y + height - 1:
        print("LONG NOTE", t)
    y += height + 8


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
    md.append(f"![{alt}]({folder(pic)}/{pic}.png)")
    imgs.append(pic)
    path = asset(pic)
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
    w, h = Image.open(asset(pic)).size
    for t, s in steps:
        md.append("### " + t + "\n\n" + s)
        xx = M + width + 17
        text(xx, y + 11, t, 11.7, "B", colour)
        y = par(s, xx, y + 17, B - width - 17, 10.9, 14.4) + 13
    y = max(y, a + h / w * width + 13)


def folder(pic):
    return (
        "manual"
        if (g / "details" / (pic + ".png")).exists()
        else "first-run"
        if (g.parent / "first" / "details" / (pic + ".png")).exists()
        else "rack-setup"
    )


def asset(pic):
    return (
        g / "details"
        if folder(pic) == "manual"
        else g.parent / ("first" if folder(pic) == "first-run" else "racks") / "details"
    ) / (pic + ".png")


def link(t, path):
    global y
    md.append(f"[{t}]({path})")
    address = (
        path
        if path.startswith("https")
        else url + "/blob/main/" + (path[3:] if path.startswith("../") else "docs/" + path)
    )
    text(M, y + 11, t, 10.6, "B", teal)
    c.linkURL(address, (M, H - y - 15, W - M, H - y + 2))
    y += 23


def code(s, lang="sh"):
    global y
    lines = s.splitlines()
    md.append("~~~" + lang + "\n" + s + "\n~~~")
    rect(M, y, B, 14 + 14 * len(lines), "#EDF4F6", None, 3)
    for i, t in enumerate(lines):
        if len(t) > 88:
            print("LONG CODE", t)
        text(M + 10, y + 16 + i * 14, t, 9.35, "Courier")
    y += 24 + 14 * len(lines)


def grid(widths, rows):
    table([line.split("|") for line in rows.strip().split("\n")], widths + [523 - sum(widths)])


def toc():
    global y
    a = y
    md.append("\n".join(f"{i}. [{titles[i - 1]}](#p{i})" for i in range(2, N + 1)))
    for i in range(2, N + 1):
        col, j = divmod(i - 2, 19)
        x = M + col * 268
        yy = a + j * 18.6
        if not j % 2:
            rect(x, yy, 256, 18.3, "#EDF4F6", None, 3)
        text(x + 6, yy + 13, f"{i:02d}", 10, "B", teal)
        text(x + 30, yy + 13, titles[i - 1], 10.6, "A")
        c.linkRect("", f"page{i}", (x, H - yy - 18, x + 256, H - yy), relative=0, thickness=0)
    y += 365


page(
    1,
    "Use this manual at the bench or alongside the simulator. Use the contents to jump to a chapter. The field index lists the settings you can change, their units and the initial values in a new installation.",
)
toc()
step(
    "First session  /  about five minutes in Simulation",
    "Install the app, load the A1 example and run a single scan on pages 2–3. To practise the advanced workflow, open the three-slot example on page 9, then compare your results with page 13.",
)
step(
    "Before using hardware",
    "Keep an independent copy of the lab configuration. Check the measured platform, home path, gripper, wiring and station heights. The example coordinates and voltage windows are for Simulation. The lab setup still requires commissioning.",
)
link("First-run tutorial • illustrated setup and commissioning", "FIRST_RUN.md")
link("Rack tutorial • measured dimensions, rotations and alternative arrangements", "RACK_SETUP.md")
link(
    "Three-slot example • open the raw JSON file in Settings",
    "../profiles/three-slot-methods-simulation.json",
)
note(
    "What was checked",
    "The methods, quality limits, analysis and a camera test feed were exercised offline. Screenshots show the desktop app. No physical arm, USB camera or potentiostat was operated for this manual.",
)
end()
page(
    2,
    "Use a separate virtual environment for each checkout. The core installation supports Simulation. The robot and potentiostat adapters load only when needed.",
)
step(
    "1    Download and install",
    "Install Git and Python 3.11–3.14. Open a terminal in the folder where you want the project. On macOS use python3 in the third command if python is unavailable.",
)
code("git clone https://github.com/aalto-ema/electrobot.git\ncd electrobot\npython -m venv .venv")
step(
    "2    Launch on Windows",
    "Run these commands in PowerShell from the project folder. Use **Start Electrobot.bat** on later visits.",
)
code(
    ".venv\\Scripts\\python.exe -m pip install -r requirements.txt\n.venv\\Scripts\\python.exe run_app.py",
    "powershell",
)
step(
    "3    Or launch on macOS",
    "Use Terminal for the first installation. Later, double-click **Start Electrobot.command**.",
)
code(".venv/bin/python -m pip install -r requirements.txt\n.venv/bin/python run_app.py")
step(
    "4    Protect the lab configuration",
    "**Settings → Save configuration** writes settings.json in the project folder. The previous valid file becomes settings.bak. Keep a separately named JSON copy for each physical setup. To restore a backup, copy it to a new .json file and load that copy.",
)
step(
    "5    Load an example",
    "Select **Simulation**. Click **Settings → Load configuration…** and choose **profiles/A1-simulation.json**. Check the mode, queue, method, station settings and quality checks. If a hardware connection setting differs, disconnect the corresponding device before loading.",
)
grid(
    [134],
    """Where to work|What you can do there
Experiment|Set the queue, protocol and rinse, then follow a run or take a snapshot.
Manual robot|Read and teach poses, operate the gripper and inspect controller reach.
Settings|Edit the platform, calibration, devices, methods and advanced designs.
Research|Reopen saved traces, calculate metrics and export a report.""",
)
note(
    "Mode persists during a session",
    "Every launch starts in Simulation. Loading a profile keeps the current device mode, even for an example named simulation. A connected camera can still show real images.",
)
end()
page(
    3,
    "Start with profiles/A1-simulation.json in Simulation. A working electrode (WE) moves from A1 to the cell, through the rinse and back to A1. No physical devices are required.",
)
shot("experiment", "Experiment batch fields and live queue before the A1 trial")
step(
    "1    Name the batch and choose slots",
    "Under **Batch**, set **Run name** to A1 trial. Set **First rack slot**, **Electrodes** and **CV cycles** to 1. First rack slot is an absolute position. Electrodes is a count. Use Devices… for simulator connections. Narrow screens have Batch, CV and Rinse tabs. Drag the lower dividers to resize the plot and camera.",
)
step(
    "2    Set cyclic voltammetry (CV)",
    "Use **Start / end 0 V**, **Upper vertex +0.50 V**, **Lower vertex −0.50 V** and **Scan rate 0.10 V/s**. Choose a **0.005 V** step on page 8. The scan travels 2 V in 20 nominal seconds. Verify the protocol button reads **Protocol**, with no sequence overriding the dashboard.",
)
step(
    "3    Rehearse handling",
    "Set settling to 2 s, three rinse dips and a 1 s dwell per dip. Click **Robot rehearsal**. Expect pickup, release into the cell, a wait, retrieval, rinsing and return. The rehearsal moves the simulated arm without collecting measurement CSVs. On hardware it actuates the arm and gripper.",
)
step(
    "4    Start the measurement",
    "Click **Start batch**. Watch the orange pose marker, queue and **Activity** log. **Pause / Resume** works only in Simulation. **Stop** ends the run without an automatic return. Open **Run folder** and check summary.json and electrode-001.csv. Expect 401 synthetic data rows.",
)
step(
    "5    Inspect the queue",
    "**Display** filters the current plot. A queue row selects its trace and shows rack XYZ. **Inspect rack & queue** opens the robot XY view. White seats are idle, grey queued, blue active, teal done and red interrupted. Click an active slot to select a trace or a module letter to queue eight seats while idle.",
)
note(
    "Reading the display",
    "A change of method or step number clears the live plot. Use Research for earlier steps. A completed queue row means the app finished that slot’s sequence. Confirm the physical return separately.",
)
end()
page(
    4,
    "Settings → Platform describes the installed equipment. Experiment selects a subset. Keep unused racks in the plan so their footprints still count when the app plans transfers.",
)
shot("studio4", "Four modules with side exits, WE station and rinse supports", 365)
step(
    "1    Choose the physical layout",
    "Use **Rack modules** for one to six 8-place decks. The 176 × 88 × 6 mm deck has a 40 mm pitch. Click a fixture or use **Edit component**. Enter the centre of each rack in plate XY and choose 0°, 90°, 180° or 270°. Keep the two long edges open. A starts at 1, B at 9 and C at 17.",
)
step(
    "2    Position the base and vessels",
    "Set the base centre, plate angle, width, depth and pedestal. With a base at (0, 0) and +90°, robot X = −plate Y and robot Y = plate X. Centre the cell on the WE opening and the rinse on its dip axis. Allow for offset lids, leads and fittings in the diameter.",
)
step(
    "3    Match heights and test the exit",
    "A 100 mm frame gives a 106 mm seat. A 76 mm flange-to-tip drop leaves 30 mm below the tip. Subtract cell foot-to-seat and rinse foot-to-rim heights from 106 to size supports. A 15 mm unseat lift and 40 mm exit are starting values. Verify the collar, tip and fingers clear the deck and adjacent fixtures.",
)
step(
    "4    Check before printing",
    "Set the intended batch. Check all seats and the queue from Home (page 31). Print **Export placement PDF…** tiles at 100% and check the 50 mm line. **Export rack print package…** creates a manifest and assembly instructions. Use the frame and spacer quantities listed there.",
)
link("Open the rack guide for layouts and the separate three-rack example", "RACK_SETUP.md")
end()
page(
    5,
    "Teach coordinates from reported poses. Try these values only in Simulation with the A1 profile. A printed seat height is measured from the plate. Tool Z comes from the robot.",
)
shot("align", "Capture A1 and Align from A4 in Calibration", 364)
step(
    "1    Use Manual robot",
    "Click **Home robot** in Simulation and **Read pose**. Jog by selecting a step of 0.1–20 mm or degrees and clicking ±X, ±Y, ±Z or ±R. **Move to XYZ/R** sends an absolute target. A manual move can cross obstacles directly. Never copy a low simulator move onto the real arm.",
)
grid(
    [115, 74, 74, 66, 54],
    """Target|X|Y|Z|R|Action at the pose
A1|210|−163|−40|0°|1 Capture A1
A4|210|−43|−40|0°|2 Align from A4
Cell|155|272|−40|0°|Cell seating pose
Rinse|155|−272|−40|0°|Rinse dipping pose
Travel|155|−272|50|0°|Travel height""",
)
step(
    "2    Align the whole plate",
    "At A1 use **Settings → Calibration → Rack & stations → 1 Capture A1**. Move to A4, then click **2 Align from A4**. They must be 120 mm apart in XY within 2 mm and level within 2 mm. This updates the base transform, rack grip Z and station coordinates. Verify both rows of every rack.",
)
step(
    "3    Teach the last three rows",
    "At each reported pose choose **Manual robot → Teach station → Use current pose**. Cell and rinse copy XYZ and the shared carrier R. Travel height copies only Z. Rack first slot begins A1 capture in modular mode. Review **Station coordinates**, **Rack grip Z**, **Travel Z** and **Carrier rotation**.",
)
step(
    "4    Test the selected route again",
    "Use Travel Z at least as high as rack grip Z + lift and the higher station Z + drop + 5 mm. Check the real clearance and reach at that Z. Recheck the selected routes and save the verified geometry.",
)
note(
    "If the alignment fails",
    "Verify signs, units and the A1 and A4 labels on the same module. Read the actual pose. Capture both references again after changing the plate or base.",
)
end()
page(
    6,
    "Commission hardware with the lab’s operating procedure, a clear work area and a dry dummy. Use the measured lab configuration. A demonstration profile can overwrite the values on screen.",
)
shot("devices", "DobotLink, PalmSens and camera connection options")
step(
    "1    Install the hardware adapters",
    "On the Windows lab PC install the matching .NET Desktop Runtime 10.0 and PalmSens USB drivers. Close PSTrace so the instrument is available. Install the project’s pinned adapters from the project folder.",
)
code(".venv\\Scripts\\python.exe -m pip install -r requirements-hardware.txt", "powershell")
step(
    "2    Connect the robot",
    "Connect the MagicBox by USB and start DobotLink. Under **Settings → Devices**, keep Host localhost and WebSocket port 9090 for the local service. Robot port **auto** is for a single device. Specify the actual COM port if ambiguous. RPC timeout limits a single service request. Select **Hardware → Experiment → Connect robot**. Connection alone does not home or close the fingers.",
)
step(
    "3    Check the physical setup",
    "Verify the full homing sweep and keep people clear before using **Home robot**. Teach the measured poses on page 5. Check every route and the two readiness items on page 7. Use a supervised dummy rehearsal before introducing liquids. Verify the working contact stays connected after release.",
)
step(
    "4    Prepare the EmStat4S LR",
    "Connect by USB. Leave **Potentiostat ID** blank with one available instrument or enter an exact ID or name. Click **Connect potentiostat**. The app expects one match and requests cell off. **SDK timeout margin** adds seconds to the nominal method duration. Choose the approved method, reference, current range and mains settings before starting.",
)
step(
    "5    Finish the session",
    "Wait for the final return. Check status and cell state. Secure any held carrier before releasing it. Use **Disconnect devices** before changing hardware mode or ports. Disconnect the camera separately. No hardware failure switches the session to simulated measurements.",
)
note(
    "Robot-only work on macOS",
    "Install dobotkit==0.2.0 with the virtual environment’s pip and run DobotLink. Select the MagicBox cu.usbmodem… device when needed. Use Windows for the full lab workflow.",
)
end()
page(
    7,
    "Start with a slow, supervised single-slot rehearsal. The robot-only rehearsal moves the arm and operates the gripper. It omits measurement and may turn off a connected potentiostat.",
)
shot("motion", "Motion settings for transfer speed, tolerances and gripping")
step(
    "1    Check the fingers with the tool clear",
    "In **Manual robot**, **Release · pump off** gives the relaxed opening used for routine release. **Close gripper** requests a grip. **Fully open · pump on** gives the larger powered opening. Check retention, correct seating and dry electrical continuity separately. The label reports commands only.",
)
step(
    "2    Review the gates before running",
    "In **Calibration → Readiness**, use **Check planned route · no motion** with a connected, homed robot. Inspect real clearances. Confirm **Station poses and paths calibrated** and **Gripper, seating and dry contact verified** only after testing them. **Review readiness** lists missing prerequisites.",
)
step(
    "3    Compare motion settings one at a time",
    "Use the same verified queue and starting pose. Record the baseline time and any pauses in Activity. Change a single control, recheck the route and observe a dry rehearsal. Stop on slipping, unexpected motion or a fault. Keep the original profile for comparison.",
)
grid(
    [158],
    """Calibration → Motion|Expected effect
Velocity / acceleration|SDK settings. Actual motion depends on mode, path and controller.
Direct Cartesian speed|Sets Cartesian parameters and both common ratios to 100%.
Continuous motion (queued)|Queues fixed-height, fixed-R linear transfers. Corners may still slow.
Route simplification|Legacy plans only. Checks shorter connections through route points.
XYZ / R tolerance|Allowed final position and angle error. Keep these within the real fit.
Motion / homing timeout|Separate deadlines for ordinary moves and the homing routine.
Gripper dwell|Wait after a grip command for the fingers to settle.""",
)
note(
    "Where a pause is expected",
    "The arm still completes lifts, descents and gripping separately. Increasing tolerance can accept an inaccurate pose. A timeout or alarm warrants investigation before tuning speed.",
)
end()
page(
    8,
    "A blank sequence runs the dashboard CV. An explicit sequence runs the matching rows from top to bottom on each selected electrode before retrieval. The carrier remains seated between methods. Settling runs once after seating. The app turns the cell off between methods.",
)
shot("measurement", "Settings under Measurement and Defaults")
step(
    "1    Set shared defaults",
    "In **Settings → Measurement → Defaults**, set **Reference electrode** to the actual reference and electrolyte. This label records context and does not convert potentials. **Potential step** is the CV and LSV spacing in volts. Smaller steps increase point count. **Simulation multiplier** changes simulated elapsed time.",
)
step(
    "2    Choose the acquisition range",
    "The fixed range is in µA. For example, 0.1 µA is 100 nA. Select a range that covers the expected current. Use the local 50 or 60 Hz mains setting. CV, linear sweep voltammetry (LSV) and chronoamperometry (CA) use these settings. Open-circuit potentiometry (OCP) uses duration and interval.",
)
grid(
    [64, 224],
    """Row|Enter in the white cells|What the plot shows
CV|CV start, high, low, rate and cycles|Current against potential
LSV|Start, End and Rate|Current against potential
CA|Start, Duration and Interval|Current against elapsed time
OCP|Duration and Interval|Potential against elapsed time""",
)
step(
    "3    Add methods and select slots",
    "In **Experiment → Protocol** click **+ CV**, **+ OCP**, **+ LSV** or **+ CA**. Enter * for the whole queue or comma-separated absolute numbers such as 1,3. Use 9 for B1. See page 33 for # positions and @ groups. Every selected electrode needs at least one matching step. Use at most 100 rows.",
)
step(
    "4    Check the estimate and save",
    "CV overrides left blank inherit dashboard values. CV returns to its start. The other methods use their own enabled cells. Enter rates in V/s and times in seconds. Check the nominal acquisition estimate and click **OK**. **Cancel** discards edits. Save configuration to keep the sequence between launches.",
)
note(
    "Return to one dashboard CV",
    "Reopen the button showing the number of steps. Select each row and click Remove selected. Click OK. Turn off OCP screening if you removed the leading OCP method.",
)
end()
page(
    9,
    "Worked example • Simulation only. Measure stability and a CV on A1, A2 and A3. Add a sweep to A1 and A3 and a fixed-potential hold to A2. Compare the nine files with the expected results.",
)
link(
    "Load the tested three-slot simulation profile",
    "../profiles/three-slot-methods-simulation.json",
)
shot("sequence", "Four protocol rows with OCP and CV on all slots, LSV on 1 and 3 and CA on 2")
step(
    "1    Load the example or build it",
    "In **Simulation**, load the profile above. To build it manually, use page 3’s one-cycle CV with **First rack slot 1**, **Electrodes 3**, step 0.005 V and multiplier 50. Add these rows in order. White CV override cells stay blank. Use the OCP limits on page 10.",
)
grid(
    [51, 58, 77, 77, 84, 86],
    """Row|Slots|Start V|End V|V/s|Duration s|Interval s
OCP|*|—|—|—|6|0.5
CV|*|inherit|—|inherit|—|—
LSV|1,3|−0.20|+0.40|0.10|—|—
CA|2|+0.20|—|—|4|0.25""",
)
step(
    "2    Verify the method order",
    "Look for **94.0 s** at the bottom of Protocol. There are three 6 s OCP steps, three 20 s CVs, two 6 s sweeps and one 4 s hold. Handling, settling and rinsing add time. The button now reads **4 steps** even though only three rows match each electrode.",
)
step(
    "3    Run and check the files",
    "Click **Start batch**. In the run folder, A1 and A3 each have OCP, CV and LSV files. A2 has OCP, CV and CA. Expect 13 OCP samples, 401 CV samples and 17 CA samples per matching trace. The tested sweep produced 122 samples. All nine records should be complete.",
)
step(
    "4    Adapt it for a different module",
    "For B1–B3 first load a two-rack layout, rebuild the sequence, select first slot 9 and count 3, then change LSV to 9,11 and CA to 10. The wildcard rows still apply to all three. Check the estimate before starting.",
)
note(
    "A subtle selection error",
    "If you forget to renumber the specific rows, the two wildcard rows still match. You will be asked about the unused rows. Continuing runs only OCP and CV. An estimate of 78 s instead of 94 s exposes this mistake.",
)
end()
page(
    10,
    "An OCP check can stop a sequence before a sweep if the measured potential lies outside a chosen window or continues to drift. It cannot establish that the contact is reliable.",
)
shot("qc", "Quality checks with the simulated OCP window 0.14 to 0.20 V and span limit 0.005 V")
step(
    "1    Set up a passing check",
    "Load the page 9 profile. In **Settings → Measurement → Quality checks** enable **Stop on unstable or out-of-range OCP**. Set minimum **0.14 V**, maximum **0.20 V** and final-third span **0.005 V**. Confirm that the first matching row for every selected electrode is OCP.",
)
step(
    "2    Inspect the end of the trace",
    "The OCP file has 13 readings from 0 to 6 s. The check uses the last four. They must all lie inside the window, and the maximum minus minimum must be at most the span limit. The example ends near 0.1554 V and passes.",
)
grid(
    [158, 158],
    """Simulated setting|Observed result|What to inspect
0.005 V span limit|Pass|All nine traces in Research
0.001 V span limit|Fail on A1|OCP CSV and failed event
Less than three readings|Insufficient readings|Duration and interval
CV first with check on|Blocked before acquisition|First matching row for each slot""",
)
step(
    "3    Deliberately fail in Simulation",
    "Name a second run **OCP stop test**. Change only the span to **0.001 V**. Start the batch. The A1 OCP trace finishes, then the check stops the run before CV. Read the final event and summary. The last commanded location is **cell**. Restore **0.005 V** or reload the example.",
)
step(
    "4    Define real limits independently",
    "For hardware, collect representative OCP traces for the same chemistry, reference and time window. Compare good contacts with known failures. Choose lab-approved limits and test them on a single electrode. The check runs after each completed OCP step.",
)
note(
    "How many readings count?",
    "For N readings the app uses the larger of three and the integer part of N divided by three. Fewer than three readings fail. A completed OCP file can belong to a failed batch.",
)
end()
page(
    11,
    "The camera has its own connection. You can practise preview and snapshots in Simulation before commissioning the arm. The image below uses a synthetic source to show the region the app compares.",
)
side(
    "camera",
    "Camera tab with a synthetic frame and a green box marking the central third",
    205,
    [],
    [
        (
            "1    Select a device",
            "Connect the USB camera and grant the app or terminal camera access. Open **Settings → Devices → Camera index**. **Auto** tries indices 0 through 4 and takes the first readable feed.",
        ),
        (
            "2    Verify the view",
            "Open **Experiment → Camera → Connect**. Read the device number in the status line. Check that the view changes when the target changes. A laptop webcam can be selected before the arm camera.",
        ),
        (
            "3    Switch inputs",
            "Click **Disconnect** in Camera. Wait for it to finish. Set the desired index from 0 through 20, reconnect and confirm the picture. The robot disconnect button is separate.",
        ),
    ],
)
step(
    "4    Save a known image",
    "Click **Snapshot** and choose a PNG name. The initial suggestion is runs/camera.png. Use separate files for each trial, for example pickup-good-01.png and retrieve-good-01.png. Check that each file opens and that the subject is sharp. A snapshot saves the most recent frame, which can remain visible after disconnection.",
)
step(
    "5    Frame the comparison area",
    "Keep the gripped feature near the centre of the image with stable camera position, exposure and lighting. The green rectangle belongs to this test target. By default, the app compares the middle third in both dimensions. See page 34 to change it. Keep the useful feature visible against both backgrounds.",
)
grid(
    [135],
    """Symptom|Next check
No camera found|Check permission, cable and index. Close other camera applications.
Wrong camera|Disconnect, choose an explicit index and reconnect.
Frozen preview|Check the connection status and confirm the next frame changes.
Snapshot unavailable|Wait for the first frame. Verify write access to the chosen folder.""",
)
note(
    "Preview and automatic inspection are separate",
    "Preview uses a real camera even in Simulation. Automatic checks require Hardware, a running feed, a reference PNG and an enabled comparison. There is no automatic video recording.",
)
end()
page(
    12,
    "Use one known-good reference for both pickup and retrieval. First compare saved images offline. Enable the hardware check only if the two known-good views can be distinguished from empty or misplaced grips.",
)
step(
    "1    Practise with the included targets",
    "From the repository folder, open Python with the project environment. On macOS use .venv/bin/python and on Windows use .venv\\Scripts\\python.exe. Paste the following block, including a final empty line to run the loop. It reads local PNGs only.",
)
code(
    """from pathlib import Path
from PySide6.QtGui import QImage
from electrobot.quality import score
folder = Path("docs/manual/targets")
ref = str(folder / "reference.png")
for path in sorted(folder.glob("*.png")):
    image = QImage(str(path)).convertToFormat(QImage.Format_RGB888)
    print(path.name, round(score(image, ref), 2))
""",
    "python",
)
grid(
    [135, 105],
    """Target|Example score|Interpretation with an illustrative limit of 15
reference.png|3.52|Same target in camera and PNG formats
shifted.png|7.68|Small shift still passes
empty.png|33.13|Missing target exceeds the limit""",
)
md.append(
    "Test images · [Reference](manual/targets/reference.png) · [Shifted](manual/targets/shifted.png) · [Empty](manual/targets/empty.png)"
)
step(
    "2    Repeat with your own PNGs",
    "Use a separate folder, update folder in the example and name one known-good frame reference.png. Collect repeated loaded and empty views under both backgrounds. The app converts the centre crop to 96 × 96 grayscale pixels and averages absolute pixel differences. Lower is closer. Scores can vary with image conversion. A matching frame can score above zero.",
)
step(
    "3    Select a threshold",
    "If the highest good score is below the lowest failed score, try a limit between them and check independent images. If groups overlap, improve framing first. In **Measurement → Quality checks** click **Select reference image…**, set **Mean grayscale limit** and enable **Compare pickup and retrieval**. Keep the reference at a stable local path.",
)
step(
    "4    Verify a single supervised dry rehearsal",
    "Connect the camera first. Hardware checks require a fresh frame before launch, after pickup and after retrieval. The app saves WE-001-pickup.png and WE-001-retrieve.png at their stages. Look for each difference and limit in Activity or events.json. A score above the limit or a fresh-frame timeout of about 3 s stops progress.",
)
note(
    "A failed check leaves the carrier where handling stopped",
    "Do not retry blindly or raise the threshold to bypass a failure. Inspect the physical state and follow page 15. The app does not search for a dropped electrode or retry automatically.",
)
end()
page(
    13,
    "Use Research after the page 9 run. This example compares the signed current peak with the geometric area of a 3 mm exposed disc. The insulating holder diameter is irrelevant to this calculation.",
)
shot("research", "Research view with nine synthetic records and the A1 CV selected", 463)
step(
    "1    Select the run",
    "Click **Refresh** to rebuild the local index. Choose **Three-slot methods** with status **completed** and kind **experiment**. Confirm its timestamp and mode. A rehearsal has no measurement traces.",
)
step(
    "2    Enter the area and analyse",
    "For a 3 mm disc, area = π × (0.15 cm)² = **0.07069 cm²**. Enter this in **Area (cm²)** and click **Analyse**. **Sample** uses each stored area if available. A positive override applies to every row. Analyse after edits.",
)
step(
    "3    Select electrode-001-02-CV",
    "Expect **401 points**, Min I −46.8 µA, Max I +52 µA and E at max I +0.18 V. Max j = 52 ÷ (1000 × 0.07069) = **0.736 mA/cm²**. This is the highest signed value across the entire trace. Use Min I to inspect the most negative current.",
)
step(
    "4    Export report",
    "Choose **Export report** and save the HTML file. It includes the metrics table, area, settings hash and full configuration. Review local paths and device details before sharing. Send the original run folder separately if the recipient needs raw points.",
)
end()
page(
    14,
    "Click Experiment → Run folder to open the latest output or the runs directory before the first result. Each new run has a timestamped folder. Keep the whole folder together.",
)
grid(
    [168],
    """File|Use
settings.json|Full method, device settings, geometry and run name for this run
environment.json|Runtime, package versions, robot adapter and instrument
events.json / events.jsonl|Final event list and incremental log with stage, slot and location
summary.json|Overall status, per-trace completion, point counts and cleanup errors
robot-diagnostics.json|Controller state for hardware runs when available
electrode-001.csv|Single dashboard CV for absolute slot 1
electrode-002-03-CA.csv|Third matching method for slot 2 in a sequence
…-sdk.jsonl|Hardware SDK stream where available
WE-001-pickup.png|Hardware verification image. Retrieval uses the retrieve suffix.""",
)
step(
    "1    Verify provenance before analysis",
    "Check **mode**, **run_type**, **status**, **measurement_performed** and **cleanup_errors**. A failed experiment can contain valid earlier traces. A stopped file can end between samples. If the run failed before a folder was created, check Activity and the diagnostic report.",
)
grid(
    [135],
    """CSV field|Interpretation
time_s|Elapsed method time in seconds. Each trace starts its own time base.
potential_V|Potential in volts. CA stores the commanded hold potential.
current_uA|Current in µA. OCP leaves this column empty.
synthetic|True for simulated measurements. Never combine with lab data.
time_source|protocol, sdk, nominal_cv_step or nominal_lsv_step
technique|CV, LSV, CA or OCP""",
)
step(
    "2    Read the metrics correctly",
    "**Final E** is the last stored potential. **Net Q** is the signed trapezoidal integral of current in µA over seconds, in µC. Sweep times on hardware use nominal step divided by scan rate. CA and OCP use SDK time. Net charge from nominal timing is an estimate. OCP current and charge are blank.",
)
step(
    "3    Audit completeness",
    "Research calculates from the CSV even if the plot is reduced for display. **Complete** requires a completed trace record and matching row count. **Partial or unverified** needs investigation. Preserve original files. Refresh can rebuild runs/index.sqlite from the saved folders.",
)
note(
    "Why there can be three files from a four-row protocol",
    "Method numbers count rows that matched a particular slot. In the example, both A1 LSV and A2 CA have number 03. Use all three identifiers when joining results.",
)
end()
page(
    15,
    "If motion or handling is unexpected, keep clear and follow the lab emergency procedure. Software Stop depends on communication with the controller. It cannot guarantee an immediate physical stop.",
)
step(
    "1    Stop and preserve the evidence",
    "Use **Stop** or **Manual robot → Stop robot**. Do not disconnect a loaded gripper or home through fixtures. Confirm the cell is off and the apparatus is secured before intervention. Save the run folder and open **Robot diagnostic details… → Copy diagnostic report** before clearing an alarm.",
)
grid(
    [146],
    """Look at|What it means
phase|Which action or route segment was being checked
target / actual|Requested destination and latest reported pose
last_query_pose|Last controller test point. It may differ from the destination.
rejected_pose|Explicit rejected sample, if one was reported
alarms / alarm_raw|Decoded codes and the original controller reply
alarm_monitor|Whether the app can currently read alarm state
preflight / fault|Result of the check and the reason progress stopped""",
)
step(
    "2    Distinguish a rejection from an alarm",
    "A stationary target rejection before handling can retain homing if the gripper is empty, the controller reports no alarms and the request was not cancelled. Follow the displayed state. Correct the coordinates and recheck. After a stop, alarm clear or lost reference, home again before motion.",
)
step(
    "3    Account for the electrode",
    "Check the gripper, rack, cell and rinse physically. A hardware interruption can leave **runs/recovery.json** with the last commanded location. Follow local recovery procedures. After returning the electrode to its slot, releasing the gripper and emptying the cell of the working electrode, open **Measurement → Quality checks → Review unresolved electrode location**. Acknowledge only what you verified.",
)
step(
    "4    Return to service",
    "Acknowledgement keeps a recovery-acknowledged.json record and clears fixture verification. For an active controller alarm, resolve its cause, then use **Clear controller alarms**. Inspect the homing sweep and use **Home robot**. Recheck poses, route and grip before a single dry rehearsal. Prepare a new run as on page 35.",
)
step(
    "5    Configure the Home destination if needed",
    "In **Settings → Calibration → Home**, enter XYZ/R or click **Use current homed pose** with an empty, homed robot. **Restore 200, 0, 0, 0** resets the target. Save the settings. Only Home robot initiates the controller routine. This sets its endpoint and leaves the firmware in control of the sweep.",
)
note(
    "If alarm 100 appears during a no-motion check",
    "Record phase, last_query_pose, actual, alarm_raw and query settings. A fault at the end of validation does not identify a failed move. The code alone does not establish a cause.",
)
end()
page(
    16,
    "Settings → Advanced → Workspace → Bounds & checks separates the optional numerical workspace from the controller’s own pose checks. An acceptable endpoint can still have an unacceptable approach.",
)
shot("bounds", "Optional workspace bounds and controller sampling controls")
step(
    "1    Decide whether to restrict the area",
    "**Enforce configured bounds** enables min/max X, Y, Z and radius. Radius is the distance from the robot origin in XY. With enforcement off the stored values remain available. Checking controller pose limits is a separate choice. Keep the controller check on when commissioning.",
)
step(
    "2    Test a simple bounds error in Simulation",
    "Load the A1 example. Enable bounds and set **X maximum** to 205 mm. A1 is at robot X 210 mm. Read the red feedback above the diagram and hover for more details. Restore 300 mm or reload the example. Check the entire route again. Stations can fit while a transfer fails.",
)
step(
    "3    Compare checks",
    "**Check layout from Home** tests the model. **Check planned route · no motion** samples from the homed, idle robot’s pose. The next rehearsal automatically reuses a pass once on the same connection, with unchanged pose, station and route. Activity shows reuse. Check homing clearance separately.",
)
grid(
    [165],
    """Controller & fixtures|Effect
Check controller pose limits|Queries supported firmware. Disabling skips this protection.
Sample spacing|Smaller distances mean more queries along each segment.
Slow probing|Adds 0.5 s spacing and 2 s every 50 queries.
Reuse once within 2 min|Optional for a repeat check or run. Rehearsal needs no toggle.
No-progress timeout|Limits waiting when a commanded move ceases making progress.
Rinse beaker diameter|Legacy layout footprint. Modular diameter lives under Platform.""",
)
note(
    "What a pass means",
    "Motion, gripper commands, faults or lost feedback cancel reuse. Live alarm and bounds checks remain. Sampling cannot rule out collisions or joint limits. Alarm 100 remains unresolved.",
)
end()
page(
    17,
    "Manual robot → Workspace explorer… maps accepted poses at a fixed rotation. You can inspect a saved JSON map offline. A new scan needs supported hardware connected and homed.",
)
shot(
    "explorer",
    "Workspace explorer before a scan with controls for coordinate ranges, views and exports",
    360,
)
step(
    "1    Start with one plane",
    "Enter **X 150 to 250, step 25**, **Y −50 to 50, step 25**, **Z 0 to 0, step 25** and **Fixed R 0°**. Expect 5 × 5 × 1 = **25 queries**. Click **Scan controller · no movement**. These are query examples. The procedure sends no movement or grip command.",
)
step(
    "2    Ask whether a 100 mm stroke fits",
    "Change Z to **−40 through +60** with a 25 mm step. Expect 125 queries. Compare individual Z planes with **All sampled Z heights**. Look for an XY column accepted at every sampled height. Refine near boundaries. The maximum is 5,000 queries per scan.",
)
step(
    "3    Read the sample table",
    "Click XY. Each Z row shows the controller result and its status against the scan bounds. Choose an accepted row, then **Copy selected pose to Manual target · no move**. This only fills in target values. Before any real movement, inspect the path from the current pose.",
)
step(
    "4    Save the evidence",
    "Use **Save JSON…** for later loading or **Export CSV…** for XYZ, rotation, controller result and bounds status. **Stop scan** can leave a partial map. Grey points remain unknown. The station symbols show XY projections only.",
)
end()
page(
    18,
    "Use a scan to narrow the placement search. A scan describes one robot, tool and rotation at particular points in space. Keep the original JSON and repeat the check after changing the setup.",
)
step(
    "1    Load a map",
    "In **Workspace explorer → Load map…**, choose a saved Electrobot workspace JSON. CSV exports are for analysis. Confirm the scan date, XY grid, Z range and R. An older scan may be useful for planning but needs confirmation on the current controller.",
)
step(
    "2    Match the experiment heights",
    "The app uses the lowest of rack grip Z, cell Z and rinse Z up to Travel Z. With all three at −40 and travel at +50, a scan covering −40 through +60 brackets the 90 mm stroke. A single +50 plane cannot establish the other heights.",
)
grid(
    [122],
    """Map feedback|Meaning at the chosen height range and rotation
Green|The supporting XY and Z grid samples are accepted.
Red|At least one supporting sample was rejected.
Grey|Missing data, changed rotation or a position beyond the scanned area.
Between samples|Surrounding grid values are considered. No continuous guarantee.""",
)
step(
    "3    Preview the numerical rectangle",
    "Click **Use this workspace in Settings…**. The app looks for a large rectangular group of supported cells over the required Z span. Compare its X and Y edges with the actual rack exits, both vessels, initial lift and Home. If the region is too small, cancel and refine the scan.",
)
step(
    "4    Apply deliberately",
    "Accept to store the map, replace X/Y limits and set Z limits to the required span. Radial limits remain as entered. Enforcing the numeric bounds remains a separate checkbox. Rack, cell, rinse and Travel Z stay in place. Save the configuration. Recheck readiness after applying.",
)
step(
    "5    Position the rack",
    "For modular racks return to **Platform** and edit each centre and orientation. For a legacy layout choose **Workspace → Workspace map → Fit rack within map…**. Review the proposed grid origin or radial radius and start angle. Spacing and station positions are preserved. Accept only if the physical mounts also fit.",
)
step(
    "6    Recheck the experiment",
    "**Remove saved map** discards the map and retains numerical bounds. Check enforcement and radius limits again. Run a fresh planned route check for the actual queue, including the first approach, rinse and last return.",
)
note(
    "A useful diagnostic",
    "If the controller accepts a sample but Electrobot refuses it, compare the Scan bounds column with today’s configured limits. A loaded map reflects the settings used when it was made.",
)
end()
page(
    19,
    "The compact rehearsal and 32-electrode presets switch to legacy layouts. Save a separate copy of the active modular configuration first. Applying a preset changes settings without commanding a move.",
)
step(
    "1    Try a compact rehearsal in Simulation",
    "Load the A1 simulation file. Use **Manual robot → Home robot** and confirm the empty simulated arm reports (200, 0, 0, 0). In **Settings → Calibration → Layouts & presets**, select **Compact rehearsal from current pose**. It reads a fresh pose and clears the modular platform, transfer plan and readiness.",
)
grid(
    [168, 160],
    """Compact setting|Relative to current pose|At the example Home
First slot|Current XYZ|200, 0, 0
Cell|X + 10|210, 0, 0
Rinse|X + 10 and Y + 10|210, 10, 0
Travel Z and R|Z + 5, retain R|5 mm, 0°
Handling|One slot, one dip|1 s settling, 0.5 s dwell
Velocity and acceleration|Both set to 10|Verify after applying""",
)
step(
    "2    Observe the short path",
    "Choose **Experiment → Robot rehearsal**. Expect short moves, gripper commands and a return to the same simulated slot. Use this preset only for empty-gripper trials in clear space. The 10 mm offsets cannot represent a real beaker layout. Restore the original profile when done.",
)
step(
    "3    Explore legacy geometry",
    "Select **Settings → Platform → Use legacy layout**. In **Calibration → Rack & stations**, Rectangular grid uses First slot X/Y. Columns advance along +X and rows along +Y by Slot pitch. With four columns and 40 mm pitch, slot 6 is 40 mm farther along both axes than slot 1.",
)
step(
    "4    Compare the radial alternative",
    "Select **Radial arcs**. Each column adds Angle step to First angle and each row adds Slot pitch to First radius. **32-electrode screening preset** makes two 16-seat arcs at 210 and 250 mm from −75° to +75° by 10°. It resets station poses and readiness and turns off application bounds. It is separate from four 8-seat modules.",
)
step(
    "5    Switch back",
    "Load the saved modular profile. Alternatively remove any saved legacy transfer plan, then choose **Set up modular platform** to create example positions. Verify all centres and readiness again. The modular rack has a sideways exit. Legacy racks rely on vertical extraction.",
)
note(
    "Choosing a preset",
    "The compact example tests a short movement sequence. The radial example illustrates capacity. Neither proves reach or clearance for your apparatus. Presets can retain earlier protocol rows.",
)
end()
page(
    20,
    "Find a working layout… is a legacy tool. In modular mode it takes you to Platform. The wizard searches for regular radial rows using the connected controller while keeping the taught stations fixed.",
)
side(
    "wizard",
    "Legacy layout wizard with teaching inputs and three tabs",
    260,
    [],
    [
        (
            "1    Teach positions",
            "Start with an idle, empty, homed robot in Hardware. In Manual robot open **Find a working layout…**. Use **Go to Manual robot** to position the tool under supervision. Return and capture each pose.",
        ),
        (
            "2    Confirm measurements",
            "Use **Use current position** for rack pickup Z, cell XYZ, rinse XYZ and clearance Z. Verify common tool R and every height against the real fixtures before confirming. The screenshot shows the dialog offline.",
        ),
    ],
)
step(
    "3    Search for a candidate",
    "Under **Find layout**, enter the requested count and minimum slot spacing. For example, try 16 electrodes and 40 mm if that fits the holders. Click **Find layout · no movement**. Search queries the controller without commanding the robot to move. **Cancel search** leaves the existing profile in place.",
)
step(
    "4    Interpret the preview",
    "The search tests regular front arcs up to four rows, radii 120–340 mm and angles −90° to +90°. It may return fewer slots or fail on an isolated station. Check the rejected lift or stroke before reducing capacity. Green connections represent sampled paths. Inspect the gaps around vessels and the full tool.",
)
step(
    "5    Apply or discard",
    "In **Review and apply**, compare slot count, pitch, heights and routes. Confirm the review and choose **Apply layout and routes**. Save the configuration. Verify the physical placement and both readiness items again. If geometry changes, rerun the search before using a stale plan.",
)
step(
    "6    Manage the plan",
    "A saved plan fixes the transfer paths for its supported geometry and slots. **Remove plan · straight transfers** explicitly discards it. Check direct paths again. Route simplification checks shortcuts in a legacy plan. Continuous motion queues the accepted horizontal segments. These controls solve different problems.",
)
note(
    "If the search is unavailable",
    "Simulation can show the form but cannot query hardware. Confirm the robot is connected, homed, idle and empty. Check controller support and details before retrying.",
)
end()
page(
    21,
    "Use Settings → Advanced → Cell & carrier in a legacy layout. This tool generates a basic central-WE cap. It does not manufacture the modular platform’s stationary electrical contact.",
)
shot("cap", "Legacy beaker, collar, reference and counter electrode dimensions with top view", 459)
step(
    "1    Measure the glassware",
    "Start with the unmodified legacy defaults in Simulation. Example body Ø50, height 70 and measured rim Ø53 mm. Enter the actual largest rim diameter, diametral clearance, skirt wall, skirt depth and plate thickness. With 0.8 mm clearance, the locating skirt has a 53.8 mm internal diameter.",
)
step(
    "2    Check electrode openings",
    "WE means working electrode, RE reference and CE counter. With a 6 mm rod and 0.6 mm WE clearance, the bore is **6.6 mm**. The funnel mouth must exceed the bore and be smaller than the shoulder. Try a 10 mm mouth and 12 mm shoulder. Enter RE and CE opening diameters and their offset from the WE centre.",
)
step(
    "3    Calculate immersion",
    "Enter rod length, tip below shoulder and target immersion. A 50 mm shoulder-to-tip length with a 4 mm plate leaves 46 mm below the plate. For 15 mm immersion, the liquid surface should be 31 mm below the plate underside. Confirm this physically and check tip-to-bottom space. Changing immersion does not fill the beaker or teach the robot.",
)
step(
    "4    Export a trial",
    "Click **Update sketch**, inspect clearances and choose **Export STL + OpenSCAD…** in an empty folder. Keep cell_cap.stl, cell_cap.scad and cap_settings.json together. Check the spout notch, electrode separation, print fit and material compatibility before use.",
)
note(
    "Changing layouts hides some editors",
    "Cell & carrier and Rack design appear in legacy mode. For the eight-seat platform, return to Platform for station envelopes, supports and the fixed rack print package.",
)
end()
page(
    22,
    "Settings → Advanced → Rack design is a legacy editor. Choose Blind sockets for rod storage or Modular lattice for a holder-supported, free-hanging rod. These designs use legacy slot positions.",
)
shot("lattice", "Lattice assembly diagram, printing export and pickup holder controls", 430)
step(
    "1    Decide how many seats to print",
    "Set columns, pitch and slots under Calibration and Experiment. Legacy export fills rows through the last selected slot. With four columns and six electrodes starting at 1 you get eight seats. For **Blind sockets** set clearance, depth, post height, wall, base and margin. Check that the tip stays clear.",
)
step(
    "2    Try a lattice in Simulation",
    "Click **Use lattice & adjust spacing**. Check any widened pitch or angle. In **Pickup holder**, set body, flange, socket insertion and diametral clearance. With a 100 mm rod and 13 mm insertion, enter at least 87 mm below the holder plus any projecting tip. The pad recess, wire passage and screw pilot reserve space for separate hardware.",
)
step(
    "3    Size the top and feet",
    "Under **Top support** set locating depth, recess clearance, thickness, wall and ribs. Add tip clearance and space beyond the flange for fingers. **Feet & printer** sets module size, peg diameter, insertion and clearance, foot base, column, mounting hole and usable bed size. Recheck all tolerances on a coupon.",
)
step(
    "4    Review Assembly notes and export",
    "Choose **Export printing files…**. Read rack_manifest.json for positions and quantities. Lattice exports include ASSEMBLY.md. Match reusable parts by geometry and interface. Check slicer bounds, assemble a dry sample, teach the actual grip Z and repeat the route check after any change.",
)
note(
    "Keep the two rack systems distinct",
    "For fixed eight-seat side-exit modules, choose Platform → Export rack print package. Dry-fit test_print.stl and use the quantity for rack_80_print.stl or rack_100_print.stl.",
)
end()
page(
    23,
    "Begin with the status bar and Experiment → Readiness or Check (n). Hover over validation feedback to see additional issues. On a small screen drag the divider between diagrams and controls.",
)
grid(
    [154],
    """Symptom|First action
Start batch disabled|Check the queue, geometry, robot and potentiostat connections.
Rehearsal disabled|Check the robot, homing, faults, recovery and readiness items.
Protocol is missing|Look for a numbered steps button. It opens the same dialog.
Hardware mode locked|Finish the command and disconnect connected hardware.
No camera picture|Grant camera access, release other applications and select the index.
No fresh camera frame|Inspect the feed, selected PNG and path. Check for an interruption.
No protocol step for WE|Add a matching row using the absolute slot or a wildcard.
OCP cannot start|Put OCP first for each selected slot and verify ordered limits.
No traces recorded|Check rehearsal versus experiment, timestamp and failure stage.
Missing design tabs|Use legacy layout for cap and lattice editing. Back up the profile.
Rack exit blocked|Check the named seat arrow and clear both long edges.
Move rejected|Compare enabled bounds, sampled pose, rotation and vertical span.
Stall or controller alarm|Secure the apparatus, capture diagnostics and follow page 15.""",
)
step(
    "Check the setup before restarting",
    "Identify which slot and method failed. Check whether a carrier is held, resting in the cell or back in the rack. Confirm the cell is off. Preserve data before changing settings. Resolve any recovery marker, restore required homing and repeat the route and dummy checks.",
)
step(
    "What to record for a reproducible issue",
    "Keep the app revision, mode, OS, full configuration, selected queue, method rows, exact message and stage. Include the diagnostic JSON, actual and requested poses, events, summary and any relevant images. Review the files for private information before sharing.",
)
step(
    "Return to a known starting point",
    "In Simulation, reload the A1 example and run a one-slot trial. If this succeeds, add back the modified layout, method and quality settings one at a time. A successful simulation isolates software settings. Hardware still needs its own checks.",
)
link("Repository setup, driver versions and verification instructions", "../README.md")
note(
    "Using the index on pages 24–29",
    "Editor limits show what a field accepts. Cross-field validation, fixture dimensions, controller reach and the approved laboratory procedure impose further constraints.",
)
end()
labels = json.loads((g / "labels.json").read_text())
fields = json.loads((g / "fields.json").read_text())
seen = []


def fieldindex(ids):
    global y
    rows = [["Control", "Configuration key", "Initial value", "Editor range"]]
    for i in ids:
        k = list(labels)[i]
        seen.append(k)
        label, v = labels[k]
        f = fields[k]
        names = {
            "mode": "Device mode",
            "rack_layout": "Arrangement",
            "rack_design": "Design",
            "current_range_ua": "Fixed current range",
            "power_frequency": "Mains frequency",
            "rack_z": "Rack grip Z (mm)",
            "conservative_queries": "Slow probing",
            "reuse_route_check": "Reuse once within 2 min",
            "fixture_verified": "Gripper, seating and dry contact verified",
        }
        label = names.get(k, label)
        if k.startswith("home_"):
            label = "Home " + label
        if isinstance(v, bool):
            rng = "Off / On"
            v = "On" if v else "Off"
        elif isinstance(f, list) and len(f) == 4:
            rng = f"{f[0]:g} to {f[1]:g}"
            v = f"{v:g}" if i != 18 else "Auto"
        elif isinstance(f, list):
            rng = {
                0: "2 modes",
                22: "8 ranges",
                23: "50 / 60 Hz",
                27: "Grid / arcs",
                89: "2 designs",
            }[i]
        else:
            rng = "Text"
            v = v or "Blank"
        rows.append([label, k, str(v), rng])
    md.append(
        "\n".join(
            ["| " + " | ".join(rows[0]) + " |", "| --- | --- | --- | --- |"]
            + ["| " + " | ".join(row) + " |" for row in rows[1:]]
        )
    )
    rh = min(18.6, (777 - y) / len(rows))
    for j, row in enumerate(rows):
        rect(M, y, B, rh, ink if not j else "#EDF4F6" if j % 2 else "#F6F9FA")
        x = M
        for t, ww in zip(row, [183, 138, 111, 91]):
            face = "B" if not j else "A"
            size = min(9.4, (ww - 10) / max(0.1, fm.stringWidth(t, face, 1)))
            if size < 7.4:
                print("SMALL", t, size)
            text(x + 5, y + rh * 0.5 + 3.1, t, size, face, "#FFFFFF" if j == 0 else ink)
            x += ww
        y += rh
    y += 12


page(
    24,
    "The index uses a fresh installation with no saved settings. It pairs each control with its JSON key for reading run records. Initial values can differ from tutorial profiles and previous sessions.",
)
fieldindex(range(24))
step(
    "Where to find these controls",
    "Mode is in the header. Run name through Dwell per dip are on Experiment. Robot port through Camera index are in Settings → Devices. The remaining fields are in Measurement → Defaults.",
)
step(
    "Available choices",
    "Device modes are Simulation and Hardware. Camera Auto is stored as −1. The fixed current ranges in µA are 0.001, 0.01, 0.1, 1, 10, 100, 1,000 and 10,000. Select 50 or 60 Hz for the local supply.",
)
note(
    "Limits can interact",
    "First slot plus electrode count minus one must fit the installed capacity. Valid CV settings require an ordered pair of vertices, start between them and a step within the scan window.",
)
end()
page(
    25,
    "Calibration → Rack & stations, Motion, Readiness and Home. Slot pattern controls apply to legacy layouts. The active platform supplies modular XY. Station values here are robot coordinates in mm.",
)
fieldindex(range(24, 57))
end()
page(
    26,
    "Advanced → Workspace controls optional bounds and controller sampling. Measurement → Quality checks holds image and OCP checks. All distances on this page are in mm unless labelled otherwise.",
)
fieldindex([*range(57, 72), *range(123, 131)])
step(
    "What the stored values mean",
    "The minimum and maximum pairs define a box and a radial band. They affect moves when enforcement is on. The camera reference is a file path. Copy the reference separately and select its new location after moving a setup.",
)
step(
    "How the quality checks interact",
    "Optical comparison operates during hardware handling, including rehearsal. OCP limits apply only when measuring. Either check can stop a hardware run before the electrode is returned. Plan a safe, supervised recovery before enabling either check.",
)
note(
    "Apparent mismatch between diameter fields",
    "The legacy rinse diameter belongs to workspace planning. The modular station uses its own diameter in Platform. Use the actual envelope for the active layout.",
)
end()
page(
    27,
    "Advanced → Cell & carrier and Rack design in legacy mode. Dimensions are millimetres. An editor range is only an input limit. Several geometric and printability checks apply together.",
)
fieldindex(range(72, 96))
step(
    "Interpret clearances consistently",
    "Clearances labelled diametral are added once to the measured diameter. For example, a 6 mm rod and 0.4 mm diametral clearance give a 6.4 mm hole and a nominal gap of 0.2 mm per side.",
)
step(
    "Before exporting",
    "Check the measured rim against body diameter, leave room around all ports and keep the funnel smaller than the shoulder. The locating skirt and fixed-contact cell are separate designs. Check the actual lid before teaching the seat.",
)
end()
page(
    28,
    "Advanced → Rack design → Modular lattice. All dimensions below are mm except the number of slots. Use the actual printable bed area and assembled tip projection.",
)
fieldindex(range(96, 123))
step(
    "Check the support height",
    "The example’s 87 mm hanging length and 10 mm clearance give 97 mm to the seat. The foot height is 97 − 6 + 1.5 = 92.5 mm before the peg. Verify peg clearance, supported wall thickness and grip access after printing.",
)
end()
page(
    29,
    "These controls change with the selected fixture, protocol or task. Dimensions and coordinates are millimetres, angles are degrees and elapsed times are seconds.",
)
grid(
    [158, 171],
    """Platform control|Choices or limits|Meaning
Rack modules|1 to 6 × 8 positions|8 to 48 installed seats
Frame|80 or 100|Deck adds 6 to seat height
Centre X and Y|−550 to 550|Plate coordinates
Rack orientation|0°, 90°, 180°, 270°|Counterclockwise from +X
Robot base plate angle|−180° to 180°|Plate axes to robot axes
Base width and depth|90 to 280 each|Plan footprint
Pedestal|0 to 140|Drawing height only
Cell / rinse diameter|40 to 160|Envelope about the tool axis
Foot to seat / foot to rim|30 to 170|Measured body height
Flange to tip|15 to 150|Longest assembled drop
Unseat lift|15 to 60|Clear the locating feature
Exit length|40 to 100|Travel from seat centre""",
)
grid(
    [155, 172],
    """Tool or dialog|Value or limit|Condition
Manual robot|Jog 0.1 to 20|mm or degrees
Manual target|XYZ −400 to 400|Tool R validated within ±90°
Workspace explorer|From / To −400 to 400|Step 0.5 to 400, R within ±90°
Layout search|1 to 100 electrodes|Minimum spacing 10 to 100
Protocol|1 to 100 steps or empty|Empty uses dashboard CV
Slots|* or absolute numbers 1–100|Only queued slots are visited
CV / LSV|0.0001 to 10 V/s|LSV span at least one step
CA / OCP|0.001 to 86,400 s|Interval no longer than duration
Research area|Sample or up to 10,000 cm²|Five decimal places""",
)
para(
    "Station centres must also transform to robot X and Y within ±400 mm. On the modular plate allow at least 10 mm below the tip. Use only physically verified positions within the controller’s actual reach."
)
note(
    "Point counts and voltage window",
    "The simulator limits each method to 200,000 points. CA and OCP require duration divided by interval below 200,000. The ±3 V software limit is separate from the approved experimental window.",
)
end()
page(
    30,
    "Save a station once, keep the same method for several experiments and change the samples each morning. Start in Simulation with the four-rack profile.",
)
shot("library", "Batch profile selected with the run name change shown before applying it", 353)
step(
    "1    Save the station",
    "Open **Experiment → Library…**. Select **Station** and **Save current as…**. Name the file after the instrument and fixture. It stores the base, geometry, motion, connections and optical calibration. Keep reference PNGs separately.",
)
step(
    "2    Save the protocol and samples",
    "Repeat for **Protocol** to save measurement steps, reference label, timing, rinses and quality rules. Select **Batch** to save the run name, sample metadata and queue. Files in the suggested library folders appear in the list. Use **Browse…** for other folders.",
)
step(
    "3    Preview the changes",
    "Select a file, inspect the differences and choose **Apply selected**. Device mode stays unchanged. Applying a station clears calibration and fixture confirmation. Disconnect before switching connection settings. Reduce the selected queue first if the new station has fewer seats.",
)
note(
    "Save a complete configuration separately",
    "Library files each describe one part. Use Settings → Load configuration for full snapshots such as the supplied simulation examples. Save configuration persists the assembled setup locally.",
)
end()
page(
    31,
    "Use the guide beside Manual robot. It follows the reported pose. You control and supervise every movement. Practise with the simulator before using the physical setup.",
)
shot("guide", "Commissioning checklist and the platform drawing beside the reported pose", 359)
step(
    "1    Open the checklist",
    "Choose **Settings → Platform → Setup guide…**. Select a step and **Open step** to navigate. Check the rack count, base, stations and holder dimensions first.",
)
step(
    "2    Align the plate",
    "Follow page 5. At A1 read the pose and **Capture reported pose**. At A4 check span and height difference. Capture with unchanged orientation. Verify all modules after alignment.",
)
step(
    "3    Record station poses",
    "Teach cell, rinse and travel references. Verify the copied coordinates in Calibration after each capture. Travel copies only Z.",
)
step(
    "4    Review both scopes",
    "On Platform use **Check all seats** for every installed position. Then click **Check layout from Home** for the selected queue. Follow the dashed route and read the reported peak XY radius. A warning identifies the first suspect transfer. Editing the layout clears the preview.",
)
step(
    "5    Interpret the warning",
    "A radius above 340 mm or an absolute XY angle above 135° triggers a geometric warning. The estimate omits coupled joint limits, tool offsets and obstacles. The supplied four-rack layout peaks near 323.2 mm for 32 seats. Previously saved arrangements keep their coordinates.",
)
note(
    "Before physical work",
    "Readiness shows the station revision and changes since the last rehearsal in this mode. Check the controller from the current pose, inspect clearance and rehearse as on page 7.",
)
end()
page(
    32,
    "Example • alternate two pairs of electrodes across a four-rack platform. Save a reproducible manifest with the order and measured properties.",
)
shot("plate", "The selected order is A1, B1, A3, B6. Green seats are included.", 418)
step(
    "1    Choose the order",
    "Load the four-rack example. Open **Experiment → Samples…**. Click **Clear**, then A1, B1, A3 and B6 on the map or in the table. Click **Auto IDs** to fill blank IDs. Paste a spreadsheet block into a metadata cell, or assign group control to A1 and A3 and test to B1 and B6. Shuffle randomizes the selected seats. Slot order sorts them.",
)
step(
    "2    Import or export",
    "Use **Export CSV…** to save the selected rows. **Import CSV…** replaces the table in file order. Slot is required and unique. Use positive areas in cm² and catalyst masses in mg. Omit unknown values. This smaller example selects two seats.",
)
code(
    "slot,id,material,area,group,replicate,mass\nA1,C1,Carbon,0.07069,control,1,0.25\nB1,T1,Carbon,0.07069,test,1,0.25",
    "csv",
)
step(
    "3    Commit the batch",
    "Choose **Use batch**. Return via **Order…**. Editing First rack slot or Electrodes restores consecutive selection. Metadata stays with each physical slot. Verify the summary before starting.",
)
end()
page(
    33,
    "Continue with the four seats on page 32 and two CV cycles. Open Experiment → Protocol. Review the intended steps for each sample before starting.",
)
shot("assignments", "Four samples, six traces and a 180 second acquisition estimate", 395)
step(
    "1    Create two rows",
    "Choose **+ CV** for * and **+ CA** for @test. Set CA duration to 10 s. Use **↑ Up**, **↓ Down** or **Duplicate** on selected rows. Clear **Active** to disable a row. **Matches** counts selected samples. Hover over the count to see the addresses.",
)
step(
    "2    Choose what should stay fixed",
    "Use **1,3** for physical A1 and A3. Use **#1,3** for the first and third entries in the current order. **Use batch positions** prefixes numeric selectors with #. Check those numbers before using it. A selector such as **@test** follows the exact group name through a shuffle.",
)
step(
    "3    Inspect the execution plan",
    "Click **OK** and then the coloured summary above the plot. Each 40 s CV runs once per seat. B1 and B6 also receive CA. The total is 180 s before handling, settling or rinsing. The plan saved in plan.json records the resolved assignments and nominal seconds.",
)
note(
    "After a change",
    "Every selected slot needs a method. If an enabled row matches nobody, inspect the warning before deciding whether to continue. For the page 9 example, #1,3 and #2 move the LSV and CA pattern to another three-sample batch.",
)
end()
page(
    34,
    "Open Experiment → Camera → Inspect… or Settings → Measurement → Quality checks → Calibrate images… . These comparisons work with local PNGs even with the camera disconnected.",
)
shot(
    "vision",
    "Offline comparison with a known good target, an empty frame and two labelled examples",
    400,
)
step(
    "1    Choose a reference",
    "Select **Reference PNG…** and open docs/manual/targets/reference.png. Use **Test PNG…** for empty.png. The orange rectangle starts at the centre third. Drag on either image to change the region. Use **Centre third** to restore it. **Live** returns to the connected feed.",
)
step(
    "2    Test the threshold",
    "Use **Add good grips…** for shifted.png and **Add empty grips…** for empty.png. Select each row. **Use suggestion** sets a midpoint only when the two sets separate. The example gives about 20.4. Use independent real images from pickup and retrieval before enabling a hardware check.",
)
step(
    "3    Apply deliberately",
    "**Apply reference and limit** sets the reference path, region and threshold and clears fixture confirmation. Check the result in Quality checks. Enable **Compare pickup and retrieval** separately. **Save handling photos** also records the return, or collects photos without comparing.",
)
note(
    "Review the evidence",
    "Run review → Photos shows saved frames. Hardware capture needs a fresh frame at each requested stage and can stop the run. The score measures visual change. It cannot verify conductivity or reliably identify a bubble, grip or seat.",
)
end()
page(
    35,
    "Use the failed OCP example on page 10. A completed OCP file can exist even though the carrier never completed its return. Read the status of the whole run first.",
)
shot(
    "recovery",
    "Interrupted simulation with an OCP span failure. All three samples remain outstanding.",
    385,
)
step(
    "1    Open the record",
    "Choose **Run review** in Experiment or select the run in Research and click **Run review**. Inspect the last slot, commanded location, OCP range, image scores, timeline and available diagnostics. Double-click a row under Traces to inspect it in Research. The example stopped at A1 with a complete OCP trace.",
)
step(
    "2    Resolve physical uncertainty",
    "If **Recovery** appears, follow page 15. Confirm physical recovery only after inspecting and securing the real system. The recovery marker can belong to a different run. Clear actual faults and home as required. No review action commands the robot.",
)
step(
    "3    Prepare a new run",
    "**Prepare remaining…** includes every sample without a recorded return and completion. It preserves the original sample assignments by converting the matching steps to physical slots. **Duplicate batch** copies the entire selection. Both use the current station and mode.",
)
note(
    "Check repeated exposure",
    "Partially measured samples restart their entire method sequence. Replace or remove altered samples and reassess the method before running. Review the new queue, reset the tutorial OCP limit and recheck hardware readiness.",
)
end()
page(
    36,
    "Select the completed three-slot simulation on page 9. Choose Research → Compare… . Start with the CV traces. Raw CSV files stay unchanged.",
)
shot("compare", "Three normalized CVs, individual trace selectors and peak metrics", 425)
step(
    "1    Overlay the traces",
    "Use **Add run** for another folder, then **CV → Select method**. Filter by ID, group or replicate. Only visible checked rows count. Choose **mA/cm²** and **Calculate**. The first disc reaches about 0.736 mA/cm². Normalization uses each saved sample area or mass. Use µA for raw current and for opening OCP, displayed in V.",
)
step(
    "2    Compare replicates",
    "Select **Mean ± SD by group** and calculate again. Each group needs one method step and identical protocol and sampling grid. The curve shows the mean. The table gives the means and sample SDs of individual metrics when at least two are available. Confirm that these are independent replicates.",
)
step(
    "3    Export",
    "Select **CSV** for individual and group metrics with analysis settings. Choose **SVG** or **PDF** for the active overlay or map. Only complete traces enter Compare. Check the parent run status. The app separates device modes, techniques and reference labels.",
)
end()
page(
    37,
    "Exploratory analysis • decide which sweep and potential interval answer the scientific question. Validate the choice against the raw data and known standards.",
)
shot("heatmap", "The rack map shows normalized peak current for A1 through A3", 420)
step(
    "1    Locate response differences",
    "Select the three CVs from page 36. Choose **Whole trace**, **maximum** and **Calculate**. Open **Rack map**. Darker seats have higher values on this map. Use one run and one available metric per seat. The map uses robot XY. Each calculation rescales its colours.",
)
step(
    "2    Choose a scan leg",
    "For the example select A1 only, µA and **First rising**. Set E min to 0 V, Max to 0.30 V and the absolute onset threshold to 20 µA. Recalculate. Expect a maximum near 0.18 V. The first in-range point meeting the threshold after a lower point gives onset. A missing crossing stays blank.",
)
step(
    "3    Interpret net charge",
    "The extrema are sampled values. Charge uses the signed trapezoidal sum of raw µA over adjacent in-window time points, in µC. A whole CV includes opposing sweeps. Time may be nominal. No baseline is removed.",
)
step(
    "4    Examine a Tafel region",
    "Choose a single rising or falling leg and narrow the potential range to an independently justified kinetic region. Enter equilibrium potential in V on the same reference scale. Inspect slope in mV per decade, intercept in mV and R². The fit requires at least three same-sign, nonzero samples with varying current.",
)
note(
    "Scope of the fit",
    "The regression uses 1000 × (E − E eq) against log10 of absolute current in the chosen units. No resistance, transport or baseline correction is applied. The synthetic peak illustrates the controls only.",
)
end()
page(
    38,
    "Use Experiment → Run review → Timing after a rehearsal or experiment. The same view is available from Research for runs containing timing.json.",
)
shot(
    "timing",
    "Host elapsed time separated by stage and sample, with simulated returns per hour",
    410,
)
step(
    "1    Find the largest costs",
    "Read the total seconds and number of returns, then compare the largest bars. XY transfer counts horizontal moves. Pickup, insert, retrieve, rinse and return include the remaining handling in each stage. Settling, image checks and acquisition are separate.",
)
step(
    "2    Compare like with like",
    "Duplicate the same batch and change one variable at a time. Compare elapsed seconds, completed samples and per-slot totals. Separate rehearsals from measurements. Check failures and pauses before interpreting a rate.",
)
step(
    "3    Preserve the evidence",
    "Archive timing.json with plan.json, settings.json, raw traces, summary and events. Synthetic timing depends on simulation speed and computer load. Measure actual lab throughput with repeated completed hardware runs.",
)
note(
    "Time sources",
    "The dashboard estimate counts acquisition only. The live clock includes command overhead. The engine records elapsed host time with a monotonic clock, including pauses and driver waits. The CSV time column remains method time.",
)
end()

assert sorted(seen) == sorted(fields)
c.save()
out = "\n\n".join(md).replace("  \n", "\n") + "\n"
(g / "MANUAL.md").write_text(out)
(g / "files").write_text(" ".join(sorted(set(i for i in imgs if folder(i) == "manual"))))
doc = pdf.PdfDocument(g / name)
assert len(doc) == N
for i, p in enumerate(doc):
    p.render(scale=1.05).to_pil().save(g / "review" / f"{i + 1}.png")
