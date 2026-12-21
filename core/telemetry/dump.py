"""Headless telemetry diagnostic dump.

Usage:
  python -m core.telemetry.dump --host 127.0.0.1 --port 2942 --passphrase WORD-WORD-WORD

Connects to SC telemetry and prints a live summary of all fields/sections seen.
Also writes a full JSONL dump to logs/.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

# Make vendored proto importable
_ROOT = Path(__file__).resolve().parents[2]
_VENDOR = _ROOT / "vendor" / "sc-telemetry-proto"
if str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

from core.telemetry.client import TelemetryClient, TelemetryConfig  # noqa: E402
from core.telemetry.diagnostics import DiagnosticRecorder  # noqa: E402

log = logging.getLogger(__name__)


def main() -> int:
    ap = argparse.ArgumentParser(description="Dump SC telemetry frames (diagnostic)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=2942)
    ap.add_argument("--passphrase", default="")
    ap.add_argument("--out", default=str(_ROOT / "logs"))
    ap.add_argument("--print-every", type=int, default=20, help="Print summary every N frames")
    ap.add_argument("--raw", action="store_true", help="Print full JSON for every frame (very verbose)")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    rec = DiagnosticRecorder(out_dir=args.out)
    rec.open()

    def on_state(state):
        # summary printed from main loop via recorder
        pass

    cfg = TelemetryConfig(host=args.host, port=args.port, passphrase=args.passphrase)
    client = TelemetryClient(cfg, on_state=on_state, recorder=rec)

    print(f"Connecting to {cfg.host}:{cfg.port} ... (Ctrl+C to stop)")
    print(f"Writing JSONL to: {rec.jsonl_path}")
    client.start()

    last_print = 0
    try:
        while True:
            time.sleep(1)
            snap = rec.snapshot()
            n = snap["frames_seen"]
            if n != last_print and (n == 0 or n % max(1, args.print_every) == 0 or (n - last_print) >= args.print_every):
                last_print = n
                sections = ", ".join(snap["sections_seen"]) or "-"
                print(f"\n=== frames={n} sections=[{sections}] unique_fields={snap['fields_seen_count']} ===")
                # show interesting fields
                interesting = [f for f in snap["fields_seen"] if any(k in f.lower() for k in (
                    "health", "damage", "shield", "hull", "armor", "part", "component", "temperature",
                    "fuel", "power", "ammo", "missile", "engine", "thruster", "g_meter", "speed"
                ))]
                if interesting:
                    print("Interesting fields (health/damage/shields/parts/etc):")
                    for f in interesting:
                        print(f"  - {f}")
                else:
                    print("No health/damage/shield/part-like fields seen yet (may appear only in vehicle/combat).")
                if rec.last_summary:
                    print(f"Last frame present sections: {rec.last_summary.present_sections}")
                if args.raw and rec.last_dict:
                    print(json.dumps(rec.last_dict, ensure_ascii=False, indent=2))
            if n == 0:
                print("... waiting for frames (is SC running, telemetry enabled, and passphrase correct?)")
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        client.stop()
        rec.close()
        snap = rec.snapshot()
        print(f"\nSaved summary: {rec.summary_path}")
        print(f"Saved JSONL:   {rec.jsonl_path}")
        print(f"Total frames:  {snap['frames_seen']}")
        print(f"Sections seen: {snap['sections_seen']}")
        print(f"Fields seen ({snap['fields_seen_count']}):")
        for f in snap["fields_seen"]:
            print(f"  {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
