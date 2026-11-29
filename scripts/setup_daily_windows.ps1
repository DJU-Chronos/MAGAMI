<#
하루 1번 메인 공지 칸을 확인하도록 Windows 작업 스케줄러에 등록한다.

    powershell -ExecutionPolicy Bypass -File scripts\setup_daily_windows.ps1                # 매일 09:00
    powershell -ExecutionPolicy Bypass -File scripts\setup_daily_windows.ps1 -Time 18:30    # 시각 바꾸기
    powershell -ExecutionPolicy Bypass -File scripts\setup_daily_windows.ps1 -WhatIf        # 등록하지 않고 내용만 보기
    powershell -ExecutionPolicy Bypass -File scripts\setup_daily_windows.ps1 -Remove        # 등록 해제

공용 PC에서는 등록하지 않는다. (메일 비밀번호가 든 .env와 예약 작업이 남는다)
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidatePattern('^([01]\d|2[0-3]):[0-5]\d$')]
    [string]$Time = '09:00',
    [switch]$Remove
)
$ErrorActionPreference = 'Stop'
$TaskName = 'MAGAMI daily'
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$Log = Join-Path $Root 'data\daily.log'

if ($Remove) {
    if (-not (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue)) {
        Write-Host '등록된 작업이 없습니다.'
    } elseif ($PSCmdlet.ShouldProcess($TaskName, '예약 작업 해제')) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host '예약 작업을 해제했습니다.'
    }
    return
}

if (-not (Test-Path -LiteralPath $Python)) {
    throw "가상환경(.venv)이 없습니다. docs/daily-automation.md의 '내 컴퓨터에서 매일 실행' 1번을 먼저 하세요."
}

# 결과는 data\daily.log에 이어서 적는다
$Arguments = '/d /s /c ""{0}" -X utf8 -m magami.daily >> "{1}" 2>&1"' -f $Python, $Log
$Action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument $Arguments -WorkingDirectory $Root
$Trigger = New-ScheduledTaskTrigger -Daily -At $Time
# 그 시각에 PC가 꺼져 있었으면 다음에 켜졌을 때 한 번 실행한다
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10)

Write-Host "실행: cmd.exe $Arguments"
if ($PSCmdlet.ShouldProcess($TaskName, "매일 $Time 예약 작업 등록")) {
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
    Write-Host "등록했습니다. 매일 $Time 에 한 번 실행되고 결과는 data\daily.log에 남습니다."
}
