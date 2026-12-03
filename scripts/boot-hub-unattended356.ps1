<# Build 356 / QL-465 — original-PC attended enrollment, unattended execution.
   Only starts the pinned ORIGINAL VirtualBox HA guest, local Ollama, the
   guarded Hub recovery and guarded private Caddy recovery. Does not install
   software, change firewall, migrate databases, start other Master workers,
   publish messages, or authorize the Comms private TEST receiver.
#>
[CmdletBinding(DefaultParameterSetName='Check')]
param(
    [Parameter(ParameterSetName='Run', Mandatory)][switch]$Run,
    [Parameter(ParameterSetName='Check')][switch]$CheckOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ([Environment]::MachineName.ToUpperInvariant() -cne 'DESKTOP-AE894KC') {
    throw 'HOLD_ORIGINAL_HOST_REQUIRED'
}
$root = Split-Path -Parent $PSScriptRoot
$psExe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$cfgPath = Join-Path $env:LOCALAPPDATA 'RosevearAIHub\autonomous-boot356.json'
if (-not (Test-Path -LiteralPath $cfgPath -PathType Leaf)) {
    throw 'HOLD_NO_OWNER_PINNED_BOOT_CONFIG'
}
$cfgFile = Get-Item -LiteralPath $cfgPath
if ($cfgFile.Length -gt 8192 -or ($cfgFile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'HOLD_UNTRUSTED_BOOT_CONFIG'
}
. (Join-Path $PSScriptRoot 'HubBootCoordination398.ps1')
$bootLease398 = $null
if ($Run) {
    $bootLease398 = Enter-HubBootLease398 (Join-Path (Split-Path -Parent $cfgPath) 'boot398.lock')
    if (-not $bootLease398) { Write-Output 'BOOT398_BUSY; retry on existing scheduled pass.'; exit 3 }
}
try {
$cfg = Get-Content -LiteralPath $cfgPath -Raw | ConvertFrom-Json
if ($cfg.schema -cne 'rosevear.hub.autonomous-boot356.v1' -or
    $cfg.vmUuid -notmatch '^[0-9a-fA-F-]{36}$' -or
    $cfg.vmName -cne 'Home Assistant' -or
    [IO.Path]::GetFileName([string]$cfg.ollamaExecutable) -ine 'ollama.exe' -or
    -not [IO.Path]::IsPathRooted([string]$cfg.ollamaExecutable)) {
    throw 'HOLD_BOOT_CONFIGURATION_INVALID'
}
$vbox = Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'Oracle\VirtualBox\VBoxManage.exe'
if (-not (Test-Path -LiteralPath $vbox -PathType Leaf)) {
    throw 'HOLD_VIRTUALBOX_MISSING'
}
$vmInfo = @(& $vbox showvminfo $cfg.vmUuid --machinereadable 2>$null)
if ($LASTEXITCODE -ne 0) { throw 'HOLD_PINNED_VM_UNAVAILABLE' }
$uuidLine = @($vmInfo | Where-Object { $_ -match '^UUID="' + [regex]::Escape([string]$cfg.vmUuid) + '"$' })
$efiLine = @($vmInfo | Where-Object { $_ -match '(?i)^firmware="efi"$' })
$vmState = @($vmInfo | Where-Object { $_ -match '^VMState="' })
if ($uuidLine.Count -ne 1 -or $efiLine.Count -ne 1 -or $vmState.Count -ne 1) {
    throw 'HOLD_VM_UUID_OR_EFI_NOT_VERIFIED'
}
$state = ([regex]::Match([string]$vmState[0], '^VMState="([^"]+)"$')).Groups[1].Value
if ($state -notin @('running', 'poweroff', 'saved')) {
    throw 'HOLD_VM_STATE_REQUIRES_OWNER_REVIEW'
}
if (-not (Test-Path -LiteralPath $cfg.ollamaExecutable -PathType Leaf)) {
    throw 'HOLD_PINNED_OLLAMA_BINARY_MISSING'
}
if ($CheckOnly) {
    [pscustomobject]@{
        schema='rosevear.hub.unattended-check356.v1'
        originalHostVerified=$true
        virtualBoxPinnedAndEfiVerified=$true
        virtualBoxState=$state
        ollamaBinaryPinned=$true
        requiresPasswordBackedWindowsTask=$true
        unattendedBootProven=$false
        changedAnything=$false
    } | ConvertTo-Json -Compress
    return
}
# A no-UI task invokes this once on boot and every five minutes.
$problems = [Collections.Generic.List[string]]::new()
$logPath = Join-Path $root 'logs\hub-unattended-boot356.log'
New-Item -ItemType Directory -Path (Split-Path -Parent $logPath) -Force | Out-Null
function Note([string]$Message) {
    Add-Content -LiteralPath $logPath -Value ((Get-Date -Format 'yyyy-MM-ddTHH:mm:ss') + ' ' + $Message)
}
if ($state -ne 'running') {
    try {
        & $vbox startvm $cfg.vmUuid --type headless 1>$null 2>$null
        if ($LASTEXITCODE -ne 0) { throw 'VM_LAUNCH_FAILED' }
        Note 'Existing pinned Home Assistant guest headless start requested.'
        $vmReady = Wait-HubBootReady398 -Attempts 15 -Probe {
            $observed = @(& $vbox showvminfo $cfg.vmUuid --machinereadable 2>$null)
            if ($LASTEXITCODE -ne 0) { return $false }
            return (@($observed | Where-Object { $_ -ceq 'VMState="running"' }).Count -eq 1)
        }
        if (-not $vmReady) { throw 'VM_RUNNING_NOT_OBSERVED' }
        Note 'Pinned VM running observed; guest and MQTT readiness not certified.'
    } catch {
        $problems.Add('VM_LAUNCH_HOLD')
        Note 'HOLD: pinned Home Assistant guest could not start.'
    }
}
function Test-OllamaReady398 {
    try {
        $listeners = @(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object LocalPort -eq 11434)
        if ($listeners.Count -eq 0) { return $false }
        $owners = @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)
        if ($owners.Count -ne 1 -or @($listeners | Where-Object LocalAddress -notin @('127.0.0.1','::1')).Count -ne 0) { return $false }
        $process = Get-CimInstance Win32_Process -Filter ('ProcessId = ' + $owners[0]) -ErrorAction Stop
        if (-not $process -or [string]$process.ExecutablePath -ine [string]$cfg.ollamaExecutable) { return $false }
        $ver = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 4
        return (-not [string]::IsNullOrWhiteSpace([string]$ver.version))
    } catch { return $false }
}
try {
    if (-not (Test-OllamaReady398)) {
        $occupied = @(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object LocalPort -eq 11434)
        $pending = @(Get-CimInstance Win32_Process -Filter "Name='ollama.exe'" -ErrorAction Stop)
        if ($occupied.Count -eq 0 -and $pending.Count -eq 0) {
            $env:OLLAMA_HOST = '127.0.0.1:11434'
            Start-Process -FilePath $cfg.ollamaExecutable -ArgumentList 'serve' -WindowStyle Hidden
        }
        if (-not (Wait-HubBootReady398 -Attempts 10 -Probe { Test-OllamaReady398 })) {
            throw 'OLLAMA_VERIFIED_READINESS_HOLD'
        }
    }
    Note 'Pinned Ollama listener and version observed.'
} catch {
    $problems.Add('OLLAMA_READINESS_HOLD')
    Note 'HOLD: pinned local Ollama readiness unverified; no unknown process stopped.'
}
$hubRecoveryPassed = $false
try {
    & $psExe -WindowStyle Hidden -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'hub-recovery.ps1')
    if ($LASTEXITCODE -ne 0) { throw 'HUB_RECOVERY_HOLD' }
    $hubRecoveryPassed = $true
    Note 'Guarded Hub API / web / camera recovery checked.'
} catch {
    $problems.Add('HUB_RECOVERY_HOLD')
    Note 'HOLD: existing guarded Hub recovery was unsuccessful.'
}
try {
    $apiProbe398 = {
        try { (Invoke-WebRequest -Uri 'http://127.0.0.1:8765/health' -UseBasicParsing -TimeoutSec 4).StatusCode -eq 200 } catch { $false }
    }
    $webProbe398 = {
        try { (Invoke-WebRequest -Uri 'http://127.0.0.1:5173/' -UseBasicParsing -TimeoutSec 4).StatusCode -eq 200 } catch { $false }
    }
    if (-not (Test-HubGatewayDependency398 -RecoveryPassed $hubRecoveryPassed -ApiProbe $apiProbe398 -WebProbe $webProbe398)) {
        throw 'GATEWAY_DEPENDENCY_HOLD'
    }
    # Directly invoke the existing verified private LAN gateway procedure.
    # The older handoff requires the signed-in principal and cannot dispatch
    # its LOGON task when nobody has signed in.
    & $psExe -WindowStyle Hidden -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'start-hub-lan-gateway.ps1') -MaxAttempts 3 -DelaySeconds 5
    if ($LASTEXITCODE -ne 0) { throw 'GATEWAY_HOLD' }
    Note 'Guarded private LAN gateway checked.'
} catch {
    $problems.Add('GATEWAY_HOLD')
    Note 'HOLD: existing gateway readiness or private authorization did not pass.'
}
# Build406: the legacy recovery script can return 0 despite a camera warning.
# Reobserve each fixed local dependency after all guarded startup steps.
# This pass does not certify HA guest MQTT authentication, remote HTTPS,
# live video, or pre-login recovery; those require independent evidence.
$finalHolds406 = @(Get-HubPostBootHolds406 -VmProbe {
    $observed = @(& $vbox showvminfo $cfg.vmUuid --machinereadable 2>$null)
    return ($LASTEXITCODE -eq 0 -and @($observed | Where-Object { $_ -ceq 'VMState="running"' }).Count -eq 1)
} -OllamaProbe {
    Test-OllamaReady398
} -ApiProbe {
    $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 4 -ErrorAction Stop
    return ($health.status -ceq 'ok')
} -WebProbe {
    return ((Invoke-WebRequest -Uri 'http://127.0.0.1:5173/' -UseBasicParsing -TimeoutSec 4 -ErrorAction Stop).StatusCode -eq 200)
} -CameraProbe {
    return ((Invoke-WebRequest -Uri 'http://127.0.0.1:1984/api' -UseBasicParsing -TimeoutSec 4 -ErrorAction Stop).StatusCode -eq 200)
} -VpnProbe {
    $svc = Get-CimInstance Win32_Service -Filter "Name='Tailscale'" -ErrorAction Stop
    return ($null -ne $svc -and $svc.State -eq 'Running' -and $svc.StartMode -eq 'Auto')
})
foreach ($hold in $finalHolds406) {
    $problems.Add($hold)
    Note ('HOLD: ' + $hold)
}
if ($problems.Count -gt 0) {
    Note ('Boot pass completed with bounded holds: ' + ($problems -join ','))
    exit 2
}
Note 'Local boot readiness pass complete. Guest MQTT, remote HTTPS, camera playback and physical pre-login reboot remain independently unverified.'
exit 0
} finally {
    if ($bootLease398) { $bootLease398.Dispose() }
}
