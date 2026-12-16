"""Stationary setup to rehearsal handoff with device doubles only."""

from dataclasses import replace
import unittest
from unittest.mock import patch

from electrobot.config import Settings
from electrobot.drivers import DobotRobot
from electrobot.engine import Cancelled, Control
from electrobot.platform_geometry import preset
from electrobot.robot_checks import TargetRejected
from test_drivers import FakeArm


class Immediate(Control):
    def wait(self, seconds):
        self.check()


class RehearsalCheckTests(unittest.TestCase):
    def setUp(self):
        self.s = preset(Settings(electrodes=8))
        self.s.mode = "hardware"
        self.robot = DobotRobot(self.s, Immediate(), arm_factory=FakeArm)
        self.robot.connect()
        self.robot.home()
        self.origin = (200, 0, 0, 0)
        self.route = self.s.planned_route(self.origin)

    def rehearse(self, route=None):
        self.robot.control = Immediate()
        self.robot.batch_active = True
        return self.robot.preflight_route(route or self.route, purpose="rehearsal")

    def test_setup_survives_readiness_and_delay_once(self):
        robot = self.robot
        with patch("electrobot.drivers.time.monotonic", return_value=0):
            robot.preflight_route(self.route)
        count = robot.diagnostics["query_count"]
        self.assertGreater(count, 0)
        robot.s = replace(self.s, calibrated=True, fixture_verified=True)
        robot.poll_health()
        with (
            patch.object(robot, "read_alarms", wraps=robot.read_alarms) as alarms,
            patch.object(robot.s, "validate_pose", wraps=robot.s.validate_pose) as bounds,
            patch("electrobot.drivers.time.monotonic", return_value=600),
        ):
            self.assertEqual(self.rehearse(), count)
            self.assertEqual(alarms.call_count, 2)
            self.assertGreaterEqual(bounds.call_count, count)
        self.assertEqual(robot.diagnostics["query_count"], 0)
        robot.check_pose(self.origin, "already checked")
        self.assertEqual(robot.diagnostics["query_count"], 0)
        robot.check_pose((200.1, 0, 0, 0), "unseen feedback")
        self.assertEqual(robot.diagnostics["query_count"], 1)
        self.assertEqual(self.rehearse(), 0)
        self.assertEqual(robot.diagnostics["query_count"], count)

    def test_measurement_still_checks_by_default(self):
        self.robot.preflight_route(self.route)
        self.robot.control = Immediate()
        self.robot.preflight_route(self.route, purpose="run")
        self.assertGreater(self.robot.diagnostics["query_count"], 0)
        self.assertEqual(self.rehearse(), 0)

    def test_route_or_setting_change_requires_fresh_queries(self):
        for changed in (
            replace(self.s, order=list(reversed(self.s.slots()))),
            replace(self.s, rinse_dips=self.s.rinse_dips + 1),
            replace(self.s, reachability_step=5),
            replace(self.s, continuous_motion=not self.s.continuous_motion),
        ):
            self.robot.s = self.s
            self.robot.preflight_route(self.route)
            self.robot.s = changed
            self.assertEqual(self.rehearse(changed.planned_route(self.origin)), 0)
            self.assertGreater(self.robot.diagnostics["query_count"], 0)

    def test_observed_pose_change_grip_rehome_and_reconnect_invalidate(self):
        robot = self.robot
        for action in ("drift", "grip", "home", "disconnect", "feedback"):
            with self.subTest(action=action):
                robot.preflight_route(self.route)
                if action == "drift":
                    robot.arm.current["x"] += 0.001
                    robot.pose()
                    robot.arm.current["x"] = 200
                elif action == "grip":
                    robot.grip(False)
                elif action == "feedback":
                    with patch.object(robot.arm.cmds, "get_alarms_state", return_value=None):
                        robot.read_alarms()
                else:
                    if action == "disconnect":
                        robot.disconnect()
                        robot.connect()
                    robot.home()
                self.assertEqual(self.rehearse(), 0)
                self.assertGreater(robot.diagnostics["query_count"], 0)

    def test_late_alarm_and_cancel_block_reuse(self):
        robot = self.robot
        robot.preflight_route(self.route)
        with patch.object(robot.arm.cmds, "get_alarms_state", side_effect=[[0], [1]]):
            with self.assertRaisesRegex(RuntimeError, "Controller alarm"):
                self.rehearse()
        self.assertEqual(self.rehearse(), 0)
        robot.preflight_route(self.route)
        robot.control.cancel.set()
        with self.assertRaises(Cancelled):
            robot.preflight_route(self.route, purpose="rehearsal")
        self.assertEqual(self.rehearse(), 0)

    def test_failed_or_unmonitored_check_never_supplies_a_pass(self):
        robot = self.robot
        robot.preflight_route(self.route)
        robot.arm.limited = lambda p: True
        with self.assertRaises(TargetRejected):
            robot.preflight_route(self.route)
        robot.arm.limited = lambda p: False
        self.assertEqual(self.rehearse(), 0)
        robot.batch_active = False
        with patch.object(robot.arm.cmds, "get_alarms_state", return_value=None):
            robot.preflight_route(self.route)
        self.assertEqual(self.rehearse(), 0)
