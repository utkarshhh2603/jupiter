@echo off
rem Double-click to start the voice assistant. It finds the laptop's own microphone.
rem For another one, add for example -Mic 1 at the end of the next line.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0assistant.ps1"
pause
