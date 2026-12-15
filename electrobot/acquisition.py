"""One synchronous measurement, with a separate callback lifetime for each trace."""

import csv
import math
from threading import Lock

from .quality import check_ocp


def acquire(folder, method, slot, number, pot, control, point, measurements, emit, *, sequence):
    control.check()
    technique = method.technique
    synthetic = method.mode == "simulation"
    emit("measure", f"{number} · {technique} · {method.mode}")
    stem = f"electrode-{slot:03d}"
    if sequence:
        stem += f"-{number:02d}-{technique}"
    source = (
        "protocol"
        if synthetic
        else ("sdk" if technique in ("CA", "OCP") else f"nominal_{technique.lower()}_step")
    )
    potentials = []
    lock = Lock()
    active = True
    with (folder / (stem + ".csv")).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ["time_s", "potential_V", "current_uA", "synthetic", "time_source", "technique"]
        )
        record = measurements[stem] = dict(points=0, completed=False, slot=slot, method=technique)

        def sample(t, e, i):
            with lock:
                if not active:
                    raise RuntimeError(f"Late measurement callback for {stem}")
                values = (t, e) if technique == "OCP" else (t, e, i)
                if not all(math.isfinite(v) for v in values):
                    raise ValueError("Potentiostat returned non-finite data")
                if technique == "OCP":
                    potentials.append(e)
                writer.writerow([t, e, i, synthetic, source, technique])
                stream.flush()
                record["points"] += 1
                x = e if technique in ("CV", "LSV") else t
                point(slot, t, x, e if technique == "OCP" else i)

        try:
            raw = None if synthetic else folder / (stem + "-sdk.jsonl")
            pot.measure(method, slot, control, sample, stream=raw)
        finally:
            with lock:
                active = False
        if not record["points"]:
            raise RuntimeError("Empty measurement")
    record["completed"] = True
    pot.cell_off()
    if technique == "OCP" and method.ocp_check:
        tail = potentials[-max(3, len(potentials) // 3) :]
        limits = dict(low_V=min(tail), high_V=max(tail), span_V=max(tail) - min(tail))
        detail = f"OCP {min(tail):.5g} to {max(tail):.5g} V · span {limits['span_V']:.5g} V"
        try:
            check_ocp(potentials, method)
        except RuntimeError:
            emit("qc", detail + " · failed", **limits)
            raise
        emit("qc", detail + " · within limits", **limits)
