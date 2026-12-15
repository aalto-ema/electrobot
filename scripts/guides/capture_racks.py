import json
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QRect
from session import g, idle, page, ui, w

from electrobot.config import Settings
from electrobot.engine import Control, Experiment
from electrobot.placement_pdf import export_placement_pdf


def setup(n):
    profile = Path("profiles/racks") / f"{min(n, 4)}-rack-simulation.json"
    s = Settings(**json.loads(profile.read_text()))
    if n > 4:
        s.platform["modules"].extend([[-103, 190, 0], [103, 190, 0]][: n - 4])
        s = replace(s, electrodes=n * 8)
    return s.validate()


if __name__ == "__main__":
    try:
        idle()
        e = w.platform_editor
        for n in range(1, 7):
            s = setup(n)
            profile = g / "profiles" / f"{n}-rack-simulation.json"
            profile.write_text(json.dumps(asdict(s), indent=2) + "\n")
            with patch.object(
                ui.QFileDialog, "getOpenFileName", return_value=(str(profile), "JSON")
            ):
                w.load()
            idle()
            page(2, 0)
            e.select.setCurrentText("Rack " + chr(64 + n))
            w.submit("check_layout")
            idle()
            assert "nominal layout" in e.report.text(), e.report.text()
            s = w.read_settings()
            assert (
                len(s.rack_export_positions()) == 8 * n == s.electrodes and s.mode == "simulation"
            )
            print(n, s.rack_pose(1), s.rack_pose(4), flush=True)
            s.validate()
            for key, box in [("plan", (543, 180, 867, 516)), ("studio", (208, 12, 1212, 912))]:
                assert w.grab(QRect(*box)).save(str(g / "details" / f"{key}{n}.png"))
            if n == 2:
                for comp, file in [
                    ("Robot base", "base"),
                    ("Holder and exit", "holder"),
                    ("Cell", "cell"),
                ]:
                    e.select.setCurrentText(comp)
                    idle()
                    assert w.grab(QRect(220, 180, 317, 648)).save(
                        str(g / "details" / f"{file}.png")
                    )
                page(0)
                w.grab(QRect(215, 151, 290, 206)).save(str(g / "details" / "batch.png"))
                page(2, 0)
            if n <= 4:
                export_placement_pdf(s, g / f"{n}-placement.pdf")
                c = Control()
                c.wait = lambda secs: None
                out, status = Experiment(
                    s, c, lambda evt: None, lambda *a: None, ui.ROOT / "trial", rehearsal=True
                ).run()
                assert status == "completed" and not list(out.glob("*.csv"))
                print("rehearsal ok", n, flush=True)
    finally:
        w.worker.shutdown()
        w.worker.wait()
