# Cycloidal Drive Assembly Generator for Fusion

This modernized version of `mawildoer/cycloidal_generator` creates either a
complete dual-disc cycloidal-drive reference assembly or the configurable
three-part bearing reconstructed from the supplied Onshape FeatureScript.

Run `cycloidal_generator.py` from Fusion's **Scripts and Add-Ins** dialog. The
command keeps its dialog open while showing a debounced live preview and stores
the last successful configuration.

## Simple controls and FDM preset

The default dialog exposes only the dimensions that define the mechanism:
gearbox/disc dimensions, shaft size, roller layout, bearing ball diameter, and
ball count. Enable **Advanced tolerance settings** only when you need to tune
fits.

With that box off, the generator forces its high-quality FDM preset even if an
older saved configuration contains different hidden values. The preset uses:

- 0.15 mm radial shaft-bore clearance;
- 0.20 mm cam, output-hole, and ball-to-race radial clearance;
- 0.25 mm cage-to-ball clearance;
- 0.30 mm cage-to-race clearance.

These values are practical starting points for a well-calibrated Bambu X1
Carbon, not a substitute for a small fit coupon in the final material and print
orientation.

## Bearing geometry

The bearing generator now follows the supplied FeatureScript's dimensional
meaning and topology:

- **Ball pitch diameter** is the diameter of the circle through the ball
  centres. It is not the bore diameter.
- Both circular race grooves are centred on that pitch circle.
- The groove radius is `ball radius + ball-to-race clearance`.
- Each circular contact arc changes into the straight race wall through the
  same 45-degree tangent used by the FeatureScript.
- The result contains exactly three printable components: inner race, outer
  race, and a separator cage with spherical pockets plus two repeated loading
  relief slots at every ball position.
- It intentionally does not create ball solids. Install real balls of the
  requested diameter in the printed races and cage.

Turn on **Generate standalone bearing only** to hide the gearbox controls and
show bore diameter, ball pitch diameter, outside diameter, and width.

With **Use integrated eccentric bearings** enabled in gearbox mode, the two
inner raceways are fused into the input sleeve at opposite eccentric offsets.
Each matching outer race is also the cam that drives one cycloidal disc. Axial
shoulders retain the disc/race components and the two separator cages are
created as separate printable parts.

## Cycloidal assembly

Gearbox mode creates:

- two cycloidal discs on opposite eccentric journals;
- correctly phase-clocked profiles and output holes;
- a hollow input sleeve with two offset inner bearing raceways;
- two outer-race eccentric cams with axial retaining shoulders;
- two patterned separator cages with paired relief slots;
- fixed ring pins and output-carrier rollers;
- separate, clearly named Fusion components for continued mechanical design.

The default shaft diameter is 28 mm. If that shaft, 5.95 mm balls, and the
requested output layout cannot fit inside the disc, the preview status reports
the conflicting dimension instead of generating intersecting solids.

## Output-hole relationship

Each output-hole radius is calculated as:

`output roller radius + eccentricity + radial clearance`

The output rollers belong on a rotating output flange or carrier; they are not
stationary housing screws.

## Two-disc phasing

The second cam journal is 180 degrees opposite the first. The second disc is
rotated by `-180 degrees / (ring pin count - 1)`, while its output-hole pattern
is clocked back by the opposite amount so both discs share one output carrier.

## Files

- `cycloidal_generator.py` - Fusion entry point.
- `interactiveCycloidal/cycloidal.py` - command definition and assembly builder.
- `interactiveCycloidal/geometry.py` - cycloidal equations and validation.
- `interactiveCycloidal/bearing_geometry.py` - FeatureScript-style bearing sizing.
- `interactiveCycloidal/bearing.py` - Fusion bearing B-Rep construction.
- `tests/` - pure-Python geometry regression tests.
- `README_original.md` and `*_legacy.py` - original implementation retained for reference.

The original project license remains in `LICENSE.md`.