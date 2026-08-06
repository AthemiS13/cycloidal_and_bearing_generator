"""Fusion construction for the supplied FeatureScript-style ball bearing."""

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


def _boolean(manager, target, tool, operation, label):
    if not manager.booleanOperation(target, tool, operation):
        raise RuntimeError('Fusion failed to create {}.'.format(label))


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
        tool = _cylinder(
            manager, x, y, z - 1e-5, height + 2e-5, inner_radius
        )
        _boolean(manager, target, tool, _DIFFERENCE, 'bearing bore')
    return target


def _cut_raceway(manager, body, x, y, z_center, dimensions):
    torus = manager.createTorus(
        adsk.core.Point3D.create(x, y, z_center),
        adsk.core.Vector3D.create(0, 0, 1),
        dimensions['pitch_radius'],
        dimensions['groove_radius'],
    )
    if not torus:
        raise RuntimeError('Fusion failed to create the circular raceway tool.')
    _boolean(manager, body, torus, _DIFFERENCE, 'circular bearing raceway')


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


def _race_pair(dimensions, x, y, z):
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
    _cut_raceway(manager, inner, x, y, z_center, dimensions)

    outer = _annulus(
        manager,
        x,
        y,
        z,
        width,
        dimensions['outer_race_inner_radius'],
        dimensions['outer_radius'],
    )
    _cut_raceway(manager, outer, x, y, z_center, dimensions)
    return inner, outer


def _cage_body(dimensions, x, y, z):
    """Create the script-style separator cage without modeling fake balls."""
    manager = _manager()
    cage = _annulus(
        manager,
        x,
        y,
        z,
        dimensions['width'],
        dimensions['cage_inner_radius'],
        dimensions['cage_outer_radius'],
    )
    z_center = z + dimensions['width'] / 2

    # The spherical pockets leave continuous rails at both axial faces and
    # separator webs between balls, matching the supplied patterned cage idea.
    for index in range(dimensions['ball_count']):
        angle = 2 * math.pi * index / dimensions['ball_count']
        pocket = manager.createSphere(
            adsk.core.Point3D.create(
                x + dimensions['pitch_radius'] * math.cos(angle),
                y + dimensions['pitch_radius'] * math.sin(angle),
                z_center,
            ),
            dimensions['cage_pocket_radius'],
        )
        if not pocket:
            raise RuntimeError('Fusion failed to create a cage ball pocket.')
        _boolean(manager, cage, pocket, _DIFFERENCE, 'cage ball pocket')

    if dimensions['cage_split_width'] > 0:
        split_length = (
            2 * dimensions['cage_half_span']
            + dimensions['cage_slot_offset']
            + 0.02
        )
        split_box = adsk.core.OrientedBoundingBox3D.create(
            adsk.core.Point3D.create(
                x + dimensions['pitch_radius']
                + dimensions['cage_slot_offset'] / 2,
                y,
                z_center,
            ),
            adsk.core.Vector3D.create(1, 0, 0),
            adsk.core.Vector3D.create(0, 1, 0),
            split_length,
            dimensions['cage_split_width'],
            dimensions['width'] + 0.02,
        )
        split_tool = manager.createBox(split_box)
        if not split_tool:
            raise RuntimeError('Fusion failed to create the cage loading slot.')
        _boolean(manager, cage, split_tool, _DIFFERENCE, 'cage loading slot')
    return cage


def create_standalone(parent, dimensions):
    """Create exactly the three bearing parts from the supplied script."""
    inner, outer = _race_pair(dimensions, 0, 0, 0)
    _persist_component(
        parent, 'Standalone bearing - inner race',
        [('Inner race with circular groove', inner)],
    )
    _persist_component(
        parent, 'Standalone bearing - outer race',
        [('Outer race with circular groove', outer)],
    )
    _persist_component(
        parent, 'Standalone bearing - separator cage',
        [('Split separator cage', _cage_body(dimensions, 0, 0, 0))],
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
        _cut_raceway(
            manager,
            body,
            x,
            0,
            z + dimensions['width'] / 2,
            dimensions,
        )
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
    _cut_raceway(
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
        _boolean(manager, body, shoulder, _UNION, 'cam retaining shoulder')
    return body


def create_integrated(
    parent,
    dimensions,
    eccentricity,
    disc_thickness,
    disc_gap,
    stack_height,
):
    """Create two concentric race pairs at opposite eccentric offsets."""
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
            'Bearing cam {} - separator cage'.format(label),
            [(
                'Bearing {} separator cage'.format(label),
                _cage_body(dimensions, x, 0, z),
            )],
        )
