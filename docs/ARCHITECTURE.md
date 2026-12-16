# Architecture and change map

This document maps implementation responsibilities. The [operator manual](MANUAL.md) covers controls and worked examples. The [README](../README.md) covers installation and development. [Project status](PROJECT_STATUS.md) tracks physical assumptions.

## Screening contracts

- Library files use the versioned electrobot-part-v1 format. `library.GROUPS` partitions persistent station, protocol and batch fields. Mode, readiness flags and simulation speed stay local to the session. A station load clears both verification flags. Settings snapshots remain the complete run record.
- `sample_data.py` validates physical slot IDs and metadata, including positive area in cm² and mass in mg. `samples.py` edits the map, table and CSV. `Settings.slots()` returns the explicit unique order or falls back to first slot and count. `protocols.plan` resolves physical, relative and group selectors through the acquisition rules. The same assignments feed the preview and plan.json.
- `commission.py` guides teaching and samples the model from Home for the selected queue or all installed seats. The overlay and rough radius and azimuth warnings never replace controller preflight. The summary records the starting pose and a station hash. Readiness compares the latest same-mode rehearsal with current settings and pose without restoring verification.
- `vision_ui.py` compares a normalized XYWH rectangle, defaulting to the centre third. The worker saves enabled handling PNGs. Only pickup and retrieval are compared. `timing.py` uses monotonic seconds by handling stage and slot, including waits. These elapsed times are separate from trace time.
- `run_review.py` reads events and summaries without device commands. Remaining samples lack a done event at the rack. Rebuilding an interrupted queue freezes matching selectors onto their original slots, preserves the current station and starts no motion.
- `analysis.py` and `analysis_ui.py` compare trace records with matching point counts. Curves can be averaged only for matching group, step, method parameters and sampling grid. Charge uses contiguous in-window pairs. Onset and exploratory Tafel regression use a single monotonic leg. CSV contains individual and group metrics. SVG and PDF contain the displayed figure.


- `protocol_ui.py` edits ordered `Settings.sequence` rows. `protocols.methods` resolves each slot into method settings. The engine validates all selected methods before motion and switches the cell off between steps. Rehearsal bypasses acquisition. An empty schedule preserves legacy filenames.
- `drivers.py` maps CV, LSV, CA and OCP to the pinned SDK. Sweep times are nominal. Time series use SDK time in seconds. OCP has no current channel. CameraWorker writes a locked frame copy to `quality.FrameBuffer`. The device worker waits for a new frame and runs optional checks without Qt widget access.
- `runs/recovery.json` records unresolved hardware handling across restarts. A completed return removes the marker. Manual acknowledgement requires operator confirmation. Events append to `events.jsonl`, with final JSON and per-trace counts in the summary. `environment.json` records runtime versions.
- `research.py` indexes run directories into a rebuildable SQLite database on a reader thread. CSV is authoritative. Metrics use every stored point. Charge integrates signed µA over stored seconds by trapezoids. The plot separately preserves extrema when reducing points. Old runs without matching point counts are unverified.
- Alarm-monitor loss aborts automated handling when polled. Idle pose failures invalidate homing. Stop, release, disconnect, pose read and explicit alarm clearing bypass unrelated parameter validation. Hardware checks support optional conservative pacing. A successful stationary route check can supply the next matching rehearsal once. See the controller checks below.

## Runtime

`run_app.py` selects the project virtual environment when present, changes to the repository root and starts the native Qt application. The Windows/macOS launchers call it. `electrobot/__main__.py` is an alternative entry point.

| Module | Responsibility |
| --- | --- |
| `settings_layout.py` | Settings-only styles, paired forms, coordinate matrices and independently scrolling sections below resizable diagrams |
| `app.py` | Window state, settings binding, command submission, feedback and exports |
| `experiment_page.py`, `manual_page.py`, `settings_page.py` | Build and wire the corresponding Qt page on the window. Device commands stay in the worker. |
| `platform_geometry.py`, `platform_ui.py`, `commission.py` | Platform arrangement, pose alignment, fixture editor, teaching checklist and nominal reach review |
| `sample_data.py`, `samples.py`, `library.py` | Sample metadata, queue editing and station, batch and protocol files |
| `protocols.py`, `protocol_ui.py` | Method selection, planning and sequence editor |
| `acquisition.py`, `quality.py`, `vision_ui.py` | Per-trace CSV acquisition, OCP and image checks, camera calibration |
| `records.py`, `diagnostics.py`, `timing.py` | Snapshot publication and journal reading, rotating logs, host stage durations |
| `run_review.py`, `research.py` | Readiness evidence, interrupted-run review, fresh batch drafts, local index and trace reports |
| `analysis.py`, `analysis_ui.py` | Trace descriptors, normalized comparisons and export dialog |
| `placement_pdf.py`, `mesh_utils.py`, `cad.py`, `rack_cad.py`, `lattice_rack.py` | Placement guide, mesh utilities, legacy cap and rack exporters |
| `electrode_holder.py`, `fixed_contact_cad.py`, `robot_cell_cap.py`, `rectangular_rack.py` | Standalone holder, cell and rack prototypes |
| `config.py` | Settings defaults and validation, rectangular/radial slot coordinates, complete-row export extent, protocol points |
| `worker.py` | Serialized device owner, mode/connection state, idle pose polling, command execution and Qt signals |
| `engine.py` | Experiment/rehearsal sequencing, cancellable waits, simulation adapters and run output |
| `drivers.py` | Lazy Dobot/PalmSens adapters, queue/pose checks, SDK method mapping, units and cleanup |
| `workspace_map.py` / `workspace_explorer.py` | Bounded XYZ grid plans, saved-map validation and native read-only reach explorer |
| `layout_planner.py` / `layout_wizard.py` | Bounded controller-only rack fitting, transfer graph, guided teaching and preview/apply |
| `robot_checks.py` | Sampled non-moving route checks and DobotLink alarm-byte decoding |
| `camera.py` | Independent OpenCV capture worker and camera discovery |
| `widgets.py` | Shared styling, controls, CV plot, camera preview and cap sketch |
| `calibration_widgets.py` | Coordinate diagrams and live XY/XZ robot trackers |
| `rack_widgets.py` | Holder-seat section and modular rack schematic |

GUI actions submit a settings snapshot and payload to `DeviceWorker`. Signals publish pose, device state, events, measurement points and completion to the GUI. Experiment and manual commands share the same queue; they cannot operate hardware concurrently. The camera is independent of Simulation/Hardware mode.

Normal experiments release the carrier in the cell before measurement, retrieve it afterward, dip it in rinse water, then return it to its original slot. Rehearsal follows the handling route and skips measurement. A future gripper-mounted electrical contact may require a different hold-during-measurement workflow; that workflow is not implemented.

### Current speed mapping

The hardware adapter calls `dobotkit 0.2.0`'s `set_speed(velocity, acceleration)`. Inspection of the installed SDK on 2026-10-14 showed it writes the same values to both `SetPTPCommonParams` (velocity/acceleration ratios) and `SetPTPCoordinateParams` (XYZ/R velocity and acceleration). The app's 0–100 settings are therefore not a pure percentage control or a calibrated mm/s interface; low values may compound across both parameter sets. Actual controller interpretation and achieved speeds have not been measured on the lab arm. The compact rehearsal preset sets both values to 10; edit Motion afterward when testing other settings. Simulation instead uses `simulation_speed`; changing hardware velocity does not accelerate simulated movement. Short hardware moves also incur command/feedback overhead and configured handling waits. Separating ratio and Cartesian limits is a possible future change, not current behavior.

## Modular platform and homing

A fresh Window uses `platform_geometry.preset`. Missing or empty `Settings.platform` keeps the legacy grid/arc contract below. The plate origin is a fixture datum. Translate by the negative base centre, then rotate by the plate angle to obtain robot XY. A1/A4 teaching fits a rigid transform with no rescaling. Cell and rinse XY persist in robot coordinates and move with the plate on realignment. Tool Z values remain separate from bench heights.

`platform_ui.py` edits the plate and shows installed modules independently of batch size. `Settings.rack_pose` delegates to `platform_geometry.slot` with the printed module's seat coordinates. `rack_export_positions` includes all installed positions. `placement_pdf` draws module and base footprints. `rack_cad.export_platform` reuses checked plates and writes assembly origins, angles, print counts and spacers.

`Settings.visits` builds approach and departure steps split by handling barriers. Platform runs compile the selected itinerary before handling. `travel_steps` uses a planar visibility graph around expanded fixture outlines at Travel Z, excluding the origin and destination fixtures. The base remains excluded from travel. The unseat, slot slide and reverse insertion steps are individual completed moves outside queued transfer sections. Legacy transfer graphs cannot substitute for these paths. Nominal 2D clearance does not model the arm, cables or fingers. Controller sampling remains independent.

`DeviceWorker` owns homing. `DobotRobot.home` checks a custom endpoint with CheckPoseLimit before sending DobotKit home parameters, then verifies queue completion and pose. Only a typed `TargetRejected` before handling can preserve an existing reference on a confirmed alarm-free empty arm. A stopped queue after a physical fault still requires homing.

## Persistence and diagnostics

Full settings use `schema_version` 1. Files without the field inherit version 1. Reject unknown versions during validation. Keep the version outside the station hash and portable part groups. Settings save preserves a previously valid snapshot in a sibling `.bak` file.

`records.save_json` flushes and syncs a unique sibling file before replacing the destination. The engine appends incremental events to `events.jsonl`, then publishes each final snapshot independently. Journal failures interrupt handling. Final write failures mark the result failed and are recorded where storage remains available. A missing or unreadable summary means incomplete. Review can recover the intact journal prefix. CSV rows flush independently and each measurement owns its callback until the driver returns. Late callbacks fail before writing.

The application logs exceptions under `logs/electrobot.log` (2 MiB per file, three rotated backups). Logs can include paths, device information and tracebacks. Keep them private and redact excerpts before sharing.

## Settings and coordinate contract

`Settings` fields persist as JSON. New fields need defaults to load older profiles. The application reads/writes fields generically; construction and enum choices still need explicit UI widgets. Profiles preserve the selected session mode; a new session starts in Simulation.

`rack_pose(index)` maps a one-based slot to tool XYZ. Rectangular rows advance in +X, then +Y. Radial rows advance in angle, then radius; positive angles turn +X toward +Y. `rack_export_positions()` includes complete rows through the final selected slot, capped at 100. Batch motion uses selected slots; diagrams/CAD also show spare slots in the completed final row.

Station/transfer settings use reported tool Z. CAD uses physical bench height and print-local coordinates. A manifest records how print-local XY maps back to robot XY; modular tops additionally require rotation. Teaching actual tool Z remains a commissioning step.

Geometry changes clear relevant readiness flags. `calibration_issues()` feeds inline messages, field highlights and start eligibility. `validate()` checks broader parameter consistency, and `validate_batch()` adds hardware readiness/pose checks. Extending settings should keep these layers coherent.

Optional configured Cartesian/radial bounds use a fixed 0.0001 mm numerical allowance in pose and calibration validation, to accommodate controller floating-point feedback near a boundary. It is separate from motion-completion tolerance; poses are not rounded or clamped, and controller reachability queries still receive the original coordinates.

`workspace_enabled` defaults to false, including profiles missing the field. `validate_pose()`, workspace-specific `validate()` rules and `calibration_issues()` enforce numerical XYZ/radial bounds only when enabled. Finite inputs, tool rotation, geometry/readiness, runtime diagnostics and the independent `controller_preflight` remain unchanged. Turning enforcement on/off invalidates calibration; bounds remain stored. Calibration/workspace diagrams omit inactive boundaries and show the disabled status. Explorer CSV still reports membership in stored numerical bounds independently of enforcement, using an explicitly enabled copy for that diagnostic. Applying a saved map retains the current enforcement state.

`Settings.screening_preset()` defines the provisional 32-slot radial layout (2 × 16, radii 210/250 mm, −75° to +75°, 10° spacing), cell/rinse at (140, −70)/(140, 70), station Z 0 and Travel Z 40. The UI action preserves device/protocol/CAD fields, validates geometry before applying, disables application bounds and clears readiness without device commands. `profiles/screening-32-provisional.json` is the complete example generated from this method. It is opt-in and does not replace existing saved coordinates or the small startup layout.

### Controller reachability and motion diagnostics

`Settings.planned_route(initial)` enumerates selected rack/cell/rinse handling waypoints, including initial lift, all station Z values, Travel Z and rinse repetitions. Before hardware handling, the driver queries `Magician.CheckPoseLimit` without movement using Cartesian XYZ/R (`isJoint=False`). It checks route samples at configurable spacing (default 10 mm, with at most 5° between R samples), including the exact closest XY approach to the base for the configured inner radius. A per-command cache avoids repeating identical controller queries. Manual moves also check the current-to-target segment. This detects supported controller pose limits at samples, not obstacles, continuous-path clearance, all IK branches or firmware-independent kinematics. Home remains an explicit controller operation outside these straight-move checks.

The non-moving **Check planned route** command is available in Manual robot, Calibration → Readiness and Advanced → Workspace. Unsupported/malformed controller responses block enabled preflight; the user may explicitly disable it in Workspace, leaving optional configured bounds and runtime diagnostics. No automatic fallback or guessed reach envelope is used. Alarm checks bracket transfer preparation and follow each target during fresh sampling. Shortcut plans are assigned only after their post-query alarm check. Diagnostics include phase, last queried pose and motion-option states; these describe when an alarm was observed, not its cause. Individual/queued movement also checks alarms after segment validation and before uploading motion. Reachability queries pause the idle controller queue and read alarms after each query. The default minimum interval is 100 ms. Slow probing raises it to 500 ms and adds a two-second break after each group of 50. Neither mode guarantees an alarm-free session. Individual moves resume the queue after uploading a checked target. Queued transfers resume after their initial upload. This sequence passed an initial live validation, but alarm 100 subsequently recurred during stationary preflight; pacing is a mitigation under investigation, not a proven fix. The phase identifies the segment currently being sampled, and fault text includes the last queried pose separately from the requested waypoint. The check is not a replacement for physical calibration. It can take multiple RPCs and remains cancellable between calls.

Only a fresh **Check planned route** on a homed, unloaded driver can hand off samples. `CheckedRoute` lives on that connection and is consumed at the next preflight. Rehearsal uses it automatically without a time limit. A repeat check or measurement can use it only with the existing opt-in and within 120 seconds. The driver compares the exact reported XYZ/R, station snapshot and ordered, labelled waypoints. Readiness confirmations alone do not change this identity. Motion, gripper commands, homing, stop, faults, lost feedback or observed drift discard the result. A mismatch triggers fresh sampling. Reuse checks alarms at entry and exit, repeats local bounds and cancellation checks, and seeds only the current command’s sample set. Execution still validates each segment from live feedback and queries any new samples. Activity records reuse.

On macOS, local DobotLink auto discovery requires one available USB modem or USB serial callout port. Explicit port selections are passed to the SDK. Discovery lists candidate ports before the service opens the device. Error 122 at `Magician.ConnectDobot` can therefore occur even for a port reported as unconnected. Check for both competing serial clients and macOS sandbox denials against the running DobotLink service. See the [Mac build notes](commissioning/README.md#2026-12-16-macos-connection-error-122).

The opt-in robot_direct_speed mode sets Cartesian velocity/acceleration from the UI and common ratios to 100%. Existing profiles retain SDK speed scaling by default. The driver applies speed settings once per connection and whenever either setting changes. An individual target matching the measured pose within 0.00001 mm/degrees on each axis finishes after the position and alarm checks. During motion, alarm reads accompany pose/queue polling. DobotLink's `state` array is decoded as alarm bitmask bytes, not a list of alarm IDs. The driver retains raw feedback, numeric IDs, descriptive labels, requested target, reported XYZ/R/joint data when supplied, rejected sample and the last fault. A default 5 s no-progress watchdog stops/clears the queue when an unfinished move reports no accumulated 0.2 mm/0.2° progress; it reports a possible limit/obstruction/controller issue rather than claiming the cause is known. A separate overall motion timeout remains. Failed motion invalidates homing, and fault details persist until explicit recovery. A failed experiment now also produces a failed worker completion for visible UI feedback.

`DeviceWorker.diagnostic` publishes reports to persistent Experiment/Manual labels, pinned calibration feedback, Activity and a copyable details dialog. Idle polling also reads alarms. Missing alarm feedback is shown as unavailable; it is not interpreted as all-clear. **Clear controller alarms** stops/clears the queue and explicitly clears controller flags without moving or releasing the gripper; it does not rehome, resume or reverify the route. A successful home clears the latched fault and invalidates prior preflight status.

Hardware run folders include `robot-diagnostics.json` with the retained diagnostic state, including faults from preflight before handling. Manual-only failures remain in Activity and the copyable dialog.

Protocol basis, inspected 2026-10-14: [DobotLink pose/alarm encoders and decoders](https://github.com/Dobot-Arm/DobotLink/blob/main/Plugins/MagicDevicePlugin/Protocol2/DMagicianProtocol.cpp), [Magician Lite virtual-controller alarm definitions](https://github.com/Dobot-Arm/DobotLink/blob/main/Plugins/MagicDevicePlugin/magicianlite_virtual/src/algorithm/alarms.h). Actual lab firmware support/response behavior remains to be commissioned. Generic numeric IDs and raw responses remain available even when labels are incomplete.

## Controller-guided layout and transfer planning

`LayoutPlanner` accepts a settings snapshot, `controller_limited` callback, cancellation callback and progress callback. `DeviceWorker` owns `plan_layout` and `layout_pose`; only the worker reads/query devices. These commands send no movement/gripper commands. Cancellation is handled like workspace scanning: the idle queue remains paused and homing is retained when cancelling the search. Unsupported/malformed queries abort without publishing a proposal. Live alarms still prevent planning.

The planner first checks cell/rinse vertical strokes and the current-pose lift. It builds a polar graph at the fixed Travel Z / tool R, checking every neighbour segment with `segment_samples`. Stations connect through checked segments; disconnected components are rejected. Rack candidates must have accepted pickup-to-travel strokes, lie in the connected component, respect selected carrier spacing and avoid approximate beaker footprints. It searches regular radial layouts (120–340 mm / 20 mm, −90…90° / 5°, up to four rows), then validates exact `rack_pose()` coordinates and the final complete handling route. Results include requested count, best sampled regular-rack capacity, query count, source and timestamp. The 16,000-query bound is a resource limit, not a reach limit. A smaller proposal requires explicit review/apply; no settings are changed by a failed/cancelled search.

`Settings.transfer_plan` defaults to an empty dictionary. Its versioned JSON stores finite fixed-Z/R graph nodes, validated index edges and a signature of geometry/route fields and the number of planned rack slots. `validate_plan()` bounds the loaded structure; it does not authenticate historical controller evidence. `signature()` excludes acquisition/device parameters but covers slot geometry, station heights/positions, bounds, sample spacing and rotation. `calibration_issues()` marks stale plans; route resolution rejects them rather than falling back. Subsets of the planned rack and protocol/rinse timing changes can reuse a plan; slot ranges beyond its stored capacity cannot. Preset actions clear old plans explicitly. Applying or removing a plan clears readiness.

`Settings.travel_steps()` is the shared route contract: lift at the current XY, follow shortest paths in the saved checked graph, then lower at the target. `planned_route()` and `Experiment.travel()` both consume it, so route preflight and execution cannot diverge into straight chords. Without a plan they preserve the previous straight transfer behavior. A current XY must match a graph node within the configured position tolerance; small feedback offsets are included in live preflight. A new initial pose outside the graph requires replanning. Hardware still performs whole-sequence preflight before gripping and per-move checks; no automatic error-recovery movement was added.

The native wizard keeps teaching edits while hidden for manual jogging, captures fresh poses via the worker, shows progress and a network/route preview, and applies only after review. A main-settings signature prevents applying a result to changed geometry; unrelated acquisition/device choices are preserved. Manual moves do not use the saved experiment route. Simulation may replay saved routes but cannot manufacture a controller-approved search result.

### Simplified and queued transfers

`route_simplification` and `continuous_motion` are independent persisted booleans defaulting to false. They are excluded from the base geometry signature, so existing plans remain usable; toggling either invalidates calibration readiness in the UI. Simplification requires controller preflight enabled. `simplify_transfers()` deep-copies the base plan, evaluates greedy farthest-endpoint shortcuts along the actual batch transfer groups, and stores accepted index pairs in optional `shortcut_edges`. The original edges are retained. On any saved graph route, forward collinear XY segments at constant Z/R are emitted as one MOVL leg. Bends and reversals retain their waypoints, and the merged leg goes through the normal sampled preflight. `transfer_waypoints()` includes shortcuts only with the checkbox enabled; the same resolved paths feed preview, preflight and execution. Shortcut candidates use the existing controller sampler/budget and unsupported queries fail explicitly. A new wizard plan compiles them when requested. `DobotRobot.prepare_transfers()` reuses saved shortcuts with matching geometry, compiling them only when absent; Check planned route also publishes a prepared plan back to Settings without invalidating the successful diagnostic. Run configuration snapshots include compiled shortcuts. Simulation only replays saved evidence.

`Experiment.travel()` preserves synchronous lift and lower barriers, and passes only the horizontal portion to `robot.transfer()` when continuous mode is selected. The Dobot adapter checks the entire block before queueing, confirms fixed Travel Z/R, pauses/clears the idle queue, preloads a bounded window and restarts it once. It then replenishes the running queue using `GetQueuedCmdLeftSpace`, maintaining no more than 16 outstanding indexed MOVL commands. The existing pose/alarm/stall waiter accepts a final-index supplier and feed callback, so it waits for the actual final index and verifies final XYZ/R twice, without per-waypoint waits. The overall block deadline is the configured per-move timeout times the number of nonduplicate segments; the no-progress watchdog is unchanged. Upload/cancellation/execution failures stop/clear queued remainder and invalidate homing; there is no retry or fallback movement. Queue support is probed before batch handling.

Implementation evidence reviewed 2026-11-26: `dobotkit 0.2.0` queues `move_to(..., MOVL_XYZ, wait=False)` using `SetPTPCmd(isQueued=True,isWaitForFinish=False)`. Official DobotLink revision `80c6ad78010721648ad671cc47320604d303f1d9` implements [queue-space feedback](https://github.com/Dobot-Arm/DobotLink/blob/80c6ad78010721648ad671cc47320604d303f1d9/Plugins/MagicDevicePlugin/Protocol2/DMagicianProtocol.cpp), but its [Lite virtual CP command handler](https://github.com/Dobot-Arm/DobotLink/blob/80c6ad78010721648ad671cc47320604d303f1d9/Plugins/MagicDevicePlugin/magicianlite_virtual/src/runtime/dcps/cmd.cpp) is unimplemented. Therefore the UI explicitly calls the feature queued transfers; it does not assert native CP blending or constant junction velocity. Hardware smoothness and queue behavior still need commissioning.

## CAD and exports

| Module/source | Output |
| --- | --- |
| `cad.py` | Parametric cell-cap STL and OpenSCAD |
| `rack_cad.py` | Rack export dispatcher, legacy socket rack and shared footprint |
| `lattice_rack.py` | Modular top supports, identical fork feet, pickup holder, fit coupon, quantities and assembly manifest |
| `rectangular_rack.py` + `cad/rectangular-rack/` | Standalone four-by-two rack for the fixed-contact carrier, interchangeable end frames, joint and seat samples, combined print plates |
| `mesh_utils.py` | Connected-solid check without introducing SciPy |
| `placement_pdf.py` | Qt PDF overview, coordinate checklist and actual-size placement tiles |
| `electrode_holder.py` + `cad/electrode-holder/` | Separate split carrier prototype, locating pilot, recessed dry band/wire channel, two STL halves/plate/coupon, manifest and reproducible mesh/electrical previews |
| `fixed_contact_cad.py` + `cad/fixed-contact-prototype/` | Standalone fixed-bottom-contact holder, two-bar insert, cover, bench stand, coupons, assembly/print transforms and exact mesh previews |
| `robot_cell_cap.py` + `cad/robot-cell-cap/` | Photo-informed modular glass-cell cap, actual helical trial threads, RE/CE and gas ports, compact insert, fit gauges, print plates and assembly/layout previews |
| `cad/gripper/generate.py` + `dimensions.json` | Provisional collar and separate electrical-probe bracket parts |
| `cad/modular-example/generate.py` + `example-config.json` | Reproducible modular rack files and mesh-based assembly preview |
| `cad/three-electrode-print/generate.py` | Single-STL compact three-seat kit using production CAD, clustered feet, two fit coupons and plate manifest/preview |

CAD uses Shapely outlines, trimesh extrusion/meshes and Manifold booleans. Each exported part is checked for closed volume and one connected solid. Top modules are grouped per rack row and limited by slots/module. Geometry is normalized to local coordinates so identical rotated shapes share an STL and quantity. Each module records its world origin, rotation, slot coordinates and foot centres.

Fork feet have two columns, insertion pegs and a bench-fixing tab. Their local axis/position must be transformed using the module rotation. Tops are independent; there are no inter-module joining clips. Compatibility depends on interface dimensions and, for feet, height. Do not identify reusable parts only by filename; consult geometry IDs.

The rectangular rack generator takes fixture dimensions and the fixed-contact holder configuration. It uses a temporary rectangular `Settings` instance and `rack_export_positions()` for local XY, discarding tool Z. The manifest maps individual print coordinates to each assembly with rigid transforms, and separately lists plate translations and geometry IDs. Drop is the overall length plus any extra projection minus exposed terminal and holder height above the flange. The side openings have no associated robot path. The app's rack exporters and travel commands are unchanged.

## Verification and useful changes

Run `python scripts/check_project.py`; see its `--help` for the short unit-only option. This runs the existing test commands, does not install dependencies, and never connects physical devices. UI checks isolate settings, run output and screenshots. Use `--screenshots DIR` to keep captures and `--update-screenshots` to update the tracked examples. GitHub Actions runs Ruff and the unit suite on Ubuntu and Windows.

| Change | Usually inspect/update |
| --- | --- |
| Settings field | `config.py`, UI field/readiness wiring, persistence checks, diagrams/export consumers |
| Robot/gripper behavior | Simulation and hardware adapters, worker command/state, engine sequence, driver tests, UI checks |
| Measurement protocol/data | Settings points, PalmSens mapping, simulation, streaming/export tests, documented units/time source |
| Rack mapping/layout | Shared Settings mapping, calibration checks, diagrams, CAD/PDF and mapping tests |
| Manufacturing geometry | Generator, dimensional/interface tests, example config/manifests/STLs and preview/assembly notes |
| UI layout | Page builders, `app.py`, widgets, normal and compact screenshots, offscreen UI checks and [guide sources](BUILD_GUIDES.md) |

Keep production hardware dependencies optional. `requirements.txt` supplies simulation/UI/CAD; `requirements-hardware.txt` adds pinned adapters. `requirements-lock.txt` is a recorded environment snapshot, not a substitute for maintaining the cross-platform runtime requirements.

## Repository workflow

The primary repository is public [aalto-ema/electrobot](https://github.com/aalto-ema/electrobot), migrated from Aalto GitLab on 2026-10-12 with Git history preserved. `origin` points to GitHub; the migration checkout retains the former remote as `gitlab`. New GitHub clones normally have only `origin`. Checked changes are committed and pushed directly to `main`, as the user confirmed. See the README for cloning and [engineering notes](ENGINEERING_NOTES.md) for existing GitLab clones. Local calibration, run data and untracked files are not part of the Git-history migration.

## Workspace explorer

The explorer submits `workspace_scan` with an ephemeral XYZ grid and fixed R to DeviceWorker. The worker calls `DobotRobot.controller_limited()` directly, independently of configured workspace bounds; the same primitive serves route preflight. Results distinguish controller acceptance, configured bounds at scan time, and unqueried samples. Expected limit rejections are map data rather than motion faults. Unsupported/malformed responses abort with unknown samples retained.

`workspace_sample` emits start metadata (settings snapshot, UTC time, query spec), individual XYZ/R/accepted/inside-bounds points and completion. Scans require connected, homed Hardware, serialize with all other device commands and cancel between RPCs; cancelling a scan leaves the idle queue paused and retains homing. No simulation reach is fabricated. JSON maps retain provenance and partial completion, CSV exports individual results. Loading maps changes no settings or device state; copying an accepted sample only fills manual target fields. The plot shows exact samples and shades cells by their supporting corner samples, optionally intersecting all sampled Z heights at each XY. Current station overlays are XY projections, not validated station heights. Neither samples nor their intersection certify a continuous path or collision clearance.

### Applied workspace planning

`Settings.workspace_map` defaults to an empty dict for older profiles and stores the validated full scan/provenance when explicitly applied. Importing a profile or offline map never connects or moves hardware. `Envelope` groups surrounding XY grid corners and bracketing Z samples; missing coverage or R mismatch is unknown, a rejected supporting sample is red, and all accepted supports are green. This is a planning inference, not a continuous reach claim. Map feedback remains advisory and does not replace configured bounds or live preflight.

Applying a map previews a largest-area grid-cell rectangle with accepted corner columns across the current minimum station Z to Travel Z; no combination of independent coordinate maxima is used. The full shape remains in the map; Cartesian bounds become that rectangle/required Z span, radial bounds remain unchanged, and calibration/fixture flags clear. Both calibration diagrams reuse Envelope for shaded support and station colours. Workspace feedback lists supported/rejected/unknown stations at the common required stroke. Changing geometry refreshes that feedback rather than silently deleting historical evidence.

`fit_rack()` searches sampled anchors for a nearby placement covering every `rack_export_positions()` slot under map support and numerical bounds. It preserves layout/spacing and changes only rectangular X/Y or radial radius/start angle; UI previews before applying. It does not optimise physical obstacle or fixture footprints, transfer paths, or controller IK. All these actions only change profile values. The existing live route checks remain necessary.

### Initial-electrode split carrier CAD

The standalone experimental holder uses dimensions.json, not a loaded lab profile. It separates main body diameter (22 mm), pilot (18 mm × 1.5 mm) and flange (26 mm), so the app's legacy single-diameter holder parameters cannot represent it directly. Existing rack/holder exports and taught coordinates remain unchanged. Assembly Z=0 is pilot bottom, +Z toward terminal; a nominal 60 mm electrode body sits flush with the 20 mm carrier top, giving 41.5 mm below the deck. The manifest records invertible print transforms, geometry ID and nominal interface checks.

The dry metal band, conductor, terminal socket, clamp hardware and stationary compliant cell contact are purchased/assembled parts. A sloped flange allows a suitably retracting contact to pass during vertical insertion; geometry alone does not establish spring force, no-snag behaviour or electrical continuity. Mesh tests check closed connected halves, rod/bolt/nut/washer clearance, nominal rack seat interface and print-plate bounds. Schematic wiring and fixture mounting are explanatory; no instrument pinout or fitted spring bracket is generated.

### Fixed-contact dry bench prototype

`fixed_contact_cad.py` uses the separate `cad/fixed-contact-prototype/dimensions.json`, without lab Settings or station mapping. It exports nine closed connected solids: two clamp halves, insert, wire cover, stand, two bore halves, socket coupon and bar/wire coupon. The holder's local Z=0 is its plastic bottom; insert Z=0 is its underside; stand Z=0 is its feet. `interface()` derives the bar contact plane, holder/insert translations, flange clearance and estimated bench tip clearance. The manifest records invertible print transforms, quantities, plate translations and a source/configuration geometry ID.

The annular copper washer and two flat fixed bars are modelled for interface checks and preview overlays but are not printed. The holder includes a wire passage/joint recess; symmetric underside insert grooves and tail vias meet at a common WE junction. A separate taped cover is not a liquid seal. The stand provides an independent test socket; no existing cell cap, rack interface or taught Z is changed. Validation covers mesh connectivity, rod/wire/M3 clearance, actual washer/bar contact area, sampled straight insertion, stand/cover interfaces, print orientation and XY/Z bed fit. Previews use orthographic depth-buffer rendering of the generated meshes. Tests do not establish printed fit, clamp retention, continuity or chemical compatibility.

### Single-wire alternative

`cad/simple-holder/generate.py` combines trial dimensions with the existing fixed-contact, rectangular rack and compact cap configurations. It reuses the rack and cap interface calculations and checks the sleeve against both insert styles. One continuous conductor has two supported tracks in the cup and one tail aligned to the cap slot. The sleeve prints grip down. Its manifest records the X half-turn before translation, the cap coordinate frame, plate offsets and dry assumptions. This standalone trial leaves the application and existing exports unchanged.

### Photo-informed robotic glass-cell cap

`robot_cell_cap.py` consumes standalone cap dimensions plus the existing fixed-contact configuration, overriding only the contact insert flange to 36 mm. The holder and wire cover are reused geometrically; the original 38 mm flange slightly interferes with a fixed-electrode path in this compact layout. The upper deck and lower threaded base share Z=0 at their mating faces; base gasket land is at Z=-5 mm. `stack_interfaces()` derives the cartridge/cover/holder origins and nominal electrode tip, without altering lab Settings or taught poses.

The base uses genuine right-hand helical truncated trial threads, not stacked rings or asserted OEM/ISO profiles. It carries the glass thread, provisional black-fitting threads and blind M3 nut pockets. The upper deck recesses the black fitting heads and elevates the cartridge wiring above a solid floor with an electrode clearance hole; an open side slot routes the WE cable. Three M3 bolts join the printed parts without penetrating the gasket land. Gasket compression and black-fitting internals are not inferred from photographs.

Exports include six assembly solids, three large-thread and three small-fitting gauges, separate assembly/gauge/complete plates, source/dependency/configuration IDs, invertible print transforms, local assembly translations, exact mesh previews and a dimension-linked port diagram. `photo-estimates.json` preserves ruler landmarks and marks the user's later 55 mm estimate as overriding the apparent 61–64 mm image scale. Validation covers thread helicity, connected solids, fixed electrode/gas/WE paths, straight holder insertion samples, cable routing, nuts/bolts, cover spacing and print-bed fit. These establish nominal geometry only.
