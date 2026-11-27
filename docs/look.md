# The look

How the plant should look in the viewer (PLAN 4.15). This page is written so that someone who
has never seen the code can hold a screenshot against it and say what is wrong. A blind reviewer
does exactly that: given only this page and the pictures `tools/look_shots.py` takes, it lists
what it finds, and each finding is fixed or answered (PLAN §9 rule 4).

OpenFactory is a training and demo tool. Nothing in how it looks makes it a safety-rated
simulation.

## The setting

- **A factory floor.** The default is a light, matt concrete floor in a pale warm grey
  (`#C8C4BD` as it renders, at every quality level), with painted lane markings: thin
  pale-yellow lines along the walkways and around the plant's footprint. The plant stands on
  it. A faint grid may show the metres. A dark view (a dark blue-grey floor and background, the
  look before PLAN 4.15a) stays as an option, chosen in the viewer.
- **The background** behind the plant is light and plain in the default: a pale sky-grey
  (`#DDE3E8`) that fades to a slightly darker horizon (`#BFC6CD`) where it meets the floor, with
  no visible edge to the floor plane: the floor itself fades into the horizon's colour well
  before the camera's reach ends. In the dark view it is the dark blue-grey `#1F2A36`.
- **Which view a picture shows.** The setting (light or dark) is the viewer's, chosen with its
  `setting` control and remembered by the browser, or given as `?setting=` for one page; it is
  never in the scene file. `tools/look_shots.py` names it in each picture's file, with the belt
  view: `sorter-overview.light-status.png`.
- **Scale.** Everything is drawn at its real size in metres. A person-sized reference (a door, a
  handrail at 1.1 m) looks right beside the equipment.
- **Nothing floats.** Every body stands on the floor, on legs, on a stand, on another body or on
  the belt it belongs to. A tank or conveyor raised above the floor shows the legs that hold it.

## The light

- **One sun**, high and to one side, slightly warm, casting soft shadows on the floor at the
  higher quality levels. Shadows fall the same way for every object.
- **Fill light** from the sky and the surroundings, so no face of a body is black: a face turned
  away from the sun is darker, never a flat silhouette.
- Metal looks like metal (a soft sheen, faint reflections), painted steel like paint, rubber and
  cardboard matt. No surface glows except a status colour, a lamp or a screen.
- At the lowest quality level shadows and reflections may be missing; the colours and the shapes
  are the same.

## The palette

Equipment wears **neutral colours**; colour is kept for status (ISA-101). The neutrals:

| Use | Colour |
|---|---|
| Frames, rails, legs, housings | Dark grey `#4B5563` |
| Bodies, rollers, pipes, cylinders | Mid grey `#6B7280` |
| Belt marks (status view), dark parts | Charcoal `#374151` |
| Belt rubber (realistic view) | Grey-black `#25282C`, its marks `#4B5563` |
| Cartons | Cardboard brown `#A78B6A`, a darker `#8C7356` on its tape and edges |
| Liquids | A muted blue `#4A6FA5`, seen through a tank's clear shell |
| Scenery bodies | Their own colour, never a status colour |
| Surroundings | Structural steel blue-grey `#5F6B78`, cabinets `#7A8794`, motors `#4F5D6B`, wall cladding warm grey `#B0A58F` on a concrete kerb |

The **ISA-101 status colours** never move. They are drawn at their exact hex, unlit (light and
shadow do not change them), on the surface that shows the status:

| Status | Colour | Where it shows |
|---|---|---|
| Running, open, on | Green `#22C55E` | A running belt (status view), a belt's drive lamp (realistic view), a running motor, pump, fan or feeder, a supply or drain end while liquid passes it, a pusher's plate while it extends, an open valve's handle, a lit green lamp |
| Stopped, closed, off, normal | Grey `#9CA3AF` | The same surfaces when stopped (a plate or blade at rest is painted steel, not status grey) |
| Alarm, abnormal | Yellow `#FACC15` | A fault, an overflow, a lifted relief valve, a no-read, a dp switch |
| High alarm | Red `#EF4444` | A tripped drive, a lit red lamp |
| Selection, highlight | Blue `#60A5FA` | What the user picked |

The readout's `running:` line names every machine whose status shows running (belts, pumps,
fans, motors, feeders, heaters) and, after `flowing:`, every supply or drain end liquid is
passing, so a green surface always has its name there.

A lamp that is off is dark glass of its colour (a fifth of its lit brightness), never a status
colour. Text is near-white `#E5E7EB` on a dark translucent plate, readable over any background.

## Two views: status and realistic

- **Status** (the default) is today's: a running belt's whole surface is status green, a stopped
  one status grey. A trainee sees at a glance what runs. Its colours never change. The belt's
  motion shows as short charcoal marks along its two edges that travel at the belt's speed and
  stand still when it stops; the middle of the belt is never crossed by a mark, so it is always
  exactly its status colour.
- **Realistic** shows a belt as a belt: dark grey-black matt rubber with lighter marks across it
  that travel at the belt's speed. Its status shows on a small lamp on the drive's terminal box at
  the discharge end and on a bar at the left of its label, in the exact status colours; the belt
  itself never shows a status colour. A roller conveyor's rollers are lit metal. Every other status
  surface (lamps, handles, beams, alarm marks) is the same in both views.

The choice is the viewer's, kept as the setting is: `?belts=status` or `?belts=realistic` for one
page, else the `belts` control's last choice in this browser, else status. A screenshot names which
view it shows (`sorter-overview.light-realistic.png`), and so does the readout's last line
(`view: light, realistic`).

## Detail by kind of body

How much detail each kind of body carries, close up. Far from the camera, and at the lowest
quality level, fine detail may drop away; the outline and the status surface stay.

| Kind | Close up it shows |
|---|---|
| Conveyors | Side rails, end drums, legs with feet and a cross brace; guard rails along both sides on short posts, broken wherever a device acts on that side (a pusher, an arm, an eye, a hopper, a joining belt); a gearbox on the frame at the discharge end with its motor, fan cowl and terminal box (one per curve); the belt or rollers moving visibly when running |
| Parts (cartons) | A box with a tape strip along the top and a short way down both ends (the darker cardboard tone), and an off-white label on one side showing the part's code, if it has one, in dark figures; coloured parts in their colour, with tape and label |
| Sensors | A body with a lens; a photo eye's two heads each on a post with a tab to the side rail of the belt its beam crosses (or on a post to the floor); a sensor that looks down hangs from an arm on a post standing on the rail beside the belt; a beam drawn thin, in its status colour while it sees something |
| Actuators (pushers, stoppers, arms) | A mid-grey cylinder body with its rod; a pusher's cylinder bolted to a rail on two posts to the floor, a stopper's actuator to a cross plate between the conveyor's rails; the plate or blade at the rod's end in painted steel, status green only while it extends or is raised, never status grey |
| Emitters and removers | An emitter: a sheet-steel hopper with a flared mouth just above where parts appear, on four legs standing outside the belt's rails. A remover: a discharge chute sloping down away from the belt that feeds it, with low side walls, on legs. Neither wears a status colour |
| Tanks | A shell you can see the liquid through, legs or a skirt to the floor, nozzles where pipes join |
| Pumps, valves, filters | A casing at the line, its motor or actuator, joined to the pipes without a gap |
| Pipes and ducts | Round or rectangular, continuous through bends, meeting each body at a flange or nozzle |
| Bulk equipment | Bins with cones and legs, casings round feeders and elevators |
| Panels and stations | A box or pedestal with its buttons, lamps or display on one face |
| Surroundings (scenery with a `shape`) | Columns and beams as H and I sections on base plates; a platform's grated deck, legs, a handrail at 1.1 m with a mid rail, a stair with treads and stringers to the floor; a wall panel's ribs and kerb; a pipe rack's frames, beams and pipes; a cabinet's plinth, door seam and handles; a motor's body, fan cowl, shaft, feet and terminal box; a building's columns, eaves and roof beams standing on its outline, open above so the plant shows |

## What counts as a defect

A reviewer lists each of these it sees, with where in which picture.

1. **Floating.** A body, a part or a label hangs in the air with nothing under it, or a body sits
   below the floor.
2. **A seam or gap.** Two pieces that should meet do not (a pipe short of its nozzle, a rail short
   of its belt), or one passes through another (a pipe through a tank wall, a part sunk into a
   belt).
3. **A flat face.** A face drawn as one flat unlit colour where light should shade it, or a black
   silhouette where fill light should show it.
4. **A status colour that changed.** A green, grey, yellow, red or blue status surface that is
   darker, lighter or tinted (by light, shadow, fog or tone), or a status colour used on
   something that is not a status.
5. **Unreadable text.** A label, readout or panel text too small to read at the picture's size,
   cut off, overlapping another, or low in contrast.
6. **Clutter.** Labels piled on one another so the plant cannot be seen, or a panel covering the
   equipment it describes.
7. **Wrong scale.** A body much too large or small beside what it works with (a sensor bigger than
   the belt, a valve bigger than its tank).
8. **A broken outline.** A body that reads as a plain box or a wire frame where the table above
   asks for its shape.
9. **Lighting faults.** Shadows that disagree in direction, stripes or speckles in shadows
   (acne), a shadow cut off in a straight line, light leaking through a solid body.
10. **The setting.** A floor that ends at a visible edge, a background seam, a horizon that cuts
    through the plant, or the wrong view's background.

A defect is about the picture, not the simulation: a part in the wrong place because the program
sent it there is not a look defect.
