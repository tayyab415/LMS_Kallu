"""Split definitions. Seeds are fixed in PROTOCOL.md before any candidate run.

The holdout split is locked. Only the CLI passes the key, and only after
``--confirm-holdout``. Tests and dev runs must never build it.
"""
from __future__ import annotations

from dataclasses import dataclass

from .population import PopulationConfig, build_population
from .world import WorldConfig, build_world


@dataclass(frozen=True)
class SplitSpec:
    name: str
    world: WorldConfig
    population: PopulationConfig


SPLITS = {
    "dev": SplitSpec(
        "dev",
        WorldConfig(seed=20261218, n_domains=8, skills_per_domain=(6, 9), n_courses=28),
        PopulationConfig(seed=1218001, n_per_cohort=60),
    ),
    "holdout": SplitSpec(
        "holdout",
        WorldConfig(seed=90417, n_domains=9, skills_per_domain=(5, 10), n_courses=34,
                    lessons_per_course=(3, 8), cross_domain_p=0.22, duration_median=380.0),
        PopulationConfig(seed=90418, n_per_cohort=80, noise_scale=1.1),
    ),
    "test": SplitSpec(
        "test",
        WorldConfig(seed=7, n_domains=5, skills_per_domain=(5, 7), n_courses=16),
        PopulationConfig(seed=8, n_per_cohort=10),
    ),
}


class HoldoutLocked(RuntimeError):
    pass


_HOLDOUT_KEY = object()


def load_split(name, *, holdout_key=None, n_per_cohort=None):
    if name not in SPLITS:
        raise KeyError(f"unknown split {name!r}; choose from {sorted(SPLITS)}")
    if name == "holdout" and holdout_key is not _HOLDOUT_KEY:
        raise HoldoutLocked("holdout is locked; run the CLI with --confirm-holdout")
    spec = SPLITS[name]
    pop_cfg = spec.population
    if n_per_cohort is not None:
        if name == "holdout":
            raise HoldoutLocked("holdout size is fixed")
        pop_cfg = PopulationConfig(**{**pop_cfg.__dict__, "n_per_cohort": n_per_cohort})
    world = build_world(spec.world)
    learners = build_population(world, pop_cfg)
    return spec, world, learners, pop_cfg
