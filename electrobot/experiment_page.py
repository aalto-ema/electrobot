"""Build the experiment page. Device actions stay on the main window and worker."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import settings_layout as layout
from .calibration_widgets import RobotTracker
from .widgets import CameraPreview, Plot, button, card


def build(window):
    w, l = window.page()
    devices = QHBoxLayout()
    window.robot_status = QLabel("Robot · simulated")
    window.pot_status = QLabel("Potentiostat · simulated")
    window.robot_status.setMaximumWidth(240)
    window.pot_status.setMaximumWidth(320)
    window.pot_status.setWordWrap(True)
    devices.addWidget(window.robot_status)
    devices.addWidget(window.pot_status)
    devices.addStretch()
    window.connect_robot = button("Connect robot", lambda: window.submit("connect_robot"))
    window.connect_pot = button(
        "Connect potentiostat", lambda: window.submit("connect_potentiostat")
    )
    window.disconnect = button("Disconnect devices", window.disconnect_devices)
    window.disconnect.setToolTip(
        "Disconnecting the pneumatic gripper turns its pump off; secure any held electrode first."
    )
    for b in (window.connect_robot, window.connect_pot, window.disconnect):
        devices.addWidget(b)
    window.device_toggle = button("Devices…", window.refresh_controls)
    window.device_toggle.setCheckable(True)
    devices.addWidget(window.device_toggle)
    l.addLayout(devices)
    window.mode_note = window.note(
        "Simulation mode · synthetic CV data. Connect a real camera independently if desired."
    )
    l.addWidget(window.mode_note)
    dashboard = QSplitter(Qt.Orientation.Horizontal)
    experiment = QWidget()
    experiment_layout = QVBoxLayout(experiment)
    experiment_layout.setContentsMargins(0, 0, 0, 0)
    experiment_layout.setSpacing(10)
    dashboard.addWidget(experiment)
    window.setup_box = QWidget()
    setup = QHBoxLayout(window.setup_box)
    setup.setContentsMargins(0, 0, 0, 0)
    setup.setSpacing(14)
    window.batch_group = window.settings_group(
        "Batch",
        [
            ("run_name", "Run name"),
            ("first_electrode", "First rack slot", 1, 100),
            ("electrodes", "Electrodes", 1, 100),
            ("cycles", "CV cycles", 1, 100),
        ],
    )
    window.cv_group = window.settings_group(
        "Cyclic voltammetry · V vs reference",
        [
            ("start_v", "Start / end (V)", -3, 3),
            ("vertex1_v", "Upper vertex (V)", -3, 3),
            ("vertex2_v", "Lower vertex (V)", -3, 3),
            ("scan_rate", "Scan rate (V/s)", 0.0001, 10),
        ],
    )
    window.rinse_group = window.settings_group(
        "Conditioning & rinse",
        [
            ("settle", "Settle before CV (s)", 0, 600),
            ("rinse_dips", "Rinse dips", 1, 20),
            ("rinse_dwell", "Dwell per dip (s)", 0, 120),
        ],
    )
    for group in (window.batch_group, window.cv_group, window.rinse_group):
        group.layout().setVerticalSpacing(6)
        group.setStyleSheet("QSpinBox,QDoubleSpinBox,QLineEdit { padding:4px; }")
        setup.addWidget(group, 1)
    window.setup_tabs = QTabWidget()
    for f in (
        "first_electrode",
        "electrodes",
        "cycles",
        "start_v",
        "vertex1_v",
        "vertex2_v",
        "scan_rate",
        "settle",
        "rinse_dips",
        "rinse_dwell",
    ):
        window.fields[f].setMaximumWidth(142)
    window.setup_tabs.hide()
    experiment_layout.addWidget(window.setup_tabs)
    experiment_layout.addWidget(window.setup_box)
    actions = QHBoxLayout()
    window.start = button("▶  Start batch", window.start_run, True)
    window.pause = button("Pause", window.pause_run)
    window.stop = button("Stop", window.stop_run)
    window.stop.setObjectName("danger")
    window.rehearse = button("Robot rehearsal", lambda: window.start_run(rehearsal=True))
    actions.addWidget(window.start)
    actions.addWidget(window.rehearse)
    actions.addWidget(window.pause)
    actions.addWidget(window.stop)
    actions.addStretch()
    window.protocol_button = button("Protocol", window.edit_sequence)
    actions.addWidget(window.protocol_button)
    actions.addWidget(button("Run folder", window.open_output))
    experiment_layout.addLayout(actions)
    window.last_run = button("Run review", window.run_review)
    window.results = button("Analyse", window.analyse_latest)
    run_status = QHBoxLayout()
    window.state = QLabel("Ready")
    window.state.setObjectName("metric")
    run_status.addWidget(window.state)
    run_status.addStretch()
    window.progress = QProgressBar()
    window.progress.setFixedWidth(180)
    window.progress.setRange(0, window.s.electrodes)
    window.progress.setValue(0)
    run_status.addWidget(window.progress)
    window.outcome = QLabel()
    window.outcome.setWordWrap(True)
    window.outcome.hide()
    experiment_layout.addWidget(window.outcome)
    window.elapsed = QLabel()
    run_status.insertWidget(1, window.elapsed)
    window.elapsed_timer = QTimer(window)
    window.elapsed_timer.setInterval(500)
    window.elapsed_timer.timeout.connect(window.update_elapsed)
    window.progress.setFormat("%v / %m")
    run_status.insertWidget(3, window.last_run)
    run_status.insertWidget(4, window.results)
    for i in range(actions.count()):
        b = actions.itemAt(i).widget()
        if b:
            b.setStyleSheet("padding:9px 8px")
    experiment_layout.addLayout(run_status)
    window.preview_plan = button("Review batch", window.review_batch)
    window.preview_plan.setStyleSheet(
        "text-align:left;color:#006b62;background:#e8f5f2;padding:6px;border-radius:6px"
    )
    experiment_layout.addWidget(window.preview_plan)
    window.main_split = QSplitter(Qt.Orientation.Horizontal)
    graph, gl = card("Electrochemistry")
    tools = QHBoxLayout()
    tools.addWidget(QLabel("Display"))
    window.plot_selection = QComboBox()
    window.plot_selection.addItem("All electrodes", None)
    window.plot_selection.currentIndexChanged.connect(window.select_plot)
    tools.addWidget(window.plot_selection)
    tools.addStretch()
    gl.addLayout(tools)
    window.plot = Plot()
    window.plot.setMinimumWidth(300)
    window.plot.setMinimumHeight(210)
    gl.addWidget(window.plot)
    window.main_split.addWidget(graph)
    right = QWidget()
    rl = QVBoxLayout(right)
    rl.setContentsMargins(0, 0, 0, 0)
    rl.setSpacing(10)
    camera, cl = card("Camera")
    window.preview = CameraPreview()
    cl.addWidget(window.preview, 1)
    window.camera_status = QLabel("Disconnected")
    window.camera_status.setObjectName("note")
    window.camera_status.setWordWrap(True)
    cl.addWidget(window.camera_status)
    buttons = QHBoxLayout()
    window.connect_camera = button("Connect", window.camera_connect)
    window.disconnect_camera = button("Disconnect", window.camera_disconnect)
    window.snapshot = button("Snapshot", window.camera_snapshot)
    for b in (window.connect_camera, window.disconnect_camera, window.snapshot):
        buttons.addWidget(b)
    buttons.addWidget(button("Inspect…", window.vision))
    for i in range(buttons.count()):
        buttons.itemAt(i).widget().setStyleSheet("padding:8px 5px")
    cl.addLayout(buttons)
    window.live_tabs = QTabWidget()
    rl.addWidget(window.live_tabs)
    window.live_tabs.addTab(camera, "Camera")
    activity, al = card("Activity")
    window.log = QPlainTextEdit()
    window.log.setReadOnly(True)
    window.log.setMaximumBlockCount(2000)
    window.log.setMinimumHeight(60)
    al.addWidget(window.log)
    window.live_tabs.addTab(activity, "Activity")
    window.main_split.addWidget(right)
    electrodes, el = card("Robot & electrode queue")
    window.experiment_diagnostic = window.note("Robot checks: not yet run")
    el.addWidget(window.experiment_diagnostic)
    el.addWidget(button("Robot diagnostic details…", window.show_robot_diagnostics))
    window.experiment_tracker = RobotTracker()
    window.experiment_tracker.setMinimumHeight(280)
    el.addWidget(window.experiment_tracker, 3)
    window.samples_button = button("Samples…", window.choose_samples, True)
    el.addLayout(
        layout.line(window.samples_button, button("Inspect rack & queue", window.show_rack))
    )
    window.queue_table = QTableWidget(0, 3)
    window.queue_table.setHorizontalHeaderLabels(["Slot", "Sample", "Status"])
    window.queue_table.verticalHeader().hide()
    window.queue_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    window.queue_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    window.queue_table.setMinimumSize(240, 140)
    el.addWidget(window.queue_table, 2)
    dashboard.addWidget(electrodes)
    window.main_split.setSizes([432, 380])
    for index, stretch in enumerate((53, 47)):
        window.main_split.setStretchFactor(index, stretch)
    experiment_layout.addWidget(window.main_split, 1)
    dashboard.setSizes([812, 288])
    dashboard.setStretchFactor(0, 74)
    dashboard.setStretchFactor(1, 26)
    window.dashboard = dashboard
    window.queue_table.cellClicked.connect(window.inspect_slot)
    window.readiness = button("Readiness", window.show_readiness)
    window.library_quick = button("Library…", window.open_library)
    devices.insertWidget(3, window.readiness)
    devices.insertWidget(3, window.library_quick)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    dashboard.setMinimumSize(900, 620)
    scroll.setWidget(dashboard)
    l.addWidget(scroll, 1)
    window.camera_buttons_update()
