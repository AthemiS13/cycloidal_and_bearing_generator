"""Fusion construction for the supplied Onshape deep-groove bearing."""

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


def _frustum(manager, x, y, z_start, z_end, start_radius, end_radius):
    body = manager.createCylinderOrCone(
        adsk.core.Point3D.create(x, y, z_start),
        start_radius,
        adsk.core.Point3D.create(x, y, z_end),
        end_radius,
    )
    if not body:
        raise RuntimeError('Fusion failed to create a bearing cylinder or cone.')
    return body


def _cylinder(manager, x, y, z, height, radius):
    return _frustum(manager, x, y, z, z + height, radius, radius)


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


def _cut_inner_tangent(manager, body, x, y, z1, z2, r1, r2, wall_radius):
    """Trim an inner race outside the FeatureScript's 45-degree tangent."""
    epsilon = 1e-5
    outer = _frustum(
        manager, x, y, z1, z2, wall_radius + epsilon, wall_radius + epsilon
    )
    inner = _frustum(manager, x, y, z1, z2, r1, r2)
    _boolean(manager, outer, inner, _DIFFERENCE, 'inner-race tangent tool')
    _boolean(manager, body, outer, _DIFFERENCE, 'inner-race tangent')


def _cut_raceway(manager, body, x, y, z_center, dimensions, race_side):
    """Cut the measured circular contact arc and its 45-degree transitions."""
    torus = manager.createTorus(
        adsk.core.Point3D.create(x, y, z_center),
        adsk.core.Vector3D.create(0, 0, 1),
        dimensions['pitch_radius'],
        dimensions['groove_radius'],
    )
    if not torus:
        raise RuntimeError('Fusion failed to create the circular raceway tool.')
    _boolean(manager, body, torus, _DIFFERENCE, 'circular bearing raceway')

    contact = dimensions['race_contact_offset']
    tangent = dimensions['race_tangent_end_z']
    pitch = dimensions['pitch_radius']
    if race_side == 'inner':
        wall = dimensions['inner_race_outer_radius']
        contact_radius = pitch - contact
        _cut_inner_tangent(
            manager, body, x, y,
            z_center + contact, z_center + tangent,
            contact_radius, wall, wall,
        )
        _cut_inner_tangent(
            manager, body, x, y,
            z_center - tangent, z_center - contact,
            wall, contact_radius, wall,
        )
    elif race_side == 'outer':
        wall = dimensions['outer_race_inner_radius']
        contact_radius = pitch + contact
        top = _frustum(
            manager, x, y,
            z_center + contact, z_center + tangent,
            contact_radius, wall,
        )
        _boolean(manager, body, top, _DIFFERENCE, 'outer-race top tangent')
        bottom = _frustum(
            manager, x, y,
            z_center - tangent, z_center - contact,
            wall, contact_radius,
        )
        _boolean(manager, body, bottom, _DIFFERENCE, 'outer-race bottom tangent')
    else:
        raise ValueError('Unknown bearing race side: {}'.format(race_side))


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
        manager, x, y, z, width,
        dimensions['bore_radius'],
        dimensions['inner_race_outer_radius'],
    )
    _cut_raceway(manager, inner, x, y, z_center, dimensions, 'inner')

    outer = _annulus(
        manager, x, y, z, width,
        dimensions['outer_race_inner_radius'],
        dimensions['outer_radius'],
    )
    _cut_raceway(manager, outer, x, y, z_center, dimensions, 'outer')
    return inner, outer


def _cage_body(dimensions, x, y, z):
    """Create the patterned separator cage from the supplied FeatureScript."""
    manager = _manager()
    cage = _annulus(
        manager, x, y, z, dimensions['width'],
        dimensions['cage_inner_radius'],
        dimensions['cage_outer_radius'],
    )
    z_center = z + dimensions['width'] / 2

    for index in range(dimensions['ball_count']):
        angle = 2 * math.pi * index / dimensions['ball_count']
        cosine = math.cos(angle)
        sine = math.sin(angle)
        ball_x = x + dimensions['pitch_radius'] * cosine
        ball_y = y + dimensions['pitch_radius'] * sine
        pocket = manager.createSphere(
            adsk.core.Point3D.create(ball_x, ball_y, z_center),
            dimensions['cage_pocket_radius'],
        )
        if not pocket:
            raise RuntimeError('Fusion failed to create a cage ball pocket.')
        _boolean(manager, cage, pocket, _DIFFERENCE, 'cage ball pocket')

        slot_width = dimensions['cage_slot_width']
        if slot_width <= 0:
            continue
        slot_height = (
            dimensions['width'] / 2
            - dimensions['cage_slot_z_start']
        )
        if slot_height <= 0:
            raise ValueError('Cage relief slots do not fit within bearing width.')
        radial = adsk.core.Vector3D.create(cosine, sine, 0)
        tangent = adsk.core.Vector3D.create(-sine, cosine, 0)
        slot_distance = (
            dimensions['cage_slot_tangent_start'] + slot_width / 2
        )
        for side in (-1, 1):
            center = adsk.core.Point3D.create(
                ball_x - sine * side * slot_distance,
                ball_y + cosine * side * slot_distance,
                z_center
                + (
                    dimensions['cage_slot_z_start']
                    + dimensions['width'] / 2
                ) / 2,
            )
            box = adsk.core.OrientedBoundingBox3D.create(
                center,
                radial,
                tangent,
                2 * dimensions['cage_half_span'] + 0.002,
                slot_width,
                slot_height + 0.002,
            )
            tool = manager.createBox(box)
            if not tool:
                raise RuntimeError(
                    'Fusion failed to create a repeated cage relief slot.'
                )
            _boolean(
                manager, cage, tool, _DIFFERENCE,
                'repeated cage relief slot',
            )
    return cage


def create_standalone(parent, dimensions):
    """Create the same three part classes as the Onshape FeatureScript."""
    inner, outer = _race_pair(dimensions, 0, 0, 0)
    _persist_component(
        parent, 'Standalone bearing - inner race',
        [('Inner race with deep groove', inner)],
    )
    _persist_component(
        parent, 'Standalone bearing - outer race',
        [('Outer race with deep groove', outer)],
    )
    _persist_component(
        parent, 'Standalone bearing - separator cage',
        [('Patterned separator cage', _cage_body(dimensions, 0, 0, 0))],
    )


def _integrated_inner_races(
    dimensions, eccentricity, disc_thickness, disc_gap, stack_height
):
    manager = _manager()
    body = _annulus(
        manager, 0, 0, 0, stack_height,
        dimensions['shaft_bore_radius'],
        dimensions['sleeve_outer_radius'],
    )
    rows = (
        (eccentricity, 0),
        (-eccentricity, disc_thickness + disc_gap),
    )
    for x, z in rows:
        journal = _cylinder(
            manager, x, 0, z, dimensions['width'],
            dimensions['inner_race_outer_radius'],
        )
        _boolean(
            manager, body, journal, _UNION, 'eccentric inner race journal'
        )

    shaft_tool = _cylinder(
        manager, 0, 0, -1e-5,
        stack_height + 2e-5,
        dimensions['shaft_bore_radius'],
    )
    _boolean(manager, body, shaft_tool, _DIFFERENCE, 'central shaft bore')

    for x, z in rows:
        _cut_raceway(
            manager, body, x, 0,
            z + dimensions['width'] / 2,
            dimensions, 'inner',
        )
    return body


def _integrated_outer_race(dimensions, x, z):
    manager = _manager()
    body = _annulus(
        manager, x, 0, z, dimensions['width'],
        dimensions['outer_race_inner_radius'],
        dimensions['outer_radius'],
    )
    _cut_raceway(
        manager, body, x, 0,
        z + dimensions['width'] / 2,
        dimensions, 'outer',
    )

    overlap = 1e-4
    for shoulder_z in (
        z - dimensions['shoulder_thickness'],
        z + dimensions['width'] - overlap,
    ):
        shoulder = _annulus(
            manager, x, 0, shoulder_z,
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
    """Create two opposite-phase race pairs and their patterned cages."""
    _persist_component(
        parent,
        'Input sleeve with two eccentric inner races',
        [(
            'Shaft sleeve and eccentric inner raceways',
            _integrated_inner_races(
                dimensions, eccentricity, disc_thickness,
                disc_gap, stack_height,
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
                'Bearing {} patterned separator cage'.format(label),
                _cage_body(dimensions, x, 0, z),
            )],
        )