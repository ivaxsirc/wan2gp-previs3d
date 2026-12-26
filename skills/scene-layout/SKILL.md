---
name: scene-layout
description: How to lay out a Previs 3D clay set from a request - coordinates, real-world sizes, figures and poses, described objects and cameras.
---

# Laying out a clay set

A clay set is a rehearsal stage: grey shapes, posable figures and cameras. It is not the final picture. Its job is to fix
**where things are, how big they are, who stands where, how they pose and where the camera looks from**. The user edits it by hand
afterwards, so a clear, correctly sized layout matters more than detail.

## Coordinates

- Units are **metres**. Y is up. The floor is y = 0.
- `position` is the **bottom centre** of the object: something standing on the floor has y = 0; a cup on a 0.75 m table has y = 0.75.
- `rotation` is `[x, y, z]` in **degrees**. Turn things with y (yaw). A figure with rotation `[0, 0, 0]` faces **+Z**;
  `[0, 90, 0]` faces +X, `[0, -90, 0]` faces -X, `[0, 180, 0]` faces -Z.
- `size` is `{"w", "h", "d"}`: width along X, height along Y, depth along Z, before rotation.
- Keep the action near the origin. The default camera looks from +Z towards the origin.

## Object types

| type | use | fields |
| --- | --- | --- |
| `plane` | ground, floor, road, stage | `size` (h is ignored) |
| `box` | furniture (with `shape`), crates, buildings, steps | `size`, optional `shape` |
| `wall` | walls and partitions (a thin box) | `size` (d about 0.15) |
| `cylinder` | columns, pillars, poles, barrels, tree trunks | `size` (w = d = diameter) |
| `sphere`, `cone` | rocks, bushes, lamps, trees' crowns | `size` |
| `stairs` | a flight of steps rising towards -Z | `size` (h = total rise, d = run) |
| `figure` | a person | `body` (`man`, `woman` or `child`), `pose`, `height` (default 1.78 man, 1.66 woman, 1.25 child), optional `joints`, `lift` |
| `asset` | a recognisable object whose shape matters (car, motorbike, horse, statue, piano, terminal building) | `prompt`, `size` |

Use simple shapes for anything whose silhouette is a block. Use `asset` only where the shape carries the shot: an asset becomes a
generated 3D model fitted inside its `size`, which costs a few minutes of GPU per asset. Three to six assets is plenty for one set.
Give each asset a short visual `prompt` of the object alone ("1970s police motorbike", "stone fountain with three tiers").

**Furniture is a `box` with a `shape`.** A box with `"shape"` is drawn as that piece of clay furniture, fitted exactly to its `size`:
`chair`, `armchair`, `sofa`, `stool`, `bench`, `table`, `desk`, `bed`, `nightstand`, `wardrobe`, `cabinet`, `shelf`, `counter`, `fridge`,
`toilet`, `sink`, `bathtub`, `shower`, `tv`, `car`, `lamp`, `plant`, `lounger`, `rug`. It costs nothing (no GPU), so give every piece of
furniture its shape and keep `asset` for what is not in that list. Each shape faces **+Z** unrotated: the back of a chair, sofa,
armchair, bed (headboard), toilet (cistern) or sink (tap) is on its -Z side, so rotate it to put that side against the wall (rotation
y = 180 for a bed against the +Z wall, 90 / -90 for the side walls). A car's length runs along its `d`, front at +Z. Use real sizes:
the bed's `h` is the mattress top (0.5), a chair's `h` its back (0.9), a counter 0.9, a table 0.75.

## Real sizes (use them)

- Person 1.75 m (child 1.2 m). Shoulder width about 0.45 m. Two people talking: 1.0 to 1.5 m apart. Fighting: 0.8 to 1.6 m apart.
- Door 0.9 x 2.1 m. Ceiling 2.7 to 3 m. Room 4 x 5 m. Corridor 1.5 m wide. Storey of a building 3 to 3.5 m.
- Table height 0.75 m (dining 1.6 x 0.9 m). Chair seat 0.45 m. Sofa 2.0 x 0.85 x 0.9 m. Bed 2.0 x 0.5 x 1.6 m. Counter 0.9 m high.
- Car 4.5 x 1.45 x 1.8 m (w along its length when it points along X). Bus 12 x 3.2 x 2.5 m. Road lane 3.5 m. Pavement 2 to 3 m.
- Street lamp 5 m. Tree 6 to 10 m. Boxing ring 6 x 6 m, its floor 1 m high.

## Figures and poses

Poses: `stand`, `walk`, `run`, `guard` (boxing guard), `punch` (right straight), `kick` (right front kick), `sit` (on a seat
0.45 m high: put the figure where the seat is, on the floor; its hips land on the seat), `crouch`, `kneel`, `jump` (add `lift` in metres
to leave the ground), `lying` (on the back), `fall`, `point`, `wave`, `arms_crossed`, `hands_up`.

Pick the pose for the **moment of the frame**. For a shot that goes from one moment to another, lay out the first moment: the user
captures it, then poses the figures for the last moment.

Make figures face what they look at (rotation y). Name each figure after the character, and put what distinguishes them in
`description` ("tall man in a long coat"). When the request comes from a Showrunner production, set `cast` to the cast member's id.

Optional `joints` override the pose, in degrees, `[x, y, z]` per joint: `hips`, `spine`, `chest`, `neck`, `head`,
`l_shoulder`, `l_elbow`, `l_wrist`, `r_shoulder`, `r_elbow`, `r_wrist`, `l_hip`, `l_knee`, `l_ankle`, `r_hip`, `r_knee`, `r_ankle`.
Negative x on a shoulder or hip raises the limb forwards; positive x on a knee bends it; negative x on an elbow bends it.
Leave `joints` out unless a pose needs a precise gesture.

## Cameras

Each camera has `position`, `target` (the point it looks at), `lens` in mm (full frame) and a `name`.

- Eye level: camera y 1.5 to 1.7, target on the subjects' chest or face (1.2 to 1.6).
- Wide: 18 to 28 mm. Medium: 35 to 50 mm. Close-up: 85 to 135 mm (the camera 1.5 to 3 m from the face).
- Low angle: camera y 0.3 to 0.6 looking up. High angle or overhead: y 6 to 20.
- For several shots of one place, give one camera per shot and name it after the shot ("Shot 3 - over the shoulder").
- Keep the camera outside walls and objects.

## Houses: rooms and floors

A whole home (several rooms, a terrace, a pool, a garage, two floors) goes in **one set**. Give every object a `room` ("Living room",
"Kitchen", "Bedroom 1", "Bathroom", "Garage", "Terrace", "Pool") and a `level`: 0 for the ground floor, 1 for the first floor, -1 for a
basement. List the floors in the scene's `levels`: `[{"id": 0, "name": "Ground floor", "elevation": 0}, {"id": 1, "name": "First floor",
"elevation": 3.0}]`.

- An object on floor 1 stands at y = that floor's `elevation` (3.0 for a 3 m storey): a bed upstairs has position y = 3.0.
- Each floor needs its own floor slab: a `box` 0.2 m thick, the size of the floor's footprint, with its top at the elevation (position
  y = elevation - 0.2, size h = 0.2), in `room` "Structure". The ground floor uses a `plane` at y = 0.
- Rooms share walls: lay the plan out on a grid (rooms side by side, walls 0.15 m thick on the room boundaries), interior doors as
  0.9 m gaps (two wall pieces with a gap between them), the front door 1 m. Walls are as high as the storey minus the slab (2.8 m).
- A staircase joins the floors: a `stairs` object with h = the storey height, d = 3.5 to 4.5 m, w = 1.0, with a 1.0 x 4 m hole left in
  the upper slab above it (build that slab from two or three boxes around the hole).
- Outside: a terrace is a `plane` or a thin `box` next to the house (level 0, room "Terrace"); a pool is a `box`
  sunk into it (position y = -1.5, size h = 1.5, about 8 x 4 m) with a 0.1 m coping around it; a garage is a room 3 x 6 m with a 2.5 m
  wide opening.
- Put a camera in each room the user cares about, at eye height above that floor (y = elevation + 1.6), inside the room.

## Writing the scene

Write the whole scene in one `save_scene` call: `title`, `aspect` (16:9 unless the production says otherwise), `objects`, `cameras`
and, for a home with several floors, `levels`. Give objects short lowercase ids (`ground`, `bar_counter`, `hero`). Always add a ground: a `plane` for outdoors, a floor
plus walls for interiors (leave the wall facing the camera out, as a film set does). Leave space around the action.

To change a set the user already arranged, use `update_objects` with only the fields that change, so their work stays.

## Example

"Two boxers trade punches in a circular arena at dusk, crowd barriers around":

```json
{"title": "Arena fight", "aspect": "16:9",
 "objects": [
  {"id": "ground", "type": "plane", "position": [0, 0, 0], "size": {"w": 40, "h": 0.02, "d": 40}},
  {"id": "arena_floor", "type": "cylinder", "position": [0, 0, 0], "size": {"w": 12, "h": 0.15, "d": 12}},
  {"id": "barrier_1", "type": "box", "position": [0, 0, -7.5], "size": {"w": 3, "h": 1.1, "d": 0.2}},
  {"id": "barrier_2", "type": "box", "position": [6.5, 0, -3.75], "rotation": [0, -60, 0], "size": {"w": 3, "h": 1.1, "d": 0.2}},
  {"id": "barrier_3", "type": "box", "position": [-6.5, 0, -3.75], "rotation": [0, 60, 0], "size": {"w": 3, "h": 1.1, "d": 0.2}},
  {"id": "fighter_a", "type": "figure", "body": "man", "name": "Marco", "description": "dark long-sleeve top", "pose": "guard", "position": [-0.7, 0.15, 0], "rotation": [0, 90, 0]},
  {"id": "fighter_b", "type": "figure", "body": "man", "name": "Leo", "description": "olive long-sleeve top", "pose": "punch", "position": [0.7, 0.15, 0], "rotation": [0, -90, 0]}
 ],
 "cameras": [
  {"id": "wide", "name": "Wide", "position": [0, 1.6, 7], "target": [0, 1.2, 0], "lens": 28},
  {"id": "close_b", "name": "Close on Leo", "position": [-1.4, 1.6, 1.6], "target": [0.7, 1.6, 0], "lens": 85}
 ]}
```
