"""Pure bearing sizing and validation helpers.

All lengths use Fusion's internal centimetre unit.  The race model is a
deep-groove radial bearing: both races are cut by the same toroidal ball path,
and a split cage occupies a relieved channel around the ball equators.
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
        values, 'bearingRaceClearance', 'Bearing race clearance'
    )
    ring_gap = _non_negative(
        values, 'bearingRingGap', 'Bearing ring separation'
    )
    cage_ball_clearance = _non_negative(
        values, 'bearingCageBallClearance', 'Cage-to-ball clearance'
    )
    cage_race_clearance = _non_negative(
        values, 'bearingCageRaceClearance', 'Cage-to-race clearance'
    )
    cage_radial_wall = _positive(
        values, 'bearingCageRadialWall', 'Cage radial wall'
    )
    cage_axial_thickness = _positive(
        values, 'bearingCageAxialThickness', 'Cage axial thickness'
    )
    cage_split_width = _non_negative(
        values, 'bearingCageSplitWidth', 'Cage split width'
    )
    axial_wall = _positive(
        values, 'bearingAxialWallThickness', 'Race axial wall'
    )

    ball_radius = ball_diameter / 2
    groove_radius = ball_radius + race_clearance
    cage_pocket_radius = ball_radius + cage_ball_clearance
    cage_half_span = cage_pocket_radius + cage_radial_wall

    if ring_gap >= ball_diameter:
        raise ValueError(
            'Bearing ring separation must be smaller than the ball diameter.'
        )

    return {
        'ball_count': ball_count,
        'ball_diameter': ball_diameter,
        'ball_radius': ball_radius,
        'groove_radius': groove_radius,
        'ring_gap': ring_gap,
        'cage_ball_clearance': cage_ball_clearance,
        'cage_race_clearance': cage_race_clearance,
        'cage_radial_wall': cage_radial_wall,
        'cage_axial_thickness': cage_axial_thickness,
        'cage_split_width': cage_split_width,
        'cage_pocket_radius': cage_pocket_radius,
        'cage_half_span': cage_half_span,
        'axial_wall': axial_wall,
    }


def _finish(common, pitch_radius, bore_radius, outer_radius, width):
    if bore_radius <= 0 or outer_radius <= bore_radius:
        raise ValueError(
            'Bearing outer diameter must be larger than its bore diameter.'
        )

    groove_radius = common['groove_radius']
    axial_wall = common['axial_wall']
    if width < 2 * (groove_radius + axial_wall):
        minimum_width = 2 * (groove_radius + axial_wall)
        raise ValueError(
            'Bearing width is too small for these balls. Use at least '
            '{:.3f} mm.'.format(minimum_width * 10)
        )

    inner_wall = pitch_radius - groove_radius - bore_radius
    outer_wall = outer_radius - pitch_radius - groove_radius
    if inner_wall <= 0 or outer_wall <= 0:
        raise ValueError(
            'The ball diameter leaves no material in one or both bearing races.'
        )

    cage_inner_radius = pitch_radius - common['cage_half_span']
    cage_outer_radius = pitch_radius + common['cage_half_span']
    relief_inner_radius = (
        cage_inner_radius - common['cage_race_clearance']
    )
    relief_outer_radius = (
        cage_outer_radius + common['cage_race_clearance']
    )

    minimum_bridge = 0.04  # 0.4 mm keeps each relieved printed race connected.
    if relief_inner_radius - bore_radius < minimum_bridge:
        raise ValueError(
            'The cage channel leaves less than 0.4 mm connecting the inner '
            'race. Increase the race wall or reduce cage clearances.'
        )
    if outer_radius - relief_outer_radius < minimum_bridge:
        raise ValueError(
            'The cage channel leaves less than 0.4 mm connecting the outer '
            'race. Increase the race wall or reduce cage clearances.'
        )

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
            'Bearing balls overlap at this pitch diameter. Use at most {} '
            'balls or reduce their diameter.'.format(maximum_count)
        )

    if common['cage_split_width'] >= chord - common['ball_diameter']:
        raise ValueError(
            'Cage split width is too large for the space between adjacent balls.'
        )

    result = dict(common)
    result.update({
        'bore_radius': bore_radius,
        'outer_radius': outer_radius,
        'width': width,
        'pitch_radius': pitch_radius,
        'inner_race_outer_radius': (
            pitch_radius - common['ring_gap'] / 2
        ),
        'outer_race_inner_radius': (
            pitch_radius + common['ring_gap'] / 2
        ),
        'inner_wall': inner_wall,
        'outer_wall': outer_wall,
        'cage_inner_radius': cage_inner_radius,
        'cage_outer_radius': cage_outer_radius,
        'relief_inner_radius': relief_inner_radius,
        'relief_outer_radius': relief_outer_radius,
        'ball_chord': chord,
    })
    return result


def derive_standalone(values):
    """Size a bearing from explicit bore, outside diameter, and width."""
    common = _common(values)
    bore_radius = _positive(
        values, 'standaloneBearingBoreDiameter', 'Standalone bearing bore'
    ) / 2
    outer_radius = _positive(
        values, 'standaloneBearingOuterDiameter',
        'Standalone bearing outside diameter',
    ) / 2
    width = _positive(
        values, 'standaloneBearingWidth', 'Standalone bearing width'
    )
    pitch_radius = (bore_radius + outer_radius) / 2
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
    """Size one eccentric bearing row for the dual-disc camshaft."""
    common = _common(values)
    race_wall = _positive(
        values, 'camWallThickness', 'Cam / bearing race wall'
    )
    pitch_radius = (
        shaft_bore_radius + eccentricity + race_wall
        + common['groove_radius']
    )
    outer_radius = pitch_radius + common['groove_radius'] + race_wall

    # The local bearing bore is an envelope around the off-centre shaft bore.
    local_bore_radius = shaft_bore_radius + eccentricity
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
