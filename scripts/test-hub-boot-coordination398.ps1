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
