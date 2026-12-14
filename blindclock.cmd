@echo off
setlocal
cd /d "%~dp0"
if not defined QNX_BASE set "QNX_BASE=C:\qnx800"
call "%QNX_BASE%\qnxsdp-env.bat" >nul
@echo off
if not defined QNX_TARGET exit /b 1
python tools\windows.py %*
exit /b %errorlevel%
