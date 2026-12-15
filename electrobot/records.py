"""Write a complete snapshot before publishing it. Keep the journal append-only."""

import json
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

logger = logging.getLogger(__name__)


def save_json(path, data):
    path = Path(path)
    # A sibling file keeps replacement on the same filesystem. Windows requires
    # closing the file before replacing the destination.
    tmp = NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    )
    try:
        with tmp:
            json.dump(data, tmp, indent=2, allow_nan=False)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    if os.name == "posix":
        try:
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            # Some network and removable filesystems cannot sync a directory.
            logger.warning("Directory sync unavailable for %s", path.parent, exc_info=True)


def save_settings(path, settings):
    from dataclasses import asdict

    from .config import Settings

    if path.exists():
        try:
            previous = json.loads(path.read_text(encoding="utf-8"))
            Settings(**previous).validate()
        except (ValueError, TypeError, KeyError, AttributeError):
            logger.warning("Keeping previous backup because %s is invalid", path)
        else:
            save_json(path.with_suffix(".bak"), previous)
    save_json(path, asdict(settings))


def read_summary(folder):
    """Treat absent or damaged summaries as incomplete, never as success."""
    path = folder / "summary.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("measurements", {}), dict)
            or any(not isinstance(record, dict) for record in data.get("measurements", {}).values())
        ):
            raise ValueError("Invalid run summary")
        return data
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        logger.warning("Cannot verify %s", path, exc_info=True)
        return {}


def _valid_event(row):
    return (
        isinstance(row, dict)
        and all(isinstance(row.get(key), str) for key in ("state", "time", "detail"))
        and (row.get("electrode") is None or type(row["electrode"]) is int)
    )


def read_events(folder):
    path = folder / "events.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(rows, list) and all(_valid_event(row) for row in rows):
            return rows
        raise ValueError("Invalid event list")
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        logger.warning("Using incremental journal for %s", folder, exc_info=True)
    rows = []
    try:
        with (folder / "events.jsonl").open("rb") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                    if not _valid_event(row):
                        raise ValueError("Invalid event")
                except ValueError:
                    logger.warning("Journal interrupted at event %s in %s", len(rows) + 1, folder)
                    break
                rows.append(row)
    except FileNotFoundError:
        pass
    return rows
