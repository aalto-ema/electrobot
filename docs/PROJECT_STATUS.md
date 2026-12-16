# Electrobot status · 2026-12-16

The current goal is a repeatable, low-cost working-electrode screen with a Dobot Magician Lite,
MagicBox, three-finger gripper and PalmSens EmStat4S LR. Start in Simulation with the
[first-run guide](FIRST_RUN.md). See the [commissioning log](commissioning/README.md) for
dated trials, superseded designs, publication plans and unresolved observations.

| Capability | Software available | Physical evidence |
| --- | --- | --- |
| Modular platform | One to six rectangular eight-seat modules. Default example uses four, with aligned rack seats, cell seat and rinse rim. A1/A4 alignment, independent station teaching, rack export and placement PDF. | 32-seat geometry is provisional. Measure fixture heights, exits, fingertip clearance and the homing sweep before use. |
| Robot | Manual control, explicit home, pump-off release, robot-only rehearsal with automatic one-time reuse of a matching stationary check (mock-tested), optional Cartesian bounds, controller sampling and queued transfers. | USB connection and short transfers observed with the 5.13.0 service on macOS. [App Store 5.5.13 encountered error 122](commissioning/README.md#2026-12-16-macos-connection-error-122). A slot 16 test took 12.32 s individually and 7.20 s queued. Full route reliability remains open. |
| WE holder | [Dry contact trial](../cad/simple-holder/README.md) with a fixed contact at the cell. The robot releases before acquisition. | User reports a 6 mm body and 2 mm top pin. Printed fit, retention, contact resistance and immersion repeatability need bench tests. |
| Acquisition | CV, LSV, CA, OCP, sample-specific protocols and optional OCP screening. Hardware CV/LSV time is nominal. | Synthetic and mock traces tested. Validate Windows SDK acquisition, units and cell-off behavior with a dummy cell. |
| Camera and recovery | Reference comparison, optional capture, recovery marker and manual preparation of a fresh batch. | Basic camera capture reported. Image scores and commanded grip state cannot confirm successful pickup. No automatic recovery movement. |
| Records and review | Atomic JSON snapshots, per-trace acquisition, event journal fallback, rotating local diagnostics, stage timing, review and comparison. | Simulated interruptions and write failures tested. No physical power-loss trial. |

## Open decisions

1. **Alarm 100 remains unresolved.** It recurred while the arm was stationary during preflight. A November trial passed 1,493 queries at slower pacing. [December checks](commissioning/README.md#2026-12-16-stationary-route-checks) reproduced the alarm at both standard and slower pacing. Confirm repeatability and firmware interpretation before changing default pacing or speed controls. Controller queries do not establish collision clearance.
2. **Mechanical and electrical commissioning.** Verify the printed rack, holder and cell together with the actual rod length. Test release, contact after release, dry retrieval and rinse clearance before attempting a wet batch. Keep older socket, cap and radial designs available for existing files.
3. **Measurement evidence.** Verify CV time sources, compare against manual controls, quantify carryover and decide acceptance limits for contact, reference stability and images. A failed check still stops the batch.
4. **Future work.** Decide whether to support other electrode formats, new techniques or operator-directed continuation after a failure. Validate handling and partial data semantics before adding retries.

Keep run folders, calibration, logs and identifiable lab details local. Record new commissioning evidence in the [log](commissioning/README.md) and update the table when conclusions change.
