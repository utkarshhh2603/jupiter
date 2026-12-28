@echo off
rem Reads the last month of YouTube (in Brave) and Spotify on this laptop and remembers the names. Nothing is sent.
cd /d "%~dp0..\app"
"voice-env\Scripts\python.exe" library.py
echo.
echo Now start Jupiter again.
pause
