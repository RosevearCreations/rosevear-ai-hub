$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'HubBootCoordination398.ps1')
$path = Join-Path ([IO.Path]::GetTempPath()) ('boot398-' + [guid]::NewGuid() + '.lock')
$lease = $null
try {
    $lease = Enter-HubBootLease398 $path
    if (-not $lease) { throw 'FIRST_LEASE_FAILED' }
    $second = Enter-HubBootLease398 $path
    if ($second) { $second.Dispose(); throw 'DUPLICATE_LEASE' }
    $lease.Dispose(); $lease = $null
    $lease = Enter-HubBootLease398 $path
    if (-not $lease) { throw 'LEASE_NOT_RECOVERED' }
    $script:checks398 = 0
    if (-not (Wait-HubBootReady398 -Attempts 3 -DelaySeconds 0 -Probe { $script:checks398++; $script:checks398 -eq 3 })) { throw 'DELAYED_READINESS_FAILED' }
    if (Wait-HubBootReady398 -Attempts 2 -DelaySeconds 0 -Probe { $false }) { throw 'FALSE_READY' }
    if (Test-HubGatewayDependency398 -RecoveryPassed $false -ApiProbe { throw 'PROBE_ON_HOLD' } -WebProbe { $true }) { throw 'GATEWAY_ON_HOLD' }
    if (Test-HubGatewayDependency398 -RecoveryPassed $true -ApiProbe { $true } -WebProbe { $false }) { throw 'MISSING_WEB_ALLOWED' }
    if (-not (Test-HubGatewayDependency398 -RecoveryPassed $true -ApiProbe { $true } -WebProbe { $true })) { throw 'READY_GATEWAY_BLOCKED' }
} finally {
    if ($lease) { $lease.Dispose() }
    Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue
}
Write-Output 'Build398 coordination fixtures passed; no devices or tasks changed.'

# Build406: test actual readiness aggregation without touching any services.
$healthy = @{
    VmProbe={ $true }; OllamaProbe={ $true }; ApiProbe={ $true }
    WebProbe={ $true }; CameraProbe={ $true }; VpnProbe={ $true }
    Attempts=2; DelaySeconds=0
}
if (@(Get-HubPostBootHolds406 @healthy).Count -ne 0) { throw 'HEALTHY_BOOT_HELD' }
$failed = $healthy.Clone()
$failed.CameraProbe = { $false }
$failed.VpnProbe = { throw 'UNAVAILABLE' }
$failed.ApiProbe = { 'not-a-boolean' }
$holds = @(Get-HubPostBootHolds406 @failed)
if ($holds.Count -ne 3 -or 'GO2RTC_FINAL_READINESS_HOLD' -notin $holds -or
    'TAILSCALE_SERVICE_HOLD' -notin $holds -or 'API_FINAL_READINESS_HOLD' -notin $holds) {
    throw 'FINAL_READINESS_FALSE_SUCCESS'
}
$script:camera406 = 0
$delayed = $healthy.Clone()
$delayed.CameraProbe = { $script:camera406++; $script:camera406 -eq 2 }
if (@(Get-HubPostBootHolds406 @delayed).Count -ne 0) { throw 'DELAYED_CAMERA_RECOVERY_HELD' }
$missing = $healthy.Clone()
$missing.Remove('WebProbe')
if ('WEB_FINAL_READINESS_HOLD' -notin @(Get-HubPostBootHolds406 @missing)) {
    throw 'MISSING_PROBE_FALSE_SUCCESS'
}
# A noisy/malformed probe must not be coerced into a successful Boolean.
$noisy = $healthy.Clone()
$noisy.OllamaProbe = { 'diagnostic'; $true }
if ('OLLAMA_FINAL_READINESS_HOLD' -notin @(Get-HubPostBootHolds406 @noisy)) {
    throw 'MULTIPLE_PROBE_VALUES_FALSE_SUCCESS'
}
Write-Output 'Build406 postboot readiness fixtures passed; no devices or tasks changed.'
