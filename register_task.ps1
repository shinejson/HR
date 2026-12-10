# ============================================================
#  AWH HR - Register Windows Task Scheduler Job
#  Run this script ONCE as Administrator to set up auto-start
#  Usage: Right-click > Run with PowerShell (as Administrator)
# ============================================================

$TaskName    = "AWH_HR_Server"
$Description = "Airport West Hotel HR System - Auto-start Waitress WSGI server on LAN port 5000"
$ScriptPath  = "C:\xampp\htdocs\HR\start_server.bat"
$WorkDir     = "C:\xampp\htdocs\HR"

# Remove existing task if present
if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Existing task removed." -ForegroundColor Yellow
}

# Action: run the batch file hidden (no console window)
$Action = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c `"$ScriptPath`"" `
    -WorkingDirectory $WorkDir

# Trigger: at system startup (runs even before any user logs in)
$Trigger = New-ScheduledTaskTrigger -AtStartup

# Settings: restart on failure, run whether user is logged in or not
$Settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Hours 0) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew

# Principal: run as SYSTEM account with highest privileges (no login needed)
$Principal = New-ScheduledTaskPrincipal `
    -UserId "SYSTEM" `
    -LogonType ServiceAccount `
    -RunLevel Highest

# Register the task
Register-ScheduledTask `
    -TaskName $TaskName `
    -Description $Description `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Principal $Principal `
    -Force

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Task '$TaskName' registered successfully!" -ForegroundColor Green
Write-Host "  The HR server will auto-start on every system boot." -ForegroundColor Green
Write-Host "  Logs: C:\xampp\htdocs\HR\logs\server.log" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "To start the server NOW without rebooting, run:" -ForegroundColor Yellow
Write-Host "  Start-ScheduledTask -TaskName '$TaskName'" -ForegroundColor White
