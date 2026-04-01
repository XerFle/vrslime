param(
    [ValidateSet('left-glove', 'right-glove', 'dual-glove', 'body-pack-4', 'body-pack-8')]
    [string]$Profile = 'left-glove',
    [double]$Rate = 90,
    [double]$Duration = 0,
    [switch]$NoServer
)

$ErrorActionPreference = 'Stop'

function Test-PortOpen {
    param(
        [string]$TargetHost = '127.0.0.1',
        [int]$Port
    )

    $client = $null
    try {
        $client = [System.Net.Sockets.TcpClient]::new()
        $async = $client.BeginConnect($TargetHost, $Port, $null, $null)
        $connected = $async.AsyncWaitHandle.WaitOne(400)
        if ($connected -and $client.Connected) {
            $client.EndConnect($async) | Out-Null
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        if ($client) {
            $client.Dispose()
        }
    }
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$defaultJavaHome = 'C:\Program Files\Eclipse Adoptium\jdk-17.0.18.8-hotspot'
if (-not $env:JAVA_HOME -and (Test-Path $defaultJavaHome)) {
    $env:JAVA_HOME = $defaultJavaHome
}
if ($env:JAVA_HOME) {
    $env:Path = "$env:JAVA_HOME\bin;$env:Path"
}

$serverJar = Join-Path $repoRoot 'server\desktop\build\libs\slimevr.jar'
$simulator = Join-Path $repoRoot 'tools\pc_bridge_sim.py'

if (-not (Test-Path $simulator)) {
    throw "Simulator not found: $simulator"
}

$serverProcess = $null
$serverStartedByScript = $false

try {
    if (-not $NoServer) {
        if (-not (Test-PortOpen -Port 21110)) {
            if (-not (Test-Path $serverJar)) {
                throw "Server jar not found: $serverJar. Run .\gradlew.bat :server:desktop:shadowJar first."
            }
            if (-not $env:JAVA_HOME) {
                throw "JAVA_HOME is not set and no default JDK 17 was found."
            }

            Write-Host "Starting SlimeVR server..."
            $serverProcess = Start-Process `
                -FilePath (Join-Path $env:JAVA_HOME 'bin\java.exe') `
                -ArgumentList '-jar', $serverJar, 'run' `
                -WorkingDirectory $repoRoot `
                -PassThru
            $serverStartedByScript = $true

            Start-Sleep -Seconds 6
        } else {
            Write-Host "SlimeVR server is already running on port 21110, reusing it."
        }
    }

    $arguments = @($simulator, '--profile', $Profile, '--rate', "$Rate")
    if ($Duration -gt 0) {
        $arguments += @('--duration', "$Duration")
    }

    Write-Host "Running simulator profile '$Profile'..."
    & python @arguments
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
} finally {
    if ($serverStartedByScript -and $serverProcess -and -not $serverProcess.HasExited) {
        Write-Host "Stopping SlimeVR server..."
        Stop-Process -Id $serverProcess.Id -Force
    }
}
