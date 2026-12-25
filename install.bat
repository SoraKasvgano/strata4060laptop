@echo off
REM One-click install: checks this PC, downloads Strata (pinned) + Qwen4 weights, prepares them, writes tuned configs.
REM Options:  install.bat -Source hf-mirror        (weights from hf-mirror.com; also: auto | huggingface | modelscope)
REM           install.bat -GhProxy https://ghfast.top/   (prefix for slow GitHub downloads)
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1" %*
pause
