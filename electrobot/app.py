import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QLabel,QVBoxLayout,QHBoxLayout,QListWidget,QStackedWidget,QGroupBox,QFormLayout,
    QDoubleSpinBox,QSpinBox,QLineEdit,QComboBox,QCheckBox,QFileDialog,QMessageBox,QTableWidgetItem)
from .config import Settings
from .records import read_events, read_summary, save_settings
from .worker import DeviceWorker,recovery
from .camera import CameraWorker
from .widgets import STYLE,button

ROOT=Path(__file__).resolve().parent.parent

class Window(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('Electrobot · Electrochemistry Workbench')
        self.resize(1440,960); self.setMinimumSize(1120,760)
        self.workspace_explorer=None; self.layout_wizard=None; self.active_command=None
        from .platform_geometry import preset
        self.first_reference=None
        self.s=preset(Settings()); self.fields={}; self.busy=False; self.running_batch=False
        self.paused=False; self.camera=None; self.last_frame=None; self.output=None
        self._close_pending=False; self._shutdown_sent=False; self.current_pose=None; self.robot_diagnostics={}
        self.device_state={'robot':False,'potentiostat':False,'homed':False,'holding':False}
        if (ROOT/'settings.json').exists():
            try: self.s=Settings(**json.loads((ROOT/'settings.json').read_text())).validate()
            except Exception as exc:
                logging.getLogger(__name__).exception("Invalid local configuration")
                self.s=preset(Settings())
                self.load_error=str(exc)
        # Device mode is deliberately selected each session; loading a profile never connects hardware.
        self.s.mode='simulation'
        base=QWidget(); self.setCentralWidget(base); shell=QHBoxLayout(base)
        shell.setContentsMargins(0,0,0,0); shell.setSpacing(0)
        sidebar=QWidget(); self.sidebar=sidebar; sidebar.setObjectName('sidebar'); sidebar.setFixedWidth(195)
        sl=QVBoxLayout(sidebar); sl.setContentsMargins(20,30,20,24)
        brand=QLabel('electrobot'); self.brand=brand; brand.setObjectName('brand'); sl.addWidget(brand)
        subtitle=QLabel('ELECTROCHEMISTRY\nWORKBENCH'); subtitle.setObjectName('navsub'); sl.addWidget(subtitle); sl.addSpacing(30)
        self.nav=QListWidget(); self.nav.addItems(['Experiment','Manual robot','Settings']); sl.addWidget(self.nav)
        self.sidebar_status=QLabel('Simulation\nNo physical commands'); self.sidebar_status.setObjectName('navsub'); self.sidebar_status.setWordWrap(True); sl.addWidget(self.sidebar_status)
        shell.addWidget(sidebar); content=QWidget(); main=QVBoxLayout(content); main.setContentsMargins(24,22,24,16); main.setSpacing(14)
        header=QHBoxLayout(); self.heading=QLabel('Experiment'); self.heading.setObjectName('heading'); header.addWidget(self.heading); header.addStretch()
        header.addWidget(QLabel('Device mode')); self.mode=QComboBox(); self.mode.addItem('Simulation','simulation'); self.mode.addItem('Hardware','hardware'); self.fields['mode']=self.mode
        header.addWidget(self.mode); self.badge=QLabel('● SIMULATION'); self.badge.setObjectName('badge'); header.addWidget(self.badge); main.addLayout(header)
        self.pages=QStackedWidget(); main.addWidget(self.pages); shell.addWidget(content)
        self.health=QLabel(); header.insertWidget(1,self.health)
        from . import experiment_page, manual_page, settings_page
        experiment_page.build(self)
        manual_page.build(self)
        settings_page.build(self)
        from .research import History
        self.history=History(ROOT/'runs')
        self.pages.addWidget(self.history)
        self.nav.addItem('Research')
        for key in ('home_x','home_y','home_z','home_r','rack_x','rack_y','rack_z','rack_pitch','rack_columns','rack_radius','rack_start_angle','rack_angle_step','cell_x','cell_y','cell_z',
                    'rinse_x','rinse_y','rinse_z','safe_z','tool_r',
                    'workspace_x_min','workspace_x_max','workspace_y_min','workspace_y_max',
                    'workspace_z_min','workspace_z_max','workspace_radius_min','workspace_radius_max'):
            self.fields[key].valueChanged.connect(lambda:self.fields['calibrated'].setChecked(False))
        for key in ('route_simplification','continuous_motion'):
            self.fields[key].toggled.connect(lambda:self.fields['calibrated'].setChecked(False))
        self.fields['workspace_enabled'].toggled.connect(lambda:self.fields['calibrated'].setChecked(False))
        self.fields['rack_layout'].currentIndexChanged.connect(lambda:self.fields['calibrated'].setChecked(False))
        for key in ('rod_diameter','rod_length','shoulder_diameter','tip_below_shoulder',
                    'cap_thickness','we_clearance','funnel_diameter','rack_socket_clearance','rack_socket_depth','rack_post_height','rack_socket_wall','rack_base_thickness','rack_margin'):
            self.fields[key].valueChanged.connect(lambda:self.fields['fixture_verified'].setChecked(False))
        for key,f in self.fields.items():
            if key.startswith('holder_') or key in ('rack_holder_clearance','rack_seat_depth','rack_deck_thickness','rack_seat_wall','rack_rib_width','rack_hanging_length','rack_tip_clearance','rack_gripper_gap','rack_module_slots','rack_peg_diameter','rack_peg_clearance','rack_peg_length','rack_foot_base','rack_foot_column_diameter','rack_foot_mount_hole'):
                f.valueChanged.connect(lambda:self.fields['fixture_verified'].setChecked(False))
        self.fields['rack_design'].currentIndexChanged.connect(lambda:self.fields['fixture_verified'].setChecked(False))
        for key in ('electrodes','first_electrode'):
            self.fields[key].valueChanged.connect(self.simple_queue)
        self.prepare_queue()
        for f in self.fields.values():
            signal=f.valueChanged if isinstance(f,(QSpinBox,QDoubleSpinBox)) else f.toggled if isinstance(f,QCheckBox) else f.currentIndexChanged if isinstance(f,QComboBox) else f.textChanged
            signal.connect(self.update_calibration_feedback)
        self.fields['calibrated'].toggled.connect(self.refresh_controls)
        self.fields['fixture_verified'].toggled.connect(self.refresh_controls)
        for key in ('robot_port','robot_host','robot_ws_port','controller_preflight','reachability_step','position_tolerance','rotation_tolerance','robot_direct_speed'):
            f=self.fields[key]
            changed=f.textChanged if isinstance(f,QLineEdit) else f.toggled if isinstance(f,QCheckBox) else f.valueChanged
            changed.connect(lambda *_:self.fields['calibrated'].setChecked(False))
            if key in ('robot_port','robot_host','robot_ws_port'):
                changed.connect(lambda *_:self.fields['fixture_verified'].setChecked(False))
        self.nav.currentRowChanged.connect(self.change_page); self.nav.setCurrentRow(0)
        self.worker=DeviceWorker(ROOT/'runs'); self.worker.state.connect(self.on_devices)
        self.worker.diagnostic.connect(self.on_diagnostic)
        self.worker.workspace_sample.connect(self.on_workspace_sample)
        self.worker.layout_review.connect(self.reviewed)
        self.worker.layout_event.connect(self.on_layout_event)
        self.worker.pose.connect(self.on_pose); self.worker.event.connect(self.on_event)
        self.worker.point.connect(self.plot.add); self.worker.result.connect(self.on_result)
        self.worker.completed.connect(self.on_completed); self.worker.finished.connect(self.on_worker_finished); self.worker.start()
        self.mode.currentIndexChanged.connect(self.change_mode)
        self.timer=QTimer(self); self.timer.timeout.connect(lambda:self.plot.update() if self.plot.dirty else None); self.timer.start(100)
        self.validation_issues=[]; self.update_calibration_feedback()
        self.refresh_controls(); self.submit('configure')
        if hasattr(self,'load_error'): self.statusBar().showMessage('Saved settings could not load; using defaults: '+self.load_error)

    def note(self,text):
        l=QLabel(text); l.setWordWrap(True); l.setObjectName('note'); return l
    def page(self):
        w=QWidget(); l=QVBoxLayout(w); l.setContentsMargins(0,0,0,0); l.setSpacing(14); self.pages.addWidget(w); return w,l
    def change_page(self,index):
        if index==3 and self.history.runs.count()==0: self.history.refresh()
        self.health.setVisible(index!=0)
        self.pages.setCurrentIndex(index); self.heading.setText(self.nav.item(index).text())
    def field(self,form,key,label,minimum=None,maximum=None,decimals=None):
        value=getattr(self.s,key)
        if isinstance(value,bool): f=QCheckBox(); f.setChecked(value)
        elif isinstance(value,int):
            f=QSpinBox(); f.setRange(int(minimum if minimum is not None else 1),int(maximum or 100)); f.setValue(value)
        elif isinstance(value,float):
            f=QDoubleSpinBox(); f.setDecimals(decimals if decimals is not None else (4 if key in ('step_v','scan_rate') else 2))
            f.setRange(minimum if minimum is not None else .01,maximum or 10000); f.setValue(value)
            f.setSingleStep(.01 if key.endswith('_v') or key=='scan_rate' else 1)
        else: f=QLineEdit(value)
        f.setMinimumWidth(110)
        self.fields[key]=f
        if form is not None: form.addRow(label,f)
        f.setAccessibleName(label)
        return f
    def settings_group(self,title,items):
        g=QGroupBox(title); f=QFormLayout(g); f.setContentsMargins(16,24,16,16); f.setVerticalSpacing(10)
        for item in items: self.field(f,*item)
        return g
    def combo_field(self,form,key,label,options):
        f=QComboBox()
        for text,value in options: f.addItem(text,value)
        f.setCurrentIndex(f.findData(getattr(self.s,key))); self.fields[key]=f; form.addRow(label,f); return f
    def read_settings(self,validate=True):
        values=asdict(self.s)
        for key,f in self.fields.items():
            if isinstance(f,QCheckBox): values[key]=f.isChecked()
            elif isinstance(f,QComboBox): values[key]=f.currentData()
            elif isinstance(f,(QSpinBox,QDoubleSpinBox)): values[key]=f.value()
            else: values[key]=f.text()
        values['end_v']=values['start_v']  # Native PalmSens CV returns to begin potential.
        return Settings(**values).validate() if validate else Settings(**values)
    def apply_settings(self,s):
        connection_keys=[]
        if self.device_state.get('robot'):
            connection_keys.extend(('robot_port','robot_host','robot_ws_port','robot_timeout'))
        if self.device_state.get('potentiostat'): connection_keys.append('potentiostat_id')
        for key in connection_keys:
            field=self.fields[key]
            value=field.value() if isinstance(field,(QSpinBox,QDoubleSpinBox)) else field.text()
            if value!=getattr(s,key):
                raise ValueError('Disconnect devices before loading a different connection profile')
        for key,f in self.fields.items():
            if key=='mode': continue
            f.blockSignals(True)
            try:
                if isinstance(f,QCheckBox): f.setChecked(getattr(s,key))
                elif isinstance(f,QComboBox): f.setCurrentIndex(f.findData(getattr(s,key)))
                elif isinstance(f,(QSpinBox,QDoubleSpinBox)): f.setValue(getattr(s,key))
                else: f.setText(getattr(s,key))
            finally: f.blockSignals(False)
        s.mode=self.mode.currentData(); self.s=s; self.first_reference=None; self.platform_editor.reload(); self.update_sketch(); self.prepare_queue(); self.update_calibration_feedback()
    def update_calibration_feedback(self,*args,invalidate=True):
        if not hasattr(self,'workspace_diagram'): return
        s=self.read_settings(validate=False)
        from .library import GROUPS
        route_key=json.dumps([s.mode,s.slots(),s.rinse_dips,{k:v for k,v in asdict(s).items() if k in GROUPS['Station']}],sort_keys=True)
        changed=getattr(self,'route_key',None)!=route_key
        self.route_key=route_key
        if changed:
            self.platform_editor.review=None
            self.statusBar().clearMessage()
        if self.robot_diagnostics and invalidate and changed:
            self._route_stale=True
            self.robot_diagnostics['preflight']='Not checked for current settings'
            self.update_diagnostic_labels()
        self.update_summary(s)
        self.sketch.s=s
        self.sketch.update()
        self.update_map_feedback(s)
        if hasattr(self,'plan_feedback'):
            self.plan_feedback.setText(('Saved controller-sampled transfer network; rehearsal and experiments use its waypoints.' if s.transfer_plan else 'No transfer plan saved; transfers use straight lines.'))
        self.validation_issues=s.calibration_issues()
        if hasattr(self,'platform_editor'):
            self.platform_editor.refresh(s,self.validation_issues)
            self.module_teach.setVisible(bool(s.platform))
            self.platform_editor.plan.update()
            self.legacy_rack.setVisible(not s.platform)
            self.advanced.setTabVisible(2,not s.platform)
            self.advanced.setTabVisible(1,not s.platform)
            self.home_note.setText('Home target  '+', '.join(f'{a.upper()} {getattr(s,"home_"+a):g}' for a in 'xyzr')+'   ·   Calibration → Home. Inspect the full homing path before use.')
        try: s.validate()
        except ValueError as exc:
            if not self.validation_issues: self.validation_issues=[((),str(exc))]
        for diagram in (self.calibration_diagram,self.workspace_diagram,self.experiment_tracker,self.manual_tracker,self.rack_diagram): diagram.set_settings(s)
        bad={key for keys,_ in self.validation_issues for key in keys}
        for key,f in self.fields.items():
            f.setStyleSheet('border: 2px solid #c34848;' if key in bad else '')
        messages=list(dict.fromkeys(message for _,message in self.validation_issues))
        if self.robot_diagnostics.get('fault'): messages.append(self.robot_diagnostics['fault'])
        text=('Check settings:\n'+'\n'.join('• '+m for m in messages[:12])+(f'\n… {len(messages)-12} more issues' if len(messages)>12 else '')) if messages else '✓ Dimensions and selected route endpoints are compatible. Physical clearance still needs verification.'
        for label in (self.calibration_feedback,self.workspace_feedback,self.rack_feedback):
            label.setToolTip(text if messages else '')
            summary=messages[0].splitlines()[0] if messages else text
            if len(messages)>1: summary+=f'  ·  +{len(messages)-1} more (hover for details)'
            label.setText(summary)
            label.setStyleSheet('color: #b53636;' if messages else 'color: #08796f;')
        if hasattr(self,'worker'): self.refresh_controls()

    def compact_rehearsal_preset(self):
        if self.busy: return
        if self.device_state.get('holding'): return
        self.submit('rehearsal_pose')

    def apply_compact_rehearsal(self,pose):
        if pose is None: return
        from dataclasses import replace
        s=replace(self.read_settings(validate=False),platform={},transfer_plan={},run_name='Compact empty-gripper rehearsal',
            order=[],samples={},first_electrode=1,electrodes=1,rack_columns=1 if self.s.platform else self.s.rack_columns,rack_layout='rectangular',rack_x=pose['x'],rack_y=pose['y'],rack_z=pose['z'],
            cell_x=pose['x']+10,cell_y=pose['y'],cell_z=pose['z'],
            rinse_x=pose['x']+10,rinse_y=pose['y']+10,rinse_z=pose['z'],
            safe_z=pose['z']+5,tool_r=pose['r'],robot_velocity=10,robot_acceleration=10,
            settle=1,rinse_dips=1,rinse_dwell=.5,calibrated=False,fixture_verified=False)
        issues=s.calibration_issues()
        try:
            s.validate()
            if issues: raise ValueError('\n'.join(dict.fromkeys(m for _,m in issues)))
        except ValueError as exc:
            self.statusBar().showMessage('Preset not applied: '+str(exc))
            self.calibration_feedback.setText('Preset not applied from the current pose:\n'+str(exc))
            self.calibration_feedback.setStyleSheet('color: #b53636;'); return
        self.apply_settings(s)
        self.statusBar().showMessage('Compact preset applied from fresh pose; no movement commanded. Verify the empty route before marking readiness.')

    def apply_screening_preset(self):
        if self.busy or self.device_state.get('holding'): return
        s=self.read_settings(validate=False).screening_preset()
        try:
            s.validate()
            issues=s.calibration_issues()
            if issues: raise ValueError('\n'.join(dict.fromkeys(m for _,m in issues)))
        except ValueError as exc:
            self.statusBar().showMessage('32-electrode preset not applied: '+str(exc)); return
        self.apply_settings(s)
        self.statusBar().showMessage('Provisional 32-slot layout applied; no movement. Teach station Z and verify the route before hardware use.')

    def open_library(self):
        if self.busy:return
        from .library import manage
        manage(self,ROOT)

    def save_atomic(self,path):
        save_settings(path, self.s)

    def save(self):
        try:
            self.s=self.read_settings(); self.platform_editor.p=self.s.platform; self.save_atomic(ROOT/'settings.json')
            self.statusBar().showMessage('Configuration saved'); self.update_sketch()
        except Exception as exc: QMessageBox.warning(self,'Check settings',str(exc))
    def load(self):
        name,_=QFileDialog.getOpenFileName(self,'Load configuration',str(ROOT),'JSON (*.json)')
        if name:
            try: self.apply_settings(Settings(**json.loads(Path(name).read_text())).validate())
            except Exception as exc: QMessageBox.warning(self,'Cannot load configuration',str(exc))

    def commission(self):
        if not hasattr(self,'guide'):
            from .commission import Guide
            self.guide=Guide(self)
        self.guide.refresh()
        self.guide.show()
        self.guide.raise_()

    def reviewed(self,result):
        self.platform_editor.review=result
        self.platform_editor.plan.update()
        self.platform_editor.report.setStyleSheet('color:'+('#aa3827' if result['warning'] else '#23566b'))

    def set_home(self,pose):
        for axis,value in zip('xyzr',pose):
            self.fields['home_'+axis].setValue(value)

    def teaching_pose(self):
        if self.busy or not self.current_pose or not self.device_state.get('homed') or self.device_state.get('holding'):
            raise ValueError('Use a connected, homed robot with an empty gripper and read its pose first.')
        return tuple(self.current_pose[k] for k in 'xyzr')

    def copy_home(self):
        try: self.set_home(self.teaching_pose())
        except ValueError as exc: QMessageBox.warning(self,'Home',str(exc))

    def capture_reference(self,index):
        from .platform_geometry import teach
        try:
            pose=self.teaching_pose()
            if index==1:
                self.first_reference=(self.mode.currentData(),pose)
                self.statusBar().showMessage('A1 captured. Position the tool at A4 to finish alignment.')
                return True
            if not self.first_reference or self.first_reference[0]!=self.mode.currentData():
                raise ValueError('Capture A1 first.')
            aligned=teach(self.read_settings(False),self.first_reference[1],pose)
            if not all(abs(v)<=400 for v in (aligned.cell_x,aligned.cell_y,aligned.rinse_x,aligned.rinse_y)):
                raise ValueError('Alignment puts a station beyond the ±400 mm position editor.')
            self.apply_settings(aligned)
            self.statusBar().showMessage('Aligned to A1 and A4. Verify all stations and clearances.')
            return True
        except ValueError as exc:
            QMessageBox.warning(self,'Rack alignment',str(exc))

    def vision(self):
        if self.busy:return
        from .vision_ui import Vision
        dialog=Vision(self)
        dialog.exec()
        dialog.timer.stop()
        dialog.deleteLater()

    def choose_reference(self):
        path,_=QFileDialog.getOpenFileName(self,'Successful pickup image','','Images (*.png *.jpg)')
        if path: self.fields['pickup_reference'].setText(path)

    def recover_location(self):
        path=ROOT/'runs'/'recovery.json'
        if not path.exists():
            QMessageBox.information(self,'Recovery','No unresolved electrode recorded.')
            return
        if self.busy or self.device_state.get('holding'):
            QMessageBox.warning(self,'Recovery','Stop and secure the electrode before acknowledging recovery.')
            return
        if QMessageBox.question(self,'Confirm physical recovery',path.read_text()+'\nIs the cell empty, gripper released and electrode returned to its rack slot?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            path.replace(path.with_name('recovery-acknowledged.json'))
            self.fields['fixture_verified'].setChecked(False)
            self.refresh_controls()

    def use_lattice(self):
        from dataclasses import replace
        import math
        s=replace(self.read_settings(validate=False),rack_design='lattice',calibrated=False,fixture_verified=False)
        separation=s.lattice_dimensions()['separation']+.5
        s.rack_pitch=max(s.rack_pitch,separation)
        if s.rack_layout=='radial':
            if separation>=2*s.rack_radius:
                self.statusBar().showMessage('Rack radius is too small for holder spacing'); return
            s.rack_angle_step=max(s.rack_angle_step,math.degrees(2*math.asin(separation/(2*s.rack_radius))))
        self.apply_settings(s)
        self.statusBar().showMessage('Lattice selected; spacing widened if needed. No movement commanded. Check workspace and teach rack Z after assembly.')

    def submit(self,command,payload=None):
        if self.busy or self._close_pending: return
        if command=='home' and self.device_state.get('holding'):
            QMessageBox.warning(self,'Home','Secure and release the held electrode before homing.')
            return
        try: s=self.read_settings(validate=not recovery(command,payload) and command not in ('rehearsal_pose','workspace_scan','plan_layout','layout_pose'))
        except Exception as exc: QMessageBox.warning(self,'Check settings',str(exc)); return
        self.active_command=command; self.busy=True; self.refresh_controls(); self.statusBar().showMessage(command.replace('_',' ').capitalize()+'…')
        self.worker.submit(command,s,payload)
    def open_layout_wizard(self):
        if self.busy: return
        if self.s.platform:
            self.nav.setCurrentRow(2)
            self.settings_tabs.setCurrentIndex(0)
            self.statusBar().showMessage('Use the platform editor for modular racks. Automatic radial search is available in legacy layout.')
            return
        from .layout_wizard import LayoutWizard
        s=self.read_settings(validate=False)
        if self.layout_wizard is None:
            self.layout_wizard=LayoutWizard(self,s)
            self.layout_wizard.search_requested.connect(self.start_layout_search)
            self.layout_wizard.capture_requested.connect(lambda role:self.submit('layout_pose',role))
            self.layout_wizard.cancel_requested.connect(self.cancel_layout_search)
            self.layout_wizard.apply_requested.connect(self.apply_layout_plan)
        self.layout_wizard.base=s
        self.refresh_controls(); self.layout_wizard.show(); self.layout_wizard.raise_()

    def start_layout_search(self,payload):
        from dataclasses import replace
        from .layout_planner import signature
        current=self.read_settings(validate=False)
        self.layout_source_signature=signature(current)
        # Keep teaching edits, but take current protocol/device/manufacturing settings.
        keys=('rack_z','cell_x','cell_y','cell_z','rinse_x','rinse_y','rinse_z','safe_z','tool_r')
        payload['settings']=asdict(replace(current,transfer_plan={},**{k:payload['settings'][k] for k in keys}))
        self.submit('plan_layout',payload)
        if self.active_command!='plan_layout':
            self.layout_wizard.busy=False; self.layout_wizard.searching=False; self.layout_wizard.update_buttons()

    def cancel_layout_search(self):
        if self.active_command=='plan_layout': self.worker.cancel()

    def on_layout_event(self,event):
        if event['kind']=='simplified':
            from .layout_planner import signature
            current=self.read_settings(validate=False)
            if event['plan']['signature']==signature(current):
                self.s.transfer_plan=event['plan']
                self.update_calibration_feedback(invalidate=False)
            return
        if self.layout_wizard: self.layout_wizard.event_received(event)

    def apply_layout_plan(self,values):
        if self.busy: return
        from .layout_planner import signature
        current=self.read_settings(validate=False)
        if signature(current)!=getattr(self,'layout_source_signature',None):
            self.layout_wizard.status.setText('Main settings changed since the search. Find a new layout before applying.'); return
        s=Settings(**values)
        # Acquisition and device choices may have changed since preview; preserve them.
        route_keys=set(('order','samples','transfer_plan','first_electrode','electrodes','rack_layout','rack_columns','rack_radius',
            'rack_start_angle','rack_angle_step','rack_pitch','rack_z','cell_x','cell_y','cell_z',
            'rinse_x','rinse_y','rinse_z','safe_z','tool_r','controller_preflight'))
        merged=asdict(current); merged.update({k:v for k,v in asdict(s).items() if k in route_keys})
        merged.update(calibrated=False,fixture_verified=False); s=Settings(**merged)
        try:
            s.validate()
            if self.current_pose: s.planned_route(tuple(self.current_pose[k] for k in ('x','y','z','r')))
        except ValueError as exc: self.layout_wizard.status.setText(str(exc)); return
        self.apply_settings(s); self.layout_wizard.status.setText('Layout and routes applied without movement. Save configuration, verify physical clearance, then mark readiness and rehearse.')
        self.layout_wizard.apply.setEnabled(False)
        self.statusBar().showMessage('Controller-sampled layout applied; calibration and fixture readiness cleared.')

    def clear_transfer_plan(self):
        if self.busy: return
        from dataclasses import replace
        self.apply_settings(replace(self.read_settings(validate=False),transfer_plan={},calibrated=False,fixture_verified=False))
        self.statusBar().showMessage('Transfer plan removed. Straight transfers restored; check the route before rehearsal.')

    def open_workspace_explorer(self):
        from .workspace_explorer import WorkspaceExplorer
        settings=self.read_settings(validate=False)
        if self.workspace_explorer is None:
            self.workspace_explorer=WorkspaceExplorer(self,settings)
            self.workspace_explorer.scan_requested.connect(self.start_workspace_scan)
            self.workspace_explorer.cancel_requested.connect(self.cancel_workspace_scan)
            self.workspace_explorer.target_selected.connect(self.copy_workspace_target)
            self.workspace_explorer.workspace_selected.connect(self.apply_workspace_map)
        if not self.workspace_explorer.data and settings.workspace_map:
            self.workspace_explorer.display_map(settings.workspace_map)
        self.workspace_explorer.settings=settings
        self.refresh_controls(); self.workspace_explorer.show(); self.workspace_explorer.raise_()
    def apply_workspace_map(self,data):
        if self.busy: return
        from copy import deepcopy
        from dataclasses import replace
        from .workspace_map import Envelope
        s=self.read_settings(validate=False)
        low=min(s.rack_z,s.cell_z,s.rinse_z); high=s.safe_z
        try:
            envelope=Envelope(data); xmin,xmax,ymin,ymax=envelope.rectangle(low,high,s.tool_r)
            if low>=high: raise ValueError('Travel Z must be above the station heights.')
        except (ValueError,KeyError,TypeError) as exc:
            QMessageBox.warning(self,'Workspace cannot be applied',str(exc)); return
        text=(f'Current experiment Z span: {low:g} to {high:g} mm, R {s.tool_r:g}°.\n'
              f'Proposed X bounds: {xmin:g} to {xmax:g}; Y: {ymin:g} to {ymax:g} mm.\n'
              'Save the full map and replace XYZ bounds with this rectangle and Z span? '
              'Bounds are enforced only when Enforce configured workspace bounds is enabled. Rack/cell/rinse positions and Travel Z are unchanged.\n'
              'The rectangle groups accepted corner samples; its interior is untested. '
              'Historical maps require rechecking on current hardware. No movement will occur.')
        if QMessageBox.question(self,'Use controller workspace',text)!=QMessageBox.StandardButton.Yes: return
        self.apply_settings(replace(s,workspace_map=deepcopy(data),workspace_x_min=xmin,workspace_x_max=xmax,
            workspace_y_min=ymin,workspace_y_max=ymax,workspace_z_min=low,workspace_z_max=high,
            calibrated=False,fixture_verified=False))
        self.workspace_explorer.settings=self.read_settings(validate=False); self.workspace_explorer.plot.update()
        self.statusBar().showMessage('Workspace applied to this profile. Save configuration to persist it; station positions still need review.')
    def clear_workspace_map(self):
        if self.busy: return
        from dataclasses import replace
        self.apply_settings(replace(self.read_settings(validate=False),workspace_map={},calibrated=False,fixture_verified=False))
        self.statusBar().showMessage('Saved map removed; numerical bounds retained.')
    def preview_rack_fit(self):
        if self.busy: return
        from .workspace_map import fit_rack
        from dataclasses import replace
        s=self.read_settings(validate=False)
        try: proposed=fit_rack(s,s.workspace_map)
        except (ValueError,KeyError,TypeError) as exc:
            QMessageBox.warning(self,'Rack placement',str(exc)); return
        keys=('rack_radius','rack_start_angle') if s.rack_layout=='radial' else ('rack_x','rack_y')
        changes='\n'.join(f'{key}: {getattr(s,key):g} → {getattr(proposed,key):g}' for key in keys)
        if QMessageBox.question(self,'Preview rack placement',changes+'\nPreserves spacing and layout; checks all exported slots against surrounding map samples and numerical bounds. Cell/rinse positions stay fixed.\nApply without moving? Physical clearance and current controller route still need checking.')==QMessageBox.StandardButton.Yes:
            self.apply_settings(replace(proposed,calibrated=False,fixture_verified=False))
    def update_map_feedback(self,s):
        if not hasattr(self,'map_feedback'): return
        self.fit_rack_button.setEnabled(not self.busy and not s.platform and bool(s.workspace_map))
        self.clear_map_button.setEnabled(not self.busy and bool(s.workspace_map))
        if not s.workspace_map:
            self.map_feedback.setText('No controller map applied. Open Workspace explorer to scan or load one.'); return
        from .workspace_map import Envelope
        try:
            envelope=Envelope(s.workspace_map); low=min(s.rack_z,s.cell_z,s.rinse_z)
            groups={True:[],False:[],None:[]}
            stations=[(f'Rack {i}',s.rack_pose(i)) for i in s.slots()]
            stations += [('Cell',(s.cell_x,s.cell_y,s.cell_z)),('Rinse',(s.rinse_x,s.rinse_y,s.rinse_z))]
            for label,pose in stations: groups[envelope.status(*pose[:2],low,s.safe_z,s.tool_r)].append(label)
            lines=[f'Saved controller map: {s.workspace_map.get("started_utc","unknown date")} · required Z {low:g}…{s.safe_z:g}, R {s.tool_r:g}°']
            for state,label in ((True,'Supported by surrounding samples'),(False,'Rejected supporting samples'),(None,'Unknown: outside scan, missing samples or different R')):
                if groups[state]: lines.append(label+': '+', '.join(groups[state]))
            lines.append('Planning feedback only; green interiors are untested. Recheck the current controller route; no obstacle model.')
            self.map_feedback.setText('\n'.join(lines))
        except (ValueError,KeyError,TypeError) as exc: self.map_feedback.setText('Invalid saved workspace map: '+str(exc))
    def start_workspace_scan(self,spec):
        self.submit('workspace_scan',spec)
        if self.active_command!='workspace_scan':
            self.workspace_explorer.scanning=False; self.workspace_explorer.update_buttons()
    def cancel_workspace_scan(self):
        if self.busy and self.active_command=='workspace_scan': self.worker.cancel()
    def on_workspace_sample(self,event):
        if self.workspace_explorer: self.workspace_explorer.handle_event(event)
    def copy_workspace_target(self,pose):
        for field,value in zip(self.target_fields,pose): field.setValue(value)
        self.statusBar().showMessage('Workspace pose copied to Manual robot target. No movement commanded.')
    def disconnect_devices(self):
        if self.mode.currentData()=='hardware' and self.device_state.get('holding'):
            self.statusBar().showMessage('Secure the electrode and open the gripper before disconnecting; disconnect turns off its pump.')
            return
        self.submit('disconnect')
    def change_mode(self):
        self.current_pose=None
        for diagram in (self.calibration_diagram,self.workspace_diagram,self.experiment_tracker,self.manual_tracker): diagram.set_pose(None)
        self.device_state={'robot':False,'potentiostat':False,'homed':False,'holding':False}
        hardware=self.mode.currentData()=='hardware'; self.plot.synthetic=not hardware; self.plot.clear()
        self.badge.setText('● HARDWARE' if hardware else '● SIMULATION'); self.sidebar_status.setText('Hardware\nPhysical devices selected' if hardware else 'Simulation\nNo physical commands')
        self.mode_note.setText('Hardware mode · connect devices, home the robot, and verify calibration before a batch. Stop is a software queue stop, not a physical emergency stop.' if hardware else 'Simulation mode · synthetic CV data. Connect a real camera independently if desired.')
        self.submit('configure')
    def on_devices(self,state):
        self.device_state=state
        if state.get('cleanup_error'): self.mode_note.setText(state['cleanup_error'])
        if not state.get('homed'): self.first_reference=None
        if not state['robot']:
            self.current_pose=None
            for diagram in (self.calibration_diagram,self.workspace_diagram,self.experiment_tracker,self.manual_tracker): diagram.set_pose(None)
        self.robot_status.setText('Robot · '+('connected' if state['robot'] else 'disconnected')+(' · homed' if state['homed'] else ''))
        self.pot_status.setText('Potentiostat · '+state.get('potentiostat_name','Disconnected'))
        gripper_labels={'closed':'closed · pump on / electrode may be held','released':'released · pump off','fully_open':'fully open · pump on','unknown':'unknown'}
        self.grip_label.setText('Commanded state: '+gripper_labels[state.get('gripper_state','unknown')]+'. No pickup sensor is configured.')
        self.refresh_controls()
    def on_diagnostic(self,data):
        previous=self.robot_diagnostics.get('fault','').split('\n')[0]
        self.robot_diagnostics=dict(data)
        if self.active_command in ('check_route','run','rehearse') and data.get('phase','').startswith('route validation: before queries'):
            self._route_stale=False
        elif getattr(self,'_route_stale',False) and 'passed' in data.get('preflight',''):
            self.robot_diagnostics['preflight']='Not checked for current settings'
        fault=data.get('fault','')
        if fault and fault.split('\n')[0]!=previous: self.log.appendPlainText('Robot: '+fault)
        if fault and not self.running_batch: self.state.setText('Target rejected' if data.get('stationary_rejection') else 'Robot fault')
        elif previous and not self.running_batch: self.state.setText('Ready')
        self.update_diagnostic_labels()
        if fault:
            for label in (self.calibration_feedback,self.workspace_feedback):
                label.setToolTip(fault); label.setText('Robot check: '+fault.splitlines()[0]); label.setStyleSheet('color: #b53636;')
        elif previous: self.update_calibration_feedback(invalidate=False)
        self.refresh_controls()
    def update_diagnostic_labels(self):
        d=self.robot_diagnostics
        def xyz(p): return ', '.join(f'{p[k]:.2f}' for k in ('x','y','z')) if p else '—'
        fault=bool(d.get('fault'))
        heading='TARGET REJECTED · adjust and recheck' if d.get('stationary_rejection') and not d.get('alarms') else 'ROBOT FAULT · open details'
        text=(heading+'\n' if fault else '')+'Target XYZ: '+xyz(d.get('target'))+'\nReported XYZ: '+xyz(d.get('actual'))
        text+='\n'+str(d.get('preflight','Checks not yet run'))
        if d.get('query_count') is not None:
            text+=f" · {d['query_count']} queries · {d.get('reused_samples',0)} reused"
        if str(d.get('alarm_monitor','')).startswith('unavailable'): text+='\nAlarm feedback unavailable — details'
        for label in (self.experiment_diagnostic,self.manual_diagnostic):
            label.setText(text); label.setStyleSheet('color: #a42b2b; background: #fff0ed; padding: 4px; font-size: 11px;' if fault else 'font-size: 11px;')
    def show_robot_diagnostics(self):
        d=self.robot_diagnostics
        report=json.dumps(d,indent=2) if d else 'No controller diagnostics yet. Connect the robot and use Check planned route.'
        dialog=QMessageBox(self); dialog.setWindowTitle('Robot diagnostics — target, reported pose and faults')
        dialog.setText(d.get('fault') or d.get('preflight','Controller checks not yet run'))
        dialog.setInformativeText('Coordinates are reported tool XYZ/R. An alarm or stalled move requires inspection; clearing alarms does not home or resume the route.')
        dialog.setDetailedText(report)
        copy=dialog.addButton('Copy diagnostic report',QMessageBox.ButtonRole.ActionRole)
        copy.clicked.connect(lambda:QApplication.clipboard().setText(report))
        dialog.addButton(QMessageBox.StandardButton.Close); dialog.exec()
    def update_summary(self,s):
        from .protocols import plan
        try:
            self.plan=plan(s)
            n,count=len(s.slots()),self.plan['count']
            info=f"{n} sample{'s' if n!=1 else ''}   ·   {count} trace{'s' if count!=1 else ''}   ·   {self.plan['seconds']:.1f} s acquisition"
            names=' → '.join(dict.fromkeys(m for r in self.plan['details'] for m in r['methods']))
            info+=f'   ·   {names}   ·   {s.rinse_dips} dips'
            if self.plan['unused']:info+='   ·   Unused rows '+str(self.plan['unused'])
            info+='    ›'
        except (ValueError,TypeError,KeyError,OverflowError,ZeroDivisionError) as exc:
            self.plan=None
            info='Check protocol   ·   '+str(exc)[:65]
        bad=not self.plan or self.plan['unused']
        self.preview_plan.setStyleSheet('text-align:left;padding:6px;border-radius:6px;'+('background:#ffead8;color:#963809' if bad else 'background:#def4ef;color:#006259'))
        self.preview_plan.setText(info)

    def review_batch(self):
        from .protocol_ui import review
        if not self.plan:self.edit_sequence()
        else:review(self,self.read_settings(False),self.plan)

    def edit_sequence(self):
        from .protocol_ui import SequenceEditor
        editor=SequenceEditor(self,self.read_settings(False))
        if editor.exec():
            self.s.sequence=editor.rows
            self.update_calibration_feedback()

    def blockers(self):
        issues=[message for _,message in getattr(self,'validation_issues',[])]
        state=self.device_state
        if not state.get('robot'): issues.append('Connect robot')
        if state.get('holding'): issues.append('Secure and release electrode')
        if self.mode.currentData()=='hardware':
            if (ROOT/'runs'/'recovery.json').exists() and not self.running_batch:
                issues.append('Inspect unresolved electrode in Settings → Measurement → Quality checks')
            if self.robot_diagnostics.get('alarm_monitor','').startswith('unavailable'):
                issues.append('Restore alarm feedback before a batch')
            if (self.fields['camera_check'].isChecked() or self.fields['record_images'].isChecked()) and (
                not self.camera or not self.camera.isRunning() or self.last_frame is None):
                issues.append('Connect the handling camera and check its live view')
            if not state.get('homed'): issues.append('Home in Manual robot')
            if self.robot_diagnostics.get('fault'): issues.append('Inspect robot diagnostic details')
            for key,label in [('calibrated','Verify station calibration'),('fixture_verified','Verify gripper and fixture')]:
                if not self.fields[key].isChecked(): issues.append(label+' in Calibration')
        return issues

    def show_readiness(self):
        if self.busy:return
        from .run_review import show_readiness
        show_readiness(self,ROOT/'runs')

    def show_rack(self):
        from PySide6.QtWidgets import QDialog,QGraphicsScene,QGraphicsView
        from PySide6.QtGui import QColor,QBrush,QPen
        dialog=QDialog(self)
        dialog.setWindowTitle('Electrode rack · XY view')
        dialog.resize(780,540)
        layout=QVBoxLayout(dialog)
        layout.addWidget(self.note('Click a slot to select the corresponding curve. Grey queued · teal done · blue active · red interrupted.'))
        scene=QGraphicsScene(dialog)
        view=QGraphicsView(scene)
        layout.addWidget(view)
        settings=self.read_settings(False)
        if settings.platform and not self.busy:
            row=QHBoxLayout()
            row.addWidget(QLabel('Queue a full module'))
            def select_module(i):
                if self.busy: return
                self.s.order=[]
                self.fields['first_electrode'].setValue(8*i+1)
                self.fields['electrodes'].setValue(8)
                self.prepare_queue(); self.update_calibration_feedback(); dialog.accept()
            for i in range(len(settings.platform['modules'])):
                row.addWidget(button(chr(65+i),lambda checked=False,n=i:select_module(n)))
            row.addStretch()
            layout.addLayout(row)
        if settings.platform and max(settings.slots())>len(settings.platform['modules'])*8:
            self.statusBar().showMessage('Queue exceeds installed racks.')
            return
        slots=(range(1,8*len(settings.platform['modules'])+1) if settings.platform else
               settings.slots())
        poses=[settings.rack_pose(i) for i in slots]
        import math
        spacing=min((math.dist(a,b) for i,a in enumerate(poses) for b in poses[:i]),default=20)
        scale=52/max(1,spacing)
        for i,(x,y,_) in enumerate(poses):
            slot=str(slots[i])
            row_index=settings.slots().index(int(slot)) if int(slot) in settings.slots() else -1
            status=self.queue_table.item(row_index,2).text() if 0<=row_index<self.queue_table.rowCount() else 'Idle'
            color={'Idle':'#ffffff','Queued':'#e4ebee','Done':'#91dfcf','Failed':'#ffafad','Stopped':'#ffafad'}.get(status,'#a1cbff')
            dot=scene.addEllipse(-21,-21,42,42,QPen(QColor('#446173')),QBrush(QColor(color)))
            dot.setPos(x*scale,-y*scale)
            label=scene.addSimpleText(settings.address(int(slot)))
            label.setParentItem(dot)
            label.setPos(-label.boundingRect().width()/2,-label.boundingRect().height()/2)
            dot.setToolTip(f'WE {slot} · {status} · ({x:.2f}, {y:.2f}) mm')
            def choose(event,row=row_index):
                if not 0<=row<self.queue_table.rowCount(): return
                self.queue_table.selectRow(row)
                self.inspect_slot(row,0)
                dialog.accept()
            dot.mousePressEvent=choose
            label.mousePressEvent=choose
        QTimer.singleShot(0,lambda:view.fitInView(scene.itemsBoundingRect(),Qt.AspectRatioMode.KeepAspectRatio))
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()

    def inspect_slot(self,row,column):
        text=self.queue_table.item(row,0)
        if text:
            slot=text.data(Qt.ItemDataRole.UserRole)
            index=self.plot_selection.findData(slot)
            if index>=0: self.plot_selection.setCurrentIndex(index)
            try: xyz=self.read_settings(False).rack_pose(slot)
            except ValueError as exc:
                self.statusBar().showMessage(str(exc))
                return
            self.statusBar().showMessage(f'WE {slot} · rack XYZ in mm '+', '.join(f'{v:.2f}' for v in xyz))

    def refresh_controls(self):
        idle=not self.busy and not self._close_pending; hardware=self.mode.currentData()=='hardware'; d=self.device_state
        self.mode.setEnabled(idle and not d.get('robot') and not d.get('potentiostat') or idle and self.mode.currentData()=='simulation')
        # Switching modes owns teardown in the worker; hardware users disconnect first.
        ready=not getattr(self,'validation_issues',[]) and (not hardware or (not self.robot_diagnostics.get('fault') and d.get('homed',False) and self.fields['calibrated'].isChecked() and self.fields['fixture_verified'].isChecked()))
        ready=ready and not self.blockers()
        self.preset_button.setEnabled(idle and d.get('robot',False) and not d.get('holding',False) and (not hardware or d.get('homed',False)))
        self.start.setEnabled(idle and bool(self.plan) and ready and not d.get('holding',False) and d.get('robot',False) and d.get('potentiostat',False))
        issues=self.blockers()
        if not self.plan:issues.append('Review protocol assignments')
        if not d.get('potentiostat'): issues.append('Connect potentiostat for measurements')
        if hasattr(self,'guide'):self.guide.refresh()
        self.setup_box.setVisible(not getattr(self,'compact',False) and not self.running_batch)
        self.setup_tabs.setVisible(getattr(self,'compact',False) and not self.running_batch)
        self.preview_plan.setEnabled(idle)
        pending=(ROOT/'runs'/'recovery.json').exists()
        self.last_run.setText('Recovery' if pending else 'Run review')
        self.last_run.setVisible(bool(self.output or pending))
        self.results.setVisible(bool(self.output))
        self.last_run.setEnabled(idle)
        self.results.setEnabled(idle)
        self.history.setDisabled(not idle or bool(self.history.reader and self.history.reader.isRunning()))
        self.samples_button.setEnabled(idle)
        self.protocol_button.setEnabled(idle)
        self.protocol_button.setText(f'{len(self.s.sequence)} steps' if self.s.sequence else 'Protocol')
        self.health.setVisible(self.nav.currentRow()!=0)
        self.device_toggle.setVisible(not hardware)
        for b in (self.connect_robot,self.connect_pot,self.disconnect):
            b.setVisible(hardware or self.device_toggle.isChecked())
        self.readiness.setEnabled(idle)
        self.health.setText(('Robot ✓' if d.get('robot') else 'Robot —')+'   '+('Pot ✓' if d.get('potentiostat') else 'Pot —'))
        self.readiness.setText('Readiness' if not issues else f'Check ({len(issues)})')
        self.readiness.setToolTip('\n'.join(issues))
        self.start.setToolTip('\n'.join(issues) or 'Start with preflight')
        self.rehearse.setEnabled(idle and ready and not d.get('holding',False) and d.get('robot',False))
        self.rehearse.setToolTip(
            "Run pickup, cell release, rinse and return with the gripper active. "
            "Uses settling time for the cell wait. No potentiostat required.\n"
            "Hardware automatically reuses one successful setup check if the connection, "
            "pose, station and route still match. Otherwise the route is checked again."
        )
        self.pause.setEnabled(self.running_batch and not hardware and not self._close_pending)
        self.stop.setEnabled(self.busy); self.manual_stop.setEnabled(self.busy or idle and d.get('robot',False))
        self.connect_robot.setEnabled(idle and not d.get('robot',False)); self.connect_pot.setEnabled(idle and not d.get('potentiostat',False)); self.disconnect.setEnabled(idle and (d.get('robot',False) or d.get('potentiostat',False)))
        for key in ('robot_port','robot_host','robot_ws_port','robot_timeout'):
            self.fields[key].setEnabled(idle and not d.get('robot',False))
        self.fields['potentiostat_id'].setEnabled(idle and not d.get('potentiostat',False))
        radial=self.fields['rack_layout'].currentData()=='radial'
        for key in ('rack_radius','rack_start_angle','rack_angle_step','rack_x','rack_y'):
            field=self.fields[key]
            visible=radial if key not in ('rack_x','rack_y') else not radial
            field.parentWidget().layout().setRowVisible(field,visible)
            field.setEnabled(idle and visible)
        self.fields['route_simplification'].setEnabled(idle and not self.s.platform)
        self.placement_export.setEnabled(idle); self.rack_export.setEnabled(idle)
        self.lattice_preset.setEnabled(idle)
        self.clear_plan_button.setEnabled(idle and bool(self.s.transfer_plan))
        self.screening_preset_button.setEnabled(idle and not d.get('holding',False))
        for key in ('workspace_x_min','workspace_x_max','workspace_y_min','workspace_y_max','workspace_z_min','workspace_z_max','workspace_radius_min','workspace_radius_max'):
            self.fields[key].setEnabled(idle and self.fields['workspace_enabled'].isChecked())
        self.update_map_feedback(self.read_settings(validate=False))
        can_check=idle and hardware and d.get('robot',False) and d.get('homed',False)
        if self.workspace_explorer: self.workspace_explorer.set_available(can_check)
        if self.layout_wizard: self.layout_wizard.set_available(can_check and not d.get('holding',False),idle and d.get('robot',False),self.busy)
        self.review_route.setEnabled(can_check); self.route_check.setEnabled(can_check); self.manual_route_check.setEnabled(can_check)
        self.platform_editor.toggle.setEnabled(idle and not d.get('holding'))
        rejected=self.robot_diagnostics.get('stationary_rejection') and self.robot_diagnostics.get('alarms')==[] and self.robot_diagnostics.get('alarm_monitor')=='available'
        self.alarm_clear.setEnabled(idle and hardware and d.get('robot',False) and not rejected)
        self.alarm_clear.setToolTip('No active alarm. Adjust the target and recheck the route.' if rejected else 'Clearing alarms invalidates homing.')
        lattice=self.fields['rack_design'].currentData()=='lattice'
        switched=self.rack_sections.isTabVisible(0)==lattice
        for index in range(4):
            self.rack_sections.setTabVisible(index,lattice if index else not lattice)
        if switched: self.rack_sections.setCurrentIndex(1 if lattice else 0)
        if self.rack_sections.currentIndex()!=4:
            self.rack_scroll=self.rack_sections.currentWidget()
        for group in (self.holder_group,self.lattice_group,self.module_group):
            group.setEnabled(idle and lattice); group.setVisible(lattice)
        self.socket_group.setEnabled(idle and not lattice); self.socket_group.setVisible(not lattice)
        self.readiness.setEnabled(idle)
        self.library_quick.setEnabled(idle)
        self.setup_tabs.setEnabled(idle); self.setup_box.setEnabled(idle); self.settings_tabs.setEnabled(idle); self.save_button.setEnabled(idle); self.load_button.setEnabled(idle); self.library_button.setEnabled(idle)
        for b in self.manual_buttons: b.setEnabled(idle and d.get('robot',False))
        for b in self.motion_buttons: b.setEnabled(idle and d.get('robot',False) and (not hardware or d.get('homed',False)))
        self.teach_button.setEnabled(idle and self.current_pose is not None and d.get('robot',False) and (not hardware or d.get('homed',False)))
    def simple_queue(self):
        self.s.order=[]
        self.prepare_queue()

    def choose_samples(self):
        from .samples import Plate
        dialog=Plate(self,self.read_settings(False))
        if dialog.exec():self.apply_settings(dialog.result_settings())

    def prepare_queue(self):
        if self.running_batch: return
        first=self.fields['first_electrode'].value(); count=self.fields['electrodes'].value()
        self.samples_button.setText('Order…' if self.s.order else 'Samples…')
        self.samples_button.setToolTip('Edit selected seats, sample metadata and run order')
        for key in ('first_electrode','electrodes'):
            self.fields[key].setToolTip('Editing this field replaces the custom order with a consecutive range.' if self.s.order else '')
        self.queue_table.setRowCount(count)
        for row,index in enumerate(self.s.order or range(first,first+count)):
            for col,text in enumerate((str(index),self.s.samples.get(str(index),{}).get('id') or self.s.address(index),'Queued')):
                item=QTableWidgetItem(text)
                if col==0:
                    item.setData(Qt.ItemDataRole.UserRole,index)
                    item.setText(self.s.address(index))
                item.setToolTip(item.text())
                self.queue_table.setItem(row,col,item)
    def start_run(self,rehearsal=False):
        if self.busy: return
        try:
            s=self.read_settings().validate_batch(rehearsal=rehearsal)
            if s.mode=='hardware' and not self.device_state.get('homed'): raise ValueError('Home the robot on Manual robot before a hardware batch')
            if self.device_state.get('holding'): raise ValueError('Release or secure the currently held electrode before starting a new batch')
        except Exception as exc: QMessageBox.warning(self,'Batch not ready',str(exc)); return
        if not rehearsal:
            from .protocols import plan
            preview=plan(s)
            if preview['unused']:
                msg=f"Rows {preview['unused']} do not match any selected slot. Run only the {preview['count']} matching traces? Choose No to review."
                if QMessageBox.question(self,'Unused methods',msg,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                    self.review_batch()
                    return
        self.s=s
        self.platform_editor.p=s.platform
        self.plot_step=None
        for tracker in (self.experiment_tracker,self.manual_tracker): tracker.clear_trail()
        self.plot.clear(); self.plot.synthetic=s.mode=='simulation'; self.plot_selection.clear(); self.plot_selection.addItem('All electrodes',None)
        self.prepare_queue()
        for index in s.slots():
            self.plot_selection.addItem(f'Electrode {s.address(index)}',index)
        self.plot.update(); self.log.clear(); self.progress.setRange(0,s.electrodes); self.progress.setValue(0)
        self.output=None
        self.outcome.hide()
        import time
        self.start_time=time.monotonic()
        self.elapsed_timer.start()
        self.update_elapsed()
        self.running_batch=True; self.paused=False; self.pause.setText('Pause'); self.state.setText('Starting…'); self.submit('rehearse' if rehearsal else 'run')
    def update_elapsed(self):
        import time
        mins,secs=divmod(int(time.monotonic()-self.start_time),60)
        self.elapsed.setText(f'{mins:02d}:{secs:02d} elapsed')

    def select_plot(self):
        if hasattr(self,'plot'): self.plot.selected=self.plot_selection.currentData(); self.plot.update()
    def on_event(self,event):
        if event['state']=='measure':
            step=event['detail'].split(' · ')[:2]
            if step!=getattr(self,'plot_step',None):
                self.plot.clear()
                self.plot_step=step
                self.plot.technique=step[-1]
        index=event['electrode']; self.state.setText(f"WE {index} · {event['state'].capitalize()}" if index else event['state'].capitalize())
        self.log.appendPlainText(f"{event['time'][11:19]}  {event['detail']}")
        if index is not None:
            row=self.s.slots().index(index) if index in self.s.slots() else -1
            if 0<=row<self.queue_table.rowCount(): self.queue_table.setItem(row,2,QTableWidgetItem(event['state'].capitalize()))
        if index is not None and 0<=row<self.queue_table.rowCount():
            self.queue_table.scrollToItem(self.queue_table.item(row,2))
        if event['state']=='done': self.progress.setValue(row+1)
    def run_review(self,folder=None):
        if self.busy:return
        try:
            from .run_review import review
            marker=ROOT/'runs'/'recovery.json'
            if not folder and marker.exists():
                name=json.loads(marker.read_text())['run']
                if not name or Path(name).name!=name or name=='..':raise ValueError('Invalid recovery record')
                folder=marker.parent/name
            review(self,folder or self.output)
        except Exception as exc:QMessageBox.warning(self,'Run review',str(exc))
    def analyse_latest(self):
        if not self.output:return
        self.history.target=self.output.name
        self.nav.setCurrentRow(3)
        self.history.refresh()
    def on_result(self,folder,status):
        self.output=Path(folder) if folder else None; self.state.setText(status.capitalize()); self.statusBar().showMessage(f'Run {status} · {folder}')
        if self.output:
            summary=read_summary(self.output)
            events=read_events(self.output)
            count=sum(r.get('completed') is True for r in summary.get('measurements',{}).values())
            done=sum(e['state']=='done' for e in events)
            issues=[e['detail'].partition('\n')[0] for e in events if e['state'] in ('failed','stopped','cleanup_error')]
            checks=sum(e['state'] in ('qc','vision') for e in events)
            suffix=issues[0] if issues else f"{checks} quality check{'s' if checks!=1 else ''} recorded"
            returned=f"{done} return{'s' if done!=1 else ''}"
            acquired=f"{count} complete trace{'s' if count!=1 else ''}"
            self.outcome.setText(f"{summary.get('mode', self.s.mode)} · {status}   ·   {returned}   ·   {acquired}   ·   {suffix}")
            self.outcome.setStyleSheet('color:'+('#08796f' if status=='completed' else '#ac4128'))
            self.outcome.show()
            self.history.refresh()
    def on_completed(self,command,ok,message):
        if command=='shutdown': self.statusBar().showMessage(message); return
        self.busy=False; self.active_command=None
        if command in ('plan_layout','layout_pose') and self.layout_wizard:
            self.layout_wizard.busy=False; self.layout_wizard.searching=False
            if not ok:
                self.layout_wizard.proposal=None; self.layout_wizard.status.setText(message+' · no layout applied')
            self.layout_wizard.update_buttons()
        if command=='workspace_scan' and self.workspace_explorer:
            self.workspace_explorer.scanning=False; self.workspace_explorer.update_buttons()
            if not ok: self.workspace_explorer.status.setText(message+' · unqueried points remain unknown')
        if command in ('run','rehearse'):
            self.running_batch=False
            self.elapsed_timer.stop()
        if not ok:
            self.log.appendPlainText(message); self.statusBar().showMessage(message)
            if command in ('run','rehearse'): self.state.setText('Stopped' if message=='Stopped' else 'Failed')
            if not self._close_pending and message!='Stopped': QMessageBox.warning(self,'Device operation stopped',message)
        elif command=='check_layout':
            self.platform_editor.report.setText(message)
            self.statusBar().showMessage(message)
        elif command not in ('run','rehearse'): self.statusBar().showMessage(command.replace('_',' ').capitalize()+' completed')
        if command=='rehearsal_pose' and ok:
            self.apply_compact_rehearsal(self.current_pose)
        self.refresh_controls()
    def on_pose(self,pose):
        if self.current_pose and any(self.current_pose.get(k)!=pose.get(k) for k in 'xyzr'):
            if 'passed' in self.robot_diagnostics.get('preflight',''):
                self._route_stale=True
                self.robot_diagnostics['preflight']='Check again from the new starting pose'
                self.update_diagnostic_labels()
        if not all(k in pose for k in ('x','y','z','r')):
            self.current_pose=None; self.pose_label.setText('Position unavailable')
            for diagram in (self.calibration_diagram,self.workspace_diagram,self.experiment_tracker,self.manual_tracker): diagram.set_pose(None)
            return
        self.current_pose=dict(pose)
        for diagram in (self.calibration_diagram,self.workspace_diagram,self.experiment_tracker,self.manual_tracker): diagram.set_pose(pose)
        self.pose_label.setText('    '.join(f'{k.upper()} {pose[k]:.2f}' for k in ('x','y','z','r')))
    def pause_run(self):
        if not self.running_batch or self.mode.currentData()!='simulation': return
        self.paused=not self.paused
        self.worker.control.resume.clear() if self.paused else self.worker.control.resume.set()
        self.pause.setText('Resume' if self.paused else 'Pause'); self.state.setText('Paused' if self.paused else 'Resuming…')
    def stop_run(self):
        if self.busy:
            self.worker.cancel(); self.pause.setEnabled(False); self.stop.setEnabled(False); self.state.setText('Stopping…')
        else: self.submit('stop')
    def teach_pose(self):
        if self.current_pose is None: return
        station=self.teach_station.currentIndex()
        if station==3: self.fields['safe_z'].setValue(self.current_pose['z'])
        else:
            prefix=('rack','cell','rinse')[station]
            if station==0 and self.s.platform:
                self.nav.setCurrentRow(2)
                self.settings_tabs.setCurrentIndex(1)
                self.robot_sections.setCurrentIndex(0)
                self.capture_reference(1)
                return
            if station==0 and self.fields['rack_layout'].currentData()=='radial':
                import math
                self.fields['rack_radius'].setValue(math.hypot(self.current_pose['x'],self.current_pose['y']))
                self.fields['rack_start_angle'].setValue(math.degrees(math.atan2(self.current_pose['y'],self.current_pose['x'])))
                self.fields['rack_z'].setValue(self.current_pose['z'])
            else:
                for axis in 'xyz': self.fields[f'{prefix}_{axis}'].setValue(self.current_pose[axis])
            self.fields['tool_r'].setValue(self.current_pose['r'])
        self.fields['calibrated'].setChecked(False); self.statusBar().showMessage('Pose copied to Settings; verify the travel route before marking calibrated')
    def open_output(self):
        path=self.output or ROOT/'runs'; path.mkdir(exist_ok=True); QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
    def camera_buttons_update(self):
        active=self.camera is not None and self.camera.isRunning()
        self.connect_camera.setEnabled(not active and not self._close_pending); self.disconnect_camera.setEnabled(active and not self._close_pending); self.snapshot.setEnabled(self.last_frame is not None)
    def camera_connect(self):
        if self.camera and self.camera.isRunning(): return
        self.last_frame=None; self.camera_status.setText('Searching…')
        self.camera=CameraWorker(self.fields['camera_index'].value()); self.camera.buffer=self.worker.frames; self.camera.frame.connect(self.on_frame); self.camera.status.connect(self.camera_status.setText)
        self.camera.finished.connect(self.camera_finished); self.camera.start(); self.camera_buttons_update()
    def camera_disconnect(self):
        if self.camera: self.camera.requestInterruption()
        self.disconnect_camera.setEnabled(False); self.camera_status.setText('Disconnecting…')
    def camera_finished(self):
        self.worker.frames.put(None)
        self.refresh_controls()
        self.camera_buttons_update()
        if self.camera_status.text()=='Disconnecting…': self.camera_status.setText('Disconnected')
        if self._close_pending: self.close()
    def on_frame(self,image):
        if self.last_frame is None:
            self.last_frame=image
            self.refresh_controls()
        self.last_frame=image; self.snapshot.setEnabled(True); self.update_preview()
    def update_preview(self):
        if self.last_frame is not None:
            self.preview.set_frame(self.last_frame)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'preview'): self.update_preview()
        if hasattr(self,'setup_tabs'):
            self.sidebar.setFixedWidth(148 if self.width()<1230 else 195)
            self.brand.setStyleSheet('font-size:21px' if self.width()<1230 else '')
            compact=self.width()<1380
            if compact!=getattr(self,'compact',False):
                self.compact=compact
                for group,label in zip((self.batch_group,self.cv_group,self.rinse_group),('Batch','CV','Rinse')):
                    if compact: self.setup_tabs.addTab(group,label)
                    else:
                        self.setup_tabs.removeTab(self.setup_tabs.indexOf(group))
                        self.setup_box.layout().addWidget(group,1); group.show()
                self.setup_box.setVisible(not compact and not self.running_batch); self.setup_tabs.setVisible(compact and not self.running_batch)
    def camera_snapshot(self):
        if self.last_frame is None: return
        (ROOT/'runs').mkdir(exist_ok=True)
        name,_=QFileDialog.getSaveFileName(self,'Save camera snapshot',str(ROOT/'runs'/'camera.png'),'PNG (*.png)')
        if name and not self.last_frame.save(name): QMessageBox.warning(self,'Snapshot failed','Could not write image')
    def update_sketch(self):
        try: self.sketch.s=self.read_settings(); self.sketch.update()
        except Exception as exc: QMessageBox.warning(self,'Check geometry',str(exc))
    def export_placement(self):
        try: s=self.read_settings()
        except Exception as exc: QMessageBox.warning(self,'Check settings',str(exc)); return
        name,_=QFileDialog.getSaveFileName(self,'Export placement guide',str(ROOT/'cad'/'placement-guide.pdf'),'PDF (*.pdf)')
        if name:
            try:
                from .placement_pdf import export_placement_pdf
                export_placement_pdf(s,name); self.statusBar().showMessage('Placement PDF exported: '+name)
            except Exception as exc: QMessageBox.warning(self,'PDF export failed',str(exc))

    def export_rack(self):
        try: s=self.read_settings()
        except Exception as exc: QMessageBox.warning(self,'Check rack geometry',str(exc)); return
        folder=QFileDialog.getExistingDirectory(self,'Choose rack export folder',str(ROOT/'cad'))
        if folder:
            try:
                from .rack_cad import export_rack
                path=export_rack(s,folder); meta=json.loads(Path(folder,'rack_manifest.json').read_text())
                if s.platform:
                    self.statusBar().showMessage(f'Exported {len(s.platform["modules"])} modules. Print quantities are in ASSEMBLY.md.')
                elif s.rack_design=='lattice':
                    self.statusBar().showMessage(f'Modular rack exported: {len(meta["modules"])} top modules, {meta["foot_quantity"]} identical feet, {meta["holder_quantity"]} holders. See ASSEMBLY.md and rack_manifest.json; teach rack Z.')
                else:
                    size=[b-a for a,b in zip(*meta['bounds_mm'])]
                    self.statusBar().showMessage(f'Rack exported: {path} | {size[0]:.1f} × {size[1]:.1f} × {size[2]:.1f} mm; check printer bed and teach rack Z.')
            except Exception as exc: QMessageBox.warning(self,'Rack export failed',str(exc))

    def export_cap(self):
        try: s=self.read_settings()
        except Exception as exc: QMessageBox.warning(self,'Check geometry',str(exc)); return
        folder=QFileDialog.getExistingDirectory(self,'Choose cap export folder',str(ROOT/'cad'))
        if folder:
            try:
                from .cad import export_cap
                path=export_cap(s,folder); Path(folder,'cap_settings.json').write_text(json.dumps(asdict(s),indent=2)); self.statusBar().showMessage(f'Cap exported to {path}')
            except Exception as exc: QMessageBox.warning(self,'Export failed',str(exc))
    def on_worker_finished(self):
        if self._close_pending: self.close()
    def closeEvent(self,event):
        if self.mode.currentData()=='hardware' and not self._close_pending:
            if self.busy:
                self.stop_run(); self.statusBar().showMessage('Stop requested. Recover any electrode before closing the app.'); event.ignore(); return
            if self.device_state.get('holding'):
                self.statusBar().showMessage('Secure the electrode and open the gripper before closing; closing turns off its pump.'); event.ignore(); return
        if self.history.reader and self.history.reader.isRunning():
            self.history.reader.requestInterruption()
            self.history.reader.finished.connect(self.close)
            event.ignore()
            return
        device_running=self.worker.isRunning(); camera_running=self.camera is not None and self.camera.isRunning()
        if device_running or camera_running:
            self._close_pending=True
            if not self._shutdown_sent:
                self._shutdown_sent=True; self.worker.shutdown()
            if camera_running: self.camera_disconnect()
            self.refresh_controls(); self.statusBar().showMessage('Stopping and disconnecting devices before closing…'); event.ignore()
        else: event.accept()

def main():
    from .diagnostics import configure
    configure(ROOT)
    app=QApplication(sys.argv); app.setStyle('Fusion'); app.setStyleSheet(STYLE)
    window=Window(); window.show(); sys.exit(app.exec())

if __name__=='__main__': main()
