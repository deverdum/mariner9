import math
import unittest

from mariner9.flight import _phase_at
from mariner9.physics import (
    burn_duration,
    capture_delta_v,
    circularization_delta_v,
    hohmann_transfer,
    parking_escape_delta_v,
    phase_angle,
)


class OrbitalMathTests(unittest.TestCase):
    def test_circularization_of_existing_circle_is_zero(self):
        self.assertAlmostEqual(circularization_delta_v(3.5e12, 700_000, 700_000), 0)

    def test_outward_transfer_has_positive_excess_and_half_ellipse_time(self):
        excess, duration = hohmann_transfer(1.17e18, 13.6e9, 20.7e9)
        self.assertGreater(excess, 0)
        self.assertAlmostEqual(duration, math.pi * math.sqrt(((13.6e9 + 20.7e9) / 2) ** 3 / 1.17e18))
        self.assertGreater(phase_angle(1.17e18, 20.7e9, duration), 0)

    def test_escape_burn_is_positive(self):
        self.assertGreater(parking_escape_delta_v(3.5e12, 700_000, 900), 0)

    def test_capture_burn_is_retrograde(self):
        self.assertLess(capture_delta_v(3e11, 500_000, -1_000_000, 2_000_000), 0)

    def test_burn_duration_scales_with_delta_v(self):
        self.assertGreater(burn_duration(500, 100_000, 300, 10_000), burn_duration(100, 100_000, 300, 10_000))

    def test_phase_angle_uses_prograde_direction(self):
        class Orbit:
            def __init__(self, offset):
                self.offset = offset

            def position_at(self, ut, frame):
                angle = self.offset + ut / 100_000
                return (math.cos(angle), math.sin(angle), 0)

        class Body:
            def __init__(self, offset):
                self.orbit = Orbit(offset)

        self.assertAlmostEqual(_phase_at(Body(0), Body(math.pi / 4), 0, None), math.pi / 4)


if __name__ == "__main__":
    unittest.main()
