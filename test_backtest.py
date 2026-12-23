import unittest
from dataclasses import replace

from backtest import Observation, regime, simulate, synthetic, trade, violations


class BacktestTest(unittest.TestCase):
    def setUp(self):
        self.obs, self.r = synthetic()

    def test_release_gate_and_negative_control(self):
        rows = simulate(self.obs, self.r)
        self.assertEqual(violations(rows), 0)
        self.assertEqual(violations(simulate(self.obs, self.r, "leaky")), len(self.r))
        self.assertEqual([row.source_period for row in rows[:4]], [None, None, 0, 1])
        self.assertEqual(rows[1].nav, 1.)

    def test_future_revision_cannot_change_earlier_decisions(self):
        changed = list(self.obs)
        changed[20] = replace(changed[20], growth=-changed[20].growth)
        original = simulate(self.obs, self.r)
        revised = simulate(changed, self.r)
        self.assertEqual(original[:22], revised[:22])
        self.assertNotEqual(original[22].target, revised[22].target)

    def test_no_delay_removes_the_gap(self):
        obs, returns = synthetic(delay=0)
        self.assertEqual(simulate(obs, returns), simulate(obs, returns, "leaky"))

    def test_late_stale_release_does_not_replace_a_newer_observation(self):
        obs = [Observation(1, 2, 1., -1.), Observation(0, 3, -1., 1.)]
        self.assertEqual(simulate(obs, [0.] * 4)[3].source_period, 1)

    def test_costs_conserve_wealth_on_buys_and_sells(self):
        for initial, target in [(0., .85), (.93, .2), (.45, .45)]:
            x, fee = trade(initial, target, .005)
            self.assertAlmostEqual((initial + x) / (1 - fee), target)
            self.assertAlmostEqual(fee, .005 * abs(x))

    def test_drift_creates_turnover_at_constant_target(self):
        a, b = simulate([], [.1, 0.], "fixed", bps=0)
        self.assertAlmostEqual(a.nav, 1.045)
        self.assertAlmostEqual(b.turnover, .45 * 1.1 / 1.045 - .45)
        self.assertEqual(a.nav, b.nav)

    def test_costs_reduce_final_nav(self):
        gross = simulate(self.obs, self.r, bps=0)
        net = simulate(self.obs, self.r, bps=10)
        self.assertLess(net[-1].nav, gross[-1].nav)

    def test_regime_boundaries(self):
        for g, i, expected in [(0, 0, "overheat"), (1, -1, "recovery"),
                               (-1, 0, "stagflation"), (-1, -1, "recession")]:
            self.assertEqual(regime(Observation(0, 1, g, i)), expected)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            Observation(4, 3, 0., 0.)
        with self.assertRaises(ValueError):
            Observation(0, 1, float("nan"), 0.)
        with self.assertRaises(ValueError):
            simulate(self.obs * 2, self.r)
        with self.assertRaises(ValueError):
            simulate([], [-1.])


if __name__ == "__main__":
    unittest.main()
