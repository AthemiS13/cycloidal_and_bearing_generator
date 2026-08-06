"""Sizing for Onshape-generated bearings and Fusion merge interfaces.

Fusion lengths are centimetres. The supplied FeatureScript calls the ball
pitch diameter simply "diameter" and does not expose its final inner bore,
so the generator reports a post-import bore target separately.
"""

import math


_ONSHAPE_MINIMUM_PITCH_DIAMETER = 4.0
_ONSHAPE_MINIMUM_OUTER_DIAMETER = 5.0
_MINIMUM_DIAMETER_DIFFERENCE = 0.9
_DEFAULT_MERGE_OVERLAP = 0.1


def _positive(values, key, label):
    value = values[key]
    if value <= 0:
        raise ValueError('{} must be greater than zero.'.format(label))
    return value


def _non_negative(values, key, label):
    value = values[key]
    if value < 0:
        raise ValueError('{} cannot be negative.'.format(label))
    return value


def _whole_number(value, label, minimum):
    rounded = int(round(value))
    if abs(value - rounded) > 1e-6 or rounded < minimum:
        raise ValueError(
            '{} must be a whole number of at least {}.'.format(label, minimum)
        )
    return rounded


def derive(values, eccentricity, shaft_bore_radius, width):
    """Return a safe bearing envelope and the exact Onshape entry values."""
    ball_diameter = _positive(
        values, 'bearingBallDiameter', 'Bearing ball diameter'
    )
    ball_count = _whole_number(
        values['bearingBallCount'], 'Bearing ball count', 4
    )
    margin = _non_negative(
        values, 'bearingRaceClearance', 'Onshape bearing margin'
    )
    slot_width = _non_negative(
        values, 'bearingCageSlotWidth', 'Onshape cage slot width'
    )
    slot_offset = _non_negative(
        values, 'bearingCageSlotOffset', 'Onshape cage slot offset'
    )
    race_wall = _positive(
        values, 'camWallThickness', 'Bearing race minimum wall'
    )
    if width < 0.5:
        raise ValueError(
            'The Onshape bearing width must be at least 5 mm.'
        )

    groove_radius = ball_diameter / 2 + margin
    finished_inner_radius = shaft_bore_radius + eccentricity

    # Give the printed inner and outer races at least race_wall beyond the
    # clearanced ball groove. Also respect the FeatureScript's hard lower
    # bounds of 40 mm pitch diameter and 50 mm outside diameter.
    pitch_radius = max(
        _ONSHAPE_MINIMUM_PITCH_DIAMETER / 2,
        finished_inner_radius + groove_radius + race_wall,
    )
    outer_radius = max(
        _ONSHAPE_MINIMUM_OUTER_DIAMETER / 2,
        pitch_radius + groove_radius + race_wall,
    )

    diameter_difference = 2 * (outer_radius - finished_inner_radius)
    if diameter_difference < _MINIMUM_DIAMETER_DIFFERENCE:
        outer_radius = (
            finished_inner_radius + _MINIMUM_DIAMETER_DIFFERENCE / 2
        )
        diameter_difference = _MINIMUM_DIAMETER_DIFFERENCE

    cage_pocket_diameter = ball_diameter + 2 * margin
    chord = 2 * pitch_radius * math.sin(math.pi / ball_count)
    if chord <= cage_pocket_diameter:
        raise ValueError(
            'The requested Onshape ball count makes adjacent cage pockets '
            'overlap. Use fewer balls or enlarge the gearbox.'
        )

    merge_overlap = min(_DEFAULT_MERGE_OVERLAP, race_wall / 2)
    if merge_overlap <= 0:
        raise ValueError('The bearing merge overlap must be positive.')

    return {
        'ball_diameter': ball_diameter,
        'ball_count': ball_count,
        'margin': margin,
        'slot_width': slot_width,
        'slot_offset': slot_offset,
        'width': width,
        'groove_radius': groove_radius,
        'finished_inner_radius': finished_inner_radius,
        'pitch_radius': pitch_radius,
        'outer_radius': outer_radius,
        'diameter_difference': diameter_difference,
        'inner_merge_land_radius': finished_inner_radius + merge_overlap,
        'outer_merge_shell_inner_radius': outer_radius - merge_overlap,
        'merge_overlap': merge_overlap,
        'ball_chord': chord,
    }


def report_lines(dimensions, eccentricity, disc_gap):
    """Return human-readable values for Onshape and Fusion placement."""
    mm = lambda value: value * 10
    second_z = dimensions['width'] + disc_gap
    return [
        'ONSHAPE INPUTS - use for both bearings',
        'diameter (ball PCD): {:.3f} mm'.format(
            mm(dimensions['pitch_radius'] * 2)
        ),
        'outer_diameter: {:.3f} mm'.format(
            mm(dimensions['outer_radius'] * 2)
        ),
        'width: {:.3f} mm'.format(mm(dimensions['width'])),
        'balls_count: {}'.format(dimensions['ball_count']),
        'balls_diameter: {:.3f} mm'.format(
            mm(dimensions['ball_diameter'])
        ),
        'margin: {:.3f} mm'.format(mm(dimensions['margin'])),
        'slot_width: {:.3f} mm'.format(mm(dimensions['slot_width'])),
        'slot_offset: {:.3f} mm'.format(mm(dimensions['slot_offset'])),
        'FINISHED INNER BORE TARGET: {:.3f} mm'.format(
            mm(dimensions['finished_inner_radius'] * 2)
        ),
        'Bearing 1 centre: X={:.3f}, Y=0, Z=0 mm'.format(mm(eccentricity)),
        'Bearing 2 centre: X={:.3f}, Y=0, Z={:.3f} mm'.format(
            -mm(eccentricity), mm(second_z)
        ),
        'Align each imported bearing by its cylindrical axis and bottom face.',
    ]


def report_text(dimensions, eccentricity, disc_gap):
    return '\n'.join(report_lines(dimensions, eccentricity, disc_gap))


def report_html(dimensions, eccentricity, disc_gap):
    lines = report_lines(dimensions, eccentricity, disc_gap)
    return '<b>{}</b><br>{}'.format(lines[0], '<br>'.join(lines[1:]))