"""Load project settings from configs/config.toml."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Config:
    seed: int
    horizon_days: int
    feature_windows: tuple[int, ...]
    export_dir: Path


def load_config(path: Path = ROOT / "configs" / "config.toml") -> Config:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    return Config(
        seed=raw["seed"],
        horizon_days=raw["horizon_days"],
        feature_windows=tuple(raw["feature_windows"]),
        export_dir=ROOT / raw["export_dir"],
    )