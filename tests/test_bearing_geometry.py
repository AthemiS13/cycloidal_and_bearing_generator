import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / 'interactiveCycloidal'))

import bearing_geometry
import geometry


def bearing_values():
    # Fusion internal units: centimetres.
    return {
        'bearingBallDiameter': 0.595,
        'bearingBallCount': 12.0,
        'bearingRaceClearance': 0.0025,
        'bearingRingGap': 0.020,
        'bearingAxialWallThickness': 0.050,
        'bearingCageBallClearance': 0.015,
        'bearingCageRaceClearance': 0.010,
        'bearingCageRadialWall': 0.050,
        'bearingCageAxialThickness': 0.100,
        'bearingCageSplitWidth': 0.100,
        'bearingShoulderThickness': 0.040,
        'bearingShoulderWidth': 0.100,
        'bearingAxialClearance': 0.010,
        'standaloneBearingBoreDiameter': 1.500,
        'standaloneBearingOuterDiameter': 6.000,
        'standaloneBearingWidth': 0.800,
        'standaloneBearingMinimumRaceWall': 0.100,
        'camWallThickness': 0.200,
    }


def gearbox_values():
    values = bearing_values()
    values.update({
        'discThickness': 1.000,
        'discGap': 0.100,
        'pinCircleRadius': 5.000,
        'ringPinCount': 50.0,
        'eccentricityRatio': 0.5,
        'shaftDiameter': 2.800,
        'shaftRadialClearance': 0.000,
        'camRadialClearance': 0.010,
        'outputPinCount': 6.0,
        'outputPinDiameter': 0.600,
        'outputPinCircleDiameter': 6.500,
        'outputHoleRadialClearance': 0.010,
        'integratedBearings': True,
    })
    return values


class BearingGeometryTests(unittest.TestCase):
    def test_standalone_bearing_uses_requested_595_balls(self):
        dimensions = bearing_geometry.derive_standalone(bearing_values())
        self.assertAlmostEqual(dimensions['ball_diameter'], 0.595)
        self.assertEqual(dimensions['ball_count'], 12)
        self.assertAlmostEqual(dimensions['bore_radius'], 0.75)
        self.assertAlmostEqual(dimensions['outer_radius'], 3.0)
        self.assertGreater(dimensions['inner_wall'], 0.1)
        self.assertGreater(dimensions['outer_wall'], 0.1)

    def test_integrated_raceways_share_each_eccentric_center(self):
        values = gearbox_values()
        dimensions = geometry.derive_dimensions(values)
        bearing = dimensions['bearing_dimensions']
        expected_pitch = (
            dimensions['shaft_bore_radius']
            + dimensions['eccentricity']
            + values['camWallThickness']
            + bearing['groove_radius']
        )
        self.assertTrue(dimensions['integrated_bearings'])
        self.assertAlmostEqual(bearing['pitch_radius'], expected_pitch)
        self.assertAlmostEqual(
            dimensions['cam_outer_radius'], bearing['outer_radius']
        )

    def test_disc_width_must_leave_axial_race_shoulders(self):
        values = bearing_values()
        with self.assertRaisesRegex(ValueError, 'width is too small'):
            bearing_geometry.derive_integrated(
                values,
                eccentricity=0.08,
                shaft_bore_radius=1.4,
                disc_width=0.60,
                disc_gap=0.10,
            )

    def test_small_gearbox_rejects_595_ball_shoulder_collision(self):
        values = gearbox_values()
        values.update({
            'pinCircleRadius': 3.0,
            'ringPinCount': 25.0,
            'outputPinCircleDiameter': 4.3,
            'outputPinDiameter': 0.3,
        })
        with self.assertRaisesRegex(
            ValueError, 'No output roller PCD|cam bore|bearing shoulders|cycloidal disc'
        ):
            geometry.derive_dimensions(values)

    def test_center_shoulders_fit_inside_disc_gap(self):
        values = bearing_values()
        values['bearingShoulderThickness'] = 0.05
        with self.assertRaisesRegex(ValueError, 'Disc gap is too small'):
            bearing_geometry.derive_integrated(
                values,
                eccentricity=0.08,
                shaft_bore_radius=1.4,
                disc_width=1.0,
                disc_gap=0.10,
            )


if __name__ == '__main__':
    unittest.main()
