"""Reproduce the tutorial files in a fresh directory, without modifying the checkout."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / "scripts" / "guides"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output", type=Path, help="New folder for the rendered guides and build intermediates"
    )
    parser.add_argument(
        "--pdf-python",
        default=sys.executable,
        help="Optional separate interpreter for PDF packages",
    )
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONUTF8="1", PYTHONPATH=str(ROOT))
    env.pop("PYTHONOPTIMIZE", None)
    for name in ("first", "racks", "manual"):
        folder = output / "build" / name
        for part in ("details", "review", "images", "profiles", "results"):
            (folder / part).mkdir(parents=True)
        if name == "manual":
            for png in (ROOT / "docs/manual/targets").glob("*.png"):
                shutil.copyfile(png, folder / png.name)
        subprocess.run(
            [sys.executable, GUIDES / f"capture_{name}.py", folder], check=True, cwd=ROOT, env=env
        )

    docs = output / "docs"
    docs.mkdir()
    shutil.copyfile(
        output / "build/manual/details/plate.png", output / "build/racks/details/plate.png"
    )
    shutil.copyfile(
        output / "build/first/details/measurement.png",
        output / "build/manual/details/measurement.png",
    )
    shutil.copytree(ROOT / "docs/manual/targets", docs / "manual/targets")
    for name, slug in (("first", "first-run"), ("racks", "rack-setup"), ("manual", "manual")):
        folder = output / "build" / name
        subprocess.run(
            [args.pdf_python, GUIDES / f"{name}.py", folder], check=True, cwd=ROOT, env=env
        )
        (docs / slug).mkdir(exist_ok=True)
        for tag in (folder / "files").read_text().split():
            shutil.copyfile(folder / "details" / f"{tag}.png", docs / slug / f"{tag}.png")
        for path in (
            folder / f"Electrobot-{slug}.pdf",
            folder / (slug.upper().replace("-", "_") + ".md"),
        ):
            shutil.copyfile(path, docs / path.name)
    print("Review generated guides and captures in", docs)


if __name__ == "__main__":
    main()
