# The look: second blind review (2026-11-26)

The review of PLAN 4.15a, beside [the first](look-review-2026-11-24.md). A subagent was given only
[`docs/look.md`](../look.md), the pictures' `views.json` and the fourteen pictures
`tools/look_shots.py` took in the light view (the twelve views of the first review and two of
`sorting-hall`, PLAN 5.11), never the code or a diff, with the same instructions as the first
review. Its report is below in full, as it gave it; then what was done with each finding about
the setting, and the findings about bodies, listed and left for 4.15b onward (ruled 2026-11-25).

The pictures: the viewer as committed at `77c536e`, quality high, 1280 by 720, panels hidden,
headless Chromium on SwiftShader, each named for the view it shows
(`sorter-overview.light-status.png`). Coordinates are pixels in each picture.

## What was done with it

**The setting (items 1, 2, 3 and 10 of the first review, the ones 4.15a answers).** The reviewer
found no floor edge and no background seam in any picture, the horizon soft where it shows
(transfer-mix, silo, carton-curve, hall-overview), the sky pale blue-grey, and every picture
naming its view in its file name and in the readout. The close shots show no stripes or banding.

- *Fixed:* "lane markings that are not thin", about 10 px bands in the foreground of the wide
  views (sorter-overview, transfer-mix, carton-curve): the lines are now 0.05 m wide, not 0.08.
- *Fixed:* hall-overview, "a dark wedge-shaped shadow ... with a straight cut-off edge": the sun's
  shadow camera covered the hall only 3 m round the plant, so a column's shadow ended at its
  edge. A hall whose whole extent fits in a 15 m sphere is now covered whole; a bigger one, near
  the plant only (its plant's shadows stay sharp).
- *Answered:* sorter-pusher and sorter-eye, "a shadow with no body above it": the bodies are
  just outside the frame (the photo eye's far head, the pusher); the shadows fall the same way
  as every other.
- *Answered:* "the HUD panel covering equipment" (tank-pid, silo, carton-plan, hall-platform):
  the readout now has a plate so it reads on the light floor; where it sits and how much it
  covers is item 11 of the first review, 4.15e's.
- *Answered:* sorter-overview, "no horizon or sky in frame": the camera looks down; the views
  that look across show the horizon.
- *Answered:* hall-overview, the partition wall "ends abruptly in mid-room": the scene draws two
  6 m panels behind the line, not a wall across the hall; and the columns' base plates are
  behind the hall's 1.2 m wall.
- *Answered:* hall-platform, the stair's treads "attached to a stringer only on the left": both
  stringers are there; from this camera the far one is behind the treads.

**Bodies (left for 4.15b onward, ruling 4 of 2026-11-25).** Recurring: emitters and removers as
wire boxes, the emitter in status green (first list item 4); floating pushers, sensor heads,
instruments, pumps, strainers and ducts (item 6); pipes into tanks with no nozzle or through them
(item 5); status green on pumps, fans, motors and supply ends while nothing runs, status grey on
pusher plates (item 8); cartons with no tape or label (item 9); lighter-than-palette neutrals
(white cylinders, light pipes and ducts, teal rings, item 7); the curve's wedges and doubled legs;
a heat exchanger and its tanks with no shadow. New with 5.11: the surroundings' steel, cabinets
and cladding render lighter than their hex (they are lit, as the plant's neutrals are); the
platform deck is one flat dark slab with no grating, and at the overview's size the columns read
as plain boxes. These go with the palette and detail work of 4.15b, 4.15c and 4.15f.

## The report

# Look review: build/look-light (14 pictures, light setting, status belts)

I read only `docs/look.md`, `views.json` and the fourteen PNGs. Pixel positions are approximate, as (x, y) in a 1280 by 720 frame.

## sorter-overview.light-status.png
- **8 broken outline:** The emitter at the infeed end, about (465–510, 255–300), is drawn as a wire-frame box. The two removers at the discharge end, about (670–812, 340–480), are also wire-frame boxes. The document asks for "a chute or hopper outline, not a wire box".
- **4 status colour misused:** The emitter's wire box is drawn in status green, about (465–510, 255–300). An emitter is not one of the listed status surfaces.
- **1 floating:** The pusher, about (645–705, 305–348), stands beside the belt with no stand, leg or bracket down to the floor or the conveyor frame.
- **1 floating:** The photo eye's far-side head, about (584–594, 296–306), shows as a small dot above the floor beyond the belt with nothing under it.
- **8 broken outline:** At this distance no motor or gearbox can be seen at either conveyor's drive end; the ends show only small dark drum caps, about (458, 312), (555, 378), (745, 420) and (775, 398). Distance may allow the detail to drop.
- **Setting:** No horizon or sky is in frame and the floor fills the background. The near lane line at the lower right, about (870–1070, 410–720), is about 10 px wide, which is not "thin".

## sorter-labels.light-status.png
- The same defects as sorter-overview: the green wire-box emitter and grey wire-box removers (8 and 4), the unsupported pusher (1) and the floating far photo-eye head (1).
- **6 clutter / 5 unreadable:** The labels are readable and not piled on each other. However, CONV_01 (461–524, 276–292) sits directly under EMT_01 (459–514, 251–267), and EMT_01 covers the emitter it names. CYL_01 (636–689, 307–323) covers most of the pusher body. REM_02 (677–733, 356–372) sits over the green belt and the remover's wire box. CONV_02 (557–621, 337–353) touches the carton at (625–665, 337–372).

## sorter-pusher.light-status.png
- **1 floating:** The whole pusher hangs in the air beside the belt, with nothing under the cylinder's mounting block (630–722, 232–322) or under the plate (474–682, 418–580). The plate's shadow lies on the floor at about (480–590, 540–590), below and apart from the plate.
- **4 status colour misused:** The pusher plate (474–682, 418–580) is a flat grey that matches status grey `#9CA3AF`. A pusher plate is not one of the listed status surfaces.
- **3 flat face:** The plate's front face shows as one even colour with no shading across it, about (474–682, 418–580).
- **9 lighting:** There is a small dark speckle mark in the middle of the plate, about (568–586, 500–512).
- **Palette:** The cylinder barrel and tie rods, about (570–705, 250–440), render as near-white or very light grey rather than mid grey `#6B7280`.
- **9 lighting:** A small isolated soft shadow at about (200–237, 475–500) has no visible body above it in the frame.
- **8 broken outline:** The cartons at (0–90, 465–650) and (855–1145, 640–720) show no tape strip on their visible top faces.

## sorter-eye.light-status.png
- **1 floating:** The photo eye's upper head, about (666–705, 226–287), hangs high above the far side of the belt. It has no post, bracket or rail under it, and the far rail is lower, at about y 400.
- **2 passing through:** The beam, a light grey rod from about (590, 470) to (680, 265), runs across the carton's top face (430–665, 330–560). The lower sensor body (540–600, 465–562) stands against the carton's front face and overlaps it.
- **4 status colour:** The beam is drawn in status grey even though the carton lies in its path. The document says a beam shows its status colour while it sees something.
- **9 lighting:** A post-and-head shaped shadow lies on the floor at about (905–970, 355–410), with no visible post standing near it.
- **8 broken outline:** The carton (430–665, 330–560) has no tape strip across its top and no label on its visible side.
- **8 / 4:** The emitter at the top left (0–135, 105–322) is a wire box with a translucent status-green fill.
- **1 floating:** The pusher at the right edge (1112–1280, 175–460) again has no visible support.

## color-arm.light-status.png
- **Purpose not shown:** `views.json` says this shot is for "a diverter arm and a colour sensor", but no diverter arm is visible anywhere in the frame. Only the sensor, the belt and a red part are in view.
- **1 floating:** The colour sensor body, about (305–435, 243–315), hangs in the air above the floor beyond the far rail. It has no bracket to the rail and no stand.
- **Detail (sensors):** The beam is not "drawn thin". It is a wide solid green wedge from the sensor at about (390–500, 305–420) widening onto the belt as far as about (530–630, 600). It covers the far rail at about (395–500, 330–420) and hides parts of the belt slat lines, for example around (488–500, 405–420).
- **4 status colour:** The beam is exactly the same green as the running belt, so the two merge into one green area with no boundary, about (395–640, 300–720).
- **8 broken outline:** The red part (20–540, 410–720) is a plain box with no tape strip and no label. The table lists "coloured parts in their colour", and no other detail is listed for them.

## tank-pid.light-status.png
- **1 floating:** The inlet pipe, its valve and the green end piece at the top, about (375–580, 100–190), hang in the air above and to the left of the tank, with nothing under them except the tank top.
- **2 seam:** The inlet pipe enters the tank through the top rim and ends inside the top ellipse, about (527–578, 147–188), with no nozzle or flange.
- **2 seam:** The outlet pipe starts inside the shell near the liquid's bottom, about (612–620, 383–395), with no nozzle.
- **1 or 2:** A small mushroom-shaped instrument, about (617–634, 286–304), sits against the shell wall with no visible mount and appears not to touch the shell.
- **6 clutter:** The HUD panel's lower edge (y ≈ 100) cuts off the top of the inlet valve's stem, about (462–490, 100–108).
- **4 status colour:** There are status-green cylinders at both pipe ends: the source at about (380–400, 135–171) and below the drain funnel at about (720–736, 510–531). The HUD reads "running: none".
- **Palette:** The pipes, about (390–740, 130–410), render light blue-grey, lighter than mid grey `#6B7280`.
- No legs are missing: four legs reach the floor, and their shadows fall the same way (up-left) as the pipe assembly's shadow (415–545, 330–365).

## transfer-mix.light-status.png
- **1 floating:** The pump on its base plate (490–530, 325–355), the strainer (594–618, 342–386) and the valve group (685–760, 330–410) all hang above the floor with no legs, stand or skid. Their shadows lie well below them, at about (510–550, 385–400), (600–630, 410–430) and (690–730, 420–465).
- **1 floating:** Small instrument heads show no visible mount at about (532–541, 325–340), (581–593, 322–337), (713–725, 337–353) and (883–897, 342–359). The last one sits just outside the right tank's shell.
- **2 seam:** The pipe from the left tank begins inside the shell near its top, about (475, 168), and runs out through the wall at about x 485. The left tank also has a small mushroom shape inside its shell at about (377–389, 227–241).
- **2 seam:** The long pipe from the valve group to the right tank, from (725, 395) to (808, 272), meets the tank's top rim with no nozzle.
- **4 status colour:** These surfaces are status green although the HUD reads "running: none": the pump (497–517, 325–348), the mixer motor (835–856, 229–258), the green cylinder under the drain funnel (975–991, 570–597) and a vertical green rod on a valve (742–752, 338–360). The valve-handle greens at (717–731, 332–338), (715–731, 380–386) and (900–921, 443–451) are what the table describes for open valves.
- **Setting:** The horizon band (y ≈ 105–135) is smooth with no visible floor edge, and the sky is pale blue-grey. The near lane lines at the lower right (1060–1160, 505–720) are wide.

## hx-loop.light-status.png
- **8 broken outline:** Neither tank, the upper one at (597–672, 222–353) or the lower one at (780–900, 375–595), shows legs or a skirt. The shell runs straight to its base ellipse.
- **2 passing through:** A diagonal pipe starts inside the upper tank, at about (633, 228), crosses the tank's interior and liquid, and leaves through the shell at about (668, 285).
- **2 seam:** The pipe from the heat exchanger ends inside the lower tank's top ellipse, about (790–848, 355–398), with no nozzle.
- **9 lighting:** The heat exchanger (725–795, 340–456) and both tanks cast no visible shadow on the floor. The source pipe and valve beside them do: about (515–730, 405–445), falling down-left.
- **1 floating:** An instrument head at (610–625, 372–390) has nothing under it. The source flange and the green cylinder hanging below it, about (503–520, 380–411), hang in the air.
- **3 flat face:** The heat exchanger's left face, about (725–760, 355–455), is one even dark slate tone.
- **Palette / 4:** A teal or cyan ring inside the upper tank, about (622–647, 316–327), is a colour not in the palette.
- **4 status colour:** These are green although the HUD reads "running: none": the pump (690–711, 337–358), the source cylinder (508–518, 385–411) and the cylinder under the drain funnel (1022–1041, 620–658).

## air-coil.light-status.png
- **1 floating:** All the rectangular ducts hang in the air with no hangers, legs or supports. Their shadows lie well apart from them:
  - the left duct (265–520, 320–430);
  - the right main duct (808–1250, 398–530), with its shadow at about (850–1165, 470–560);
  - the branch running down to the bottom edge (965–1060, 430–720), with its shadow at about (880–965, 520–720).
- **2 passing through:** Where the branch meets the main duct, about (965–1030, 425–470), the two ducts overlap. They show a lighter rectangle and a vertical line at x ≈ 975, as if one passes through the other.
- **2 seam:** The round duct from the fan butts flat against the side of the rectangular duct, about (805–818, 405–445), with no transition or flange.
- **2 passing through:** A diagonal pipe crosses the inside of the transparent tank from (388, 222) to about (478, 365) and passes out through its shell.
- **8 broken outline:** The fan, about (657–742, 372–462), reads as an irregular green blob with a dark spoked hub, not a casing with its motor.
- **4 status colour:** The whole fan housing and the pump disc at (488–510, 330–352) are status green although the HUD reads "running: none".
- **1 floating:** Two instrument heads above the duct, at (765–780, 376–394) and (910–927, 397–416), show no mount.
- **3 flat face:** The top face of the right main duct (815–1245, 400–500) is one even light grey, close in tone to its side face.
- **Palette:** The rectangular ducts render very light grey (about `#B5BAC0`), lighter than the palette's mid grey or dark grey. The teal ring inside the tank (393–421, 313–329) is not a palette colour.

## silo.light-status.png
- **6 clutter:** The HUD panel (16–877, 12–100) covers the upper part of the silo shell and the bucket elevator (525–725, 0–100).
- **4 status colour:** These are green although the HUD reads "running: none": the feeder motor at the weigh hopper (820–856, 377–399), the motor at the elevator boot (510–538, 447–468), and the upright green part and green patches on the small hopper at the left (306–338, 284–332).
- **1 floating / 2:** The pieces hanging under the weigh hopper's cone, a sloping light-grey tube (835–870, 535–556) and a grey blob (795–822, 567–610), have no visible connection to anything below them.
- **2 seam:** There is a small gap between the silo cone's tip (about y 325) and the rotary feeder below it (615–660, 336–362).
- **Setting:** The horizon band (y ≈ 140–230) lies behind the silo cone and the elevator. It is soft with no hard edge.
- **Scale:** No scale defect seen. Legs reach the floor, and the silo's shadow (630–740, 415–460) falls the same way as the leg shadows.

## carton-curve.light-status.png
- **8 / 4:** The emitter is a status-green wire box, about (200–278, 290–336). The removers are grey wire boxes cut by the right edge, about (1160–1280, 105–250).
- **1 floating:** The pusher at the far end (1044–1140, 142–166) has no stand.
- **2 seam:** Light-grey triangular wedges stick out where the curve's sections meet the straights, about (355–395, 475–497) and (563–592, 477–507). Dark gaps run between the curve's sections at about (465–475, 455–520) and (505–515, 450–505).
- **2 passing through:** Under the curve, two or more leg frames overlap and cross each other, about (300–640, 440–650), especially at (395–475, 500–640). Under the top of the incline the legs bunch together, about (1020–1160, 200–340).
- **7 scale:** The stack-light pole, from (128, 308) to (210, 630), leans visibly more than the conveyor legs beside it.
- **8 broken outline:** The cartons, at (240–310, 330–385), (395–487, 418–497), (713–790, 347–407), (907–972, 240–284) and (1040–1094, 185–220), show no tape strip and no side label.
- **Setting:** The horizon (y ≈ 100–150) is smooth. The near lane line at the right (900–1280, 370–720) is about 10 px wide.
- The stack lamps are correct: red and yellow are dark glass and green is lit.

## carton-plan.light-status.png
- **6 clutter:** The HUD panel covers the north end of the line and something dark beside it, about (655–730, 28–100).
- **8 broken outline:** The remover is shown as a plain outlined square, about (716–750, 137–172).
- **2 seam:** The curve's outer edge is a jagged sawtooth of separate sections, about (665–718, 570–622).
- **1:** The pusher, about (642–682, 149–160), stands apart from the belt edge with no visible support. Nothing under it can be seen from above.
- Shadows all fall the same way (to the north-west of each body). The text and the scale bar (16–146, 632–676) are readable.

## hall-overview.light-status.png
- **8 broken outline:** At this size the building's columns and beams read as plain rectangular boxes, not H or I sections, for example (200–260, 130–380) and (305–360, 165–455). No base plates can be seen.
- **1 or 2:** The column feet end against the kerb or wall band with no visible base plate on the floor, at about (350, 455), (498–512, 545–562), (955, 545) and (1080, 430). It cannot be told whether they stand on the floor or sink into the kerb.
- **2 seam:** The back wall panel (625–1020, 160–410) ends abruptly in mid-room at both ends, at x ≈ 628 and x ≈ 1020.
- **9 lighting:** A dark wedge-shaped shadow on the floor, about (805–845, 485–515), has a straight cut-off edge and no obvious body casting it.
- **8 / 4:** The line's emitter (578–600, 328–352) is a status-green wire box. The removers (665–730, 372–430) are grey wire boxes.
- **Palette:** These render lighter than their palette values:
  - the cabinets (890–1010, 305–415), at about `#A6AFB9` against `#7A8794`;
  - the structural steel, against `#5F6B78`;
  - the back wall cladding, very pale against `#B0A58F`.
- **Setting:** The sky at the top is pale blue-grey and the horizon (y ≈ 100–130) shows no seam.

## hall-platform.light-status.png
- **6 clutter:** The HUD panel covers the platform's top handrail and upper posts, about (300–710, 12–100).
- **8 broken outline:** The platform deck (310–705, 205–295) reads as a solid flat dark slab with no grating visible.
- **3 flat face:** The deck's top face is one even dark tone.
- **2 / 8:** The stair treads (265–405, 250–372) are attached to a stringer only on the left. Their right ends hang free, with no second stringer visible.
- **1 floating:** The pusher by the belt (118–272, 463–550) has no stand. Its cylinder is near-white, and its plate (118–150, 488–550) is the status-grey colour (also 4).
- **8:** The remover at the bottom left (30–320, 545–720) is a large grey wire-frame box.
- **Palette:** These render noticeably lighter than their palette values:
  - the cabinets (1010–1280, 270–640), at about `#A3ACB7` against `#7A8794`;
  - the wall cladding (370–1280, 0–500), very pale beige against `#B0A58F`.
- **Scale:** The handrail height looks right against the deck, and the mid rail is present at about (305–700, 160–200). The shadows of the platform, legs and stair fall the same way.

## Recurring across most pictures
1. **Wire-box emitters and removers (8), with the emitter in status green (4).** This appears in sorter-overview, sorter-labels, sorter-eye, carton-curve, carton-plan, hall-overview and hall-platform.
2. **Bodies hanging in the air with no supports (1):**
   - pushers, in every sorter shot, carton-curve and hall-platform;
   - the sensor heads of photo eyes and colour sensors;
   - the small instrument heads beside tanks and ducts;
   - pumps, strainers and valve groups in the process scenes;
   - all ducts in air-coil.
3. **Pipes entering tanks through the rim or shell with no nozzle, or crossing a tank's interior (2).** This appears in tank-pid, transfer-mix, hx-loop and air-coil.
4. **Status green on surfaces while the HUD reads "running: none" (4).** These are the source and drain-end green cylinders, pumps, the fan housing and feeder motors, in tank-pid, transfer-mix, hx-loop, air-coil and silo. Separately, the status-grey tone appears on pusher plates, which are not a listed status surface.
5. **Cartons with no tape strip and no side label (8).** This appears in every carton picture.
6. **The HUD panel covering equipment (6).** This appears in tank-pid, silo, carton-plan and hall-platform.
7. **Palette drift toward lighter neutrals.** Pusher cylinders are near-white. Pipes and ducts are lighter than `#6B7280`. Cabinets, steel and wall cladding in the hall are lighter than their listed values. A teal ring inside tanks (hx-loop, air-coil) is not a palette colour.
8. **Bodies that cast no shadow while their neighbours do (9).** This shows in hx-loop. Shadows with no visible caster, or with a straight cut-off edge, show in sorter-pusher, sorter-eye and hall-overview.
9. **Lane markings that are not thin.** They become about 10 px bands in the foreground of most wide views. The floor colour and the horizon fade look as the document describes, with no floor edge or background seam in any picture.
