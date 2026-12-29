@echo off
REM Run this script as Administrator to start voice_service.py at Windows Boot as SYSTEM.
setlocal
set SCRIPT_DIR=%~dp0
set SCHTASKS_EXE=%SystemRoot%\System32\schtasks.exe
set PYTHON_EXE=C:\Users\op\AppData\Local\Python\pythoncore-3.14-64\python.exe

if not exist "%PYTHON_EXE%" (
    for /f "delims=" %%i in ('where python 2^>nul') do (
        set PYTHON_EXE=%%i
        goto :found_python
    )
)
:found_python

"%SCHTASKS_EXE%" /Create /TN "VoiceUnlockService" /TR "\"%PYTHON_EXE%\" \"%SCRIPT_DIR%voice_service.py\"" /SC ONSTART /RU "NT AUTHORITY\SYSTEM" /RL HIGHEST /F
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Please run this script as Administrator.
    pause
    exit /b 1
)

echo [OK] VoiceUnlockService scheduled to run at startup as SYSTEM.
echo Starting it now...
"%SCHTASKS_EXE%" /Run /TN "VoiceUnlockService"
pause
