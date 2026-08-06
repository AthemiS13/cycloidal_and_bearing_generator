"""Pure geometry and validation helpers for the cycloidal-drive generator.

Fusion stores lengths internally in centimetres.  These helpers deliberately
do not attach units; callers must pass every length in one consistent unit.
"""

import math

try:
    from . import bearing_geometry
except ImportError:
    import bearing_geometry


def get_point(t, pin_circle_radius, ring_roller_radius, eccentricity, ring_pin_count):
    """Return one point on the ring-roller-offset cycloidal disc profile."""
    contact_angle = math.atan2(
        math.sin((1 - ring_pin_count) * t),
        (pin_circle_radius / (eccentricity * ring_pin_count))
        - math.cos((1 - ring_pin_count) * t),
    )
    x = (
        pin_circle_radius * math.cos(t)
        - ring_roller_radius * math.cos(t + contact_angle)
        - eccentricity * math.cos(ring_pin_count * t)
    )
    y = (
        -pin_circle_radius * math.sin(t)
        + ring_roller_radius * math.sin(t + contact_angle)
        + eccentricity * math.sin(ring_pin_count * t)
    )
    return x, y


def get_distance(point_a, point_b):
    """Return the planar distance between two ``(x, y)`` points."""
    return math.hypot(point_a[0] - point_b[0], point_a[1] - point_b[1])


def require_whole_number(value, label, minimum):
    """Validate and return an integer-valued command input."""
    rounded = int(round(value))
    if abs(value - rounded) > 1e-6 or rounded < minimum:
        raise ValueError('{} must be a whole number of at least {}.'.format(label, minimum))
    return rounded


def minimum_profile_radius(pin_circle_radius, ring_roller_radius, eccentricity, ring_pin_count):
    """Numerically estimate the smallest radius of the generated disc edge."""
    sample_count = max(720, ring_pin_count * 80)
    return min(
        math.hypot(*get_point(
            2 * math.pi * index / sample_count,
            pin_circle_radius,
            ring_roller_radius,
            eccentricity,
            ring_pin_count,
        ))
        for index in range(sample_count)
    )


def derive_dimensions(values):
    """Validate command inputs and return all dimensions needed by Fusion."""
    ring_pin_count = require_whole_number(values['ringPinCount'], 'Ring pin count', 3)
    output_pin_count = require_whole_number(values['outputPinCount'], 'Output roller count', 3)

    positive_inputs = (
        ('discThickness', 'Disc thickness'),
        ('pinCircleRadius', 'Ring pin-circle radius'),
        ('shaftDiameter', 'Shaft diameter'),
        ('camWallThickness', 'Cam minimum wall thickness'),
        ('outputPinDiameter', 'Output roller diameter'),
        ('outputPinCircleDiameter', 'Output roller PCD'),
    )
    for key, label in positive_inputs:
        if values[key] <= 0:
            raise ValueError('{} must be greater than zero.'.format(label))

    non_negative_inputs = (
        ('discGap', 'Disc gap'),
        ('shaftRadialClearance', 'Shaft radial clearance'),
        ('camRadialClearance', 'Cam radial clearance'),
        ('outputHoleRadialClearance', 'Output-hole radial clearance'),
    )
    for key, label in non_negative_inputs:
        if values[key] < 0:
            raise ValueError('{} cannot be negative.'.format(label))

    eccentricity_ratio = values['eccentricityRatio']
    if eccentricity_ratio <= 0:
        raise ValueError('Eccentricity ratio must be greater than zero.')

    radius = values['pinCircleRadius']
    # Preserve the roller sizing used by the original generator.
    ring_roller_radius = math.pi * radius / (2 * ring_pin_count)
    eccentricity = eccentricity_ratio * ring_roller_radius
    if eccentricity >= radius / ring_pin_count:
        maximum_ratio = (radius / ring_pin_count) / ring_roller_radius
        raise ValueError(
            'Eccentricity is too large for this pin count. '
            'Use an eccentricity ratio below {:.3f}.'.format(maximum_ratio)
        )

    shaft_bore_radius = values['shaftDiameter'] / 2 + values['shaftRadialClearance']
    integrated_bearings = bool(values.get('integratedBearings', False))
    bearing_dimensions = None
    if integrated_bearings:
        bearing_dimensions = bearing_geometry.derive_integrated(
            values,
            eccentricity,
            shaft_bore_radius,
            values['discThickness'],
            values['discGap'],
        )
        cam_base_radius = bearing_dimensions['sleeve_outer_radius']
        cam_outer_radius = bearing_dimensions['outer_radius']
    else:
        cam_base_radius = shaft_bore_radius + values['camWallThickness']
        cam_outer_radius = (
            shaft_bore_radius + eccentricity + values['camWallThickness']
        )
    disc_bore_radius = cam_outer_radius + values['camRadialClearance']

    output_pin_radius = values['outputPinDiameter'] / 2
    output_hole_radius = (
        output_pin_radius + eccentricity + values['outputHoleRadialClearance']
    )
    output_circle_radius = values['outputPinCircleDiameter'] / 2
    profile_root_radius = minimum_profile_radius(
        radius, ring_roller_radius, eccentricity, ring_pin_count
    )

    if disc_bore_radius >= profile_root_radius:
        raise ValueError(
            'The shaft and eccentric cam are too large for this cycloidal disc. '
            'Increase the ring pin-circle radius or reduce the shaft/cam dimensions.'
        )

    minimum_output_pcd = 2 * (disc_bore_radius + output_hole_radius)
    if bearing_dimensions:
        minimum_output_pcd = max(
            minimum_output_pcd,
            2 * (
                bearing_dimensions['shoulder_outer_radius']
                + output_pin_radius
            ),
        )
    maximum_output_pcd = 2 * (profile_root_radius - output_hole_radius)
    if minimum_output_pcd >= maximum_output_pcd:
        raise ValueError(
            'No output roller PCD fits this bearing and cycloidal disc: it '
            'would need to be more than {:.3f} mm but less than {:.3f} mm. '
            'Increase Ring pin-circle radius, use smaller bearing balls, or '
            'reduce shaft/cam dimensions.'.format(
                minimum_output_pcd * 10, maximum_output_pcd * 10
            )
        )

    if output_circle_radius - output_hole_radius <= disc_bore_radius:
        minimum_pcd = 2 * (disc_bore_radius + output_hole_radius)
        raise ValueError(
            'The output holes intersect the cam bore. Increase Output roller PCD '
            'to more than {:.3f} mm, use smaller bearing balls, or enlarge the '
            'drive.'.format(minimum_pcd * 10)
        )

    if (
        bearing_dimensions
        and output_circle_radius - output_pin_radius
        <= bearing_dimensions['shoulder_outer_radius']
    ):
        minimum_pcd = 2 * (
            bearing_dimensions['shoulder_outer_radius'] + output_pin_radius
        )
        raise ValueError(
            'The output rollers intersect the bearing shoulders. Increase '
            'Output roller PCD to more than {:.3f} mm, use smaller balls, or '
            'enlarge the drive.'.format(minimum_pcd * 10)
        )

    if output_circle_radius + output_hole_radius >= profile_root_radius:
        maximum_pcd = 2 * (profile_root_radius - output_hole_radius)
        raise ValueError(
            'The output holes intersect the cycloidal edge. Reduce Output roller PCD '
            'to less than {:.3f} mm, reduce the roller diameter, or enlarge the '
            'drive.'.format(maximum_pcd * 10)
        )

    adjacent_spacing = 2 * output_circle_radius * math.sin(math.pi / output_pin_count)
    if adjacent_spacing <= 2 * output_hole_radius:
        raise ValueError(
            'Adjacent output holes overlap. Use fewer/smaller rollers or a larger PCD.'
        )

    return {
        'ring_pin_count': ring_pin_count,
        'disc_lobe_count': ring_pin_count - 1,
        'output_pin_count': output_pin_count,
        'ring_roller_radius': ring_roller_radius,
        'eccentricity': eccentricity,
        'disc_phase_angle': math.pi / (ring_pin_count - 1),
        'shaft_bore_radius': shaft_bore_radius,
        'cam_base_radius': cam_base_radius,
        'cam_outer_radius': cam_outer_radius,
        'integrated_bearings': integrated_bearings,
        'bearing_dimensions': bearing_dimensions,
        'disc_bore_radius': disc_bore_radius,
        'output_pin_radius': output_pin_radius,
        'output_hole_radius': output_hole_radius,
        'output_circle_radius': output_circle_radius,
        'profile_root_radius': profile_root_radius,
        'stack_height': 2 * values['discThickness'] + values['discGap'],
    }


def create_lobe_points(pin_circle_radius, ring_roller_radius, eccentricity, ring_pin_count):
    """Generate an adaptively spaced point list for one cycloidal lobe."""
    max_distance = 0.25 * ring_roller_radius
    min_distance = 0.5 * max_distance
    end_t = 2 * math.pi / (ring_pin_count - 1)
    end_point = get_point(
        end_t, pin_circle_radius, ring_roller_radius, eccentricity, ring_pin_count
    )

    current_t = 0.0
    step = math.pi / ring_pin_count
    current_point = get_point(
        0.0, pin_circle_radius, ring_roller_radius, eccentricity, ring_pin_count
    )
    points = [current_point]

    for _ in range(10000):
        if not (
            (get_distance(current_point, end_point) > max_distance or current_t < end_t / 2)
            and current_t < end_t
        ):
            break

        candidate = get_point(
            current_t + step,
            pin_circle_radius,
            ring_roller_radius,
            eccentricity,
            ring_pin_count,
        )
        distance = get_distance(current_point, candidate)
        adjustment = step / 2
        last_too_big = False
        last_too_small = False

        for _ in range(100):
            if min_distance <= distance <= max_distance:
                break
            if distance > max_distance:
                if last_too_small:
                    adjustment /= 2
                last_too_small = False
                last_too_big = True
                adjustment = min(adjustment, step / 2)
                step -= adjustment
            else:
                if last_too_big:
                    adjustment /= 2
                last_too_small = True
                last_too_big = False
                step += adjustment

            candidate = get_point(
                current_t + step,
                pin_circle_radius,
                ring_roller_radius,
                eccentricity,
                ring_pin_count,
            )
            distance = get_distance(current_point, candidate)
        else:
            raise RuntimeError('Cycloidal point spacing did not converge.')

        current_t += step
        current_point = candidate
        points.append(current_point)
    else:
        raise RuntimeError('Cycloidal lobe generation exceeded its iteration limit.')

    points.append(end_point)
    return points
