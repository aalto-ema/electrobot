"""Build the manual page. Device actions stay on the main window and worker."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .calibration_widgets import RobotTracker
from .widgets import button, card


def build(window):
    w, outer = window.page()
    split = QSplitter(Qt.Orientation.Horizontal)
    controls = QWidget()
    l = QVBoxLayout(controls)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(10)
    split.addWidget(controls)
    window.manual_tracker = RobotTracker()
    split.addWidget(window.manual_tracker)
    split.setSizes([680, 420])
    outer.addWidget(split, 1)
    window.home_note = window.note("")
    l.addWidget(window.home_note)
    actions = QHBoxLayout()
    window.manual_buttons = []
    window.motion_buttons = []
    for text, command in (("Read pose", "pose"), ("Home robot", "home")):
        b = button(text, lambda checked=False, c=command: window.submit(c))
        actions.addWidget(b)
        window.manual_buttons.append(b)
    window.manual_stop = button("Stop robot", window.stop_run)
    window.manual_stop.setObjectName("danger")
    actions.addWidget(window.manual_stop)
    actions.addWidget(button("Workspace explorer…", window.open_workspace_explorer))
    actions.addWidget(button("Find a working layout…", window.open_layout_wizard))
    actions.addStretch()
    l.addLayout(actions)
    window.pose_label = QLabel("X —    Y —    Z —    R —")
    window.pose_label.setObjectName("metric")
    l.addWidget(window.pose_label)
    window.manual_diagnostic = window.note("Robot checks: not yet run")
    l.addWidget(window.manual_diagnostic)
    checks = QHBoxLayout()
    window.manual_route_check = button(
        "Check planned route · no motion", lambda: window.submit("check_route")
    )
    checks.addWidget(window.manual_route_check)
    window.alarm_clear = button("Clear controller alarms", lambda: window.submit("clear_alarms"))
    checks.addWidget(window.alarm_clear)
    checks.addWidget(button("Diagnostic details…", window.show_robot_diagnostics))
    l.addLayout(checks)
    row = QHBoxLayout()
    jog, jl = card("Jog")
    step_row = QHBoxLayout()
    step_row.addWidget(QLabel("Step (mm / degrees)"))
    window.jog_step = QDoubleSpinBox()
    window.jog_step.setRange(0.1, 20)
    window.jog_step.setValue(1)
    step_row.addWidget(window.jog_step)
    step_row.addStretch()
    jl.addLayout(step_row)
    grid = QGridLayout()
    for axis, name in enumerate("XYZR"):
        grid.addWidget(QLabel(name), axis, 0)
        for column, sign in ((1, -1), (2, 1)):
            b = button(
                ("−" if sign < 0 else "+") + name,
                lambda checked=False, a=axis, v=sign: window.submit(
                    "jog", (a, v * window.jog_step.value())
                ),
            )
            grid.addWidget(b, axis, column)
            window.manual_buttons.append(b)
            window.motion_buttons.append(b)
    jl.addLayout(grid)
    row.addWidget(jog, 1)
    target, tl = card("Move to target")
    form = QFormLayout()
    window.target_fields = []
    for axis, value in zip("XYZR", (200, 0, 80, 0)):
        f = QDoubleSpinBox()
        f.setRange(-400, 400)
        f.setValue(value)
        form.addRow(axis + (" (°)" if axis == "R" else " (mm)"), f)
        window.target_fields.append(f)
    tl.addLayout(form)
    window.target_move = button(
        "Move to XYZ/R",
        lambda: window.submit("move", tuple(f.value() for f in window.target_fields)),
        True,
    )
    tl.addWidget(window.target_move)
    window.manual_buttons.append(window.target_move)
    window.motion_buttons.append(window.target_move)
    row.addWidget(target, 1)
    l.addLayout(row)
    bottom = QHBoxLayout()
    grip, gl = card("Gripper")
    window.grip_label = window.note("Commanded state: open. No pickup sensor is configured.")
    gl.addWidget(window.grip_label)
    for text, closed in (("Release · pump off", False), ("Close gripper", True)):
        b = button(text, lambda checked=False, c=closed: window.submit("grip", c))
        gl.addWidget(b)
        window.manual_buttons.append(b)
    b = button("Fully open · pump on", lambda: window.submit("open_fully"))
    gl.addWidget(b)
    window.manual_buttons.append(b)
    gl.addWidget(
        window.note(
            "Normal release turns the pump off and lets the fingers relax. Fully open actively spreads the fingers."
        )
    )
    bottom.addWidget(grip)
    teach, tt = card("Teach station")
    window.teach_station = QComboBox()
    window.teach_station.addItems(
        ["Rack first slot", "Cell seating pose", "Rinse dipping pose", "Travel height"]
    )
    tt.addWidget(window.teach_station)
    window.teach_button = button("Use current pose", window.teach_pose)
    tt.addWidget(window.teach_button)
    tt.addWidget(
        window.note(
            "Copies reported coordinates into Settings. Save the profile after checking clearance paths."
        )
    )
    bottom.addWidget(teach)
    l.addLayout(bottom)
    l.addStretch()
