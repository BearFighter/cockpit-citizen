# Dev notes (MVP)

## MVP goal (confirmed by Damon)
- Telemetry + **Logitech G940** flight sim feedback.
- Vibrations for shots when cannons are firing.
- Ability to feel atmospheric resistance etc.
- Local, self-contained GUI (not a webapp).
- GitHub repo with Releases.

## MVP build checklist (grounded in SC telemetry docs)
- [x] Confirm SC telemetry transport: gRPC `GameTelemetryService/TelemetryStream` on `127.0.0.1:2942`, passphrase metadata `x-game-telemetry-passphrase`.
- [x] Confirm relevant fields exist in schema: `force_feedback.angular/linear.{x,y,z}.resistance|damping`, `force_feedback.gunfire`, `force_feedback.stick_shaker`.
- [ ] Generate/load proto stubs matching installed game/SDK version (do not guess schema).
- [ ] Connect and display live telemetry (status, context, g/vehicle presence, ff values).
- [ ] Map gunfire -> G940 vibration/periodic effect (validate on hardware).
- [ ] Map angular resistance/damping -> G940 condition/constant-force feel (validate on hardware).
- [ ] Profile save/load for tuning (gain/curves/deadzone).
- [ ] Package as self-contained Windows exe (PyInstaller) and publish GitHub Release.

## Hardware notes (for validation on real devices)
- Logitech G940 (no pedals) - primary MVP target.
- Microsoft SideWinder Force Feedback 2 - secondary HID PID/DirectInput FFB target.
- Fanatec wheelbase + Thrustmaster wheel + generic pedals - later backends/input mapping.

## Safety / honesty
- Do not send fake FFB commands to unknown devices; default to Debug backend.
- Treat schema as build-specific; handle missing fields gracefully.
- Do not guess SC control/binding semantics; read actual SC binding/action data when implementing binding assist.
