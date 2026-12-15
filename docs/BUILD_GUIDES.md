# Rebuilding the illustrated guides

Use a fresh output directory outside the checkout. The builder runs the app offscreen with
temporary settings, simulated devices and example images. It does not replace published files.

With the app environment active, install the optional documentation dependencies and run the builder.

```sh
python -m pip install -r scripts/guides/requirements.txt
python scripts/build_guides.py ../electrobot-guides
```

For separate environments, install the PDF dependencies in the second environment and pass
`--pdf-python PATH_TO_PYTHON` to the builder. The app environment still runs the captures.
The reference build uses macOS with Arial and Arial Bold in the system Supplemental fonts folder.
Elsewhere set `ELECTROBOT_FONTS` to a directory containing `Arial.ttf` and `Arial Bold.ttf`.
Qt font metrics, dates and run identifiers can change between builds.

1. Edit the walkthrough in `scripts/guides/first.py`, `racks.py` or `manual.py`.
   Each script generates both Markdown and PDF. The corresponding `capture_*.py` controls
   example state and cropping. The shared Qt setup lives in `session.py`.
2. Run the command above. Check the original frames and crops under `build/` in the output.
   The manual reuses some startup and rack captures. Check all three guides together.
3. Review the rendered pages in the new `docs/` folder for missing labels, clipped controls,
   line overflow and correct page references. Compare the Markdown to the published files.
   Relative profile links refer to the repository's `profiles/` directory.
4. Copy only the affected Markdown, PDF and image files back into this repository's `docs/`.
   Keep the example inputs in `docs/manual/targets/`. Exclude temporary build folders,
   private profiles, local logs and actual research data.

For routine interface review, `python scripts/check_project.py --screenshots ../ui-review`
saves full-window captures separately from the guides.
