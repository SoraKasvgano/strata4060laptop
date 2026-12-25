@echo off
REM Qwen4-35B-A3B + vision, 64K context (K/V in VRAM, --kv-grow). Needs ~1.3 GB less free RAM than 128K.
call "%~dp0scripts\run.cmd" qwen4-64k 16
