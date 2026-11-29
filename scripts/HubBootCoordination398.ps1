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
