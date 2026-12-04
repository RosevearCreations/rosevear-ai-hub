<# Build 357 / QL-466. PURE read-only task identity evaluation.
   Never output task action paths, arguments, accounts, passwords, host-specific
   scheduled task XML, private config or user directories. Do not mutate tasks.
#>
Set-StrictMode -Version Latest

function Resolve-HubUnattendedSid357 {
    param([AllowEmptyString()][string]$Identity)
    if ([string]::IsNullOrWhiteSpace($Identity)) { return '' }
    try {
        if ($Identity -match '^S-\d+-\d+(-\d+)+$') {
            return ([Security.Principal.SecurityIdentifier]::new($Identity)).Value
        }
        return ([Security.Principal.NTAccount]::new($Identity)).Translate(
            [Security.Principal.SecurityIdentifier]).Value
    } catch { return '' }
}

# Build407: classify representation differences without weakening strict identity.
# No raw arguments, file paths, account names, or command content leave this helper.
function Get-HubBootArgumentDiagnostic407 {
    param([AllowEmptyString()][string]$Actual,[AllowEmptyString()][string]$Expected)
    if ([string]::IsNullOrWhiteSpace($Actual) -or [string]::IsNullOrWhiteSpace($Expected)) {
        return 'ARGUMENTS_MISSING'
    }
    if ($Actual -ceq $Expected) { return 'EXACT' }
    if ([string]::Equals($Actual,$Expected,[StringComparison]::OrdinalIgnoreCase)) {
        return 'CASE_ONLY_DIFFERENCE'
    }
    if ([string]::Equals($Actual.Trim(),$Expected.Trim(),[StringComparison]::Ordinal)) {
        return 'OUTER_WHITESPACE_DIFFERENCE'
    }
    if ([string]::Equals($Actual.Trim(),$Expected.Trim(),[StringComparison]::OrdinalIgnoreCase)) {
        return 'CASE_AND_OUTER_WHITESPACE_DIFFERENCE'
    }
    return 'SUBSTANTIVE_OR_UNRECOGNIZED_DIFFERENCE'
}

function Test-HubUnattendedTaskIdentity357 {
    [CmdletBinding()]
    param(
        [AllowNull()][object]$Task,
        [Parameter(Mandatory)][ValidateSet('Boot','Time')][string]$TriggerKind,
        [Parameter(Mandatory)][string]$ExpectedExecutable,
        [Parameter(Mandatory)][string]$ExpectedArguments,
        [Parameter(Mandatory)][string]$ExpectedUserId
    )
    $argumentDiagnostic407 = 'ACTION_UNAVAILABLE'
    $fields = [ordered]@{
        taskPresent=$false
        rootTaskPath=$false
        exactlyOneAction=$false
        executableExact=$false
        argumentsExact=$false
        exactlyOneTrigger=$false
        triggerKindExact=$false
        recoveryIntervalExact=$false
        recoveryDurationIndefinite=$false
        principalSameSid=$false
        passwordBatchLogon=$false
    }
    if ($null -ne $Task) {
        $fields.taskPresent=$true
        $fields.rootTaskPath=([string]$Task.TaskPath -ceq '\')
        $actions=@($Task.Actions)
        $triggers=@($Task.Triggers)
        $fields.exactlyOneAction=($actions.Count -eq 1)
        $fields.exactlyOneTrigger=($triggers.Count -eq 1)
        if ($fields.exactlyOneAction) {
            $exe=[string]$actions[0].Execute
            try {
                if ([IO.Path]::IsPathRooted($exe)) {
                    $fields.executableExact=([IO.Path]::GetFullPath($exe) -ieq
                        [IO.Path]::GetFullPath($ExpectedExecutable))
                }
            } catch { $fields.executableExact=$false }
            $fields.argumentsExact=([string]$actions[0].Arguments -ceq $ExpectedArguments)
            $argumentDiagnostic407=Get-HubBootArgumentDiagnostic407 -Actual ([string]$actions[0].Arguments) -Expected $ExpectedArguments
        }
        if ($fields.exactlyOneTrigger) {
            $fields.triggerKindExact=(
                [string]$triggers[0].CimClass.CimClassName -eq
                ('MSFT_Task' + $TriggerKind + 'Trigger'))
            if ($TriggerKind -eq 'Time') {
                $fields.recoveryIntervalExact=(
                    [string]$triggers[0].Repetition.Interval -eq 'PT5M')
                $fields.recoveryDurationIndefinite=(
                    [string]::IsNullOrWhiteSpace([string]$triggers[0].Repetition.Duration))
            } else {
                $fields.recoveryIntervalExact=$true
                $fields.recoveryDurationIndefinite=$true
            }
        }
        $expectedSid=Resolve-HubUnattendedSid357 -Identity $ExpectedUserId
        $actualSid=Resolve-HubUnattendedSid357 -Identity ([string]$Task.Principal.UserId)
        $fields.principalSameSid=(
            -not [string]::IsNullOrWhiteSpace($expectedSid) -and
            $actualSid -eq $expectedSid)
        $fields.passwordBatchLogon=(
            [string]$Task.Principal.LogonType -eq 'Password')
    }
    $reasonCodes=@(
        foreach ($entry in $fields.GetEnumerator()) {
            if ($entry.Value -ne $true) {
                switch ($entry.Key) {
                    'taskPresent' {'TASK_ABSENT'}
                    'rootTaskPath' {'TASK_PATH_MISMATCH'}
                    'exactlyOneAction' {'ACTION_COUNT_MISMATCH'}
                    'executableExact' {'EXECUTABLE_MISMATCH'}
                    'argumentsExact' {'ARGUMENTS_MISMATCH'}
                    'exactlyOneTrigger' {'TRIGGER_COUNT_MISMATCH'}
                    'triggerKindExact' {'TRIGGER_KIND_MISMATCH'}
                    'recoveryIntervalExact' {'RECOVERY_INTERVAL_MISMATCH'}
                    'recoveryDurationIndefinite' {'RECOVERY_DURATION_MISMATCH'}
                    'principalSameSid' {'ACCOUNT_SID_MISMATCH'}
                    'passwordBatchLogon' {'PASSWORD_LOGON_MISMATCH'}
                }
            }
        }
    )
    return [pscustomobject]@{
        schema='rosevear.hub.unattended-identity357.v1'
        taskPresent=[bool]$fields.taskPresent
        identityVerified=($reasonCodes.Count -eq 0)
        checks=[pscustomobject]$fields
        reasonCodes=@($reasonCodes)
        argumentDiagnostic407=$argumentDiagnostic407
        representationDifferenceAuthorizesChange407=$false
        changesMade=$false
    }
}

# Build409: evaluate a proposed noninteractive relay task, never register it.
# Existing signer custody and independently observed receipts remain separate.
function Test-HubRelayEnrollment409 {
    [CmdletBinding()]
    param(
        [AllowNull()][object]$Task,
        [Parameter(Mandatory)][string]$ExpectedPython,
        [Parameter(Mandatory)][string]$ExpectedWorker,
        [Parameter(Mandatory)][string]$ExpectedRoot,
        [Parameter(Mandatory)][string]$ExpectedUserId,
        [ValidateRange(0,2147483647)][int]$WorkerReferenceCount
    )
    $flags=[ordered]@{
        uniqueWorkerReference=($WorkerReferenceCount -eq 1)
        taskPresent=$false
        rootTaskPath=$false
        actionExact=$false
        principalSameSid=$false
        passwordBatchLogon=$false
        limitedRunLevel=$false
        startupAndRecurrenceExact=$false
        startWhenAvailable=$false
        noConcurrentInstances=$false
        boundedExecution=$false
    }
    if ($null -ne $Task) {
        $flags.taskPresent=$true
        try {
            $flags.rootTaskPath=([string]$Task.TaskPath -ceq '\')
            $actions=@($Task.Actions)
            if ($actions.Count -eq 1 -and
                [IO.Path]::IsPathRooted([string]$actions[0].Execute) -and
                [IO.Path]::IsPathRooted([string]$actions[0].WorkingDirectory) -and
                [IO.Path]::IsPathRooted($ExpectedPython) -and
                [IO.Path]::IsPathRooted($ExpectedWorker) -and
                [IO.Path]::IsPathRooted($ExpectedRoot)) {
                $expectedArgs='-B "' + $ExpectedWorker + '"'
                $flags.actionExact=(
                    [IO.Path]::GetFullPath([string]$actions[0].Execute) -ieq [IO.Path]::GetFullPath($ExpectedPython) -and
                    [IO.Path]::GetFullPath([string]$actions[0].WorkingDirectory) -ieq [IO.Path]::GetFullPath($ExpectedRoot) -and
                    [string]$actions[0].Arguments -ceq $expectedArgs)
            }
            $sid=Resolve-HubUnattendedSid357 -Identity $ExpectedUserId
            $actualSid=Resolve-HubUnattendedSid357 -Identity ([string]$Task.Principal.UserId)
            $flags.principalSameSid=($sid -ne '' -and $sid -eq $actualSid)
            $flags.passwordBatchLogon=([string]$Task.Principal.LogonType -eq 'Password')
            $flags.limitedRunLevel=([string]$Task.Principal.RunLevel -eq 'Limited')
            $triggers=@($Task.Triggers)
            $boot=@($triggers | Where-Object { [string]$_.CimClass.CimClassName -eq 'MSFT_TaskBootTrigger' })
            $time=@($triggers | Where-Object { [string]$_.CimClass.CimClassName -eq 'MSFT_TaskTimeTrigger' })
            if ($triggers.Count -eq 2 -and $boot.Count -eq 1 -and $time.Count -eq 1) {
                $flags.startupAndRecurrenceExact=(
                    $boot[0].Enabled -eq $true -and $time[0].Enabled -eq $true -and
                    ($null -eq $boot[0].Repetition -or [string]::IsNullOrWhiteSpace([string]$boot[0].Repetition.Interval)) -and
                    [string]::IsNullOrWhiteSpace([string]$boot[0].EndBoundary) -and
                    [string]::IsNullOrWhiteSpace([string]$time[0].EndBoundary) -and
                    [string]$time[0].Repetition.Interval -ceq 'PT2M' -and
                    [string]::IsNullOrWhiteSpace([string]$time[0].Repetition.Duration))
            }
            $flags.startWhenAvailable=($Task.Settings.StartWhenAvailable -eq $true)
            $flags.noConcurrentInstances=([string]$Task.Settings.MultipleInstances -eq 'IgnoreNew')
            $flags.boundedExecution=([string]$Task.Settings.ExecutionTimeLimit -ceq 'PT1M')
        } catch {
            # Malformed or incomplete CIM evidence cannot certify enrollment.
            $flags.actionExact=$false
        }
    }
    $holds=@(foreach ($item in $flags.GetEnumerator()) {
        if ($item.Value -ne $true) { [string]$item.Key }
    })
    return [pscustomobject]@{
        schema='rosevear.hub.relay-enrollment409.v1'
        configurationMatches=($holds.Count -eq 0)
        checks=[pscustomobject]$flags
        holdCodes=$holds
        changesMade=$false
        enrollmentAuthorized=$false
        independentPreLoginWitnessVerified=$false
    }
}
