"""Build the settings page. Device actions stay on the main window and worker."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import settings_layout as layout
from .calibration_widgets import CalibrationDiagram
from .rack_widgets import RackDiagram
from .widgets import CapSketch, button


def settings_tab(window, title):
    return layout.section(window.settings_tabs, title)


def calibration_tab(window, title, diagram_type=None):
    feedback = window.note("")
    feedback.setMaximumHeight(55)
    diagram = diagram_type() if diagram_type else CalibrationDiagram(workspace=True)
    sections, panel = layout.diagram_page(window.settings_tabs, title, diagram, feedback)
    return sections, feedback, diagram, panel


def build(window):
    w, l = window.page()
    w.setObjectName("settingsPage")
    w.setStyleSheet(layout.STYLE)
    l.setSpacing(8)
    actions = QHBoxLayout()
    window.save_button = button("Save configuration", window.save, True)
    window.load_button = button("Load configuration…", window.load)
    window.placement_export = button("Export placement PDF…", window.export_placement)
    window.library_button = button("Library…", window.open_library)
    actions.addWidget(window.library_button)
    actions.addWidget(window.save_button)
    actions.addWidget(window.load_button)
    actions.addWidget(window.placement_export)
    actions.addStretch()
    l.addLayout(actions)
    window.settings_tabs = QTabWidget()
    l.addWidget(window.settings_tabs)
    devices = settings_tab(window, "Devices")
    robot_link = window.settings_group(
        "DobotLink",
        [
            ("robot_port", "Robot port"),
            ("robot_host", "Host"),
            ("robot_ws_port", "WebSocket port", 1, 65535),
            ("robot_timeout", "RPC timeout (s)", 1, 30),
        ],
    )
    instrument = window.settings_group(
        "PalmSens && camera",
        [
            ("potentiostat_id", "Potentiostat ID"),
            ("sdk_timeout", "SDK timeout margin (s)", 5, 120),
            ("camera_index", "Camera index", -1, 20),
        ],
    )
    window.fields["robot_port"].setToolTip("auto, COM port or cu.usbmodem device")
    window.fields["potentiostat_id"].setPlaceholderText("Blank for one device")
    window.fields["camera_index"].setSpecialValueText("Auto")
    layout.columns(devices, robot_link, instrument)
    devices.addWidget(
        window.note(
            "Start DobotLink on the robot computer. Disconnect before changing connection settings. PalmSens requires its .NET runtime and USB drivers."
        )
    )

    protocol = settings_tab(window, "Measurement defaults")
    inputs = window.settings_group(
        "Acquisition",
        [
            ("step_v", "Potential step (V)", 0.0001, 1),
            ("reference_label", "Reference electrode"),
            ("simulation_speed", "Simulation multiplier", 0.1, 100),
        ],
    )
    acquisition = QGroupBox("Instrument defaults")
    f = QFormLayout(acquisition)
    window.combo_field(
        f,
        "current_range_ua",
        "Fixed current range",
        [(f"{v:g} µA", v) for v in (0.001, 0.01, 0.1, 1, 10, 100, 1000, 10000)],
    )
    window.combo_field(f, "power_frequency", "Mains frequency", [("50 Hz", 50), ("60 Hz", 60)])
    layout.columns(protocol, inputs, acquisition)
    protocol.addWidget(
        window.note(
            "CV returns to the start potential. Sweep times are nominal. The speed multiplier applies only to simulation."
        )
    )

    tabs, window.calibration_feedback, window.calibration_diagram, _ = calibration_tab(
        window, "Robot calibration"
    )
    window.robot_sections = tabs
    robot = layout.section(tabs, "Rack && stations")
    window.calibration_scroll = tabs.widget(0)
    rack_positions = window.settings_group(
        "Rack geometry (mm)",
        [
            ("rack_columns", "Columns", 1, 20),
            ("rack_pitch", "Slot pitch"),
            ("rack_z", "Gripping Z", -100, 300),
        ],
    )
    window.legacy_rack = rack_positions
    form = rack_positions.layout()
    window.combo_field(
        form,
        "rack_layout",
        "Arrangement",
        [("Rectangular grid", "rectangular"), ("Radial arcs", "radial")],
    )
    window.field(form, "rack_x", "First slot X", -400, 400)
    window.field(form, "rack_y", "First slot Y", -400, 400)
    window.field(form, "rack_radius", "First radius", 1, 400)
    window.field(form, "rack_start_angle", "First angle (°)", -180, 180)
    window.field(form, "rack_angle_step", "Angle step (°)", 0.1, 90)
    stations = layout.matrix(
        window,
        "Station coordinates (mm)",
        ("X", "Y", "Z"),
        [
            ("Cell", [("cell_x", -400, 400), ("cell_y", -400, 400), ("cell_z", -100, 300)]),
            ("Rinse", [("rinse_x", -400, 400), ("rinse_y", -400, 400), ("rinse_z", -100, 300)]),
        ],
    )
    rotation = window.settings_group(
        "Tool",
        [("safe_z", "Travel Z (mm)", -100, 300), ("tool_r", "Carrier rotation (°)", -90, 90)],
    )
    side = QWidget()
    side_layout = QVBoxLayout(side)
    side_layout.setContentsMargins(0, 0, 0, 0)
    side_layout.addWidget(stations)
    side_layout.addWidget(rotation)
    side_layout.addWidget(
        window.note(
            "Cell Z sets seating depth. Rinse Z sets dip depth. Arc pitch is radial and angles increase from +X to +Y."
        )
    )
    layout.columns(robot, rack_positions, side)

    window.module_teach = QGroupBox("Teach modular racks")
    teaching = QFormLayout(window.module_teach)
    form.takeRow(window.fields["rack_z"]).labelItem.widget().deleteLater()
    rotation.layout().addRow("Rack grip Z (mm)", window.fields["rack_z"])
    teaching.addRow(
        window.note(
            "With a homed arm, position the tool at A1, then A4. Capture each pose in order. This aligns every module and both stations."
        )
    )
    teaching.addRow(button("1   Capture A1", lambda: window.capture_reference(1)))
    teaching.addRow(button("2   Align from A4", lambda: window.capture_reference(4)))
    teaching.addRow(
        window.note(
            "Verify cell, rinse and Travel Z separately. Use Manual robot to teach the stations."
        )
    )
    # Share the grip field between layouts without duplicating its value.
    robot.itemAt(0).layout().insertWidget(0, window.module_teach, 1, Qt.AlignmentFlag.AlignTop)
    motion = layout.section(tabs, "Motion")
    layout.columns(
        motion,
        window.settings_group(
            "Transfers",
            [
                ("route_simplification", "Route simplification"),
                ("continuous_motion", "Continuous motion (queued)"),
                ("robot_direct_speed", "Direct Cartesian speed (100% ratio)"),
                ("robot_velocity", "Velocity setting", 0.1, 100),
                ("robot_acceleration", "Acceleration setting", 0.1, 100),
            ],
        ),
        window.settings_group(
            "Completion && gripping",
            [
                ("motion_timeout", "Motion timeout (s)", 1, 120),
                ("home_timeout", "Homing timeout (s)", 20, 180),
                ("position_tolerance", "XYZ tolerance (mm)", 0.05, 5),
                ("rotation_tolerance", "R tolerance (°)", 0.1, 5),
                ("grip_dwell", "Gripper dwell (s)", 0.1, 10),
            ],
        ),
    )
    motion.addWidget(
        window.note(
            "Route simplification checks shortcuts with the controller. Continuous motion queues horizontal moves and can still slow at corners. Lifts, descents and gripping finish separately. Velocity and acceleration are SDK settings."
        )
    )

    plans = layout.section(tabs, "Layouts && presets")
    window.plan_feedback = window.note("")
    window.clear_plan_button = button(
        "Remove plan · straight transfers", window.clear_transfer_plan
    )
    window.preset_button = button(
        "Compact rehearsal from current pose", window.compact_rehearsal_preset
    )
    window.screening_preset_button = button(
        "32-electrode screening preset", window.apply_screening_preset
    )
    plans.addLayout(
        layout.line(
            button("Find a working layout…", window.open_layout_wizard, True),
            window.clear_plan_button,
        )
    )
    plans.addWidget(window.plan_feedback)
    plans.addLayout(layout.line(window.preset_button, window.screening_preset_button))
    plans.addWidget(
        window.note(
            "Compact uses the live pose as slot 1 with 10 mm offsets and a 5 mm lift for an empty gripper. Screening uses two arcs of 16 at radii 210 and 250 mm and disables application bounds. Both presets clear readiness without moving the robot."
        )
    )

    ready = layout.section(tabs, "Readiness")
    window.review_route = button(
        "Check planned route · no motion", lambda: window.submit("check_route")
    )
    ready.addLayout(
        layout.line(window.review_route, button("Review readiness", window.show_readiness))
    )
    ready.addWidget(
        window.settings_group(
            "Hardware batch readiness",
            [
                ("calibrated", "Station poses and paths calibrated"),
                ("fixture_verified", "Gripper, seating and dry contact verified"),
            ],
        )
    )
    ready.addWidget(
        window.note(
            "Verify physical clearance, pickup and electrical contact before marking ready. Reported position alone cannot confirm them."
        )
    )
    for key, tip in {
        "rack_columns": "Slots increase along +X across this many columns, then advance one pitch along +Y.",
        "rack_pitch": "Center-to-center distance between adjacent rack slots in X and Y.",
        "rack_z": "Reported robot tool Z when gripping; not the electrode tip height.",
        "cell_z": "Reported robot tool Z when seating/retrieving the carrier.",
        "rinse_z": "Reported robot tool Z at the bottom of each rinse dip.",
        "safe_z": "Absolute tool Z for horizontal transfers; must be above every station approach Z.",
        "tool_r": "Rotation about vertical Z, applied at every station; it does not tilt the electrode.",
        "position_tolerance": "Maximum XYZ distance error accepted after queue completion.",
        "rotation_tolerance": "Maximum R angle error accepted after queue completion.",
    }.items():
        window.fields[key].setToolTip(tip)
    home = layout.section(tabs, "Home")
    home.addWidget(
        window.settings_group(
            "Home destination",
            [
                ("home_x", "X (mm)", -400, 400),
                ("home_y", "Y (mm)", -400, 400),
                ("home_z", "Z (mm)", -400, 400),
                ("home_r", "R (°)", -90, 90),
            ],
        )
    )
    home.addWidget(
        window.note(
            "Only Home robot starts the controller homing routine. The target is its final pose. The firmware controls the path. Clear fixtures and secure any electrode first. A stop or alarm clear still requires homing."
        )
    )
    home.addLayout(
        layout.line(
            button("Use current homed pose", window.copy_home),
            button("Restore 200, 0, 0, 0", lambda: window.set_home((200, 0, 0, 0))),
        )
    )
    tabs, window.workspace_feedback, window.workspace_diagram, _ = calibration_tab(
        window, "Workspace"
    )
    window.workspace_sections = tabs
    bounds = layout.section(tabs, "Bounds && checks")
    window.workspace_scroll = tabs.widget(0)
    limits = layout.matrix(
        window,
        "Workspace limits (mm)",
        ("Minimum", "Maximum"),
        [
            (
                axis.upper(),
                [(f"workspace_{axis}_min", -400, 400), (f"workspace_{axis}_max", -400, 400)],
            )
            for axis in "xyz"
        ]
        + [("Radius", [("workspace_radius_min", 0, 400), ("workspace_radius_max", 1, 400)])],
    )
    window.field(None, "workspace_enabled", "Enforce configured bounds")
    enabled = window.fields["workspace_enabled"]
    enabled.setText("Enforce configured bounds")
    limits.layout().addWidget(enabled, 5, 0, 1, 3)
    checks = window.settings_group(
        "Controller && fixtures",
        [
            ("controller_preflight", "Check controller pose limits"),
            ("reuse_route_check", "Reuse once within 2 min while stationary"),
            ("conservative_queries", "Slow probing (0.5 s + 2 s every 50)"),
            ("reachability_step", "Sample spacing (mm)", 1, 50),
            ("motion_stall_timeout", "No-progress timeout (s)", 1, 60),
            ("rinse_beaker_diameter", "Rinse beaker diameter (mm)", 10, 250),
        ],
    )
    window.fields["reuse_route_check"].setToolTip(
        "Also allow a matching repeat check or measurement to reuse the result within two "
        "minutes. Robot rehearsal already reuses a matching setup check once while stationary."
    )
    layout.columns(bounds, limits, checks)
    window.route_check = button(
        "Check planned route · no motion", lambda: window.submit("check_route"), True
    )
    bounds.addLayout(
        layout.line(
            window.route_check, button("Workspace explorer…", window.open_workspace_explorer)
        )
    )
    bounds.addWidget(
        window.note(
            "Application bounds are optional. Controller checks sample reachable poses and cannot detect obstacles. Disabling checks reduces protection."
        )
    )
    mapped = layout.section(tabs, "Workspace map")
    window.map_feedback = window.note("No controller workspace map applied.")
    mapped.addWidget(window.map_feedback)
    window.fit_rack_button = button("Fit rack within map…", window.preview_rack_fit)
    window.clear_map_button = button("Remove saved map", window.clear_workspace_map)
    mapped.addLayout(
        layout.line(
            button("Workspace explorer…", window.open_workspace_explorer),
            window.fit_rack_button,
            window.clear_map_button,
        )
    )
    mapped.addWidget(
        window.note(
            "Connect and home to scan. Maps are advisory. Verify the planned route again after adjusting the layout."
        )
    )

    cell = settings_tab(window, "Cell && carrier")
    dimensions = QWidget()
    dims = QVBoxLayout(dimensions)
    dims.setContentsMargins(0, 0, 0, 0)
    dims.addWidget(
        layout.pairs(
            window,
            "Beaker && cap (mm)",
            [
                ("beaker_diameter", "Body diameter"),
                ("beaker_height", "Beaker height"),
                ("rim_diameter", "Measured rim diameter"),
                ("cap_clearance", "Diametral clearance"),
                ("cap_wall", "Skirt wall"),
                ("cap_thickness", "Plate thickness"),
                ("skirt_depth", "Skirt depth"),
                ("re_hole", "RE opening"),
                ("ce_hole", "CE opening"),
                ("port_offset", "RE/CE offset"),
            ],
        )
    )
    dims.addWidget(
        layout.pairs(
            window,
            "Carrier && guide (mm)",
            [
                ("rod_diameter", "Rod diameter"),
                ("rod_length", "Rod length"),
                ("shoulder_diameter", "Shoulder diameter"),
                ("tip_below_shoulder", "Tip below shoulder"),
                ("immersion", "Target immersion"),
                ("we_clearance", "WE clearance"),
                ("funnel_diameter", "Guide mouth"),
            ],
        )
    )
    dims.addStretch()
    window.sketch = CapSketch(window.s)
    window.sketch.setMinimumWidth(280)
    cap = QHBoxLayout()
    cap.addWidget(dimensions, 2)
    cap.addWidget(window.sketch, 1)
    cell.addLayout(cap)
    cell.addLayout(
        layout.line(
            button("Update sketch", window.update_sketch),
            button("Export STL + OpenSCAD…", window.export_cap, True),
        )
    )
    cell.addWidget(
        window.note(
            "Nominal 100 mL beaker · Ø50 × 70 mm. Measure the rim before printing. The vented cap needs separate RE/CE collars and contacts."
        )
    )

    tabs, window.rack_feedback, window.rack_diagram, panel = calibration_tab(
        window, "Rack design", RackDiagram
    )
    window.rack_sections = tabs
    design = QFormLayout()
    window.combo_field(
        design,
        "rack_design",
        "Design",
        [("Blind sockets", "socket"), ("Modular lattice", "lattice")],
    )
    window.rack_export = button("Export printing files…", window.export_rack, True)
    window.lattice_preset = button("Use lattice && adjust spacing", window.use_lattice)
    tools = QHBoxLayout()
    tools.addLayout(design)
    tools.addWidget(window.lattice_preset)
    tools.addStretch()
    tools.addWidget(window.rack_export)
    panel.insertLayout(0, tools)
    socket = layout.section(tabs, "Sockets")
    holder = layout.section(tabs, "Pickup holder")
    deck = layout.section(tabs, "Top support")
    feet = layout.section(tabs, "Feet && printer")
    guide = layout.section(tabs, "Assembly notes")
    window.rack_scroll = tabs.widget(0)
    window.socket_group = layout.pairs(
        window,
        "Legacy blind-socket rack (mm)",
        [
            ("rack_socket_clearance", "Socket diametral clearance", 0.1, 3),
            ("rack_socket_depth", "Blind socket depth", 1, 200),
            ("rack_post_height", "Socket post height", 2, 250),
            ("rack_socket_wall", "Socket wall thickness", 2, 20),
            ("rack_base_thickness", "Base thickness", 2, 30),
            ("rack_margin", "Base edge margin", 1, 30),
        ],
    )
    window.holder_group = layout.pairs(
        window,
        "Pickup holder (mm)",
        [
            ("holder_diameter", "Grip body diameter", 10, 60),
            ("holder_height", "Grip body height", 8, 60),
            ("holder_flange_diameter", "Upper flange diameter", 12, 80),
            ("holder_flange_thickness", "Flange thickness", 2, 15),
            ("holder_rod_depth", "Rod socket depth", 3, 55),
            ("holder_rod_clearance", "Rod diametral clearance", 0.1, 2),
            ("holder_pad_diameter", "Contact-pad recess diameter", 2, 30),
            ("holder_pad_depth", "Contact-pad recess depth", 0.2, 8),
            ("holder_wire_diameter", "Wire passage diameter", 0.5, 8),
            ("holder_set_screw_diameter", "Set-screw pilot diameter", 1, 6),
        ],
    )
    window.lattice_group = layout.pairs(
        window,
        "Top support and free-hanging rod (mm)",
        [
            ("rack_holder_clearance", "Holder recess clearance", 0.1, 3),
            ("rack_seat_depth", "Holder locating depth", 0.5, 10),
            ("rack_deck_thickness", "Top thickness", 4, 20),
            ("rack_seat_wall", "Seat outer wall", 2, 10),
            ("rack_rib_width", "Connecting rib width", 4, 20),
            ("rack_hanging_length", "Rod below holder bottom", 5, 200),
            ("rack_tip_clearance", "Tip clearance above bench", 5, 50),
            ("rack_gripper_gap", "Extra gap beyond flange", 2, 50),
        ],
    )
    window.module_group = layout.pairs(
        window,
        "Reusable parts and printer",
        [
            ("rack_module_slots", "Maximum slots per top module", 1, 12),
            ("rack_peg_diameter", "Foot peg diameter (mm)", 3, 8),
            ("rack_peg_clearance", "Peg socket clearance (mm)", 0.1, 1.5),
            ("rack_peg_length", "Peg insertion length (mm)", 1, 6),
            ("rack_foot_base", "Foot base thickness (mm)", 2, 10),
            ("rack_foot_column_diameter", "Foot column diameter (mm)", 6, 16),
            ("rack_foot_mount_hole", "Foot fixing hole (mm)", 2, 4),
            ("rack_printer_width", "Printer usable width (mm)", 40, 500),
            ("rack_printer_depth", "Printer usable depth (mm)", 40, 500),
        ],
    )
    socket.addWidget(window.socket_group)
    holder.addWidget(window.holder_group)
    deck.addWidget(window.lattice_group)
    feet.addWidget(window.module_group)
    guide.addWidget(
        window.note(
            "Rack coordinates and columns come from Robot calibration. Export includes complete rows through the last selected slot. Adjust spacing widens pitch or angle as needed and clears readiness without moving the robot."
        )
    )
    guide.addWidget(
        window.note(
            "Hanging length must include the rod below the holder and any extra tip projection. Teach the actual gripping Z after assembly. Check holder compatibility with the cell cap and probe bracket separately."
        )
    )
    guide.addWidget(
        window.note(
            "Print a fit trial first. Modular tops, feet and holders export separately. Secure each module to the bench. Reuse depends on matching dimensions and interfaces. Supply the contact, wire and retaining screw separately."
        )
    )

    qc = settings_tab(window, "Quality checks")
    pickup = window.settings_group(
        "Pickup image · hardware only",
        [
            ("record_images", "Save handling photos"),
            ("camera_check", "Compare pickup and retrieval"),
            ("pickup_reference", "Reference PNG"),
            ("image_limit", "Mean grayscale limit (0–255)", 0, 255),
        ],
    )
    pickup.layout().addRow(button("Select reference image…", window.choose_reference))
    pickup.layout().addRow(button("Calibrate images…", window.vision))
    pickup.layout().addRow(
        window.note(
            "Drag a region in Calibrate images. Compare known good and empty grips. A match cannot prove retention."
        )
    )
    ocp = window.settings_group(
        "Potential screening · OCP first",
        [
            ("ocp_check", "Stop on unstable or out-of-range OCP"),
            ("ocp_min", "Minimum (V)", -3, 3),
            ("ocp_max", "Maximum (V)", -3, 3),
            ("ocp_span", "Final-third span limit (V)", 0.001, 6, 3),
        ],
    )
    ocp.layout().addRow(
        window.note("Use chemistry-specific limits. OCP cannot establish electrical continuity.")
    )
    layout.columns(qc, pickup, ocp)
    qc.addLayout(
        layout.line(button("Review unresolved electrode location", window.recover_location))
    )
    qc.addWidget(window.note("Failed checks stop the run without recovery movement."))
    from .platform_ui import PlatformEditor

    window.platform_editor = PlatformEditor(window)
    pages = [window.settings_tabs.widget(i) for i in range(7)]
    window.settings_tabs.clear()
    window.advanced = QTabWidget()
    window.measurement = QTabWidget()
    for i, title in ((3, "Workspace"), (4, "Cell && carrier"), (5, "Rack design")):
        window.advanced.addTab(pages[i], title)
    window.measurement.addTab(pages[1], "Defaults")
    window.measurement.addTab(pages[6], "Quality checks")
    for page, title in (
        (window.platform_editor, "Platform"),
        (pages[2], "Calibration"),
        (pages[0], "Devices"),
        (window.measurement, "Measurement"),
        (window.advanced, "Advanced"),
    ):
        window.settings_tabs.addTab(page, title)
    window.settings_tabs.setCurrentIndex(0)
    for field in w.findChildren(QWidget):
        if window.platform_editor.isAncestorOf(field):
            continue
        if isinstance(field, (QSpinBox, QDoubleSpinBox)):
            field.setFixedWidth(max(110, field.minimumSizeHint().width()))
        elif isinstance(field, QLineEdit) and not isinstance(
            field.parentWidget(), (QSpinBox, QDoubleSpinBox)
        ):
            field.setMaximumWidth(290)
        elif isinstance(field, QComboBox):
            field.setMaximumWidth(max(145, field.sizeHint().width()))
        elif isinstance(field, QPushButton):
            field.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        elif isinstance(field, QGroupBox) and isinstance(field.layout(), QFormLayout):
            field.layout().setContentsMargins(14, 20, 14, 10)
            field.layout().setVerticalSpacing(4)
            field.layout().setHorizontalSpacing(10)
