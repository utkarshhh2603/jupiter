@echo off
rem Double-click when the assistant does not recognize your voice, or mixes it up with somebody else's.
rem You read 6 short lines aloud (about 1 minute). Then it starts as usual.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0assistant.ps1" -LearnVoice
pause
