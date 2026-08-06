# Cycloidal Drive Generator for Fusion

This version generates a dual-disc cycloidal gearbox prepared for bearings
created with the supplied Onshape FeatureScript. It deliberately does not try
to construct the bearing races or cage in Fusion.

Run `cycloidal_generator-master.py` from Fusion's **Scripts and
Add-Ins** dialog. The command keeps its dialog open, waits 1.25 seconds after
typing stops, previews the assembly, and remembers the last successful values.

## Onshape bearing workflow

Enable **Prepare Onshape bearing interfaces**. Fusion then creates:

- a hollow input sleeve with two opposite eccentric inner-race merge lands;
- two thin outer-race merge shells, each in a component whose local origin is
  exactly the required bearing centre and bottom face;
- cycloidal-disc bores sized for the calculated bearing outside diameter plus
  the FDM running clearance;
- an **ONSHAPE INPUTS** component in the Fusion browser containing the critical
  dimensions in its component names.

The preview status and the message shown after pressing OK provide all Onshape
values:

- `diameter` - ball pitch-circle diameter;
- `outer_diameter`;
- `width`;
- `balls_count`;
- `balls_diameter`;
- `margin`;
- `slot_width`;
- `slot_offset`;
- finished inner-bore target;
- both Fusion placement coordinates.

The supplied FeatureScript does not expose its final inner bore as a
configuration input. After importing the Onshape bearing, cut its inner race to
the reported **FINISHED INNER BORE TARGET**.

Align each imported bearing's cylindrical axis and bottom face to the matching
component origin, combine its inner race with the input-sleeve merge land, and
combine its outer race with the thin outer merge shell.

## Automatic sizing

The bearing envelope accounts for ball diameter, Onshape margin, requested race
wall, shaft diameter, shaft clearance, and eccentricity. It respects the
FeatureScript's 40 mm minimum ball-pitch diameter and 50 mm minimum outside
diameter. The outside-to-inside diameter difference is never allowed below
9 mm.

With the standard 28 mm motor, 5.95 mm balls, and current X1 Carbon preset, the
default result is:

- finished inner bore: 29.871 mm;
- Onshape `diameter`: 42.221 mm;
- outside diameter: 54.571 mm;
- width: 10.000 mm.

These numbers update when any gearbox parameter changes.

## FDM defaults

With **Advanced tolerance settings** hidden, the generator uses:

- 0.15 mm radial shaft-bore clearance;
- 0.20 mm bearing-to-disc radial clearance;
- 0.20 mm output-hole radial clearance;
- 0.20 mm Onshape bearing margin;
- 1.00 mm cage slot width;
- 2.00 mm cage slot offset;
- 1.00 mm solid overlap at each Fusion combine interface.

## Generated gearbox

The result also includes two phase-balanced cycloidal discs, fixed ring pins,
output-carrier rollers, the hollow eccentric input sleeve, and named components
for both Onshape bearing locations.

Each output-hole radius remains:

`output roller radius + eccentricity + radial clearance`

The second eccentric station is 180 degrees opposite the first. The second disc
is rotated by half a lobe pitch while its output-hole pattern is clocked back so
both discs share one output carrier.

## Files

- `cycloidal_generator-master.py` - folder-matched Fusion entry point.
- `interactiveCycloidal/cycloidal.py` - dialog and Fusion construction.
- `interactiveCycloidal/geometry.py` - cycloidal sizing and validation.
- `interactiveCycloidal/bearing_interface.py` - Onshape bearing envelope,
  inputs, placement, and merge-interface sizing.
- `tests/` - pure-Python regression tests.

The original project license remains in `LICENSE.md`.