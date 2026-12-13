# Electrobot · Setting up modular racks

[Print the eight-page guide](Electrobot-rack-setup.pdf) · [First-run tutorial](FIRST_RUN.md)

## 1. How many racks do you need?

Each rectangular rack holds eight electrodes. Set the number of racks bolted to the plate in Settings. Choose which electrodes to run separately in Experiment.

**1    Protect your lab settings**

Copy **settings.json** to a named backup before experimenting. Choose **Simulation** at the top right. Loading a file keeps the active device mode. The examples replace the full configuration, including method and station settings.

**2    Load a starting layout**

Click **Load configuration…** and open the matching JSON file in **profiles/racks**. Each example selects all installed slots for simulation. Before reducing capacity set First rack slot and Electrodes to 1. Open **Platform**, choose **Rack modules** and follow pages 2–5. For a legacy layout, first click **Set up modular platform**.

![Platform editor with four racks, the two stations and the shared height line](rack-setup/studio4.png)

**1** Choose count and frame height. **2** Select a rack and enter its centre and orientation. **3** Check the selected routes. The green arrows show which way each holder leaves its seat.

[1 rack / 8 seats](../profiles/racks/1-rack-simulation.json) · [2 racks / 16 seats](../profiles/racks/2-rack-simulation.json) · [3 racks / 24 seats](../profiles/racks/3-rack-simulation.json) · [4 racks / 32 seats](../profiles/racks/4-rack-simulation.json)

> **Practise in Simulation first**
> Open a profile above and download the raw JSON if needed. Start with one electrode. These examples have only been tested in Simulation.

## 2. Measure one rack and its exits

Use the same deck for every module. The app fixes the deck size and seat spacing. Adjust the centre and rotation of each assembled rack, then choose one frame height for the entire plate.

![Top view of the 176 × 88 mm deck. A1 to A4 slide down, A5 to A8 slide up. The amber cross marks the centre.](rack-setup/module.png)

**1    Mark the centre on the plate**

At 0°, measure **88 mm** in from the left end and **44 mm** up from the bottom edge. Enter this point as **Centre X** and **Centre Y**. From the centre, columns lie at −60, −20, +20 and +60 mm. Slots 1–4 and 5–8 lie at −20 and +20 mm respectively.

| Orientation | Width × depth | Slot 1 corner | Slots 1–4 exit | Slots 5–8 exit |
| --- | --- | --- | --- | --- |
| 0° | 176 × 88 | Lower left | Down | Up |
| 90° | 88 × 176 | Lower right | Right | Left |
| 180° | 176 × 88 | Upper right | Up | Down |
| 270° | 88 × 176 | Upper left | Left | Right |

**2    Leave both long edges open**

The gripper lifts the holder to free its pilot, slides the upright rod out through the slot, then rises to Travel Z. With a **40 mm** slide from the seat centre, the rod finishes **16 mm beyond the deck**. Keep the whole path clear on both sides, including the return.

**3    Check the space to the next fixture**

For an obstruction directly across an exit, allow **more than 30 mm** from the deck edge in this model. That is 16 mm of overhang plus the planner’s 14 mm margin. A 50 mm aisle leaves 20 mm beyond that calculation. Measure the open fingers, wiring and mounting hardware too.

> **Why two modules can sit end to end**
> The 30 mm gap on page 4 separates the short ends. No rods slide into that gap. Putting the long edges together would block an entire row on each rack.

## 3. Set the common height and stations

In Settings → Platform, choose each item under Edit component. Start with the values below in Simulation. At the bench, measure from the same support surface for all fixtures.

![Holder and exit settings with the 100 mm frame selected](rack-setup/holder.png)

**1    Holder and exit**

Measure **Flange to tip** from the underside of the seated flange to the lowest tip on the longest assembled electrode. Here it is **76 mm**.

**2    Frame height**

The deck adds **6 mm**. Allow at least **10 mm** below the tip. With 100 mm frames you have 106 − 76 = **30 mm**. The 80 mm frames give 10 mm but leave the example cell too tall.

**3    Lift and slide**

Start with **Unseat lift 15** and **Exit length 40**. Check with an unpowered dummy that the collar and washer clear the deck before the slide. Increasing the slide also increases the aisle you need.

| Frame | Seat above plate | Maximum drop | 95 mm cell | 85 mm rinse |
| --- | --- | --- | --- | --- |
| 80 | 86 | 76 | 9 too tall | 1 mm support |
| 100 | 106 | 96 | 11 mm support | 21 mm support |

**4    Robot base**

Use **Centre X 0, Centre Y 0, Plate angle 90°, Width 185, Depth 170, Pedestal 20**. Replace these assumptions with your base footprint and mounting height. Pedestal height changes the drawing. Teach the actual tool Z separately.

**5    Cell and rinse**

Set both **Diameter** fields to **110** for these layouts. Use **Cell → Foot to seat 95** and **Rinse → Foot to rim 85**. Subtract each height from 106 to size the supports. Check that the side view shows +11 and +21 mm. Use the XY centres on page 4 or 5.

**6    Check the travel height in Calibration**

Travel Z must be at least the higher of **rack grip Z + lift** and **the higher station Z + drop + 5**. With all three Z values at −40, the minimum is 41 mm. The examples use 50 mm. Check actual reach at that height.

> **Centre the cell on the working electrode (WE) opening**
> Include the cap, clamps and offset in the envelope. For a Ø92 mm cap with its WE port 9 mm off centre, 92 + 2 × 9 = 110 mm just covers the cap. Add space for protruding fittings and recheck.

## 4. One or two racks in a straight row

In Platform, +X points right and +Y points up. All centres below are plate coordinates in mm, measured from the centre of the base. Enter negative signs exactly as shown.

**1    Start with eight positions**

Choose **1 × 8** and **100 mm frames**. Select **Rack A** and enter the first row. Set **Cell** and **Rinse** using the last two rows. A sits left of the base centreline to leave space for B.

| Edit component | Centre X | Centre Y | Orientation | When to enter |
| --- | --- | --- | --- | --- |
| Rack A | −103 | −190 | 0° | Always |
| Rack B | +103 | −190 | 0° | Two racks only |
| Cell | +272 | −155 | — | Both layouts |
| Rinse | −272 | −155 | — | Both layouts |

![One rack to the left of the centreline with room to add B](rack-setup/plan1.png)

**Eight seats  /  A1–A8**

Check that **A1** is bottom left. Its plate XY is (−163, −210). Its exit ends at (−163, −250). The aisle between A and the base measures 61 mm.

**Space used**

The modelled fixtures span 654 × 319 mm. Leave additional space for exits, cables and mounting.

![Two racks end to end with the cell on the right and rinse on the left](rack-setup/plan2.png)

**2    Expand to 16 seats**

Choose **2 × 8**. Under **Edit component**, select **Rack B** and enter its row above. Leave A, Cell and Rinse in place.

**Check the gap**

Centre spacing is 206 mm. Subtract the 176 mm deck length to get **30 mm** between the short ends. Check B1 is bottom left on B.

> **Changing the module count**
> Lowering the count removes the last racks. Adding them back creates default positions. Record your centres first and check every new rack, even if it appeared in the correct place before.

## 5. Three or four racks around the base

For 24 electrodes on an existing four-rack plate, keep all four racks in the model and run slots 1–24. If you have only three physical racks, use the separate U-shaped layout below.

![Three modules with A centred in front, B on the left and C on the right](rack-setup/plan3.png)

**Three racks  /  24 seats**

Choose **3 × 8**. Move A to the centre, turn B and C to **270°** and move both vessels inward. Slots B1 and C1 sit at the upper left of their decks.

**Allow 488 × 389 mm**

This is the fixture span alone. One route point is only 4.8 mm inside the 340 mm maximum radius. Check reach before committing to this layout.

| Three racks | A | B | C | Cell | Rinse |
| --- | --- | --- | --- | --- | --- |
| Centre X | 0 | −200 | +200 | +170 | −170 |
| Centre Y | −260 | −35 | −35 | −225 | −225 |
| Orientation | 0° | 270° | 270° | — | — |

![Four modules with A and B in front and C and D on the sides](rack-setup/plan4.png)

**Four racks  /  32 seats**

Choose **4 × 8**. Keep the two-rack front row and stations from page 4. Set **both** side racks to **90°**. C1 and D1 are now bottom right.

**Allow 654 × 322 mm**

The side decks start 68.5 mm from the base sides. Check both the inward and outward slides with a dummy.

| Four racks | A | B | C | D | Cell | Rinse |
| --- | --- | --- | --- | --- | --- | --- |
| Centre X | −103 | +103 | −205 | +205 | +272 | −272 |
| Centre Y | −190 | −190 | 0 | 0 | −155 | −155 |
| Orientation | 0° | 0° | 90° | 90° | — | — |

> **Recheck after removing any fixture**
> The planner can pick a different path through the new space. In simulation, simply removing D from a four-rack layout could send a transfer behind the robot. Recheck the entire route.

## 6. Select the right electrodes

Open Experiment → Batch. For consecutive seats, enter First rack slot and the count in Electrodes. For gaps or a custom order, see page 8.

![Experiment batch set to all 16 positions on a two-rack plate](rack-setup/batch.png)

**Example  /  test B before running both racks**

For B1 alone, enter **First rack slot 9** and **Electrodes 1**. Confirm B1 in the queue. Then try 9 and 8 for all of B. The screenshot shows 1 and 16 for both racks. Name each run so you can trace the samples.

| Rack | A | B | C | D | E | F |
| --- | --- | --- | --- | --- | --- | --- |
| Slots | 1–8 | 9–16 | 17–24 | 25–32 | 33–40 | 41–48 |
| First slot | 1 | 9 | 17 | 25 | 33 | 41 |

**What if you need 40 or 48 positions?**

You can select **5 × 8** or **6 × 8** in Platform. For an offline comparison, start with page 5’s four-rack layout. Add E at (−103, +190, 0°) and optionally F at (+103, +190, 0°). Select all slots and check the route. **Do not use this rear row for hardware.**

![Rejected six-rack example with E and F behind the base](rack-setup/plan6.png)

**Why the rear row fails**

The model flags a reach warning. Transfers behind the base reach a tool direction of 180°. That exceeds the published ±135° first-axis range for a centred tool, even within the 340 mm maximum radius.

[Dobot Magician Lite specifications](https://jp.dobot-robots.com/products/education/magician-lite.html)

| Samples | Installed | Run 1 • first / count | Run 2 • first / count | Reload for run 2 |
| --- | --- | --- | --- | --- |
| 40 | 4 racks | 1 / 32 | 1 / 8 | A |
| 48 | 4 racks | 1 / 32 | 1 / 16 | A and B |

> **Use two runs on a verified four-rack plate**
> Wait until the run finishes and the gripper is empty. Secure the robot against movement before reloading. Keep the mounts fixed, record the new sample IDs, rename the run and recheck the route.

## 7. Verify before fixing anything in place

Leave the plate adjustable. Check the real gripper and cables before fixing the mounts.

**1    Check the full batch in Simulation**

In **Settings → Platform**, choose **Check all seats**. Select the full queue and click **Check layout from Home**. Resolve warnings, then run **Experiment → Robot rehearsal**. Check pickup, cell, rinse and return for both rows. Repeat for the actual batch.

| If you see… | What to change |
| --- | --- |
| Fixtures overlap | Check centre versus corner, rotation and vessel diameter. |
| Exit blocked | Follow the named slot’s arrow. Move the obstruction or rotate the rack. |
| Transfer lacks clearance | Widen the aisle beyond the exit. Check the station and base corners. |
| Station too tall | Choose taller frames or recess the station. Recheck under-tip space. |
| Travel Z warning | Check tool Z and measured drop. Recheck reach at the new height. |

**2    Verify scale and orientation**

Click **Export placement PDF…**. Print the actual-size tiles at **100%** and measure the **50 mm** line. These use robot XY. With the example 90° base angle, rotate the screen plan 90° counterclockwise to match the paper. Plate (−163, −210) becomes robot (210, −163).

| Simulated robot XY | A1 | A4 | Cell | Rinse |
| --- | --- | --- | --- | --- |
| 1, 2 or 4 racks | 210, −163 | 210, −43 | 155, 272 | 155, −272 |
| 3 racks | 280, −60 | 280, 60 | 225, 170 | 225, −170 |

**3    Build and align**

Use **Export rack print package…**. Count one deck and two matching end frames per rack. Dry-fit the longest dummy and both stations. Update Platform. Follow the first-run tutorial to connect and home. In **Calibration → Rack & stations**, use **1 Capture A1** and **2 Align from A4** on rack A. Check 120 mm between them and equal Z within 2 mm. Verify both rows of every other rack.

**4    Teach the stations and check reach**

In **Manual robot → Teach station**, teach cell seating, rinse dipping and travel height from the measured tool poses. With the arm homed, select one slot and run **Settings → Calibration → Readiness → Check planned route · no motion**. This samples reach from the current pose. Check clearances separately.

**5    Start with one dummy**

Verify the readiness items before ticking them. Save the verified configuration. Rehearse one dry slot at a time under supervision. Stop on interference or an alarm. Repeat the controller check and rehearsal for the intended queue before adding liquid or starting a measurement.

[First-run tutorial](FIRST_RUN.md)

> **Evidence for these examples**
> All four supplied profiles completed full simulated rehearsals from the example Home. Maximum planned XY radii were 323.2 mm for 1, 2 and 4 racks and 335.2 mm for 3. No hardware was tested.

## 8. Pick seats across several racks

Load the four-rack simulation profile. Keep all four racks installed in the plan even if only four samples will run. This example alternates controls and test samples.

![Map of installed racks with four selected seats and a table of sample details](rack-setup/plate.png)

**1    Choose the physical seats**

On **Experiment**, click **Samples…**. Click **Clear**, then click A1, B1, A3 and B6 on the map in that order. The table shows the corresponding order numbers. Tap a seat twice to move it to the end.

**2    Identify the samples**

Click **Auto IDs**. Enter control for A1 and A3 in Group and test for B1 and B6. Fill the optional area in cm² and mass in mg. Click **Export CSV…** to keep a copy, then **Use batch**.

**3    Verify the actual order**

The queue should read 1, 9, 3, 14. Open **Order…** to edit it again. Changing First rack slot or Electrodes restores a consecutive selection. Use **Library… → Batch** to save this custom order.

**4    Check the planned methods**

Click the coloured summary above the plot. A CV row for * and a CA row for @test give six traces with CA only on B1 and B6. Check this exact queue from Home and rehearse in Simulation before changing devices.

> **CSV import**
> Use the header slot,id,material,area,group,replicate,mass. Only slot is required. Use one distinct address or absolute number per row. Import replaces the table. The order of the rows sets the queue.
