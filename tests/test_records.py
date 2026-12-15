"""Failure injection for snapshots and acquisition. Never connect hardware."""

import json
import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from electrobot.acquisition import acquire
from electrobot.config import Settings
from electrobot.engine import Control, Experiment, SimPotentiostat, SimRobot
from electrobot.records import read_events, read_summary, save_json, save_settings
from electrobot.research import index_runs


class RecordTests(unittest.TestCase):
    def setUp(self):
        session = tempfile.TemporaryDirectory()
        self.addCleanup(session.cleanup)
        self.root = Path(session.name)
        self.s = Settings(electrodes=1)
        self.control = Control()
        self.control.wait = lambda seconds: self.control.check()

    def run_batch(self, **kwargs):
        return Experiment(
            self.s, self.control, lambda event: None, lambda *args: None, self.root, **kwargs
        ).run()

    def test_partial_json_never_replaces_valid_snapshot(self):
        path = self.root / "settings.json"
        save_json(path, {"original": 1})
        for operation in ("fsync", "replace"):
            with patch("electrobot.records.os." + operation, side_effect=OSError("disk error")):
                with self.assertRaises(OSError):
                    save_json(path, {"replacement": 2})
        with self.assertRaises(TypeError):
            save_json(path, {"bad": object()})
        self.assertEqual(json.loads(path.read_text()), {"original": 1})
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_previous_valid_configuration_and_version(self):
        path = self.root / "settings.json"
        path.write_text('{"run_name": "legacy"}')
        save_settings(path, self.s)
        self.assertEqual(json.loads(path.read_text())["schema_version"], 1)
        path.write_text("{")
        save_settings(path, self.s)
        self.assertEqual(json.loads(path.with_suffix(".bak").read_text())["run_name"], "legacy")
        for version in (0, 2, True, "1"):
            with self.assertRaisesRegex(ValueError, "schema"):
                Settings(schema_version=version).validate()

    def test_incomplete_run_remains_visible_and_readable(self):
        folder, _ = self.run_batch()
        original = read_events(folder)
        for name in ("summary.json", "events.json"):
            (folder / name).write_text('{"status":')
        with (folder / "events.jsonl").open("ab") as journal:
            journal.write(b'{"detail":"\xc3')
        self.assertEqual(read_events(folder), original)
        (folder / "events.json").write_text('[{"state":"done"}]')
        self.assertEqual(read_events(folder), original)
        self.assertEqual(read_summary(folder), {})
        self.assertEqual(index_runs(self.root)[0][3], "incomplete")

    def test_independent_publication_failures(self):
        for name in ("events.json", "timing.json", "summary.json"):
            with self.subTest(name=name):

                def fail_one(path, data, filename=name):
                    if path.name == filename:
                        raise OSError("read-only")
                    save_json(path, data)

                with patch("electrobot.engine.save_json", side_effect=fail_one):
                    folder, status = self.run_batch()
                self.assertEqual(status, "failed")
                self.assertIn(name, read_events(folder)[-1]["detail"])
                if name != "summary.json":
                    summary = read_summary(folder)
                    self.assertEqual(summary["status"], "failed")
                    self.assertTrue(summary["record_errors"])
                if name != "timing.json":
                    self.assertEqual(
                        json.loads((folder / "timing.json").read_text())["returned"], 1
                    )
                self.assertTrue((folder / "electrode-001.csv").exists())

    def test_journal_failure_stops_and_powers_down(self):
        robot = SimRobot(self.s, self.control)
        pot = SimPotentiostat()
        original = Path.open

        def write_error(path, *args, **kwargs):
            if path.name == "events.jsonl":
                raise OSError("disk full")
            return original(path, *args, **kwargs)

        with (
            patch.object(Path, "open", write_error),
            patch.object(robot, "stop") as stop,
            patch.object(pot, "cell_off") as off,
            patch.object(robot, "move") as move,
        ):
            folder, status = self.run_batch(robot=robot, potentiostat=pot)
        self.assertEqual(status, "failed")
        move.assert_not_called()
        stop.assert_called_once()
        self.assertEqual(off.call_count, 2)
        self.assertTrue(read_summary(folder)["record_errors"])

    def test_retained_callback_cannot_write_into_next_slot(self):
        pot = SimPotentiostat()
        records = {}
        callbacks = []

        def measure(method, slot, control, sample, stream):
            if callbacks:
                with self.assertRaisesRegex(RuntimeError, "Late measurement"):
                    callbacks[0](1, 0, 99)
            callbacks.append(sample)
            sample(0, 0, slot)

        pot.measure = measure
        for slot in (1, 2):
            acquire(
                self.root,
                self.s,
                slot,
                1,
                pot,
                self.control,
                lambda *a: None,
                records,
                lambda *a: None,
                sequence=False,
            )
        self.assertEqual([r["points"] for r in records.values()], [1, 1])
        self.assertNotIn("99", (self.root / "electrode-002.csv").read_text())

    def test_exception_hook_logs_locally_and_chains(self):
        import sys

        from electrobot.diagnostics import configure

        logger = logging.getLogger("electrobot")
        level = logger.level
        old_handlers = list(logger.handlers)
        try:
            with patch("sys.excepthook") as previous, patch("threading.excepthook"):
                configure(self.root)
                configure(self.root)
                sys.excepthook(RuntimeError, RuntimeError("UI test failure"), None)
                previous.assert_called_once()
                self.assertIn("UI test failure", (self.root / "logs/electrobot.log").read_text())
                self.assertEqual(len(logger.handlers), len(old_handlers) + 1)
        finally:
            for handler in list(logger.handlers):
                if handler not in old_handlers:
                    logger.removeHandler(handler)
                    handler.close()
            logger.setLevel(level)
