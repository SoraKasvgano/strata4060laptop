@echo off
REM usage: run.cmd qwen4-128k | qwen4-64k   (called by run-128k.bat / run-64k.bat)
setlocal
set "NAME=%~1"
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
set "CTRL=%ROOT%\strata\control"
set "CFG=%ROOT%\strata\configs\%NAME%.json"
if not exist "%CFG%" (
  echo Config %CFG% not found. Run install.bat first.
  pause
  exit /b 1
)
title Strata %NAME% - Qwen4-35B-A3B UD-IQ3_XXS + vision
REM The expert arena (13.2 GiB) must fit in free RAM, otherwise experts are read from the SSD (a few tok/s).
powershell -NoProfile -Command "$f=[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB,1); Write-Host ('Free RAM: ' + $f + ' GB (need about %~2 GB)'); if ($f -lt %~2) { Write-Host 'WARNING: not enough free RAM - close LM Studio / browsers / games first, or decode drops to a few tok/s.' -ForegroundColor Yellow }"
set "PYTHONUTF8=1"
cd /d "%CTRL%"
"%CTRL%\python\python.exe" "%CTRL%\serve\server.py" --engine strata --config "%CFG%" --port 8080 --open
if errorlevel 1 pause
