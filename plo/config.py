"""Settings from config.toml. `stack_bb` is the only thing that changes between depths."""
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config.toml"


@dataclass(frozen=True)
class Config:
    seats: tuple
    small_blind: float
    big_blind: float
    stack_bb: float
    all_in_fraction: float
    max_callers: int
    limps: bool
    sb_may_complete: bool
    limps_count_toward_cap: bool
    spr_reference: float
    realization: tuple          # (out of position row, in position row); see plo/realization.py


def load(path=DEFAULT_PATH, **overrides):
    with open(path, "rb") as f:
        raw = tomllib.load(f)
    g, a = raw["game"], raw["actions"]
    for key in ("ante", "rake"):
        if g.get(key, 0):
            raise SystemExit(f"config.toml sets {key} = {g[key]}, but the solver does not model {key} yet; set it to 0")
    depth = str(int(overrides.get("stack_bb", g["stack_bb"])))
    table = raw["realization"].get(depth)
    values = dict(
        seats=tuple(g["seats"]),
        small_blind=g["small_blind"],
        big_blind=g["big_blind"],
        stack_bb=g["stack_bb"],
        all_in_fraction=a["all_in_at_stack_fraction"],
        max_callers=a["max_callers_per_raise"],
        limps=a["limps"],
        sb_may_complete=a["sb_may_complete"],
        limps_count_toward_cap=a["limps_count_toward_cap"],
        spr_reference=raw["realization"]["spr_reference"],
        realization=None if table is None else (tuple(table["oop"]), tuple(table["ip"])),
    )
    values.update(overrides)
    return Config(**values)
