# Electrobot • One-piece sleeve and fixed-wire cup

**Print one pair and test it dry.** The contact system has one printed sleeve per working electrode (WE) and one removable printed cup per cell. For eight electrodes and one cell this takes 9 printed parts instead of 18. Both counts exclude the existing [cap deck and threaded base](../robot-cell-cap/README.md), metal parts and test fixtures. The original [two-bar design](../fixed-contact-prototype/README.md) remains available.

![Section and plan of the proposed seated contact](holder-contact.png)

The socket on the top pin feeds a circular washer. The dashed circles show its footprint over the two straight runs of one continuous conductor. The ring can meet both runs at any holder rotation. The short end terminates in the cup, and the long end exits to the WE lead. In section the holder has been turned to show the screw and internal lead. The terminal and rod lengths are illustrative. [Vector drawing](holder-contact.svg) • [PDF](holder-contact.pdf)

## Why try this version?

| Option | Assembly | Trade-off |
| --- | --- | --- |
| New sleeve with existing two-bar insert | One sleeve, old insert and cover | Keeps two separately testable paths to the junction. Reuse an existing insert to test the sleeve first. |
| **New sleeve with fixed U-wire** | **One sleeve, one cup, one external connection** | Eliminates the split, nuts, cover, two bar joints and internal splice. Two landing zones share the same conductor. A break in its tail disables both. |
| Two flat washers facing each other | One sleeve and a modified cup with a recessed rear joint | Less wire forming, but two flat faces can rest on a single high spot. The lower ring needs a hidden termination. Do not stack a washer in this cup. |
| Direct contact with the bare top pin | Eliminates the holder wiring | A fixed overhead socket blocks straight pickup. A gripper contact needs a moving cable and continued grip during measurement. |

The supported round wire concentrates the weight along narrow tracks without a spring pushing the holder back up. Contact still depends on surface films, flatness, clean dry surfaces and the weight left after release. A high side can unload the other. The available force is at most the released assembly's weight in air, reduced by buoyancy or binding. For example, 20 g would provide only 0.196 N in air or about 0.098 N per side if shared equally. The actual mass and contact resistance are unknown.

## Print and hardware

Print [pair.stl](pair.stl) once, or [sleeve.stl](sleeve.stl) per electrode and [cup.stl](cup.stl) per cell. Import in mm at 100%, keep the supplied orientation, print by layer. The sleeve prints grip end down, washer face up. The cup opens upward. Try 0.4 mm nozzle, 0.20 mm layers, five walls, five top and bottom layers, 35% gyroid, supports off. Inspect the pilot roof and 1 mm radial cup lip for sag. The simple bevel above the rack flange preserves a flat bearing face.

### Parts for one dry trial

The user reports a 2 mm terminal and an alligator clip on the WE lead. Start with one sleeve and one cup. These are candidate parts, with no lab qualification. [Reichelt ships to Finland](https://www.reichelt.com/de/en/shop/service/-12_27). Set the destination before checking prices and shipping.

| Part | Quantity and fit | Example to order |
| --- | --- | --- |
| Flat copper washer | One per sleeve, 8 mm ID × 14 mm OD × 1 mm. Check flatness and both faces. | [Tisan 00762, DIN 7603-A CU](https://tisan.fi/tuote-osasto/tiivisterenkaat/kuparitiiviste/sivu/2/). Check [small-order charges](https://tisan.fi/maksu_ja_toimitusehdot/). |
| Flexible jumper | Start with 80 mm per sleeve and trim after routing. The 1.1 mm jacket fits the 1.8 mm passage on paper. Keep substitutes at or below 1.4 mm OD. | [Reichelt LITZE RT, 0.14 mm² stranded, 10 m](https://www.reichelt.com/de/en/shop/product/insulated_braided_copper_wire_10_m_1_x_0_14_mm_red-10297) |
| Terminal socket | One per sleeve. First try the loose socket on the pin. Verify insertion depth, light retention and gripper clearance. | [Hirschmann MPB 1 SW, 930224100](https://www.reichelt.com/de/en/shop/product/miniature_test_socket_2_mm_black_pcb_mounting-12711). The [2 mm spring socket](https://media.distrelec.com/Web/Downloads/ta/_e/rxMPB1_Data_E.pdf) is a PCB part adapted here as a flying lead. Insulate its solder tabs and support the wire. |
| Fixed U | One per cup. Start with 90–100 mm of solid round wire, 1.0 mm diameter, to allow for clipping outside the cap. No enamel, solder or adhesive on the contact runs. | [BKL 1516010/5, silver-plated copper, 5 m](https://www.reichelt.com/de/en/shop/product/silver_wire_diameter_1_0mm_length_5m-18071). Record the plating if comparing with bare copper. |
| Sleeve retention | One recessed, flat-ended nylon M4 × 6 mm set screw. The 3.2 mm printed side pilot requires finishing and tapping M4 × 0.7. | [DIN 551 PA6.6, M4 × 6](https://www.kunststoffschraube.de/index.php?cPath=10316_10333&language=de&prd_id=20517). Check [FI freight](https://www.kunststoffschraube.de/shop_content.php?coID=1) before ordering separately. |
| Adhesive | Three small dots on the washer back. Test on a scrap of the printed material and copper first. | [UHU Plus Sofortfest 45705](https://www.reichelt.com/ie/en/shop/product/uhu_plus_instantly_fixed_35_g-265526), a two-part epoxy candidate. |

The sleeve assumes the top pin and any shoulders pass through the bore with the removable O-ring off. A 6.2 mm bore surrounds the nominal 6 mm body. A single screw can shift the rod about 0.1 mm or mark it. Only use the screw on a suitable rigid insulating body. Test on a dummy, avoid fragile bodies and keep the split clamp if point loading or slip is a concern. Retention and repeated gripping are unverified.

## Assembly

1. Deburr the guides, clear the pilot to the tap manufacturer's specified size and tap it before assembly. Remove all chips. Check that the screw stays recessed and that the 6 mm dummy moves through both the body and cap without forcing it.
2. Attach the washer as shown below. The narrow end faces up in the supplied print orientation. The washer sits **on** this face and projects 1 mm before adhesive. Only the solder joint goes into the recess.

   ![Back of the washer, solder joint in section and finished holder end](mount/washer-mount.png)

   [Print-size PDF](mount/washer-mount.pdf) · [Editable SVG](mount/washer-mount.svg) · [Drawing source](mount/figure/figure.js)

   - Solder the flexible lead to the washer back away from the plastic, midway across the ring at a radius of 5.5 mm. Let it cool. Keep the opposite face smooth.
   - Feed the free end up the small passage from the nose towards the grip. Check that the joint clears the Ø3 × 1.5 mm recess and the washer lies flat without rocking. Fix a high joint before gluing.
   - Apply three small dots of compatible epoxy to the back clear of the joint. Centre the washer around the bore with a uniform 1.5 mm flat margin before the chamfer. Hold flat until cured. Keep the bore and exposed face clean.
   - Trim the jumper with a little slack. Solder it to the socket tab off the electrode and insulate the termination. Slide the holder over the pin, set the measured flange-to-tip drop and retain gently. Push the socket onto the terminal last. Keep the loop above the fingers. Never lift by the lead.

3. Form a flat U off the print. Bend the 1 mm wire around a **10 mm diameter mandrel** as a starting point. Aim for 11 mm centre spacing and a 5.5 mm centreline radius. Allow for springback. From the tangent, the short leg is 13.5 mm and the long leg at least 35 mm. Trial-fit before trimming. Keep the two straight runs parallel and at equal height.
4. Press the wire fully into the open groove. The straight runs rest on the groove floor, 0.6 mm down, so both crowns sit 0.4 mm above the floor. Retain at the outside bend and exit with small side dabs of compatible adhesive. Avoid glue underneath either run. Check the short end cannot lift out. Sleeve the tail at the widened exit, keeping the insulation within the 2.6 mm slot and clear of the holder.
5. Align the long tail through the existing cap's side opening and lower the cup until its flange bears on the rim. Leave a short bare end beyond the cap for the existing WE alligator clip. Support the cable on the stationary fixture so the clip cannot twist or lift the U. Keep the clip clear of all other metal and outside the robot path. No underside cover or splice inside the cap is required. Check the cup stays down during pickup. It is removable and has no latch.

## What to verify before making more

- **Rod entry first.** A 6 mm rod has only 1 mm radial clearance in the 8 mm opening. The tip arrives before the pilot. Do not rely on that tip to centre the assembly. Account for tilt, runout, print error and the actual tip diameter. Test with a dummy. The nominal 18 mm pilot has 0.3 mm radial play in the 18.6 mm guide. At full nominal guide play and 0.2 mm wire play, the centreline of each rail still has 1 mm of radial margin at its nearest point to the axis, assuming a centred washer.
- **Two different seats.** In the rack the 26 mm flange bears on the deck. A 15 mm vertical lift clears the washer by 4 mm before the side move. At the cell the washer lands on the wire and the flange stays about 1.8 mm above the cup. Rocking, a closed gap, or seating only while pressed is a failed trial. The seated flange is 23.1 mm above the cap deck/base interface. Check finger clearance with all adjacent electrodes, hoses and fittings in place.
- **Depth.** Measure drop D from the flange underside to the furthest tip. The prototype puts the tip D − 28.1 mm below the gasket land. With 110 mm overall, an assumed 20 mm exposed terminal and 14 mm from flange underside to body top, D is 76 mm. The tip would be 47.9 mm below the land and 37.9 mm beyond the threaded plug. The older cap example assumed a 60 mm body. Measure actual interior depth and liquid level before any insertion. These offsets are mechanical dimensions, never taught robot Z.
- **Electrical comparison.** On an isolated dry bench with no potentiostat connected, measure from a dummy terminal through the socket and both contacts to the free WE lead. Use [low-level four-wire resistance measurement](https://download.tek.com/document/LowLevelHandbook_7Ed.pdf#page=200) if available. A beeper screens only gross opens. Compare the old two bars and new U using the same sleeve and load. Try ten placements at each of four rotations. Record height, movement, opens and worst resistance after full release and after a gentle cable disturbance. Check each landing alone by masking the other with very thin insulating film as a diagnostic, recognizing it can alter tilt. A single tail cannot diagnose the two sides independently during operation.
- **Pass criterion.** Reject any intermittent opening, need for hand pressure, unstable seating or slip. Set a resistance budget from allowable voltage error divided by maximum absolute current where that series drop is uncompensated. For example, 0.1 mV at 1 mA allows 0.1 Ω for the entire extra path. This is illustrative. If bare copper drifts, trial [matched gold contact surfaces](https://www.te.com/content/dam/te-com/documents/industrial-intelligent-buildings/global/Connectors%20101_What%20Lighting%20Designers%20Need%20to%20Know_0217.pdf#page=7) on both sides or return to separately wired contacts. If gravity is insufficient, measure available pull-out force before considering extra preload.

Dry-fit only. No liquid seal, electrolyte compatibility, real grip, or reliable contact has been demonstrated. Keep the electrical path isolated from splashes, vapour and condensate. Protect against copper contamination. Avoid wet testing until materials, clearance, isolation and sealing have been addressed.

## Reproduction

Run `.venv/bin/python cad/simple-holder/generate.py` from the checkout. The generator reads [trial dimensions](dimensions.json) plus the existing holder, rack and cap configurations. The [manifest](manifest.json) records transforms, quantities, hash and nominal checks. The legacy 60 mm estimate is inherited for interface provenance only. Current drop uses the rectangular rack inputs. Recheck the drawing and re-slice after edits. No application profile or taught position is modified.
