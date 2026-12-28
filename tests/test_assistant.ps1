# Tests how assistant.ps1 decides what to do. Every action is a fake: nothing is opened, typed or sent.
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:TEMP ('assistant-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $dir | Out-Null
Copy-Item (Join-Path $PSScriptRoot '..\app\assistant.ps1'), (Join-Path $PSScriptRoot '..\app\brain.ps1') $dir
[IO.File]::WriteAllText("$dir\apps.json", '{"apps":[{"id":"paint","title":"Paint","say":["paint"],"ai":true},{"id":"clock","title":"Clock","say":["clock"],"ai":false},{"id":"youtube","title":"YouTube","say":["youtube"],"ai":true,"whole":true,"launch":{"kind":"page"}},{"id":"whatsapp","title":"WhatsApp","say":["whatsapp"],"ai":true,"whole":true,"chat":true,"closeToo":"whatsappweb","launch":{"kind":"app"}},{"id":"whatsappweb","title":"WhatsApp Web","say":["whatsapp web"],"ai":true,"whole":true,"chat":true,"launch":{"kind":"page"}}],"sites":[{"id":"hotstar","title":"Hotstar","in":"youtube"}],"blocked":[{"title":"Telegram","say":["telegram"],"why":"private messages"}]}')
Set-Content "$dir\apps.ps1" @'
$script:did = New-Object System.Collections.ArrayList
$script:windows = @()
function Open-App($Id, $Query, [switch]$Reuse, $Site, $New) {
    [void]$script:did.Add("open $Id$(if ($Site) { "/$Site" })$(if ($Query) { " [$Query]" })$(if ($Reuse) { ' again' })$(if ($New) { " new $New" })")
    $script:windows += [pscustomobject]@{ AppId = $Id }; [pscustomobject]@{ Ok = -not $script:openFails; Message = "opened $Id" }
}
function Get-FrontApp { $script:frontApp }
function Close-AllOf($Site) { [void]$script:did.Add("close all $Site") }
function Close-App($Id, $Site) { [void]$script:did.Add("close $Id$(if ($Site) { "/$Site" })") }
function Set-FullScreen($Id, [switch]$Off) { [void]$script:did.Add("full screen $(if ($Off) { 'off' } else { 'on' })$(if ($Id) { " $Id" })"); [pscustomobject]@{ Ok = $true; Message = 'full'; Idle = $script:notFull } }
function Send-Sum($Keys) { [void]$script:did.Add("sum $Keys"); [pscustomobject]@{ Ok = $true; Message = 'sum' } }
function Open-LastVideo { [void]$script:did.Add('last video'); [pscustomobject]@{ Ok = -not $script:noVideo; Message = 'video' } }
function Open-Video($Number, [switch]$Channel) { [void]$script:did.Add("video $Number$(if ($Channel) { ' of the channel' })"); [pscustomobject]@{ Ok = -not $script:noVideo; Message = 'video' } }
function Show-Lyrics([switch]$Off) { [void]$script:did.Add($(if ($Off) { 'close lyrics' } else { 'lyrics in Spotify' })) }
function Open-Folder($Name) { [void]$script:did.Add("folder $Name") }
function Open-NoteFile { [void]$script:did.Add('note'); [pscustomobject]@{ Ok = -not $script:noteFails; Message = 'note' } }
function Send-Words($Text) { [void]$script:did.Add("type $Text") }
function Send-Edit($Name) { [void]$script:did.Add("edit $Name") }
function Get-AssistantWindows { $script:windows }
'@
Set-Content "$dir\quick.ps1" @'
function Invoke-Page($Do, $N, $Id) { [void]$script:did.Add("page $Do$(if ($null -ne $N) { " $N" })$(if ($Id) { " $Id" })"); [pscustomobject]@{ Ok = [bool]$script:short; Message = 'page' } }
function Open-YouTubePage($Page) { [void]$script:did.Add("youtube page $Page") }
function Set-WindowState($Do, $Id) { [void]$script:did.Add("window $Do$(if ($Id) { " $Id" })") }
function Invoke-Laptop($Do) { [void]$script:did.Add("laptop $Do"); [pscustomobject]@{ Ok = $true; Message = 'laptop' } }
function Step-ScreenRecording { }
function Invoke-Camera($Do) { [void]$script:did.Add("camera $Do") }
'@
Set-Content "$dir\whatsapp.ps1" @'
function Start-ChatMessage($To, $Text, $Also, [switch]$Self) { [void]$script:did.Add("$(if ($Self) { 'own ' })chat $To$(if ($Text) { " [$Text]" })$(if ($Also) { " or $($Also -join ',')" })"); [pscustomobject]@{ Ok = -not $script:chatFails; Message = 'no chat called Neha'; Name = "$To Sharma"; Text = $Text } }
function Send-ChatMessage($Chat) { [void]$script:did.Add("sent to $($Chat.Name): $($Chat.Text)"); [pscustomobject]@{ Ok = $true; Message = 'Sent.' } }
function Clear-ChatMessage($Chat) { [void]$script:did.Add("words gone: $($Chat.Name)"); [pscustomobject]@{ Ok = $true; Message = 'gone' } }
'@
Set-Content "$dir\speak.ps1" @'
$script:said = @(); $script:speaking = $false
function Invoke-Speech($Text) { $script:said += $Text }
function Test-Speaking { $script:speaking }
function Stop-Speaking { $script:speaking = $false }
function Start-HumanVoice { }
function Stop-HumanVoice { }
function Step-Speaking { }
'@
Set-Content "$dir\helper.ps1" @'
function Get-Setting($n, $d) { $d }
function Get-DayHello { 'Good evening' }
function Invoke-Timer($Cmd) { [void]$script:did.Add("timer $($Cmd.do) $($Cmd.kind) $($Cmd.seconds)".Trim()); [pscustomobject]@{ Ok = $true; Message = 'The timer (eggs) rings.'; Say = 'It rings.'; LogAs = 'timer set' } }
function Invoke-Note($Cmd) { [void]$script:did.Add("note $($Cmd.do)"); [pscustomobject]@{ Ok = $true; Message = 'noted' } }
function Invoke-Learn($Cmd) { [void]$script:did.Add("learn $($Cmd.do)"); [pscustomobject]@{ Ok = $true; Message = 'learned' } }
function Invoke-Weather($Cmd) { [void]$script:did.Add("weather $($Cmd.do)"); [pscustomobject]@{ Ok = $true; Message = 'sun' } }
function Invoke-File($Cmd) { [void]$script:did.Add("file $($Cmd.do)"); [pscustomobject]@{ Ok = $true; Message = 'file' } }
function Open-FileNumber($N) { if ($script:fileList) { [void]$script:did.Add("file number $N"); [pscustomobject]@{ Ok = $true; Message = 'file' } } }
function Open-RoutineFile { [void]$script:did.Add('routine file') }
function Set-AssistantSetting($What, $Value) { [void]$script:did.Add("setting $What $Value"); [pscustomobject]@{ Ok = $true; Message = 'set' } }
function Stop-Ringing { $was = [bool]$script:rings; $script:rings = $false; $was }
function Step-Timers([switch]$Busy) { }
'@
Set-Content "$dir\engine.ps1" @'
$script:ready = [pscustomobject]@{ Ready = $true; Why = '' }
function Test-EngineReady { $script:ready }
function Test-EngineOtherWindows($App) { [bool]$script:others }
function Get-EngineRefusal($Task, $App, $Apps) { if ($Task -match 'telegram') { 'names a blocked app' } }
function Invoke-Engine($Task, $App, $Heard) {
    [void]$script:did.Add("task $App $Task")
    if ($script:during) { foreach ($l in $script:during) { $script:queue.Enqueue($l) } }
    foreach ($a in @(& $Heard)) { [void]$script:did.Add("heard $($a.Answer) $($a.At -is [double])") }
    [pscustomobject]@{ Ok = $true; Message = 'Jupiter: Neha says hello'; LogAs = 'finished' }
}
$script:boxes = New-Object System.Collections.ArrayList
function Show-EngineNote($Title, $Text, $Seconds, [switch]$Question) {
    $b = [pscustomobject]@{ Title = $Title; Text = $Text; Question = [bool]$Question; Answer = ''; Open = $true }
    $b | Add-Member ScriptMethod Dispose { $this.Open = $false }
    [void]$script:boxes.Add($b); $b
}
'@
Set-Content "$dir\media.ps1" @'
function Get-MediaSong { $script:song }
function Test-SameSong($Said, $Title) { $Said -eq $Title }
function Invoke-Media($Do, $Program) {
    [void]$script:did.Add("media $($Do -join ',')$(if ($Program) { " in $Program" })")
    [pscustomobject]@{ Ok = $true; Message = 'media'; Left = @($Do | Where-Object { $script:noPlayer -and $_ -notmatch 'volume|mute' }) }
}
'@
. "$dir\assistant.ps1" -DryRun -LoadOnly -AskFirst   # the question before each task; without it: see "At once" below

$script:direct = ${function:Start-Video}; function Start-Video { $false }   # YouTube without the AI has tests of its own below
$script:bad = 0
function Say($action, $more = @{}, $ago = 0) {
    $c = @{ action = $action; at = (Get-Now) - $ago } + $more
    Start-Sleep -Milliseconds 5
    Step-Assistant ([pscustomobject]$c)
}
function Check($name, $want) {
    $got = $script:did -join '|'
    if ($got -eq $want) { "ok    $name" } else { "FAIL  $name`n      want: $want`n      got:  $got"; $script:bad++ }
    $script:did.Clear(); $script:pending = $null; $script:windows = @(); $script:ignoreBefore = 0.0; $script:during = $null; $script:frontApp = ''
    $script:ready = [pscustomobject]@{ Ready = $true; Why = '' }
}
$circle = @{ task = 'choose red'; app = 'paint' }

Say 'open' @{ app = 'paint' };                                      Check 'opens an app' 'open paint'
Say 'openwrite' @{ app = 'notepad'; text = 'hello world' };         Check 'opens a note and types' 'note|type hello world '
$script:noteFails = $true; Say 'openwrite' @{ app = 'notepad'; text = 'hi' }; $script:noteFails = $false
Check 'types nothing when the note did not open' 'note'
Say 'folder' @{ folder = 'downloads' };                             Check 'opens a folder' 'folder downloads'
Say 'close' @{ app = 'paint' };                                     Check 'closes an app' 'close paint'
Say 'edit' @{ edit = 'delete_that' };                               Check 'edits' 'edit delete_that'
Say 'write' @{ text = 'late' } 60;                                  Check 'drops an old command' ''
Say 'unknown_app' @{ heard = 'telegram' };                          Check 'opens nothing for a blocked app' ''
Say 'task' $circle;                                             Check 'Jupiter waits for a yes' ''
Say 'task' $circle; Start-Sleep -Milliseconds 20; Say 'yes';    Check 'a yes starts it, app opened first' 'open paint|task paint choose red'
$script:others = $true; Say 'task' $circle; Start-Sleep -Milliseconds 20; Say 'yes'; $script:others = $false
Check 'with your own windows of that app open it says so, before any yes' ''
$script:logFile = "$dir\log.txt"; Say 'write' @{ text = 'my secret diary' }; Say 'open' @{ app = 'paint' }; Say 'task' $circle
$script:ignoreBefore = (Get-Now) + 5; Say 'edit' @{ edit = 'enter' }; $log = [IO.File]::ReadAllText($script:logFile); $script:logFile = $null
if ($log -match 'open paint' -and $log -match 'choose red' -and $log -match 'skipped: enter' -and $log -notmatch 'secret|diary') { 'ok    the log has requests and results, not typed words' } else { "FAIL  log: $log"; $script:bad++ }
Check 'a command said while Jupiter was busy is not carried out later' 'type my secret diary |open paint'
$script:rang = 0; function Start-CallSound { $script:rang++ }
Say 'called'; if ($script:rang -eq 1) { 'ok    the name alone is answered with a sound' } else { 'FAIL  no sound'; $script:bad++ }
Check 'and does nothing' ''
$own = @{ named = $false }   # said without the name
Say 'task' $circle; Start-Sleep -Milliseconds 20; Say 'called'; Say 'yes' $own
Check 'a yes needs no name, and the name may come before it' 'open paint|task paint choose red'
Say 'task' $circle; Start-Sleep -Milliseconds 20; Say 'no' $own; Say 'yes' $own; Check 'a no needs no name either' ''
$script:logFile = "$dir\log2.txt"; Say 'yes' $own; Say 'no' $own; $quiet = -not (Test-Path $script:logFile); $script:logFile = $null
if ($quiet) { 'ok    a yes or no in ordinary talk is neither answered nor logged' } else { 'FAIL  ordinary talk was logged'; $script:bad++ }
Say 'task' $circle; Say 'yes' @{} 5;                            Check 'a yes from before the question does not count' ''
Say 'task' $circle; Say 'no'; Say 'yes';                        Check 'no cancels, a later yes does nothing' ''
Say 'task' $circle; Say 'write' @{ text = 'x' }; Say 'yes';     Check 'another command cancels the question' 'type x '
Say 'task' $circle; $script:pending.AskedAt -= 40; Say 'yes';   Check 'a late yes does not count' ''
Say 'task' @{ task = 'set a timer'; app = 'clock' }; Say 'yes'; Check 'an app Jupiter may not see is refused' ''
Say 'task' @{ task = 'do it'; app = '' }; Say 'yes';            Check 'no app named and none open is refused' ''
Say 'task' @{ task = 'read my telegram'; app = 'paint' }; $asked = [bool]$script:pending; Say 'yes'
if ($asked) { 'FAIL  a blocked name was asked about first'; $script:bad++ }
Say 'task' @{ task = 'read my telegram'; app = '' }; if ($script:pending) { 'FAIL  asked about a blocked name'; $script:bad++ }; Say 'yes'
Check 'a request that names a blocked app is refused without a question' ''
Say 'openwrite' @{ app = 'paint'; text = 'hi' };                    Check 'opens another app and types' 'open paint|type hi '
Say 'open' @{ app = 'paint' }; Say 'task' @{ task = 'do it'; app = '' }; Start-Sleep -Milliseconds 20; Say 'yes'
Check 'no app named uses the open one' 'open paint|task paint do it'
# Quick things
Say 'page' @{ do = 'down'; n = 0; app = '' };                       Check 'scrolls a little' 'page down 0'
Say 'page' @{ do = 'skip ad'; n = 1; app = 'youtube' };             Check 'a page of an app' 'page skip ad 1 youtube'
Say 'open' @{ app = 'youtube'; page = 'shorts' };                   Check 'a page of YouTube' 'youtube page shorts'
Say 'window' @{ do = 'minimize'; app = 'brave' };                   Check 'minimizes' 'window minimize brave'
Say 'laptop' @{ do = 'brightness +20' };                            Check 'brightness' 'laptop brightness +20'
Say 'camera' @{ do = 'photo' };                                     Check 'the camera' 'camera photo'
Say 'camera' @{ do = 'photo' } 60;                                  Check 'never a picture from words of a minute ago' ''
Say 'lyrics' @{ off = $true; app = ''; song = ''; query = '' };     Check 'closes the lyrics' 'close lyrics'
$small = @{ on = $false; app = ''; else = 'minimize' }
Say 'screen' $small;                                                Check 'minimize it: out of full screen' 'full screen off'
$script:notFull = $true; Say 'screen' $small;                       Check 'minimize it, not in full screen: the window' 'full screen off|window minimize'
Say 'screen' @{ on = $false; app = '' }; $script:notFull = $false;  Check 'exit full screen never minimizes' 'full screen off'
$script:noPlayer = $true; $script:short = $true; Say 'media' @{ do = @('next'); app = ''; task = 'next video' }
Check 'next, and no player answers: the button of a Short' 'media next|page next short'
$script:short = $false; Say 'media' @{ do = @('seek 3600'); app = ''; task = 'go to 1 hour' }; $script:noPlayer = $false
Check 'a jump that no player allows is not left to the AI' 'media seek 3600'
# Timers, and Jupiter's voice
$script:said = @(); Say 'timer' @{ do = 'start'; kind = 'timer'; seconds = 600; label = 'eggs' }
Check 'a timer' 'timer start timer 600'; $script:said = @()
function Spoken($name, $want) { if ("$($script:said -join '|')" -eq $want) { "ok    $name" } else { "FAIL  $name`n      want: $want`n      got:  $($script:said -join '|')"; $script:bad++ }; $script:said = @(); $script:did.Clear(); $script:pending = $null }
Say 'timer' @{ do = 'left' };                                        Spoken 'only the words that are meant to be said' 'It rings.'
Say 'laptop' @{ do = 'time' };                                       Spoken 'the time is said' 'laptop'
Say 'laptop' @{ do = 'brightness +20' };                             Spoken 'the brightness is not: they see it' ''
Say 'open' @{ app = 'paint' };                                       Spoken 'opening is not' ''
Say 'unknown_app' @{ heard = 'telegram' };                           Spoken 'a problem is' 'Telegram is blocked to protect your information: private messages.'
Say 'show' @{ kind = 'answer'; text = 'Canberra.' };                 Spoken 'an answer of the brain' 'Canberra.'
Say 'task' $circle;                                                  Spoken 'the question before a task' 'Shall I do that in Paint?'
Say 'task' $circle; $script:said = @(); Start-Sleep -Milliseconds 20; Say 'yes'; Spoken 'what the AI found is never said: it can be a message' ''
Say 'setting' @{ what = 'speak'; value = $false };                   Check 'be quiet' 'setting speak False'
$script:rings = $true; Step-Assistant ([pscustomobject]@{ action = 'no'; named = $false; at = Get-Now })
if (-not $script:rings) { 'ok    "stop" ends an alarm, also without the name' } else { 'FAIL  the alarm still rings'; $script:bad++ }
$script:rings = $true; $script:during = $null; Say 'task' $circle; Start-Sleep -Milliseconds 20; Say 'no'
if (-not $script:rings -and $script:pending) { 'ok    the alarm first, the question stays' } else { 'FAIL  alarm and question'; $script:bad++ }
$script:did.Clear(); $script:pending = $null; $script:speaking = $true; Say 'no'
if (-not $script:speaking) { 'ok    "stop" while it speaks' } else { 'FAIL  it goes on speaking'; $script:bad++ }
# "Make it 40%" after the brightness, and after the volume
Say 'laptop' @{ do = 'brightness 70' }; Say 'media' @{ do = @('volume 40'); app = ''; level = 40 }; Check 'make it 40%, after the brightness' 'laptop brightness 70|laptop brightness 40'
Say 'media' @{ do = @('volume 20'); app = '' }; Say 'media' @{ do = @('volume 40'); app = ''; level = 40 }; Check 'and after the volume' 'media volume 20|media volume 40'
$back = @{ do = @('volume 60'); app = ''; level = 60; back = $true }
Say 'media' $back;                                                    Check 'set it back to 60, after the volume' 'media volume 60'
Say 'laptop' @{ do = 'brightness 70'; brain = $true }; Say 'media' $back; Check 'set it back to 60, after the AI changed the brightness' 'laptop brightness 70|laptop brightness 60'
$script:lastLevel.At -= 200; Say 'media' $back;                       Check 'too long ago: it asks' ''
Say 'laptop' @{ do = 'brightness 70' }; Say 'page' @{ do = 'zoom in'; n = 1; app = '' }; $script:did.Clear(); Say 'media' $back; Check 'after a zoom: it asks' ''
Say 'media' @{ do = @('volume 40'); app = ''; level = 40 };           Check 'make it 40% is still the volume' 'media volume 40'
Say 'think' @{ said = 'open'; rules = @() }; Check 'only "open"' ''
# Its own things
$script:levelWas = $null; Say 'own' @{ do = 'undo level' };           Check 'nothing to put back' ''
$script:levelWas = @{ What = 'volume'; Level = 35 }; Say 'own' @{ do = 'undo level' }; Check 'the volume of before' 'media volume 35'
$script:levelWas = @{ What = 'brightness'; Level = 70 }; Say 'laptop' @{ do = 'brightness 20' }; Say 'edit' @{ edit = 'undo' }; Check '"undo" right after the brightness' 'laptop brightness 20|laptop brightness 70'
$script:levelWas = @{ What = 'volume'; Level = 35 }; Say 'media' @{ do = @('volume 80'); app = '' }; Say 'edit' @{ edit = 'undo' }; Check '"undo" right after the volume' 'media volume 80|media volume 35'
Say 'open' @{ app = 'paint' }; Say 'edit' @{ edit = 'undo' };         Check '"undo" after something else is Ctrl+Z' 'open paint|edit undo'
Say 'setting' @{ what = 'name'; value = 'Rahul' };                   Check 'my name is' 'setting name Rahul'
# Sleep, shut down, restart
function Set-Ringing { }
function Set-Asking { }
function Count($name, $want) { if ("$([bool]$script:countdown)" -eq $want) { "ok    $name" } else { "FAIL  $name"; $script:bad++ } }
Say 'laptop' @{ do = 'shutdown' }; Count 'shutting down is only asked about' 'False'; $script:countdown = $null
Say 'laptop' @{ do = 'shutdown' }; Say 'no';                         Check 'no' ''
Say 'laptop' @{ do = 'shutdown' }; Start-Sleep -Milliseconds 20; Say 'yes'; Count 'after a yes it counts down' 'True'
Step-Countdown;                                                      Check 'it does not start at once' ''
Step-Assistant ([pscustomobject]@{ action = 'no'; named = $false; at = Get-Now }); Count '"stop" without the name ends it' 'False'
$script:countdown = @{ Do = 'shutdown'; At = (Get-Now) - 1; Box = $null }; Step-Countdown; Check 'after the countdown' 'laptop shutdown'
$script:countdown = @{ Do = 'sleep'; At = (Get-Now) - 1; Box = $null }; Step-Countdown;    Check 'the music stops before it sleeps' 'media pause|laptop sleep'
$script:countdown = @{ Do = 'restart'; At = (Get-Now) + 9; Box = $null }; Say 'open' @{ app = 'paint' }; Count 'another request ends it' 'False'; $script:did.Clear()
$script:countdown = @{ Do = 'restart'; At = (Get-Now) + 9; Box = [pscustomobject]@{ Gone = $true } }; $script:countdown.Box | Add-Member ScriptMethod Dispose { }; Step-Countdown; Count 'a click ends it' 'False'
Say 'yes'; Count 'a yes without a question does nothing' 'False'
Say 'laptop' @{ do = 'lock' };                                       Check 'locking needs no yes' 'laptop lock'
# Notes, files, weather and routines
Say 'note' @{ do = 'add'; items = @('milk') };                       Check 'a note' 'note add'
Say 'weather' @{ do = 'show' };                                      Check 'the weather' 'weather show'
Say 'learn' @{ do = 'add'; name = 'movie time'; text = 'pause' };       Check 'teaching' 'learn add'
Say 'file' @{ do = 'find'; name = 'x' };                             Check 'a file' 'file find'
$script:fileList = $true; Say 'pick' @{ n = 2; task = 'the second one' }; Check 'the second of the files' 'file number 2'; $script:fileList = $false
function Steps { @([pscustomobject]@{ action = 'open'; app = 'paint' }, [pscustomobject]@{ action = 'media'; do = @('pause'); app = '' }, [pscustomobject]@{ action = 'laptop'; do = 'lock' }) }
Say 'routine' @{ do = 'run'; name = 'study mode'; steps = Steps };   Check 'a routine, in its order' 'open paint|media pause|laptop lock'
# Conversation, and other people
$script:name = 'Sam'; $oldSetting = ${function:Get-Setting}; function Get-Setting($n, $d) { if ($n -eq 'name') { $script:name } else { $d } }
$oldSpeech = ${function:Invoke-Speech}; function Invoke-Speech($t) { [void]$script:did.Add("say $t") }
Say 'called' @{ text = 'Hi, {name}! What can I do for you?' }; Check 'hello back, with the name' 'say Hi, Sam! What can I do for you?'
$plain = ${function:Get-Setting}; function Get-Setting($n, $d) { if ($n -eq 'name') { $script:name } elseif ($n -eq 'title') { 'sir' } else { $d } }
Say 'called' @{ text = 'Hi, {name}! What can I do for you?' }; Check '"call me sir"' 'say Hi, sir! What can I do for you?'
# What Google's AI wrote: the name is put in here. What goes back to it ("You asked: ...") never has the name.
Say 'show' @{ kind = 'answer'; text = 'Tokyo, {name}.' }; Check 'an answer of the AI, with "sir"' 'say Tokyo, sir.'
Say 'show' @{ kind = 'answer'; text = 'That is unwise {name}. It is for {name}.' }; Check 'the comma before "sir"' 'say That is unwise, sir. It is for sir.'
Say 'show' @{ kind = 'ask'; text = 'Which song, {name}?' }; Check 'a question of the AI' 'say Which song, sir?'
if ($script:brainAsked.Question -ceq 'Which song, {name}?') { 'ok    the AI does not get the name' } else { "FAIL  the AI would get: $($script:brainAsked.Question)"; $script:bad++ }
$script:brainAsked = $null
Say 'show' @{ kind = 'cannot'; text = 'I cannot make calls.' }; Check 'a problem, politely' 'say I am afraid I cannot make calls, sir.'
foreach ($x in @('I could not find a song.', 'I am afraid I could not find a song, sir.'), @('No alarm is set.', 'I am afraid no alarm is set, sir.'), @('There is no window of Paint. Open it first.', 'I am afraid there is no window of Paint, sir. Open it first.'),
    @('No yes was heard, so I did nothing.', 'No yes was heard, so I did nothing.'), @('Shall I shut down the laptop?', 'Shall I shut down the laptop?'), @('Sent.', 'Sent.'), @('I am not sure. Is it 2.5 or 3?', 'I am afraid I am not sure, sir. Is it 2.5 or 3?'), @('I cannot open "a.b".', 'I am afraid I cannot open "a.b".')) {
    $got = Get-Regret $x[0]; if ($got -ceq $x[1]) { "ok    said politely: $($x[0])" } else { "FAIL  $($x[0])`
      got: $got"; $script:bad++ }
}
if (-not ('Assistant.Dot' -as [type])) { Add-Type 'namespace Assistant { public class Dot { public static volatile string State = ""; } }' }
$was = [Assistant.Dot]::State; $script:did.Clear(); $script:greeted = $false; [Assistant.Dot]::State = ''; Step-Greeting; if ($script:did.Count) { 'FAIL  it greets before it can hear'; $script:bad++ }
[Assistant.Dot]::State = 'ready'; Step-Greeting; Step-Greeting; Check 'one greeting at the start' 'say Good evening, sir. I am at your service.'; [Assistant.Dot]::State = $was
${function:Get-Setting} = $plain
if ((Get-Regret 'I could not find it.') -ceq 'I am afraid I could not find it.') { 'ok    without "sir" for others' } else { 'FAIL  sir without a title'; $script:bad++ }
function Get-WorldTime($z, $p) { "In $p it is noon ($z)." }
$keep = $script:song; $script:song = [pscustomobject]@{ Title = 'Kesariya'; Artist = 'Arijit Singh'; Playing = $true }
Say 'own' @{ do = 'song' };                                           Check 'what plays now, without the AI' 'say Kesariya, by Arijit Singh'
$script:song = $null; Say 'own' @{ do = 'song' };                     Check 'nothing plays' 'say Nothing is playing now.'
$script:song = $keep
function Get-FrontName { $script:frontName }
$script:frontName = 'Media Player'; Say 'own' @{ do = 'app' };        Check 'which app is this' 'say This is Media Player.'
$script:frontName = ''; Say 'own' @{ do = 'app' };                    Check 'no app is in front' 'say No app is in front now.'
Say 'own' @{ do = 'world'; zone = 'Tokyo Standard Time'; place = 'Tokyo' }; Check 'the time in another place' 'say In Tokyo it is noon (Tokyo Standard Time).'
Say 'show' @{ kind = 'talk'; text = 'I belong to {owner}.' };  Check 'only words for conversation' 'say I belong to Sam.'
Say 'guest' @{ do = 'hi' };     Check 'somebody else says hi' "say Hi! I am Jupiter, Sam's personal assistant."
Say 'guest' @{ do = 'no' };     Check 'somebody else wants something' "say You are not Sam. I only take Sam's orders."
Say 'guest' @{ do = 'unsure' }; Check 'perhaps the person' 'say I am not sure who is speaking. Sam, if that is you, please say it again.'
$q = [pscustomobject]@{ AskedAt = Get-Now }; $script:pending = $q; Say 'guest' @{ do = 'no' }; $same = [object]::ReferenceEquals($q, $script:pending); $script:did.Clear(); if ($same) { [void]$script:did.Add('still open') }; Check 'a question to the person stays open' 'still open'
$script:name = ''; Say 'guest' @{ do = 'hi' }; Say 'guest' @{ do = 'no' }; Say 'called' @{ text = 'Hi, {name}! Yes?' }; Check 'without a name' 'say Hi! I am Jupiter, a personal assistant.|say I do not know your voice. I only take orders from my owner.|say Hi! Yes?'
${function:Get-Setting} = $oldSetting; ${function:Invoke-Speech} = $oldSpeech
$script:did.Clear(); Invoke-Planned @([pscustomobject]@{ action = 'media'; do = @('pause'); app = '' }); Check 'what was planned is done' 'media pause'
foreach ($no in @{ action = 'task'; task = 'choose red'; app = 'paint' }, @{ action = 'laptop'; do = 'shutdown' }, @{ action = 'open'; app = 'spotify'; query = 'x' }, @{ action = 'write'; text = 'x' }, @{ action = 'close'; app = 'paint' }) {
    $script:did.Clear(); Invoke-Planned @([pscustomobject]@{ action = 'media'; do = @('pause'); app = '' }, [pscustomobject]$no); Check "but nothing of a plan with: $($no.action) $($no.do)" ''
}
Say 'routine' @{ do = 'run'; name = 'night'; steps = @([pscustomobject]@{ action = 'laptop'; do = 'sleep' }) + (Steps) }; Check 'it waits at a question' ''
Say 'no';                                                            Check 'a no ends it' ''
Say 'yes';                                                           Check 'nothing is left of it' ''
Say 'routine' @{ do = 'run'; name = 'work'; steps = @([pscustomobject]@{ action = 'task'; task = 'choose red'; app = 'paint' }) + (Steps) }; Start-Sleep -Milliseconds 120; Say 'yes'; Check 'after a yes it goes on' 'open paint|task paint choose red|open paint|media pause|laptop lock'
$script:queue = New-Object 'System.Collections.Concurrent.ConcurrentQueue[string]'; $work = @([pscustomobject]@{ action = 'task'; task = 'choose red'; app = 'paint' }) + (Steps)
Say 'routine' @{ do = 'run'; name = 'work'; steps = $work }; Start-Sleep -Milliseconds 120; $script:during = '{"action": "no", "at": 5.5}'; Say 'yes'; Check 'a stop while the AI works ends the routine too' 'open paint|task paint choose red|heard no True'
$script:queue = New-Object 'System.Collections.Concurrent.ConcurrentQueue[string]'; $script:queue.Enqueue('{"action": "no", "at": 5}')
Say 'routine' @{ do = 'run'; name = 'x'; steps = Steps }; Check 'a stop between two steps' ''; $script:queue = $null
$script:AssistantDryRun = $false; $script:boxes.Clear(); Say 'routine' @{ do = 'run'; name = 'work'; steps = @([pscustomobject]@{ action = 'task'; task = 'choose red'; app = 'paint' }) + (Steps) }
$script:boxes[0].Answer = 'yes'; [void](Test-Click); Check 'after a click on yes it goes on as well' 'open paint|task paint choose red|open paint|media pause|laptop lock'; $script:AssistantDryRun = $true
Say 'pick' @{ n = 3; file = $true; task = 'the third file' };        Check 'no list of files: no video instead' ''
Say 'routine' @{ do = 'show'; names = @('a'); wrong = @('b') };      Check 'a dry run opens no file' ''
# Apps that may be used as a whole
Say 'open' @{ app = 'youtube'; query = 'lofi' };                    Check 'a search opens its results' 'open youtube [lofi]'
$tube = @{ task = 'play lofi on YouTube'; app = 'youtube'; query = 'lofi' }
Say 'task' $tube; Start-Sleep -Milliseconds 20; Say 'yes'
Check 'the results are open before Jupiter starts' 'open youtube [lofi] again|task youtube play lofi on YouTube'
$script:openFails = $true; Say 'task' $tube; Start-Sleep -Milliseconds 20; Say 'yes'; $script:openFails = $false
Check 'it does not start in an app that did not open' 'open youtube [lofi] again'
$hi = @{ task = 'send hi to Neha'; app = 'whatsapp'; to = 'Neha'; text = 'hi' }
Say 'task' $hi; $asks = [bool]$script:pending; Check "a message is written in the app and waits: $asks" 'chat Neha [hi]'; if (-not $asks) { $script:bad++ }
if ($script:said[-1] -eq 'Send this to Neha Sharma?') { 'ok    the question names the chat, not the words' } else { "FAIL  question: $($script:said[-1])"; $script:bad++ }
Say 'task' $hi; Start-Sleep -Milliseconds 20; Say 'yes'; Check 'after the yes it is sent once, without the AI' 'chat Neha [hi]|sent to Neha Sharma: hi'
Say 'yes' $own; Check 'a second yes sends nothing' ''
Say 'task' $hi; Start-Sleep -Milliseconds 20; Say 'edit' @{ edit = 'enter' }; Check '"send it" is a yes too' 'chat Neha [hi]|sent to Neha Sharma: hi'
Say 'task' $hi; Start-Sleep -Milliseconds 20; Say 'no'; Check 'after a no the words are taken away' 'chat Neha [hi]|words gone: Neha Sharma'
Say 'task' $hi; Start-Sleep -Milliseconds 20; Say 'open' @{ app = 'paint' }; Check 'something else instead: not sent' 'chat Neha [hi]|words gone: Neha Sharma|open paint'
Say 'task' $hi; $script:pending.AskedAt -= 60; Say 'yes'; Check 'a late yes sends nothing' 'chat Neha [hi]|words gone: Neha Sharma'
$script:chatFails = $true; Say 'task' $hi; $asks = [bool]$script:pending; $script:chatFails = $false; Check "no such chat: no question: $asks" 'chat Neha [hi]'; if ($asks) { $script:bad++ }
Say 'task' @{ task = 'open the chat with mom'; app = 'whatsapp'; to = 'mom'; text = ''; also = @('mummy') }; $asks = [bool]$script:pending; Check "only a chat: no question: $asks" 'chat mom or mummy'; if ($asks) { $script:bad++ }
Say 'task' @{ task = 'how many unread messages do I have'; app = 'whatsapp' }; Check 'without a person nothing opens, in the app or in Brave' ''
# The log keeps 15 days.
$old = Join-Path $dir 'old-log.txt'; $day = { param($n) (Get-Date).AddDays(-$n).ToString('yyyy-MM-dd') }
[IO.File]::WriteAllLines($old, [string[]]@("$(& $day 40) 10:00:00  first", 'more of it', "$(& $day 16) 23:59:59  too old", "$(& $day 15) 00:00:01  just in time", 'its second line', "$(& $day 0) 09:00:00  today"), [Text.Encoding]::UTF8)
Remove-OldLog $old; $left = [IO.File]::ReadAllLines($old) -replace '^.{21}(?=\S)', ''
if ("$($left -join '|')" -match '^\W?just in time\|its second line\|today$') { 'ok    the log keeps 15 days' } else { "FAIL  the log: $($left -join '|')"; $script:bad++ }
[IO.File]::WriteAllLines($old, [string[]]@(1..6000 | ForEach-Object { "$(& $day 3) 10:00:00  one more line of about the usual length, number $_" })); Remove-OldLog $old; if ([IO.File]::ReadAllLines($old).Count -eq 6000 -and (Get-Item $old).Length -gt 300KB) { 'ok    a long log of the last days stays whole' } else { 'FAIL  a long log was cut'; $script:bad++ }
$was = (Get-Item $old).LastWriteTimeUtc; Start-Sleep -Milliseconds 30; Remove-OldLog $old; if ((Get-Item $old).LastWriteTimeUtc -eq $was) { 'ok    nothing old: the file is not touched' } else { 'FAIL  written again'; $script:bad++ }
$script:lastChat = $null; $script:chatFails = $false
Say 'task' @{ task = 'text him hey'; app = 'whatsapp'; who = 'last'; text = 'hey' }; $asks = [bool]$script:pending; Check "him, but no chat was open: it asks who: $asks" ''; if ($asks) { $script:bad++ }
Say 'task' $hi; Start-Sleep -Milliseconds 20; Say 'no'; Say 'task' @{ task = 'text her hey'; app = 'whatsapp'; who = 'last'; text = 'hey' }; $asks = [bool]$script:pending; Check "her: the chat that was opened last, and it asks: $asks" 'chat Neha [hi]|words gone: Neha Sharma|chat Neha Sharma [hey]'; if (-not $asks) { $script:bad++ }; Start-Sleep -Milliseconds 20; Say 'no'; $script:did.Clear()
$script:lastChat.At -= 400; Say 'task' @{ task = 'text her hey'; app = 'whatsapp'; who = 'last'; text = 'hey' }; Check 'much later it asks who' ''
Say 'task' @{ task = 'send a message on WhatsApp'; app = 'whatsapp'; who = 'ask'; text = '' }; Check 'neither who nor what: nothing opens' ''
$me = @{ task = 'message myself buy milk'; app = 'whatsapp'; who = 'self'; text = 'buy milk' }; $realSetting = ${function:Get-Setting}
function Get-Setting($Name, $Default) { if ($Name -eq 'name') { $script:myName } else { $Default } }
$script:myName = ''; Say 'task' $me; Check 'the own chat, but the name is not known' ''
$script:myName = 'Sam'; Say 'task' $me; $asks = [bool]$script:pending; Check "the own chat: $asks" 'own chat Sam [buy milk]'; if (-not $asks) { $script:bad++ }; Start-Sleep -Milliseconds 20; Say 'no'; $script:did.Clear()
if ($realSetting) { Set-Item function:Get-Setting $realSetting } else { Remove-Item function:Get-Setting }
$script:windows = @([pscustomobject]@{ AppId = 'paint' }, [pscustomobject]@{ AppId = 'whatsapp' }); $script:frontApp = ''; Say 'task' @{ task = 'choose red'; app = '' }; Start-Sleep -Milliseconds 20; Say 'yes'; Check 'a task without an app never goes to WhatsApp, which stays there after closing' 'task paint choose red'; $script:windows = @()
$script:frontApp = 'camera'; Say 'task' @{ task = 'switch to video'; app = 'youtube' }; Check 'in Camera: only the mode' 'camera video mode'
$script:frontApp = 'camera'; Say 'task' @{ task = 'start another video'; app = 'youtube' }; Check 'in Camera: a recording' 'camera record'
$script:frontApp = 'youtube'; Say 'task' @{ task = 'start a video'; app = 'youtube' }; Start-Sleep -Milliseconds 20; Say 'yes'; Check 'not in Camera: YouTube as before' 'open youtube again|task youtube start a video'
Say 'close' @{ app = 'youtube'; site = 'hotstar'; all = $true }; Check 'close all tabs of a website' 'close all hotstar'
$script:frontApp = 'whatsapp'; Say 'task' @{ task = 'read this chat'; app = '' }; Check 'the AI never works in the WhatsApp app' ''
$script:frontApp = 'youtube'; $script:windows = @([pscustomobject]@{ AppId = 'paint' }); Say 'task' @{ task = 'pause it'; app = '' }; Start-Sleep -Milliseconds 20; Say 'yes'
Check 'no app named uses the one in front' 'open youtube again|task youtube pause it'
$script:frontApp = 'clock'; $script:windows = @([pscustomobject]@{ AppId = 'paint' }); Say 'task' @{ task = 'do it'; app = '' }; Start-Sleep -Milliseconds 20; Say 'yes'
Check 'but not one Jupiter may not see' 'task paint do it'
$script:logFile = "$dir\log3.txt"; Say 'open' @{ app = 'youtube'; query = 'my illness' }; Say 'task' $tube
Say 'task' @{ task = 'send my secret to Neha'; app = 'whatsapp'; to = 'Neha'; text = 'my secret' }; Start-Sleep -Milliseconds 20; Say 'yes'; $log = [IO.File]::ReadAllText($script:logFile); $script:logFile = $null
if ($log -match 'play lofi on YouTube' -and $log -match 'WhatsApp: sent' -and $log -notmatch 'illness|secret|Neha') { 'ok    the log has no search words, no messages and nothing the AI read' } else { "FAIL  log: $log"; $script:bad++ }
$script:did.Clear()

# At once: ordinary tasks need no yes, what cannot be undone still does
$AskFirst = $false
Say 'task' $tube;                                               Check 'an ordinary task starts at once' 'open youtube [lofi] again|task youtube play lofi on YouTube'
Say 'task' $tube; Say 'yes' $own;                               Check 'a yes after that starts nothing more' 'open youtube [lofi] again|task youtube play lofi on YouTube'
Say 'task' $hi;                                                 Check 'messages still wait for a yes' 'chat Neha [hi]'
Say 'task' @{ task = 'read my telegram'; app = 'paint' };       Check 'blocked names are still refused' ''
Say 'task' @{ task = 'choose red'; app = 'clock' };             Check 'apps Jupiter may not see are still refused' ''
$send = -join [char[]](0x092D, 0x0947, 0x091C, 0x094B)
foreach ($t in 'send an email to Rahul', 'Delete the first video', 'buy the cheapest one', 'order a pizza', 'post a comment', 'Rahul ko mail bhejo', 'book a table', "Rahul ko $send") {
    Say 'task' @{ task = $t; app = 'paint' }; Check "waits for a yes: $($t -replace '[^ -~]', '?')" ''
}
foreach ($t in 'find a good book', 'play Postman', 'work out 12 times 7', 'tell me the weather') {
    Say 'task' @{ task = $t; app = 'paint' }; Check "at once: $t" "open paint|task paint $t"
}
Say 'task' @{ task = 'play the match on Hotstar'; app = 'youtube'; site = 'hotstar'; query = 'the match' }
Check 'a website opens first, and the AI goes on there' 'open youtube/hotstar [the match] again|task youtube play the match on Hotstar'
Say 'open' @{ app = 'youtube'; site = 'hotstar' }; Say 'close' @{ app = 'youtube'; site = 'hotstar' }; Check 'a website is opened and closed' 'open youtube/hotstar|close youtube/hotstar'

# A new request while the engine works
$script:queue = New-Object 'System.Collections.Concurrent.ConcurrentQueue[string]'
function Line($action, $more = @{}) { @{ action = $action; at = (Get-Now) + 0.5 } + $more | ConvertTo-Json -Compress }
function Follow { while ($c = Read-Command) { $script:during = $null; Step-Assistant $c } }   # as the main loop does
$run = 'open youtube [lofi] again|task youtube play lofi on YouTube'
$script:during = @(Line 'close' @{ app = 'youtube' }); Say 'task' $tube; Follow
Check 'close ends the run and then closes' "$run|heard other True|close youtube"
$script:during = @(Line 'task' @{ task = 'play rain on YouTube'; app = 'youtube'; query = 'rain' }); Say 'task' $tube; Follow
Check 'a new task takes the place of the old one' "$run|heard other True|open youtube [rain] again|task youtube play rain on YouTube"
$script:during = @((Line 'open' @{ app = 'paint' }), (Line 'close' @{ app = 'paint' })); Say 'task' $tube; Follow
Check 'two requests are both done, in order' "$run|heard other True|open paint|close paint"
$script:during = @(Line 'task' @{ task = 'Play lofi on YouTube.'; app = 'youtube'; query = 'lofi' }); Say 'task' $tube; Follow
Check 'the same request again does not start it anew' $run
$script:ignoreBefore = (Get-Now) + 5; $script:lastTask = $tube.task; Say 'task' $tube; Check 'also when the run ended just then' ''
$script:lastTask = $null
$script:during = @((Line 'media' @{ do = @('volume +10') }), (Line 'unclear' @{ heard = 'close 45' }), (Line 'write' @{ text = 'x' }), (Line 'edit' @{ edit = 'enter' }), (Line 'called')); Say 'task' $tube; Follow
Check 'the volume changes meanwhile; unclear words, typing and Enter do not disturb it' "$run|media volume +10"
$script:during = @(Line 'task' $hi); Say 'task' $tube; Follow
$waits = [bool]$script:pending; Check "a message still needs its yes then: $waits" "$run|heard other True|chat Neha [hi]"; if (-not $waits) { $script:bad++ }
$script:queue = $null

# The player and the volume
Say 'media' @{ do = @('pause'); app = '' };                         Check 'pause goes to the player' 'media pause'
Say 'media' @{ do = @('volume 50') } ;                              Check 'the volume too' 'media volume 50'
$script:noPlayer = $true
Say 'media' @{ do = @('pause'); app = ''; task = 'pause' };         Check 'without a player and a window nothing more happens' 'media pause'
$script:windows = @([pscustomobject]@{ AppId = 'youtube' }); $script:frontApp = 'youtube'; Say 'media' @{ do = @('next'); app = ''; task = 'next song' }
Check 'without a player the AI looks for the button' 'media next|page next short|open youtube again|task youtube next song'
$script:windows = @([pscustomobject]@{ AppId = 'youtube' }); Say 'media' @{ do = @('play', 'volume +10'); app = 'youtube'; task = 'continue and turn it up' }
Check 'and does only what is left' 'media play,volume +10|open youtube again|task youtube continue playing'
$script:noPlayer = $false
# YouTube without the AI
Set-Item function:Start-Video $script:direct
$script:noVideo = $false; $tv = { param($t, $q, $a = 'youtube') Say 'task' @{ task = $t; app = $a; query = $q } }
& $tv 'play Believer on YouTube' 'Believer';                           Check 'a video plays without the AI' 'open youtube [Believer]|video 1'
& $tv "play Mark Rober's recent video on YouTube" "Mark Rober's recent video"; Check 'the newest video of a channel' 'open youtube [Mark Rober]|video 1 of the channel'
& $tv "watch Sidemen's latest video" "Sidemen's latest video"; Check '"watch" and "open" play too' 'open youtube [Sidemen]|video 1 of the channel'
& $tv 'read the comments of Believer on YouTube' 'Believer' 'youtube'; Check 'reading is for the AI' 'open youtube [Believer] again|task youtube read the comments of Believer on YouTube'
$script:frontApp = 'youtube'; & $tv 'play Shark Tank by Tanmay Bhatt' 'Shark Tank by Tanmay Bhatt' 'spotify'; Check 'on a YouTube page "play X" means YouTube' 'open youtube [Shark Tank by Tanmay Bhatt]|video 1'
$script:frontApp = 'calculator'; Say 'close' @{ app = 'front' }; Check '"close it" closes the app in front' 'close calculator'
$script:frontApp = 'brave'; Say 'close' @{ app = 'front' }; Check '"close it" in Brave closes only the tab' 'close tab'
$script:frontApp = 'youtube'; Say 'close' @{ app = 'front' }; Check '"close it" on YouTube closes YouTube' 'close youtube'
$script:frontApp = ''; Say 'close' @{ app = 'front' }; Check '"close it" with nothing of mine in front closes nothing' ''
$script:frontApp = ''; Say 'pick' @{ n = 2; task = 'play the second video' }; Check 'the second video, with another window in front' 'video 2'
$script:frontApp = 'youtube'; Say 'pick' @{ n = 2; task = 'play the second video' }; Check 'the second video of the page' 'video 2'
$script:noVideo = $true; & $tv 'play Believer on YouTube' 'Believer'; Check 'if that fails, the AI does it' 'open youtube [Believer]|video 1|open youtube [Believer] again|task youtube play Believer on YouTube'
$script:noVideo = $false; & $tv 'play Believer on YouTube and tell me who sings' 'Believer'; Check 'more than playing is for the AI' 'open youtube [Believer] again|task youtube play Believer on YouTube and tell me who sings'
Say 'task' @{ task = 'play Believer on YouTube'; app = 'youtube'; query = 'Believer'; new = 'tab' }; Check 'a new tab when it was asked for' 'open youtube [Believer] new tab|video 1'
Say 'open' @{ app = 'youtube'; query = 'cats'; new = 'tab' }; Check 'also for a search' 'open youtube [cats] new tab'
Say 'task' @{ task = 'run 64 into 35'; app = 'calculator'; sum = '64*35' }; Check 'a sum needs no AI' 'open calculator again|sum 64*35'
Say 'task' @{ task = 'play the last video I watched'; app = 'youtube'; last = $true }; Check 'nor does the video watched last' 'open youtube again|last video'
Say 'task' @{ task = 'close the ad on YouTube'; app = 'youtube' }; Check 'nothing is opened only to close something in it' ''
function Start-Video { $false }
# Full screen and lyrics
$ask = { param($a, $s, $q) Say 'lyrics' @{ app = $a; song = $s; query = $q } }
Say 'screen' @{ on = $true; app = '' }; Say 'screen' @{ on = $false; app = 'youtube' }; Check 'full screen on and off' 'full screen on|full screen off youtube'
$script:song = [pscustomobject]@{ Title = 'Red'; Artist = 'Seedhe Maut'; Playing = $true }
& $ask '' '' '';                       Check 'lyrics of the song that plays: in Spotify' 'lyrics in Spotify'
& $ask '' 'Red' 'lyrics of blue';       Check 'also when that song is named' 'lyrics in Spotify'
& $ask '' 'Thunder' 'lyrics of Thunder'; Check 'another song: searched for in Brave' 'open brave [lyrics of Thunder]'
& $ask 'brave' '' '';                  Check 'in Brave when that is said' 'open brave [Red Seedhe Maut lyrics]'
$script:song.Playing = $false; & $ask '' '' ''; Check 'a paused song counts too' 'lyrics in Spotify'
& $ask '' 'Thunder' 'lyrics of Thunder'; Check 'but not when another one is named' 'open brave [lyrics of Thunder]'
$script:song = $null; & $ask '' '' ''; Check 'without a song nothing opens' ''
& $ask 'spotify' '' '';                Check 'unless Spotify is named' 'lyrics in Spotify'
Say 'unclear' @{ heard = 'close 45' };                              Check 'an unclear close does nothing' ''
Say 'task' $hi; Say 'media' @{ do = @('pause') }; $waits = [bool]$script:pending
Check "pause leaves a question open: $waits" 'chat Neha [hi]|media pause'; if (-not $waits) { $script:bad++ }
$AskFirst = $true

# The small window
$script:AssistantDryRun = $false; $script:rang = 0; $script:boxes.Clear()
Say 'task' $tube; $b = $script:boxes[0]
if ($b.Question -and $b.Title -match 'YouTube' -and $b.Text -match 'play lofi' -and $b.Text -match 'your open Brave windows go to Google Gemini' -and -not (Test-Click)) { 'ok    the question is also in a small window, and nothing starts without an answer' } else { "FAIL  box: $($b | Out-String)"; $script:bad++ }
$script:did.Clear(); $b.Answer = 'yes'; $clicked = Test-Click
if ($clicked -eq $true -and -not $b.Open -and $script:boxes[1].Text -eq 'Neha says hello' -and -not $script:boxes[1].Question -and $script:rang -eq 1) { 'ok    a click starts it; the result comes with a sound and in a small window' } else { "FAIL  click: $clicked $($script:boxes | Out-String)"; $script:bad++ }
if (($script:did -join '|') -ne 'open youtube [lofi] again|task youtube play lofi on YouTube') { "FAIL  click did: $($script:did -join '|')"; $script:bad++ }
$script:did.Clear(); Say 'task' $tube; $script:pending.Box.Answer = 'no'; [void](Test-Click); Say 'yes';   Check 'a click on No cancels it' ''
$script:queue = New-Object 'System.Collections.Concurrent.ConcurrentQueue[string]'
$script:during = @((Line 'timer' @{ do = 'start'; kind = 'timer'; seconds = 60 }), (Line 'laptop' @{ do = 'brightness +20' }), (Line 'page' @{ do = 'down'; n = 1; app = '' })); Say 'task' $tube; if ($script:pending) { Start-Sleep -Milliseconds 20; Say 'yes' }; Follow
if ("$($script:did -join '|')" -match 'timer start timer 60\|laptop brightness \+20\|page down 1$') { 'ok    while Jupiter works: a timer and the brightness at once, the page right after it' } else { "FAIL  quick things during a run: $($script:did -join '|')"; $script:bad++ }; $script:did.Clear()
$script:during = @((Line 'screen' @{ on = $true; app = '' })); Say 'task' $tube; if ($script:pending) { Start-Sleep -Milliseconds 20; Say 'yes' }; Follow
$got = $script:did -join '|'; if ($got -match 'task youtube [^|]*(\|heard [^|]*)*\|full screen on$') { 'ok    full screen, asked for while it works, comes right after' } else { "FAIL  full screen after: $got"; $script:bad++ }
$script:queue = $null; $script:during = $null; $script:did.Clear()
Say 'task' $tube; $b = $script:pending.Box; Say 'open' @{ app = 'paint' }
if (-not $b.Open) { 'ok    another command closes the small window' } else { 'FAIL  the small window stayed'; $script:bad++ }
$script:did.Clear(); Say 'task' $tube; Start-Sleep -Milliseconds 20; Say 'yes'
if (-not $script:boxes[1].Open) { 'ok    the last result goes away before the next run' } else { 'FAIL  the last result stayed'; $script:bad++ }
$script:AssistantDryRun = $true; $script:did.Clear()

$script:ready = [pscustomobject]@{ Ready = $false; Why = 'no key' }; Say 'task' $circle; Say 'yes'
Check 'without a key nothing starts' ''
foreach ($t in 'draw a circle', 'Paint mein ek circle banao', ('circle ' + -join [char[]](0x092C, 0x0928, 0x093E, 0x0913))) {
    Say 'task' @{ task = $t; app = 'paint' }; Start-Sleep -Milliseconds 20; Say 'yes'
    Check "drawing in Paint is refused at once: $($t.Length) letters" ''
}
$script:quietFile = "$dir\quiet"; $script:sawQuiet = $false
$realEngine = ${function:Invoke-Engine}
function Invoke-Engine($Task, $App, $Heard) { $script:sawQuiet = Test-Path $script:quietFile }
Say 'task' $circle; Start-Sleep -Milliseconds 20; Say 'yes'
if ($script:sawQuiet -and -not (Test-Path $script:quietFile)) { 'ok    the listener is quiet only during a run' } else { 'FAIL  quiet file'; $script:bad++ }
${function:Invoke-Engine} = $realEngine; $script:quietFile = $null; Check 'no action from the quiet test but opening Paint' 'open paint'

$script:queue = New-Object 'System.Collections.Concurrent.ConcurrentQueue[string]'
$soon = (Get-Now) + 1
$script:during = @("{`"action`":`"write`",`"text`":`"x`",`"at`":$soon}", "{`"action`":`"yes`",`"at`":$soon}", "{`"action`":`"stop`",`"at`":$soon}")
Say 'task' $circle; Start-Sleep -Milliseconds 20; Say 'yes'
if (Read-Command) { 'FAIL  words said during a run were kept'; $script:bad++ }
Check 'a yes and a stop are passed on during a run, other words are dropped' 'open paint|task paint choose red|heard yes True|heard no True'
$script:queue.Enqueue('not json'); $script:queue.Enqueue('{"action":"yes"}'); $script:queue.Enqueue('{"action":"no","at":1}')
if ((Read-Command).action -ne 'no') { 'FAIL  broken lines'; $script:bad++ } else { 'ok    broken lines are skipped' }
if ((Say 'stop') -contains 'quit') { 'ok    stop listening quits' } else { 'FAIL  stop'; $script:bad++ }

# The real listener class, with a tiny Python program instead of the microphone.
Set-Content "$dir\say.py" "import json,time`nfor a in ('open','stop'): print(json.dumps({'action':a,'app':'paint','at':time.time()}), flush=True)`ntime.sleep(30)"
$script:did.Clear(); $script:ignoreBefore = 0.0
$here = Join-Path $PSScriptRoot '..\app'
$took = Measure-Command { Start-Assistant "-u `"$dir\say.py`"" }
if (($script:did -join '|') -eq 'open paint' -and $took.TotalSeconds -lt 10) { 'ok    listener lines arrive, and stop ends the program' } else { "FAIL  listener: $($script:did -join '|') in $($took.TotalSeconds)s"; $script:bad++ }

Remove-Item -Recurse -Force $dir
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
