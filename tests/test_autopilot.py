import unittest
from types import SimpleNamespace
from unittest.mock import patch

from mariner9.flight import execute_node


class AutoPilotCompatibilityTests(unittest.TestCase):
    def test_maneuver_engages_current_krpc_autopilot_api(self):
        frame = object()
        autopilot = SimpleNamespace(engaged=False, reference_frame=None, target_direction=None)
        control = SimpleNamespace(throttle=1)
        vessel = SimpleNamespace(
            control=control,
            auto_pilot=autopilot,
            available_thrust=100_000,
            specific_impulse=300,
            mass=10_000,
        )
        node = SimpleNamespace(delta_v=100, reference_frame=frame)

        with patch("mariner9.flight._wait_until", side_effect=TimeoutError("stop before burn")):
            with self.assertRaisesRegex(TimeoutError, "stop before burn"):
                execute_node(None, vessel, node)

        self.assertIs(autopilot.reference_frame, frame)
        self.assertEqual(autopilot.target_direction, (0, 1, 0))
        self.assertTrue(autopilot.engaged)
        self.assertEqual(control.throttle, 0)


if __name__ == "__main__":
    unittest.main()
