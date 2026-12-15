import csv
import json

from PySide6.QtCore import QRect
from session import g, idle, page, ui, w


def shot(name):
    idle()
    areas = {
        "experiment": (206, 0, 1220, 353),
        "measurement": (212, 103, 1212, 235),
        "platform": (206, 10, 1220, 918),
        "manual": (205, 0, 753, 553),
        "align": (214, 475, 609, 207),
        "teach": (588, 270, 367, 535),
        "calibration": (818, 509, 599, 323),
        "devices": (209, 102, 1215, 234),
        "connect": (206, 0, 1220, 125),
        "readiness": (214, 476, 895, 195),
        "result": (206, 350, 1220, 582),
        "rehearsed": (206, 353, 902, 101),
        "holder": (214, 174, 320, 612),
    }
    if name in areas:
        assert w.grab(QRect(*areas[name])).save(str(g / "details" / (name + ".png")))
    assert w.grab().save(str(g / "images" / (name + ".png")))
    print(name, w.statusBar().currentMessage(), flush=True)


def move(x, y, z, r=0):
    page(1)
    assert w.mode.currentData() == "simulation"
    for f, v in zip(w.target_fields, (x, y, z, r)):
        f.setValue(v)
    w.target_move.click()
    idle()
    assert all(abs(w.current_pose[k] - v) < 0.001 for k, v in zip("xyzr", (x, y, z, r)))


try:
    idle()
    assert w.mode.currentData() == "simulation"
    w.fields["run_name"].setText("A1 first CV")
    for k in ["first_electrode", "electrodes", "cycles"]:
        w.fields[k].setValue(1)
    shot("experiment")
    page(2, 3)
    shot("measurement")
    page(2, 0)
    e = w.platform_editor
    e.resize_rack(0)
    for label, values in [
        ("Robot base", (0, 0)),
        ("Rack A", (-103, -190)),
        ("Cell", (272, -155)),
        ("Rinse", (-272, -155)),
    ]:
        e.select.setCurrentText(label)
        for i, v in enumerate(values):
            e.location(label, i, v)
    for k, v in [("width", 185), ("depth", 170), ("cell_diameter", 110), ("rinse_diameter", 110)]:
        e.change(k, v)
    e.select.setCurrentText("Holder and exit")
    shot("holder")
    e.select.setCurrentText("Rack A")
    s = w.read_settings()
    print(s.platform, s.rack_pose(1), s.rack_pose(4), s.cell_x, s.cell_y, s.rinse_x, s.rinse_y)
    w.submit("check_layout")
    idle()
    assert "nominal layout" in e.report.text(), e.report.text()
    shot("platform")
    page(1)
    w.submit("home")
    idle()
    move(210, -163, -40)
    shot("manual")
    page(2, 1, 0)
    w.capture_reference(1)
    shot("align")
    move(210, -43, -40)
    page(2, 1, 0)
    w.capture_reference(4)
    for i, coords in enumerate([(155, 272, -40), (155, -272, -40), (155, -272, 50)], 1):
        move(*coords)
        w.teach_station.setCurrentIndex(i)
        w.teach_button.click()
        idle()
        if i == 1:
            shot("teach")
    page(2, 1, 0)
    shot("calibration")
    page(2, 0)
    w.submit("check_layout")
    idle()
    assert "nominal layout" in e.report.text()
    w.save_button.click()
    idle()
    data = json.loads((ui.ROOT / "settings.json").read_text())
    assert data["mode"] == "simulation" and not data["calibrated"] and not data["fixture_verified"]
    (g / "A1-simulation.json").write_text(json.dumps(data, indent=2) + "\n")
    page(0)
    for rehearsal in [True, False]:
        (w.rehearse if rehearsal else w.start).click()
        idle()
        report = json.loads((w.output / "summary.json").read_text())
        print(report)
        assert report["mode"] == "simulation" and report["status"] == "completed"
        assert report["measurement_performed"] != rehearsal
        if rehearsal:
            assert not list(w.output.glob("*.csv"))
            shot("rehearsed")
        else:
            rows = list(csv.DictReader((w.output / "electrode-001.csv").open()))
            assert all(row["synthetic"] == "True" for row in rows)
            print(len(rows), rows[0], rows[-1])
            shot("result")
    page(2, 2)
    shot("devices")
    w.mode.setCurrentIndex(w.mode.findData("hardware"))
    idle()
    assert not w.device_state["robot"] and not w.device_state["potentiostat"]
    page(0)
    shot("connect")
    page(2, 1, 3)
    shot("readiness")
finally:
    w.worker.shutdown()
    w.worker.wait()
    if w.history.reader:
        w.history.reader.wait()
