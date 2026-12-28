@echo off
rem Opens the list of names that Jupiter should know. One name on each line.
if not exist "%LOCALAPPDATA%\VoiceAssistant" mkdir "%LOCALAPPDATA%\VoiceAssistant"
if not exist "%LOCALAPPDATA%\VoiceAssistant\my-names.txt" echo # One name on each line, for example a singer or a channel. Then start Jupiter again.> "%LOCALAPPDATA%\VoiceAssistant\my-names.txt"
start "" notepad.exe "%LOCALAPPDATA%\VoiceAssistant\my-names.txt"
