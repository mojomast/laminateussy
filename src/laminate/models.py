from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import json
from pathlib import Path

DIMENSIONS = ("focus", "flexibility", "creativity", "social", "maintenance", "recovery")
DAY_ORDER = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
DAY_INDEX = {d.lower(): i for i, d in enumerate(DAY_ORDER)}

@dataclass(frozen=True)
class FiberType:
    """A task material with directional productivity properties."""
    name: str
    strengths: dict[str, float]
    shear_tolerance: float = 0.55
    fatigue: float = 0.25

    def strength(self, dimension: str) -> float:
        return max(0.0, float(self.strengths.get(dimension, 0.0)))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FiberType":
        return cls(
            name=str(data["name"]),
            strengths={k: float(v) for k, v in data.get("strengths", {}).items()},
            shear_tolerance=float(data.get("shear_tolerance", 0.55)),
            fatigue=float(data.get("fatigue", 0.25)),
        )

@dataclass(frozen=True)
class TimeBlock:
    """One ply in the weekly laminate."""
    day: str
    start: float
    end: float
    fiber: str
    load: float = 1.0
    label: str = ""

    def __post_init__(self):
        if self.end <= self.start:
            raise ValueError("time block end must be after start")
        if self.load < 0:
            raise ValueError("load must be non-negative")

    @property
    def duration(self) -> float:
        return self.end - self.start

    @property
    def angle(self) -> float:
        # Map day time to a 0..180 laminate orientation: morning = axial focus, evening = off-axis recovery.
        midpoint = (self.start + self.end) / 2.0
        clamped = min(24.0, max(0.0, midpoint))
        return (clamped / 24.0) * 180.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TimeBlock":
        return cls(
            day=str(data["day"]),
            start=float(data["start"]),
            end=float(data["end"]),
            fiber=str(data["fiber"]),
            load=float(data.get("load", 1.0)),
            label=str(data.get("label", "")),
        )

@dataclass
class Schedule:
    fibers: dict[str, FiberType]
    blocks: list[TimeBlock]
    matrix_resilience: float = 0.65
    name: str = "weekly laminate"

    def __post_init__(self):
        missing = sorted({b.fiber for b in self.blocks if b.fiber not in self.fibers})
        if missing:
            raise ValueError(f"blocks reference unknown fibers: {', '.join(missing)}")
        self.blocks.sort(key=lambda b: (DAY_INDEX.get(b.day[:3].lower(), 99), b.start, b.end))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Schedule":
        fibers = {f["name"]: FiberType.from_dict(f) for f in data.get("fibers", [])}
        blocks = [TimeBlock.from_dict(b) for b in data.get("blocks", [])]
        return cls(
            fibers=fibers,
            blocks=blocks,
            matrix_resilience=float(data.get("matrix_resilience", 0.65)),
            name=str(data.get("name", "weekly laminate")),
        )

    @classmethod
    def from_json_file(cls, path: str | Path) -> "Schedule":
        return cls.from_dict(json.loads(Path(path).read_text()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "matrix_resilience": self.matrix_resilience,
            "fibers": [
                {"name": f.name, "strengths": f.strengths, "shear_tolerance": f.shear_tolerance, "fatigue": f.fatigue}
                for f in self.fibers.values()
            ],
            "blocks": [b.__dict__.copy() for b in self.blocks],
        }

    def write_json(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2))
