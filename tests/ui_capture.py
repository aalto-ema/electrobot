"""Isolated screenshot output for offscreen smoke tests."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

_session = TemporaryDirectory(prefix="electrobot-ui-")
_output = Path(os.environ.get("ELECTROBOT_UI_OUTPUT", _session.name))


def capture(widget, name):
    _output.mkdir(parents=True, exist_ok=True)
    path = _output / name
    if not widget.grab().save(str(path)):
        raise OSError(f"Could not save screenshot {path}")
