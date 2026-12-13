# Electrobot · Your first cyclic voltammogram

[Print the seven-page PDF](Electrobot-first-run.pdf) · [Download the simulation profile](../profiles/A1-simulation.json)

Follow steps 1–5 in Simulation before commissioning hardware in steps 6–7.

## 1. Run your first cyclic voltammogram

Start with one working electrode in slot A1. You will build a small layout, teach its positions, rehearse the transfer and save one simulated cyclic voltammetry (CV) scan.

**Open Electrobot**
Double-click **Start Electrobot.bat** on Windows or **Start Electrobot.command** on macOS. Already installed? Skip the commands. For a new installation, open a terminal with Git and Python 3.11–3.14 available.

```powershell
git clone https://github.com/aalto-ema/electrobot.git
cd electrobot
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
python run_app.py
```

On macOS, use **python3** for python and **.venv/bin/python** in place of .venv\Scripts\python.exe. The launcher uses the project environment.

![Simulation mode, batch of one electrode and CV settings](first-run/experiment.png)

**1    Check the mode before entering values**
Open **Experiment**. Confirm **Simulation** at the top right. Leave the camera disconnected. If you have a lab setup, copy settings.json to a separate file before saving any tutorial changes.

**2    Queue a single electrode**
Name the run **A1 first CV**. Set **First rack slot**, **Electrodes** and **CV cycles** to **1** each. The queue should contain only A1. Leave Protocol empty so the main CV fields apply.

**3    Enter the simulation method**
Use **0.00 V** start/end, **+0.50 V** upper vertex, **−0.50 V** lower vertex and **0.1000 V/s**. Use **2 s** settling, **3** rinse dips and **1 s** dwell. Under **Settings → Measurement → Defaults**, set the potential step to **0.0050 V**.

> **Prefer to start with a working example?**
> In Settings → Load configuration, open profiles/A1-simulation.json. Check Simulation after loading. Go to section 3 to practise teaching or section 5 to run.

## 2. Build the one-rack layout

Open Settings → Platform. These are plate coordinates in millimetres. Use the example only in Simulation. Use Setup guide for the teaching steps. Confirm reach separately.

![One rack, Dobot base, rinse on the left and measurement cell on the right](first-run/platform.png)

**1    Choose one module**
Select **1 × 8 / 8 positions** and **100 mm frames**. For a legacy setup, use **Set up modular platform** first. If a saved plan blocks the switch, back it up and load the tutorial profile from section 1.

**2    Choose each item under Edit component**
Enter the values below in order. The plan updates after each edit. Finish the whole table before investigating temporary overlap warnings.

| Component | Centre X | Centre Y | Other fields in mm unless marked |
| --- | --- | --- | --- |
| Robot base | 0 | 0 | 90° plate angle, 185 × 170, pedestal 20 |
| Rack A | −103 | −190 | Orientation 0° |
| Cell | 272 | −155 | Diameter 110, foot to seat 95 |
| Rinse | −272 | −155 | Diameter 110, foot to rim 85 |
| Holder and exit | — | — | Flange to tip 76, lift 15, exit 40 |

**3    Click Check layout from Home**
Look for **106 mm seat**, **30 mm under tip** and support heights of **11 mm** for the cell and **21 mm** for the rinse. The check tests the selected route against the model. The real controller has not been queried.

## 3. Teach the two rack references

Stay in Simulation. From here on, X, Y and Z are robot tool coordinates in mm. R is rotation in degrees. Use the table below only with the simulated robot.

| Rack reference | X | Y | Z | R | Position on Rack A |
| --- | --- | --- | --- | --- | --- |
| A1 | 210 | −163 | −40 | 0° | First seat in the near row |
| A4 | 210 | −43 | −40 | 0° | Last seat in the same row |

![Manual robot showing the reported A1 pose and target controls](first-run/manual.png)

**1    Home the simulator**
Open **Manual robot**. Click **Home robot** and wait for the displayed pose to settle.

**2    Move to A1**
Under **Move to target**, type all four A1 values. Click **Move to XYZ/R**. Check the large reported values at the top before capturing.

![Capture A1 and Align from A4 buttons in Rack and stations](first-run/align.png)

**3    Capture A1**
Go to **Settings → Calibration → Rack & stations**. Click **1 Capture A1**. The status bar should confirm the capture.

**4    Align from A4**
Return to **Manual robot**. Enter the A4 row and move. Back in the same calibration section, click **2 Align from A4**.

**Check the alignment**
A1 and A4 should be 120 mm apart at the same Z. A successful capture updates the status bar to **Aligned to A1 and A4**. If alignment fails, check the minus signs in Y and Z, read the reported pose, and capture both references again. A1 and A4 must belong to the same module.

> **Why do this before teaching the beakers?**
> Alignment moves the rack and both station coordinates together. Recheck the cell, rinse and travel height whenever you repeat the alignment.

## 4. Teach the cell, rinse and travel height

Continue in Manual robot. These three simulated moves show how to save a reported pose. Direct moves between low targets are for the simulator only.

| Teach station choice | X | Y | Z | R | What it stores |
| --- | --- | --- | --- | --- | --- |
| Cell seating pose | 155 | 272 | −40 | 0° | Holder seated in the cell |
| Rinse dipping pose | 155 | −272 | −40 | 0° | Bottom of each rinse dip |
| Travel height | 155 | −272 | 50 | 0° | Only the transfer Z value |

![Move to target, select Cell seating pose and use current pose](first-run/teach.png)

**1    Move to the first row**
Enter the cell values in **Move to target**, then click **Move to XYZ/R**. Wait until the large reported pose matches. Typing in the fields alone does not move the tool.

**2    Choose the station**
Below the target fields, open **Teach station** and choose **Cell seating pose**.

**3    Copy the reported position**
Click **Use current pose**. Repeat steps 1–3 with **Rinse dipping pose**, then with **Travel height**. The orange marker follows the simulated tool.

![Station coordinates and tool settings after teaching](first-run/calibration.png)

**4    Check the saved values**
Open **Settings → Calibration → Rack & stations**. Compare both station rows with the table. Check **Rack grip Z = −40**, **Travel Z = 50** and **Carrier rotation = 0°**.

**5    Save the setup**
In **Platform**, click **Check layout from Home** again. Resolve any errors, then click **Save configuration**.

> **Check the right height**
> The rack seat is 106 mm above the bench. The simulated pickup Z is −40 mm in robot coordinates. Entering 106 as the grip Z would change the motion.

## 5. Rehearse, then run one CV

Return to Experiment. Confirm Simulation, slot 1, one electrode and one CV cycle. Leave the two hardware readiness boxes unchecked.

**1    Click Robot rehearsal**
Watch the orange tool marker and follow **Activity**. Expect A1 pickup, outward slide, cell placement, retrieval, three dips and return to A1. Wait for **Completed**. A rehearsal creates a run folder without a measurement CSV.

**2    Click Start batch**
Click the green summary and verify one CV at A1. Close the preview and start. Wait for the simulated CV curve and the return to A1. The finished screen should show **Completed**, **1 / 1** and **Done** beside A1. The camera can remain disconnected. The plotted current is synthetic.

![Finished synthetic CV with A1 marked Done and the Run folder button](first-run/result.png)

**3    Open Run folder after the batch**
Each run gets its own timestamped folder under **runs/**. Open **electrode-001.csv** in the latest one. The verified example produced **401 data rows** plus the header. Check that the first and last potentials are 0 V and that the time column runs from 0 to 20 s.

| What to inspect | Expected result for this simulation |
| --- | --- |
| electrode-001.csv | potential_V, current_uA and synthetic = True |
| summary.json | status = completed, measurement_performed = true |
| settings.json | The run’s configuration, including slot 1 and one cycle |

> **If the plot stays empty**
> Choose Start batch after rehearsal. Click Run review for the timeline and timing. Analyse opens the saved traces. On failure check Run status before using any partial data.

## 6. Prepare the Windows lab computer

Switch to the physical platform only after the simulation works. Use measured lab settings and the lab’s approved method. Keep the potentiostat disconnected during the first dry setup.

**1    Install the hardware packages once**
Complete the Windows setup on section 1. In the Electrobot folder run the command below. Install the matching **.NET Desktop Runtime 10.0**, PalmSens USB drivers and DobotLink. Close PSTrace.

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-hardware.txt
```

**2    Replace the demonstration geometry**
With the robot off, lay out one rack and both vessels away from the homing sweep. Secure all fixtures before use. In **Platform**, enter actual centres, base size and orientation, frame height, and the longest measured flange-to-tip drop. Keep both long rack edges clear for the slide. Measure the cell to the holder seat and rinse to the rim. Confirm the tip hangs freely and the computed support heights match the bench.

**3    Set the device connection**
Connect the MagicBox by USB and start **DobotLink**. In **Settings → Devices**, use **auto** if only one robot port is available. Otherwise enter its COM port. For local DobotLink use **localhost** and **9090**. Leave **Potentiostat ID** blank for one instrument.

![DobotLink port, host and WebSocket settings, plus the PalmSens ID field](first-run/devices.png)

**4    Connect the robot only**
Open **Experiment**. Confirm that only A1 is queued. Select **Hardware** at the top right and click **Connect robot**. Check for a connected robot before continuing. Connection does not home the arm.

![Hardware mode before connection, with both connection buttons visible](first-run/connect.png)

**5    Inspect before homing**
Review **Settings → Calibration → Home**. This sets the final pose. The firmware controls the sweep. Inspect it before fixing a rack in place. Ensure the gripper is empty and the full homing path is clear. Then click **Manual robot → Home robot** and wait for the reported pose.

> **Do not copy the example moves to the robot**
> The numbers on sections 2–4 exercise the simulator. The geometry check cannot confirm joint reach or protect against an obstruction. The physical setup still needs commissioning.

## 7. Verify the real setup and run A1

Work with one dummy holder first. Keep the cell output off during handling checks. If the potentiostat is independently controlled, disconnect its working-electrode lead for the dry rehearsal.

**1    Teach measured positions**
Use **Manual robot → Jog** with small steps and a clear approach. Read the actual pose at the gripping height over A1, then capture A1 as on section 3. Retract clear of the rack before crossing to A4. Capture A4. Check the mapped positions against the physical seats.

**2    Teach the three stations**
Use section 4 with measured poses. Lift vertically clear before each transfer. Centre the holder on the **working-electrode opening**, which may be offset from the glass centre. Verify seating and tip clearance. Set the rinse dip using the intended water level. Choose Travel Z with clearance for the hanging tip, cap, leads and neighbouring holders.

**3    Check the route and the dry contact**
On **Experiment**, select slot 1 and one electrode. Open **Settings → Calibration → Readiness** and click **Check planned route · no motion**. This samples reach only. With the setup de-energized, verify grip, retention, release, seating and electrical continuity to the working electrode after release.

![Hardware readiness controls before connection. The route button activates after connection and homing.](first-run/readiness.png)

**4    Rehearse with the dummy**
The screenshot shows a disconnected system. Once homed, tick each readiness box only after verifying it. Save the configuration. Click **Experiment → Robot rehearsal**. Observe pickup, slide, release, retrieval, dips and return. Stop if anything binds, slips or comes close to an obstruction.

**5    Run the approved CV**
With motion stopped, prepare the cell and rinse, place the real electrode in A1 and verify the working, reference and counter leads. Connect the EmStat4S LR by USB and click **Connect potentiostat** on Experiment. Enter the lab-approved potential limits, scan rate and cycle count. Verify the reference, step and current range in **Measurement → Defaults**. Recheck readiness after edits.

**6    Start and inspect**
Click **Start batch**. Watch the entire first run. Confirm physical return, **Done** and a completed summary. Check **synthetic = False** in the measurement CSV. Confirm cell output is off and the gripper empty before disconnecting.

> **If motion stops**
> For a rejected target with homing retained, adjust and recheck. For a real alarm, stop, inspect and secure the electrode. Use Manual robot → Clear controller alarms, then home with an empty gripper and recheck.
