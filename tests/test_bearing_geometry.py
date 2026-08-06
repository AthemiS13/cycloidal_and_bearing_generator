import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / 'interactiveCycloidal'))

import bearing_geometry
import geometry


def bearing_values():
    # Fusion internal units: centimetres. These are the simple X1C FDM preset.
    return {
        'bearingBallDiameter': 0.595,
        'bearingBallCount': 12.0,
        'bearingRaceClearance': 0.020,
        'bearingRaceSeparation': 0.200,
        'bearingAxialWallThickness': 0.080,
        'bearingCageBallClearance': 0.025,
        'bearingCageRaceClearance': 0.030,
        'bearingCageSplitWidth': 0.100,
        'bearingCageSlotOffset': 0.200,
        'bearingShoulderThickness': 0.040,
        'bearingShoulderWidth': 0.100,
        'bearingAxialClearance': 0.010,
        'standaloneBearingBoreDiameter': 1.500,
        'standaloneBearingPitchDiameter': 4.000,
        'standaloneBearingOuterDiameter': 5.000,
        'standaloneBearingWidth': 0.800,
        'standaloneBearingMinimumRaceWall': 0.100,
        'camWallThickness': 0.300,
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
        'shaftRadialClearance': 0.015,
        'camRadialClearance': 0.020,
        'outputPinCount': 6.0,
        'outputPinDiameter': 0.600,
        'outputPinCircleDiameter': 6.500,
        'outputHoleRadialClearance': 0.020,
        'integratedBearings': True,
    })
    return values


class BearingGeometryTests(unittest.TestCase):
    def test_standalone_uses_feature_script_ball_pitch_diameter(self):
        dimensions = bearing_geometry.derive_standalone(bearing_values())
        self.assertAlmostEqual(dimensions['ball_diameter'], 0.595)
        self.assertEqual(dimensions['ball_count'], 12)
        self.assertAlmostEqual(dimensions['bore_radius'], 0.75)
        self.assertAlmostEqual(dimensions['pitch_radius'], 2.0)
        self.assertAlmostEqual(dimensions['outer_radius'], 2.5)
        self.assertAlmostEqual(dimensions['groove_radius'], 0.3175)
        self.assertAlmostEqual(dimensions['inner_race_outer_radius'], 1.9)
        self.assertAlmostEqual(dimensions['outer_race_inner_radius'], 2.1)
        self.assertGreater(dimensions['inner_wall'], 0.1)
        self.assertGreater(dimensions['outer_wall'], 0.1)

    def test_cage_stays_between_the_two_races(self):
        dimensions = bearing_geometry.derive_standalone(bearing_values())
        self.assertGreater(
            dimensions['cage_inner_radius'],
            dimensions['inner_race_outer_radius'],
        )
        self.assertLess(
            dimensions['cage_outer_radius'],
            dimensions['outer_race_inner_radius'],
        )
        self.assertAlmostEqual(dimensions['cage_pocket_radius'], 0.3225)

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

    def test_disc_width_must_leave_axial_race_walls(self):
        values = bearing_values()
        with self.assertRaisesRegex(ValueError, 'width is too small'):
            bearing_geometry.derive_integrated(
                values,
                eccentricity=0.08,
                shaft_bore_radius=1.4,
                disc_width=0.60,
                disc_gap=0.10,
            )

    def test_small_gearbox_rejects_595_ball_collision(self):
        values = gearbox_values()
        values.update({
            'pinCircleRadius': 3.0,
            'ringPinCount': 25.0,
            'outputPinCircleDiameter': 4.3,
            'outputPinDiameter': 0.3,
        })
        with self.assertRaisesRegex(
            ValueError,
            'No output roller PCD|cam bore|bearing shoulders|cycloidal disc',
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