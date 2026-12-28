# Every sentence of people_*.txt through the real scripts, in "say only" mode: nothing is opened, typed or sent.
# It checks that nothing goes wrong, and that what would be done fits what was asked. -Front: the app that is in front.
param([string[]]$Front = @('', 'youtube', 'brave', 'spotify'))
$ErrorActionPreference = 'Stop'
$Front = @($Front | ForEach-Object { if ($_ -eq 'none') { '' } else { $_ } })   # an empty word gets lost on the command line
. (Join-Path $PSScriptRoot '..\app\assistant.ps1') -DryRun -LoadOnly
$script:notes = New-Object System.Collections.ArrayList
function Write-Note([string]$text, [string]$color, [string]$logAs) { [void]$script:notes.Add($text) }
function Write-Host { }
function Test-EngineReady { [pscustomobject]@{ Ready = $true; Why = '' } }
function Test-EngineOtherWindows($App) { $false }
function Get-FrontApp { $script:inFront }
function Get-MediaSong { }
function Start-CallSound { }
# What the first words of the answer must be, for the expected result at the start of a line in people_*.txt.
$fits = @(
    @('^vol=(\d+)$', { "Would do: volume $($Matches[1])." }), @('^vol\+$', { 'Would do: volume +10.' }), @('^vol-$', { 'Would do: volume -10.' }),
    @('^(mute|unmute|pause|play|next)$', { "Would do: $($Matches[1])." }), @('^prev$', { 'Would do: previous.' }),
    @('^full$', { 'Would do: full screen on.' }), @('^nofull$', { 'Would do: full screen off.' }), @('^close:tab$', { 'Would close That tab.' }),
    @('^close:youtube$', { 'Would close YouTube.' }), @('^close:whatsappweb$', { 'Would close WhatsApp Web.' }), @('^open:youtube$', { 'Would open YouTube.' }),
    @('^open:spotify$', { 'Would open Spotify.' }), @('^open:brave$', { 'Would open Brave.' }), @('^search:youtube=', { 'Would open YouTube and search there.' }),
    @('^(timer|alarm|reminder) (\d|today|tomorrow|monday)', { $n = $Matches[1]; @($script:notes | Where-Object { $_ -match "^Would do with the timer: start $n, " })[0] }), @('^timer (ask|left)', { "Would do with the timer: $($Matches[1]) ." }),
    @('^timer cancel (\w+?)s?$', { "Would do with the timer: cancel $($Matches[1])." }), @('^set (\w+) (\w+)$', { "Would change the setting: $($Matches[1]) $($Matches[2])." }),
    @('^world .+=(.+)$', { $n = $Matches[1]; @($script:notes | Where-Object { $_ -like "In $n it is *" })[0] }), @('^watch (\w+)$', { "Would do with the timer: watch $($Matches[1]) stopwatch." }), @('^brief$', { 'Would tell about the day.' }), @('^set name (.+)$', { "Would change the setting: name $($Matches[1])." }), @('^say=(?!I say)(.+)$', { $w.Substring(4) }),
    @('^(seek|shuffle|repeat) ', { "Would do: $w." }), @('^camera:(\w+)$', { "Would do with the camera: $($Matches[1])." }),
    @('^(brightness .+|battery|time|date|screenshot|lock|(wifi|bluetooth)( on| off)?)$', { "Would do: $w." }), @('^(sleep|shutdown|restart)$', { @($script:notes | Where-Object { $_ -match '^Shall I (put the laptop to sleep|shut down|restart)' })[0] }), @('^(minimize|maximize|restore|desktop|undo|left|right|front|other)( \w+)?$', { "Would do with the window: $w." }),
    @('^(up|down|zoom in)( a little| x3)?$', { "Would do on the page: $($Matches[1])." }), @('^(top|bottom|back|forward|refresh|.+ tab|tab .+|zoom .+|skip ad|subtitles .+|.+ short)$', { "Would do on the page: $w." }),
    @('^no lyrics$', { 'Would close the lyrics in Spotify.' }), @('^open:youtube#shorts$', { 'Would open: YouTube Shorts.' }), @('^open:youtube#home$', { 'Would open: The home page of YouTube.' }),
    @('^search:brave=', { 'Would open Brave and search there.' }), @('^ai:youtube=.*latest video$', { 'Would open video 1 of the channel.' })
)
$python = Join-Path $PSScriptRoot '..\app\voice-env\Scripts\python.exe'
$lines = @(& $python -B (Join-Path $PSScriptRoot 'test_people.py') --json)
$bad = 0
foreach ($script:inFront in $Front) {
    $n = 0; $checked = 0; $wrong = 0
    foreach ($line in $lines) {
        $r = $line | ConvertFrom-Json; $n++
        $script:notes.Clear(); $script:pending = $null; $script:ignoreBefore = 0.0; $script:lastTask = $null; $script:next = $null; $script:after = $null; $script:lastLevel = @{ What = 'volume'; At = Get-Now }
        $why = ''
        try { foreach ($c in $r.steps) { $c | Add-Member at (Get-Now) -Force; [void](Step-Assistant $c) } } catch { $why = "$($_.Exception.Message) (line $($_.InvocationInfo.ScriptLineNumber))" }
        if (-not $why) {
            $wants = $r.want -split ' \+ '
            foreach ($w in $wants) { foreach ($f in $fits) { if ($w -match $f[0]) { $answer = & $f[1]; $checked++; if ($script:notes -notcontains $answer) { $why = "wanted `"$answer`", got `"$($script:notes -join ' / ')`"" } break } } }
        }
        if ($why) { $wrong++; if ($wrong -le 15) { "FAIL  `"$($r.said)`": $why" } }
    }
    "with '$($script:inFront)' in front: $n sentences, $checked answers checked, $wrong wrong"
    $bad += $wrong
}
if ($bad) { "$bad failed"; exit 1 } else { 'all passed' }
