"""Fusion B-Rep construction for standalone and eccentric ball bearings."""

import math

import adsk.core
import adsk.fusion


_DIFFERENCE = adsk.fusion.BooleanTypes.DifferenceBooleanType
_UNION = adsk.fusion.BooleanTypes.UnionBooleanType


def _manager():
    manager = adsk.fusion.TemporaryBRepManager.get()
    if not manager:
        raise RuntimeError('Fusion temporary B-Rep manager is unavailable.')
    return manager


def _cylinder(manager, x, y, z, height, radius):
    body = manager.createCylinderOrCone(
        adsk.core.Point3D.create(x, y, z),
        radius,
        adsk.core.Point3D.create(x, y, z + height),
        radius,
    )
    if not body:
        raise RuntimeError('Fusion failed to create a bearing cylinder.')
    return body


def _annulus(manager, x, y, z, height, inner_radius, outer_radius):
    if outer_radius <= inner_radius or inner_radius < 0 or height <= 0:
        raise ValueError('Invalid annulus dimensions for bearing construction.')
    target = _cylinder(manager, x, y, z, height, outer_radius)
    if inner_radius > 1e-9:
        # Extend the cutter slightly to avoid coincident end-face ambiguity.
        tool = _cylinder(
            manager, x, y, z - 1e-5, height + 2e-5, inner_radius
        )
        _boolean(manager, target, tool, _DIFFERENCE, 'bearing bore')
    return target


def _boolean(manager, target, tool, operation, label):
    if not manager.booleanOperation(target, tool, operation):
        raise RuntimeError('Fusion failed to create {}.'.format(label))


def _cut_torus(
    manager, body, x, y, z_center, pitch_radius, groove_radius
):
    torus = manager.createTorus(
        adsk.core.Point3D.create(x, y, z_center),
        adsk.core.Vector3D.create(0, 0, 1),
        pitch_radius,
        groove_radius,
    )
    if not torus:
        raise RuntimeError('Fusion failed to create a bearing raceway tool.')
    _boolean(manager, body, torus, _DIFFERENCE, 'bearing raceway')


def _cut_cage_relief(manager, body, x, y, z_center, dimensions):
    height = (
        dimensions['cage_axial_thickness']
        + 2 * dimensions['cage_race_clearance']
    )
    relief = _annulus(
        manager,
        x,
        y,
        z_center - height / 2,
        height,
        dimensions['relief_inner_radius'],
        dimensions['relief_outer_radius'],
    )
    _boolean(manager, body, relief, _DIFFERENCE, 'bearing cage relief')


def _persist_component(parent, name, named_bodies):
    occurrence = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    component = occurrence.component
    component.name = name
    base_feature = component.features.baseFeatures.add()
    base_feature.name = '{} geometry'.format(name)
    if not base_feature.startEdit():
        raise RuntimeError('Fusion could not edit the {} base feature.'.format(name))
    try:
        for body_name, temporary_body in named_bodies:
            body = component.bRepBodies.add(temporary_body, base_feature)
            if not body:
                raise RuntimeError(
                    'Fusion could not persist the {} body.'.format(body_name)
                )
            body.name = body_name
    finally:
        base_feature.finishEdit()
    return component


def _race_pair_bodies(
    dimensions, x, y, z, add_shoulders=False
):
    manager = _manager()
    width = dimensions['width']
    z_center = z + width / 2

    inner = _annulus(
        manager,
        x,
        y,
        z,
        width,
        dimensions['bore_radius'],
        dimensions['inner_race_outer_radius'],
    )
    _cut_torus(
        manager,
        inner,
        x,
        y,
        z_center,
        dimensions['pitch_radius'],
        dimensions['groove_radius'],
    )
    _cut_cage_relief(manager, inner, x, y, z_center, dimensions)

    outer = _annulus(
        manager,
        x,
        y,
        z,
        width,
        dimensions['outer_race_inner_radius'],
        dimensions['outer_radius'],
    )
    _cut_torus(
        manager,
        outer,
        x,
        y,
        z_center,
        dimensions['pitch_radius'],
        dimensions['groove_radius'],
    )
    _cut_cage_relief(manager, outer, x, y, z_center, dimensions)

    if add_shoulders:
        shoulder_thickness = dimensions['shoulder_thickness']
        shoulder_outer_radius = dimensions['shoulder_outer_radius']
        for shoulder_z in (z - shoulder_thickness, z + width):
            shoulder = _annulus(
                manager,
                x,
                y,
                shoulder_z,
                shoulder_thickness,
                dimensions['outer_race_inner_radius'],
                shoulder_outer_radius,
            )
            _boolean(
                manager, outer, shoulder, _UNION, 'bearing retaining shoulder'
            )

    return inner, outer


def _cage_body(dimensions, x, y, z):
    manager = _manager()
    z_center = z + dimensions['width'] / 2
    cage = _annulus(
        manager,
        x,
        y,
        z_center - dimensions['cage_axial_thickness'] / 2,
        dimensions['cage_axial_thickness'],
        dimensions['cage_inner_radius'],
        dimensions['cage_outer_radius'],
    )

    for index in range(dimensions['ball_count']):
        angle = 2 * math.pi * index / dimensions['ball_count']
        center = adsk.core.Point3D.create(
            x + dimensions['pitch_radius'] * math.cos(angle),
            y + dimensions['pitch_radius'] * math.sin(angle),
            z_center,
        )
        pocket = manager.createSphere(
            center, dimensions['cage_pocket_radius']
        )
        if not pocket:
            raise RuntimeError('Fusion failed to create a cage ball pocket.')
        _boolean(manager, cage, pocket, _DIFFERENCE, 'cage ball pocket')

    split_width = dimensions['cage_split_width']
    if split_width > 0:
        half_span = dimensions['cage_half_span']
        split_box = adsk.core.OrientedBoundingBox3D.create(
            adsk.core.Point3D.create(
                x + dimensions['pitch_radius'], y, z_center
            ),
            adsk.core.Vector3D.create(1, 0, 0),
            adsk.core.Vector3D.create(0, 1, 0),
            2 * half_span + 0.02,
            split_width,
            dimensions['cage_axial_thickness'] + 0.02,
        )
        split_tool = manager.createBox(split_box)
        if not split_tool:
            raise RuntimeError('Fusion failed to create the cage split tool.')
        _boolean(manager, cage, split_tool, _DIFFERENCE, 'split bearing cage')
    return cage


def _ball_bodies(dimensions, x, y, z, prefix):
    manager = _manager()
    z_center = z + dimensions['width'] / 2
    bodies = []
    for index in range(dimensions['ball_count']):
        angle = 2 * math.pi * index / dimensions['ball_count']
        center = adsk.core.Point3D.create(
            x + dimensions['pitch_radius'] * math.cos(angle),
            y + dimensions['pitch_radius'] * math.sin(angle),
            z_center,
        )
        ball = manager.createSphere(center, dimensions['ball_radius'])
        if not ball:
            raise RuntimeError('Fusion failed to create a reference ball.')
        bodies.append(
            ('{} ball {:02d} (reference)'.format(prefix, index + 1), ball)
        )
    return bodies


def create_standalone(parent, dimensions):
    """Create separate inner race, outer race, cage, and reference balls."""
    inner, outer = _race_pair_bodies(dimensions, 0, 0, 0)
    _persist_component(
        parent, 'Standalone bearing - inner race',
        [('Inner race', inner)],
    )
    _persist_component(
        parent, 'Standalone bearing - outer race',
        [('Outer race', outer)],
    )
    _persist_component(
        parent, 'Standalone bearing - split cage',
        [('Split ball cage', _cage_body(dimensions, 0, 0, 0))],
    )
    _persist_component(
        parent, 'Standalone bearing - balls (reference, do not print)',
        _ball_bodies(dimensions, 0, 0, 0, 'Bearing'),
    )


def _integrated_inner_races(
    dimensions, eccentricity, disc_thickness, disc_gap, stack_height
):
    manager = _manager()
    body = _annulus(
        manager,
        0,
        0,
        0,
        stack_height,
        dimensions['shaft_bore_radius'],
        dimensions['sleeve_outer_radius'],
    )
    rows = (
        (eccentricity, 0),
        (-eccentricity, disc_thickness + disc_gap),
    )
    for x, z in rows:
        journal = _cylinder(
            manager,
            x,
            0,
            z,
            dimensions['width'],
            dimensions['inner_race_outer_radius'],
        )
        _boolean(
            manager, body, journal, _UNION, 'eccentric inner race journal'
        )

    # Cut the central shaft bore again after joining the eccentric journals.
    shaft_tool = _cylinder(
        manager,
        0,
        0,
        -1e-5,
        stack_height + 2e-5,
        dimensions['shaft_bore_radius'],
    )
    _boolean(manager, body, shaft_tool, _DIFFERENCE, 'central shaft bore')

    for x, z in rows:
        z_center = z + dimensions['width'] / 2
        _cut_torus(
            manager,
            body,
            x,
            0,
            z_center,
            dimensions['pitch_radius'],
            dimensions['groove_radius'],
        )
        _cut_cage_relief(manager, body, x, 0, z_center, dimensions)
    return body


def _integrated_outer_race(dimensions, x, z):
    manager = _manager()
    body = _annulus(
        manager,
        x,
        0,
        z,
        dimensions['width'],
        dimensions['outer_race_inner_radius'],
        dimensions['outer_radius'],
    )
    _cut_torus(
        manager,
        body,
        x,
        0,
        z + dimensions['width'] / 2,
        dimensions['pitch_radius'],
        dimensions['groove_radius'],
    )
    _cut_cage_relief(
        manager,
        body,
        x,
        0,
        z + dimensions['width'] / 2,
        dimensions,
    )
    overlap = 1e-4
    for shoulder_z in (
        z - dimensions['shoulder_thickness'],
        z + dimensions['width'] - overlap,
    ):
        shoulder = _annulus(
            manager,
            x,
            0,
            shoulder_z,
            dimensions['shoulder_thickness'] + overlap,
            dimensions['outer_race_inner_radius'],
            dimensions['shoulder_outer_radius'],
        )
        _boolean(
            manager, body, shoulder, _UNION, 'integrated cam shoulder'
        )
    return body


def create_integrated(
    parent,
    dimensions,
    eccentricity,
    disc_thickness,
    disc_gap,
    stack_height,
):
    """Create two offset bearings whose inner races share the shaft sleeve."""
    _persist_component(
        parent,
        'Input sleeve with two eccentric inner races',
        [(
            'Shaft sleeve and eccentric inner raceways',
            _integrated_inner_races(
                dimensions,
                eccentricity,
                disc_thickness,
                disc_gap,
                stack_height,
            ),
        )],
    )

    rows = (
        ('1', eccentricity, 0),
        ('2', -eccentricity, disc_thickness + disc_gap),
    )
    all_balls = []
    for label, x, z in rows:
        _persist_component(
            parent,
            'Bearing cam {} - outer race'.format(label),
            [(
                'Eccentric cam {} outer race with shoulders'.format(label),
                _integrated_outer_race(dimensions, x, z),
            )],
        )
        _persist_component(
            parent,
            'Bearing cam {} - split cage'.format(label),
            [(
                'Bearing {} split ball cage'.format(label),
                _cage_body(dimensions, x, 0, z),
            )],
        )
        all_balls.extend(
            _ball_bodies(dimensions, x, 0, z, 'Bearing {}'.format(label))
        )

    _persist_component(
        parent,
        'Bearing balls (reference - use real balls, do not print)',
        all_balls,
    )
