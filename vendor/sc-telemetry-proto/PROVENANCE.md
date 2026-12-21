# Vendored Star Citizen telemetry proto

These proto files are copied from the CIG `starcitizen-sdk` repository for local
stub generation and runtime decoding.

- Source: https://github.com/cig-oss/starcitizen-sdk
- Path: `crates/sc-telemetry-proto/proto/sc/game/telemetry/v1/`
- Files: `api.proto`, `types.proto`
- SDK version reference: see `SDK_VERSION.md` in this folder
- License: see `LICENSE.CIG-SDK.txt` (CIG SDK license applies to these files)

The generated `*_pb2.py` / `*_pb2_grpc.py` files are produced from these protos
using `grpc_tools.protoc` and are used by cockpit-citizen to decode SC telemetry.

If your local Star Citizen build uses a different schema version, regenerate from
the matching SDK/proto (or extract schema from the installed game exe per CIG/SC
community documented methods) and do not guess field names.
