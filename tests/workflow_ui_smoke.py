"""Offscreen workflow from non-contiguous seats to a normalized comparison."""
from pathlib import Path
import tempfile,sys,time
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import electrobot.app as ui
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
from electrobot.samples import Plate
from electrobot.analysis_ui import Compare
from electrobot.protocol_ui import SequenceEditor
from electrobot.vision_ui import Vision
from electrobot.commission import route_review

app=QApplication([])
app.setStyle('Fusion')
app.setStyleSheet(ui.STYLE)
warnings=[]
QMessageBox.warning=lambda *args:warnings.append(args[-1])
def wait(predicate):
    limit=time.monotonic()+25
    while not predicate() and time.monotonic()<limit:
        app.processEvents()
        time.sleep(.005)
    for _ in range(5):app.processEvents()
    assert predicate(),warnings

with tempfile.TemporaryDirectory() as temp:
    ui.ROOT=Path(temp)
    w=ui.Window()
    w.show()
    try:
        wait(lambda:not w.busy)
        w.commission()
        w.guide.hide()
        with patch.object(QDialog,'exec',return_value=0):
            w.show_readiness()
        w.device_toggle.click()
        assert w.connect_robot.isVisible()
        w.device_toggle.click()
        assert not w.connect_robot.isVisible()
        plate=Plate(w,w.read_settings())
        plate.show_order([])
        for i in [9,1,3]:
            plate.toggle(i)
            plate.table.item(i-1,4).setText('.07069')
            plate.table.item(i-1,5).setText('Control')
        plate.name()
        s=plate.result_settings()
        assert s.order==[9,1,3]
        assert not route_review(s,True,lambda:None)['warning']
        ed=SequenceEditor(w,s)
        ed.add(dict(method='CV',slots='@Control'))
        ed.table.setCurrentCell(0,1)
        ed.reorder(0)
        ed.table.item(1,1).setText('2')
        ed.relative()
        ed.accept()
        assert ed.rows[1]['slots']=='#2'
        s.sequence=ed.rows
        s.simulation_speed=50
        w.apply_settings(s)
        assert w.plan['count']==4
        assert w.queue_table.item(0,1).text()=='WE-B1'
        vision=Vision(w)
        vision.timer.stop()
        vision.close()
        w.start.click()
        wait(lambda:not w.busy)
        assert w.output and w.progress.value()==3,warnings
        w.analyse_latest()
        wait(lambda:len(w.history.rows)==4 and w.history.isEnabled())
        c=Compare(w.history)
        c.show()
        app.processEvents()
        c.scale.setCurrentIndex(1)
        c.calculate()
        assert len(c.data)==4,c.info.text()
        for kind in ['PDF','SVG','CSV']:
            target=ui.ROOT/('comparison.'+kind.lower())
            c.write(target,kind)
            assert target.stat().st_size>100
        c.find.setText('WE-B1')
        c.calculate()
        assert len(c.data)==1
        c.tabs.setCurrentIndex(1)
        c.write(ui.ROOT/'map.svg','SVG')
        c.close()
        with patch.object(QDialog,'exec',return_value=0):
            w.history.review()
        from PySide6.QtWidgets import QPlainTextEdit
        for name in ("robot-diagnostics.json", "timing.json"):
            (w.output / name).write_text('{"unfinished":')
        def check_warnings(dialog):
            text = " ".join(box.toPlainText() for box in dialog.findChildren(QPlainTextEdit))
            assert "Could not read timing.json" in text
            assert "Could not read robot-diagnostics.json" in text
            assert "Outstanding" in text
            return 0
        with patch.object(QDialog, "exec", check_warnings):
            w.history.review()
        assert not warnings,warnings
        print('Workflow UI passed')
    finally:
        w.worker.shutdown()
        w.worker.wait()
