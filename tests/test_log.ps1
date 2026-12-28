# No word that is dictated, searched for or sent may get into the log. Every sentence has the marked word "zebrafish"; nothing is opened or sent.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\assistant.ps1') -DryRun -LoadOnly
$script:logged = New-Object System.Collections.ArrayList
function Write-Log([string]$text) { [void]$script:logged.Add($text) }
function Write-Host { }
function Test-EngineReady { [pscustomobject]@{ Ready = $true; Why = '' } }
function Test-EngineOtherWindows($App) { $false }
function Get-FrontApp { $script:inFront }
function Get-MediaSong { }
function Start-CallSound { }
$said = @('write {}', 'type {} now', 'open notepad and write {}', 'um, write {}', '{} likho', 'send {} to Rahul on WhatsApp', 'tell Neha on WhatsApp that {}', 'message Neha {}', 'Neha ko WhatsApp pe {} bhejo',
    'search for {}', 'google {}', 'search {} on YouTube', 'search {} on Netflix', '{} search karo', 'open Brave and search for {}', 'open lyrics of {}', 'pause and write {}', 'open YouTube, no, search for {}',
    'open {}.com', 'open WhatsApp and send {} to Rahul', 'reply {}', 'reply to Rahul with {}', 'text Rahul {}', 'post a comment on YouTube saying {}', 'tell him {}', 'write an email saying {}', 'say {} to Neha')
$python = Join-Path $PSScriptRoot '..\app\voice-env\Scripts\python.exe'
$lines = @($said | & $python -B (Join-Path $PSScriptRoot 'test_people.py') --said)
$bad = 0; $n = 0
if ($lines.Count -ne $said.Count) { 'FAIL  not every sentence came back'; $bad++ }
foreach ($script:inFront in '', 'notepad', 'brave', 'youtube', 'spotify', 'whatsappweb') {
    foreach ($line in $lines) {
        $r = $line | ConvertFrom-Json; $n++
        $script:logged.Clear(); $script:pending = $null; $script:ignoreBefore = 0.0; $script:lastTask = $null
        foreach ($c in $r.steps) { $c | Add-Member at (Get-Now) -Force; [void](Step-Assistant $c) }
        if ($r.steps -and -not $script:logged.Count) { "FAIL  nothing was logged at all: $($r.said)"; $bad++ }
        foreach ($l in $script:logged) { if ($l -match 'zebra') { "FAIL  with '$($script:inFront)' in front, `"$($r.said)`" is in the log: $l"; $bad++ } }
    }
}
if ($bad) { "$bad failed"; exit 1 } else { "$n cases, all passed" }
