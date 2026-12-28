# Tests for helper.ps1. The clock, the sound, the small window and the voice are made up, and the files are in a folder of their own.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\helper.ps1')
$script:helperHome = Join-Path $env:TEMP ('helper-test-' + [guid]::NewGuid().ToString('N'))
$script:bad = 0
function Check([string]$Name, $Got, $Want) { if ("$Got" -ceq "$Want") { "ok    $Name" } else { "FAIL  $Name`n      got:  $Got`n      want: $Want"; $script:bad++ } }
$script:now = [DateTime]'2026-12-28 15:00'   # a Monday
function Get-HelperNow { $script:now }
$script:did = @()
function Write-Note($Text, $Color, $LogAs) { $script:did += "note $Text"; $script:logged = $LogAs }
function Show-Box($Title, $Text, $Seconds) { $script:did += 'box'; $script:box = New-Object psobject -Property @{ Gone = $false } | Add-Member -PassThru ScriptMethod Dispose { $this.Gone = $true }; $script:box }
function Invoke-Speech($Text) { $script:did += "say $Text" }
function Stop-Speaking { $script:did += 'hush' }
function Set-Ringing($On) { $script:did += "ringing $On" }
function Start-RingSound($Kind) { $script:did += "sound $Kind" }
function Stop-RingSound { $script:did += 'silence' }
$script:sound = [pscustomobject]@{ Level = 40; Mute = $false }; function Get-MediaVolume { $script:sound }
function T($do, $more = @{}) { $script:did = @(); $c = @{ do = $do; kind = 'timer'; label = '' }; foreach ($k in $more.Keys) { $c[$k] = $more[$k] }; Invoke-Timer ([pscustomobject]$c) }
function Reminder($label, $more) { $script:did = @(); Invoke-Timer ([pscustomobject](@{ do = 'start'; kind = 'reminder'; label = $label } + $more)) }
function At($kind, $h, $m = 0, $half = '', $day = '') { $d = Get-DueTime ([pscustomobject]@{ kind = $kind; h = $h; m = $m; half = $half; day = $day }) $script:now; if ($d) { $d.ToString('ddd dd HH:mm', [Globalization.CultureInfo]::InvariantCulture) } }
function Later($seconds) { $script:now = $script:now.AddSeconds($seconds); $script:did = @(); Step-Timers; $script:did -join '|' }
try {
    # When
    Check 'at 6, in the afternoon: this evening' (At reminder 6 0 either) 'Mon 28 18:00'
    Check 'at 7:30 am: tomorrow' (At alarm 7 30) 'Tue 29 07:30'
    Check 'at 2, when it is 3 pm: not in the night' (At reminder 2 0 either) 'Tue 29 14:00'
    Check 'an alarm at 2 may ring in the night' (At alarm 2 0 either) 'Tue 29 02:00'
    Check 'tomorrow at 6: an alarm in the morning' (At alarm 6 0 either tomorrow) 'Tue 29 06:00'
    Check 'tomorrow at 6: a reminder in the evening' (At reminder 6 0 either tomorrow) 'Tue 29 18:00'
    Check 'tomorrow at 9: in the morning' (At reminder 9 0 either tomorrow) 'Tue 29 09:00'
    Check 'tomorrow at 12: noon' (At reminder 12 0 either tomorrow) 'Tue 29 12:00'
    Check 'on Friday' (At reminder 10 0 either friday) 'Fri 01 10:00'
    Check 'on Monday, that time is over: next week' (At reminder 9 0 '' monday) 'Mon 04 09:00'
    Check 'today, but over' (At reminder 9 0 '' today) ''
    $script:now = [DateTime]'2026-12-29 01:00'; Check 'at 3, when it is 1 in the night: soon' (At reminder 3 0 either) 'Tue 29 03:00'; $script:now = [DateTime]'2026-12-28 15:00'

    # A timer, from the beginning to the end
    Check 'a timer' (T start @{ seconds = 600 }).Message 'The timer rings in 10 minutes.'
    Check 'nothing yet' (Later 599) ''
    Check 'how much is left' (T left).Message 'timer: 1 second left.'
    Check 'it rings' (Later 1) 'note Timer: 10 minutes are over.|box|ringing True|sound timer'
    Check 'a pause' (Later 5) ''
    Check 'and once more' (Later 3) 'sound timer'
    $script:did = @(); Check 'stop' "$(Stop-Ringing) $($script:did -join '|') $($script:box.Gone)" 'True silence|ringing False True'
    Check 'only once' "$(Stop-Ringing)" 'False'
    Check 'snooze' (T snooze @{ seconds = 300 }).Message 'It rings again in 5 minutes.'
    Check 'it does' ((Later 300) -match 'sound timer$') 'True'
    $script:box.Gone = $true; Check 'a click on the small window ends it' (Later 1) 'silence|ringing False'
    [void](T start @{ seconds = 60 }); [void](Later 60); Check 'it does not ring for ever' (Later 40) 'silence|ringing False'
    $script:rang = $null; Check 'nothing to snooze' "$((T snooze @{ seconds = 300 }).Ok)" 'False'
    [void](T start @{ seconds = 60; label = 'eggs' }); Check 'with a name' (Later 60) 'note Timer: eggs|box|ringing True|sound timer'
    Check '"stop the timer" while it rings' "$((T cancel).Message) $($script:ringing)" 'The timer is off. '

    # Reminders
    $r = Reminder 'call home' @{ h = 18; m = 0; half = ''; day = '' }
    Check 'a reminder shows its words' $r.Message 'I will remind you today at 6:00 PM. Words: call home. The laptop must stay awake, with me open.'
    Check 'the log does not have them' $r.LogAs 'reminder set, today at 6:00 PM (words not saved)'
    Check 'they are in the file on this laptop' ([IO.File]::ReadAllText("$script:helperHome\timers.json") -match 'call home') 'True'
    $script:timers = $null; Check 'it is still there after a restart' (T left).Message 'reminder (call home): today at 6:00 PM.'
    $script:now = [DateTime]'2026-12-28 18:00:01'; $script:did = @(); Step-Timers
    Check 'it is said, once' ($script:did -join '|') 'note Reminder: call home|box|sound reminder|say Reminder. call home.'
    Check 'not in the log' $script:logged 'Reminder (words not saved)'
    Check 'its words are gone' ([IO.File]::ReadAllText("$script:helperHome\timers.json") -match 'call home') 'False'
    # Later: "pause in 20 minutes"
    $script:timers = $null; $script:may = $true; $script:done = @(); function Test-MayAct { $script:may }
    function Invoke-Planned($Steps) { $script:done += @($Steps | ForEach-Object { "$($_.action) $($_.do -join ',')$($_.app)" }) }
    function Plan($label, $steps, $more) { Invoke-Timer ((@{ do = 'start'; kind = 'action'; label = $label; steps = $steps } + $more) | ConvertTo-Json -Depth 8 | ConvertFrom-Json) }
    $begin = $script:now
    Check 'a plan' (Plan 'pause the video' @(@{ action = 'media'; do = @('pause'); app = '' }) @{ seconds = 1200 }).Say 'I will do that in 20 minutes.'
    [void](Plan 'open Spotify and volume 20' @(@{ action = 'open'; app = 'spotify' }, @{ action = 'media'; do = @('volume 20', 'unmute'); app = '' }) @{ seconds = 1800 })
    $script:timers = $null; Check 'what is planned' (T left).Message 'pause the video: today at 6:20 PM; open Spotify and volume 20: today at 6:30 PM.'
    $script:now = $begin.AddMinutes(20); $script:did = @(); Step-Timers; Check 'then it is done' "$($script:done -join '|') $((Get-Timers).Count)" 'media pause 1'
    Check 'without its words in the log' $script:logged 'a plan is due (words not saved)'
    $script:done = @(); $script:now = $begin.AddMinutes(30); Step-Timers -Busy; Check 'not while the AI works' "$($script:done.Count) $((Get-Timers).Count)" '0 1'
    $script:may = $false; Step-Timers; Check 'not while a question is open' "$($script:done.Count) $((Get-Timers).Count)" '0 1'; $script:may = $true
    $script:timers = $null; Step-Timers; Check 'two steps, from the file' ($script:done -join '|') 'open spotify|media volume 20,unmute'
    [void](Plan 'pause' @(@{ action = 'media'; do = @('pause'); app = '' }) @{ seconds = 60 }); $script:done = @(); $script:now = $script:now.AddHours(2); $script:did = @(); Step-Timers; Check 'hours late: left out, and told' "$($script:done.Count) $($script:did -match 'did not do this in time')" '0 note I did not do this in time, so I left it: pause (today at 6:31 PM)'
    [void](Plan 'pause' @(@{ action = 'media'; do = @('pause'); app = '' }) @{ h = 23; m = 0; half = ''; day = ''; every = 'daily' }); $script:now = [DateTime]'2026-12-28 23:00:10'; $script:done = @(); Step-Timers; Check 'every night' "$($script:done -join '|') $((T left).Message)" 'media pause pause every day: tomorrow at 11:00 PM.'
    Check 'cancel the timer means the plan, when there is no timer' (T cancel).Message 'Cancelled: pause every day.'
    Check 'nothing planned' (T cancel @{ kind = 'action' }).Message 'Nothing is planned.'
    Check 'not later' "$((T 'not later').Ok)" 'False'
    $script:now = $begin; $script:timers = $null
    # Again and again
    $before = $script:now
    $script:timers = $null; Remove-Item "$script:helperHome\timers.json"; $script:now = [DateTime]'2026-12-28 10:00:00'   # a Monday
    $r = Reminder 'take my medicine' @{ h = 8; m = 0; half = 'either'; day = ''; every = 'daily' }
    Check 'every day at 8, said at 10: the morning' $r.Say 'I will remind you every day, first tomorrow at 8:00 AM.'
    Check 'how it ends' ($r.Message -match 'until you say "stop reminding me"') 'True'
    $script:timers = $null; Check 'it is in the file' "$((Get-Timers)[0].Every)" 'daily'
    $script:now = [DateTime]'2026-12-29 08:00:00'; $script:did = @(); Step-Timers; Check 'it rings' ($script:did -join '|') 'note Reminder: take my medicine|box|sound reminder|say Reminder. take my medicine.'
    Check 'and the next one is set' (T left).Message 'reminder (take my medicine) every day: tomorrow at 8:00 AM.'
    $script:now = [DateTime]'2027-01-02 11:30:00'; $script:did = @(); Step-Timers; Step-Timers; Check 'three days off: told once' "$(@($script:did -match '^say').Count) $((Get-Timers).Count) $((T left).Message)" '1 1 reminder (take my medicine) every day: tomorrow at 8:00 AM.'
    Check 'snooze' (T snooze @{ seconds = 300 }).Message 'It rings again in 5 minutes.'
    Check 'is one more, not a second series' "$(@((Get-Timers) | Where-Object { Test-Repeats $_ }).Count) of $((Get-Timers).Count)" '1 of 2'
    $script:now = $script:now.AddMinutes(5); Step-Timers; Check 'after it only the series is there' "$((Get-Timers).Count)" '1'
    [void](Reminder 'drink water' @{ seconds = 1800; everySeconds = 1800 })
    Check 'every 30 minutes' (T left).Message 'reminder (drink water) every 30 minutes: today at 12:05 PM; reminder (take my medicine) every day: tomorrow at 8:00 AM.'
    $script:now = [DateTime]'2027-01-02 12:05:00'; Step-Timers; Check 'and again' (@((Get-Timers) | Where-Object { $_.EverySeconds })[0].Due -eq ([DateTime]'2027-01-02 12:35:00').Ticks) 'True'
    Check 'stop reminding me: which?' (T cancel @{ kind = 'reminder'; again = $true }).Say 'There are 2 of them. Please say which one.'
    Check 'about something else' (T cancel @{ kind = 'reminder'; label = 'the gym' }).Say 'I have no reminder about that.'
    Check 'about the medicine' (T cancel @{ kind = 'reminder'; label = 'my medicines' }).Say 'The reminder every day is cancelled. It does not come again.'
    Check 'the last one' "$((T cancel @{ kind = 'reminder'; again = $true }).Say) $((Get-Timers).Count)" 'The reminder every 30 minutes is cancelled. It does not come again. 0'
    $script:now = [DateTime]'2027-01-01 20:00:00'   # a Friday
    Check 'on weekdays' (T start @{ kind = 'alarm'; h = 7; m = 0; half = 'either'; day = ''; every = 'weekdays' }).Say 'The alarm rings on weekdays, first on Monday at 7:00 AM.'
    Check 'two days' (Reminder 'gym' @{ h = 18; m = 0; half = ''; day = ''; every = 'Monday,Thursday' }).Say 'I will remind you every Monday and Thursday, first on Monday at 6:00 PM.'
    $script:now = [DateTime]'2027-01-04 07:00:00'; Step-Timers
    Check 'an alarm that rings is only off for today' (T cancel @{ kind = 'alarm' }).Say 'The alarm is off. It rings again tomorrow at 7:00 AM. To end it for good, say "cancel the daily alarm".'
    $script:now = [DateTime]'2027-01-08 07:00:00'; Step-Timers; Step-Timers; Check 'after Friday comes Monday' (@((Get-Timers) | Where-Object { $_.Every -eq 'weekdays' })[0].Due -eq ([DateTime]'2027-01-11 07:00:00').Ticks) 'True'
    Check 'for good, while it rings' "$((T cancel @{ kind = 'alarm'; again = $true }).Say) $([bool]$script:ringing)" 'The alarm on weekdays is cancelled. It does not come again. False'
    [IO.File]::WriteAllText("$script:helperHome\timers.json", '[{"Kind":"reminder","Label":"old","Due":' + $script:now.AddHours(1).Ticks + ',"Set":1}]'); $script:timers = $null
    Check 'a file from before' (T left).Message 'reminder (old): today at 8:00 AM.'
    Check 'not understood' (T ask @{ label = '' }).Say 'I did not get that about the reminder. Please say it another way.'
    $script:timers = $null; Remove-Item "$script:helperHome\timers.json"; $script:rang = $null; $script:now = $before
    [void](Reminder 'leave' @{ seconds = 60 }); $script:did = @(); $script:now = $script:now.AddMinutes(1); Step-Timers -Busy
    Check 'while the AI works: no small window' ($script:did -join '|') 'note Reminder: leave|sound reminder|say Reminder. leave.'
    [void](Reminder 'old one' @{ seconds = 60 }); $script:timers = $null
    Check 'missed, because the laptop slept' (Later 7200) 'note Reminder, missed: old one  (today at 6:02 PM)|box|sound reminder|say You missed a reminder. old one'
    [void](T start @{ kind = 'alarm'; seconds = 60 }); Check 'a missed alarm does not ring' ((Later 7200) -match 'sound alarm|ringing') 'False'
    $r = Reminder 'x' @{ h = 9; m = 0; half = ''; day = 'today' }; Check 'a time that is over' "$($r.Ok) $((T left).Message)" 'False No timer, alarm or reminder is set.'
    Check 'without a time it asks' ((T ask @{ label = 'call home' }).Message -match '^When shall I remind you') 'True'

    # Several
    [void](Reminder 'one' @{ seconds = 60 }); [void](Reminder 'two' @{ seconds = 120 }); $script:timers = $null
    Check 'two of them after a restart' "$((Get-Timers).Count) $((Get-Timers)[1].Label)" '2 two'; (Get-Timers).Clear()
    [void](T start @{ seconds = 600 }); [void](T start @{ seconds = 1200 }); [void](Reminder 'a' @{ seconds = 60 })
    Check 'cancel one of two: the next one, and it tells' (T cancel @{ all = $false }).Message 'The timer for 10 minutes is cancelled. 1 more is set. For all of them say "Jupiter, cancel all timers".'
} catch { "FAIL  $($_.Exception.Message) $($_.InvocationInfo.ScriptLineNumber)"; $script:bad++ }
try {
    function C($kind, $all) { Invoke-Timer ([pscustomobject]@{ do = 'cancel'; kind = $kind; all = $all }) }
    [void](C timer $true); [void](C reminder $true)
    [void](T start @{ seconds = 600 }); Check '"stop the alarm" when only a timer is set' (C alarm $false).Message 'The timer for 10 minutes is cancelled.'
    Check 'none is set' "$((C reminder $false).Message)" 'No reminder is set.'
    foreach ($i in 1..3) { [void](T start @{ seconds = 60 * $i }) }; Check 'all of them' (C timer $true).Message 'All 3 timers are cancelled.'
    $script:sound = [pscustomobject]@{ Level = 40; Mute = $true }; Check 'it warns when the sound is off' ((T start @{ seconds = 60 }).Message -match 'sound of the laptop is off') 'True'
    [void](C timer $true)

    # "Set a timer for five minutes." - "No, ten minutes.": one timer, not two
    $keep = $script:timers; $script:timers = New-Object System.Collections.ArrayList
    $setNow = { (@($script:timers | ForEach-Object { "$($_.Kind) $([int](([DateTime][long]$_.Due) - $script:now).TotalMinutes)" })) -join ', ' }
    [void](Reminder 'call mom' @{ seconds = 3600 }); $script:now = $script:now.AddMinutes(-10); [void](T start @{ seconds = 1800 }); $script:now = $script:now.AddMinutes(10)
    [void](T start @{ seconds = 300 }); $r = T start @{ seconds = 600; instead = $true }
    Check 'corrected: the new one takes the place of the first, all others stay' "$($r.Message) $(& $setNow)" 'The timer rings in 10 minutes. The sound of the laptop is off now, so you would not hear it. reminder 60, timer 20, timer 10'
    $script:now = $script:now.AddMinutes(5); [void](T start @{ seconds = 60; instead = $true })
    Check 'corrected much later: nothing is taken away' (& $setNow) 'reminder 55, timer 15, timer 5, timer 1'
    $script:timers.Clear(); [void](T start @{ seconds = 300 }); $r = T move @{ to = [pscustomobject]@{ seconds = 600 } }
    Check 'change the timer to 10 minutes: from now' "$($r.Message) $(& $setNow)" 'The timer rings in 10 minutes now. timer 10'
    $script:now = $script:now.AddMinutes(-5); $script:timers = $keep; Save-Timers

    # By the time: "cancel my 7 am alarm", "move it to 8"
    (Get-Timers).Clear(); $keep = $script:now; $script:now = [DateTime]'2026-12-28 21:00'; $script:sound = [pscustomobject]@{ Level = 40; Mute = $false }
    function A($h, $m = 0, $kind = 'alarm', $label = '', $more = @{}) { $x = @{ do = 'start'; kind = $kind; label = $label; h = $h; m = $m; half = ''; day = '' }; foreach ($k in $more.Keys) { $x[$k] = $more[$k] }; [void](Invoke-Timer ([pscustomobject]$x)) }
    function By($do, $kind, $h, $half = '', $to = $null, $more = @{}) { $x = @{ do = $do; kind = $kind; label = ''; all = $false }; if ($h) { $x.which = [pscustomobject]@{ h = $h; m = 0; half = $half; day = '' } }; if ($to) { $x.to = [pscustomobject]$to }; foreach ($k in $more.Keys) { $x[$k] = $more[$k] }; Invoke-Timer ([pscustomobject]$x) }
    function Rest { @((Get-Timers) | ForEach-Object { "$($_.Kind) $(([DateTime][long]$_.Due).ToString('dd HH:mm'))" }) -join ', ' }
    A 7; A 9
    Check 'the 7 am alarm, not the other' "$((By cancel alarm 7).Message) $(Rest)" 'The alarm tomorrow at 7:00 AM is cancelled. alarm 29 09:00'
    Check 'one that is not there' "$((By cancel alarm 5).Message) $(Rest)" 'I have no alarm like that. Say "what reminders do I have" to hear all of them. alarm 29 09:00'
    Check 'to 10: in the morning again' "$((By move alarm 9 either @{ h = 10; m = 0; half = 'either'; day = '' }).Message) $(Rest)" 'The alarm is tomorrow at 10:00 AM now. alarm 29 10:00'
    Check 'ten minutes earlier' "$((By move alarm $null '' $null @{ seconds = -600 }).Ok) $(Rest)" 'True alarm 29 09:50'
    Check 'to Friday' "$((By move alarm $null '' @{ day = 'friday' }).Ok) $(Rest)" 'True alarm 01 09:50'
    Check 'not into the past' "$((By move alarm $null '' $null @{ seconds = -864000 }).Ok) $(Rest)" 'False alarm 01 09:50'
    A 22; Check 'two of them: asked' "$((By move alarm $null '' $null @{ seconds = 60 }).Ok) $(@(Get-Timers).Count)" 'False 1'
    Check 'both stay' (Rest) 'alarm 01 09:50, alarm 28 22:00'
    (Get-Timers).Clear(); A 8 0 'alarm' '' @{ every = 'weekdays' }
    Check 'a repeating one stays repeating' "$((By move alarm 8 either @{ h = 7; m = 30; half = 'either'; day = '' }).Message) $(Rest)" 'The alarm comes on weekdays now, next tomorrow at 7:30 AM. alarm 29 07:30'
    Check 'and is ended by its time' "$((Invoke-Timer ([pscustomobject]@{ do = 'cancel'; kind = 'alarm'; label = ''; which = [pscustomobject]@{ h = 7; m = 30; half = 'either'; day = '' } })).Message) $(@((Get-Timers)).Count)" 'The alarm on weekdays is cancelled. It does not come again. 0'
    [void](T start @{ seconds = 600 }); [void](T start @{ seconds = 1200 })
    Check 'the 10 minute timer' "$((By cancel timer $null '' $null @{ which = [pscustomobject]@{ length = 600 } }).Message) $(Rest)" 'The timer is cancelled. timer 28 21:20'
    Check '5 minutes longer' "$((By move timer $null '' $null @{ seconds = 300 }).Message) $(Rest)" 'The timer rings in 25 minutes now. timer 28 21:25'
    $script:rang = $null; Check 'nothing to move' (By move reminder $null '' $null @{ seconds = 300 }).Message 'No reminder is set.'
    (Get-Timers).Clear(); A 22 0 'reminder' 'take the medicine'; A 23 0 'reminder' 'call home'
    Check 'by its word' "$((By move reminder $null '' @{ h = 9; m = 0; half = 'either'; day = '' } @{ label = 'medicine' }).Ok) $(Rest)" 'True reminder 29 09:00, reminder 28 23:00'
    Check 'by its word, later' "$((By move reminder $null '' @{ h = 11; m = 30; half = 'either'; day = '' } @{ label = 'medicine' }).Ok) $(Rest)" 'True reminder 29 11:30, reminder 28 23:00'
    $script:timers = $null; Check 'after a restart' (Rest) 'reminder 29 11:30, reminder 28 23:00'

    # The time in other places
    $at = [DateTimeOffset]::Parse('2026-12-28T15:00:00+05:30', [Globalization.CultureInfo]::InvariantCulture)
    function World($zone, $place, $when = $at) { Get-WorldTime $zone $place $when }
    Check 'London in winter' (World 'GMT Standard Time' 'London') 'In London it is 9:30 AM, 5 hours and 30 minutes behind you.'
    Check 'London in summer' (World 'GMT Standard Time' 'London' $at.AddMonths(6)) 'In London it is 10:30 AM, 4 hours and 30 minutes behind you.'
    Check 'Tokyo' (World 'Tokyo Standard Time' 'Tokyo') 'In Tokyo it is 6:30 PM, 3 hours and 30 minutes ahead of you.'
    Check 'another day' (World 'Eastern Standard Time' 'New York' $at.AddHours(-8)) 'In New York it is 8:30 PM yesterday, 10 hours and 30 minutes behind you.'
    Check 'the same time' (World 'India Standard Time' 'Pune') 'In Pune it is 3:00 PM.'
    Check 'a zone that Windows does not know' (World 'No Such Time' 'Atlantis') 'I do not know the time in Atlantis.'

    # While it rings, "turn off the 7 am alarm" is only for this time
    function Ring($every) { (Get-Timers).Clear(); $script:ringing = $null; $script:rang = $null; $script:now = [DateTime]'2026-12-28 21:00'; A 7 0 'alarm' '' @{ every = $every }; $script:now = [DateTime]'2026-12-29 07:00:01'; Step-Timers; if (-not $script:ringing) { throw 'it does not ring' } }
    Ring ''; Check 'once: off' "$((By cancel alarm 7 either).Message) $([bool]$script:ringing) $(Rest)" 'The alarm is off. False '
    Ring 'daily'; Check 'daily: off for today, and tomorrow stays' "$((By cancel alarm 7 either).Say) $([bool]$script:ringing) $(Rest)" 'The alarm is off. It rings again tomorrow at 7:00 AM. To end it for good, say "cancel the daily alarm". False alarm 30 07:00'
    Ring 'daily'; Check 'another word for it' "$((By cancel reminder 7 either).Ok) $([bool]$script:ringing) $(Rest)" 'True False alarm 30 07:00'
    Ring 'daily'; Check '5 minutes more: only today' "$((By move alarm $null '' $null @{ seconds = 300 }).Message) $([bool]$script:ringing) $(Rest)" 'It rings again in 5 minutes. False alarm 30 07:00, alarm 29 07:05'
    Ring ''; Check 'once, 5 minutes more' "$((By move alarm 7 either $null @{ seconds = 300 }).Ok) $(Rest)" 'True alarm 29 07:05'
    Ring 'daily'; Check 'to 8 while it rings: only today' "$((By move alarm $null '' @{ h = 8; m = 0; half = 'either'; day = '' }).Message) $([bool]$script:ringing) $(Rest)" 'It rings again today at 8:00 AM. False alarm 30 07:00, alarm 29 08:00'
    Ring 'daily'; [void](Stop-Ringing); Check 'it rang just now: later, only today' "$((By move alarm $null '' $null @{ seconds = 600 }).Ok) $(Rest)" 'True alarm 30 07:00, alarm 29 07:10'
    Ring 'daily'; A 9; Check 'another one is not touched' "$((By cancel alarm 9 either).Message) $([bool]$script:ringing) $(Rest)" 'The alarm today at 9:00 AM is cancelled. True alarm 30 07:00'
    [void](Stop-Ringing); $script:rang = $null
    $day = @{ which = [pscustomobject]@{ day = 'tomorrow'; part = '' } }
    Check "tomorrow's alarm is left out, the others stay" "$((By cancel alarm $null '' $null $day).Message) $(Rest)" 'The alarm tomorrow at 7:00 AM is left out. It comes again on Thursday at 7:00 AM. alarm 31 07:00'
    (Get-Timers).Clear(); A 7 0 'alarm' '' @{ every = 'daily' }
    Check "tomorrow's alarm at 8, the others stay" "$((By move alarm $null '' @{ h = 8; m = 0; half = 'either'; day = '' } $day).Message) $(Rest)" 'Only this time: the alarm is tomorrow at 8:00 AM. After that it comes every day as before. alarm 31 07:00, alarm 30 08:00'
    (Get-Timers).Clear(); Save-Timers; $script:now = $keep

    # Settings
    Check 'the voice is on at first' (Get-Setting 'speak' $true) 'True'
    $script:did = @(); [void](Set-AssistantSetting 'speak' $false); $script:settings = $null
    Check 'off, also after a restart' "$(Get-Setting 'speak' $true) $($script:did -join '|')" 'False hush'
    [void](Set-AssistantSetting 'speak' $true); Check 'on again' (Get-Setting 'speak' $false) 'True'
    Check 'strict privacy is off at first' (Get-Setting 'strict' $false) 'False'
    [void](Set-AssistantSetting 'strict' $true); $script:settings = $null; Check 'strict privacy, also after a restart' (Get-Setting 'strict' $false) 'True'
    [void](Set-AssistantSetting 'strict' $false); Check 'strict privacy off again' (Get-Setting 'strict' $true) 'False'
    Check 'an unknown setting' (Set-AssistantSetting 'x' 1).Ok 'False'
    [IO.File]::WriteAllText("$script:helperHome\settings.json", '{ broken'); $script:settings = $null; Check 'a broken file is no disaster' (Get-Setting 'speak' $true) 'True'
    $script:startupFolder = $script:helperHome; $script:startFile = "$script:helperHome\Start Jupiter.cmd"; [IO.File]::WriteAllText($script:startFile, '')
    $lnk = "$script:helperHome\Jupiter.lnk"
    [void](Set-AssistantSetting 'autostart' $true); Check 'starts with Windows' "$(Test-Path $lnk) $((New-Object -ComObject WScript.Shell).CreateShortcut($lnk).TargetPath -like '*Start Jupiter.cmd')" 'True True'
    [void](Set-AssistantSetting 'autostart' $false); [void](Set-AssistantSetting 'autostart' $false); Check 'and not any more' "$(Test-Path $lnk) $(Test-Path $script:startFile)" 'False True'
    [void](Set-AssistantSetting 'follow' $false); Check 'always the name' "$(Get-Setting 'follow' $true)" 'False'

    # Notes
    function N($do, $more = @{}) { Invoke-Note ([pscustomobject](@{ do = $do } + $more)) }
    Check 'an empty list' (N show).Message 'Your list is empty.'
    $r = N add @{ items = @('milk', 'eggs'); }; Check 'two things' "$($r.Message) $($r.LogAs)" 'On your list now: milk; eggs. 2 added to the list (words not saved)'
    [void](N add @{ items = @('call the bank') }); [void](N add @{ items = @("$([char]0x926)$([char]0x942)$([char]0x927)") })
    Check 'the list aloud, but not in the log' "$((N show).Say.Substring(0, 45)) $((N show).LogAs)" '4 things on your list. milk. eggs. call the b the list: 4 things (words not saved)'
    Check 'Hindi stays' (@(Get-Notes)[3].Length) '3'
    Check 'take one off, said a little differently' (N remove @{ what = 'the Milk' }).Message 'Removed from your list: milk.'
    Check 'by one word' (N remove @{ what = 'bank' }).Message 'Removed from your list: call the bank.'
    Check 'not there' (N remove @{ what = 'bread' }).Ok 'False'
    [void](N add @{ items = @('red pen', 'blue pen') }); Check 'which one' (N remove @{ what = 'pen' }).Ok 'False'
    [void](N clear); Check 'cleared' "$(@(Get-Notes).Count)" '0'
    [void](N restore); Check 'and back' ((Get-Notes) -join ',') "eggs,$([char]0x926)$([char]0x942)$([char]0x927),red pen,blue pen"
    Check 'no passwords' (N secret).Ok 'False'

    # Files
    function Start-FileProgram($Path) { $script:did += "open $(Split-Path $Path -Leaf)" }
    function Show-InExplorer($Path) { $script:did += "show $(Split-Path $Path -Leaf)" }
    $files = "$script:helperHome\files"; [void](mkdir "$files\College\node_modules"); [void](mkdir "$files\Goa photos")
    foreach ($n in 'Resume.pdf', 'resume_old.docx', 'College\physics notes.pdf', 'College\node_modules\resume.pdf', 'setup resume tool.exe', 'budget2026.xlsx', 'trip.jpg', 'run me.bat', 'link.lnk', 'half.pdf.crdownload') { [IO.File]::WriteAllText("$files\$n", 'x') }
    function Get-SearchFolders { $files }
    function Get-KnownFolder($Name) { $script:known = $Name; $files }
    function F($name, $kind = '', $open = $true) { $script:did = @(); $r = Invoke-File ([pscustomobject]@{ do = 'find'; name = $name; kind = $kind; open = $open }); "$(($script:did | Where-Object { $_ -ne 'box' }) -join '|') $(if ($r.Ok) { 'ok' } else { 'NO' })" }
    Check 'a file by its name' (F 'resume') 'open Resume.pdf ok'
    Check 'only find it' (F 'resume' '' $false) 'show Resume.pdf ok'
    Check 'words in it, deeper' (F 'physics notes' 'pdf') 'open physics notes.pdf ok'
    Check 'a number that is written together' (F 'budget 2026') 'open budget2026.xlsx ok'
    Check 'a program is only shown' (F 'setup resume tool') 'show setup resume tool.exe ok'
    Check 'a script too' (F 'run me') 'show run me.bat ok'
    Check 'a shortcut too' (F 'link') 'show link.lnk ok'
    Check 'a picture too' (F 'trip') 'show trip.jpg ok'
    Check 'a folder' (F 'goa' 'folder') 'show Goa photos ok'
    Check 'not there' (F 'passport') ' NO'
    Check 'the kind counts' (F 'budget' 'pdf') ' NO'
    [IO.File]::WriteAllText("$files\College\resume.pdf", 'x'); Check 'two with that name: which one?' (F 'resume') ' ok'
    $script:did = @(); $r = Open-FileNumber 2; Check 'the second one' "$($script:did -join '|') $($r.LogAs)" 'open Resume.pdf opened a file (name not saved)'
    Check 'only once' "$(Open-FileNumber 1)" ''
    [void](F 'resume'); $script:now = $script:now.AddSeconds(100); Check 'not a long time after' "$(Open-FileNumber 1)" ''
    function L($kind) { $script:did = @(); [void](Invoke-File ([pscustomobject]@{ do = 'latest'; kind = $kind })); "$script:known $($script:did -join '|')" }
    Get-ChildItem $files -File | ForEach-Object { $_.CreationTime = $_.LastWriteTime = [DateTime]'2026-01-01' }; (Get-Item "$files\resume_old.docx").CreationTime = '2026-02-01'; (Get-Item "$files\half.pdf.crdownload").CreationTime = '2026-03-01'
    Check 'the newest download, not one that is still coming' (L '') 'Downloads open resume_old.docx'
    Check 'the newest PDF' (L 'pdf') 'Downloads open Resume.pdf'
    Check 'screenshots have a folder of their own' (L 'screenshot') 'Screenshots open resume_old.docx'
    foreach ($x in @('cam.jpg', '2026-04-01'), @('cam.mp4', '2026-05-01')) { [IO.File]::WriteAllText("$files\$($x[0])", 'x'); $f = Get-Item "$files\$($x[0])"; $f.CreationTime = $f.LastWriteTime = $x[1] }
    Check 'the last photo, not the film after it' ((L 'photo') -replace ' (open|show) ', ' ') 'Camera Roll cam.jpg'
    Check 'the last film of the camera' (L 'recording') 'Camera Roll open cam.mp4'
    Remove-Item "$files\cam.jpg", "$files\cam.mp4"
    Check 'nothing was changed' "$(@(Get-ChildItem $files -Recurse -File).Count)" '11'

    # Weather
    $script:asked = @()
    function Get-WebJson($a) {
        $script:asked += $a
        if ($script:offline) { throw 'no internet' }
        if ($a -match 'geocoding') { if ($a -match 'Nowhere') { return '{}' | ConvertFrom-Json }; return '{"results":[{"name":"Pune","latitude":18.51957,"longitude":73.85535,"country":"India","admin1":"Maharashtra"}]}' | ConvertFrom-Json }
        '{"current":{"temperature_2m":24.6,"precipitation":0.0,"weather_code":1},"daily":{"time":["2026-12-28","2026-12-29","2026-12-30","2026-12-31","2027-01-01","2027-01-02","2027-01-03","2027-01-04"],"temperature_2m_max":[29.4,30,31,32,33,34,35,36],"temperature_2m_min":[13.5,14,15,16,17,18,19,20],"precipitation_probability_max":[5,40,80,0,null,0,0,0],"weather_code":[0,61,95,3,45,0,0,0]}}' | ConvertFrom-Json
    }
    function W($do = 'show', $day = '', $city = '') { (Invoke-Weather ([pscustomobject]@{ do = $do; day = $day; city = $city })).Message -replace '  \(Open.*' }
    Check 'it asks for the city' ((W) -match '^For which city') 'True'
    Check 'the city' (W 'city' '' 'Pune') 'Your city is Pune, Maharashtra, India. If that is wrong, say it with the country.'
    Check 'now' (W) 'In Pune it is 25 degrees now, mostly clear. Today: 14 to 29 degrees, 5 percent chance of rain.'
    $n = $script:asked.Count; Check 'tomorrow, without asking again' "$(W 'rain' 'tomorrow') $($script:asked.Count - $n)" 'Perhaps. The chance of rain in Pune tomorrow is 40 percent. 0'
    Check 'a day' (W 'rain' 'wednesday') 'Yes, probably. The chance of rain in Pune on Wednesday is 80 percent.'
    Check 'no number' (W 'rain' 'friday') 'I do not know the chance of rain. The forecast for Pune on Friday is: foggy.'
    Check 'an unknown place' (W 'show' '' 'Nowhere') 'I do not know a city with that name.'
    Check 'only a place goes out' "$(@($script:asked | Where-Object { $_ -notmatch '^https://(geocoding-)?api\.open-meteo\.com/v1/(search|forecast)\?' }).Count) $($script:asked[-2] -match 'latitude=18.52&longitude=73.86&')" '0 True'
    $script:offline = $true; $script:weather = @{}; Check 'no internet' (W) 'I could not get the weather. Is the internet working?'

    # Routines
    function Start-Notepad($Path) { $script:did += "notepad $(Split-Path $Path -Leaf)" }
    $script:did = @(); Open-RoutineFile; Check 'the file for routines' "$($script:did -join '|') $((Get-Content "$script:helperHome\my-routines.txt" | Where-Object { $_ -and $_ -notmatch '^#' }).Count)" 'notepad my-routines.txt 0'

    # The stopwatch
    function Watch($do) { $r = Invoke-Timer ([pscustomobject]@{ do = "watch $do"; kind = 'stopwatch' }); $r.Message }
    Check 'no stopwatch' (Watch left) 'No stopwatch runs. Say "Jupiter, start the stopwatch".'
    Check 'it starts' (Watch start) 'The stopwatch runs.'
    $script:now = $script:now.AddSeconds(75); Check 'after 75 seconds' (Watch left) '1 minute and 15 seconds.'
    Check 'twice is once' (Watch start) 'The stopwatch runs already: 1 minute and 15 seconds.'
    Check 'stop' (Watch stop) 'Stopped at 1 minute and 15 seconds.'
    $script:now = $script:now.AddSeconds(100); Check 'it stands still' (Watch left) '1 minute and 15 seconds, and it stands still.'
    [void](Watch start); $script:now = $script:now.AddSeconds(5); Check 'it goes on' (Watch left) '1 minute and 20 seconds.'
    Check 'reset' "$(Watch reset) $(Watch left)" 'The stopwatch begins again at zero. less than a second.'
    # The voice
    $VOICES = 'heart', 'bella', 'george'; $script:there = $true; $script:ended = 0
    function Test-HumanVoice { $script:there }; function Stop-HumanVoice { $script:ended++ }
    function Get-Pace { $p = Get-Setting 'pace' 1.1; if ($p -is [bool] -or -not ($p -as [double])) { return 1.1 }; [math]::Min(1.5, [math]::Max(0.8, [double]$p)) }
    function Get-SaidNames { $n = [string](Get-Setting 'name' ''); $h = [string](Get-Setting 'hindiname' ''); if ($n -and $h) { @{ $n = $h } } else { @{} } }
    function Get-HumanVoice { $v = [string](Get-Setting 'voice' ''); if ($v -in $VOICES) { $v } }
    function Voice($v) { (Set-AssistantSetting 'voice' $v).Say }
    Check 'which voices' (Voice list) 'I can speak as Heart, Bella or George.'
    Check 'asking changes nothing' "$(Get-HumanVoice)" ''
    Check 'a new voice says hello' "$(Voice bella) $(Get-HumanVoice)" 'Hello, I am Bella. This is how I sound now. bella'
    Check 'the next one, and round again' "$([void](Voice next); Get-HumanVoice) $([void](Voice next); Get-HumanVoice)" 'george heart'
    Check 'the old voice' "$(Voice windows) $(Get-HumanVoice) $script:ended" 'This is my old voice.  1'
    Check 'a voice it does not have' "$((Set-AssistantSetting 'voice' 'zebra').Ok)" 'False'
    $script:there = $false; Check 'not installed: it stays as it is' "$(Voice heart) $(Get-HumanVoice)" 'The human voices are not installed. '
    # The name and the briefing
    Check 'my name is' (Set-AssistantSetting 'name' 'Rahul').Say 'I will call you Rahul.'
    $hindi = -join [char[]](0x930, 0x93E, 0x939, 0x941, 0x932)
    Check 'a name in Hindi letters: how it is said' "$((Set-AssistantSetting 'name' "Rahul/$hindi").Say) $((Get-SaidNames)['Rahul'] -eq $hindi)" 'I will call you Rahul. True'
    Check 'the same name again keeps the sound, another one does not' "$([void](Set-AssistantSetting 'name' 'Rahul'); (Get-SaidNames).Count) $([void](Set-AssistantSetting 'name' 'Priya'); (Get-SaidNames).Count)" '1 0'
    [void](Set-AssistantSetting 'name' 'Rahul')
    Check 'speak faster, slower, and never too much' "$([void](Set-AssistantSetting 'pace' 'faster'); Get-Pace) $([void](Set-AssistantSetting 'pace' 'slower'); Get-Pace) $(1..9 | ForEach-Object { [void](Set-AssistantSetting 'pace' 'faster') }; Get-Pace) $((Set-AssistantSetting 'pace' 'faster').Say) $([void](Set-AssistantSetting 'pace' 'normal'); Get-Pace)" '1.2 1.1 1.5 This is as fast as I can speak. 1.1'
    Check 'call me sir: the name stays' "$((Set-AssistantSetting 'title' 'sir').Say) $(Get-Setting 'title' '') $(Get-Setting 'name' '')" 'Okay, sir. sir Rahul'
    Check 'call me by my name' "$((Set-AssistantSetting 'title' 'off').Say)$(Get-Setting 'title' '')" 'I use your name again.'
    Check 'signs are not part of a name' (Set-AssistantSetting 'name' '"$(x)"').Say 'I will call you x.'
    [void](Set-AssistantSetting 'name' 'Rahul'); $script:timers = $null; Remove-Item "$script:helperHome\timers.json" -ErrorAction SilentlyContinue; Set-Notes @()
    $old = $script:now; $script:now = [DateTime]'2026-12-28 08:05'; $script:city = Get-Setting 'city' $null; $script:settings.Remove('city'); function Get-Battery { [pscustomobject]@{ BatteryStatus = 2; EstimatedChargeRemaining = 20 } }
    Check 'good morning' (Get-Briefing).Say 'Good morning, Rahul. It is 8:05 AM on Monday, 28 December.'
    Set-Notes 'milk', 'eggs'; [void](Reminder 'call home' @{ h = 18; m = 0; half = ''; day = '' }); function Get-Battery { [pscustomobject]@{ BatteryStatus = 1; EstimatedChargeRemaining = 20 } }
    $r = Get-Briefing; Check 'with a reminder, a list and an empty battery' $r.Say 'Good morning, Rahul. It is 8:05 AM on Monday, 28 December. 1 thing today: reminder (call home) at 6:00 PM. 2 things on your list. The battery is at 20 percent: please plug in the charger.'
    Check 'long, and not in the log' "$($r.Long) $($r.LogAs)" 'True the briefing (words not saved)'
    [void](Reminder 'buy milk' @{ h = 19; m = 30; half = ''; day = '' }); Check 'with two reminders' ((Get-Briefing).Say -match '2 things today: reminder \(call home\) at 6:00 PM, reminder \(buy milk\) at 7:30 PM\.') 'True'
    $script:now = [DateTime]'2026-12-28 19:00'; Check 'in the evening' ((Get-Briefing).Say -match '^Good evening') 'True'; $script:now = $old
    (Get-Timers).Clear(); Save-Timers; Set-Notes @()
    # What was noted earlier
    Set-Notes 'milk', 'the bike is parked at gate 3', 'Bikes need oil', 'passport is in the blue bag'
    function About($what) { Invoke-Note ([pscustomobject]@{ do = 'about'; what = $what }) }
    Check 'what did I tell you about the bike' (About 'bike').Say 'You told me: the bike is parked at gate 3. Bikes need oil.'
    Check 'where did I keep my passport' (About 'passport').Say 'You told me: passport is in the blue bag.'
    Check 'the log does not have it' (About 'passport').LogAs '1 lines found (words not saved)'
    Check 'nothing about that' (About 'car').Say 'You have not told me anything about that.'
    $r = About 'c++ (x'; Check 'signs are only signs' $r.Ok 'False'
    Set-Notes @()

    # Teaching by voice
    function Learn($do, $name = '', $text = '') { Invoke-Learn ([pscustomobject]@{ do = $do; name = $name; text = $text }) }
    function Taught { @(Get-RoutineLines | Where-Object { Read-RoutineLine $_ }) -join '|' }
    Remove-Item "$script:helperHome\my-routines.txt"
    Check 'nothing taught yet' (Learn show).Say 'You have not taught me anything yet.'
    $r = Learn add 'movie time' 'open Hotstar, volume 60'
    Check 'it learns' "$($r.Message) $($r.Say)" 'Learned. When you say "movie time", I do this: open Hotstar, volume 60. I have learned that.'
    Check 'the log does not have the words' $r.LogAs 'add learned (words not saved)'
    [void](Learn alias 'hot shot' 'Hotstar'); Check 'both are in the file, after the comments' "$(Taught) $((Get-RoutineLines)[0][0])" 'movie time: open Hotstar, volume 60|hot shot = Hotstar #'
    Check 'the same name again changes it' "$((Learn add 'Movie-time' 'pause').Say) $(Taught)" 'I have changed that. hot shot = Hotstar|Movie-time: pause'
    Check 'what it learned' (Learn show).Say 'You taught me 2 things. hot shot. Movie-time.'
    Check 'forget one' "$((Learn forget 'movie time').Message) $(Taught)" 'Forgotten: Movie-time. hot shot = Hotstar'
    Check 'forget what it never knew' "$((Learn forget 'zebra').Ok)" 'False'
    Check 'forget everything' "$((Learn clear).Say) $(Taught)" 'I have forgotten everything you taught me. '
    Check 'the comments stay' "$(@(Get-RoutineLines | Where-Object { $_ -match '^#' }).Count)" '6'
    Check 'bring it back' "$((Learn restore).Message) $(Taught)" '1 back. I know 1 from you now. hot shot = Hotstar'
    Check 'signs of the file cannot be in a name' "$([void](Learn add 'a: b = c #d' 'mute')) $(Taught)" ' hot shot = Hotstar|a b c d: mute'
    Check 'nothing to do' "$((Learn add 'x y' '').Ok) $((Learn taken 'pause' 'mute').Ok) $((Learn step 'a' 'b').Ok) $((Learn secret).Ok) $(@(Get-RoutineLines | Where-Object { Read-RoutineLine $_ }).Count)" 'False False False False 2'

    $script:AssistantDryRun = $true; Check 'a dry run sets nothing' "$((T start @{ seconds = 600 }).Message) $((Get-Timers).Count)" 'Would do with the timer: start timer, today at 12:10 PM. 0'
} catch { "FAIL  $($_.Exception.Message) $($_.InvocationInfo.ScriptLineNumber)"; $script:bad++ }
finally { Remove-Item -Recurse -Force $script:helperHome }
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
