"""A release-aware, single-risky-asset backtest. Standard library only."""
from dataclasses import dataclass
from math import isfinite
from random import Random

WEIGHTS = {"recovery": .85, "overheat": .55, "stagflation": .20, "recession": .15}


@dataclass(frozen=True)
class Observation:
    period: int       # economic period described by the observation
    available: int    # first open when it is legal to use it
    growth: float
    inflation: float

    def __post_init__(self):
        if not (0 <= self.period <= self.available):
            raise ValueError("release predates the observed period")
        if not all(map(isfinite, (self.growth, self.inflation))):
            raise ValueError("missing macro input")


@dataclass(frozen=True)
class Row:
    period: int
    source_period: int | None
    available: int | None
    target: float
    turnover: float
    cost: float
    nav: float
    drawdown: float


def regime(obs):
    if obs.growth >= 0:
        return "overheat" if obs.inflation >= 0 else "recovery"
    return "stagflation" if obs.inflation >= 0 else "recession"


def synthetic(n=120, seed=7, delay=2):
    """Invent a current-period link on purpose, so leaking it is attractive."""
    if n <= 0 or delay < 0:
        raise ValueError("invalid horizon or publication delay")
    rng = Random(seed)
    growth = inflation = 0.
    observations, returns = [], []
    for i in range(n):
        growth = .55 * growth + rng.gauss(0, 1)
        inflation = .45 * inflation + rng.gauss(0, 1)
        observations.append(Observation(i, i + delay, growth, inflation))
        returns.append(.002 + .016 * growth - .006 * inflation + rng.gauss(0, .032))
    return observations, returns


def trade(previous, target, rate):
    """Return signed risky trade and fee, both as fractions of pre-trade NAV."""
    # previous + x = target * (1 - rate * abs(x)).
    sign = 1 if target >= previous else -1
    x = (target - previous) / (1 + sign * rate * target)
    return x, abs(x) * rate


def simulate(observations, returns, mode="asof", bps=10):
    """Rebalance at the open, then earn the period return. Cash earns zero."""
    if mode not in {"asof", "leaky", "fixed"} or not 0 <= bps < 10000:
        raise ValueError("check mode and one-way transaction cost")
    obs = list(observations)
    if len({o.period for o in obs}) != len(obs):
        raise ValueError("one release per period required")
    # Negative control only: make each release available before it was published.
    def visible_at(o):
        return o.period if mode == "leaky" else o.available

    events = iter(sorted(obs, key=visible_at))
    pending = next(events, None)
    newest = None
    nav = peak = 1.
    weight = 0.
    rows = []
    for t, r in enumerate(returns):
        if not isfinite(r) or r <= -1:
            raise ValueError("invalid period return")
        while pending and visible_at(pending) <= t:
            if newest is None or pending.period > newest.period:
                newest = pending
            pending = next(events, None)
        source = newest if mode != "fixed" else None
        target = .45 if mode == "fixed" else WEIGHTS[regime(source)] if source else 0.
        if mode == "asof" and source and source.available > t:
            raise RuntimeError("future observation reached the rebalance")
        x, cost = trade(weight, target, bps / 10000)
        nav *= (1 - cost) * (1 + target * r)
        weight = target * (1 + r) / (1 + target * r)
        peak = max(peak, nav)
        rows.append(Row(t, source.period if source else None,
                        source.available if source else None, target,
                        abs(x), cost, nav, nav / peak - 1))
    return rows


def violations(rows):
    return sum(row.available is not None and row.available > row.period for row in rows)
