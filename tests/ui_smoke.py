import sys,time,tempfile,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtGui import QImage,QColor
from electrobot.app import Window,STYLE
import electrobot.app as app_module
session=tempfile.TemporaryDirectory()
root_patch=patch.object(app_module,'ROOT',Path(session.name)); root_patch.start()
warnings=[]
QMessageBox.warning=lambda *args: warnings.append(args[-1])
app=QApplication([]); app.setStyle('Fusion'); app.setStyleSheet(STYLE)
w=Window(); w.show()
def idle(timeout=10):
    deadline=time.monotonic()+timeout
    while w.busy and time.monotonic()<deadline:
        app.processEvents(); time.sleep(.01)
    app.processEvents(); assert not w.busy,'Device command did not complete'
idle()
assert 'pypalmsens' not in sys.modules and 'dobotkit' not in sys.modules
assert w.read_settings().electrodes==3
assert w.fields['scan_rate'].isVisible()
assert w.preview.isVisible()
assert w.calibration_diagram.workspace and w.workspace_diagram.workspace
assert not w.fields['rack_pitch'].isVisible()
# Workspace restrictions are explicitly optional, persistent and independent of preflight.
assert not w.fields['workspace_enabled'].isChecked()
assert not w.fields['workspace_x_max'].isEnabled()
assert len(w.read_settings().rack_export_positions())==32
w.nav.setCurrentRow(2)
for width,height,tag in [(1440,960,'platform'),(1120,760,'platform-compact')]:
    w.resize(width,height); app.processEvents()
    assert w.platform_editor.plan.isVisible() and w.width()<=width
    w.grab().save(f'cad/ui-{tag}.png')
w.submit('check_layout'); idle(30)
assert 'nominal layout' in w.platform_editor.report.text()
from electrobot.placement_pdf import export_placement_pdf
assert export_placement_pdf(w.read_settings(),Path(session.name,'plate.pdf')).stat().st_size>1000
w.settings_tabs.setCurrentIndex(1)
w.robot_sections.setCurrentIndex(4); app.processEvents()
assert w.fields['home_x'].isVisible()
w.grab().save('cad/ui-home.png')
w.robot_sections.setCurrentIndex(0)
w.settings_tabs.setCurrentIndex(0)
w.platform_editor.resize_rack(1)
assert len(w.read_settings().rack_export_positions())==16
w.platform_editor.select.setCurrentText('Cell')
w.platform_editor.location('Cell',1,-167)
assert w.read_settings().cell_x==167
w.platform_editor.resize_rack(3)
w.fields['home_x'].setValue(210)
w.submit('home'); idle()
assert w.current_pose['x']==210
w.fields['home_x'].setValue(200)
w.submit('home'); idle()
from electrobot.config import Settings
w.apply_settings(Settings())
initial=w.read_settings()
assert not w.fields['route_simplification'].isChecked() and not w.fields['continuous_motion'].isChecked()
w.fields['calibrated'].setChecked(True)
w.fields['route_simplification'].setChecked(True)
assert not w.fields['calibrated'].isChecked()
w.fields['continuous_motion'].setChecked(True)
assert w.read_settings().route_simplification and w.read_settings().continuous_motion
w.nav.setCurrentRow(2); w.settings_tabs.setCurrentIndex(1); app.processEvents()
w.robot_sections.setCurrentIndex(1); app.processEvents()
assert w.fields['continuous_motion'].isVisible()
w.grab().save('cad/ui-transfer-options.png')
w.resize(1120,760); app.processEvents()
w.robot_sections.setCurrentIndex(1); app.processEvents()
assert w.fields['continuous_motion'].isVisible()
w.grab().save('cad/ui-transfer-options-compact.png')
w.robot_sections.setCurrentIndex(0)
w.resize(1440,960); w.calibration_scroll.verticalScrollBar().setValue(0); w.apply_settings(initial)

w.fields['calibrated'].setChecked(True)
w.fields['workspace_enabled'].setChecked(True)
assert not w.fields['calibrated'].isChecked() and w.fields['workspace_x_max'].isEnabled()
w.fields['cell_x'].setValue(350)
assert any('outside' in m for _,m in w.validation_issues)
w.fields['workspace_enabled'].setChecked(False)
assert not w.validation_issues and w.fields['controller_preflight'].isChecked()
w.apply_settings(initial)
pose_before=dict(w.current_pose)
w.screening_preset_button.click(); app.processEvents()
assert w.read_settings().electrodes==32 and len(w.read_settings().rack_export_positions())==32
assert w.current_pose==pose_before and not w.validation_issues
assert w.queue_table.rowCount()==32
assert not w.fields['calibrated'].isChecked() and not w.fields['fixture_verified'].isChecked()
w.nav.setCurrentRow(2); w.settings_tabs.setCurrentIndex(1); app.processEvents()
w.grab().save('cad/ui-screening-32.png')
w.resize(1120,760); app.processEvents(); w.grab().save('cad/ui-screening-32-compact.png')
w.settings_tabs.setCurrentIndex(4); w.advanced.setCurrentIndex(0); app.processEvents(); w.grab().save('cad/ui-workspace-optional.png')
for axis in ('x','y','z','radius'):
    low,high=[w.fields[f'workspace_{axis}_{end}'] for end in ('min','max')]
    assert low.isVisible() and low.y()==high.y() and low.x()<high.x()
    assert low.width()<w.workspace_scroll.width()/4
assert w.workspace_scroll.horizontalScrollBar().maximum()==0
w.resize(1440,960); w.apply_settings(initial)

for i in range(3):
    w.nav.setCurrentRow(i); app.processEvents(); w.grab().save(str(Path('cad')/f'ui-{i}.png'))
for index in range(w.settings_tabs.count()):
    w.settings_tabs.setCurrentIndex(index); app.processEvents()
    if index<6: w.grab().save(f'cad/ui-settings-{index}.png')
for index,scroll,diagram in ((1,w.calibration_scroll,w.calibration_diagram),(4,w.workspace_scroll,w.workspace_diagram)):
    w.settings_tabs.setCurrentIndex(index); app.processEvents()
    diagram_top=diagram.mapTo(w,diagram.rect().topLeft())
    scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum()); app.processEvents()
    assert diagram.isVisible() and diagram.mapTo(w,diagram.rect().topLeft())==diagram_top
    assert diagram.visibleRegion().boundingRect()==diagram.rect()
    w.grab().save(f'cad/ui-settings-{index}-scrolled.png')
    scroll.verticalScrollBar().setValue(0)
w.nav.setCurrentRow(1); w.submit('jog',(0,1)); idle(); assert w.current_pose['x']==201
assert w.experiment_tracker.pose==w.current_pose==w.manual_tracker.pose
assert any(200<p['x']<201 for p in w.manual_tracker.trail)
assert w.calibration_diagram.pose==w.current_pose==w.workspace_diagram.pose
w.submit('grip',True); idle(); assert w.device_state['holding']
w.submit('grip',False); idle(); assert not w.device_state['holding']
w.submit('move',(201,-65,15,0)); idle()
w.teach_station.setCurrentIndex(0); w.teach_pose(); assert w.fields['rack_x'].value()==201
assert not w.fields['calibrated'].isChecked()
w.nav.setCurrentRow(0); w.fields['electrodes'].setValue(3); w.fields['first_electrode'].setValue(2)
w.fields['simulation_speed'].setValue(100); w.fields['cycles'].setValue(1)
image=QImage(640,360,QImage.Format.Format_RGB32); image.fill(QColor('#253f4b')); w.on_frame(image); w.camera_status.setText('Test image · camera disconnected')
w.start_run(); idle()
assert w.progress.value()==3 and w.state.text()=='Completed'
assert w.start.isEnabled() and len(w.plot.data[2])>0 and set(w.plot.data)=={2,3,4}
assert w.queue_table.item(2,2).text()=='Done'
w.statusBar().clearMessage()
w.grab().save('cad/ui-run.png')
w.resize(1280,900); app.processEvents(); w.grab().save('cad/ui-compact.png')
assert w.width()<=1280 and w.height()<=900,(w.width(),w.height())
w.resize(1120,760); app.processEvents()
assert w.setup_tabs.isVisible()
assert w.batch_group.layout().labelForField(w.fields['run_name']).width()>30
w.resize(1440,960); app.processEvents()
from electrobot.protocol_ui import SequenceEditor
editor=SequenceEditor(w,w.read_settings())
for name in ('OCP','CA','LSV','CV'): editor.add({'method':name})
assert editor.update_estimate()
w.s.sequence=editor.rows
w.fields['electrodes'].setValue(1)
w.start_run(); idle()
assert w.state.text()=='Completed'
w.nav.setCurrentRow(3)
def history_idle():
    deadline=time.monotonic()+5
    while w.history.reader.isRunning() and time.monotonic()<deadline:
        app.processEvents(); time.sleep(.01)
    app.processEvents()
    assert not w.history.reader.isRunning()
history_idle()
w.history.load(); history_idle()
assert len(w.history.rows)==4
report=Path(session.name)/'report.html'
with patch.object(app_module.QFileDialog,'getSaveFileName',return_value=(str(report),'HTML')): w.history.report()
assert 'Settings SHA-256' in report.read_text()
w.nav.setCurrentRow(0)
w.s.sequence=[]
w.fields['electrodes'].setValue(3)
w.fields['simulation_speed'].setValue(1); w.start_run(); w.pause_run(); assert w.paused
w.stop_run(); idle(); assert w.state.text()=='Stopped'
with tempfile.TemporaryDirectory() as d:
    path=Path(d)/'settings.json'
    import electrobot.app as module
    with patch.object(module,'ROOT',Path(d)): w.save()
    config=json.loads(path.read_text()); assert config['first_electrode']==2
    assert config['workspace_enabled'] is False
    w.fields['electrodes'].setValue(1)
    with patch.object(module.QFileDialog,'getOpenFileName',return_value=(str(path),'JSON')): w.load()
    assert w.fields['electrodes'].value()==3
    w.fields['rack_layout'].setCurrentIndex(1)
    assert w.read_settings().rack_layout=='radial'
    assert not w.fields['rack_x'].isEnabled() and w.fields['rack_radius'].isEnabled()
    import math
    w.teach_station.setCurrentIndex(0); w.teach_pose()
    assert abs(w.fields['rack_radius'].value()-math.hypot(w.current_pose['x'],w.current_pose['y']))<.01
    w.fields['safe_z'].setValue(w.current_pose['z']+5)
    w.nav.setCurrentRow(2); w.settings_tabs.setCurrentIndex(1); app.processEvents()
    w.grab().save('cad/ui-radial-settings.png')
    with patch.object(module.QFileDialog,'getSaveFileName',return_value=(str(Path(d)/'placement.pdf'),'PDF')): w.export_placement()
    assert Path(d,'placement.pdf').read_bytes().startswith(b'%PDF')
    with patch.object(module.QFileDialog,'getExistingDirectory',return_value=d): w.export_rack()
    assert Path(d,'electrode_rack.stl').exists() and Path(d,'rack_manifest.json').exists()
    w.settings_tabs.setCurrentIndex(4); w.advanced.setCurrentIndex(2); w.use_lattice(); app.processEvents()
    assert w.rack_sections.currentWidget().isAncestorOf(w.fields['holder_diameter'])
    assert w.read_settings().rack_design=='lattice' and w.holder_group.isEnabled() and not w.socket_group.isEnabled()
    assert not any('Rack slots need' in m for _,m in w.validation_issues)
    before=w.fields['holder_diameter'].value(); w.fields['holder_diameter'].setValue(before+2)
    assert w.rack_diagram.settings.holder_diameter==before+2
    assert any('Rack slots need' in m for _,m in w.validation_issues)
    w.use_lattice(); app.processEvents()
    assert not any('Rack slots need' in m for _,m in w.validation_issues)
    w.grab().save('cad/ui-rack-design.png')
    top=w.rack_diagram.mapTo(w,w.rack_diagram.rect().topLeft())
    w.rack_scroll.verticalScrollBar().setValue(w.rack_scroll.verticalScrollBar().maximum()); app.processEvents()
    assert w.rack_diagram.mapTo(w,w.rack_diagram.rect().topLeft())==top
    w.grab().save('cad/ui-rack-design-scrolled.png')
    with patch.object(module.QFileDialog,'getExistingDirectory',return_value=d): w.export_rack()
    meta=json.loads(Path(d,'rack_manifest.json').read_text())
    assert meta['design']=='collar-supported modular lattice' and Path(d,'rack_foot.stl').exists() and Path(d,'pickup_holder.stl').exists()
    with patch.object(module.QFileDialog,'getSaveFileName',return_value=(str(Path(d)/'lattice-placement.pdf'),'PDF')): w.export_placement()
    assert Path(d,'lattice-placement.pdf').read_bytes().startswith(b'%PDF')
    profile=Path(d,'lattice-profile'); profile.mkdir()
    with patch.object(module,'ROOT',profile): w.save()
    w.fields['holder_diameter'].setValue(18)
    with patch.object(module.QFileDialog,'getOpenFileName',return_value=(str(profile/'settings.json'),'JSON')): w.load()
    assert w.rack_sections.currentWidget().isAncestorOf(w.fields['holder_diameter'])
    assert w.read_settings().rack_design=='lattice' and w.fields['holder_diameter'].value()==before+2
    with patch.object(module.QFileDialog,'getOpenFileName',return_value=(str(path),'JSON')): w.load()
    w.fields['rack_layout'].setCurrentIndex(0); w.nav.setCurrentRow(0)
# Hardware mode must not implicitly connect, home or move either device.
w.mode.setCurrentIndex(1); idle(); assert not w.device_state['robot'] and not w.device_state['potentiostat']
assert not w.start.isEnabled() and not w.device_state['homed']
w.grab().save('cad/ui-hardware.png')
w.mode.setCurrentIndex(0); idle()
w.close(); deadline=time.monotonic()+3
while w.worker.isRunning() and time.monotonic()<deadline:
    app.processEvents(); time.sleep(.01)
app.processEvents(); assert not w.worker.isRunning()
assert not warnings,warnings
root_patch.stop(); session.cleanup()
print('UI: layout, shared camera, manual jog/grip/teach, batch, pause/stop, profile roundtrip, mode isolation and shutdown passed')
