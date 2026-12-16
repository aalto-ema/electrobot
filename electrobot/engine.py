"""Hardware-independent experiment sequence and explicitly synthetic CV data."""

import json
import logging
import math
import threading
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .acquisition import acquire
from .records import save_json
from .robot_checks import TargetRejected

logger = logging.getLogger(__name__)


class Cancelled(Exception):
    pass


class Control:
    def __init__(self):
        self.cancel = threading.Event()
        self.resume = threading.Event()
        self.resume.set()

    def check(self):
        while not self.resume.wait(0.05):
            if self.cancel.is_set():
                raise Cancelled()
        if self.cancel.is_set():
            raise Cancelled()

    def wait(self, seconds):
        remaining = seconds
        while remaining > 0:
            self.check()
            start = time.monotonic()
            self.cancel.wait(min(0.05, remaining))
            remaining -= time.monotonic() - start
        self.check()


class SimRobot:
    def __init__(self, settings, control):
        self.s = settings
        self.control = control
        self.holding = False
        self.homed = True
        self.gripper_state = "released"
        self.current_pose = {"x": 200.0, "y": 0.0, "z": 80.0, "r": 0.0}
        self.pose_callback = lambda p: None
        self.diagnostic_callback = lambda d: None
        self.diagnostics = {
            "target": None,
            "actual": dict(self.current_pose),
            "fault": "",
            "preflight": "Simulation; no controller reachability check",
        }

    def diagnostic(self, **values):
        self.diagnostics.update(values)
        self.diagnostic_callback(dict(self.diagnostics))

    def move(self, pose):
        self.s.validate_pose(pose)
        target = dict(zip(("x", "y", "z", "r"), (*pose, self.s.tool_r) if len(pose) == 3 else pose))
        self.diagnostic(target=target)
        start = dict(self.current_pose)
        for step in range(1, 11):
            self.control.wait(0.08 / self.s.simulation_speed)
            self.current_pose = {k: start[k] + (target[k] - start[k]) * step / 10 for k in target}
            self.diagnostic(actual=dict(self.current_pose))
            self.pose_callback(dict(self.current_pose))

    def transfer(self, points):
        # Simulation follows the same geometry; it does not claim hardware blending.
        for pose in points:
            self.move(pose)

    def grip(self, closed):
        self.control.wait(0.4 / self.s.simulation_speed)
        self.holding = closed
        self.gripper_state = "closed" if closed else "released"

    def open_fully(self):
        self.control.wait(0.4 / self.s.simulation_speed)
        self.holding = False
        self.gripper_state = "fully_open"

    def connect(self):
        self.pose_callback(self.current_pose)

    def disconnect(self):
        pass

    def pose(self):
        self.diagnostic(actual=dict(self.current_pose))
        self.pose_callback(self.current_pose)
        return dict(self.current_pose)

    def home(self):
        self.move(self.s.home_target())
        self.homed = True

    def stop(self):
        pass


class SimPotentiostat:
    name = "Simulated EmStat4S LR"

    def __init__(self, s=None):
        self.s = s

    def connect(self):
        pass

    def disconnect(self):
        pass

    def cell_off(self):
        pass

    def validate_protocol(self, s):
        s.potential_points()

    def measure(self, s, index, control, point, stream=None):
        previous = 0
        for t, e, direction in s.potential_points():
            control.wait((t - previous) / s.simulation_speed)
            previous = t
            # Demonstration curve only; not a chemistry model.
            current = (
                direction * 5 + 45 * math.exp(-(((e - 0.18) / 0.09) ** 2))
                if direction > 0
                else -5 - 40 * math.exp(-(((e + 0.12) / 0.10) ** 2))
            ) * (1 + 0.04 * index)
            if s.technique == "OCP":
                point(t, 0.15 + 0.04 * math.exp(-t / 3), None)
            elif s.technique == "CA":
                point(t, e, 20 * (1 + 0.04 * index) / math.sqrt(0.1 + t))
            else:
                point(t, e, current)


class Experiment:
    def __init__(
        self,
        s,
        control,
        event,
        point,
        output=Path("runs"),
        robot=None,
        potentiostat=None,
        rehearsal=False,
        frames=None,
    ):
        self.frames = frames
        self.rehearsal = rehearsal
        self.s = s.validate()
        self.control = control
        self.event = event
        self.point = point
        self.output = Path(output)
        self.robot = robot
        self.potentiostat = potentiostat

    def run(self):
        from .timing import Timing

        clock = Timing()
        s = self.s.validate_batch(rehearsal=self.rehearsal)
        if s.mode == "hardware" and (
            self.robot is None or (not self.rehearsal and self.potentiostat is None)
        ):
            raise RuntimeError(
                "Hardware requires connected robot and potentiostat; simulation fallback is disabled"
            )
        robot = self.robot or SimRobot(s, self.control)
        pot = self.potentiostat if self.rehearsal else (self.potentiostat or SimPotentiostat(s))
        robot.s = s
        robot.control = self.control
        if s.mode == "hardware" and robot.holding:
            raise RuntimeError("Secure/release the held electrode before a new hardware batch")
        if s.mode == "hardware" and not robot.homed:
            raise RuntimeError("Home the robot before starting a hardware batch")
        from .protocols import methods

        if not self.rehearsal:
            for slot in s.slots():
                for method in methods(s, slot):
                    pot.validate_protocol(method)
        if s.mode == "hardware":
            initial = robot.pose()
            s.validate_pose(tuple(initial[k] for k in ("x", "y", "z", "r")))
            s.validate_pose((initial["x"], initial["y"], s.safe_z, s.tool_r))
        synthetic = s.mode == "simulation"
        origin_pose = robot.pose() if synthetic else initial
        from .run_review import station_revision

        marker = self.output / "recovery.json"
        if not synthetic and marker.exists():
            raise RuntimeError(
                "Unresolved electrode location. Inspect the cell and rack and acknowledge recovery in Quality checks."
            )
        if not synthetic and (s.camera_check or s.record_images):
            from PySide6.QtGui import QImage

            if self.frames is None or (s.camera_check and QImage(s.pickup_reference).isNull()):
                raise RuntimeError("Pickup camera or reference unavailable")
            self.frames.capture(self.control)
        speed = s.simulation_speed if synthetic else 1.0
        folder = self.output / (datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        folder.mkdir(parents=True)
        save_json(folder / "settings.json", asdict(s))
        import platform
        from importlib.metadata import PackageNotFoundError, version

        packages = {}
        for package in ("PySide6", "pypalmsens", "dobotkit", "opencv-python"):
            try:
                packages[package] = version(package)
            except PackageNotFoundError:
                pass
        save_json(
            folder / "environment.json",
            dict(
                schema=2,
                python=platform.python_version(),
                platform=platform.system(),
                packages=packages,
                robot=type(robot).__name__,
                potentiostat=getattr(pot, "name", None),
            ),
        )
        if not self.rehearsal:
            from .protocols import plan

            save_json(folder / "plan.json", plan(s))
        measurements = {}
        location = "rack"
        log = []
        status = "completed"
        electrode = None
        stages = {
            "preflight": "Route check",
            "pickup": "Pickup",
            "insert": "Insert",
            "retrieve": "Retrieve",
            "rinse": "Rinse",
            "return": "Return",
            "measure": "Measurement",
            "done": "Between samples",
            "failed": "Cleanup",
            "stopped": "Cleanup",
            "qc": "Quality check",
        }
        record_errors = []

        def emit(state, detail, **values):
            entry = {
                "time": datetime.now().isoformat(),
                "electrode": electrode,
                "state": state,
                "detail": detail,
            }
            entry.update(values)
            entry["elapsed_s"] = clock.switch(
                stages.get(state, clock.stage), electrode if state != "done" else None
            )
            entry["location"] = location
            if s.platform and electrode:
                entry["address"] = s.address(electrode)
            log.append(entry)
            try:
                with (folder / "events.jsonl").open("a", encoding="utf-8") as journal:
                    journal.write(json.dumps(entry) + "\n")
            except OSError as exc:
                logger.exception("Could not append event in %s", folder)
                record_errors.append(f"Event journal failed: {exc}")
                if state not in ("failed", "stopped", "cleanup_error"):
                    raise
            self.event(entry)

        visits = None

        def travel(x, y, z, returning=None):
            if visits is not None:
                _, steps, _ = next(visits)
                if steps[-1][1][:3] != (x, y, z):
                    raise RuntimeError("Platform route no longer matches station.")
            else:
                current = robot.pose()
                steps = s.travel_steps(
                    tuple(current[k] for k in ("x", "y", "z", "r")), (x, y, z), returning
                )
            horizontal = []
            for stage, pose in steps:
                if s.continuous_motion and stage.startswith("transfer "):
                    horizontal.append(pose)
                    continue
                if horizontal:
                    prior = clock.stage
                    clock.switch("XY transfer", electrode)
                    robot.transfer(horizontal)
                    clock.switch(prior, electrode)
                    horizontal = []
                prior = clock.stage
                if stage.startswith("transfer "):
                    clock.switch("XY transfer", electrode)
                robot.move(pose)
                clock.switch(prior, electrode)

        def checkpoint(place):
            nonlocal location
            location = place
            if not synthetic:
                save_json(marker, dict(run=folder.name, slot=electrode, commanded=place))

        def inspect(stage):
            if synthetic or not (s.camera_check or s.record_images):
                return
            from .quality import score

            clock.switch("Camera", electrode)
            frame = self.frames.capture(self.control)
            if not frame.save(str(folder / f"WE-{electrode:03d}-{stage}.png")):
                raise RuntimeError("Could not save pickup image")
            if stage == "return" or not s.camera_check:
                emit("photo", stage + " image saved")
                return
            difference = score(frame, s.pickup_reference, s.roi)
            emit(
                "vision",
                f"{stage} · image difference {difference:.2f} / limit {s.image_limit:g}",
                score=difference,
                limit=s.image_limit,
            )
            if difference > s.image_limit:
                raise RuntimeError("Pickup image mismatch. Inspect the gripper.")

        handling = False
        retain_home = False

        def lift(x, y):
            robot.move((x, y, s.safe_z))

        try:
            if isinstance(getattr(robot, "diagnostics", None), dict):
                robot.batch_active = True
            if pot is not None:
                pot.cell_off()
            if s.platform:
                start = origin_pose
                origin = tuple(start[k] for k in "xyzr")
                compiled = list(s.visits(origin, self.control.check))
                route = s.planned_route(origin, compiled)
                for _, pose in route:
                    s.validate_pose(pose)
                visits = iter(compiled)
            if s.mode == "hardware" and hasattr(robot, "preflight_route"):
                if hasattr(robot, "prepare_transfers"):
                    robot.prepare_transfers(tuple(initial[k] for k in ("x", "y", "z", "r")))
                    save_json(folder / "settings.json", asdict(s))
                emit("preflight", "Validating route from the current robot position")
                reused = robot.preflight_route(
                    route if s.platform else s.planned_route(tuple(initial[k] for k in "xyzr")),
                    purpose="rehearsal" if self.rehearsal else "run",
                )
                if reused:
                    emit(
                        "preflight",
                        f"Reused setup route check for {reused} poses. Live checks remain active.",
                        reused_samples=reused,
                    )
            if self.rehearsal:
                emit(
                    "rehearsal",
                    "Robot-only rehearsal: gripper actuates; no measurement or electrochemistry data",
                )
            handling = True
            robot.grip(False)
            for electrode in s.slots():
                self.control.check()
                x, y, _ = s.rack_pose(electrode)
                emit("pickup", f"Picking up electrode {electrode} from its rack slot")
                travel(x, y, s.rack_z)
                checkpoint("unknown")
                robot.grip(True)
                checkpoint("gripper")
                for _, pose in s.pickup_steps(electrode):
                    robot.move(pose)
                inspect("pickup")
                emit("insert", "Seating carrier in the cell fixture")
                travel(s.cell_x, s.cell_y, s.cell_z)
                checkpoint("unknown")
                robot.grip(False)
                checkpoint("cell")
                lift(s.cell_x, s.cell_y)
                clock.switch("Settling", electrode)
                self.control.wait(s.settle / speed)
                if self.rehearsal:
                    emit("wait", "Measurement omitted in robot-only rehearsal")
                else:
                    for number, method in enumerate(methods(s, electrode), 1):
                        acquire(
                            folder,
                            method,
                            electrode,
                            number,
                            pot,
                            self.control,
                            self.point,
                            measurements,
                            emit,
                            sequence=bool(s.sequence),
                        )
                emit("retrieve", "Retrieving carrier after cell disconnect")
                travel(s.cell_x, s.cell_y, s.cell_z)
                checkpoint("unknown")
                robot.grip(True)
                checkpoint("gripper")
                lift(s.cell_x, s.cell_y)
                inspect("retrieve")
                for dip in range(s.rinse_dips):
                    emit("rinse", f"Rinse dip {dip + 1} of {s.rinse_dips}")
                    travel(s.rinse_x, s.rinse_y, s.rinse_z)
                    self.control.wait(s.rinse_dwell / speed)
                    lift(s.rinse_x, s.rinse_y)
                emit("return", "Returning electrode to its original slot")
                travel(x, y, s.rack_z, electrode)
                checkpoint("unknown")
                robot.grip(False)
                checkpoint("rack")
                lift(x, y)
                if not synthetic:
                    marker.unlink()
                if s.record_images:
                    inspect("return")
                emit("done", f"Electrode {electrode} completed")
        except Cancelled:
            status = "stopped"
            emit("stopped", "Stopped; no automatic recovery movement")
        except Exception as exc:
            logger.exception("Run %s failed at slot %s", folder.name, electrode)
            if isinstance(exc, TargetRejected) and not handling and not synthetic:
                retain_home = robot.stationary_rejection()
            status = "failed"
            emit("failed", str(exc))
        finally:
            if hasattr(robot, "batch_active"):
                robot.batch_active = False
            clock.switch("Cleanup")
            cleanup_errors = []
            if status != "completed" and not retain_home:
                try:
                    robot.stop()
                except Exception as exc:
                    cleanup_errors.append(f"Robot stop failed: {exc}")
            try:
                if pot is not None:
                    pot.cell_off()
            except Exception as exc:
                cleanup_errors.append(f"Cell off failed: {exc}")
            for error in cleanup_errors:
                logger.error("%s: %s", folder.name, error)
                emit("cleanup_error", error)
            if cleanup_errors:
                status = "failed"

            def publish(filename, data):
                # Isolate failures so a bad diagnostic payload cannot suppress the summary.
                try:
                    save_json(folder / filename, data)
                    return True
                except (OSError, ValueError, TypeError, OverflowError) as exc:
                    logger.exception("Failed to publish %s for %s", filename, folder)
                    message = f"Could not save {filename}: {exc}"
                    record_errors.append(message)
                    emit("cleanup_error", message)
                    return False

            timing = clock.snapshot()
            timing["returned"] = sum(r["state"] == "done" for r in log)
            if not synthetic and hasattr(robot, "diagnostics"):
                publish("robot-diagnostics.json", robot.diagnostics)
            publish("timing.json", timing)
            publish("events.json", log)
            if record_errors:
                status = "failed"
            summary_saved = publish(
                "summary.json",
                {
                    "run_type": "robot_rehearsal" if self.rehearsal else "experiment",
                    "measurement_performed": any(m["points"] for m in measurements.values()),
                    "measurements": measurements,
                    "last_commanded_location": location,
                    "mode": s.mode,
                    "status": status,
                    "run_name": s.run_name,
                    "cleanup_errors": cleanup_errors,
                    "record_errors": record_errors,
                    "station_revision": station_revision(s),
                    "start_pose": origin_pose,
                    "grip_state_is_commanded": True,
                    "holding_electrode": robot.holding,
                    "last_electrode": electrode,
                },
            )
            if record_errors:
                status = "failed"
                if not summary_saved:
                    # Make the failure visible even when the final summary is unavailable.
                    publish("events.json", log)
        return folder, status
