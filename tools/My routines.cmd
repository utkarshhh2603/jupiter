@echo off
rem Opens your routines: one name for several things, such as "study mode". Jupiter reads them again as soon as you save.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$script:AssistantDryRun = $false; . '%~dp0..\app\helper.ps1'; Open-RoutineFile"
