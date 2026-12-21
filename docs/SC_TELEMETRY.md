# Star Citizen Telemetry (reference notes)

This file records the **confirmed** SC telemetry facts this project relies on. When implementing, follow the official docs/SDK and the game's actual schema over anything here.

## Sources (checked 2026-12-21)

- CIG official SDK: https://github.com/cig-oss/starcitizen-sdk (`docs/telemetry-service.md`, proto/schema in SDK releases)
- CIG official API reference (5.0.4): https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/api/
  - Telemetry overview: https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/telemetry/
  - Package/messages: https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/api/sc-game-telemetry-v1/
- sc-telemetry-deck API notes: https://github.com/Sokren/sc-telemetry-deck/blob/main/docs/api/game-telemetry-api.md
- GameGlass data reference: https://gameglass.gg/games/star-citizen/data
- Community proto/schema extraction example: https://github.com/Purzifal/sc_make_proto

## Transport / service

- gRPC service: `sc.game.telemetry.v1.GameTelemetryService`
- Stream RPC: `TelemetryStream` (server-streaming). Request is empty.
- Default endpoint: `127.0.0.1:2942` (local). Port configurable via `grpc.client.server.port` (1024-65535).
- Access scope: `grpc.client.server.external` = `0` (Local Only, default) or `1` (External / 0.0.0.0). Prefer Local Only.

## Enabling

Options (in-game): Options > Comms, FOIP, VR & Head Tracking (names may vary by build).
Console variables / `user.cfg` (same effect):

```ini
server.game.telemetry.enabled=1
server.game.telemetry.trigger.actions.enabled=1
server.game.telemetry.debug.displayinfo=0
```

Notes:
- 4.10.x era also used env var `GRPC_CLIENT_SERVER_ENABLED=true` (per community tooling); 5.0+ uses the cvars above. Confirm against current build.
- Stream starts sending meaningful data after character spawn (`Initializing game telemetry component of local player` in Game.log).
- Check `Game.log` for `Service 'sc.game.telemetry.v1.GameTelemetryService' registered` and server running on 127.0.0.1:2942.

## Authentication (newer builds)

- `server.game.telemetry.passphrase` (up to 128 printable ASCII chars, no leading/trailing space). If empty when telemetry turns on, game generates one and saves it to profile.
- Clients must send metadata: `x-game-telemetry-passphrase: <passphrase>`.
- The game shows it once in options ("Game Telemetry Passphrase"); regenerate if lost.

## Frame contents (TelemetryStreamResponse)

A frame contains a header and optional sub-frames (presence varies by context):

| Field | Message | Notes |
|---|---:|---|
| `header` | `FrameHeader` | `sequence` increments per frame; game time (ms since Unix epoch) present in newer schema |
| `game` | `GameFrame` | game/menu state, mode; debug stats when enabled |
| `vehicle` | `VehicleFrame` | present while controlling a vehicle |
| `weapons` | `WeaponsFrame` | present while weapon controls available |
| `turret` | `TurretFrame` | present while operating a manned turret |
| `actor` | `ActorFrame` | present while player character exists (vitals/location/...) |
| `events` | `EventsFrame` | discrete events since last frame (spawn/death/seat enter/leave/...) |
| `force_feedback` | `ForceFeedbackFrame` | **Official CIG docs (5.0.4): "Not filled yet"** — cues for input devices: resistance on each axis, weapon recoil, stick shaker. Schema exists, but not emitted by current builds (confirmed by CIG docs + our live captures). |

Some data changes rarely (e.g. contract revision); consumers should keep last received value.

## Force feedback frame (relevant to FFB)

From schema references:
- `force_feedback.angular.{x,y,z}` = `AxisFeedback { resistance: float, damping: float }`
- `force_feedback.linear.{x,y,z}`  = `AxisFeedback { resistance: float, damping: float }`
- `force_feedback.gunfire` (float)
- `force_feedback.stick_shaker` (float) (present in newer schema)
- (tag 1 unused)

Units are not fully documented in public refs; treat as normalized/relative values and calibrate per device/profile.

## Vehicle / context signals useful for mode detection

- `vehicle` presence/state + flight instruments (e.g. g_meter, speed) indicate in-vehicle.
- `events` include seat enter/leave, spawn/death/respawn/downed.
- `game` indicates game/menu state and mode.
- `actor.state` / movement/stance fields exist (schema-dependent) for on-foot context.
- Land vs air vehicle distinction: may require combining vehicle state/mode and available fields; verify against schema/build (do not guess).

## Practical constraints

- Telemetry availability has varied by build (some 5.0 PTU builds registered no listener on 2942). Handle "not available" gracefully.
- Schema evolves between builds; prefer loading/matching proto/schema from the installed game or the matching SDK release.
- Default stream rate observed around ~17-20 fps (configurable via `server.game.telemetry.stream.interval.ms`, default 50).
- Local only by default; no TLS. Treat data as local trusted transport but still validate/defend parsing.
