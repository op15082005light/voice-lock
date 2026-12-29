@echo off
REM Run this script as Administrator to remove the VoiceUnlockService startup task.
set SCHTASKS_EXE=%SystemRoot%\System32\schtasks.exe

"%SCHTASKS_EXE%" /End /TN "VoiceUnlockService" 2>nul
"%SCHTASKS_EXE%" /Delete /TN "VoiceUnlockService" /F
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Failed to delete task. Run as Administrator.
    pause
    exit /b 1
)
echo [OK] VoiceUnlockService removed.
pause
