<# Build 357 Windows runner synthetic fixtures only.
   Builds in-memory CIM actions, triggers and principal. NEVER registers,
   enables, disables, starts or stops a Windows task or process.
#>
[CmdletBinding()]param()
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'HubUnattendedTaskIdentity357.ps1')
$expectedUser=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$psExe=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$worker=Join-Path $PSScriptRoot 'boot-hub-unattended356.ps1'
$argsExpected='-WindowStyle Hidden -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $worker + '" -Run'
$action=New-ScheduledTaskAction -Execute $psExe -Argument $argsExpected
$boot=New-ScheduledTaskTrigger -AtStartup
$time=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Minutes 5)
$principal=New-ScheduledTaskPrincipal -UserId $expectedUser -LogonType Password
$fixture=[pscustomobject]@{
    TaskPath='\'
    Actions=@($action)
    Triggers=@($boot)
    Principal=$principal
}
$good=Test-HubUnattendedTaskIdentity357 -Task $fixture -TriggerKind Boot -ExpectedExecutable $psExe -ExpectedArguments $argsExpected -ExpectedUserId $expectedUser
if (-not $good.identityVerified -or @($good.reasonCodes).Count -ne 0) {
    throw ('SYNTHETIC_BOOT_TASK_REJECTED: ' + ($good.reasonCodes -join ','))
}
$fixture.Triggers=@($time)
$goodTime=Test-HubUnattendedTaskIdentity357 -Task $fixture -TriggerKind Time -ExpectedExecutable $psExe -ExpectedArguments $argsExpected -ExpectedUserId $expectedUser
if (-not $goodTime.identityVerified) {
    throw ('SYNTHETIC_RECOVERY_TASK_REJECTED: ' + ($goodTime.reasonCodes -join ','))
}
$badAction=New-ScheduledTaskAction -Execute $psExe -Argument '-Run -UnexpectedArgument'
$fixture.Actions=@($badAction)
$bad=Test-HubUnattendedTaskIdentity357 -Task $fixture -TriggerKind Time -ExpectedExecutable $psExe -ExpectedArguments $argsExpected -ExpectedUserId $expectedUser
if ($bad.identityVerified -or $bad.reasonCodes -notcontains 'ARGUMENTS_MISMATCH') {
    throw 'SYNTHETIC_MALICIOUS_ARGUMENTS_NOT_REJECTED'
}
$fixture.Actions=@($action)
$fixture.Principal=[pscustomobject]@{UserId=$expectedUser;LogonType='Interactive'}
$badLogon=Test-HubUnattendedTaskIdentity357 -Task $fixture -TriggerKind Time -ExpectedExecutable $psExe -ExpectedArguments $argsExpected -ExpectedUserId $expectedUser
if ($badLogon.identityVerified -or $badLogon.reasonCodes -notcontains 'PASSWORD_LOGON_MISMATCH') {
    throw 'SYNTHETIC_INTERACTIVE_TASK_NOT_REJECTED'
}
$missing=Test-HubUnattendedTaskIdentity357 -Task $null -TriggerKind Boot -ExpectedExecutable $psExe -ExpectedArguments $argsExpected -ExpectedUserId $expectedUser
if ($missing.identityVerified -or $missing.reasonCodes -notcontains 'TASK_ABSENT') {
    throw 'SYNTHETIC_ABSENT_TASK_NOT_REJECTED'
}
# Build407: diagnostic categories must never confer identity or authority.
$cases407 = @(
    @{ Actual=$argsExpected; Expected='EXACT' },
    @{ Actual=$argsExpected.ToUpperInvariant(); Expected='CASE_ONLY_DIFFERENCE' },
    @{ Actual=(' ' + $argsExpected + ' '); Expected='OUTER_WHITESPACE_DIFFERENCE' },
    @{ Actual=(' ' + $argsExpected.ToUpperInvariant() + ' '); Expected='CASE_AND_OUTER_WHITESPACE_DIFFERENCE' },
    @{ Actual=($argsExpected + ' -UnexpectedArgument'); Expected='SUBSTANTIVE_OR_UNRECOGNIZED_DIFFERENCE' },
    @{ Actual=''; Expected='ARGUMENTS_MISSING' }
)
foreach ($case407 in $cases407) {
    $diagnostic407=Get-HubBootArgumentDiagnostic407 -Actual $case407.Actual -Expected $argsExpected
    if ($diagnostic407 -cne $case407.Expected) { throw 'ARGUMENT_DIAGNOSTIC_407_MISMATCH' }
}
$fixture.Principal=$principal
$fixture.Actions=@(New-ScheduledTaskAction -Execute $psExe -Argument $argsExpected.ToUpperInvariant())
$caseOnly407=Test-HubUnattendedTaskIdentity357 -Task $fixture -TriggerKind Time -ExpectedExecutable $psExe -ExpectedArguments $argsExpected -ExpectedUserId $expectedUser
if ($caseOnly407.identityVerified -or $caseOnly407.representationDifferenceAuthorizesChange407 -or
    $caseOnly407.argumentDiagnostic407 -cne 'CASE_ONLY_DIFFERENCE' -or
    $caseOnly407.reasonCodes -notcontains 'ARGUMENTS_MISMATCH') {
    throw 'CASE_ONLY_DIAGNOSTIC_WEAKENED_IDENTITY'
}
# Build421: only the fixed PowerShell switches may differ by ASCII case.
$switchCase421='-windowstyle hidden -noprofile -noninteractive -executionpolicy bypass -file "' + $worker + '" -run'
$fixture.Actions=@(New-ScheduledTaskAction -Execute $psExe -Argument $switchCase421)
$known421=Test-HubUnattendedTaskIdentity357 -Task $fixture -TriggerKind Time -ExpectedExecutable $psExe -ExpectedArguments $argsExpected -ExpectedUserId $expectedUser
if (-not $known421.identityVerified -or -not $known421.knownPowerShellSwitchCaseEquivalent421 -or $known421.checks.argumentsExact) {
    throw 'KNOWN_SWITCH_CASE421_REJECTED'
}
foreach ($bad421 in @(
    ($switchCase421 + ' -UnexpectedArgument'),
    ($switchCase421.Replace(' -run',' -checkonly')),
    ($switchCase421.Replace($worker,$worker.ToUpperInvariant())),
    ($switchCase421.Replace(' -file ','  -file ')),
    ($switchCase421 + [char]10)
)) {
    $fixture.Actions=@(New-ScheduledTaskAction -Execute $psExe -Argument $bad421)
    $refusal421=Test-HubUnattendedTaskIdentity357 -Task $fixture -TriggerKind Time -ExpectedExecutable $psExe -ExpectedArguments $argsExpected -ExpectedUserId $expectedUser
    if ($refusal421.identityVerified -or $refusal421.knownPowerShellSwitchCaseEquivalent421) {
        throw 'CHANGED_ARGUMENT421_ACCEPTED'
    }
}
Write-Output 'BUILD357_IN_MEMORY_WINDOWS_IDENTITY_FIXTURES_PASSED_NO_TASKS_REGISTERED'

# Build409: actual in-memory Windows task primitives, never a registered task.
$relayRoot409=Split-Path -Parent $PSScriptRoot
$relayWorker409=Join-Path $PSScriptRoot 'send-build432-sysop-relay.py'
$python409=Join-Path $relayRoot409 '.venv\Scripts\python.exe'
$relayArgs409='-B "' + $relayWorker409 + '"'
$relayAction409=New-ScheduledTaskAction -Execute $python409 -Argument $relayArgs409 -WorkingDirectory $relayRoot409
$relayBoot409=New-ScheduledTaskTrigger -AtStartup
$relayTime409=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Minutes 2)
$relayPrincipal409=New-ScheduledTaskPrincipal -UserId $expectedUser -LogonType Password -RunLevel Limited
$relaySettings409=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 1)
$relayFixture409=[pscustomobject]@{
    TaskPath='\'; Actions=@($relayAction409); Triggers=@($relayBoot409,$relayTime409)
    Principal=$relayPrincipal409; Settings=$relaySettings409
}
$inputs409=@{ExpectedPython=$python409;ExpectedWorker=$relayWorker409;ExpectedRoot=$relayRoot409;ExpectedUserId=$expectedUser;WorkerReferenceCount=1}
$good409=Test-HubRelayEnrollment409 -Task $relayFixture409 @inputs409
if (-not $good409.configurationMatches -or $good409.enrollmentAuthorized -or $good409.independentPreLoginWitnessVerified) {
    throw ('RELAY409_VALID_CONFIGURATION_REJECTED: ' + ($good409.holdCodes -join ','))
}
$inputs409.WorkerReferenceCount=2
if ((Test-HubRelayEnrollment409 -Task $relayFixture409 @inputs409).configurationMatches) { throw 'RELAY409_DUPLICATE_ACCEPTED' }
$inputs409.WorkerReferenceCount=1
$relayFixture409.Triggers=@($relayTime409)
if ((Test-HubRelayEnrollment409 -Task $relayFixture409 @inputs409).configurationMatches) { throw 'RELAY409_NO_BOOT_ACCEPTED' }
$relayFixture409.Triggers=@($relayBoot409,$relayTime409)
$relayFixture409.Principal=New-ScheduledTaskPrincipal -UserId $expectedUser -LogonType Interactive -RunLevel Limited
if ((Test-HubRelayEnrollment409 -Task $relayFixture409 @inputs409).configurationMatches) { throw 'RELAY409_INTERACTIVE_ACCEPTED' }
$relayFixture409.Principal=$relayPrincipal409
$relayFixture409.Actions=@(New-ScheduledTaskAction -Execute $python409 -Argument ($relayArgs409 + ' --check-only') -WorkingDirectory $relayRoot409)
if ((Test-HubRelayEnrollment409 -Task $relayFixture409 @inputs409).configurationMatches) { throw 'RELAY409_CHANGED_ACTION_ACCEPTED' }
$relayFixture409.Actions=@($relayAction409)
$relayFixture409.Settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances Parallel -ExecutionTimeLimit (New-TimeSpan -Minutes 1)
if ((Test-HubRelayEnrollment409 -Task $relayFixture409 @inputs409).configurationMatches) { throw 'RELAY409_PARALLEL_ACCEPTED' }
Write-Output 'BUILD409_RELAY_CONFIGURATION_FIXTURES_PASSED_NO_TASKS_REGISTERED'
$tokens409=$null
$parseErrors409=$null
$null=[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot 'inspect-relay-enrollment409.ps1'),[ref]$tokens409,[ref]$parseErrors409)
if (@($parseErrors409).Count -ne 0) { throw 'RELAY409_INSPECTOR_PARSE_FAILED' }
