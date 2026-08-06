import math
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / 'interactiveCycloidal'))

import geometry


def default_values():
    # Fusion internal units: centimetres.
    return {
        'discThickness': 0.635,
        'discGap': 0.100,
        'pinCircleRadius': 5.000,
        'ringPinCount': 50.0,
        'eccentricityRatio': 0.5,
        'shaftDiameter': 2.800,
        'shaftRadialClearance': 0.000,
        'camWallThickness': 0.300,
        'camRadialClearance': 0.010,
        'outputPinCount': 6.0,
        'outputPinDiameter': 0.600,
        'outputPinCircleDiameter': 5.000,
        'outputHoleRadialClearance': 0.010,
    }


class GeometryTests(unittest.TestCase):
    def test_default_assembly_dimensions(self):
        result = geometry.derive_dimensions(default_values())
        expected_eccentricity = math.pi * 5.0 / (2 * 50) * 0.5

        self.assertEqual(result['disc_lobe_count'], 49)
        self.assertEqual(result['output_pin_count'], 6)
        self.assertAlmostEqual(result['eccentricity'], expected_eccentricity)
        self.assertAlmostEqual(result['disc_phase_angle'], math.pi / 49)
        self.assertAlmostEqual(result['stack_height'], 1.37)

    def test_output_hole_absorbs_full_eccentric_orbit(self):
        values = default_values()
        result = geometry.derive_dimensions(values)
        expected_hole_radius = (
            values['outputPinDiameter'] / 2
            + result['eccentricity']
            + values['outputHoleRadialClearance']
        )
        self.assertAlmostEqual(result['output_hole_radius'], expected_hole_radius)

    def test_cam_contains_requested_shaft_with_minimum_wall(self):
        values = default_values()
        result = geometry.derive_dimensions(values)
        minimum_wall = (
            result['cam_outer_radius']
            - result['eccentricity']
            - result['shaft_bore_radius']
        )
        self.assertAlmostEqual(minimum_wall, values['camWallThickness'])

    def test_rejects_output_holes_that_hit_cam_bore(self):
        values = default_values()
        values['outputPinCircleDiameter'] = 4.0
        with self.assertRaisesRegex(ValueError, 'intersect the cam bore'):
            geometry.derive_dimensions(values)

    def test_counts_must_be_whole_numbers(self):
        values = default_values()
        values['outputPinCount'] = 6.5
        with self.assertRaisesRegex(ValueError, 'whole number'):
            geometry.derive_dimensions(values)

    def test_lobe_point_generation_has_expected_endpoints(self):
        values = default_values()
        result = geometry.derive_dimensions(values)
        points = geometry.create_lobe_points(
            values['pinCircleRadius'],
            result['ring_roller_radius'],
            result['eccentricity'],
            result['ring_pin_count'],
        )
        expected_start = geometry.get_point(
            0.0,
            values['pinCircleRadius'],
            result['ring_roller_radius'],
            result['eccentricity'],
            result['ring_pin_count'],
        )
        expected_end = geometry.get_point(
            2 * math.pi / result['disc_lobe_count'],
            values['pinCircleRadius'],
            result['ring_roller_radius'],
            result['eccentricity'],
            result['ring_pin_count'],
        )
        self.assertGreater(len(points), 3)
        self.assertEqual(points[0], expected_start)
        self.assertEqual(points[-1], expected_end)


if __name__ == '__main__':
    unittest.main()
