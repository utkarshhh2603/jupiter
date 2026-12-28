# Timers, reminders, notes, files, the weather, routines, and the settings that are changed by voice. Loaded by assistant.ps1.
# Kept in %LOCALAPPDATA%\VoiceAssistant, not in OneDrive: settings.json, notes.txt, and timers.json with the words of a reminder until it rang.
# Those words, and the names of files, are never in the log, and never go to Gemini. Only the weather needs the internet.

$script:helperHome = Join-Path $env:LOCALAPPDATA 'VoiceAssistant'
function New-HelperResult([bool]$Ok, [string]$Message, [string]$Say, [string]$LogAs) { [pscustomobject]@{ Ok = $Ok; Message = $Message; Say = $Say; LogAs = $LogAs } }
function Get-HelperNow { [DateTime]::Now }

function Read-HelperFile([string]$Name) {
    $f = Join-Path $script:helperHome $Name
    if (Test-Path -LiteralPath $f) { try { $d = [IO.File]::ReadAllText($f, [Text.Encoding]::UTF8) | ConvertFrom-Json; $d } catch { } }   # by way of $d: otherwise a list comes out as one thing
}
# Written next to it first, so that a crash never leaves half a file.
function Write-HelperFile([string]$Name, $Data) {
    if ($script:AssistantDryRun) { return }
    [void](New-Item -ItemType Directory -Force $script:helperHome)
    $f = Join-Path $script:helperHome $Name
    [IO.File]::WriteAllText("$f.new", (ConvertTo-Json -InputObject $Data -Depth 5), (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath "$f.new" $f -Force
}

# ---- Settings ----
$script:settings = $null
function Get-Setting([string]$Name, $Default) {
    if ($null -eq $script:settings) {
        $script:settings = @{}
        $s = Read-HelperFile 'settings.json'
        if ($s) { foreach ($p in $s.PSObject.Properties) { $script:settings[$p.Name] = $p.Value } }
    }
    if ($script:settings.ContainsKey($Name)) { $script:settings[$Name] } else { $Default }
}
function Set-Setting([string]$Name, $Value) { [void](Get-Setting $Name); $script:settings[$Name] = $Value; Write-HelperFile 'settings.json' $script:settings }
function Set-AssistantSetting([string]$What, $Value) {
    if ($script:AssistantDryRun) { return New-HelperResult $true "Would change the setting: $What $Value." }
    switch ($What) {
        'speak' {
            if (-not $Value) { Stop-Speaking }
            Set-Setting 'speak' ([bool]$Value)
            if ($Value) { New-HelperResult $true 'I say answers aloud again.' 'I say answers aloud again.' }
            else { New-HelperResult $true 'I only show answers now. To hear them again, say "Jupiter, speak again".' }
        }
        'follow' {
            Set-Setting 'follow' ([bool]$Value)
            if ($Value) { New-HelperResult $true 'For 8 seconds after a command, simple things such as "pause" or "louder" need no name.' 'Simple things need no name for 8 seconds.' }
            else { New-HelperResult $true 'I always wait for my name now. To change it back: "Jupiter, you don''t need your name".' 'I always wait for my name now.' }
        }
        'autostart' {
            Set-StartWithWindows ([bool]$Value)
            if ($Value) { New-HelperResult $true 'I start with Windows now, so the microphone is on when you sign in. To stop that: "Jupiter, don''t start with Windows".' 'I start with Windows now.' }
            else { New-HelperResult $true 'I do not start with Windows any more. Start me with "Start Jupiter".' 'I do not start with Windows any more.' }
        }
        'strict' {
            Set-Setting 'strict' ([bool]$Value)
            if ($Value) { New-HelperResult $true 'Strict privacy is on: only clear questions and orders go to Google''s AI. I will say more often that I kept something here. To change it back: "Jupiter, strict privacy off".' 'Strict privacy is on.' }
            else { New-HelperResult $true 'Strict privacy is off: unclear sentences can go to Google''s AI again, but not what I recognise as private.' 'Strict privacy is off.' }
        }
        'dot' {
            Set-Setting 'dot' ([bool]$Value)
            if ('Assistant.Dot' -as [type]) { [Assistant.Dot]::Visible = [bool]$Value }
            if ($Value) { New-HelperResult $true 'The dot: grey ready, blue hearing, yellow thinking, green working, red no sound from the microphone.' 'The dot is back.' }
            else { New-HelperResult $true 'The dot is hidden. To see it again: "Jupiter, show the dot".' }
        }
        'voice' {
            $title = { param($v) $v.Substring(0, 1).ToUpper() + $v.Substring(1) }
            $now = Get-HumanVoice
            $all = "$(@($VOICES | Select-Object -SkipLast 1 | ForEach-Object { & $title $_ }) -join ', ') or $(& $title $VOICES[-1])"
            if ($Value -eq 'next') { $Value = $VOICES[([array]::IndexOf($VOICES, [string]$now) + 1) % $VOICES.Count] }
            if ($Value -eq 'list') { return New-HelperResult $true "I can speak as $all. Say, for example: `"Jupiter, change your voice to Heart`". For the old one: `"Jupiter, use your old voice`"." "I can speak as $all." }
            if ($Value -eq 'windows') { Set-Setting 'voice' ''; Stop-HumanVoice; return New-HelperResult $true 'This is my old voice.' 'This is my old voice.' }
            if ($Value -notin $VOICES) { return New-HelperResult $false "I do not have that voice. I can speak as $all." }
            if (-not (Test-HumanVoice)) { return New-HelperResult $false 'The human voices are not installed. Run setup.ps1 once more.' 'The human voices are not installed.' }
            $script:humanBroken = $false; Set-Setting 'voice' ([string]$Value)
            return New-HelperResult $true "My voice is $(& $title $Value) now. To change it: `"Jupiter, next voice`", or `"use your old voice`"." "Hello, I am $(& $title $Value). This is how I sound now."
        }
        'name' {
            $both = ([string]$Value) -split '/'   # "Rahul/" with the same in Hindi letters: written like the first, said like the second
            $hindi = if ($both.Count -eq 2) { ($both[1] -replace '[^\u0900-\u097F ]', '').Trim() } else { '' }
            $name = ($both[0] -replace '[^\w\u0900-\u097F .-]', '').Trim()
            if (-not $name) { return New-HelperResult $false 'I did not get your name. Please say it again.' }
            if ($hindi -or $name -ne (Get-Setting 'name' '')) { Set-Setting 'hindiname' $hindi }   # another name: the old sound goes
            Set-Setting 'name' $name
            New-HelperResult $true "I will call you $name." "I will call you $name." 'the name is set (not saved here)'
        }
        'pace' {
            $was = Get-Pace
            $pace = switch ([string]$Value) { 'faster' { $was + 0.1 } 'slower' { $was - 0.1 } default { 1.1 } }
            $pace = [math]::Round([math]::Min(1.5, [math]::Max(0.8, $pace)), 2)
            Set-Setting 'pace' $pace
            if ($pace -eq $was -and $Value -ne 'normal') { return New-HelperResult $true "This is as $(if ($Value -eq 'faster') { 'fast' } else { 'slow' }) as I can speak." "This is as $(if ($Value -eq 'faster') { 'fast' } else { 'slow' }) as I can speak." }
            New-HelperResult $true 'I speak like this now. To change it: "Jupiter, speak faster", "speak slower" or "speak at normal speed".' 'I speak like this now.'
        }
        'title' {   # how to speak to the person; their name stays
            $title = [string]$Value
            if ($title -eq 'off') { Set-Setting 'title' ''; return New-HelperResult $true 'I use your name again.' 'I use your name again.' }
            if ($title -notmatch '^[a-z]{2,10}$') { return New-HelperResult $false 'I did not get that. Please say it again.' }
            Set-Setting 'title' $title
            New-HelperResult $true "I will call you $title. To change it back: `"Jupiter, call me by my name`"." "Okay, $title."
        }
        default { New-HelperResult $false 'I do not know that setting.' }
    }
}

# One shortcut in the Startup folder of this person, as if made by hand. No registry, no admin rights.
$script:startupFolder = [Environment]::GetFolderPath('Startup')
$script:startFile = Join-Path $PSScriptRoot 'Start Jupiter.cmd'
function Set-StartWithWindows([bool]$On) {
    $f = Join-Path $script:startupFolder 'Jupiter.lnk'
    if (-not $On) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f }; return }
    $l = (New-Object -ComObject WScript.Shell).CreateShortcut($f)
    $l.TargetPath = $script:startFile; $l.WorkingDirectory = Split-Path $script:startFile; $l.WindowStyle = 7; $l.Description = 'Starts Jupiter when you sign in'   # 7: as a button in the taskbar
    $l.Save()
}

# ---- Timers, alarms, reminders ----
$script:timers = $null       # Kind, Label, Due (ticks of local time), Set, Every (daily, weekdays, weekends, or "Monday,Thursday"), EverySeconds, Steps (of kind "action": what to do then, as JSON)
$script:ringing = $null      # Item, Since, Next (when the sound is played again), Box, Seconds
$script:rang = $null         # the last one that rang, for "snooze"
$LATE = 90                   # seconds: later than this it was missed, because the laptop slept or Jupiter was closed
$TOO_LATE = 600              # seconds: a plan ("pause at 9") is not done any more after that
$RING = @{ timer = 40; alarm = 120; reminder = 0 }

function Get-Timers {
    if ($null -eq $script:timers) {
        $script:timers = New-Object System.Collections.ArrayList
        foreach ($t in @(Read-HelperFile 'timers.json')) { if ($t.Due) { [void]$script:timers.Add([pscustomobject]@{ Kind = [string]$t.Kind; Label = [string]$t.Label; Due = [long]$t.Due; Set = [long]$t.Set; Every = [string]$t.Every; EverySeconds = [int]$t.EverySeconds; Steps = [string]$t.Steps }) } }
    }
    , $script:timers
}
function Save-Timers { Write-HelperFile 'timers.json' @($script:timers.ToArray()) }

# When it is due: a time from now, or a time of the day. Nothing when that time is over.
function Get-DueTime($Cmd, [DateTime]$Now) {
    if ($Cmd.seconds) { return $Now.AddSeconds([double]$Cmd.seconds) }
    $day = [string]$Cmd.day
    $hours = if ($Cmd.half -eq 'either') { ([int]$Cmd.h % 12), ([int]$Cmd.h % 12 + 12) } else { , [int]$Cmd.h }
    $at = { param($Date, $Hour) $Date.Date.AddHours($Hour).AddMinutes([int]$Cmd.m) }
    if ($day -in '', 'today') {
        foreach ($d in 0..$(if ($day) { 0 } else { 1 })) {
            foreach ($h in $hours) {
                $t = & $at $Now.AddDays($d) $h
                if ($t -le $Now) { continue }
                # "Remind me at 3", said in the evening: not in the middle of the night, unless that is soon.
                if ($Cmd.half -eq 'either' -and $Cmd.kind -eq 'reminder' -and $h -lt 6 -and ($t - $Now).TotalHours -gt 3) { continue }
                return $t
            }
        }
        return
    }
    # On another day "at 6" is the morning for an alarm. For a reminder: 7 to 11 in the morning, 12 to 6 later.
    $h = if (@($hours).Count -eq 1) { $hours[0] } elseif ($Cmd.kind -eq 'alarm') { $hours[0] } elseif ($hours[0] -ge 7) { $hours[0] } else { $hours[1] }
    if ($day -eq 'tomorrow') { return & $at $Now.AddDays(1) $h }
    foreach ($d in 0..7) { $t = & $at $Now.AddDays($d) $h; if ("$($t.DayOfWeek)" -eq $day -and $t -gt $Now) { return $t } }
}
# Again and again. The next time is counted from the last one, so 7 in the morning stays 7 in the morning.
function Test-OnDay([string]$Every, [DateTime]$Day) {
    $d = "$($Day.DayOfWeek)"
    switch ($Every) { 'daily' { $true } 'weekdays' { $d -notin 'Saturday', 'Sunday' } 'weekends' { $d -in 'Saturday', 'Sunday' } default { $d -in ($Every -split ',') } }
}
function Get-NextDue($Item, [DateTime]$Now) {
    $due = [DateTime][long]$Item.Due
    if ($Item.EverySeconds) { return $due.AddSeconds($Item.EverySeconds * [math]::Max(1, [math]::Floor(($Now - $due).TotalSeconds / $Item.EverySeconds) + 1)) }
    $next = $due.AddDays([math]::Max(1, [math]::Floor(($Now - $due).TotalDays)))
    foreach ($i in 0..8) { if ($next -gt $Now -and (Test-OnDay $Item.Every $next)) { return $next }; $next = $next.AddDays(1) }
}
function Get-FirstDue($Cmd, [DateTime]$Now) {
    if ($Cmd.everySeconds) { return $Now.AddSeconds([double]$Cmd.everySeconds) }
    $c = $Cmd | Select-Object *; $c | Add-Member day 'tomorrow' -Force   # "at 7" is read as for another day, not as "the next 7 o'clock"
    $t = (Get-DueTime $c $Now).AddDays(-1)
    foreach ($i in 0..8) { if ($t -gt $Now -and (Test-OnDay ([string]$Cmd.every) $t)) { return $t }; $t = $t.AddDays(1) }
}
function Test-Repeats($Item) { [bool]($Item.Every -or $Item.EverySeconds) }
function Get-EveryText($Item) {
    if ($Item.EverySeconds) { return "every $((Get-SpanText $Item.EverySeconds) -replace '^1 (hour|minute)$', '$1')" }
    switch ([string]$Item.Every) { 'daily' { 'every day' } 'weekdays' { 'on weekdays' } 'weekends' { 'on weekends' } default { "every $($Item.Every -replace ',(?=[^,]*$)', ' and ' -replace ',', ', ')" } }
}
function Get-SpanText([double]$Seconds) {
    $s = [int][math]::Round($Seconds); $parts = @()
    foreach ($u in @(3600, 'hour'), @(60, 'minute'), @(1, 'second')) {
        $n = [int][math]::Floor($s / $u[0]); $s -= $n * $u[0]
        if ($n -and -not ($u[0] -eq 1 -and $Seconds -ge 600)) { $parts += "$n $($u[1])$(if ($n -ne 1) { 's' })" }
    }
    if ($parts) { $parts -join ' and ' } else { 'less than a second' }
}
function Get-DueText([DateTime]$Due, [DateTime]$Now) {
    $c = [Globalization.CultureInfo]::GetCultureInfo('en-US')
    $days = ($Due.Date - $Now.Date).Days
    $day = if ($days -eq 0) { 'today' } elseif ($days -eq 1) { 'tomorrow' } elseif ($days -eq -1) { 'yesterday' } elseif ($days -gt 1 -and $days -lt 7) { "on $($Due.ToString('dddd', $c))" } else { "on $($Due.ToString('d MMMM', $c))" }
    "$day at $($Due.ToString('h:mm tt', $c))"
}
function Get-TimerName($Item) { "$(if ($Item.Kind -eq 'action') { $Item.Label } else { "$($Item.Kind)$(if ($Item.Label) { " ($($Item.Label))" })" })$(if (Test-Repeats $Item) { " $(Get-EveryText $Item)" })" }

# The time in another place. Windows knows the zones and their summer times, so nothing is asked on the internet.
function Get-WorldTime([string]$Zone, [string]$Place, [DateTimeOffset]$Now) {
    try { $there = [TimeZoneInfo]::ConvertTime($Now, [TimeZoneInfo]::FindSystemTimeZoneById($Zone)) } catch { return "I do not know the time in $Place." }
    $days = ($there.Date - $Now.Date).Days
    $day = if ($days -eq 1) { ' tomorrow' } elseif ($days -eq -1) { ' yesterday' } else { '' }
    $apart = ($there.Offset - $Now.Offset).TotalMinutes
    $far = if ($apart) { ", $(Get-SpanText ([math]::Abs($apart) * 60)) $(if ($apart -gt 0) { 'ahead of' } else { 'behind' }) you" }
    "In $Place it is $($there.ToString('h:mm tt', [Globalization.CultureInfo]::GetCultureInfo('en-US')))$day$far."
}

# The stopwatch: Began (nothing while it stands still) and what was counted before.
$script:watch = $null
function Invoke-Stopwatch([string]$Do, [DateTime]$Now) {
    $w = $script:watch
    $seconds = if ($w) { $w.Before + $(if ($w.Began) { ($Now - $w.Began).TotalSeconds } else { 0 }) }
    $text = if ($w) { Get-SpanText $seconds }
    switch ($Do) {
        'watch start' {
            if ($w -and $w.Began) { return New-HelperResult $true "The stopwatch runs already: $text." }
            $script:watch = @{ Began = $Now; Before = [double]$seconds }
            return New-HelperResult $true $(if ($w) { "The stopwatch goes on from $text. To begin at zero, say `"Jupiter, reset the stopwatch`"." } else { 'The stopwatch runs.' }) $(if ($w) { "It goes on from $text." } else { 'The stopwatch runs.' })
        }
        'watch reset' { if ($w -and $w.Began) { $script:watch = @{ Began = $Now; Before = 0.0 }; return New-HelperResult $true 'The stopwatch begins again at zero.' }; $script:watch = $null; return New-HelperResult $true 'The stopwatch is at zero.' }
    }
    if (-not $w) { return New-HelperResult $false 'No stopwatch runs. Say "Jupiter, start the stopwatch".' 'No stopwatch runs.' }
    if ($Do -eq 'watch stop') { $script:watch = @{ Began = $null; Before = [double]$seconds }; return New-HelperResult $true "Stopped at $text." }
    New-HelperResult $true "$text$(if (-not $w.Began) { ', and it stands still' })."
}

function Get-DayHello { $h = (Get-HelperNow).Hour; if ($h -ge 4 -and $h -lt 12) { 'Good morning' } elseif ($h -ge 12 -and $h -lt 17) { 'Good afternoon' } else { 'Good evening' } }
# "Good morning": the time, the weather, what rings today and the list.
function Get-Briefing {
    if ($script:AssistantDryRun) { return New-HelperResult $true 'Would tell about the day.' }
    $now = Get-HelperNow; $c = [Globalization.CultureInfo]::GetCultureInfo('en-US')
    $name = Get-Setting 'title' ''; if (-not $name) { $name = Get-Setting 'name' '' }
    $hello = Get-DayHello
    $parts = @("$hello$(if ($name) { ", $name" }). It is $($now.ToString('h:mm tt', $c)) on $($now.ToString('dddd, d MMMM', $c)).")
    if (Get-Setting 'city' $null) { $w = Invoke-Weather ([pscustomobject]@{ do = 'show'; day = ''; city = '' }); if ($w.Ok) { $parts += $w.Say } }
    $today = @((Get-Timers) | Where-Object { ([DateTime][long]$_.Due).Date -eq $now.Date } | Sort-Object { [long]$_.Due })
    if ($today) { $parts += "$($today.Count) thing$(if ($today.Count -ne 1) { 's' }) today: $(@($today | Select-Object -First 3 | ForEach-Object { "$(Get-TimerName $_) at $(([DateTime][long]$_.Due).ToString('h:mm tt', $c))" }) -join ', ')." }
    $n = @(Get-Notes).Count
    if ($n) { $parts += "$n thing$(if ($n -ne 1) { 's' }) on your list." }
    try { $b = Get-Battery; if ($b -and $b.BatteryStatus -eq 1 -and $b.EstimatedChargeRemaining -le 30) { $parts += "The battery is at $($b.EstimatedChargeRemaining) percent: please plug in the charger." } } catch { }
    $script:resultBox = Show-Box $hello (($parts -join "`n") + $(if (Get-Setting 'city' $null) { "`n`nWeather data by Open-Meteo.com" })) 20
    New-HelperResult $true ($parts -join ' ') ($parts -join ' ') 'the briefing (words not saved)' | Add-Member Long $true -PassThru
}

# The timers a sentence is about: by the hour, the day, the length or a word.
function Find-Timers($All, $Cmd, [DateTime]$Now) {
    $at = $Cmd.which
    $fit = @($All | Where-Object { $_.Kind -ne 'action' } | Where-Object {
        $due = [DateTime][long]$_.Due; $ok = $true
        if ($at.length) { $ok = $_.Kind -eq 'timer' -and [math]::Abs(($due - [DateTime][long]$_.Set).TotalSeconds - $at.length) -lt 1 }
        if ($at -and $null -ne $at.h) { $ok = $due.Minute -eq [int]$at.m -and $(if ($at.half -eq 'either') { $due.Hour % 12 -eq [int]$at.h % 12 } else { $due.Hour -eq [int]$at.h }) }
        if ($ok -and $at.day) { $ok = switch ([string]$at.day) { 'today' { $due.Date -eq $Now.Date } 'tomorrow' { $due.Date -eq $Now.Date.AddDays(1) } default { "$($due.DayOfWeek)" -eq $at.day } } }
        if ($ok -and $at.part) { $h = $due.Hour; $ok = switch ([string]$at.part) { 'morning' { $h -ge 4 -and $h -lt 12 } 'afternoon' { $h -ge 12 -and $h -lt 17 } 'evening' { $h -ge 16 -and $h -lt 22 } default { $h -ge 19 -or $h -lt 4 } } }
        if ($ok -and $Cmd.label) { foreach ($w in @(([string]$Cmd.label).ToLowerInvariant() -split '[^\w\u0900-\u097F]+' | Where-Object { $_.Length -gt 2 })) { if (-not $_.Label.ToLowerInvariant().Contains($w)) { $ok = $false } } }
        $ok })
    $same = @($fit | Where-Object { $_.Kind -eq $Cmd.kind })
    if ($same) { $same } elseif ($at -or $Cmd.kind -ne 'reminder') { @($fit | Where-Object { $at -or $_.Kind -ne 'reminder' }) }   # people mix up the words
}
function Get-NoTimer($Cmd, $All, [DateTime]$Now) {
    $n = @($All | Where-Object { $_.Kind -eq $Cmd.kind }).Count
    if (-not $n) { return New-HelperResult $false "No $($Cmd.kind) is set." }
    New-HelperResult $false "I have no $($Cmd.kind) like that. Say `"what reminders do I have`" to hear all of them." "I have no $($Cmd.kind) like that."
}
function Get-WhichTimer($Cmd, $Mine, [DateTime]$Now, [string]$What) {
    $list = @($Mine | Sort-Object Due | Select-Object -First 5 | ForEach-Object { "$(Get-TimerName $_) $(Get-DueText ([DateTime][long]$_.Due) $Now)" }) -join '; '
    New-HelperResult $false "There are $($Mine.Count): $list. Say which one with its time, for example `"$What the 7 am $($Cmd.kind)`"." "There are $($Mine.Count) of them. Please say which one, with its time." "$($Mine.Count) timers fit (words not saved)"
}
# "Move it to 8": the same day and the same half of the day, unless something else was said.
function Get-MovedDue($To, [DateTime]$Old, $Item, [DateTime]$Now) {
    if ($To.seconds) { return $Now.AddSeconds([double]$To.seconds) }
    $h = if ($null -eq $To.h) { $Old.Hour } elseif ($To.half -eq 'either') { [int]$To.h % 12 + $(if ($Old.Hour -ge 12) { 12 } else { 0 }) } else { [int]$To.h }
    $m = if ($null -eq $To.h) { $Old.Minute } else { [int]$To.m }
    if ($To.day) { return Get-DueTime ([pscustomobject]@{ kind = $Item.Kind; h = $h; m = $m; half = ''; day = $To.day }) $Now }
    $due = $Old.Date.AddHours($h).AddMinutes($m)
    if ($Item.Every) { $first = $Now.Date.AddHours($h).AddMinutes($m); foreach ($i in 0..8) { if ($first -gt $Now -and (Test-OnDay $Item.Every $first)) { return $first }; $first = $first.AddDays(1) } }
    if ($due -le $Now -and $To.half -eq 'either') { $due = $due.AddHours(12) }
    $due
}

function Invoke-Timer($Cmd) {
    $now = Get-HelperNow
    if ($script:AssistantDryRun) { return New-HelperResult $true "Would do with the timer: $($Cmd.do) $($Cmd.kind)$(if ($Cmd.do -in 'start', 'snooze') { ", $(Get-DueText (Get-DueTime $Cmd $now.Date.AddHours(12)) $now.Date.AddHours(12))" })." '' "timer: $($Cmd.do)" }
    if ($Cmd.do -like 'watch *') { return Invoke-Stopwatch $Cmd.do $now }
    $all = Get-Timers
    switch ([string]$Cmd.do) {
        'start' {
            $again = $Cmd.every -or $Cmd.everySeconds
            $due = if ($again) { Get-FirstDue $Cmd $now } else { Get-DueTime $Cmd $now }
            if (-not $due) { return New-HelperResult $false 'That time is over for today. Say "tomorrow" if you mean the next day.' }
            if ($Cmd.instead) {   # "no, ten minutes": not a second one beside the first
                $first = @($all | Where-Object { $_.Kind -eq $Cmd.kind -and ($now - [DateTime][long]$_.Set).TotalMinutes -lt 3 } | Sort-Object { [long]$_.Set } -Descending)[0]
                if ($first) { $all.Remove($first) }
            }
            if ($all.Count -ge 50) { return New-HelperResult $false 'There are 50 timers and reminders already. Cancel some first.' }
            $item = [pscustomobject]@{ Kind = [string]$Cmd.kind; Label = [string]$Cmd.label; Due = $due.Ticks; Set = $now.Ticks; Every = [string]$Cmd.every; EverySeconds = [int]$Cmd.everySeconds; Steps = $(if ($Cmd.kind -eq 'action') { ConvertTo-Json -InputObject @($Cmd.steps) -Compress -Depth 8 } else { '' }) }
            [void]$all.Add($item); Save-Timers
            $when = if ($again) { "$(Get-EveryText $item), first $(Get-DueText $due $now)" } elseif ($Cmd.seconds) { "in $(Get-SpanText $Cmd.seconds)" } else { Get-DueText $due $now }
            $text = switch ($item.Kind) {
                'timer' { "$(if ($item.Label) { "The timer ($($item.Label))" } else { 'The timer' }) rings $when." }
                'alarm' { "The alarm rings $when." }
                'action' { "I will do that $when." }
                default { "I will remind you $when." }
            }
            $quiet = $false; try { $v = Get-MediaVolume; $quiet = $v.Mute -or $v.Level -lt 5 } catch { }
            $far = if ($again) { " It comes again until you say `"stop reminding me`". The laptop must be awake, with me open." -replace 'stop reminding me', $(@{ alarm = 'cancel the daily alarm'; action = 'cancel the plan'; reminder = 'stop reminding me' }[$item.Kind]) } elseif ($item.Kind -eq 'alarm' -or ($due - $now).TotalMinutes -gt 30) { ' The laptop must stay awake, with me open.' }
            $more = if ($quiet) { ' The sound of the laptop is off now, so you would not hear it.' }
            $words = if ($item.Kind -ne 'timer' -and $item.Label) { " Words: $($item.Label)." }
            return New-HelperResult $true "$text$words$far$more" "$text$more" "$($item.Kind) set, $when (words not saved)"
        }
        'not later' { return New-HelperResult $false 'Later I can only do simple things: pause, the volume, the brightness, full screen, or open an app. For the rest I can remind you: say "remind me at 9 to ...".' 'I cannot do that later yet. But I can remind you.' }
        'ask' {
            if (-not $Cmd.label) { return New-HelperResult $false 'I did not get what to do with the reminder. Say, for example: "remind me every day at 8 to take my medicine", "cancel the reminder", or "what reminders do I have".' 'I did not get that about the reminder. Please say it another way.' 'about a reminder, not understood (words not saved)' }
            return New-HelperResult $false 'When shall I remind you? Say it once more with the time, for example: "Jupiter, remind me at 6 to call home".' 'When shall I remind you? Please say it once more, with the time.' }
        'left' {
            if (-not $all.Count) { return New-HelperResult $true 'No timer, alarm or reminder is set.' 'No timer, alarm or reminder is set.' }
            $lines = @($all | Sort-Object Due | ForEach-Object {
                $left = ([DateTime]$_.Due - $now).TotalSeconds
                if ($_.Kind -eq 'timer') { "$(Get-TimerName $_): $(Get-SpanText ([math]::Max(0.0, $left))) left" } else { "$(Get-TimerName $_): $(Get-DueText ([DateTime]$_.Due) $now)" }
            })
            $say = (@($lines | Select-Object -First 3) -join '. ') -replace '[()]', ','
            return New-HelperResult $true (($lines -join '; ') + '.') ("$say." + $(if ($lines.Count -gt 3) { " And $($lines.Count - 3) more on the screen." })) "$($lines.Count) timers and reminders listed (words not saved)"
        }
        'move' {   # "move my 7 am alarm to 8", "add 5 minutes to the timer"
            $mine = @(Find-Timers $all $Cmd $now)
            $rang = if ($script:ringing) { $script:ringing.Item } elseif ($script:rang -and ($now - $script:rang.At).TotalMinutes -lt 15) { $script:rang.Item }
            if ($rang -and @(Find-Timers @($rang) $Cmd $now).Count -and ($script:ringing -or -not @($mine | Where-Object { $_.Set -ne $rang.Set }))) {   # the one that rings, or rang just now: only this time, and a daily one stays as it is
                if ([int]$Cmd.seconds -gt 0) { return Invoke-Timer ([pscustomobject]@{ do = 'snooze'; seconds = $Cmd.seconds }) }
                if ($Cmd.to) {
                    $due = Get-MovedDue $Cmd.to $now ([pscustomobject]@{ Kind = $rang.Kind; Every = '' }) $now
                    if (-not $due -or $due -le $now) { return New-HelperResult $false 'That time is over already.' }
                    [void](Stop-Ringing); $script:rang = $null
                    [void]$all.Add([pscustomobject]@{ Kind = $rang.Kind; Label = $rang.Label; Due = $due.Ticks; Set = $now.Ticks }); Save-Timers
                    $text = "It rings again $(Get-DueText $due $now)."; return New-HelperResult $true $text $text
                }
            }
            if (-not $mine) { return Get-NoTimer $Cmd $all $now }
            if ($mine.Count -gt 1) { return Get-WhichTimer $Cmd $mine $now 'move' }
            $t = $mine[0]; $old = [DateTime][long]$t.Due
            $due = if ($Cmd.seconds) { $old.AddSeconds([double]$Cmd.seconds) } else { Get-MovedDue $Cmd.to $old $(if ($Cmd.which.day) { [pscustomobject]@{ Kind = $t.Kind; Every = '' } } else { $t }) $now }
            if (-not $due -or $due -le $now) { return New-HelperResult $false "That time is over already, so I left the $($t.Kind) as it was." }
            if ($Cmd.which.day -and (Test-Repeats $t)) {   # "move tomorrow's alarm to 8": the others stay
                $t.Due = (Get-NextDue $t $old).Ticks
                [void]$all.Add([pscustomobject]@{ Kind = $t.Kind; Label = $t.Label; Due = $due.Ticks; Set = $now.Ticks }); Save-Timers
                $text = "Only this time: the $($t.Kind) is $(Get-DueText $due $now). After that it comes $(Get-EveryText $t) as before."; return New-HelperResult $true $text $text
            }
            $t.Due = $due.Ticks; Save-Timers
            $text = if ($t.Kind -eq 'timer') { "The timer rings in $(Get-SpanText ($due - $now).TotalSeconds) now." } elseif (Test-Repeats $t) { "The $($t.Kind) comes $(Get-EveryText $t) now, next $(Get-DueText $due $now)." } else { "The $($t.Kind) is $(Get-DueText $due $now) now." }
            return New-HelperResult $true $text $text
        }
        'cancel' {
            $now1 = $script:ringing -and $Cmd.which -and @(Find-Timers @($script:ringing.Item) $Cmd $now).Count   # "turn off the 7 am alarm" while it rings: only this time, as without the hour
            if ($Cmd.which -and -not $now1) {   # "cancel my 7 am alarm"
                $mine = @(Find-Timers $all $Cmd $now)
                if (-not $mine) { return Get-NoTimer $Cmd $all $now }
                if ($mine.Count -gt 1) { return Get-WhichTimer $Cmd $mine $now 'cancel' }
                $t = $mine[0]
                if ($Cmd.which.day -and (Test-Repeats $t)) {   # "cancel tomorrow's alarm": the others stay
                    $old = [DateTime][long]$t.Due; $next = Get-NextDue $t $old; $t.Due = $next.Ticks; Save-Timers
                    $text = "The $($t.Kind) $(Get-DueText $old $now) is left out. It comes again $(Get-DueText $next $now)."; return New-HelperResult $true $text $text
                }
                $all.Remove($t); Save-Timers
                if ($script:ringing -and $script:ringing.Item.Set -eq $t.Set) { [void](Stop-Ringing) }
                $text = if (Test-Repeats $t) { "The $($t.Kind) $(Get-EveryText $t) is cancelled. It does not come again." } elseif ($t.Kind -eq 'timer') { 'The timer is cancelled.' } else { "The $($t.Kind) $(Get-DueText ([DateTime][long]$t.Due) $now) is cancelled." }
                return New-HelperResult $true $text $text
            }
            $more = ''
            $series = $Cmd.again -or $Cmd.label
            if ($script:ringing -and ($now1 -or $script:ringing.Item.Kind -eq $Cmd.kind) -and -not $Cmd.all -and -not $series) {
                $rang = $script:ringing.Item; [void](Stop-Ringing)
                $same = @($all | Where-Object { (Test-Repeats $rang) -and (Test-Repeats $_) -and $_.Kind -eq $rang.Kind -and $_.Set -eq $rang.Set })[0]
                if ($same) { $text = "The $($Cmd.kind) is off. It rings again $(Get-DueText ([DateTime]$same.Due) $now). To end it for good, say `"cancel the daily $($Cmd.kind)`"."; return New-HelperResult $true $text $text }
                return New-HelperResult $true "The $($Cmd.kind) is off."
            }
            $mine = @($all | Where-Object { $_.Kind -eq $Cmd.kind } | Sort-Object Due)
            if ($series) {   # "stop reminding me about the medicine", "cancel the daily alarm"
                if ($Cmd.again) { $mine = @($mine | Where-Object { Test-Repeats $_ }) }
                $words = @(([string]$Cmd.label).ToLowerInvariant() -split '[^\w\u0900-\u097F]+' | Where-Object { $_.Length -gt 2 -and $_ -notin 'the', 'my', 'about', 'for', 'and', 'take', 'you' })
                if ($Cmd.label -and -not $words) { $words = @(([string]$Cmd.label).ToLowerInvariant()) }
                foreach ($w in $words) { $stem = $w -replace '(?<=...)(ing|s)$', ''; $mine = @($mine | Where-Object { $_.Label.ToLowerInvariant().Contains($stem) }) }
                if (-not $mine) { return New-HelperResult $false "I have no $(if ($Cmd.again) { 'repeating ' })$($Cmd.kind)$(if ($Cmd.label) { ' about that' }). Say `"what reminders do I have`" to hear them." "I have no $(if ($Cmd.again) { 'repeating ' })$($Cmd.kind)$(if ($Cmd.label) { ' about that' })." }
                if ($mine.Count -gt 1) { $list = @($mine | ForEach-Object { Get-TimerName $_ }) -join '; '; return New-HelperResult $false "There are $($mine.Count): $list. Say which one, for example `"cancel the reminder about ...`", or `"cancel all $($Cmd.kind)s`"." "There are $($mine.Count) of them. Please say which one." "$($mine.Count) reminders fit (words not saved)" }
                if ($script:ringing -and $script:ringing.Item.Set -eq $mine[0].Set) { [void](Stop-Ringing) }
            }
            if (-not $mine -and $Cmd.kind -in 'timer', 'alarm') { $mine = @($all | Where-Object { $_.Kind -in 'timer', 'alarm' } | Sort-Object Due) }   # people mix up the two words
            if (-not $mine -and -not $series) { $mine = @($all | Where-Object { $_.Kind -eq 'action' } | Sort-Object Due) }   # "cancel the timer", after "pause in 20 minutes"
            if (-not $mine) { return New-HelperResult $false $(if ($Cmd.kind -eq 'action') { 'Nothing is planned.' } else { "No $($Cmd.kind) is set." }) }
            if ($mine.Count -gt 1 -and -not $Cmd.all) {
                $n = $mine.Count; $mine = @($mine[0])
                $more = " $($n - 1) more $(if ($n -eq 2) { 'is' } else { 'are' }) set. For all of them say `"Jupiter, cancel all $($Cmd.kind)s`"."
            }
            foreach ($t in $mine) { $all.Remove($t) }; Save-Timers
            if ($Cmd.all -and $mine.Count -gt 1) { return New-HelperResult $true "All $($mine.Count) $($Cmd.kind)s are cancelled." "All $($mine.Count) $($Cmd.kind)s are cancelled." }
            $t = $mine[0]
            $text = "The $($t.Kind) for $(if ($t.Kind -eq 'timer') { Get-SpanText (([DateTime]$t.Due - [DateTime]$t.Set).TotalSeconds) } else { (Get-DueText ([DateTime]$t.Due) $now) -replace '^(today|on) ', '' }) is cancelled."
            if ($t.Kind -eq 'action') { $text = "Cancelled: $(Get-TimerName $t)."; return New-HelperResult $true "$text$more" 'It is cancelled.' 'a plan is cancelled (words not saved)' }
            if (Test-Repeats $t) { $text = "The $($t.Kind) $(Get-EveryText $t) is cancelled. It does not come again." }
            return New-HelperResult $true "$text$more" $text
        }
        'snooze' {
            $item = if ($script:ringing) { $script:ringing.Item } elseif ($script:rang -and ($now - $script:rang.At).TotalMinutes -lt 15) { $script:rang.Item }
            if (-not $item) { return New-HelperResult $false 'Nothing has rung, so there is nothing to snooze.' }
            [void](Stop-Ringing); $script:rang = $null
            [void]$all.Add([pscustomobject]@{ Kind = $item.Kind; Label = $item.Label; Due = $now.AddSeconds([double]$Cmd.seconds).Ticks; Set = $now.Ticks }); Save-Timers
            $text = "It rings again in $(Get-SpanText $Cmd.seconds)."
            return New-HelperResult $true $text $text
        }
    }
}

function Start-RingSound([string]$Kind) {
    $f = "$env:windir\Media\$(@{ timer = 'Alarm05.wav'; alarm = 'Alarm01.wav' }[$Kind])"
    if ($Kind -ne 'reminder' -and (Test-Path $f)) { if (-not $script:ringer) { $script:ringer = New-Object Media.SoundPlayer }; $script:ringer.SoundLocation = $f; $script:ringer.Play() }
    else { [Media.SystemSounds]::Exclamation.Play() }
}
function Stop-RingSound { if ($script:ringer) { $script:ringer.Stop() } }
# $true when something was ringing.
function Stop-Ringing {
    if (-not $script:ringing) { return $false }
    if ($script:ringing.Item.Kind -ne 'reminder') { try { Stop-RingSound } catch { } }
    if ($script:ringing.Box) { $script:ringing.Box.Dispose() }
    $script:ringing = $null; Set-Ringing $false
    $true
}
# Called all the time: rings what is due. $Busy: the AI uses the screen now, so no window may come up.
function Step-Timers([switch]$Busy) {
    $now = Get-HelperNow
    if ($r = $script:ringing) {
        if (($now - $r.Since).TotalSeconds -ge $r.Seconds -or ($r.Box -and $r.Box.Gone)) { [void](Stop-Ringing) }   # a click closes the small window
        elseif ($now -ge $r.Next) { Start-RingSound $r.Item.Kind; $r.Next = $now.AddSeconds(8) }   # with pauses, so that a "stop" can be heard
        return
    }
    $all = Get-Timers
    if (-not $all.Count) { return }
    $item = @($all | Where-Object { $_.Due -le $now.Ticks } | Sort-Object Due)[0]
    if (-not $item) { return }
    if ($item.Kind -eq 'action' -and ($Busy -or -not (Test-MayAct))) { return }   # after the AI, or after the person's answer
    $all.Remove($item)   # the words of a reminder go with it, unless it comes again
    if ((Test-Repeats $item) -and ($next = Get-NextDue $item $now)) { $copy = $item | Select-Object *; $copy.Due = $next.Ticks; [void]$all.Add($copy) }   # after a night asleep: told once, not once for each time
    Save-Timers
    if ($item.Kind -eq 'action') {
        if (($now - [DateTime]$item.Due).TotalSeconds -gt $TOO_LATE) { Write-Note "I did not do this in time, so I left it: $($item.Label) ($(Get-DueText ([DateTime]$item.Due) $now))" 'Yellow' 'a plan was missed (words not saved)'; return }
        Write-Note "Now, as you asked: $($item.Label)" 'Cyan' 'a plan is due (words not saved)'
        $steps = $item.Steps | ConvertFrom-Json; Invoke-Planned @($steps); return
    }
    $script:rang = @{ Item = $item; At = $now }
    $due = [DateTime]$item.Due
    $late = ($now - $due).TotalSeconds -gt $LATE
    $title = "$($item.Kind.Substring(0, 1).ToUpper())$($item.Kind.Substring(1))$(if ($late) { ', missed' })"
    $text = if ($item.Label) { $item.Label } elseif ($item.Kind -eq 'timer') { "$(Get-SpanText (($due - [DateTime]$item.Set).TotalSeconds)) are over." } else { "It is $($due.ToString('h:mm tt', [Globalization.CultureInfo]::GetCultureInfo('en-US')))." }
    if ($late) { $text += "  ($(Get-DueText $due $now))" }
    Write-Note "$title`: $text" 'Cyan' "$title (words not saved)"
    $box = if (-not $Busy) { Show-Box $title $text $(if ($late) { 600 } else { 120 }) }
    if ($late -or -not $RING[$item.Kind]) {
        Start-RingSound 'reminder'
        Invoke-Speech $(if ($late) { "You missed a $($item.Kind). $($item.Label)" } elseif ($item.Label) { "Reminder. $($item.Label)." } else { 'This is your reminder.' })
        return
    }
    $script:ringing = @{ Item = $item; Since = $now; Next = $now.AddSeconds(8); Box = $box; Seconds = $RING[$item.Kind] }
    Set-Ringing $true
    Start-RingSound $item.Kind
}

# ---- Notes: one list, one line for each. notes-before.txt has the list from before it was cleared. ----
function Get-NoteFile([switch]$Before) { Join-Path $script:helperHome $(if ($Before) { 'notes-before.txt' } else { 'notes.txt' }) }
function Get-Notes([switch]$Before) { $f = Get-NoteFile -Before:$Before; if (Test-Path -LiteralPath $f) { [IO.File]::ReadAllLines($f, [Text.Encoding]::UTF8) | Where-Object { $_.Trim() } } }
function Set-Notes([string[]]$Lines) {
    [void](New-Item -ItemType Directory -Force $script:helperHome)
    [IO.File]::WriteAllLines((Get-NoteFile), $Lines, (New-Object Text.UTF8Encoding $true))   # with a mark, so that Notepad shows Hindi right
}
function Invoke-Note($Cmd) {
    if ($script:AssistantDryRun) { return New-HelperResult $true "Would do with the list: $($Cmd.do)." }
    $all = @(Get-Notes)
    $count = { param($n) "$n thing$(if ($n -ne 1) { 's' })" }
    switch ([string]$Cmd.do) {
        'secret' { return New-HelperResult $false 'I do not write down passwords, PINs or card numbers. Please keep them in a password manager.' }
        'add' {
            $new = @($Cmd.items | Where-Object { $_ } | ForEach-Object { ([string]$_ -replace '\s+', ' ').Trim() })
            if ($all.Count + $new.Count -gt 500) { return New-HelperResult $false 'Your list has 500 lines already. Remove some first.' }
            Set-Notes ($all + $new)
            return New-HelperResult $true "On your list now: $($new -join '; ')." 'It is on your list.' "$($new.Count) added to the list (words not saved)"
        }
        'show' {
            if (-not $all) { return New-HelperResult $true 'Your list is empty.' 'Your list is empty.' }
            $script:resultBox = Show-Box 'Your list' ((@($all | Select-Object -First 15) -join "`n") + $(if ($all.Count -gt 15) { "`n... and $($all.Count - 15) more" })) 20
            $say = "$(& $count $all.Count) on your list. $(@($all | Select-Object -First 6) -join '. ').$(if ($all.Count -gt 6) { ' The rest is on the screen.' })"
            return New-HelperResult $true "Your list: $($all -join '; ')." $say "the list: $(& $count $all.Count) (words not saved)"
        }
        'remove' {
            $plain = { param($t) (" $($t.ToLowerInvariant() -replace "[^\w\u0900-\u097F]+", ' ') " -replace ' (the|a|an|my) ', ' ').Trim() }
            $what = & $plain ([string]$Cmd.what)
            $hit = @($all | Where-Object { (& $plain $_) -eq $what })
            if (-not $hit) { $hit = @($all | Where-Object { " $(& $plain $_) ".Contains(" $what ") }) }
            if (-not $what -or -not $hit) { return New-HelperResult $false 'I do not see that on your list.' }
            if ($hit.Count -gt 1 -and @($hit | Select-Object -Unique).Count -gt 1) { return New-HelperResult $false "$($hit.Count) lines have that word: $($hit -join '; '). Say the whole line." "$($hit.Count) lines have that word. Please say the whole line." "$($hit.Count) lines fit (words not saved)" }
            Copy-Item -LiteralPath (Get-NoteFile) (Get-NoteFile -Before) -Force
            Set-Notes @($all | Where-Object { $_ -ne $hit[0] })
            return New-HelperResult $true "Removed from your list: $($hit[0])." 'It is off your list.' '1 removed from the list (words not saved)'
        }
        'about' {   # the lines that have every word of it
            $words = @(([string]$Cmd.what).ToLowerInvariant() -split "[^\w\u0900-\u097F]+" | Where-Object { $_ -and $_ -notin 'the', 'a', 'an', 'my', 'of', 'to' } | ForEach-Object { if ($_.Length -gt 3) { $_ -replace 's$', '' } else { $_ } })
            $hit = @($all | Where-Object { $line = $_.ToLowerInvariant(); $words -and -not @($words | Where-Object { $line -notmatch "(?<!\w)$([regex]::Escape($_))" }) })
            if (-not $hit) { return New-HelperResult $false 'You have not told me anything about that. To save something, say "Jupiter, remember that ...".' 'You have not told me anything about that.' }
            $script:resultBox = Show-Box 'What you told me' (@($hit | Select-Object -Last 8) -join "`n") 15
            return New-HelperResult $true "You told me: $($hit -join '; ')." "You told me: $(@($hit | Select-Object -Last 3) -join '. ')." "$($hit.Count) lines found (words not saved)"
        }
        'clear' {
            if (-not $all) { return New-HelperResult $true 'Your list is empty already.' 'Your list is empty already.' }
            Copy-Item -LiteralPath (Get-NoteFile) (Get-NoteFile -Before) -Force
            Set-Notes @()
            return New-HelperResult $true "Your list is empty now. To get the $(& $count $all.Count) back, say `"Jupiter, bring back my list`"." 'Your list is empty now.'
        }
        'restore' {
            $old = @(Get-Notes -Before)
            if (-not $old) { return New-HelperResult $false 'There is no older list.' }
            Set-Notes @($old + @($all | Where-Object { $old -notcontains $_ }))
            return New-HelperResult $true "Your list is back: $(& $count @(Get-Notes).Count)." "Your list is back."
        }
    }
}

# ---- Files: only their names are looked at. Nothing is changed, moved, deleted or sent. ----
$FOLDERS = 'Desktop', 'Personal', 'Downloads', 'My Pictures', 'My Video', 'My Music'
$OPENS = '.pdf', '.doc', '.docx', '.odt', '.rtf', '.txt', '.md', '.csv', '.xls', '.xlsx', '.ods', '.ppt', '.pptx', '.odp', '.epub', '.mp3', '.wav', '.m4a', '.flac', '.ogg', '.mp4', '.mkv', '.mov', '.avi', '.webm'
$KINDS = @{ pdf = , '.pdf'; document = '.doc', '.docx', '.odt', '.rtf', '.txt', '.md', '.pdf'; presentation = '.ppt', '.pptx', '.odp'; sheet = '.xls', '.xlsx', '.ods', '.csv'
    picture = '.jpg', '.jpeg', '.png', '.gif', '.webp', '.heic', '.bmp'; video = '.mp4', '.mkv', '.mov', '.avi', '.webm'; song = '.mp3', '.wav', '.m4a', '.flac', '.ogg' }
$SKIP = '^(\.|\$)|^(node_modules|site-packages|__pycache__|AppData|venv|env|voice-env)$'
$script:found = $null        # what was found last, for "open the second one": Files, At

function Get-SearchFolders {
    $shell = New-Object -ComObject Shell.Application
    @($FOLDERS | ForEach-Object { $f = $shell.NameSpace("shell:$_"); if ($f) { [string]$f.Self.Path } } | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique)
}
function Get-KnownFolder([string]$Name) { [string](New-Object -ComObject Shell.Application).NameSpace("shell:$Name").Self.Path }
# Files and folders whose name has every word, the best first: exactly that name, then names that begin with it, then the newest.
function Find-ByName([string]$Name, [string]$Kind, [string[]]$Folders, [double]$Seconds = 5) {
    $plain = { param($t) (($t.ToLowerInvariant() -replace "[^a-z0-9\u0900-\u097F]+", ' ') -replace '(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])', ' ').Trim() }
    $type = if ($Name -match '\.([a-z0-9]{2,4})$') { ".$($Matches[1])".ToLower() }
    $want = & $plain ($Name -replace '\.[A-Za-z0-9]{2,4}$', '')
    if (-not $want) { return }
    $words = $want -split ' '
    $clock = [Diagnostics.Stopwatch]::StartNew(); $seen = @{}; $hits = New-Object System.Collections.ArrayList
    $queue = New-Object System.Collections.Queue; foreach ($f in $Folders) { $queue.Enqueue(@($f, 0)) }
    while ($queue.Count -and $clock.Elapsed.TotalSeconds -lt $Seconds) {   # the nearest folders first
        $dir, $deep = $queue.Dequeue()
        if ($seen[$dir]) { continue }; $seen[$dir] = $true
        try { $items = (New-Object IO.DirectoryInfo $dir).GetFileSystemInfos() } catch { continue }
        foreach ($i in $items) {
            if ($i.Attributes -band 6 -or $i.Name -match $SKIP) { continue }   # hidden or of the system
            $isDir = $i -is [IO.DirectoryInfo]
            if ($isDir -and $deep -lt 6) { $queue.Enqueue(@($i.FullName, ($deep + 1))) }
            if ($isDir -ne ($Kind -eq 'folder')) { continue }
            $ext = $i.Extension.ToLower()
            if (-not $isDir -and (($type -and $ext -ne $type) -or ($Kind -and $KINDS[$Kind] -notcontains $ext) -or $ext -in '.tmp', '.crdownload', '.part')) { continue }
            $n = & $plain $(if ($isDir) { $i.Name } else { [IO.Path]::GetFileNameWithoutExtension($i.Name) })
            $line = " $n "
            $score = if ($n -eq $want) { 4 } elseif ($n.StartsWith("$want ")) { 3 } elseif ($line.Contains(" $want ")) { 2 } elseif (-not @($words | Where-Object { -not $line.Contains(" $_") })) { 1 } elseif ($n.Replace(' ', '').Contains($want.Replace(' ', '')) -and $want.Length -gt 3) { 1 } else { 0 }
            if ($score) { [void]$hits.Add([pscustomobject]@{ Path = $i.FullName; Name = $i.Name; Score = $score; Time = $i.LastWriteTime; Folder = Split-Path $dir -Leaf }) }
        }
    }
    $hits | Sort-Object @{ Expression = 'Score'; Descending = $true }, @{ Expression = 'Time'; Descending = $true } | Select-Object -First 30
}
function Start-FileProgram([string]$Path) { [void][Diagnostics.Process]::Start($Path) }
function Show-InExplorer([string]$Path) { [void][Diagnostics.Process]::Start("$env:windir\explorer.exe", "/select,`"$Path`"") }
# Opens documents, music and videos. Everything else is only shown in File Explorer: programs can do harm, and Photos shows private pictures.
function Open-FoundFile($File, [switch]$OnlyShow) {
    $isDir = Test-Path -LiteralPath $File.Path -PathType Container
    if (-not $isDir -and -not (Test-Path -LiteralPath $File.Path)) { return New-HelperResult $false 'That file is not there any more.' }
    $ok = -not $OnlyShow -and -not $isDir -and $OPENS -contains [IO.Path]::GetExtension($File.Path).ToLower()
    if ($ok) { try { Start-FileProgram $File.Path; return New-HelperResult $true "I opened $($File.Name)." '' 'opened a file (name not saved)' } catch { } }   # no program for it: only shown
    Show-InExplorer $File.Path
    New-HelperResult $true "This is $($File.Name), in File Explorer.$(if (-not $OnlyShow -and -not $isDir) { ' I open only documents, music and videos myself.' })" '' 'showed a file (name not saved)'
}
function Invoke-File($Cmd) {
    if ($script:AssistantDryRun) { return New-HelperResult $true "Would do with a file: $($Cmd.do)$(if ($Cmd.kind) { " $($Cmd.kind)" })." }
    if ($Cmd.do -eq 'latest') {
        $kind = [string]$Cmd.kind
        $folder = Get-KnownFolder $(switch ($kind) { 'screenshot' { 'Screenshots' } { $_ -in 'photo', 'recording' } { 'Camera Roll' } default { 'Downloads' } })
        $ends = switch ($kind) { '' { } 'screenshot' { } 'photo' { $KINDS['picture'] } 'recording' { $KINDS['video'] } default { $KINDS[$kind] } }   # photos and films lie in one folder
        $new = Get-ChildItem -LiteralPath $folder -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -notin '.tmp', '.crdownload', '.part', '.ini' -and (-not $ends -or $ends -contains $_.Extension.ToLower()) } |
            Sort-Object { if ($_.CreationTime -gt $_.LastWriteTime) { $_.CreationTime } else { $_.LastWriteTime } } -Descending | Select-Object -First 1   # a download can keep the date it had on the internet
        if (-not $new) { return New-HelperResult $false "I see no $(if ($kind) { $kind } else { 'file' }) there." }
        return Open-FoundFile ([pscustomobject]@{ Path = $new.FullName; Name = $new.Name })
    }
    $hits = @(Find-ByName ([string]$Cmd.name) ([string]$Cmd.kind) (Get-SearchFolders))
    if (-not $hits) { return New-HelperResult $false "I found no $(if ($Cmd.kind) { $Cmd.kind } else { 'file' }) with that name in your folders." }
    $best = @($hits | Where-Object { $_.Score -eq $hits[0].Score })
    if ($best.Count -eq 1 -and ($hits.Count -eq 1 -or $best[0].Score -ge 3)) { return Open-FoundFile $best[0] -OnlyShow:(-not $Cmd.open) }
    $list = @($hits | Select-Object -First 5)
    $script:found = @{ Files = $list; At = Get-HelperNow; Show = -not $Cmd.open }
    $i = 0; $lines = @($list | ForEach-Object { $i++; "$i. $($_.Name)  (in $($_.Folder))" })
    $script:resultBox = Show-Box 'Which file?' ($lines -join "`n") 40
    New-HelperResult $true "I found $($hits.Count) that fit$(if ($hits.Count -gt 5) { ', the best 5 are' }): $($lines -join '; '). Say, for example: `"Jupiter, the second one`"." "I found $($hits.Count). Which one? Say my name and its number." "$($hits.Count) files fit (names not saved)"
}
# "The second one", soon after a list of files. $null when there was no list.
function Open-FileNumber([int]$Number) {
    $f = $script:found
    if (-not $f -or ((Get-HelperNow) - $f.At).TotalSeconds -gt 90) { $script:found = $null; return }
    if ($Number -gt $f.Files.Count) { return New-HelperResult $false "There are only $($f.Files.Count) in the list." }
    $script:found = $null
    Open-FoundFile $f.Files[$Number - 1]
}

# ---- Weather: Open-Meteo.com, free and without a key. It gets a place, and nothing else. ----
$script:weather = @{}        # what was asked in the last 15 minutes
function Get-WebJson([string]$Address) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $r = Invoke-WebRequest -Uri $Address -UseBasicParsing -TimeoutSec 7
    [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json
}
function Find-City([string]$Name) {
    $r = Get-WebJson "https://geocoding-api.open-meteo.com/v1/search?count=1&language=en&format=json&name=$([uri]::EscapeDataString($Name))"
    $c = @($r.results)[0]
    if ($c) { [pscustomobject]@{ Name = [string]$c.name; Where = (@($c.admin1, $c.country) | Where-Object { $_ -and $_ -ne $c.name }) -join ', '; Lat = [math]::Round([double]$c.latitude, 2); Lon = [math]::Round([double]$c.longitude, 2) } }
}
function Get-SkyText([int]$Code) {
    switch ($Code) {
        0 { 'clear' } 1 { 'mostly clear' } 2 { 'partly cloudy' } 3 { 'cloudy' }
        { $_ -in 45, 48 } { 'foggy' } { $_ -in 51..57 } { 'light rain' } { $_ -in 61..67 } { 'rain' } { $_ -in 71..77 } { 'snow' } { $_ -in 80..82 } { 'showers' } { $_ -in 85, 86 } { 'snow showers' } { $_ -ge 95 } { 'thunderstorms' }
        default { 'mixed' }
    }
}
function Invoke-Weather($Cmd) {
    if ($script:AssistantDryRun) { return New-HelperResult $true "Would tell the weather: $($Cmd.do)$(if ($Cmd.day) { " $($Cmd.day)" })." }
    try {
        if ($Cmd.do -eq 'city') {
            $c = Find-City $Cmd.city
            if (-not $c) { return New-HelperResult $false 'I do not know a city with that name. Please say it again, or a bigger city near it.' }
            Set-Setting 'city' $c
            return New-HelperResult $true "Your city is $($c.Name)$(if ($c.Where) { ", $($c.Where)" }). If that is wrong, say it with the country." "Your city is $($c.Name)." 'the city is set (not saved here)'
        }
        $c = if ($Cmd.city) { Find-City $Cmd.city } else { Get-Setting 'city' $null }
        if (-not $c -and $Cmd.city) { return New-HelperResult $false 'I do not know a city with that name.' }
        if (-not $c) { return New-HelperResult $false 'For which city? Say, for example: "Jupiter, my city is Pune". I send only the city to Open-Meteo, a free weather service.' 'For which city? Tell me your city once.' }
        $inv = [Globalization.CultureInfo]::InvariantCulture
        $key = "$($c.Lat.ToString($inv)),$($c.Lon.ToString($inv))"
        $w = $script:weather[$key]
        if (-not $w -or ((Get-HelperNow) - $w.At).TotalMinutes -gt 15) {
            $at = "latitude=$($c.Lat.ToString($inv))&longitude=$($c.Lon.ToString($inv))"
            $data = Get-WebJson "https://api.open-meteo.com/v1/forecast?$at&current=temperature_2m,precipitation,weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code&timezone=auto&forecast_days=8"
            $w = @{ At = Get-HelperNow; Data = $data }; $script:weather[$key] = $w
        }
        $day = [string]$Cmd.day; $n = 0
        $first = [DateTime]::ParseExact([string]$w.Data.daily.time[0], 'yyyy-MM-dd', $inv)   # today, there
        if ($day -eq 'tomorrow') { $n = 1 } elseif ($day) { foreach ($i in 0..6) { if ("$($first.AddDays($i).DayOfWeek)" -eq $day) { $n = $i; break } } }
        $d = $w.Data.daily; $now = $w.Data.current
        $name = if ($n -eq 0) { 'today' } elseif ($n -eq 1) { 'tomorrow' } else { "on $($first.AddDays($n).DayOfWeek)" }
        $low = [math]::Round([double]$d.temperature_2m_min[$n]); $high = [math]::Round([double]$d.temperature_2m_max[$n])
        $rain = $d.precipitation_probability_max[$n]; $sky = Get-SkyText ([int]$d.weather_code[$n])
        $text = if ($Cmd.do -eq 'rain') {
            if ($n -eq 0 -and [double]$now.precipitation -gt 0) { "Yes, it is raining in $($c.Name) now." }
            elseif ($null -eq $rain) { "I do not know the chance of rain. The forecast for $($c.Name) $name is: $sky." }
            else { "$(if ($rain -ge 60) { 'Yes, probably' } elseif ($rain -ge 30) { 'Perhaps' } else { 'Probably not' }). The chance of rain in $($c.Name) $name is $rain percent." }
        }
        elseif ($n -eq 0) { "In $($c.Name) it is $([math]::Round([double]$now.temperature_2m)) degrees now, $(Get-SkyText ([int]$now.weather_code)). Today: $low to $high degrees$(if ($null -ne $rain) { ", $rain percent chance of rain" })." }
        else { "In $($c.Name) $name`: $low to $high degrees, $sky$(if ($null -ne $rain) { ", $rain percent chance of rain" })." }
        $script:resultBox = Show-Box 'Weather' "$text`n`nWeather data by Open-Meteo.com" 12
        New-HelperResult $true "$text  (Open-Meteo.com)" $text 'the weather'
    } catch { New-HelperResult $false 'I could not get the weather. Is the internet working?' }
}

# ---- Routines: my-routines.txt. voice_listen.py turns each step into a command (helpers.py), assistant.ps1 does them. ----
# ---- Teaching by voice. helpers.py understands "when I say movie time, open Hotstar"; the lines go into the file of routines. ----
$ROUTINE_HEAD = @('# Your routines. One on each line: its name, a colon, and then what you would say to Jupiter, with commas between.',
    '# Then say, for example: "Jupiter, study mode". Lines that begin with # do nothing. Save the file, and it works at once.',
    '# Another word for something has "=" between: hot shot = Hotstar', '#',
    '# study mode: open Notepad, play lofi on YouTube, volume 20',
    '# good night: pause, brightness 10, lock the laptop', '')
function Get-RoutineFile([switch]$Before) { Join-Path $script:helperHome $(if ($Before) { 'my-routines-before.txt' } else { 'my-routines.txt' }) }
function Get-RoutineLines([switch]$Before) { $f = Get-RoutineFile -Before:$Before; if (Test-Path -LiteralPath $f) { [IO.File]::ReadAllLines($f, [Text.Encoding]::UTF8) } elseif (-not $Before) { $ROUTINE_HEAD } }
function Set-RoutineLines([string[]]$Lines) {
    [void](New-Item -ItemType Directory -Force $script:helperHome)
    $f = Get-RoutineFile
    if (Test-Path -LiteralPath $f) { Copy-Item -LiteralPath $f (Get-RoutineFile -Before) -Force }
    [IO.File]::WriteAllLines("$f.new", $Lines, (New-Object Text.UTF8Encoding $true))
    Move-Item -LiteralPath "$f.new" $f -Force
}
function Get-PlainName([string]$Text) { $Text.ToLowerInvariant() -replace '[^\w\u0900-\u097F]+', '' }
# The name and the meaning of one line, or nothing for a comment.
function Read-RoutineLine([string]$Line) {
    if ($Line -match '^\s*([^#:=][^:=]*?)\s*([:=])\s*(.+?)\s*$') { [pscustomobject]@{ Name = $Matches[1]; Same = $Matches[2] -eq '='; Does = $Matches[3]; Line = $Line } }
}
function Invoke-Learn($Cmd) {
    if ($script:AssistantDryRun) { return New-HelperResult $true "Would do with what I learn: $($Cmd.do)." }
    $example = 'Say it in one go, for example: "Jupiter, when I say movie time, open Hotstar and set the volume to 60".'
    $name = ([string]$Cmd.name -replace '[:=#\r\n]+', ' ' -replace '\s+', ' ').Trim(); $text = ([string]$Cmd.text -replace '[\r\n]+', ' ').Trim()
    $lines = @(Get-RoutineLines); $all = @($lines | ForEach-Object { Read-RoutineLine $_ })
    switch ([string]$Cmd.do) {
        'how' { return New-HelperResult $true "Yes, teach me. $example" 'Yes, teach me. Say it in one go: when I say this, do that.' }
        'what' { return New-HelperResult $false 'I do not know what to save. Ask me for something first, for example "open Hotstar and set the volume to 60", and then say "save that as movie time".' 'I do not know what to save. Ask me for something first, and then say: save that as movie time.' }
        'unclear' { return New-HelperResult $false "I did not get what to do then. $example" 'I did not get what to do then. Please say it in one go.' }
        'step' { return New-HelperResult $false 'I cannot learn that: pictures, recordings and answers like yes or no only work when you say them yourself.' '' 'not learned (words not saved)' }
        'secret' { return New-HelperResult $false 'I do not learn passwords, PINs or card numbers. Please keep them in a password manager.' }
        'taken' { return New-HelperResult $false "`"$name`" does something already, so I did not learn it. Please choose another name." 'That does something already. Please choose another name.' 'not learned: the name is taken (words not saved)' }
        { $_ -in 'add', 'alias' } {
            if (-not $name -or -not $text) { return New-HelperResult $false "I did not get that. $example" 'I did not get that. Please say it in one go.' }
            if ($all.Count -ge 150) { return New-HelperResult $false 'I know 150 things from you already. Let me forget some first.' }
            $old = @($all | Where-Object { (Get-PlainName $_.Name) -eq (Get-PlainName $name) })
            $new = if ($Cmd.do -eq 'alias') { "$name = $text" } else { "$($name): $text" }
            Set-RoutineLines (@($lines | Where-Object { $old.Line -notcontains $_ }) + $new)
            $does = if ($Cmd.do -eq 'alias') { "you mean $text" } else { "I do this: $text" }
            return New-HelperResult $true "$(if ($old) { 'Changed' } else { 'Learned' }). When you say `"$name`", $does." "$(if ($old) { 'I have changed that.' } else { 'I have learned that.' })" "$($Cmd.do) learned (words not saved)"
        }
        'show' {
            if (-not $all) { return New-HelperResult $true "You have not taught me anything yet. $example" 'You have not taught me anything yet.' }
            $count = "$($all.Count) thing$(if ($all.Count -ne 1) { 's' })"
            $script:resultBox = Show-Box 'What you taught me' ((@($all | Select-Object -First 15 | ForEach-Object { "$($_.Name)$(if ($_.Same) { ' = ' } else { ': ' })$($_.Does)" }) -join "`n") + $(if ($all.Count -gt 15) { "`n... and $($all.Count - 15) more: My routines.cmd" })) 20
            return New-HelperResult $true "You taught me $($count): $(@($all | ForEach-Object { $_.Name }) -join '; ')." "You taught me $count. $(@($all | Select-Object -First 6 | ForEach-Object { $_.Name }) -join '. ').$(if ($all.Count -gt 6) { ' The rest is on the screen.' })" "what it learned: $count (words not saved)"
        }
        'forget' {
            $hit = @($all | Where-Object { (Get-PlainName $_.Name) -eq (Get-PlainName $name) })
            if (-not $hit) { return New-HelperResult $false "You have not taught me `"$name`"." 'You have not taught me that.' 'nothing to forget (words not saved)' }
            Set-RoutineLines @($lines | Where-Object { $hit.Line -notcontains $_ })
            return New-HelperResult $true "Forgotten: $($hit[0].Name)." 'I have forgotten that.' '1 forgotten (words not saved)'
        }
        'clear' {
            if (-not $all) { return New-HelperResult $true 'You have not taught me anything yet.' 'You have not taught me anything yet.' }
            Set-RoutineLines @($lines | Where-Object { $all.Line -notcontains $_ })
            return New-HelperResult $true "I have forgotten all $($all.Count). To get them back, say `"Jupiter, bring back what I taught you`"." 'I have forgotten everything you taught me.'
        }
        'restore' {
            $before = @(Get-RoutineLines -Before | Where-Object { Read-RoutineLine $_ })
            if (-not $before) { return New-HelperResult $false 'There is nothing to bring back.' }
            $have = @($all | ForEach-Object { Get-PlainName $_.Name })
            $back = @($before | Where-Object { $have -notcontains (Get-PlainName (Read-RoutineLine $_).Name) })
            if ($back) { Set-RoutineLines ($lines + $back) }
            return New-HelperResult $true "$($back.Count) back. I know $($all.Count + $back.Count) from you now." 'I know them again.'
        }
    }
}

function Start-Notepad([string]$Path) { [void][Diagnostics.Process]::Start("$env:windir\System32\notepad.exe", "`"$Path`"") }
function Open-RoutineFile {
    $f = Join-Path $script:helperHome 'my-routines.txt'
    if (-not (Test-Path -LiteralPath $f)) {
        [void](New-Item -ItemType Directory -Force $script:helperHome)
        [IO.File]::WriteAllLines($f, $ROUTINE_HEAD, (New-Object Text.UTF8Encoding $true))
    }
    Start-Notepad $f
}
