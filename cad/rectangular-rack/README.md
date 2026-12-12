# Eight-position electrode rack

One deck and two identical end frames hold eight fixed-contact carriers in two rows of four. All STLs use millimetres. The short and tall versions share one deck. This is a dry-fit prototype.

![Assembled rack, print plate, side exit and joint samples](assembly-preview.png)

## Choose a print

**Start with [test_print.stl](test_print.stl)** if you have the holder and hardware. It contains a single seat and the end of one frame. It tests the joint and sliding fit. Support the sample by hand over an open space with a dummy rod so the tip can hang free. The sample cannot stand in for a full rack.

Measure the longest assembled electrode from **the underside of the supporting flange to the very end of the tip**. Include any extra active tip. Choose one row below for at least 10 mm of clearance above a flat platform.

| Measured drop | Print one combined STL | Frame height | Seat height | Print footprint |
| --- | --- | ---: | ---: | ---: |
| Up to 76 mm | [rack_80_print.stl](rack_80_print.stl) | 80 mm | 86 mm | 184 × 176 mm |
| Over 76 to 96 mm | [rack_100_print.stl](rack_100_print.stl) | 100 mm | 106 mm | 184 × 196 mm |

If the drop exceeds 96 mm, increase the frame height before printing. Any raised tray or obstruction under a tip reduces clearance by its height. With an unknown drop you can print [deck.stl](deck.stl) now and add **two** [80 mm frames](frame_80.stl) or **two** [100 mm frames](frame_100.stl) later. The combined files already contain all three pieces. Do not mix heights. For replacement samples, use [test_seat.stl](test_seat.stl) and [test_joint.stl](test_joint.stl).

The design assumes **110 mm including the metallic pin**. The holder is 24 mm high and extends 10 mm below its flange. The estimated 20 mm of terminal above the holder leaves 110 − 20 − 14 = 76 mm hanging. Only the flange-to-tip measurement establishes the actual drop. With no exposed terminal and the holder top flush with the electrode top, a 110 mm assembly would hang 96 mm.

## Print flat

- Import at 100% in mm. Keep the saved orientations, with the numbers, bevels and nut slots facing up. A combined STL contains separate solids. Use **All at Once** in Cura. Leave the parts in their original positions.
- Starting point for dry testing is PLA, 0.4 mm nozzle, 0.20 mm layers, four walls, four top and bottom layers, 20% lines infill, a two-line skirt and no supports. Use the filament manufacturer's temperatures. Check the preview for clear slots and bores. The horizontal holes have peaked roofs.
- An offline CuraEngine 5.2.1 slice with generic FDM settings, a 220 × 220 mm bed, 1.75 mm filament and a two-line skirt used about 3.3 m for the two samples, 31.8 m for the 80 mm set and 33.9 m for the 100 mm set. Your profile, bed clips and adhesion margins may differ. Slice locally for your printer.
- Deburr the openings. If a guide is tight, test another sample after compensating for hole shrinkage. Scaling the whole rack changes the pitch and the screw spacing.

## Hardware and assembly

Use **four M3 × 16 mm machine screws** (length under head), four M3 flat washers (nominal 7 mm outside diameter, 0.5 mm thick), and four ordinary M3 hex nuts (5.5 mm across flats, 2.4 mm thick). Test one of each on the small sample. Hardware, electrode holders, contacts and electrodes are separate from this rack kit. The compatible holder is the split version in `cad/fixed-contact-prototype` with an 18 mm lower collar, 26 mm flange and an underside copper washer.

1. Stand the two frames at the short ends of the deck. The diagonal shoulders and paired rectangular nut pockets go at the top. Face the pockets outward. The rail with the two larger through holes sits on the platform.
2. Slide each nut into a side pocket with its threaded hole facing up and two parallel flats against the pocket walls. Align the nut with the 3.6 mm hole. Each pocket is 5.9 mm wide and 3 mm high.
3. Put the deck on the frames with the numbered face up and both ends flush. Fit a washer under each screw head and start all four screws from above. Check squareness on a flat surface. Snug the screws evenly by hand without crushing the print. Check that the joints cannot rock.
4. Secure the frame bases to a rigid surface before robotic use. Four 4.6 mm through holes accept optional M4 platform bolts with heads and washers up to 9 mm wide. Use the open frame windows for access. Choose length for the 8 mm base rail and the actual platform. If the deck obstructs the driver, mark both base positions using the assembled rack, temporarily remove the deck, secure the frames and refit the deck. Check alignment before loading electrodes. Clamping both rails is another option.
5. Check every position manually with a dummy electrode. The flange should sit flat and the copper ring should hang freely. Check tip clearance, repeatable seating, gripper finger clearance with neighboring holders installed, and that pickup does not move the rack.

## Layout and motion

Origin is the near left corner of the rectangular footprint at bench level. Read the numbers from the side facing slots 1–4. X increases to the right, Y toward the back. Dimensions below are local mechanical coordinates in mm.

| Feature | X | Y |
| --- | --- | --- |
| Slots 1–4 | 28, 68, 108, 148 | 24 |
| Slots 5–8 | 28, 68, 108, 148 | 64 |
| Deck screws | 6, 170 | 12, 76 |
| Base mounting holes | 6, 170 | 24, 64 |

The deck measures 176 × 88 × 6 mm. Each 19.2 mm opening has a 1 mm lead-in chamfer and a 10 mm outward slot. A 6 mm rod has 2 mm nominal clearance per side. The seated collar cannot slide through the slot. For a **manual** side exit, lift vertically 15 mm first. The 10 mm collar plus 1 mm copper ring then clears the deck by 4 mm. Keep the rod upright and move straight toward the nearest long edge, about 40 mm from the seat centre, into a clear aisle. Reverse to return. Check the actual motion envelope with hardware and adjacent stations in place.

**The existing app lifts vertically to the taught travel height.** It does not command this short lift and sideways exit. A 15 mm lift alone will leave the tip below the deck. For vertical transfer, the entire hanging electrode must clear the rack, neighboring terminals and other obstacles before crossing them. The 40 mm pitch and four columns are mechanical layout inputs. Set the robot origin and tool heights separately after mounting. No robot poses are included.

## Reproduce from source

In the Electrobot checkout, edit `cad/rectangular-rack/dimensions.json` and run `python cad/rectangular-rack/generate.py` using the project environment. The generator reads the existing fixed-contact carrier dimensions and the shared rectangular slot mapping. Select compatible frame heights in the JSON before regenerating. The manifest lists the current parts, transforms, interfaces and geometry IDs. The ZIP is a print package. Source lives in the repository. This guide and the slicing estimates describe the supplied dimensions.

Mechanical fit, holding force, wear, material compatibility and unobstructed robot motion require physical checks. No hardware was operated.
