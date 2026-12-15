"""Per-source trust as pure Beta functions. One loss never zeroes a source."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Trust:
    alpha: float
    beta: float

    @property
    def mean(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    @property
    def n(self) -> float:
        return self.alpha + self.beta

    def weight(self, wmin: float = 0.2, wmax: float = 1.0) -> float:
        return round(wmin + (wmax - wmin) * self.mean, 4)


def update(t: Trust, win: bool, smoothing: float = 1.0) -> Trust:
    """A closed trade that beat the cost hurdle (and SPY, where known) is a win for its
    source(s). Smoothing keeps the prior influential so a single loss can't zero it."""
    if win:
        return Trust(t.alpha + smoothing, t.beta)
    return Trust(t.alpha, t.beta + smoothing)
