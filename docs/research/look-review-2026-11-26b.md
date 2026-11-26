# The look: third blind review (2026-11-26)

The review of PLAN 4.15b and 4.15c, after [the first](look-review-2026-11-24.md) and
[the second](look-review-2026-11-26.md). A subagent was given only [`docs/look.md`](../look.md)
(as updated for 4.15b and 4.15c), the pictures' `views.json` and twenty-three pictures, never the
code or a diff, with the same instructions as before: the fourteen views of the second review in
the light setting and the status view; the sorter, carton and hall views (eight) again in the
realistic view; and a side-by-side of the sorter overview before this round (left, the viewer at
`f9a75fd`) and after it (right). Its report is below in full, as it gave it; first, what was done
with each finding on this round's items (the review's work list, ruling 4 of 2026-11-26: wire-box
emitters and removers, floating bodies on the discrete scenes, status green while nothing runs,
cartons, the pusher's cylinder and plate), and the rest, listed for 4.15e and 4.15f.

The pictures: the viewer of the 4.15c commit, quality high, 1280 by 720 (the side-by-side 2576 by
720), panels hidden, headless Chromium on SwiftShader, each named for the view it shows. Before
the review the implementing session looked at the pictures itself (the sorter overview, pusher
and eye, the colour arm, the carton curve, the tank, the hall).

## What was done with it

**This round's items.** The side-by-side reads as the work list asked: the emitter's green wire
box became a sheet-steel hopper on four legs, the removers' wire boxes sloping chutes on legs, the
belt's marks moved to its edges, and the conveyors gained guard rails broken at the devices,
drives, feet and braces; the eye's heads stand on posts and the pusher on a rail and posts. The
reviewer found no wire box, no emitter in status green and no plate in status grey anywhere; the
pusher's cylinder mid grey; the realistic view as the document says (dark belts, lamps at the
drives, the green bar on the labels); every green surface named by the readout's `running:` or
`flowing:` line in the tank pictures; and no floating body on the discrete scenes except the one
below.

- *Answered:* color-arm, "the colour sensor body hangs with no arm and no post". It hangs from an
  arm on a post that stands on the side rail of the belt below; the shot's close camera cuts the
  post off below the arm (a closer picture of `CS_01` shows both), and
  `tests/integration/test_nothing_floats.py` finds nothing floating in `sorting-by-color`.
- *Answered:* sorter-pusher and sorter-eye, "the photo eye's beam lies on or crosses a carton
  while it shows the not-seeing grey". The beam is 0.3 m up, between the short cartons' tops
  (0.2 m) and the tall ones' (0.4 m), as the sorter needs; a short carton passes under it, which
  is what the picture shows.
- *Answered:* "carton labels show no readable code". The sorter's parts have no `code`, so their
  labels are plain, as 4.15b asked; the carton line's codes are drawn, and at the curve's
  distance they are a few pixels, which the document lets drop.
- *Answered:* sorter-pusher, "the tape down the end face shows only near the top": the tape runs
  5 cm down each end, as on a real carton; `docs/look.md` now says "a short way down".
- *Answered:* carton-plan (realistic), "each carton sits inside a near-black square": its shadow
  on the dark rubber; the status view's belt is unlit, so it shows none.
- *Answered:* silo, "no green on the bucket elevator though the readout lists it running": its
  drive is at the top, out of the frame; hx-loop, "no green surface matched to EH_01": the heater's
  element is the ring inside the tank, seen green through the blue liquid (the "teal ring" below).
- *Answered:* the drive lamps and the figures on the labels too small to judge in the wide views:
  the document lets fine detail drop with distance.

**Left for 4.15e (the interface):** the readout plate over equipment (carton-plan, silo,
hall-platform); label plates over a carton and the pusher (sorter-labels); the color-arm view
framing the colour sensor so closely that the diverter arm is out of the picture; the faint
lighter streak at the left of the sorter overviews' background (x 0 to 135, y 355).

**Left for 4.15f (the rest of the types, ruled):** process equipment floating (pipe runs, pumps,
valves, strainers, instruments, drain funnels, ducts); pipes into tanks with no nozzle or through
the shell; the hx-loop tanks with no legs; the teal ring (the heater's element seen through the
liquid: a status colour changed by the liquid in front of it); the air-coil fan's shape, duct
colours and joints; the curve's wedges at its joints; the hall's pale cladding and cabinets, the
deck with no grating and the stair's second stringer hidden; tanks whose shells cast no shadow;
a sheen on a carton's side close to the camera.

## The report

# Visual review: build/look-c against docs/look.md

All 23 pictures were shown in the light view, at quality high. In each one the readout names the view correctly ("view: light, status" or "view: light, realistic"), and the toolbar's belts control matches. The only exception is the left half of the side-by-side, which has no belts control.

## sorter-overview.light-status.png
- 10 (setting): there is a faint, thin, lighter horizontal streak on the floor or background at the far left edge, about x 0–135, y ≈ 355. Nothing in the scene accounts for it. The same streak appears in sorter-labels (both views) and sorter-overview.light-realistic. Apart from that, the floor fades to the background without a visible edge, and no sky band shows in this framing.
- Setting, light and palette: they match the document. The floor is pale warm grey, there are two pale-yellow lane rectangles, the frames are dark grey and the cartons are cardboard brown. Shadows under the belts are soft and fall the same way (about 560–720, 380–470).
- Status view: both belts are a uniform status green. The charcoal edge marks cannot be made out at this distance, which the document allows for far-away fine detail.
- No other defects seen. The emitter hopper stands on four legs (455–520, 237–370), the two chutes stand on legs (675–800, 395–495), and the conveyor legs have feet and cross braces.

## sorter-labels.light-status.png
- 6 (clutter, minor): the CONV_02 label plate (557–620, 337–353) covers part of the second carton (605–640, 330–360). The CYL_01 plate (636–690, 307–322) sits over the pusher's housing. The labels do not pile on one another.
- 5: all seven labels (EMT_01, CONV_01, PE_01, CYL_01, CONV_02, REM_02, REM_01) are small but readable, light text on a dark plate.
- 10: the same faint streak at x 0–135, y ≈ 355 as in sorter-overview.

## sorter-pusher.light-status.png
- 2 / 4: the photo eye's thin grey beam, running from the head at about (195, 215) to the left edge at (0, 352), is drawn across the side face of the carton at the left edge (about 0–55, 318–352). It reads as passing through the carton while it shows the not-seeing grey.
- Cartons: the carton at 430–625, 330–520 has its tape strip across the top (465–625, 365–385). Its tape down the end face shows only near the top (600–625, 380–420), not all the way down the end. Its off-white label (450–505, 463–498) is blank, with no figures.
- Pusher: it matches the table. It has a mid-grey cylinder with a rod, and the plate at rest (530–665, 255–390) is painted steel, not status grey. The guard rails break at the pusher (520–685) and at the eye.
- Status belt: it is uniform green, and the charcoal marks run only along the two edges (for example 85,315 / 250,342 / 320,520 / 440,545). The middle is never crossed.

## sorter-eye.light-status.png
- 2 (possible): the grey beam from the near head (about 590, 372) to the far head (675, 215) lies on the top face of the carton at 480–675, 280–470. Its near end meets the carton's top front edge at about (600, 372). It reads as lying on, or entering, the top of the carton.
- 3 / light: the large carton at the top left (0–180, 105–350) has a bright, washed-out gradient across its left face (about 0–60, 150–340). It looks like a sheen on what should be matt cardboard. Its label is cut off by the frame edge.
- Eye detail: it matches the table. Each head sits on a post, and the near post (585–605, 440–560) comes down to the rail. Both guard rails break at the eye (far rail 520–700, near rail 565–635).
- Shadows: the pusher's shadow on the floor (890–960, 320–370) agrees in direction with the conveyor shadows.

## color-arm.light-status.png
- 1 (floating): the colour sensor body (305–435, 240–310) hangs with no arm and no post. There is floor directly below it (330–430, 310–380). The table asks for a sensor that looks down to hang from an arm on a post standing on the rail.
- Sensors / 4: its beam is a wide green wedge (390–480, 305–400), not a thin line. Where the wedge meets the belt it is the same green as the belt and cannot be told apart from it.
- The picture's stated purpose ("a diverter arm and a colour sensor") is not met: no diverter arm is visible anywhere in the frame. At the bottom left (0–30, 620–670) there is only a cut-off grey fragment.
- Part colour: the carton (0–320, 275–610) is a lit red, a little different from status red #EF4444. The document allows parts in their own colour. Its tape (top band and end strip at 190–230, 365–430) is present. Its label is cut off by the frame (0–35, 520–565).
- Status belt: uniform green with edge marks along the far edge only. The near edge is out of frame.

## tank-pid.light-status.png
- 1 (floating): the whole inlet assembly hangs in the air with nothing under it. That is the supply end (green, 380–400, 135–170), the pipe (390–525, 130–150), the valve with its actuator (465–490, 100–155), and the diagonal pipe to the tank top (525–578, 145–188). Its shadow lies far away on the floor at 415–540, 335–360.
- 1 (floating): the outlet pipe runs horizontally from the tank (615, 385) to (738, 405) and then down to the drain funnel (715–745, 485–510). Nothing supports it.
- 2 / 8: the inlet pipe ends inside the tank's top ellipse (578, 188) with no nozzle or flange. The outlet pipe meets the shell at (615, 385) with no visible nozzle. The table asks for nozzles where pipes join.
- A small grey instrument on the shell (620–632, 287–303) is attached only at a point.
- Tank: it matches the table, a clear shell with blue liquid visible through it on four legs to the floor (555–620, 395–520). The readout says "running: none, flowing: SUP_01, DR_01", and green shows only on the two pipe ends, which is consistent.

## transfer-mix.light-status.png
- 1 (floating): the whole pipe run between the tanks is in the air with no supports. That covers the pump P_01 (green, 495–520, 325–350), the pipes, the strainer (595–617, 342–385), the valves (685–755, 330–405) and the pipe joints. Their shadows fall well below and to the right (505–790, 385–465). A small instrument at 583–592, 323–338 stands on its stem with nothing under it.
- 1 (floating): the drain funnel and its green end (970–1008, 540–597) hang at the end of a sloping pipe with nothing under them.
- 2 / 8: pipes join the tanks with no nozzle or flange. At tank 1 these are the pump side at about (495, 340) and the diagonal pipe that starts inside the top ellipse at (475, 170). At tank 2 they are the pipe at the rim (808, 270) and the outlet at (860, 468).
- 9 (observation): the two tanks cast shadows only from their legs (380–450, 380–410 and 785–895, 500–530). The shells and liquid cast no shadow on the floor, while the thin pipes do.
- Setting: the sky band (0–1280, 0–120) fades into the horizon with no hard edge.

## hx-loop.light-status.png
- 8: neither tank shows legs or a skirt. Tank 1 (598–670, 222–352) and tank 2 (780–900, 377–595) end at their bottom ellipses on the floor.
- 2: the pipe from the top of tank 1 starts inside the shell at about (633, 230) and runs diagonally out through the shell wall (visible inside the clear shell, 640–670, 240–290) down to the heat exchanger (725, 345). The pipe into tank 2 ends at the rim (845, 395) with no nozzle.
- 1 (floating): a small grey instrument at 612–622, 375–388 has nothing under it.
- 4 / palette: there is a cyan/teal ring inside tank 1 (625–645, 318–326). That colour is neither a palette neutral nor a status colour. The readout lists EH_01 as running, but no green surface in the picture can be matched to EH_01.
- Setting: the sky band fades softly. Shadows fall the same way throughout (for example the supply-end and valve shadows at 515–640, 410–445).

## air-coil.light-status.png
- 1 (floating): the duct run hangs above the floor with no supports. This covers the left duct (265–520, 320–430), the round duct (570–815, 355–445), the main rectangular duct (810–1250, 400–530), the branch (965–1080, 430–720) and the riser (1170–1280, 360–540). The large shadows lie far below and to the right (790–1165, 440–560 and 880–960, 520–720). The instrument at 765–780, 377–393 also floats above the round duct, touching nothing.
- 2: where the branch meets the main duct there is a lighter overlapping rectangle (975–1030, 425–470), so the branch reads as passing through the main duct. There is also a visible seam line at x ≈ 1240, y 470–530. The round duct butts straight into the flat end of the rectangular duct at x ≈ 815 with no transition piece.
- 8: the running fan FAN_01 is a lumpy green blob (655–745, 370–460) with a dark impeller star. It does not read as a fan casing.
- Palette / 4: the ducts are a light grey (top faces near #B8BCC2, sides near #9EA3AA). That is not one of the palette's neutrals, and the side faces come close to status grey #9CA3AF.
- 2: in the background tank, a pipe starts inside the clear shell at about (390, 225) and runs out through the shell wall down to about (480, 365). There is another teal ring inside this tank (397–420, 315–328).
- No damper can be identified in the picture, although the purpose names one.

## silo.light-status.png
- 6: the readout plate covers the top of the silo and the bucket elevator (525–725, 12–93).
- The silo shell and elevator run off the top of the frame. The table's items are present: the silo cone on legs (560–720, 185–560), the weigh hopper on legs (770–870, 395–635), and the elevator casing with its buckets visible.
- No green surface can be made out on the bucket elevator BE_01 within the frame, though the readout lists it as running. Green shows at 305–335, 285–330, at 510–538, 448–468 and at 820–855, 378–398.
- Setting: the sky band (0–1280, 0–200) fades to the horizon with no hard edge.
- No other defect of the numbered kinds seen.

## carton-curve.light-status.png
- 5: the carton labels' code figures (for example 405–415, 465–480 and 690–700, 393–405) are too small to read at this size. The document lets fine detail drop away at a distance.
- 8 (observation): at the two curve joints there are pointed grey wedges sticking up (355–385, 478–500 and 565–595, 478–505). They match nothing in the conveyor row of the table.
- The rest matches the table. The guard rails break at the devices, there are gearbox/motor drives at the discharge ends (for example 270–315, 440–485 and 620–690, 465–510), the hopper sits on legs (180–280, 255–310), the chute stands on legs (1175–1260, 180–320), and the feet and braces are present. The stack light (115–135, 240–305) sits on a long post, and the cabinet (75–185, 345–560) has a red button.
- Setting: the sky band fades softly, and the far lane lines are faint.

## carton-plan.light-status.png
- 6: the readout plate (16–883, 12–93) covers the top end of the line (the conveyor at 685–715 continues under it, and a dark body shows at 660–720, 20–60).
- Plan detail is clear. The cartons (692–708) show their tape, and the shadows all fall to the left (510–680, 100–600), which is consistent. The "N ↑ plan view 2 m" plate is readable.
- No other defect seen.

## hall-overview.light-status.png
- Palette: the wall cladding (back wall 630–1020, 165–380) and the low perimeter walls (250–1090, 300–690) are a very pale cream, much lighter than the specified warm grey #B0A58F. The cabinets (890–1005, 305–415) look lighter and bluer than #7A8794. The left inner wall face (250–590, 260–330) is a darker tan, closer to the specified tone.
- Surroundings detail: it matches the table. The columns and beams are I/H sections, the roof beams are open above, and the platform, stair, handrail, pipe rack (370–590, 190–310), motor (465–485, 348–362) and cabinets are all present. Base plates under the columns cannot be made out at this distance.
- Shadows of the frame fall consistently down and to the left across the floor (for example 380–560, 380–460 and 760–1000, 400–480). No other defect seen.

## hall-platform.light-status.png
- 8: the platform deck (315–705, 205–295) is a plain solid dark-grey slab. No grating shows, although the table asks for a grated deck.
- 8 / 1: the stair shows one stringer, on the left (240–345, 215–375). The right-hand ends of the treads (about 330–405, 250–368) have no visible stringer under them.
- 6 (minor): the readout plate overlaps the top of a column and the stair handrail (270–440, 0–95).
- Palette: the wall cladding (380–1280, 0–505) is pale cream, lighter than #B0A58F. The cabinets (1010–1280, 270–640) look lighter than #7A8794. The kerb at the wall foot is present (400–1040, 300–505).
- The rest matches the table. The handrail has a top rail and a mid rail, the legs reach the floor, the cabinet has a plinth, door seams and handles, the motor (68–120, 362–400) has feet, and the pusher (120–290, 465–612) stands on posts with a foot plate. Shadows are consistent.

## sorter-overview.light-realistic.png
- Realistic view: it matches the document. The belts are grey-black matt with lighter marks across them, and small green lamps show on the drives (about 655, 415 and 765, 383). No belt shows status green.
- 10: the same faint streak at x 0–135, y ≈ 355 as in the status overview.
- Otherwise the same as the status overview. No further defects.

## sorter-labels.light-realistic.png
- The CONV_01 label has its green status bar at the left (457–462, 277–292), and so does CONV_02 (553–558, 337–353), as the document asks.
- 6 (minor): as in the status view, the CONV_02 plate (557–622, 337–353) covers part of the carton (605–640, 328–360), and the CYL_01 plate covers the pusher housing.
- 10: the same faint streak at x 0–135, y ≈ 355.

## sorter-pusher.light-realistic.png
- 2 (observation): the right carton (770–960, 375–585) straddles the dark rail band between the two belts (270–1110, 490–650). The rail is hidden under the carton, so the carton reads as sitting through the rail. The document says a part placed there by the program is not a look defect.
- 5: the right carton's label (785–850, 525–560) has a tiny dark mark (about 802, 540) that is too small to read. The left carton's label (190–245, 418–450) is blank.
- Realistic belt and lamp: they match the document. Lighter marks run across the dark belt, and a green drive lamp sits on the terminal box (1215–1245, 438–452). The plate at rest is painted steel.

## sorter-eye.light-realistic.png
- 2 (possible): the grey beam again lies on the top face of the carton (540–737, 287–485). Its near end meets the carton's top front edge at about (595, 372).
- 3 / light: the large carton at the top left (0–195, 115–360) again shows a bright gradient on its left face. Its label is cut off by the frame (0–25, 305–335).
- The realistic belt matches the document. No other defects.

## carton-curve.light-realistic.png
- The realistic belts match the document. Green drive lamps sit on the terminal boxes (for example 285, 442; 648, 472; 840, 382; 1010, 258; 1245, 165), and no belt is green.
- 8 (observation): the same pointed wedges at the curve joints (370–395, 480–500 and 565–595, 478–505).
- 5: the label figures on the cartons (for example 400–410, 465–480; 720–732, 383–395) cannot be read at this size.

## carton-plan.light-realistic.png
- 6: the readout plate covers the top end of the line (685–715, 12–93), as in the status plan.
- 2 (possible): in the curve (665–715, 565–620), lighter grey wedge-shaped gaps show between the dark belt segments (about 680–700, 575–610).
- 9 (observation): each carton on the straight run (692–708 at y ≈ 287, 397, 507) sits inside a near-black square slightly larger than the carton (about 688–712). The status plan does not show this.
- Small grey-green dots on the terminal boxes along the right side (about 718, 218 / 252 / 365 / 475 / 557) are too small to identify as lamps or to judge their colour.

## hall-overview.light-realistic.png
- The same as the status hall overview. The palette deviations are the same: pale cream cladding and walls, and light cabinets. The belts are dark realistic. The drive lamps cannot be made out at this distance, which the document allows for far-away detail. No further defects.

## hall-platform.light-realistic.png
- The same as the status close view. The deck has no grating (8), the stair shows only one stringer (8/1), the readout plate overlaps the column and stair top (6, minor), and the cladding and cabinet colours are lighter than specified.
- Realistic belt with a green drive lamp (245–255, 635–645): matches the document.

## sorter-before-after.light-status.png
What differs between the before (left half) and the after (right half):
- Emitter: before, it is a status-green wire-frame box around a carton (465–510, 258–305). That is a broken outline (8) and status green used on something that is not a status (4). After, it is a sheet-steel hopper on four legs (1750–1810, 237–370).
- Removers: before, they are two grey wire-frame boxes (670–810, 340–480), a broken outline (8). After, they are sloping chutes on legs (1970–2095, 395–495).
- Belt marks: before, dark lines run across the whole width of the green belts (for example 480–770, 300–420), crossing the middle of the status belt, which the status view forbids. After, the belt is solid green with marks only at the edges.
- Conveyors: before, there are no guard rails, the legs are bare, and the pusher and eye are simpler. After, there are guard rails with breaks at the devices, the legs have feet and braces, there are drive gearboxes, the eye heads sit on posts, and the pusher sits on a rail and posts.
- Toolbar: before, there is no belts control. After, "belts: status" is present.
- Readout: draw calls go from 57 to 87, and parts from 3 to 2 (a difference in timing).
- The right half is identical to sorter-overview.light-status.png and carries its findings, including the faint streak, which here is at about 1733–1776, 352. The left half shows the streak too, at 437–480, 352.

## Recurring across most pictures
1. **Process equipment floats (1).** In the process scenes (tank-pid, transfer-mix, hx-loop, air-coil), pipe runs, pumps, valves, strainers, drain funnels, ducts and small instrument bulbs hang in the air with no supports. Their shadows lie well away from them on the floor.
2. **Pipes reach tanks with no nozzle or flange, or pass through the clear shell (2, 8)** (tank-pid, transfer-mix, hx-loop, air-coil).
3. **The readout plate covers equipment (6)** at the top of carton-plan (both views), silo and hall-platform (both views). In the sorter-labels pictures (both views), the CONV_02 and CYL_01 label plates partly cover a carton and the pusher.
4. **Surroundings palette is off.** The wall cladding and low walls are pale cream rather than warm grey #B0A58F, and the cabinets look lighter than #7A8794 (both hall pictures in both views). In air-coil the ducts are a light grey outside the palette, close to status grey.
5. **The photo-eye beam meets or crosses a carton (2)** in the sorter-pusher (status) and sorter-eye (both views) close-ups, while the beam shows the not-seeing grey.
6. **Carton labels show no readable code (5).** The labels are blank or carry figures too small to read, in every close-up and on the carton line.
7. **Faint background streak (10).** A faint lighter horizontal streak at the left of the background, about x 0–135 (or 437–480 in the before-after left half), y ≈ 355, appears in every sorting-by-height overview: sorter-overview, sorter-labels (both views) and the before-after.
8. **Broken outlines (8).** Hx-loop tanks without legs or a skirt, the blob-shaped fan in air-coil, the ungrated platform deck and one-stringer stair in both hall-platform pictures, and the wedge shapes at the curve joints in carton-curve (both views).
