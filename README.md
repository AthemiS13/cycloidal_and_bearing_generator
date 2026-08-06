# Cycloidal Drive Assembly Generator for Fusion

This updated version of `mawildoer/cycloidal_generator` creates a complete
reference assembly instead of only a single cycloidal outline.

Run `cycloidal_generator.py` from Fusion's **Scripts and Add-Ins** dialog. It
opens one parameter dialog and creates:

- two cycloidal discs on opposite eccentric journals;
- correctly phase-clocked profiles and output holes;
- a hollow input sleeve with two offset inner bearing raceways;
- two outer-race eccentric cams with axial disc-retaining shoulders;
- two split ball cages and reference models of the real bearing balls;
- fixed ring pins and output-carrier rollers;
- output holes automatically sized as roller radius + eccentricity + clearance;
- separate, clearly named Fusion components for continued mechanical design.

The default shaft diameter is 28 mm. Shaft, cam, disc, and output-hole
clearances are separate inputs so the model can be adapted to machining,
bearings, bushings, or 3D printing.

## Bearing modes

"Generate standalone bearing only" switches the command from the gearbox to a
general deep-groove ball-bearing generator. It creates separate inner-race,
outer-race, split-cage, and reference-ball components from the requested bore,
outside diameter, width, ball diameter, ball count, and clearances.

With "Integrate two eccentric ball bearings into the gearbox" enabled, the two
inner raceways are fused into the hollow input sleeve at +eccentricity and
-eccentricity. Each matching outer race is the eccentric cam that drives one
cycloidal disc. The raceways therefore remain concentric within each bearing;
centering an inner race on the main shaft while offsetting only its outer race
would be mechanically impossible.

The default bearing ball diameter is 5.95 mm. The generator expands the cam
bore around those balls and validates the remaining disc material, output-hole
clearance, ball spacing, cage relief, axial race walls, and center-shoulder
clearance. Some small gearbox configurations cannot physically contain a
28 mm shaft, 5.95 mm balls, and the output rollers simultaneously. In that case
the preview status reports the required dimensional change instead of creating
intersecting solids.

The modeled ball bodies are references for assembly checks. Use the real balls;
do not print those bodies.

## Output-hole relationship

Each output-hole radius is calculated as:

`output roller radius + eccentricity + radial clearance`

Equivalently, the hole diameter is the roller diameter plus twice the
eccentricity plus twice the radial clearance. This lets the disc complete its
eccentric orbit while transferring its slow rotation to the output rollers.

The output rollers are intentionally a separate component named
`Output rollers (attach to output carrier)`. They are torque-output pins and
should be attached to a rotating output flange or carrier in the final design;
they are not stationary housing screws.

## Two-disc phasing

The second cam journal is 180 degrees opposite the first. The second disc is
rotated by `-180 degrees / (ring pin count - 1)`, while its output-hole pattern
is clocked back by the opposite amount so both discs share one output carrier.

## Files

- `cycloidal_generator.py` - Fusion entry point.
- `interactiveCycloidal/cycloidal.py` - Fusion assembly builder.
- interactiveCycloidal/geometry.py - cycloidal equations and validation.
- interactiveCycloidal/bearing_geometry.py - bearing sizing and validation.
- interactiveCycloidal/bearing.py - Fusion bearing B-Rep construction.
- tests/ - pure-Python cycloidal and bearing regression tests.
- `README_original.md` and `*_legacy.py` - original implementation retained for reference.

The original project license remains in `LICENSE.md`.
