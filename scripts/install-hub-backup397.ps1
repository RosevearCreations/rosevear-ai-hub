<# Build 397: explicit local enrollment only; reuse the existing DPAPI identity. #>
[CmdletBinding()]
param([ValidateSet('Inspect','Enroll')][string]$Action = 'Inspect')
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$worker = Join-Path $PSScriptRoot 'hub_backup_custody397.py'
$key = Join-Path $root 'logs\private-recovery\backup-key.dpapi'
$name = 'Rosevear AI Hub Daily Encrypted Backup'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$arguments = '-B "' + $worker + '" daily --repo-root "' + $root + '"'
$existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
$filesReady = (Test-Path -LiteralPath $python -PathType Leaf) -and
    (Test-Path -LiteralPath $worker -PathType Leaf) -and
    (Test-Path -LiteralPath $key -PathType Leaf)
if ($Action -eq 'Inspect') {
    $state = 'NOT_ENROLLED'
    if ($existing) {
        $owned = @($existing.Actions).Count -eq 1 -and
            $existing.Actions[0].Execute -ieq $python -and
            $existing.Actions[0].Arguments -ceq $arguments -and
            $existing.Principal.UserId -in @($identity.Name,$identity.User.Value) -and
            $existing.Principal.LogonType -eq 'Interactive' -and
            $existing.Principal.RunLevel -eq 'Limited'
        $state = if (-not $owned) { 'IDENTITY_HOLD' } elseif ($existing.State -eq 'Disabled') { 'DISABLED' } else { 'ENROLLED_AFTER_SIGN_IN' }
    }
    [ordered]@{existingFilesReady=[bool]$filesReady; taskState=$state;
        preLoginBackupVerified=$false; independentlyWitnessedCopy=$false} |
        ConvertTo-Json -Compress
    return
}
if ($existing) { throw 'HOLD_EXISTING_BACKUP_TASK; no overwrite.' }
if (-not $filesReady) { throw 'HOLD_EXISTING_PYTHON_AND_DPAPI_REQUIRED; no reinstall.' }
foreach ($file in @($python,$worker,$key)) {
    if ((Get-Item -LiteralPath $file -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'HOLD_LINKED_BACKUP_INPUT'
    }
}
# Prove the local backup worker can run first. Existing recent verified archive
# is reused; no key rotation, deletion or migration.
Push-Location -LiteralPath $root
try {
    & $python -B $worker daily --repo-root $root
    if ($LASTEXITCODE -ne 0) { throw 'HOLD_LOCAL_BACKUP_WORKER_FAILED' }
} finally { Pop-Location }
$taskAction = New-ScheduledTaskAction -Execute $python -Argument $arguments -WorkingDirectory $root
$logon = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
$daily = New-ScheduledTaskTrigger -Daily -At '02:00'
$principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName $name -Action $taskAction -Trigger @($logon,$daily) -Principal $principal -Settings $settings | Out-Null
Write-Output 'ENROLLED_AFTER_SIGN_IN; backup only; no live restore or deletion.'
