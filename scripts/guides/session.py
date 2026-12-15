"""Common offscreen Qt session. Run via scripts/build_guides.py."""

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from PySide6.QtWidgets import QApplication, QMessageBox

import electrobot.app as ui

g = Path(sys.argv[1])
# Example captures use a private root, a simulated arm and a synthetic camera.
# The connection screen can switch modes but must never connect a physical device.
from electrobot.drivers import DobotRobot, PalmSensPotentiostat


def reject_hardware(*args, **kwargs):
    raise AssertionError("Physical connections disabled in tutorial captures")


DobotRobot.connect = reject_hardware
PalmSensPotentiostat.connect = reject_hardware
tmp = tempfile.TemporaryDirectory()
ui.ROOT = Path(tmp.name)
app = QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(ui.STYLE)
notes = []
QMessageBox.warning = lambda *a: notes.append(a[-1])
w = ui.Window()
w.resize(1440, 960)
w.show()


def idle():
    limit = time.time() + 40
    while w.busy and time.time() < limit:
        app.processEvents()
        time.sleep(0.005)
    for i in range(5):
        app.processEvents()
    assert not w.busy
    assert not notes, notes


def page(i, j=None, k=None):
    w.nav.setCurrentRow(i)
    if j is not None:
        w.settings_tabs.setCurrentIndex(j)
    if k is not None:
        w.robot_sections.setCurrentIndex(k)
    idle()
