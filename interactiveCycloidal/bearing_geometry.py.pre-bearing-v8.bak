"""Bearing dimensions reconstructed from the supplied Onshape FeatureScript.

All lengths use Fusion's internal centimetre unit. The script's diameter input
is the ball pitch diameter: both race grooves are centred on that circle.
"""

import math


def _whole_number(value, label, minimum):
    rounded = int(round(value))
    if abs(value - rounded) > 1e-6 or rounded < minimum:
        raise ValueError(
            '{} must be a whole number of at least {}.'.format(label, minimum)
        )
    return rounded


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


def _common(values):
    ball_count = _whole_number(
        values['bearingBallCount'], 'Bearing ball count', 4
    )
    ball_diameter = _positive(
        values, 'bearingBallDiameter', 'Bearing ball diameter'
    )
    race_clearance = _non_negative(
        values, 'bearingRaceClearance', 'Ball-to-race clearance'
    )
    race_separation = _positive(
        values, 'bearingRaceSeparation', 'Race radial separation'
    )
    axial_wall = _positive(
        values, 'bearingAxialWallThickness', 'Race axial wall'
    )
    cage_ball_clearance = _non_negative(
        values, 'bearingCageBallClearance', 'Cage-to-ball clearance'
    )
    cage_race_clearance = _non_negative(
        values, 'bearingCageRaceClearance', 'Cage-to-race clearance'
    )
    cage_split_width = _non_negative(
        values, 'bearingCageSplitWidth', 'Cage loading-slot width'
    )
    cage_slot_offset = _non_negative(
        values, 'bearingCageSlotOffset', 'Cage loading-slot offset'
    )

    ball_radius = ball_diameter / 2
    groove_radius = ball_radius + race_clearance
    cage_half_span = race_separation / 2 - cage_race_clearance
    if cage_half_span <= 0:
        raise ValueError(
            'Cage-to-race clearance consumes the entire gap between races.'
        )

    return {
        'ball_count': ball_count,
        'ball_diameter': ball_diameter,
        'ball_radius': ball_radius,
        'groove_radius': groove_radius,
        'race_clearance': race_clearance,
        'race_separation': race_separation,
        'axial_wall': axial_wall,
        'cage_ball_clearance': cage_ball_clearance,
        'cage_race_clearance': cage_race_clearance,
        'cage_split_width': cage_split_width,
        'cage_slot_offset': cage_slot_offset,
        'cage_pocket_radius': ball_radius + cage_ball_clearance,
        'cage_half_span': cage_half_span,
    }


def _finish(common, pitch_radius, bore_radius, outer_radius, width):
    if bore_radius < 0 or outer_radius <= bore_radius:
        raise ValueError(
            'Bearing outside diameter must be larger than its bore diameter.'
        )

    groove_radius = common['groove_radius']
    if width < 2 * (groove_radius + common['axial_wall']):
        minimum_width = 2 * (groove_radius + common['axial_wall'])
        raise ValueError(
            'Bearing width is too small for these balls. Use at least '
            '{:.3f} mm.'.format(minimum_width * 10)
        )

    if pitch_radius <= bore_radius or pitch_radius >= outer_radius:
        raise ValueError(
            'Ball pitch diameter must lie between the bore and outside diameter.'
        )

    inner_wall = pitch_radius - groove_radius - bore_radius
    outer_wall = outer_radius - pitch_radius - groove_radius
    if inner_wall <= 0 or outer_wall <= 0:
        raise ValueError(
            'The ball groove breaks through one of the bearing races.'
        )

    inner_race_outer_radius = (
        pitch_radius - common['race_separation'] / 2
    )
    outer_race_inner_radius = (
        pitch_radius + common['race_separation'] / 2
    )
    if inner_race_outer_radius <= bore_radius:
        raise ValueError('The inner race has no radial body left.')
    if outer_race_inner_radius >= outer_radius:
        raise ValueError('The outer race has no radial body left.')

    chord = 2 * pitch_radius * math.sin(math.pi / common['ball_count'])
    required_chord = (
        common['ball_diameter'] + 2 * common['cage_ball_clearance']
    )
    if chord <= required_chord:
        maximum_count = max(
            4,
            int(
                math.floor(
                    math.pi
                    / math.asin(
                        min(1.0, required_chord / (2 * pitch_radius))
                    )
                )
            ),
        )
        raise ValueError(
            'Bearing balls overlap. Use at most {} balls or increase the '
            'ball pitch diameter.'.format(maximum_count)
        )

    if common['cage_split_width'] >= chord - common['ball_diameter']:
        raise ValueError(
            'Cage loading-slot width is larger than the gap between balls.'
        )

    result = dict(common)
    result.update({
        'bore_radius': bore_radius,
        'outer_radius': outer_radius,
        'width': width,
        'pitch_radius': pitch_radius,
        'inner_race_outer_radius': inner_race_outer_radius,
        'outer_race_inner_radius': outer_race_inner_radius,
        'inner_wall': inner_wall,
        'outer_wall': outer_wall,
        'cage_inner_radius': pitch_radius - common['cage_half_span'],
        'cage_outer_radius': pitch_radius + common['cage_half_span'],
        'ball_chord': chord,
    })
    return result


def derive_standalone(values):
    """Size the standalone bearing using the FeatureScript-style pitch input."""
    common = _common(values)
    bore_radius = _non_negative(
        values, 'standaloneBearingBoreDiameter', 'Standalone bearing bore'
    ) / 2
    pitch_radius = _positive(
        values, 'standaloneBearingPitchDiameter',
        'Standalone ball pitch diameter',
    ) / 2
    outer_radius = _positive(
        values, 'standaloneBearingOuterDiameter',
        'Standalone bearing outside diameter',
    ) / 2
    width = _positive(
        values, 'standaloneBearingWidth', 'Standalone bearing width'
    )
    result = _finish(
        common, pitch_radius, bore_radius, outer_radius, width
    )

    minimum_wall = _positive(
        values, 'standaloneBearingMinimumRaceWall',
        'Standalone bearing minimum race wall',
    )
    if result['inner_wall'] < minimum_wall:
        raise ValueError(
            'Standalone inner race wall is {:.3f} mm; requested minimum is '
            '{:.3f} mm.'.format(
                result['inner_wall'] * 10, minimum_wall * 10
            )
        )
    if result['outer_wall'] < minimum_wall:
        raise ValueError(
            'Standalone outer race wall is {:.3f} mm; requested minimum is '
            '{:.3f} mm.'.format(
                result['outer_wall'] * 10, minimum_wall * 10
            )
        )
    return result


def derive_integrated(
    values, eccentricity, shaft_bore_radius, disc_width, disc_gap
):
    """Size one eccentric race pair around the offset shaft envelope."""
    common = _common(values)
    race_wall = _positive(
        values, 'camWallThickness', 'Printed race minimum wall'
    )

    local_bore_radius = shaft_bore_radius + eccentricity
    pitch_radius = local_bore_radius + common['groove_radius'] + race_wall
    outer_radius = pitch_radius + common['groove_radius'] + race_wall
    result = _finish(
        common, pitch_radius, local_bore_radius, outer_radius, disc_width
    )

    shoulder_thickness = _positive(
        values, 'bearingShoulderThickness', 'Bearing shoulder thickness'
    )
    shoulder_width = _positive(
        values, 'bearingShoulderWidth', 'Bearing shoulder radial width'
    )
    axial_clearance = _non_negative(
        values, 'bearingAxialClearance', 'Bearing shoulder axial clearance'
    )
    if disc_gap < 2 * shoulder_thickness + axial_clearance:
        minimum_gap = 2 * shoulder_thickness + axial_clearance
        raise ValueError(
            'Disc gap is too small for both bearing shoulders. Use at least '
            '{:.3f} mm.'.format(minimum_gap * 10)
        )

    result.update({
        'shaft_bore_radius': shaft_bore_radius,
        'sleeve_outer_radius': shaft_bore_radius + race_wall,
        'eccentricity': eccentricity,
        'shoulder_thickness': shoulder_thickness,
        'shoulder_width': shoulder_width,
        'shoulder_outer_radius': outer_radius + shoulder_width,
        'axial_clearance': axial_clearance,
    })
    return result
