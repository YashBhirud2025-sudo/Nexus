param(
    [switch]$Unregister
)

$ErrorActionPreference = "Stop"
$TaskName = "NEXUSHostAgent"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$StartScript = Join-Path $ProjectRoot "scripts\start_nexus.ps1"

if ($Unregister) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "[NEXUS] Startup task '$TaskName' removed." -ForegroundColor Yellow
    exit 0
}

$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$StartScript`""
$Trigger = New-ScheduledTaskTrigger -AtLogOn
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "NEXUS Local Laptop Companion Host Agent" -Force | Out-Null
Write-Host "[NEXUS] Registered logon startup task '$TaskName'." -ForegroundColor Green
