from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

from google.protobuf.json_format import MessageToDict
from google.protobuf.message import Message


def message_to_dict(msg: Message) -> Dict[str, Any]:
    """Convert protobuf message to dict, preserving field names as proto names."""
    return MessageToDict(
        msg,
        preserving_proto_field_name=True,
        including_default_value_fields=False,
        use_integers_for_enums=False,
    )


def list_present_fields(msg: Message, prefix: str = "") -> list[str]:
    """Return dot-paths of fields explicitly present in the message."""
    out: list[str] = []
    for desc, value in msg.ListFields():
        name = f"{prefix}.{desc.name}" if prefix else desc.name
        if desc.label == desc.LABEL_REPEATED:
            out.append(f"{name}[{len(value)}]")
            # inspect first item for structure
            if len(value) > 0 and hasattr(value[0], "ListFields"):
                out.extend(list_present_fields(value[0], name + "[]"))
        elif desc.type == desc.TYPE_MESSAGE:
            out.append(name)
            out.extend(list_present_fields(value, name))
        else:
            out.append(name)
    return out


@dataclass
class FrameSummary:
    seq: Optional[int] = None
    time_epoch_ms: int = 0
    present_sections: list[str] = field(default_factory=list)
    field_paths: list[str] = field(default_factory=list)
    size_hint: int = 0


class DiagnosticRecorder:
    """Records telemetry frames for inspection.

    Writes JSONL (one frame per line) and keeps a rolling summary of seen fields.
    This is the "what's usable" discovery tool.
    """

    def __init__(self, out_dir: str | Path = "logs") -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self.jsonl_path = self.out_dir / f"telemetry_dump_{stamp}.jsonl"
        self.summary_path = self.out_dir / f"telemetry_summary_{stamp}.json"
        self.frames_seen = 0
        self.sections_seen: set[str] = set()
        self.fields_seen: set[str] = set()
        self.last_summary: FrameSummary | None = None
        self.last_dict: Dict[str, Any] | None = None
        self._file = None

    def open(self) -> None:
        if self._file is None:
            self._file = self.jsonl_path.open("a", encoding="utf-8")

    def close(self) -> None:
        if self._file:
            try:
                self._file.flush()
                self._file.close()
            finally:
                self._file = None
        self._write_summary()

    def record(self, frame: Message) -> FrameSummary:
        self.open()
        d = message_to_dict(frame)
        now_ms = int(time.time() * 1000)
        d["_recorded_epoch_ms"] = now_ms
        line = json.dumps(d, ensure_ascii=False)
        assert self._file is not None
        self._file.write(line + "\n")
        if self.frames_seen % 20 == 0:
            self._file.flush()

        present = [desc.name for desc, _ in frame.ListFields()]
        paths = list_present_fields(frame)
        self.frames_seen += 1
        self.sections_seen.update(present)
        self.fields_seen.update(paths)

        seq = None
        header = d.get("header")
        if isinstance(header, dict) and "sequence" in header:
            try:
                seq = int(header["sequence"])
            except Exception:
                seq = None

        summary = FrameSummary(
            seq=seq,
            time_epoch_ms=now_ms,
            present_sections=present,
            field_paths=paths,
            size_hint=len(line),
        )
        self.last_summary = summary
        self.last_dict = d
        return summary

    def snapshot(self) -> Dict[str, Any]:
        return {
            "frames_seen": self.frames_seen,
            "sections_seen": sorted(self.sections_seen),
            "fields_seen_count": len(self.fields_seen),
            "fields_seen": sorted(self.fields_seen),
            "jsonl_path": str(self.jsonl_path),
        }

    def _write_summary(self) -> None:
        try:
            self.summary_path.write_text(json.dumps(self.snapshot(), indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
