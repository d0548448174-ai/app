@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "Yeshiva-Zucher-Sync.exe" (
  start "" "Yeshiva-Zucher-Sync.exe"
) else (
  echo לא נמצא Yeshiva-Zucher-Sync.exe באותה תיקייה.
  pause
)
