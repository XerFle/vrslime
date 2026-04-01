# SlimeVR Local Commands

## Prerequisites
```powershell
$env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-17.0.18.8-hotspot'
$env:Path="$env:JAVA_HOME\bin;$env:Path"
```

## Build Server
```powershell
cd D:\vrslime\SlimeVR-Server
.\gradlew.bat :server:desktop:shadowJar
```

Server jar:
`D:\vrslime\SlimeVR-Server\server\desktop\build\libs\slimevr.jar`

## Run Server
```powershell
cd D:\vrslime\SlimeVR-Server
& "$env:JAVA_HOME\bin\java.exe" -jar .\server\desktop\build\libs\slimevr.jar run
```

Notes:
- This command stays in the foreground by design.
- Stop it with `Ctrl+C`.
- The server listens on UDP `6969` and WebSocket `21110`.

## Build GUI
```powershell
cd D:\vrslime\SlimeVR-Server
corepack pnpm build
```

## Package GUI EXE
```powershell
cd D:\vrslime\SlimeVR-Server\gui
corepack pnpm run package:build
```

Packaged GUI files:
- `D:\vrslime\SlimeVR-Server\gui\dist\artifacts\win\SlimeVR-win-x64.zip`
- `D:\vrslime\SlimeVR-Server\gui\dist\artifacts\win\win-unpacked\SlimeVR.exe`

## Run Packaged GUI
```powershell
& 'D:\vrslime\SlimeVR-Server\gui\dist\artifacts\win\win-unpacked\SlimeVR.exe'
```

Notes:
- The GUI will try to auto-start `slimevr.jar`.
- A compatible Java 17+ runtime still has to exist on the machine.

## Run PC Bridge Simulator
```powershell
cd D:\vrslime\SlimeVR-Server
python .\tools\pc_bridge_sim.py --profile left-glove
```

Useful variants:
```powershell
python .\tools\pc_bridge_sim.py --profile dual-glove
python .\tools\pc_bridge_sim.py --profile body-pack-4 --duration 20
python .\tools\pc_bridge_sim.py --profile body-pack-8 --rate 120
```

## One-Command Demo
```powershell
cd D:\vrslime\SlimeVR-Server
.\tools\run_pc_bridge_demo.ps1 -Profile left-glove
```

Useful variants:
```powershell
.\tools\run_pc_bridge_demo.ps1 -Profile dual-glove -Duration 30
.\tools\run_pc_bridge_demo.ps1 -Profile body-pack-4 -NoServer
```
