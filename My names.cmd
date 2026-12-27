@echo off
rem Opens the list of names that the voice assistant should know. One name on each line.
if not exist "%LOCALAPPDATA%\VoiceAssistant" mkdir "%LOCALAPPDATA%\VoiceAssistant"
if not exist "%LOCALAPPDATA%\VoiceAssistant\my-names.txt" echo # One name on each line, for example a singer or a channel. Then start the assistant again.> "%LOCALAPPDATA%\VoiceAssistant\my-names.txt"
start "" notepad.exe "%LOCALAPPDATA%\VoiceAssistant\my-names.txt"
