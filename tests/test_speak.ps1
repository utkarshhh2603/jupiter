# Tests for speak.ps1. Nothing is said aloud: the voice is made up.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\speak.ps1')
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

Check 'the briefing may be longer' ((Get-SpokenText ((1..30 | ForEach-Object { "Sentence number $_ is here." }) -join ' ') 600).Length -gt 500) 'True'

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
    Check 'but "say that again" has it' $script:lastSaid 'It is late.'
    $script:works = $false; Invoke-Speech 'It is late.'; Check 'no sound device is no disaster' "$(Talk) $($script:logged -match 'no sound device')" 'True True 0 True'
    # The human voice: not installed, broken, and the real one, which speaks into a file here
    $script:works = $true; $script:said = @()
    function Start-WindowsVoice($Text) { $script:said += "windows: $Text" }
    . ([scriptblock]::Create(((Get-Command $PSScriptRoot\..\app\speak.ps1).ScriptBlock.Ast.FindAll({ param($a) $a -is [Management.Automation.Language.FunctionDefinitionAst] -and $a.Name -in 'Start-Speaker', 'Test-Speaking' }, $false) | ForEach-Object { $_.Extent.Text }) -join "`n"))
    $script:speaker = $null
    $script:voice = ''; function Get-Setting($Name, $Default) { if ($Name -eq 'voice') { $script:voice } else { $true } }
    Invoke-Speech 'It is late.'; Check 'no voice chosen: the one of Windows' "$($script:said -join '|') $([bool]$script:human)" 'windows: It is late. False'
    $installed = $script:humanHome; $script:voice = 'heart'; $script:said = @(); $script:humanHome = Join-Path $env:TEMP 'no such folder'
    Invoke-Speech 'It is late.'; Check 'chosen, but not installed: the one of Windows' "$($script:said -join '|') $($script:logged.Trim())" 'windows: It is late. the human voice is not installed'
    $script:voice = 'x; calc'; $script:humanBroken = $false; Check 'only voices from the list' "$(Get-HumanVoice)" ''
    $script:humanHome = $installed; $script:voice = 'heart'
    if (Test-HumanVoice) {
        function Wait-Voice($Until, $Seconds = 30) { $end = (Get-Date).AddSeconds($Seconds); while (-not (& $Until) -and (Get-Date) -lt $end) { Start-Sleep -Milliseconds 30; Step-Speaking; Step-HumanVoice } }
        $wav = [IO.Path]::GetTempFileName(); $script:humanMore = " --to-file `"$wav`""; $script:said = @()
        Invoke-Speech "It is 6:30 PM in M$([char]0xFC)nchen."; Check 'while it begins to speak' "$(Test-Speaking) $(Talk)" 'True True False 0'
        Wait-Voice { -not $script:human.Busy }; Step-Speaking
        Check 'it has spoken, and the listener knows' "$(Test-Speaking) $(Talk) $($script:said.Count) $($script:humanBroken)" 'False True True 0 0 False'
        Invoke-Speech 'One more. This is the second text.'; Stop-Speaking; Check 'a stop' "$(Test-Speaking) $(Talk)" 'False True True 0'
        Invoke-Speech 'And the third.'; Wait-Voice { -not $script:human.Busy }; Check 'after a stop it speaks again' "$($script:human.Id) $($script:said.Count)" '3 0'
        $p = $script:human.Process; Stop-HumanVoice; Check 'it ends with Jupiter' $p.HasExited 'True'
        Check 'there is speech in the file' ((Get-Item $wav).Length -gt 60000) 'True'
        Start-HumanVoice; Wait-Voice { $script:human.Ready }; $script:human.Process.Kill(); Start-Sleep -Milliseconds 200; $script:said = @()
        Invoke-Speech 'It is late.'; Wait-Voice { $script:said } 5; Check 'when it dies, the one of Windows says it' ($script:said -join '|') 'windows: It is late.'
        $script:said = @(); Invoke-Speech 'Later.'; Check 'and from then on' ($script:said -join '|') 'windows: Later.'
        Remove-Item $wav -ErrorAction SilentlyContinue
    } else { 'skip  the human voice is not installed here' }
} finally { Stop-HumanVoice; Remove-Item $script:talkFile }
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
