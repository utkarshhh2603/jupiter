# Tests for helper.ps1. The clock, the sound, the small window and the voice are made up, and the files are in a folder of their own.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'helper.ps1')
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

    # Settings
    Check 'the voice is on at first' (Get-Setting 'speak' $true) 'True'
    $script:did = @(); [void](Set-AssistantSetting 'speak' $false); $script:settings = $null
    Check 'off, also after a restart' "$(Get-Setting 'speak' $true) $($script:did -join '|')" 'False hush'
    [void](Set-AssistantSetting 'speak' $true); Check 'on again' (Get-Setting 'speak' $false) 'True'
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

    $script:AssistantDryRun = $true; Check 'a dry run sets nothing' "$((T start @{ seconds = 600 }).Message) $((Get-Timers).Count)" 'Would do with the timer: start timer, today at 12:10 PM. 0'
} catch { "FAIL  $($_.Exception.Message) $($_.InvocationInfo.ScriptLineNumber)"; $script:bad++ }
finally { Remove-Item -Recurse -Force $script:helperHome }
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
