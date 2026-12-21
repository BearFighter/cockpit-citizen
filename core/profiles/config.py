from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional


@dataclass
class AppConfig:
    host: str = "127.0.0.1"
    port: int = 2942
    # Passphrase is intentionally not persisted by default.
    stub_module: str = "sc.game.telemetry.v1.api_pb2_grpc"
    request_module: str = "sc.game.telemetry.v1.api_pb2"
    auto_record_diagnostics: bool = True
    auto_switch_profiles: bool = True
    profiles_dir: str = "profiles"


def load_config(path: str | Path) -> AppConfig:
    p = Path(path)
    if not p.exists():
        return AppConfig()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return AppConfig()
    cfg = AppConfig()
    for k, v in data.items():
        if hasattr(cfg, k):
            setattr(cfg, k, v)
    return cfg


def save_config(path: str | Path, cfg: AppConfig) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
