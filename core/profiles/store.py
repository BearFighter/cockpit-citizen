from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from core.ffb.engine import FFBEngine


def engine_to_profile(engine: FFBEngine, name: str = "default") -> Dict[str, Any]:
    return {
        "name": name,
        "ffb": {
            "master_gain": engine.master_gain,
            "gunfire_gain": engine.gunfire_gain,
            "resistance_gain": engine.resistance_gain,
            "damper_gain": engine.damper_gain,
            "stick_shaker_gain": engine.stick_shaker_gain,
            "deadzone": engine.deadzone,
        },
    }


def apply_profile_to_engine(engine: FFBEngine, data: Dict[str, Any]) -> None:
    ffb = data.get("ffb", {})
    for key in ("master_gain", "gunfire_gain", "resistance_gain", "damper_gain", "stick_shaker_gain", "deadzone"):
        if key in ffb:
            setattr(engine, key, float(ffb[key]))


def save_profile(path: str | Path, engine: FFBEngine, name: str = "default") -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(engine_to_profile(engine, name), indent=2), encoding="utf-8")


def load_profile(path: str | Path, engine: FFBEngine) -> Dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    apply_profile_to_engine(engine, data)
    return data
