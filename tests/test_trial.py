import unittest

from leak_tester.config import STAGES, TOTAL_MS
from leak_tester.domain import Outcome, Scenario, State, Trial
from leak_tester.simulator import Simulator


class TrialTests(unittest.TestCase):
    def test_lifecycle(self):
        trial = Trial()
        self.assertFalse(trial.cancel())
        self.assertTrue(trial.start())
        self.assertFalse(trial.start())
        self.assertTrue(trial.finish(Outcome.PASSED))
        self.assertEqual(trial.state, State.FINISHED)
        self.assertFalse(trial.start())
        self.assertFalse(trial.cancel())
        self.assertEqual(trial.outcome, Outcome.PASSED)

    def test_can_cancel_in_every_stage(self):
        elapsed = 0
        for stage in STAGES:
            with self.subTest(stage=stage.label):
                self.assertEqual(Simulator().sample(Scenario.PASS, elapsed).stage, stage.label)
                trial = Trial()
                self.assertTrue(trial.start())
                self.assertTrue(trial.cancel())
                self.assertFalse(trial.finish(Outcome.PASSED))
                self.assertEqual(trial.outcome, Outcome.CANCELLED)
            elapsed += stage.duration_ms

    def test_demo_scenarios_are_deterministic(self):
        simulator = Simulator()
        for scenario, end, outcome in (
            (Scenario.PASS, TOTAL_MS, Outcome.PASSED),
            (Scenario.FAIL, TOTAL_MS, Outcome.FAILED),
            (Scenario.ERROR, TOTAL_MS // 2, Outcome.ERROR),
        ):
            with self.subTest(scenario=scenario):
                self.assertIsNone(simulator.sample(scenario, end - 1).outcome)
                sample = simulator.sample(scenario, end)
                self.assertEqual(sample.outcome, outcome)
                self.assertEqual(sample, simulator.sample(scenario, end))
