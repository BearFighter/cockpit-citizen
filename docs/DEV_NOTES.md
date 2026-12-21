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

## Schema facts (CIG proto, vendored v1)
- `ForceFeedbackFrame` (TelemetryStreamResponse field 7): `angular`/`linear` axes each have `resistance`+`damping` (0-1). `gunfire` = weapon fire recoil intensity (0-1). `stick_shaker` = stall/danger warning (0-1). This is the documented FFB/haptic source.
- `WeaponsFrame`: weapon state is `name`, `is_powered`, `ready_to_fire`, `contained_in_preset` only. No ammo count / firing-state / heat in this schema. Countermeasures have `type`+`amount`. 
- `EventsFrame`: actor spawn/dead/enter_seat/leave_seat/respawn/downed only. No weapon-fire event.
- `VehicleFrame`: includes overall `health` (0-1), `shields.level` + per-face ratios, power groups, fuel/boost, flight instruments (speed/g/altitude/atmo density/etc.), IFCS, annunciators, doors/gear/vtol/quantum/master_mode. No per-component/part HP list.

## Live capture finding (2026-12-21, LIVE build 13459838, 9951 frames)
- Sections seen: header, game, actor, vehicle, weapons, events. `force_feedback` and `turret` not observed in that capture.
- Because schema defines `force_feedback.gunfire` as the firing signal and weapons has no ammo/fire fields, gunfire vibration depends on receiving `force_feedback`. Next diagnostic: capture while actively firing and confirm whether/when `force_feedback` is emitted on this build. Do not guess; confirm from capture.

## Safety / honesty
- Do not send fake FFB commands to unknown devices; default to Debug backend.
- Treat schema as build-specific; handle missing fields gracefully.
- Do not guess SC control/binding semantics; read actual SC binding/action data when implementing binding assist.
