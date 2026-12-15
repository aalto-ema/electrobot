# Electrobot

Source repository: [aalto-ema/electrobot on GitHub](https://github.com/aalto-ema/electrobot). The project migrated from Aalto GitLab with its Git history preserved.

Licensed under the [MIT License](LICENSE).

PySide6 desktop workbench for a Dobot Magician Lite + MagicBox and PalmSens EmStat4S LR electrochemistry platform. Choose **Simulation** for development on macOS or **Hardware** for lab commissioning. The real drivers target `dobotkit 0.2.0` and `pypalmsens 2.2.0`. Automated checks use device doubles; robot rehearsal has begun in the lab, with reach-limit stopping under investigation. Full robot/potentiostat commissioning is incomplete.

**[Operator manual](docs/MANUAL.md)** · [Printable PDF](docs/Electrobot-manual.pdf) · [Three-slot simulation profile](profiles/three-slot-methods-simulation.json)

Jump to [measurement sequences](docs/MANUAL.md#p9), [OCP screening](docs/MANUAL.md#p10), [camera setup](docs/MANUAL.md#p11), [image comparison](docs/MANUAL.md#p12), [analysis](docs/MANUAL.md#p13), [recovery](docs/MANUAL.md#p15), [workspace mapping](docs/MANUAL.md#p17) or the [field index](docs/MANUAL.md#p24).

**First time using Electrobot?** Follow the [illustrated startup tutorial](docs/FIRST_RUN.md) or [print the seven-page PDF](docs/Electrobot-first-run.pdf). The [A1 simulation profile](profiles/A1-simulation.json) lets you practise with one electrode before setting up the lab hardware.

**Setting up more racks?** Use the [illustrated rack tutorial](docs/RACK_SETUP.md) or [print the A4 guide](docs/Electrobot-rack-setup.pdf). The [simulation profiles](profiles/racks) cover 8, 16, 24 and 32 positions. The guide also shows how to split 40 or 48 samples across two runs.

![Experiment workspace](cad/ui-run.png)

## Install and start

Python 3.11–3.14. From the project folder:

On a new computer, first download the repository:

```sh
git clone https://github.com/aalto-ema/electrobot.git
cd electrobot
```

Then install and start:

```sh
python -m venv .venv
# macOS
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run_app.py
```

Double-click **Start Electrobot.command** on macOS or **Start Electrobot.bat** on Windows after setup. The launchers use `.venv` automatically. Simulation does not import the hardware SDKs or require .NET.

For hardware, additionally install:

```sh
python -m pip install -r requirements-hardware.txt
```

For robot-only use on macOS, install `dobotkit==0.2.0` in the app virtual environment and start DobotLink (5.13.0 tested). Select Hardware and click Connect robot. Local auto discovery selects a single USB serial port. If several are listed, enter the MagicBox `cu.usbmodem…` port in Settings → Devices.

On the Windows lab computer:

- Install the **.NET Desktop Runtime 10.0** matching your Python architecture. The packaged PalmSens Windows runtime configuration requires both `Microsoft.NETCore.App` and `Microsoft.WindowsDesktop.App` 10.0.
- Install the PalmSens USB drivers; PSTrace normally supplies these. Close PSTrace before connecting from Electrobot.
- Start **DobotLink**. `dobotkit` talks to its WebSocket service (default `localhost:9090`); DobotLink relays commands over USB/COM to the arm. Set the correct arm COM port in Settings, or use `auto` when exactly one Dobot is available.
- Connect the camera and allow OS camera access. Windows capture uses DirectShow; macOS uses the default OpenCV backend.

## Before hardware use

Start with an empty gripper and the [commissioning checklist](docs/MANUAL.md#p31).
The default 32-seat layout is an example. Check clearances and teach measured positions.
Controller sampling cannot establish collision clearance. **Stop** issues a software command.
See [hardware evidence and open decisions](docs/PROJECT_STATUS.md), including alarm 100.

## Development

Use the activated project environment for local checks.

```sh
python -m pip install -r requirements-dev.txt
python -m ruff check .
python scripts/check_project.py
```

Use `--unit-only` for the short suite or `--screenshots DIR` to keep UI captures.
The full suite runs four offscreen UI checks with simulation and device doubles.
`requirements-lock.txt` records a macOS environment. Use the requirements files above for installation.

Data stays under `runs/`. Local diagnostics rotate in `logs/electrobot.log`.
Keep calibration, logs and run data private. For troubleshooting see the
[engineering notes](docs/ENGINEERING_NOTES.md), [architecture](docs/ARCHITECTURE.md),
[guide build instructions](docs/BUILD_GUIDES.md) and [contributor conventions](AGENTS.md).
