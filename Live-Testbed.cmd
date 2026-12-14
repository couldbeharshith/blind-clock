@echo off
setlocal
cd /d "%~dp0"
set "ip=192.168.249.71"
if not "%~1"=="" set "ip=%~1"
echo BlindClock live testbed. Leave this window open. Press Ctrl+C to close the bridge.
echo Requires the running VMware guest and deployed programs. See docs\RUN.md for setup.
call blindclock.cmd "%ip%" --serve-only --open
if errorlevel 1 pause
