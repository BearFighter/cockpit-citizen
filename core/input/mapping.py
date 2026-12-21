from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Literal, Optional, List, Dict, Any
import json
from pathlib import Path


InputKind = Literal["axis", "button"]
OutputKind = Literal["axis", "button"]


@dataclass
class AxisMapping:
    # Physical source
    source_device: str = ""          # device name/ID hint
    source_axis: str = ""            # e.g. "X", "Y", "Z", "RX", "RY", "RZ", "SLIDER1"
    # vJoy target
    vjoy_device: int = 1
    target_axis: str = "X"           # vJoy axis name
    invert: bool = False
    deadzone: float = 0.02           # 0..1
    curve: float = 1.0               # 1.0 linear, >1 more precise center
    min_out: float = 0.0
    max_out: float = 1.0
    enabled: bool = True


@dataclass
class ButtonMapping:
    source_device: str = ""
    source_button: int = 1
    vjoy_device: int = 1
    target_button: int = 1
    mode: Literal["momentary", "toggle"] = "momentary"
    enabled: bool = True


@dataclass
class InputProfile:
    name: str = "default"
    description: str = ""
    vjoy_device_id: int = 1
    axes: List[AxisMapping] = field(default_factory=list)
    buttons: List[ButtonMapping] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "InputProfile":
        p = InputProfile(
            name=data.get("name", "default"),
            description=data.get("description", ""),
            vjoy_device_id=int(data.get("vjoy_device_id", 1)),
        )
        for a in data.get("axes", []):
            p.axes.append(AxisMapping(**{k: v for k, v in a.items() if k in AxisMapping.__dataclass_fields__}))
        for b in data.get("buttons", []):
            p.buttons.append(ButtonMapping(**{k: v for k, v in b.items() if k in ButtonMapping.__dataclass_fields__}))
        return p

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @staticmethod
    def load(path: str | Path) -> "InputProfile":
        return InputProfile.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
