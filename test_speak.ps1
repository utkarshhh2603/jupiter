# Tests for speak.ps1. Nothing is said aloud: the voice is made up.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'speak.ps1')
$script:bad = 0
function Check([string]$Name, $Got, $Want) { if ("$Got" -ceq "$Want") { "ok    $Name" } else { "FAIL  $Name`n      got:  $Got`n      want: $Want"; $script:bad++ } }
$script:on = $true; function Get-Setting($Name, $Default) { $script:on }
function Write-Log($Text) { $script:logged = $Text }

Check 'an answer' (Get-SpokenText 'It is 6:30 PM.') 'It is 6:30 PM.'
Check 'without the hint' (Get-SpokenText 'The camera is recording, with sound. To end it, say "Jupiter, stop recording".') 'The camera is recording, with sound.'
Check 'without the example' (Get-SpokenText 'I heard "close 45", but I know no app with that name. Please say it again, for example: "Jupiter, close Spotify".') 'I heard close 45, but I know no app with that name.'
Check 'never its own name: it would call itself' (Get-SpokenText 'Jupiter did not finish. Jupiter is still working. Jupiter was stopped.') 'I did not finish. I am still working. I was stopped.'
Check 'no Hindi letters' (Get-SpokenText ([string][char]0x0928 + [char]0x092E)) ''
Check 'no Hindi in Latin letters' (Get-SpokenText 'Aap kya sunna chahte hain') ''
Check 'English with one such word stays' (Get-SpokenText 'The song is by Ko.') 'The song is by Ko.'
Check 'no addresses' (Get-SpokenText 'It is saved. See https://example.com now.') 'It is saved.'
$long = Get-SpokenText ((1..30 | ForEach-Object { "Sentence number $_ is here." }) -join ' ')
Check 'a long text ends after a whole sentence' "$($long.Length -le 220) $($long.EndsWith('here.'))" 'True True'

$script:said = @(); $script:busy = $false; $script:works = $true
function Start-Speaker($Text) { if (-not $script:works) { throw 'no sound device' }; $script:said += $Text; $script:busy = $true }
function Test-Speaking { $script:busy }
$script:speaker = New-Object psobject | Add-Member -PassThru ScriptMethod SpeakAsyncCancelAll { $script:busy = $false }
$script:talkFile = [IO.Path]::GetTempFileName()
function Talk { $b, $e, $r, $a = [IO.File]::ReadAllText($script:talkFile) -split ' '; "$([double]$b -gt 1e9) $([double]$e -ge [double]$b) $r" }
try {
    Invoke-Speech 'It is late.'; Check 'says it, and tells the listener' "$($script:said -join '|') $(Talk)" 'It is late. True False 0'
    Step-Speaking; Check 'still speaking' (Talk) 'True False 0'
    $script:busy = $false; Step-Speaking; Check 'finished' (Talk) 'True True 0'
    Invoke-Speech 'One.'; Invoke-Speech 'Two.'; Check 'a new text ends the old one' "$($script:said[-1]) $(Talk)" 'Two. True False 0'
    Stop-Speaking; Check 'stop' "$script:busy $(Talk)" 'False True True 0'
    Set-Ringing $true; Check 'an alarm rings' (Talk) 'True True 1'; Set-Ringing $false
    Set-Asking $true; Set-Ringing $true; Set-Ringing $false; Check 'a question stays open when an alarm ends' ([IO.File]::ReadAllText($script:talkFile) -replace '^\S+ \S+ ') '0 1'; Set-Asking $false
    $script:said = @(); Invoke-Speech 'Aap kya sunna chahte hain'; $script:on = $false; Invoke-Speech 'It is late.'; $script:on = $true
    $script:AssistantDryRun = $true; Invoke-Speech 'It is late.'; $script:AssistantDryRun = $false
    Check 'nothing for Hindi, with the voice off, and in a dry run' $script:said.Count 0
    $script:works = $false; Invoke-Speech 'It is late.'; Check 'no sound device is no disaster' "$(Talk) $($script:logged -match 'no sound device')" 'True True 0 True'
} finally { Remove-Item $script:talkFile }
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
