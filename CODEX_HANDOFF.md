# Codex Handoff

## Purpose
This file is a low-token handoff for a new Codex workspace.

Read order for a fresh session:
1. `CODEX_HANDOFF.md`
2. `LOCAL_DEV_COMMANDS.md`
3. `tools/pc_bridge_sim.py`
4. Then inspect the SlimeVR project only where needed

## Current Goal
The active objective is to build a custom hand/glove tracking path:

`nRF52840 node/glove -> private 2.4 GHz -> USB dongle -> PC bridge -> localhost UDP -> SlimeVR Server`

The PC-side UDP bridge path has already been validated with a local simulator.

## Verified Success
The following are already confirmed:

- The repo is cloned at `D:\vrslime\SlimeVR-Server`
- Git submodules are initialized, including `solarxr-protocol`
- Java 17 is installed and used successfully:
  - `C:\Program Files\Eclipse Adoptium\jdk-17.0.18.8-hotspot`
- Server builds successfully
  - Output: `server/desktop/build/libs/slimevr.jar`
- GUI builds successfully
  - Output: `gui/dist/artifacts/win/win-unpacked/SlimeVR.exe`
  - Archive: `gui/dist/artifacts/win/SlimeVR-win-x64.zip`
- Server runtime was verified
  - UDP tracker port: `6969`
  - WebSocket port: `21110`
- A custom local PC simulator successfully injected synthetic glove data into SlimeVR over UDP
- GUI displayed the simulated hand/finger trackers, which proves the full path works:
  - `PC simulator -> UDP 6969 -> SlimeVR Server -> WebSocket 21110 -> GUI`

This is the key success criterion already achieved.

## Files Added For This Work
- `LOCAL_DEV_COMMANDS.md`
- `tools/pc_bridge_sim.py`
- `tools/run_pc_bridge_demo.ps1`

These are the main handoff files for continuing the work.

## What The Simulator Does
`tools/pc_bridge_sim.py` is a synthetic PC bridge.

Supported profiles:
- `left-glove`
- `right-glove`
- `dual-glove`
- `body-pack-4`
- `body-pack-8`

For glove profiles it simulates:
- `sensor 0`: hand rotation tracker
- `sensor 1..5`: thumb/index/middle/ring/little flex trackers

Important implementation details:
- It talks directly to SlimeVR UDP on `127.0.0.1:6969`
- It now retries handshake automatically until the server acknowledges it
- It uses an all-zero MAC during local testing so it can bypass SlimeVR `knownDevices`
- Because of that all-zero MAC, repeated simulator restarts without restarting the server can create duplicate virtual devices in the GUI

## Important SlimeVR Findings
### Best custom device entry point
The correct integration point for the custom glove is the UDP tracker server, not the current HID path.

Why:
- UDP path supports multiple sensors under one device
- Sensor registration already supports `trackerPosition` and `trackerDataType`
- Flex data is already supported and mapped into finger skeleton logic
- Current HID path is effectively single-tracker oriented and not a good fit for glove multi-sensor input

### Relevant server files
- `server/desktop/src/main/java/dev/slimevr/desktop/Main.kt`
- `server/core/src/main/java/dev/slimevr/VRServer.kt`
- `server/core/src/main/java/dev/slimevr/tracking/trackers/udp/TrackersUDPServer.kt`
- `server/core/src/main/java/dev/slimevr/tracking/trackers/udp/UDPProtocolParser.kt`
- `server/core/src/main/java/dev/slimevr/tracking/trackers/udp/UDPPacket.kt`
- `server/core/src/main/java/dev/slimevr/tracking/trackers/TrackerFlexHandler.kt`
- `server/core/src/main/java/dev/slimevr/tracking/trackers/TrackerPosition.kt`

### Important protocol findings
- SlimeVR UDP server listens on `vrconfig.yml -> server.trackerPort`, currently `6969`
- Handshake must happen first
- Sensor registration uses packet `15`
- Rotation data uses packet `17`
- Acceleration uses packet `4`
- Flex uses packet `26`
- Packet `23` exists in source but is not instantiated by `UDPProtocolParser.getNewPacket()`
  - Do not rely on packet `23` unless the server is patched

### Hand/finger mapping already supported by SlimeVR
The server already supports:
- `LEFT_HAND` / `RIGHT_HAND`
- finger proximal/intermediate/distal body parts
- `FLEX_RESISTANCE`
- `FLEX_ANGLE`

The current simulator uses `FLEX_ANGLE`.

## Current Recommended Architecture
### Production direction
- Final fusion should run on the `nRF52840`
- Dongle should aggregate radio packets and forward over USB
- PC bridge should do:
  - framing
  - timestamps
  - calibration tables
  - logging
  - UDP conversion into SlimeVR

### Sensor plan
The intended hardware path discussed so far:
- `LSM6DSVETR` for IMU
- `MMC5983MA` for magnetometer
- bend sensors for fingers

Recommended minimal glove:
- one hand IMU tracker per hand
- five bend channels per hand
- optional extra thumb channel later if needed

### Why this is enough for now
SlimeVR already turns hand + flex data into hand skeleton movement, so this path is enough to validate the concept before writing real nRF firmware.

## Known Caveats
- `Ports are busy` means a second SlimeVR server instance was started while one was already running
  - This is expected if the GUI auto-started the server and another manual `java -jar ... run` instance was started too
- The GUI can show duplicate simulated devices if the simulator is restarted repeatedly while the same SlimeVR server instance is still alive
- `pnpm-lock.yaml` appears modified in `git status`, but its blob hash matched `HEAD`
  - This looked like Windows line-ending/worktree noise, not a real content change
- SlimeVR startup logs may show:
  - VRChat registry missing
  - SLF4J provider missing
  - Kotlin/Gradle warnings
  - These were not blockers for this work

## Commands Worth Remembering
See `LOCAL_DEV_COMMANDS.md` for full commands.

Most useful:

Run server:
```powershell
cd D:\vrslime\SlimeVR-Server
$env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-17.0.18.8-hotspot'
$env:Path="$env:JAVA_HOME\bin;$env:Path"
& "$env:JAVA_HOME\bin\java.exe" -jar .\server\desktop\build\libs\slimevr.jar run
```

Run simulator:
```powershell
cd D:\vrslime\SlimeVR-Server
python .\tools\pc_bridge_sim.py --profile dual-glove --verbose
```

One-command demo:
```powershell
cd D:\vrslime\SlimeVR-Server
Set-ExecutionPolicy -Scope Process Bypass
.\tools\run_pc_bridge_demo.ps1 -Profile dual-glove
```

## What The Next Codex Session Should Do
The next useful phase is not more SlimeVR analysis. That part is sufficient.

The next session should focus on nRF firmware workspace setup and skeleton apps:

1. Create a separate nRF workspace outside this repo, for example:
   - `D:\vrslime\nrf-glove`
2. Use nRF Connect SDK, not the legacy nRF5 SDK
3. Create two firmware targets:
   - `node`
   - `dongle`
4. First milestone:
   - node sends synthetic hand/flex data over proprietary 2.4 GHz
   - dongle forwards that data to USB
   - existing PC bridge converts it to SlimeVR UDP
5. Second milestone:
   - replace synthetic node data with real `LSM6DSVETR`, `MMC5983MA`, and bend sensor reads

## Suggested Implementation Split
### Node firmware
- sensor sampling
- fusion
- flex reading
- compact radio packet output

### Dongle firmware
- radio receive
- USB transport to PC
- minimal framing only

### PC bridge
- USB receive
- parse framed packets
- map to SlimeVR UDP packets
- optional logging and calibration helpers

## Recommended Immediate Next Step
In a new Codex workspace:
- first read this file
- then read `LOCAL_DEV_COMMANDS.md`
- then read `tools/pc_bridge_sim.py`
- then start setting up the nRF Connect SDK workspace and the `node` / `dongle` firmware scaffolding

That is the correct continuation point.
