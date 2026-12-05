<# Read-only original-host enrollment review. Never registers tasks, executes
the relay, changes signer custody, or authorizes a runtime switch. Local paths
are supplied by the operator and never printed. Existing heartbeat stays intact. #>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$TaskName,
    [Parameter(Mandatory)][string]$RelayRoot,
    [Parameter(Mandatory)][string]$PythonPath
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
if ([Environment]::MachineName.ToUpperInvariant() -cne 'DESKTOP-AE894KC') {
    throw 'HOLD_ORIGINAL_HOST_REQUIRED'
}
. (Join-Path $PSScriptRoot 'HubUnattendedTaskIdentity357.ps1')
$owner=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$report=[ordered]@{
    schema='rosevear.hub.relay-enrollment-review409.v1'
    state='HOLD'
    existingConfiguration=$null
    proposedConfiguration=$null
    existingWorkerFilesVerified=$false
    changesMade=$false
    enrollmentAuthorized=$false
    independentPreLoginWitnessVerified=$false
    relayExecuted=$false
    cutoverReadiness410=$null
    cutoverAuthorized410=$false
}
try {
    if (-not [IO.Path]::IsPathRooted($RelayRoot) -or -not [IO.Path]::IsPathRooted($PythonPath)) {
        throw 'UNPINNED_PATH'
    }
    $root=[IO.Path]::GetFullPath($RelayRoot)
    $python=[IO.Path]::GetFullPath($PythonPath)
    $worker=Join-Path $root 'scripts\send-build432-sysop-relay.py'
    foreach ($item in @($root,$python,$worker)) {
        $entry=Get-Item -LiteralPath $item -ErrorAction Stop
        if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'REPARSE_POINT' }
    }
    if (-not (Test-Path -LiteralPath $root -PathType Container) -or
        -not (Test-Path -LiteralPath $python -PathType Leaf) -or
        -not (Test-Path -LiteralPath $worker -PathType Leaf) -or
        [IO.Path]::GetFileName($python) -ine 'python.exe') { throw 'WORKER_FILES_UNAVAILABLE' }
    $report.existingWorkerFilesVerified=$true
    $all=@(Get-ScheduledTask -ErrorAction Stop)
    $references=@($all | Where-Object {
        @($_.Actions | Where-Object {
            [string]$_.Arguments -match '(?i)(?:^|[\\/"\s])send-build432-sysop-relay\.py(?:["\s]|$)'
        }).Count -gt 0
    })
    $selected=@($all | Where-Object { $_.TaskPath -ceq '\' -and $_.TaskName -ceq $TaskName })
    if ($selected.Count -ne 1 -or $references.Count -ne 1 -or
        $references[0].TaskPath -cne '\' -or $references[0].TaskName -cne $TaskName) {
        throw 'EXISTING_TASK_NOT_UNIQUE'
    }
    $inputs=@{ExpectedPython=$python;ExpectedWorker=$worker;ExpectedRoot=$root;ExpectedUserId=$owner;WorkerReferenceCount=$references.Count}
    $report.existingConfiguration=Test-HubRelayEnrollment409 -Task $selected[0] @inputs
    # A local task result is only a scheduling observation, never receiver evidence.
    $idle410=([string]$selected[0].State -eq 'Ready')
    $recentSuccess410=$false
    try {
        $info410=Get-ScheduledTaskInfo -TaskName $selected[0].TaskName -TaskPath '\' -ErrorAction Stop
        $age410=([datetime]::UtcNow - $info410.LastRunTime.ToUniversalTime()).TotalSeconds
        $recentSuccess410=($info410.LastTaskResult -eq 0 -and $age410 -ge 0 -and $age410 -le 300)
    } catch { $recentSuccess410=$false }
    $report.cutoverReadiness410=[ordered]@{
        existingTaskReady=$idle410
        recentSuccessfulLocalTaskRun=$recentSuccess410
        localSchedulingReviewPass=($idle410 -and $recentSuccess410 -and
            $report.existingConfiguration.checks.actionExact -and
            $report.existingConfiguration.checks.principalSameSid)
        independentReceiverReceiptVerified=$false
        signerAndEnrolledCheckoutIndependentlyVerified=$false
        rollbackAndSafeWindowVerified=$false
        state='HOLD_INDEPENDENT_CUTOVER_EVIDENCE_REQUIRED'
    }
    if (-not $report.existingConfiguration.checks.actionExact -or
        -not $report.existingConfiguration.checks.principalSameSid) {
        throw 'EXISTING_ACTION_OR_ACCOUNT_REQUIRES_REVIEW'
    }
    # Construct only an in-memory definition. No password is requested here.
    $candidate=[pscustomobject]@{
        TaskPath='\'
        Actions=@(New-ScheduledTaskAction -Execute $python -Argument ('-B "'+$worker+'"') -WorkingDirectory $root)
        Triggers=@((New-ScheduledTaskTrigger -AtStartup),(New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Minutes 2)))
        Principal=(New-ScheduledTaskPrincipal -UserId $owner -LogonType Password -RunLevel Limited)
        Settings=(New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 1))
    }
    $report.proposedConfiguration=Test-HubRelayEnrollment409 -Task $candidate @inputs
    if ($report.proposedConfiguration.configurationMatches) {
        $report.state='LOCAL_PLAN_MATCHES_NOT_ENROLLED'
    }
} catch {
    # Do not print exception text: it may include private paths or identities.
    $report.state='HOLD_LOCAL_REVIEW_REQUIRED'
}
[pscustomobject]$report | ConvertTo-Json -Depth 8 -Compress
if ($report.state -ne 'LOCAL_PLAN_MATCHES_NOT_ENROLLED') { exit 2 }
