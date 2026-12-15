import csv
import json
import shutil
import time
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QSpinBox,
    QTabWidget,
)
from session import app, g, idle, notes, page, ui, w

from electrobot.protocol_ui import SequenceEditor


def shot(name, obj=w, box=None):
    idle()
    grab = obj.grab(QRect(*box)) if box else obj.grab()
    print(name, grab.width(), grab.height())
    assert grab.save(str(g / "details" / f"{name}.png"))


def until(fn):
    stop = time.monotonic() + 15
    while not fn() and time.monotonic() < stop:
        app.processEvents()
        time.sleep(0.01)
    idle()
    assert fn()


def load(path):
    with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "JSON")):
        w.load()
    idle()


def record():
    labels = {
        k: [
            f.accessibleName() or k.replace("_", " ").capitalize(),
            f.currentText() if isinstance(f, QComboBox) else getattr(w.s, k),
        ]
        for k, f in w.fields.items()
    }
    (g / "labels.json").write_text(json.dumps(labels))
    ss = {}
    for k, f in w.fields.items():
        vals = (
            (
                f.minimum(),
                f.maximum(),
                f.value(),
                f.decimals() if isinstance(f, QDoubleSpinBox) else 0,
            )
            if isinstance(f, (QSpinBox, QDoubleSpinBox))
            else (
                [f.itemText(i) for i in range(f.count())]
                if isinstance(f, QComboBox)
                else f.isChecked()
                if isinstance(f, QCheckBox)
                else f.text()
            )
        )
        ss[k] = vals
    (g / "fields.json").write_text(json.dumps(ss, indent=2))


class Feed:
    def __init__(self, i, b):
        self.i = i
        self.img = np.full((540, 900, 3), 236, np.uint8)
        cv2.putText(
            self.img,
            "SYNTHETIC TARGET  /  DEVICE 2",
            (60, 86),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.35,
            (68, 66, 21),
            3,
            cv2.LINE_AA,
        )
        cv2.rectangle(self.img, (300, 180), (599, 359), (92, 125, 0), 4)
        cv2.circle(self.img, (450, 270), 63, (80, 80, 40), -1)
        cv2.circle(self.img, (450, 270), 28, (215, 215, 215), -1)
        cv2.putText(
            self.img,
            "CENTRE THIRD",
            (282, 430),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.35,
            (68, 66, 21),
            3,
            cv2.LINE_AA,
        )

    def isOpened(self):
        return self.i == 2

    def read(self):
        return True, self.img.copy()

    def release(self):
        pass


try:
    idle()
    record()
    from PySide6.QtWidgets import QListWidget

    from electrobot.analysis_ui import Compare
    from electrobot.library import export_part
    from electrobot.samples import Plate
    from electrobot.vision_ui import Vision

    def snap(name, call, tab=None, kind=None):
        def expose(d):
            d.show()
            idle()
            if tab is not None:
                d.findChild(QTabWidget).setCurrentIndex(tab)
            if kind:
                d.findChild(QComboBox).setCurrentText(kind)
                d.findChild(QListWidget).setCurrentRow(0)
            shot(name, d)
            d.hide()
            return 0

        with patch.object(QDialog, "exec", expose):
            call()

    page(2, 0)
    w.commission()
    idle()
    w.guide.list.setCurrentRow(2)
    shot("guide", w.guide)
    w.guide.hide()
    page(0)
    plate = Plate(w, w.read_settings())
    plate.show_order([1, 9, 3, 14])
    plate.name()
    for i, slot in enumerate(plate.order):
        for j, t in enumerate(
            ["Carbon", "0.07069", "control" if i % 2 == 0 else "test", str(i // 2 + 1), "0.25"], 3
        ):
            plate.table.item(slot - 1, j).setText(t)
    plate.show()
    shot("plate", plate)
    example = plate.result_settings()
    plate.close()
    w.apply_settings(
        replace(example, sequence=[dict(method="CV", slots="*"), dict(method="CA", slots="@test")])
    )
    idle()
    snap("assignments", w.review_batch)
    folder = ui.ROOT / "library" / "Batch"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "Carbon series.json").write_text(json.dumps(export_part(example, "Batch")))
    w.fields["run_name"].setText("Control test")
    snap("library", w.open_library, kind="Batch")
    page(0)
    path = Path("profiles/A1-simulation.json")
    load(path)
    page(2, 1, 1)
    shot("motion", box=(212, 473, 1200, 344))
    page(2, 1, 4)
    shot("home", box=(212, 473, 1200, 330))
    page(2, 4)
    shot("bounds", box=(212, 473, 1200, 409))
    page(1)
    w.open_workspace_explorer()
    idle()
    ex = w.workspace_explorer
    shot("explorer", ex)
    ex.close()
    page(0)
    with patch.object(cv2, "VideoCapture", Feed):
        w.camera_connect()
        until(lambda: w.last_frame is not None)
        assert "device 2" in w.camera_status.text()
        shot("camera", w.live_tabs)
        with patch.object(
            QFileDialog, "getSaveFileName", return_value=(str(g / "mock.png"), "PNG")
        ):
            w.camera_snapshot()
        a = w.last_frame.copy()
        w.camera_disconnect()
        until(lambda: not w.camera.isRunning())
        w.last_frame = None
    vision = Vision(w)
    vision.reference.image = QImage(str(g / "reference.png"))
    vision.path = "reference.png"
    vision.trials = [("Good", str(g / "shifted.png")), ("Empty", str(g / "empty.png"))]
    vision.evaluate()
    vision.list.setCurrentRow(1)
    for i in range(2):
        item = vision.list.item(i)
        item.setText(item.text().replace(str(g) + "/", ""))
    vision.show()
    shot("vision", vision)
    vision.timer.stop()
    vision.close()
    rows = [
        dict(method="OCP", slots="*", duration=6, interval=0.5),
        dict(method="CV", slots="*"),
        dict(method="LSV", slots="1,3", start=-0.2, end=0.4, rate=0.1),
        dict(method="CA", slots="2", start=0.2, duration=4, interval=0.25),
    ]
    s = replace(
        w.read_settings(),
        run_name="Three-slot methods",
        electrodes=3,
        ocp_check=True,
        ocp_min=0.14,
        ocp_max=0.20,
        ocp_span=0.005,
        simulation_speed=50,
        sequence=rows,
        samples={
            str(i): dict(
                id=f"C-{i}",
                material="Carbon",
                area="0.07069",
                group="control",
                replicate=str(i),
                mass="0.25",
            )
            for i in (1, 2, 3)
        },
    )
    w.apply_settings(s)
    idle()
    ed = SequenceEditor(w, s)
    ed.resize(1190, 330)
    ed.show()
    idle()
    shot("sequence", ed)
    print(ed.estimate.text())
    ed.accept()
    s = w.read_settings().validate_batch()
    profile = g / "three-slot-methods-simulation.json"
    profile.write_text(json.dumps(asdict(s), indent=2) + "\n")
    load(profile)
    page(2, 3)
    w.measurement.setCurrentIndex(1)
    idle()
    shot("qc", box=(212, 139, 1209, 329))
    page(0)
    w.live_tabs.setCurrentIndex(1)
    idle()
    shot("batch", box=(209, 5, 1215, 347))
    w.start.click()
    idle()
    out = w.output
    print("OUT", out)
    r = json.loads((out / "summary.json").read_text())
    print("STATUS", r["status"], len(r["measurements"]))
    assert r["status"] == "completed" and len(r["measurements"]) == 9
    for p in sorted(out.glob("*.csv")):
        rr = list(csv.DictReader(p.open()))
        assert all(t["synthetic"] == "True" for t in rr)
        print(p.name, len(rr), rr[-1]["time_s"])
    shot("activity", w.live_tabs)
    w.show_rack()
    idle()
    rack = [i for i in w.findChildren(QDialog) if i.isVisible()][0]
    shot("rack", rack)
    rack.close()
    page(3)
    h = w.history
    h.refresh()
    until(lambda: h.isEnabled() and h.runs.count() > 0)
    h.area.setValue(0.07069)
    h.load()
    until(lambda: h.isEnabled() and len(h.rows) == 9)
    h.table.setCurrentCell(1, 0)
    shot("research", h)
    with patch.object(
        QFileDialog, "getSaveFileName", return_value=(str(g / "report.html"), "HTML")
    ):
        h.report()
    assert "SHA-256" in (g / "report.html").read_text()
    print([a for a, _ in h.rows][:3])
    compare = Compare(h)
    compare.show()
    idle()
    compare.scale.setCurrentIndex(1)
    compare.calculate()
    assert len(compare.data) == 3, compare.info.text()
    shot("compare", compare)
    for kind in ("CSV", "SVG", "PDF"):
        compare.write(g / ("example." + kind.lower()), kind)
    compare.tabs.setCurrentIndex(1)
    idle()
    compare.fit()
    shot("heatmap", compare.map)
    compare.average.setChecked(True)
    compare.calculate()
    assert len(compare.data) == 4, compare.info.text()
    compare.close()
    snap("timing", lambda: w.run_review(out), 3 if (out / "robot-diagnostics.json").exists() else 2)
    shutil.copytree(out, g / "results" / out.name, dirs_exist_ok=True)
    w.fields["run_name"].setText("OCP stop test")
    page(0)
    w.fields["ocp_span"].setValue(0.001)
    w.start.click()
    try:
        idle()
    except AssertionError:
        assert notes and "OCP outside" in notes[0]
        notes.clear()
    print(json.loads((w.output / "events.json").read_text())[-1])
    assert json.loads((w.output / "summary.json").read_text())["status"] == "failed"
    snap("recovery", lambda: w.run_review(w.output))
    shutil.copytree(w.output, g / "results" / w.output.name)
    load(path)
    w.fields["workspace_enabled"].setChecked(True)
    w.fields["workspace_x_max"].setValue(205)
    idle()
    print("Bounds issues", str(w.validation_issues)[:200])
    assert w.validation_issues
    load(path)
    page(1)
    w.submit("home")
    idle()
    page(2, 1, 2)
    w.preset_button.click()
    idle()
    assert not w.s.platform
    w.open_layout_wizard()
    idle()
    wiz = w.layout_wizard
    shot("wizard", wiz)
    wiz.close()
    page(0)
    w.rehearse.click()
    idle()
    assert json.loads((w.output / "summary.json").read_text())["status"] == "completed"
    page(2, 4)
    w.advanced.setCurrentIndex(1)
    idle()
    shot("cap", box=(212, 143, 1200, 516))
    w.advanced.setCurrentIndex(2)
    idle()
    w.use_lattice()
    idle()
    shot("lattice", box=(212, 151, 1203, 623))
    print("ALL PASSED")
finally:
    w.worker.shutdown()
    w.worker.wait()
    if w.history.reader:
        w.history.reader.wait()
