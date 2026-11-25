# The look: first blind review (2026-11-24)

The starting list of PLAN 4.15-0. A subagent was given only [`docs/look.md`](../look.md) and the
twelve pictures `tools/look_shots.py` took of the viewer as built at commit `aa527a3`, never the
code or a diff, and listed every defect it saw. Its report is below in full, as it gave it. Nothing
on the list was fixed in the round that recorded it (ruled 2026-11-24); 4.15a to 4.15c work through
it, and each finding is fixed or answered there.

The pictures: viewer quality high, 1280 by 720, panels hidden, headless Chromium on SwiftShader.
The views are `tools/look_shots.py --list`. Coordinates are pixels in each picture.

## sorter-overview

- Whole frame (differs from *The setting*): the floor and background are the dark blue-grey view,
  not the default pale warm-grey concrete with pale-yellow lane markings and a pale sky-grey
  background. No lane markings anywhere.
- Top, y 30 to 110 (10, the setting): the floor plane ends at a visible far edge, with the
  background showing beyond it.
- Readout, upper left (differs from *Two views*): neither the readout nor the controls say whether
  this is the status or the realistic view.
- The green box on CONV_01 and the two white boxes at the right end (8, broken outline): the
  emitter and the removers are wire boxes, not a chute or hopper outline.
- The green wire box (4, a status colour on a non-status): status green on an emitter's frame.
- Pusher cylinder, centre right (palette; 1, floating): near-white, not a palette grey; it hangs
  beside the belt with no stand to the floor.
- Cartons (detail, parts): no tape strip or label (too small to be sure here; clear in
  sorter-eye).
- Where CONV_02 meets CONV_01, about x 700, y 390 (2, seam, tentative): the second belt's end
  appears to run into the side of the first.

## sorter-labels

- Upper left (6, clutter; 5, unreadable text): the EMT_01 and CONV_01 plates stack almost on each
  other and cover the emitter they name.
- Centre (6): the CONV_02 plate sits over the carton; the CYL_01 plate covers the pusher plate.
- Right (6): the REM_02 plate overlaps the remover's wire box and the belt's end.
- The setting and wire-box defects of sorter-overview repeat.

## sorter-pusher

- Floor, top half (9, lighting): horizontal stripes and banding (acne or moire).
- Pusher plate, centre (3, flat face; palette): its front face one flat pale grey, close to status
  grey `#9CA3AF`, with a small dark speckle in its middle (x 577, y 506).
- Cylinder body and tie rods (palette): white or near-white with a strong sheen, not mid grey
  `#6B7280`.
- The whole pusher (1, floating): held above the floor with no stand or legs; its shadow
  (x 220, y 490) lies far away on the floor.
- Carton, bottom (3; detail): its top one flat tan, no tape strip.
- Upper-left edge: a dark object cut off by the frame (cannot judge).

## sorter-eye

- Centre (2, seam): the photo-eye beam is drawn across the carton's front face, through a solid
  body.
- The same beam (4, status colour): grey while the carton is in it, where look.md asks for status
  colour while the eye sees something.
- Bottom centre (2): the near rail's sensor housing and bracket overlap the carton's lower right
  corner, reading as sunk into the box.
- Reflector on the far rail, x 685, y 255 (1, floating): above the rail with no visible bracket.
- Upper left (8; 4): the emitter a translucent green wire box.
- Carton (detail): no tape strip or label on any face.
- Floor (9): horizontal banding.
- Right (palette): the pusher cylinder white again, the plate pale grey.

## color-arm

- Colour sensor, upper centre (1, floating): the body and lens hang above the belt with no
  bracket on the rail.
- Its beam (detail, sensors; 4): a wide solid green wedge, not a thin line, the same green as the
  running belt, so it cannot be told from the belt; the slats are cut where it covers them
  (x 500 to 570).
- Red carton, left (4, possible): its red is very close to status red `#EF4444`; its front face
  nearly one flat tone.
- Carton (detail): no tape or label.
- Bottom left, x 150 to 450, y 650 to 720 (2, tentative): a grey frame or rail piece crosses over
  the belt surface.
- Floor (9): horizontal banding.

## tank-pid

- Upper left (1, floating): the inlet funnel, green cylinder, pipe and valve hang in mid-air at
  tank-top height with nothing under them; their shadow lies far to the left.
- The pipe into the tank's top (2): it ends inside the open top with no nozzle or flange.
- Tank shell (8): a thin outline (a rim ellipse and a few vertical lines), no top, no nozzles.
- Small grey bulb on the tank's right, x 625, y 293 (1; 2): beside the shell without touching it.
- Lower-right drain (1): the funnel and green cylinder above the floor on nothing.
- Green markers top left and lower right (4, possible): running green while the readout says
  "running: none".
- Top-right corner (10): the floor ends at a visible edge.
- Upper floor (9): stripes.

## transfer-mix

- Left tank, upper right (2): the pipe starts inside the tank near its top and passes out through
  the shell, with no nozzle.
- Right tank (2): the inlet pipe enters at the rim with no nozzle.
- Right tank (1): the green agitator motor on a thin plate above the open top, nothing visibly
  holding it.
- Grey bulb instruments at x 383, y 232 (inside the left tank), 587/330, 718/345 and 888/350
  (1; 2): no mounting; the first inside the left tank's shell.
- Both shells (8): outlines only, no nozzles.
- Pump, x 507, y 337 (8): reads as a green disc, no visible casing and motor.
- Lower-right drain (1): funnel and green cylinder above the floor.
- Top, y 135 to 200 (10): the floor's far edge visible.
- Flange and nozzle detail otherwise too small to judge.

## hx-loop

- Upper tank (2): a long diagonal pipe from the centre of the tank's top down through its interior
  and the liquid.
- Upper tank (palette): a cyan or teal ring inside it, outside the palette.
- Right end of the lower tank's top pipe, x 845, y 395 (2; 1): the pipe ends in mid-air.
- Both tanks (9): no visible shadow on the floor while the pipes nearby cast one.
- Both tanks (8): no legs or skirt, thin outline shells, no nozzles.
- Heat exchanger, centre (3): its large front face one flat grey.
- Grey bulb at x 617, y 380 (1).
- Left inlet, green cylinder and funnel (1): above the floor on nothing.
- Top (10): the floor's edge visible.

## air-coil

- The whole duct run (1): ducts, coil, fan and round duct raised with no hangers or supports; their
  shadows fall well below.
- Rectangular ducts (palette; 3; 4, possible): very light grey to off-white, lighter than any
  palette neutral and close to status grey; top and side faces nearly the same flat tone, most
  visibly on the vertical duct at lower right.
- Tee joint, x 975 to 1025, y 425 to 470 (2): a lighter rectangular patch of overlapping or
  z-fighting pieces.
- Right end, x 1240 (2): a diagonal seam line.
- Where the round duct meets the rectangular one, x 815 (2): it runs straight into the flat face
  with no transition or flange.
- Fan, centre (4, possible; 7, possible): a large solid green disc dominates the picture while the
  readout says "running: none".
- Tank, upper left (2): the pipe from its top runs diagonally down through its interior; a teal
  ring inside it (palette); no legs and an outline shell (8).
- Grey bulbs at x 772, y 383 and x 918, y 405 (1): hovering above the duct.
- Floor, upper part (9): banding.

## silo

- Top centre (8; 9): the upper silo shell an almost invisible translucent column that reads like
  a beam of light, not a solid shell.
- Bucket elevator, x 530 to 565 (8): a bare stack of beige boxes, no casing, running out of the
  top of the frame.
- Screw feeder, left (8): no casing; its beige flights read as a row of cartons.
- Back of the scene, y 240 to 325 (10): the floor ends at a hard horizontal edge and the silo and
  elevator rise past it, so the horizon cuts through the plant.
- Weigh hopper, right (1; 8): a thin ellipse ring hangs above the hopper, joined to nothing.
- Feeder from the silo to the weigh hopper (1): spans in mid-air with no support at the hopper end.
- Bin tops (3): both one flat tone.
- Below the hopper, x 800 to 830, y 570 to 600 (3): a pale white shape with little shading.
- Green motors at four points (4, possible): running green while the readout says "running: none".
- Readout (5): "draw calls 211" overlaps the elevator column.

## carton-curve

- The curve, x 440 to 600, y 440 to 520 (2): its sections do not join smoothly; grey triangular
  wedges stick out at the joints (about x 465 and x 575).
- Under the curve and under the incline, x 1030 to 1150 (6): neighbouring sections' legs overlap
  into a forest of doubled legs.
- The green wire box on the first carton (8; 4): the emitter a wire box.
- Remover, upper right (8): a wire box.
- Control panel, left (3; palette): its front face a flat light grey close to status grey.
- Stack-light pole (1; 2): stands apart from the panel and leans away; the lamps too small to
  judge whether the unlit ones are dark glass; red, amber and green all look coloured.
- Device on rods, upper right (palette): near-white.
- Cartons (detail): no tape and no label.
- Top, y 90 to 120 (10): the floor edge visible.

## carton-plan

- Top centre (5; 6): the readout's "running:" line overlaps the top end of the conveyor and the
  remover outline.
- Grid lines at y 606 and x 533 (10; 6): two brighter grid or axis lines across the plant, one
  along the lower conveyor's edge.
- The curve, x 670 to 715, y 570 to 620 (2): wedge-shaped gaps between its segments.
- Remover (8): an empty grey square outline.
- Device on rods, x 645, y 155 (palette): white.
- Below the bottom conveyor, x 589 to 645, y 657 (8): the stack light and panel a grey square and
  a thin line.
- Readout (two views): it does not say status or realistic.

## Recurring across most pictures

1. The dark view instead of the default light concrete floor with lane markings and a sky-grey
   background (all twelve).
2. The floor ends at a visible far edge; in the silo the horizon cuts through the plant.
3. Horizontal stripes or banding on the floor in the close shots.
4. Emitters and removers as wire boxes, the emitters' frames in status green.
5. Tank shells as outlines with no nozzles; pipes entering open tops or passing through the tank
   and its liquid.
6. Floating bodies: small instruments, inlet and drain funnels, the pusher, the colour sensor,
   ducts with no supports, the silo's feeder.
7. Off-palette light colours: white cylinders, near-white ducts, pale-grey plates and panels close
   to status grey with flat faces; teal rings in the tanks.
8. Status green on markers, fans and motors while the readout says "running: none" (it may be
   right for valves or emitters, but it cannot be told from running).
9. Cartons with no tape strip or label.
10. No picture says whether it shows the status or the realistic view.
11. Readout text over the plant (carton-plan, silo); label plates piled up (sorter-labels).
