"""Create a complete, parametric, dual-disc cycloidal-drive assembly."""

import math
import os

import adsk.core
import adsk.fusion

from . import bearing_interface
from . import fusionUtils
from . import geometry


def run(context):
    """Show the simplified gearbox and Onshape-interface dialog."""
    config_path = os.path.join(os.path.dirname(__file__), 'last_config.json')
    parameters = fusionUtils.Parameters(config_path)

    parameters.addBoolParameter(
        'integratedBearings',
        'Prepare Onshape bearing interfaces',
        True,
    )
    parameters.addBoolParameter(
        'advancedToleranceSettings',
        'Advanced tolerance settings',
        False,
    )

    parameters.addParameter(
        'discThickness', 'mm', 'Cycloidal disc / bearing width', 1.000,
    )
    parameters.addParameter(
        'discGap', 'mm', 'Gap between the two discs', 0.100,
    )
    parameters.addParameter(
        'pinCircleRadius', 'mm', 'Ring pin-circle radius', 5.000,
    )
    parameters.addParameter(
        'ringPinCount', '', 'Number of fixed ring pins', 50,
    )
    parameters.addParameter(
        'eccentricityRatio', '', 'Eccentricity / ring-roller radius', 0.5,
    )
    parameters.addParameter(
        'shaftDiameter', 'mm', 'Motor / input shaft diameter', 2.800,
    )
    parameters.addParameter(
        'camWallThickness', 'mm', 'Bearing race minimum wall', 0.300,
    )
    parameters.addParameter(
        'outputPinCount', '', 'Number of output rollers', 6,
    )
    parameters.addParameter(
        'outputPinDiameter', 'mm', 'Output roller outside diameter', 0.600,
    )
    parameters.addParameter(
        'outputPinCircleDiameter', 'mm',
        'Output roller pitch-circle diameter', 6.500,
    )
    parameters.addParameter(
        'bearingBallDiameter', 'mm', 'Onshape bearing ball diameter', 0.595,
    )
    parameters.addParameter(
        'bearingBallCount', '', 'Onshape balls per bearing', 12,
    )

    # Hidden high-quality FDM defaults for a calibrated Bambu X1 Carbon.
    parameters.addParameter(
        'shaftRadialClearance', 'mm', 'Shaft-bore radial clearance', 0.015,
        advanced=True,
    )
    parameters.addParameter(
        'camRadialClearance', 'mm', 'Bearing-to-disc radial clearance', 0.020,
        advanced=True,
    )
    parameters.addParameter(
        'outputHoleRadialClearance', 'mm',
        'Output-hole radial clearance', 0.020, advanced=True,
    )
    parameters.addParameter(
        'bearingRaceClearance', 'mm',
        'Onshape margin', 0.020, advanced=True,
    )
    parameters.addParameter(
        'bearingCageSlotWidth', 'mm',
        'Onshape slot_width', 0.100, advanced=True,
    )
    parameters.addParameter(
        'bearingCageSlotOffset', 'mm',
        'Onshape slot_offset', 0.200, advanced=True,
    )

    fusionUtils.run(parameters, 'CycloidalDriveAssemblyV9', CreatedObject())

class CreatedObject:
    """Build the Fusion components after the command inputs are accepted."""

    def __init__(self):
        self.parameters = {}

    def build(self, app, ui):
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            raise RuntimeError('Open a Fusion Design document before running the generator.')

        # Current Fusion documents default to Part Design, which permits only
        # one component. This generator creates an assembly of several modeled
        # parts, so switch to Hybrid intent before creating any occurrences.
        # Part -> Hybrid is supported even when the document contains bodies.
        design.designIntent = adsk.fusion.DesignIntentTypes.HybridDesignIntentType
        if design.designIntent == adsk.fusion.DesignIntentTypes.PartDesignIntentType:
            raise RuntimeError(
                'Fusion could not switch this document from Part Design to Hybrid. '
                'Create a new Assembly/Hybrid design and run the script there.'
            )

        root = design.rootComponent
        assembly = root


        dimensions = geometry.derive_dimensions(self.parameters)

        thickness = self.parameters['discThickness']
        gap = self.parameters['discGap']
        radius = self.parameters['pinCircleRadius']
        pin_count = dimensions['ring_pin_count']
        roller_radius = dimensions['ring_roller_radius']
        eccentricity = dimensions['eccentricity']
        phase = dimensions['disc_phase_angle']

        # Disc 1's eccentric is +X at the reference input angle. Disc 2 is on
        # the opposite cam journal and rotates by half a lobe pitch. Its holes
        # are pre-clocked back by that amount so both discs share output pins.
        _create_disc(
            assembly, 'Cycloidal disc 1', thickness, 0.0, eccentricity, 0.0, 0.0,
            radius, roller_radius, eccentricity, pin_count,
            dimensions['disc_bore_radius'], dimensions['output_pin_count'],
            dimensions['output_circle_radius'], dimensions['output_hole_radius'],
        )
        _create_disc(
            assembly, 'Cycloidal disc 2 (balanced)', thickness, thickness + gap,
            -eccentricity, -phase, phase, radius, roller_radius, eccentricity,
            pin_count, dimensions['disc_bore_radius'], dimensions['output_pin_count'],
            dimensions['output_circle_radius'], dimensions['output_hole_radius'],
        )

        if dimensions['integrated_bearings']:
            _create_bearing_interfaces(
                assembly,
                dimensions['bearing_dimensions'],
                eccentricity,
                thickness,
                gap,
                dimensions['stack_height'],
                dimensions['shaft_bore_radius'],
                dimensions['cam_base_radius'],
            )
        else:
            _create_camshaft(
                assembly, thickness, gap, dimensions['stack_height'], eccentricity,
                dimensions['shaft_bore_radius'], dimensions['cam_base_radius'],
                dimensions['cam_outer_radius'],
            )
        _create_roller_pattern(
            assembly, 'Fixed ring pins', 'Ring pin', radius, roller_radius,
            dimensions['stack_height'], pin_count,
        )
        _create_roller_pattern(
            assembly, 'Output rollers (attach to output carrier)', 'Output roller',
            dimensions['output_circle_radius'], dimensions['output_pin_radius'],
            dimensions['stack_height'], dimensions['output_pin_count'],
        )
        if dimensions['bearing_dimensions']:
            return bearing_interface.report_text(
                dimensions['bearing_dimensions'], eccentricity, gap
            )
        return None


def _occurrence_transform(rotation, x, y, z):
    transform = adsk.core.Matrix3D.create()
    if abs(rotation) > 1e-12:
        transform.setToRotation(
            rotation,
            adsk.core.Vector3D.create(0, 0, 1),
            adsk.core.Point3D.create(0, 0, 0),
        )
    transform.translation = adsk.core.Vector3D.create(x, y, z)
    return transform


def _extrude(component, profiles, distance, operation):
    extrudes = component.features.extrudeFeatures
    extrude_input = extrudes.createInput(profiles, operation)
    extent = adsk.fusion.DistanceExtentDefinition.create(
        adsk.core.ValueInput.createByReal(distance)
    )
    extrude_input.setOneSideExtent(
        extent, adsk.fusion.ExtentDirections.PositiveExtentDirection
    )
    return extrudes.add(extrude_input)


def _offset_plane(component, distance):
    plane_input = component.constructionPlanes.createInput()
    if not plane_input.setByOffset(
        component.xYConstructionPlane, adsk.core.ValueInput.createByReal(distance)
    ):
        raise RuntimeError('Failed to define an offset construction plane.')
    return component.constructionPlanes.add(plane_input)


def _all_profiles(sketch):
    profiles = adsk.core.ObjectCollection.create()
    for index in range(sketch.profiles.count):
        profiles.add(sketch.profiles.item(index))
    return profiles


def _create_disc(
    parent, name, thickness, z_position, eccentric_x, profile_rotation, hole_clock,
    pin_circle_radius, ring_roller_radius, eccentricity, ring_pin_count,
    bore_radius, output_pin_count, output_circle_radius, output_hole_radius,
):
    occurrence = parent.occurrences.addNewComponent(
        _occurrence_transform(profile_rotation, eccentric_x, 0, z_position)
    )
    component = occurrence.component
    component.name = name

    lobe_sketch = component.sketches.add(component.xYConstructionPlane)
    points = adsk.core.ObjectCollection.create()
    for x, y in geometry.create_lobe_points(
        pin_circle_radius, ring_roller_radius, eccentricity, ring_pin_count
    ):
        points.add(adsk.core.Point3D.create(x, y, 0))

    spline = lobe_sketch.sketchCurves.sketchFittedSplines.add(points)
    lines = lobe_sketch.sketchCurves.sketchLines
    radial_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, 0, 0), spline.startSketchPoint
    )
    lines.addByTwoPoints(radial_line.startSketchPoint, spline.endSketchPoint)

    lobe_extrude = _extrude(
        component, lobe_sketch.profiles.item(0), thickness,
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    body = lobe_extrude.bodies.item(0)
    body.name = name
    lobe_sketch.isVisible = False

    entities = adsk.core.ObjectCollection.create()
    entities.add(body)
    patterns = component.features.circularPatternFeatures
    pattern_input = patterns.createInput(entities, component.zConstructionAxis)
    pattern_input.quantity = adsk.core.ValueInput.createByReal(ring_pin_count - 1)
    pattern_input.totalAngle = adsk.core.ValueInput.createByString('360 deg')
    pattern_input.isSymmetric = False
    pattern = patterns.add(pattern_input)

    tool_bodies = adsk.core.ObjectCollection.create()
    for patterned_body in pattern.bodies:
        tool_bodies.add(patterned_body)
    tool_bodies.removeByItem(body)

    if tool_bodies.count > 0:
        combine_input = component.features.combineFeatures.createInput(body, tool_bodies)
        combine_input.operation = adsk.fusion.FeatureOperations.JoinFeatureOperation
        combine_input.isNewComponent = False
        combine_input.isKeepToolBodies = False
        component.features.combineFeatures.add(combine_input)

    bore_sketch = component.sketches.add(component.xYConstructionPlane)
    bore_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(0, 0, 0), bore_radius
    )
    _extrude(
        component, bore_sketch.profiles.item(0), thickness,
        adsk.fusion.FeatureOperations.CutFeatureOperation,
    )
    bore_sketch.isVisible = False

    holes_sketch = component.sketches.add(component.xYConstructionPlane)
    circles = holes_sketch.sketchCurves.sketchCircles
    for index in range(output_pin_count):
        angle = hole_clock + 2 * math.pi * index / output_pin_count
        center = adsk.core.Point3D.create(
            output_circle_radius * math.cos(angle),
            output_circle_radius * math.sin(angle), 0,
        )
        circles.addByCenterRadius(center, output_hole_radius)

    _extrude(
        component, _all_profiles(holes_sketch), thickness,
        adsk.fusion.FeatureOperations.CutFeatureOperation,
    )
    holes_sketch.isVisible = False


def _annular_profile(sketch):
    for index in range(sketch.profiles.count):
        profile = sketch.profiles.item(index)
        if profile.profileLoops.count == 2:
            return profile
    raise RuntimeError('Fusion could not identify the annular merge-shell profile.')


def _create_bearing_interfaces(
    parent, dimensions, eccentricity, disc_thickness, disc_gap,
    stack_height, shaft_bore_radius, sleeve_outer_radius,
):
    """Create simple solids that imported Onshape races can overlap and join."""
    occurrence = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    component = occurrence.component
    component.name = 'Input sleeve + Onshape inner-race merge lands'

    sleeve_sketch = component.sketches.add(component.xYConstructionPlane)
    sleeve_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(0, 0, 0), sleeve_outer_radius
    )
    sleeve = _extrude(
        component, sleeve_sketch.profiles.item(0), stack_height,
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    sleeve.bodies.item(0).name = 'Input sleeve and inner-race merge lands'
    sleeve_sketch.isVisible = False

    first_sketch = component.sketches.add(component.xYConstructionPlane)
    first_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(eccentricity, 0, 0),
        dimensions['inner_merge_land_radius'],
    )
    _extrude(
        component, first_sketch.profiles.item(0), disc_thickness,
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
    )
    first_sketch.isVisible = False

    second_plane = _offset_plane(component, disc_thickness + disc_gap)
    second_sketch = component.sketches.add(second_plane)
    second_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(-eccentricity, 0, 0),
        dimensions['inner_merge_land_radius'],
    )
    _extrude(
        component, second_sketch.profiles.item(0), disc_thickness,
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
    )
    second_sketch.isVisible = False
    second_plane.isLightBulbOn = False

    shaft_sketch = component.sketches.add(component.xYConstructionPlane)
    shaft_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(0, 0, 0), shaft_bore_radius
    )
    _extrude(
        component, shaft_sketch.profiles.item(0), stack_height,
        adsk.fusion.FeatureOperations.CutFeatureOperation,
    )
    shaft_sketch.isVisible = False

    rows = (
        ('1', eccentricity, 0),
        ('2', -eccentricity, disc_thickness + disc_gap),
    )
    for label, x_position, z_position in rows:
        shell_occurrence = parent.occurrences.addNewComponent(
            _occurrence_transform(0, x_position, 0, z_position)
        )
        shell_component = shell_occurrence.component
        shell_component.name = (
            'PLACE ONSHAPE BEARING {} HERE - outer-race merge shell'.format(
                label
            )
        )
        shell_sketch = shell_component.sketches.add(
            shell_component.xYConstructionPlane
        )
        circles = shell_sketch.sketchCurves.sketchCircles
        circles.addByCenterRadius(
            adsk.core.Point3D.create(0, 0, 0), dimensions['outer_radius']
        )
        circles.addByCenterRadius(
            adsk.core.Point3D.create(0, 0, 0),
            dimensions['outer_merge_shell_inner_radius'],
        )
        shell = _extrude(
            shell_component, _annular_profile(shell_sketch), disc_thickness,
            adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
        )
        shell.bodies.item(0).name = (
            'Combine imported outer race with this 1 mm overlap shell'
        )
        shell_sketch.isVisible = False

    mm = lambda value: value * 10
    specification = parent.occurrences.addNewComponent(
        adsk.core.Matrix3D.create()
    ).component
    specification.name = (
        'ONSHAPE INPUTS - diameter {:.3f} - outer {:.3f} - width {:.3f} mm'.format(
            mm(dimensions['pitch_radius'] * 2),
            mm(dimensions['outer_radius'] * 2),
            mm(dimensions['width']),
        )
    )
    bore_note = specification.occurrences.addNewComponent(
        adsk.core.Matrix3D.create()
    ).component
    bore_note.name = 'CUT IMPORTED INNER BORE TO {:.3f} mm'.format(
        mm(dimensions['finished_inner_radius'] * 2)
    )
    ball_note = specification.occurrences.addNewComponent(
        adsk.core.Matrix3D.create()
    ).component
    ball_note.name = (
        'balls {} x {:.3f} mm - margin {:.3f} - slots {:.3f} / {:.3f} mm'.format(
            dimensions['ball_count'], mm(dimensions['ball_diameter']),
            mm(dimensions['margin']), mm(dimensions['slot_width']),
            mm(dimensions['slot_offset']),
        )
    )

def _create_camshaft(
    parent, disc_thickness, disc_gap, stack_height, eccentricity,
    shaft_bore_radius, base_radius, cam_outer_radius,
):
    occurrence = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    component = occurrence.component
    component.name = 'Dual eccentric camshaft'

    sleeve_sketch = component.sketches.add(component.xYConstructionPlane)
    sleeve_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(0, 0, 0), base_radius
    )
    sleeve = _extrude(
        component, sleeve_sketch.profiles.item(0), stack_height,
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    sleeve.bodies.item(0).name = 'Hollow dual eccentric cam'
    sleeve_sketch.isVisible = False

    first_sketch = component.sketches.add(component.xYConstructionPlane)
    first_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(eccentricity, 0, 0), cam_outer_radius
    )
    _extrude(
        component, first_sketch.profiles.item(0), disc_thickness,
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
    )
    first_sketch.isVisible = False

    second_plane = _offset_plane(component, disc_thickness + disc_gap)
    second_sketch = component.sketches.add(second_plane)
    second_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(-eccentricity, 0, 0), cam_outer_radius
    )
    _extrude(
        component, second_sketch.profiles.item(0), disc_thickness,
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
    )
    second_sketch.isVisible = False
    second_plane.isLightBulbOn = False

    shaft_sketch = component.sketches.add(component.xYConstructionPlane)
    shaft_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(0, 0, 0), shaft_bore_radius
    )
    _extrude(
        component, shaft_sketch.profiles.item(0), stack_height,
        adsk.fusion.FeatureOperations.CutFeatureOperation,
    )
    shaft_sketch.isVisible = False


def _create_roller_pattern(
    parent, component_name, body_name, circle_radius, roller_radius, height, quantity,
):
    occurrence = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    component = occurrence.component
    component.name = component_name

    sketch = component.sketches.add(component.xYConstructionPlane)
    sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(circle_radius, 0, 0), roller_radius
    )
    extrusion = _extrude(
        component, sketch.profiles.item(0), height,
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    roller = extrusion.bodies.item(0)
    roller.name = body_name
    sketch.isVisible = False

    entities = adsk.core.ObjectCollection.create()
    entities.add(roller)
    patterns = component.features.circularPatternFeatures
    pattern_input = patterns.createInput(entities, component.zConstructionAxis)
    pattern_input.quantity = adsk.core.ValueInput.createByReal(quantity)
    pattern_input.totalAngle = adsk.core.ValueInput.createByString('360 deg')
    pattern_input.isSymmetric = False
    patterns.add(pattern_input)


# Backward-compatible aliases for code that imported the old helpers.
def getPoint(t, R, Rr, E, N):
    return geometry.get_point(t, R, Rr, E, N)


def getDist(xa, ya, xb, yb):
    return geometry.get_distance((xa, ya), (xb, yb))
