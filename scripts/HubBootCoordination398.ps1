# Pure coordination helpers, shared by the existing two task entry points.
function Enter-HubBootLease398([string]$Path) {
    if (Test-Path -LiteralPath $Path) {
        if ((Get-Item -LiteralPath $Path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'HOLD_BOOT_LOCK_REPARSE_POINT'
        }
    }
    try {
        return [IO.File]::Open($Path,[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    } catch [IO.IOException] {
        if (($_.Exception.HResult -band 0xffff) -in @(32,33)) { return $null }
        throw
    }
}
function Wait-HubBootReady398 {
    param([scriptblock]$Probe,[ValidateRange(1,60)][int]$Attempts=10,[ValidateRange(0,5)][int]$DelaySeconds=2)
    for ($index=0; $index -lt $Attempts; $index++) {
        if (& $Probe) { return $true }
        if ($index -lt $Attempts-1 -and $DelaySeconds -gt 0) { Start-Sleep -Seconds $DelaySeconds }
    }
    return $false
}
function Test-HubGatewayDependency398 {
    param([bool]$RecoveryPassed,[scriptblock]$ApiProbe,[scriptblock]$WebProbe)
    if (-not $RecoveryPassed) { return $false }
    return [bool]((& $ApiProbe) -and (& $WebProbe))
}

# Build 406: bounded independent local readiness checks after recovery.
# Missing/throwing probes are HOLD, never a successful task result.
function Get-HubPostBootHolds406 {
    param(
        [scriptblock]$VmProbe,
        [scriptblock]$OllamaProbe,
        [scriptblock]$ApiProbe,
        [scriptblock]$WebProbe,
        [scriptblock]$CameraProbe,
        [scriptblock]$VpnProbe,
        [ValidateRange(1,10)][int]$Attempts=5,
        [ValidateRange(0,5)][int]$DelaySeconds=2
    )
    $checks = [ordered]@{
        VM_FINAL_READINESS_HOLD=$VmProbe
        OLLAMA_FINAL_READINESS_HOLD=$OllamaProbe
        API_FINAL_READINESS_HOLD=$ApiProbe
        WEB_FINAL_READINESS_HOLD=$WebProbe
        GO2RTC_FINAL_READINESS_HOLD=$CameraProbe
        TAILSCALE_SERVICE_HOLD=$VpnProbe
    }
    foreach ($name in $checks.Keys) {
        $probe = $checks[$name]
        $ready = Wait-HubBootReady398 -Attempts $Attempts -DelaySeconds $DelaySeconds -Probe {
            try {
                if (-not $probe) { return $false }
                $value = @(& $probe)
                return ($value.Count -eq 1 -and $value[0] -is [bool] -and $value[0])
            } catch { return $false }
        }
        if (-not $ready) { Write-Output $name }
    }
}
