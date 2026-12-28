# The whole chain on recorded speech: sound -> whose voice -> Whisper -> command -> what the assistant would do.
# Nothing is opened, typed or sent. The recordings are made with Windows' built-in English voices, not played aloud.
param([string]$Voice = 'Microsoft David Desktop', [string]$Other = 'Microsoft Zira Desktop')
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\assistant.ps1') -DryRun -LoadOnly
$script:heard = New-Object System.Collections.ArrayList
function Write-Note([string]$text, [string]$color, [string]$logAs) { [void]$script:heard.Add($text); Write-Host "    -> $text" }
function Close-App($Id) { $script:AssistantDryRun = $true; New-VaResult $true "Would close $((Get-VaApp $Id).title)." }   # the same reason
function Test-EngineReady { [pscustomobject]@{ Ready = $true; Why = '' } }   # as if a key were set
function Test-EngineOtherWindows($App) { $false }   # whatever is open on this desktop now does not matter here

function Get-FrontApp { '' }

# Recordings are read faster than speech, so their times run ahead of the clock. The time rules
# themselves are tested in test_assistant.ps1. Here every command counts as said just now.
$script:drift = 0.0
$realRead = ${function:Read-Command}
function Read-Command {
    $c = & $realRead
    if ($c) { $script:drift = [math]::Max($script:drift, [double]$c.at - (Get-Now)); $c.at = Get-Now }
    $c
}

# What is said, and what must be among the assistant's answers. $null: no answer is expected.
# 'other': somebody else says it. Spotify and Excel are only named where nothing may happen.
$script:lines = @(
    @('jupiter, open calculator', 'Would open Calculator'),
    @('open spotify', $null),
    @('jupiter, open excel', $null, 'other'),
    @('jupiter, close the calculator', 'Would close Calculator'),
    @('jupiter, open brave', 'Would open Brave'),
    @('jupiter', 'Yes? Go on'),
    @('open excel', $null, 'other'),
    @('open paint', 'Would open Paint'),
    @('open spotify', $null),
    @('jupiter, open notepad and write hello world', 'Would type 12 characters'),
    @('jupiter, open word and write good morning everyone', 'Would open Word'),
    @('jupiter, open my downloads folder', 'Would open your downloads folder'),
    @('jupiter, write this is a longer sentence about my day', 'Would type 39 characters'),
    @('jupiter, delete that', 'Would do: delete that'),
    @('jupiter, select all', 'Would do: select all'),
    @('jupiter, save the file', 'Would do: save'),
    @('jupiter, open telegram', 'Telegram is blocked'),
    @('jupiter, open whatsapp', 'Would open WhatsApp'),
    @('jupiter, search for funny cats on youtube', 'Would open YouTube and search there'),
    @('what is the weather like today', $null),
    @('i told him to open the window', $null),
    @('yes do it', $null),
    @('jupiter, read my telegram messages in chrome', 'on the blocked list'),
    @('jupiter, play the song believer on youtube', 'Would open video 1'),
    @('jupiter, send good morning to rahul on whatsapp', "Would write 'good morning' to Rahul in the WhatsApp app"),
    @('jupiter, open the chat with rahul', 'Would open the chat with Rahul in the WhatsApp app'),
    @('jupiter, tell priya that i am coming home', 'to Priya in the WhatsApp app'),
    @('jupiter, work out twelve times seven in calculator', 'Would type 12*7 in Calculator: 12 x 7 = 84'),
    @('jupiter, increase the volume', 'Would do: volume +10'),
    @('jupiter, pause the song', 'Would do: pause'),
    @('jupiter, open hotstar', 'Would open Hotstar in Brave'),
    @('jupiter, close spotify and open youtube', 'Would close Spotify'),
    @('jupiter, pause the video and go full screen', 'Would do: full screen on'),
    @("jupiter, don't close spotify", $null),
    @('jupiter, close forty five', 'Would close Spotify'),
    @('jupiter, open lyrics of believer', 'Would open Brave and search there'),
    @('jupiter, play nanchaku by seedhe maut', 'by Seedhe Maut'),
    @('jupiter, draw a circle in paint', 'cannot draw in Paint'),
    @('jupiter, send good night to rahul on whatsapp web', $null),
    @('yes do it', $null, 'other'),
    @('no', 'Jupiter was not started'),
    @('yes do it', $null),
    @('jupiter, yes do it', 'nothing to say yes to'),
    @('jupiter, stop listening', $null)
)
$dir = Join-Path $env:TEMP ('together-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $dir | Out-Null
$script:bad = 0
try {
    Add-Type -AssemblyName System.Speech
    $speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
    function Save-Speech([string]$file, [string]$text, [string]$who) {
        $speaker.SelectVoice($who)
        $speaker.SetOutputToWaveFile("$dir\$file.wav"); $speaker.Speak($text); $speaker.SetOutputToNull()
        "$dir\$file.wav"
    }
    # First it learns the person's voice, as on the first start.
    $python = Join-Path $PSScriptRoot '..\app\voice-env\Scripts\python.exe'
    $test = Join-Path $PSScriptRoot 'test_voice.py'
    $n = 0
    $learn = @(& $python $test --lines | ForEach-Object { Save-Speech "learn$n" $_ $Voice; $n++ }) + (Save-Speech 'learn-other' 'jupiter, open brave' $Other)
    & $python $test "$dir\voice.json" $learn
    if ($LASTEXITCODE) { $script:bad++ }
    $files = for ($i = 0; $i -lt $lines.Count; $i++) { "`"$(Save-Speech ('{0:00}' -f $i) $lines[$i][0] $(if ($lines[$i][2]) { $Other } else { $Voice }))`"" }
    $speaker.Dispose()
    Set-Content "$dir\names.txt" "Seedhe Maut`nSidemen"
    Start-Assistant "-u `"$(Join-Path $PSScriptRoot '..\app\voice_listen.py')`" --my-voice `"$dir\voice.json`" --names `"$dir\names.txt`" --wav $($files -join ' ')"
    ''
    "(the recordings' times ran up to $([math]::Round($script:drift)) seconds ahead of the clock)"
    # Answers must come in this order.
    $at = 0
    foreach ($l in $lines) {
        if (-not $l[1]) { continue }
        $hit = -1
        for ($k = $at; $k -lt $heard.Count; $k++) { if ($heard[$k].Contains($l[1])) { $hit = $k; break } }
        if ($hit -ge 0) { "ok    `"$($l[0])`""; $at = $hit + 1 } else { "FAIL  `"$($l[0])`": wanted `"$($l[1])`""; $script:bad++ }
    }
    $runs = @($heard | Where-Object { $_ -like 'Dry run: would ask Jupiter*' }).Count
    if ($heard -match 'Excel|open Spotify\.') { 'FAIL  it did something without its name, or for somebody else'; $script:bad++ } else { 'ok    nothing without its name, and nothing for somebody else' }
    if ($runs -eq 1) { 'ok    Jupiter would have run once, and sent no message without a yes' } else { "FAIL  Jupiter would have run $runs times"; $script:bad++ }
} finally { Remove-Item -Recurse -Force $dir }
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
