@echo off
REM Qwen4-35B-A3B + vision, 128K context (recommended). K/V streamed from pinned RAM (--kv-resident 20480).
call "%~dp0scripts\run.cmd" qwen4-128k 17.5
