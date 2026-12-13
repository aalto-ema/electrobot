import json
import sys
from dataclasses import asdict
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QPixmap,QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QLabel,QPushButton,
    QVBoxLayout,QHBoxLayout,QGridLayout,QListWidget,QStackedWidget,QGroupBox,QFormLayout,
    QDoubleSpinBox,QSpinBox,QLineEdit,QComboBox,QCheckBox,QScrollArea,QProgressBar,
    QPlainTextEdit,QFileDialog,QMessageBox,QSplitter,QTabWidget,QTableWidget,QTableWidgetItem,
    QHeaderView,QAbstractItemView,QSizePolicy)
from .config import Settings
from . import settings_layout as layout
from .calibration_widgets import CalibrationDiagram,RobotTracker
from .rack_widgets import RackDiagram
from .worker import DeviceWorker,recovery
from .camera import CameraWorker
from .widgets import Plot,CapSketch,CameraPreview,STYLE,button,card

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
            except Exception as exc: self.s=preset(Settings()); self.load_error=str(exc)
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
        self.make_dashboard(); self.make_manual(); self.make_settings()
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
        import shutil
        temp=path.with_suffix('.tmp')
        temp.write_text(json.dumps(asdict(self.s),indent=2))
        if path.exists():
            try: Settings(**json.loads(path.read_text())).validate()
            except (TypeError,ValueError): pass
            else: shutil.copyfile(path,path.with_suffix('.bak'))
        temp.replace(path)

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

    def make_dashboard(self):
        w,l=self.page()
        devices=QHBoxLayout(); self.robot_status=QLabel('Robot · simulated'); self.pot_status=QLabel('Potentiostat · simulated')
        self.robot_status.setMaximumWidth(240); self.pot_status.setMaximumWidth(320); self.pot_status.setWordWrap(True)
        devices.addWidget(self.robot_status); devices.addWidget(self.pot_status); devices.addStretch()
        self.connect_robot=button('Connect robot',lambda:self.submit('connect_robot')); self.connect_pot=button('Connect potentiostat',lambda:self.submit('connect_potentiostat'))
        self.disconnect=button('Disconnect devices',self.disconnect_devices)
        self.disconnect.setToolTip('Disconnecting the pneumatic gripper turns its pump off; secure any held electrode first.')
        for b in (self.connect_robot,self.connect_pot,self.disconnect): devices.addWidget(b)
        self.device_toggle=button('Devices…',self.refresh_controls)
        self.device_toggle.setCheckable(True)
        devices.addWidget(self.device_toggle)
        l.addLayout(devices)
        self.mode_note=self.note('Simulation mode · synthetic CV data. Connect a real camera independently if desired.'); l.addWidget(self.mode_note)
        dashboard=QSplitter(Qt.Orientation.Horizontal)
        experiment=QWidget(); experiment_layout=QVBoxLayout(experiment); experiment_layout.setContentsMargins(0,0,0,0); experiment_layout.setSpacing(10)
        dashboard.addWidget(experiment)
        self.setup_box=QWidget(); setup=QHBoxLayout(self.setup_box); setup.setContentsMargins(0,0,0,0); setup.setSpacing(14)
        self.batch_group=self.settings_group('Batch', [('run_name','Run name'),('first_electrode','First rack slot',1,100),('electrodes','Electrodes',1,100),('cycles','CV cycles',1,100)])
        self.cv_group=self.settings_group('Cyclic voltammetry · V vs reference', [('start_v','Start / end (V)',-3,3),('vertex1_v','Upper vertex (V)',-3,3),('vertex2_v','Lower vertex (V)',-3,3),('scan_rate','Scan rate (V/s)',.0001,10)])
        self.rinse_group=self.settings_group('Conditioning & rinse', [('settle','Settle before CV (s)',0,600),('rinse_dips','Rinse dips',1,20),('rinse_dwell','Dwell per dip (s)',0,120)])
        for group in (self.batch_group,self.cv_group,self.rinse_group):
            group.layout().setVerticalSpacing(6)
            group.setStyleSheet('QSpinBox,QDoubleSpinBox,QLineEdit { padding:4px; }')
            setup.addWidget(group,1)
        self.setup_tabs=QTabWidget()
        for f in ('first_electrode','electrodes','cycles','start_v','vertex1_v','vertex2_v','scan_rate','settle','rinse_dips','rinse_dwell'):
            self.fields[f].setMaximumWidth(142)
        self.setup_tabs.hide()
        experiment_layout.addWidget(self.setup_tabs)
        experiment_layout.addWidget(self.setup_box)
        actions=QHBoxLayout(); self.start=button('▶  Start batch',self.start_run,True); self.pause=button('Pause',self.pause_run); self.stop=button('Stop',self.stop_run); self.stop.setObjectName('danger')
        self.rehearse=button('Robot rehearsal',lambda:self.start_run(rehearsal=True))
        actions.addWidget(self.start); actions.addWidget(self.rehearse); actions.addWidget(self.pause); actions.addWidget(self.stop); actions.addStretch()
        self.protocol_button=button('Protocol',self.edit_sequence)
        actions.addWidget(self.protocol_button)
        actions.addWidget(button('Run folder',self.open_output)); experiment_layout.addLayout(actions)
        self.last_run=button('Run review',self.run_review)
        self.results=button('Analyse',self.analyse_latest)
        run_status=QHBoxLayout(); self.state=QLabel('Ready'); self.state.setObjectName('metric'); run_status.addWidget(self.state); run_status.addStretch()
        self.progress=QProgressBar(); self.progress.setFixedWidth(180); self.progress.setRange(0,self.s.electrodes); self.progress.setValue(0); run_status.addWidget(self.progress)
        self.outcome=QLabel()
        self.outcome.setWordWrap(True)
        self.outcome.hide()
        experiment_layout.addWidget(self.outcome)
        self.elapsed=QLabel()
        run_status.insertWidget(1,self.elapsed)
        self.elapsed_timer=QTimer(self)
        self.elapsed_timer.setInterval(500)
        self.elapsed_timer.timeout.connect(self.update_elapsed)
        self.progress.setFormat('%v / %m')
        run_status.insertWidget(3,self.last_run)
        run_status.insertWidget(4,self.results)
        for i in range(actions.count()):
            b=actions.itemAt(i).widget()
            if b:b.setStyleSheet('padding:9px 8px')
        experiment_layout.addLayout(run_status)
        self.preview_plan=button('Review batch',self.review_batch)
        self.preview_plan.setStyleSheet('text-align:left;color:#006b62;background:#e8f5f2;padding:6px;border-radius:6px')
        experiment_layout.addWidget(self.preview_plan)
        self.main_split=QSplitter(Qt.Orientation.Horizontal)
        graph,gl=card('Electrochemistry'); tools=QHBoxLayout(); tools.addWidget(QLabel('Display')); self.plot_selection=QComboBox(); self.plot_selection.addItem('All electrodes',None)
        self.plot_selection.currentIndexChanged.connect(self.select_plot); tools.addWidget(self.plot_selection); tools.addStretch(); gl.addLayout(tools)
        self.plot=Plot(); self.plot.setMinimumWidth(300); self.plot.setMinimumHeight(210); gl.addWidget(self.plot); self.main_split.addWidget(graph)
        right=QWidget(); rl=QVBoxLayout(right); rl.setContentsMargins(0,0,0,0); rl.setSpacing(10)
        camera,cl=card('Camera'); self.preview=CameraPreview(); cl.addWidget(self.preview,1)
        self.camera_status=QLabel('Disconnected'); self.camera_status.setObjectName('note'); self.camera_status.setWordWrap(True); cl.addWidget(self.camera_status)
        buttons=QHBoxLayout(); self.connect_camera=button('Connect',self.camera_connect); self.disconnect_camera=button('Disconnect',self.camera_disconnect); self.snapshot=button('Snapshot',self.camera_snapshot)
        for b in (self.connect_camera,self.disconnect_camera,self.snapshot): buttons.addWidget(b)
        buttons.addWidget(button("Inspect…",self.vision))
        for i in range(buttons.count()):
            buttons.itemAt(i).widget().setStyleSheet('padding:8px 5px')
        cl.addLayout(buttons); self.live_tabs=QTabWidget(); rl.addWidget(self.live_tabs); self.live_tabs.addTab(camera,'Camera')
        activity,al=card('Activity'); self.log=QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumBlockCount(2000); self.log.setMinimumHeight(60); al.addWidget(self.log); self.live_tabs.addTab(activity,'Activity')
        self.main_split.addWidget(right)
        electrodes,el=card('Robot & electrode queue')
        self.experiment_diagnostic=self.note('Robot checks: not yet run'); el.addWidget(self.experiment_diagnostic)
        el.addWidget(button('Robot diagnostic details…',self.show_robot_diagnostics))
        self.experiment_tracker=RobotTracker(); self.experiment_tracker.setMinimumHeight(280); el.addWidget(self.experiment_tracker,3)
        self.samples_button=button('Samples…',self.choose_samples,True)
        el.addLayout(layout.line(self.samples_button,button('Inspect rack & queue',self.show_rack)))
        self.queue_table=QTableWidget(0,3); self.queue_table.setHorizontalHeaderLabels(['Slot','Sample','Status']); self.queue_table.verticalHeader().hide()
        self.queue_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.queue_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.queue_table.setMinimumSize(240,140); el.addWidget(self.queue_table,2)
        dashboard.addWidget(electrodes)
        self.main_split.setSizes([432,380])
        for index,stretch in enumerate((53,47)): self.main_split.setStretchFactor(index,stretch)
        experiment_layout.addWidget(self.main_split,1)
        dashboard.setSizes([812,288]); dashboard.setStretchFactor(0,74); dashboard.setStretchFactor(1,26)
        self.dashboard=dashboard
        self.queue_table.cellClicked.connect(self.inspect_slot)
        self.readiness=button('Readiness',self.show_readiness)
        self.library_quick=button('Library…',self.open_library)
        devices.insertWidget(3,self.readiness)
        devices.insertWidget(3,self.library_quick)
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        dashboard.setMinimumSize(900,620)
        scroll.setWidget(dashboard); l.addWidget(scroll,1)
        self.camera_buttons_update()
    def make_manual(self):
        w,outer=self.page(); split=QSplitter(Qt.Orientation.Horizontal)
        controls=QWidget(); l=QVBoxLayout(controls); l.setContentsMargins(0,0,0,0); l.setSpacing(10)
        split.addWidget(controls); self.manual_tracker=RobotTracker(); split.addWidget(self.manual_tracker)
        split.setSizes([680,420]); outer.addWidget(split,1)
        self.home_note=self.note('')
        l.addWidget(self.home_note)
        actions=QHBoxLayout(); self.manual_buttons=[]; self.motion_buttons=[]
        for text,command in (('Read pose','pose'),('Home robot','home')):
            b=button(text,lambda checked=False,c=command:self.submit(c)); actions.addWidget(b); self.manual_buttons.append(b)
        self.manual_stop=button('Stop robot',self.stop_run); self.manual_stop.setObjectName('danger'); actions.addWidget(self.manual_stop); actions.addWidget(button('Workspace explorer…',self.open_workspace_explorer)); actions.addWidget(button('Find a working layout…',self.open_layout_wizard)); actions.addStretch(); l.addLayout(actions)
        self.pose_label=QLabel('X —    Y —    Z —    R —'); self.pose_label.setObjectName('metric'); l.addWidget(self.pose_label)
        self.manual_diagnostic=self.note('Robot checks: not yet run'); l.addWidget(self.manual_diagnostic)
        checks=QHBoxLayout()
        self.manual_route_check=button('Check planned route · no motion',lambda:self.submit('check_route')); checks.addWidget(self.manual_route_check)
        self.alarm_clear=button('Clear controller alarms',lambda:self.submit('clear_alarms')); checks.addWidget(self.alarm_clear)
        checks.addWidget(button('Diagnostic details…',self.show_robot_diagnostics)); l.addLayout(checks)
        row=QHBoxLayout(); jog,jl=card('Jog'); step_row=QHBoxLayout(); step_row.addWidget(QLabel('Step (mm / degrees)')); self.jog_step=QDoubleSpinBox(); self.jog_step.setRange(.1,20); self.jog_step.setValue(1); step_row.addWidget(self.jog_step); step_row.addStretch(); jl.addLayout(step_row)
        grid=QGridLayout()
        for axis,name in enumerate('XYZR'):
            grid.addWidget(QLabel(name),axis,0)
            for column,sign in ((1,-1),(2,1)):
                b=button(('−' if sign<0 else '+')+name,lambda checked=False,a=axis,v=sign:self.submit('jog',(a,v*self.jog_step.value())))
                grid.addWidget(b,axis,column); self.manual_buttons.append(b); self.motion_buttons.append(b)
        jl.addLayout(grid); row.addWidget(jog,1)
        target,tl=card('Move to target'); form=QFormLayout(); self.target_fields=[]
        for axis,value in zip('XYZR',(200,0,80,0)):
            f=QDoubleSpinBox(); f.setRange(-400,400); f.setValue(value); form.addRow(axis+(' (°)' if axis=='R' else ' (mm)'),f); self.target_fields.append(f)
        tl.addLayout(form); self.target_move=button('Move to XYZ/R',lambda:self.submit('move',tuple(f.value() for f in self.target_fields)),True); tl.addWidget(self.target_move); self.manual_buttons.append(self.target_move); self.motion_buttons.append(self.target_move); row.addWidget(target,1); l.addLayout(row)
        bottom=QHBoxLayout(); grip,gl=card('Gripper'); self.grip_label=self.note('Commanded state: open. No pickup sensor is configured.'); gl.addWidget(self.grip_label)
        for text,closed in (('Release · pump off',False),('Close gripper',True)):
            b=button(text,lambda checked=False,c=closed:self.submit('grip',c)); gl.addWidget(b); self.manual_buttons.append(b)
        b=button('Fully open · pump on',lambda:self.submit('open_fully')); gl.addWidget(b); self.manual_buttons.append(b)
        gl.addWidget(self.note('Normal release turns the pump off and lets the fingers relax. Fully open actively spreads the fingers.')); bottom.addWidget(grip)
        teach,tt=card('Teach station'); self.teach_station=QComboBox(); self.teach_station.addItems(['Rack first slot','Cell seating pose','Rinse dipping pose','Travel height'])
        tt.addWidget(self.teach_station); self.teach_button=button('Use current pose',self.teach_pose); tt.addWidget(self.teach_button)
        tt.addWidget(self.note('Copies reported coordinates into Settings. Save the profile after checking clearance paths.')); bottom.addWidget(teach); l.addLayout(bottom); l.addStretch()
    def settings_tab(self,title):
        return layout.section(self.settings_tabs,title)

    def calibration_tab(self,title,diagram_type=None):
        feedback=self.note('')
        feedback.setMaximumHeight(55)
        diagram=diagram_type() if diagram_type else CalibrationDiagram(workspace=True)
        sections,panel=layout.diagram_page(self.settings_tabs,title,diagram,feedback)
        return sections,feedback,diagram,panel

    def make_settings(self):
        w,l=self.page()
        w.setObjectName('settingsPage')
        w.setStyleSheet(layout.STYLE)
        l.setSpacing(8)
        actions=QHBoxLayout(); self.save_button=button('Save configuration',self.save,True); self.load_button=button('Load configuration…',self.load)
        self.placement_export=button('Export placement PDF…',self.export_placement)
        self.library_button=button('Library…',self.open_library)
        actions.addWidget(self.library_button)
        actions.addWidget(self.save_button); actions.addWidget(self.load_button); actions.addWidget(self.placement_export); actions.addStretch(); l.addLayout(actions)
        self.settings_tabs=QTabWidget(); l.addWidget(self.settings_tabs)
        devices=self.settings_tab('Devices')
        robot_link=self.settings_group('DobotLink',[
            ('robot_port','Robot port'),('robot_host','Host'),('robot_ws_port','WebSocket port',1,65535),
            ('robot_timeout','RPC timeout (s)',1,30)])
        instrument=self.settings_group('PalmSens && camera',[
            ('potentiostat_id','Potentiostat ID'),('sdk_timeout','SDK timeout margin (s)',5,120),
            ('camera_index','Camera index',-1,20)])
        self.fields['robot_port'].setToolTip('auto, COM port or cu.usbmodem device')
        self.fields['potentiostat_id'].setPlaceholderText('Blank for one device')
        self.fields['camera_index'].setSpecialValueText('Auto')
        layout.columns(devices,robot_link,instrument)
        devices.addWidget(self.note('Start DobotLink on the robot computer. Disconnect before changing connection settings. PalmSens requires its .NET runtime and USB drivers.'))

        protocol=self.settings_tab('Measurement defaults')
        inputs=self.settings_group('Acquisition',[
            ('step_v','Potential step (V)',.0001,1),('reference_label','Reference electrode'),
            ('simulation_speed','Simulation multiplier',.1,100)])
        acquisition=QGroupBox('Instrument defaults')
        f=QFormLayout(acquisition)
        self.combo_field(f,'current_range_ua','Fixed current range',[(f'{v:g} µA',v) for v in (.001,.01,.1,1,10,100,1000,10000)])
        self.combo_field(f,'power_frequency','Mains frequency',[('50 Hz',50),('60 Hz',60)])
        layout.columns(protocol,inputs,acquisition)
        protocol.addWidget(self.note('CV returns to the start potential. Sweep times are nominal. The speed multiplier applies only to simulation.'))

        tabs,self.calibration_feedback,self.calibration_diagram,_=self.calibration_tab('Robot calibration')
        self.robot_sections=tabs
        robot=layout.section(tabs,'Rack && stations')
        self.calibration_scroll=tabs.widget(0)
        rack_positions=self.settings_group('Rack geometry (mm)',[
            ('rack_columns','Columns',1,20),('rack_pitch','Slot pitch'),('rack_z','Gripping Z',-100,300)])
        self.legacy_rack=rack_positions
        form=rack_positions.layout()
        self.combo_field(form,'rack_layout','Arrangement',[('Rectangular grid','rectangular'),('Radial arcs','radial')])
        self.field(form,'rack_x','First slot X',-400,400)
        self.field(form,'rack_y','First slot Y',-400,400)
        self.field(form,'rack_radius','First radius',1,400)
        self.field(form,'rack_start_angle','First angle (°)',-180,180)
        self.field(form,'rack_angle_step','Angle step (°)',.1,90)
        stations=layout.matrix(self,'Station coordinates (mm)',('X','Y','Z'),[
            ('Cell',[('cell_x',-400,400),('cell_y',-400,400),('cell_z',-100,300)]),
            ('Rinse',[('rinse_x',-400,400),('rinse_y',-400,400),('rinse_z',-100,300)])])
        rotation=self.settings_group('Tool',[('safe_z','Travel Z (mm)',-100,300),('tool_r','Carrier rotation (°)',-90,90)])
        side=QWidget()
        side_layout=QVBoxLayout(side)
        side_layout.setContentsMargins(0,0,0,0)
        side_layout.addWidget(stations)
        side_layout.addWidget(rotation)
        side_layout.addWidget(self.note('Cell Z sets seating depth. Rinse Z sets dip depth. Arc pitch is radial and angles increase from +X to +Y.'))
        layout.columns(robot,rack_positions,side)

        self.module_teach=QGroupBox('Teach modular racks')
        teaching=QFormLayout(self.module_teach)
        form.takeRow(self.fields['rack_z']).labelItem.widget().deleteLater()
        rotation.layout().addRow('Rack grip Z (mm)',self.fields['rack_z'])
        teaching.addRow(self.note('With a homed arm, position the tool at A1, then A4. Capture each pose in order. This aligns every module and both stations.'))
        teaching.addRow(button('1   Capture A1',lambda:self.capture_reference(1)))
        teaching.addRow(button('2   Align from A4',lambda:self.capture_reference(4)))
        teaching.addRow(self.note('Verify cell, rinse and Travel Z separately. Use Manual robot to teach the stations.'))
        # Share the grip field between layouts without duplicating its value.
        robot.itemAt(0).layout().insertWidget(0,self.module_teach,1,Qt.AlignmentFlag.AlignTop)
        motion=layout.section(tabs,'Motion')
        layout.columns(motion,self.settings_group('Transfers',[
            ('route_simplification','Route simplification'),('continuous_motion','Continuous motion (queued)'),
            ('robot_direct_speed','Direct Cartesian speed (100% ratio)'),
            ('robot_velocity','Velocity setting',.1,100),('robot_acceleration','Acceleration setting',.1,100)]),
            self.settings_group('Completion && gripping',[
            ('motion_timeout','Motion timeout (s)',1,120),('home_timeout','Homing timeout (s)',20,180),
            ('position_tolerance','XYZ tolerance (mm)',.05,5),('rotation_tolerance','R tolerance (°)',.1,5),
            ('grip_dwell','Gripper dwell (s)',.1,10)]))
        motion.addWidget(self.note('Route simplification checks shortcuts with the controller. Continuous motion queues horizontal moves and can still slow at corners. Lifts, descents and gripping finish separately. Velocity and acceleration are SDK settings.'))

        plans=layout.section(tabs,'Layouts && presets')
        self.plan_feedback=self.note('')
        self.clear_plan_button=button('Remove plan · straight transfers',self.clear_transfer_plan)
        self.preset_button=button('Compact rehearsal from current pose',self.compact_rehearsal_preset)
        self.screening_preset_button=button('32-electrode screening preset',self.apply_screening_preset)
        plans.addLayout(layout.line(button('Find a working layout…',self.open_layout_wizard,True),self.clear_plan_button))
        plans.addWidget(self.plan_feedback)
        plans.addLayout(layout.line(self.preset_button,self.screening_preset_button))
        plans.addWidget(self.note('Compact uses the live pose as slot 1 with 10 mm offsets and a 5 mm lift for an empty gripper. Screening uses two arcs of 16 at radii 210 and 250 mm and disables application bounds. Both presets clear readiness without moving the robot.'))

        ready=layout.section(tabs,'Readiness')
        self.review_route=button('Check planned route · no motion',lambda:self.submit('check_route'))
        ready.addLayout(layout.line(self.review_route,button('Review readiness',self.show_readiness)))
        ready.addWidget(self.settings_group('Hardware batch readiness',[
            ('calibrated','Station poses and paths calibrated'),('fixture_verified','Gripper, seating and dry contact verified')]))
        ready.addWidget(self.note('Verify physical clearance, pickup and electrical contact before marking ready. Reported position alone cannot confirm them.'))
        for key,tip in {
            'rack_columns':'Slots increase along +X across this many columns, then advance one pitch along +Y.',
            'rack_pitch':'Center-to-center distance between adjacent rack slots in X and Y.',
            'rack_z':'Reported robot tool Z when gripping; not the electrode tip height.',
            'cell_z':'Reported robot tool Z when seating/retrieving the carrier.',
            'rinse_z':'Reported robot tool Z at the bottom of each rinse dip.',
            'safe_z':'Absolute tool Z for horizontal transfers; must be above every station approach Z.',
            'tool_r':'Rotation about vertical Z, applied at every station; it does not tilt the electrode.',
            'position_tolerance':'Maximum XYZ distance error accepted after queue completion.',
            'rotation_tolerance':'Maximum R angle error accepted after queue completion.',
        }.items(): self.fields[key].setToolTip(tip)
        home=layout.section(tabs,'Home')
        home.addWidget(self.settings_group('Home destination',[
            ('home_x','X (mm)',-400,400),('home_y','Y (mm)',-400,400),
            ('home_z','Z (mm)',-400,400),('home_r','R (°)',-90,90)]))
        home.addWidget(self.note('Only Home robot starts the controller homing routine. The target is its final pose. The firmware controls the path. Clear fixtures and secure any electrode first. A stop or alarm clear still requires homing.'))
        home.addLayout(layout.line(button('Use current homed pose',self.copy_home),button('Restore 200, 0, 0, 0',lambda:self.set_home((200,0,0,0)))))
        tabs,self.workspace_feedback,self.workspace_diagram,_=self.calibration_tab('Workspace')
        self.workspace_sections=tabs
        bounds=layout.section(tabs,'Bounds && checks')
        self.workspace_scroll=tabs.widget(0)
        limits=layout.matrix(self,'Workspace limits (mm)',('Minimum','Maximum'),[
            (axis.upper(),[(f'workspace_{axis}_min',-400,400),(f'workspace_{axis}_max',-400,400)]) for axis in 'xyz'
        ]+[('Radius',[('workspace_radius_min',0,400),('workspace_radius_max',1,400)])])
        self.field(None,'workspace_enabled','Enforce configured bounds')
        enabled=self.fields['workspace_enabled']
        enabled.setText('Enforce configured bounds')
        limits.layout().addWidget(enabled,5,0,1,3)
        checks=self.settings_group('Controller && fixtures',[
            ('controller_preflight','Check controller pose limits'),
            ('reuse_route_check','Reuse once within 2 min while stationary'),
            ('conservative_queries','Slow probing (0.5 s + 2 s every 50)'),
            ('reachability_step','Sample spacing (mm)',1,50),
            ('motion_stall_timeout','No-progress timeout (s)',1,60),
            ('rinse_beaker_diameter','Rinse beaker diameter (mm)',10,250)])
        layout.columns(bounds,limits,checks)
        self.route_check=button('Check planned route · no motion',lambda:self.submit('check_route'),True)
        bounds.addLayout(layout.line(self.route_check,button('Workspace explorer…',self.open_workspace_explorer)))
        bounds.addWidget(self.note('Application bounds are optional. Controller checks sample reachable poses and cannot detect obstacles. Disabling checks reduces protection.'))
        mapped=layout.section(tabs,'Workspace map')
        self.map_feedback=self.note('No controller workspace map applied.')
        mapped.addWidget(self.map_feedback)
        self.fit_rack_button=button('Fit rack within map…',self.preview_rack_fit)
        self.clear_map_button=button('Remove saved map',self.clear_workspace_map)
        mapped.addLayout(layout.line(button('Workspace explorer…',self.open_workspace_explorer),self.fit_rack_button,self.clear_map_button))
        mapped.addWidget(self.note('Connect and home to scan. Maps are advisory. Verify the planned route again after adjusting the layout.'))

        cell=self.settings_tab('Cell && carrier')
        dimensions=QWidget()
        dims=QVBoxLayout(dimensions)
        dims.setContentsMargins(0,0,0,0)
        dims.addWidget(layout.pairs(self,'Beaker && cap (mm)',[('beaker_diameter', 'Body diameter'), ('beaker_height', 'Beaker height'), ('rim_diameter', 'Measured rim diameter'), ('cap_clearance', 'Diametral clearance'), ('cap_wall', 'Skirt wall'), ('cap_thickness', 'Plate thickness'), ('skirt_depth', 'Skirt depth'), ('re_hole', 'RE opening'), ('ce_hole', 'CE opening'), ('port_offset', 'RE/CE offset')]))
        dims.addWidget(layout.pairs(self,'Carrier && guide (mm)',[('rod_diameter', 'Rod diameter'), ('rod_length', 'Rod length'), ('shoulder_diameter', 'Shoulder diameter'), ('tip_below_shoulder', 'Tip below shoulder'), ('immersion', 'Target immersion'), ('we_clearance', 'WE clearance'), ('funnel_diameter', 'Guide mouth')]))
        dims.addStretch()
        self.sketch=CapSketch(self.s)
        self.sketch.setMinimumWidth(280)
        cap=QHBoxLayout()
        cap.addWidget(dimensions,2)
        cap.addWidget(self.sketch,1)
        cell.addLayout(cap)
        cell.addLayout(layout.line(button('Update sketch',self.update_sketch),button('Export STL + OpenSCAD…',self.export_cap,True)))
        cell.addWidget(self.note('Nominal 100 mL beaker · Ø50 × 70 mm. Measure the rim before printing. The vented cap needs separate RE/CE collars and contacts.'))

        tabs,self.rack_feedback,self.rack_diagram,panel=self.calibration_tab('Rack design',RackDiagram)
        self.rack_sections=tabs
        design=QFormLayout()
        self.combo_field(design,'rack_design','Design',[('Blind sockets','socket'),('Modular lattice','lattice')])
        self.rack_export=button('Export printing files…',self.export_rack,True)
        self.lattice_preset=button('Use lattice && adjust spacing',self.use_lattice)
        tools=QHBoxLayout()
        tools.addLayout(design)
        tools.addWidget(self.lattice_preset)
        tools.addStretch()
        tools.addWidget(self.rack_export)
        panel.insertLayout(0,tools)
        socket=layout.section(tabs,'Sockets')
        holder=layout.section(tabs,'Pickup holder')
        deck=layout.section(tabs,'Top support')
        feet=layout.section(tabs,'Feet && printer')
        guide=layout.section(tabs,'Assembly notes')
        self.rack_scroll=tabs.widget(0)
        self.socket_group=layout.pairs(self,'Legacy blind-socket rack (mm)', [('rack_socket_clearance','Socket diametral clearance',.1,3),('rack_socket_depth','Blind socket depth',1,200),('rack_post_height','Socket post height',2,250),('rack_socket_wall','Socket wall thickness',2,20),('rack_base_thickness','Base thickness',2,30),('rack_margin','Base edge margin',1,30)])
        self.holder_group=layout.pairs(self,'Pickup holder (mm)', [('holder_diameter','Grip body diameter',10,60),('holder_height','Grip body height',8,60),('holder_flange_diameter','Upper flange diameter',12,80),('holder_flange_thickness','Flange thickness',2,15),('holder_rod_depth','Rod socket depth',3,55),('holder_rod_clearance','Rod diametral clearance',.1,2),('holder_pad_diameter','Contact-pad recess diameter',2,30),('holder_pad_depth','Contact-pad recess depth',.2,8),('holder_wire_diameter','Wire passage diameter',.5,8),('holder_set_screw_diameter','Set-screw pilot diameter',1,6)])
        self.lattice_group=layout.pairs(self,'Top support and free-hanging rod (mm)', [('rack_holder_clearance','Holder recess clearance',.1,3),('rack_seat_depth','Holder locating depth',.5,10),('rack_deck_thickness','Top thickness',4,20),('rack_seat_wall','Seat outer wall',2,10),('rack_rib_width','Connecting rib width',4,20),('rack_hanging_length','Rod below holder bottom',5,200),('rack_tip_clearance','Tip clearance above bench',5,50),('rack_gripper_gap','Extra gap beyond flange',2,50)])
        self.module_group=layout.pairs(self,'Reusable parts and printer', [('rack_module_slots','Maximum slots per top module',1,12),('rack_peg_diameter','Foot peg diameter (mm)',3,8),('rack_peg_clearance','Peg socket clearance (mm)',.1,1.5),('rack_peg_length','Peg insertion length (mm)',1,6),('rack_foot_base','Foot base thickness (mm)',2,10),('rack_foot_column_diameter','Foot column diameter (mm)',6,16),('rack_foot_mount_hole','Foot fixing hole (mm)',2,4),('rack_printer_width','Printer usable width (mm)',40,500),('rack_printer_depth','Printer usable depth (mm)',40,500)])
        socket.addWidget(self.socket_group)
        holder.addWidget(self.holder_group)
        deck.addWidget(self.lattice_group)
        feet.addWidget(self.module_group)
        guide.addWidget(self.note('Rack coordinates and columns come from Robot calibration. Export includes complete rows through the last selected slot. Adjust spacing widens pitch or angle as needed and clears readiness without moving the robot.'))
        guide.addWidget(self.note('Hanging length must include the rod below the holder and any extra tip projection. Teach the actual gripping Z after assembly. Check holder compatibility with the cell cap and probe bracket separately.'))
        guide.addWidget(self.note('Print a fit trial first. Modular tops, feet and holders export separately. Secure each module to the bench. Reuse depends on matching dimensions and interfaces. Supply the contact, wire and retaining screw separately.'))

        qc=self.settings_tab('Quality checks')
        pickup=self.settings_group('Pickup image · hardware only',[
            ('record_images','Save handling photos'),('camera_check','Compare pickup and retrieval'),('pickup_reference','Reference PNG'),
            ('image_limit','Mean grayscale limit (0–255)',0,255)])
        pickup.layout().addRow(button('Select reference image…',self.choose_reference))
        pickup.layout().addRow(button('Calibrate images…',self.vision))
        pickup.layout().addRow(self.note('Drag a region in Calibrate images. Compare known good and empty grips. A match cannot prove retention.'))
        ocp=self.settings_group('Potential screening · OCP first',[
            ('ocp_check','Stop on unstable or out-of-range OCP'),('ocp_min','Minimum (V)',-3,3),
            ('ocp_max','Maximum (V)',-3,3),('ocp_span','Final-third span limit (V)',.001,6,3)])
        ocp.layout().addRow(self.note('Use chemistry-specific limits. OCP cannot establish electrical continuity.'))
        layout.columns(qc,pickup,ocp)
        qc.addLayout(layout.line(button('Review unresolved electrode location',self.recover_location)))
        qc.addWidget(self.note('Failed checks stop the run without recovery movement.'))
        from .platform_ui import PlatformEditor
        self.platform_editor=PlatformEditor(self)
        pages=[self.settings_tabs.widget(i) for i in range(7)]
        self.settings_tabs.clear()
        self.advanced=QTabWidget()
        self.measurement=QTabWidget()
        for i,title in ((3,'Workspace'),(4,'Cell && carrier'),(5,'Rack design')):
            self.advanced.addTab(pages[i],title)
        self.measurement.addTab(pages[1],'Defaults')
        self.measurement.addTab(pages[6],'Quality checks')
        for page,title in ((self.platform_editor,'Platform'),(pages[2],'Calibration'),(pages[0],'Devices'),
                           (self.measurement,'Measurement'),(self.advanced,'Advanced')):
            self.settings_tabs.addTab(page,title)
        self.settings_tabs.setCurrentIndex(0)
        for field in w.findChildren(QWidget):
            if self.platform_editor.isAncestorOf(field): continue
            if isinstance(field,(QSpinBox,QDoubleSpinBox)):
                field.setFixedWidth(max(110,field.minimumSizeHint().width()))
            elif isinstance(field,QLineEdit) and not isinstance(field.parentWidget(),(QSpinBox,QDoubleSpinBox)):
                field.setMaximumWidth(290)
            elif isinstance(field,QComboBox):
                field.setMaximumWidth(max(145,field.sizeHint().width()))
            elif isinstance(field,QPushButton):
                field.setSizePolicy(QSizePolicy.Policy.Maximum,QSizePolicy.Policy.Fixed)
            elif isinstance(field,QGroupBox) and isinstance(field.layout(),QFormLayout):
                field.layout().setContentsMargins(14,20,14,10)
                field.layout().setVerticalSpacing(4)
                field.layout().setHorizontalSpacing(10)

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
        hardware=self.mode.currentData()=='hardware'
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
        self.rehearse.setToolTip('Run pickup, release in cell, rinse and return with the gripper active; no potentiostat required. Uses settling time as the brief cell wait.')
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
            summary=json.loads((self.output/'summary.json').read_text())
            events=json.loads((self.output/'events.json').read_text())
            count=sum(r['completed'] for r in summary['measurements'].values())
            done=sum(e['state']=='done' for e in events)
            issues=[e['detail'].splitlines()[0] for e in events if e['state'] in ('failed','stopped','cleanup_error')]
            checks=sum(e['state'] in ('qc','vision') for e in events)
            suffix=issues[0] if issues else f"{checks} quality check{'s' if checks!=1 else ''} recorded"
            returned=f"{done} return{'s' if done!=1 else ''}"
            acquired=f"{count} complete trace{'s' if count!=1 else ''}"
            self.outcome.setText(f"{summary['mode']} · {status}   ·   {returned}   ·   {acquired}   ·   {suffix}")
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
    app=QApplication(sys.argv); app.setStyle('Fusion'); app.setStyleSheet(STYLE)
    window=Window(); window.show(); sys.exit(app.exec())

if __name__=='__main__': main()
