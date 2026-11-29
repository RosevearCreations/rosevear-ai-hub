# Build 393: reuse existing read-only printer-PC installation after sign-in.
# No private key generation, dependency install, hardware commands or service restart.
[CmdletBinding()]
param(
    [ValidateSet('Inspect','SendOnce','Enroll')]
    [string]$Action = 'Inspect',
    [string]$HubReceiptUrl = '',
    [string]$TrustedCaFile = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = Join-Path $env:LOCALAPPDATA 'Rosevear\PrinterPC'
$python = Join-Path $root '.venv\Scripts\python.exe'
$collector = Join-Path $root 'printer-pc-collector370.py'
$key = Join-Path $root 'private\printer370-key.pem'
$configPath = Join-Path $root 'private\observation393.json'
$runner = Join-Path $root 'resume-printer-pc393.ps1'
$lockPath = Join-Path $root 'private\observation393.lock'
$statusPath = Join-Path $root 'private\observation399-status.json'
$taskName = 'Rosevear Printer PC Read-only Observation'
$ready = (Test-Path -LiteralPath $python -PathType Leaf) -and
         (Test-Path -LiteralPath $collector -PathType Leaf) -and
         (Test-Path -LiteralPath $key -PathType Leaf)
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$expectedExe = Join-Path ([Environment]::GetFolderPath('System')) 'WindowsPowerShell\v1.0\powershell.exe'
$expectedArgs = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy RemoteSigned -File "' + $runner + '" -Action SendOnce'
function Test-OwnedTask393 {
    param($Existing)
    if (-not $Existing) { return $false }
    try {
        $logon = @($Existing.Triggers | Where-Object { $_.CimClass.CimClassName -eq 'MSFT_TaskLogonTrigger' })
        $repeat = @($Existing.Triggers | Where-Object { $_.CimClass.CimClassName -eq 'MSFT_TaskTimeTrigger' })
        if (@($Existing.Triggers).Count -ne 2 -or $logon.Count -ne 1 -or $repeat.Count -ne 1) { return $false }
        if (-not $logon[0].Enabled -or -not $repeat[0].Enabled -or
            $logon[0].UserId -notin @($identity.Name,$identity.User.Value) -or
            [string]$repeat[0].Repetition.Interval -ne 'PT5M' -or
            -not [string]::IsNullOrWhiteSpace([string]$repeat[0].Repetition.Duration) -or
            [string]$Existing.Settings.MultipleInstances -ne 'IgnoreNew' -or
            [string]$Existing.Settings.ExecutionTimeLimit -ne 'PT2M' -or
            -not $Existing.Settings.StartWhenAvailable) { return $false }
    } catch { return $false }
    return (@($Existing.Actions).Count -eq 1 -and
        $Existing.TaskPath -ceq '\' -and
        $Existing.Actions[0].Execute -ieq $expectedExe -and
        $Existing.Actions[0].Arguments -ceq $expectedArgs -and
        $Existing.Principal.UserId -in @($identity.Name,$identity.User.Value) -and
        $Existing.Principal.LogonType -eq 'Interactive' -and
        $Existing.Principal.RunLevel -eq 'Limited')
}
if ($Action -eq 'Inspect') {
    $state = if (-not $task) { 'NOT_ENROLLED' } elseif (-not (Test-OwnedTask393 $task)) { 'IDENTITY_HOLD' } elseif ($task.State -eq 'Disabled') { 'DISABLED' } else { 'ENROLLED_AFTER_SIGN_IN' }
    [ordered]@{
        existingClientReady = [bool]$ready
        configurationPresent = [bool](Test-Path -LiteralPath $configPath -PathType Leaf)
        observationTask = $state
        preLoginRecoveryVerified = $false
        machineCommands = 0
    } | ConvertTo-Json -Compress
    return
}
if (-not $ready) { throw 'HOLD_EXISTING_CLIENT_FILES_MISSING; no reinstall or key rotation performed.' }
function Assert-PrivateCustody393 {
    param([string]$Path)
    $item = Get-Item -LiteralPath $Path -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'HOLD_REPARSE_POINT_NOT_ALLOWED'
    }
    $allowed = @($identity.User.Value,'S-1-5-18','S-1-5-32-544')
    foreach ($rule in (Get-Acl -LiteralPath $Path).Access) {
        $sid = $rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        if ($rule.AccessControlType -eq 'Allow' -and $sid -notin $allowed) {
            throw 'HOLD_REVIEW_EXISTING_PRINTER_CLIENT_ACL'
        }
    }
}
# Fixed-size, redacted last-attempt record; written only under the observation lease.
function Write-ObservationStatus399 {
    param([ValidateSet('ACCEPTED','NOT_ACCEPTED','IN_PROGRESS')][string]$Code)
    if (Test-Path -LiteralPath $statusPath) { Assert-PrivateCustody393 $statusPath }
    $temporary = $statusPath + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    try {
        $payload = [ordered]@{version=1; code=$Code; recordedUtc=[DateTime]::UtcNow.ToString('o')} | ConvertTo-Json -Compress
        $stream = [IO.File]::Open($temporary,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        try {
            $bytes = [Text.Encoding]::UTF8.GetBytes($payload)
            $stream.Write($bytes,0,$bytes.Length)
            $stream.Flush($true)
        } finally { $stream.Dispose() }
        Assert-PrivateCustody393 $temporary
        if (Test-Path -LiteralPath $statusPath) {
            [IO.File]::Replace($temporary,$statusPath,$null)
        } else {
            [IO.File]::Move($temporary,$statusPath)
        }
    } finally {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
    }
}
function Invoke-Observation393 {
    param([string]$Url, [string]$Ca)
    Assert-PrivateCustody393 (Split-Path -Parent $key)
    Assert-PrivateCustody393 $key
    if (Test-Path -LiteralPath $lockPath) { Assert-PrivateCustody393 $lockPath }
    $lease = $null
    try {
        $lease = [IO.File]::Open($lockPath,[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    } catch [IO.IOException] {
        throw 'HOLD_OBSERVATION_BUSY'
    }
    try {
        Write-ObservationStatus399 'IN_PROGRESS'
        try {
            & $python $collector --key $key --include-usb --push-url $Url --ca-file $Ca
            if ($LASTEXITCODE -ne 0) { throw 'HOLD_SIGNED_OBSERVATION_NOT_ACCEPTED' }
        } catch {
            Write-ObservationStatus399 'NOT_ACCEPTED'
            throw
        }
        Write-ObservationStatus399 'ACCEPTED'
    } finally {
        $lease.Dispose()
    }
}
function Publish-NewFile399 {
    param([string]$Path,[byte[]]$Bytes)
    $temporary = $Path + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    try {
        $stream = [IO.File]::Open($temporary,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        try { $stream.Write($Bytes,0,$Bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
        Assert-PrivateCustody393 $temporary
        [IO.File]::Move($temporary,$Path)
    } finally {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
    }
}
function Test-PrivateDestination393 {
    param([string]$Value)
    $uri = [uri]$Value
    if (-not $uri.IsAbsoluteUri -or $uri.Scheme -cne 'https' -or $uri.Port -ne 8443 -or
        $uri.AbsolutePath -cne '/api/v1/workshop-gateway-370/receipt' -or $uri.Query -or $uri.Fragment -or $uri.UserInfo) {
        throw 'HOLD_EXACT_PRIVATE_RECEIPT_DESTINATION_REQUIRED'
    }
    $ip = $null
    if (-not [Net.IPAddress]::TryParse($uri.Host,[ref]$ip) -or $ip.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) {
        throw 'HOLD_PRIVATE_IPV4_REQUIRED'
    }
    $b = $ip.GetAddressBytes()
    if (-not ($b[0] -eq 10 -or ($b[0] -eq 172 -and $b[1] -ge 16 -and $b[1] -le 31) -or ($b[0] -eq 192 -and $b[1] -eq 168))) {
        throw 'HOLD_PRIVATE_IPV4_REQUIRED'
    }
    return $uri.AbsoluteUri
}
if ($Action -eq 'Enroll') {
    Assert-PrivateCustody393 (Split-Path -Parent $key)
    $enrollLock = Join-Path (Split-Path -Parent $key) 'enrollment399.lock'
    if (Test-Path -LiteralPath $enrollLock) { Assert-PrivateCustody393 $enrollLock }
    $enrollLease = [IO.File]::Open($enrollLock,[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    try {
    $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($task) {
        throw 'HOLD_EXISTING_ENROLLMENT; no overwrite or duplicate task.'
    }
    $url = Test-PrivateDestination393 $HubReceiptUrl
    if (-not [IO.Path]::IsPathRooted($TrustedCaFile) -or -not (Test-Path -LiteralPath $TrustedCaFile -PathType Leaf)) {
        throw 'HOLD_EXISTING_TRUSTED_CA_REQUIRED'
    }
    $ca = (Resolve-Path -LiteralPath $TrustedCaFile).Path
    $caHash = (Get-FileHash -LiteralPath $ca -Algorithm SHA256).Hash
    # Only identical partial files may be reused. An old/different runner
    # requires supervised review; never replace it or repin the destination.
    if (Test-Path -LiteralPath $configPath) {
        Assert-PrivateCustody393 $configPath
        if ((Get-Item -LiteralPath $configPath).Length -gt 8192) { throw 'HOLD_PARTIAL_CONFIG_SIZE' }
        $prior = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
        if (@($prior.PSObject.Properties.Name).Count -ne 3 -or
            [string]$prior.url -cne $url -or [string]$prior.ca -ine $ca -or
            [string]$prior.caHash -cne $caHash) { throw 'HOLD_PARTIAL_CONFIG_MISMATCH' }
    }
    if (Test-Path -LiteralPath $runner) {
        Assert-PrivateCustody393 $runner
        if ((Get-FileHash -LiteralPath $runner -Algorithm SHA256).Hash -cne
            (Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash) { throw 'HOLD_PARTIAL_RUNNER_MISMATCH' }
    }
    # First demonstrate actual admitted receipt with existing key before enrolling.
    try { Invoke-Observation393 $url $ca }
    catch { throw 'HOLD_FIRST_SIGNED_RECEIPT_NOT_ACCEPTED; inspect existing local custody and private TLS.' }
    if (-not (Test-Path -LiteralPath $configPath)) {
        $payload = [ordered]@{url=$url; ca=$ca; caHash=$caHash} | ConvertTo-Json -Compress
        Publish-NewFile399 $configPath ([Text.Encoding]::UTF8.GetBytes($payload))
    }
    if (-not (Test-Path -LiteralPath $runner)) {
        Publish-NewFile399 $runner ([IO.File]::ReadAllBytes($PSCommandPath))
    }
    Assert-PrivateCustody393 $configPath
    Assert-PrivateCustody393 $runner
    $actionSpec = New-ScheduledTaskAction -Execute $expectedExe -Argument $expectedArgs
    $logon = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
    $repeat = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 5)
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -StartWhenAvailable
    $principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $taskName -Action $actionSpec -Trigger @($logon,$repeat) -Settings $settings -Principal $principal | Out-Null
    Write-Output 'ENROLLED_AFTER_SIGN_IN; existing key retained; no hardware commands.'
    return
    } finally { $enrollLease.Dispose() }
}
if ($task -and -not (Test-OwnedTask393 $task)) { throw 'HOLD_TASK_IDENTITY_MISMATCH' }
if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) { throw 'HOLD_ONE_TIME_ENROLLMENT_REQUIRED' }
Assert-PrivateCustody393 $configPath
if ((Get-Item -LiteralPath $configPath).Length -gt 8192) { throw 'HOLD_CONFIG_SIZE' }
$config = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
$url = Test-PrivateDestination393 $config.url
if (-not (Test-Path -LiteralPath $config.ca -PathType Leaf) -or
    (Get-FileHash -LiteralPath $config.ca -Algorithm SHA256).Hash -cne $config.caHash) {
    throw 'HOLD_TRUSTED_CA_CHANGED'
}
Invoke-Observation393 $url $config.ca
Write-Output 'SIGNED_OBSERVATION_ACCEPTED; no physical identity or live printer progress inferred.'
