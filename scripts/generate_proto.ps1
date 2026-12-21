# Generate Python gRPC stubs from the Star Citizen telemetry proto.
#
# You need the proto/schema matching your game build.
# Preferred source: CIG starcitizen-sdk release (proto/) for your game version.
# Alternative: extract schema from StarCitizen.exe (see sc-telemetry-deck / sc_make_proto).
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts/generate_proto.ps1 -ProtoDir C:\path\to\sdk\proto -OutDir .\generated

param(
  [Parameter(Mandatory=$true)][string]$ProtoDir,
  [string]$OutDir = ".\generated"
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

python -m pip install --upgrade grpcio-tools | Out-Null

$proto = Get-ChildItem -Path $ProtoDir -Filter *.proto | Select-Object -First 1
if (-not $proto) { throw "No .proto file found in $ProtoDir" }

python -m grpc_tools.protoc `
  -I $ProtoDir `
  --python_out=$OutDir `
  --grpc_python_out=$OutDir `
  $proto.FullName

Write-Host "Generated stubs in $OutDir from $($proto.Name)"
Write-Host "Add $OutDir to PYTHONPATH or copy modules into the project, then set stub/request module names in the app."
