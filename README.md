# cockpit-citizen

**cockpit-citizen** is a small, local, self-contained Windows GUI app (work in progress) that aims to be a Star Citizen sim-cockpit bridge:

- Read **Star Citizen local telemetry** (official gRPC telemetry service) and use it to drive **force feedback** for flight sticks / wheels.
- Provide **FFB tuning profiles** (per vehicle/context) with safe defaults.
- Combine physical inputs into a single virtual device (vJoy-style, like Joystick Gremlin) with **Star Citizen-focused binding assistance**.
- Detect context (on foot / ship / ground vehicle / turret) so profiles can switch automatically.
- (Planned) Motion-simulator output from the same normalized telemetry.

> Status: **scaffold / early development**. The repo structure and telemetry/FFB design are being laid down first; hardware backends are implemented incrementally against real devices.

## Hardware targets (initial)

Owned/target devices for development:
- Microsoft SideWinder Force Feedback 2 (HID PID FFB)
- Logitech G940 joystick (no pedals)
- Fanatec wheelbase
- Thrustmaster steering wheel
- Generic pedals

The design is backend-based so generic HID PID FFB devices work first, with room for vendor-specific backends (e.g. MOZA/Fanatec) later.

## How it works (grounded in SC telemetry)

Star Citizen exposes a local gRPC telemetry service (when enabled):

- Service: `sc.game.telemetry.v1.GameTelemetryService` / `TelemetryStream`
- Default endpoint: `127.0.0.1:2942` (local only)
- Enable in-game (Options > Comms/FOIP/Head Tracking) or via `user.cfg`:
  - `server.game.telemetry.enabled=1`
  - `server.game.telemetry.trigger.actions.enabled=1` (for action triggers, 5.0+)
- Newer builds require a **telemetry passphrase** (generated in-game) sent as gRPC metadata `x-game-telemetry-passphrase`.
- Useful frames: `force_feedback` (angular/linear resistance+damping, gunfire, stick_shaker), `vehicle` (flight instruments incl. g-meter/G limits), `weapons`, `events`, `actor`, `game`, `turret`.

This project reads telemetry; it does **not** inject into the game. Schema/proto comes from the official CIG SDK / game install (see `docs/SC_TELEMETRY.md`).

## Repo layout

`	ext
app/                 # GUI (PySide6) entry + views
core/
  telemetry/         # gRPC client, schema/proto handling
  state/             # normalized state + vehicle/context detection
  ffb/               # FFB engine + device backends
  input/             # physical input capture + virtual device combiner
  bindings/          # SC binding assist/export
  profiles/          # profile model + load/save
  motion/            # motion output adapters (planned)
docs/                # reference notes (telemetry, devices)
profiles/            # shipped example profiles
scripts/             # dev/run/build helpers
tests/
`

## Dev setup (Windows)

`powershell
cd F:\cockpit-citizen
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# or: pip install -e .[dev]
python -m app.main
`

You will also need Star Citizen telemetry enabled and (for newer builds) the in-game passphrase. See `docs/SC_TELEMETRY.md`.

## Roadmap (planned)

1. Telemetry client + live dashboard (connection/passphrase/status, raw frame view).
2. Safe FFB baseline for HID PID devices (e.g. G-force-scaled device gain) + profile save/load.
3. Map `force_feedback` resistance/damping + event effects to supported devices.
4. Context detection (flight vs ground vehicle vs on-foot/turret) and auto profile switching.
5. Input combiner -> virtual vJoy device + SC-focused binding assist.
6. Motion-sim output adapter.

## Reference / prior art (studied)

- CIG starcitizen-sdk (official telemetry docs/proto/schema)
- Sokren/sc-telemetry-deck (telemetry schema/actions notes)
- Subs-Curated-Bindings/SC-FFB (MOZA FFB from SC telemetry)
- sharxbyte/SC_FFB_FX / star-citizen-gforce-ffb (HID PID FFB from SC telemetry)

## License

MIT (see `LICENSE`). Star Citizen and device vendor names are trademarks of their owners; this project is not affiliated with CIG or any hardware vendor.
