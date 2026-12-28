# Tests for media.ps1. No player is touched. The volume is only read, never changed.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\media.ps1')
$script:bad = 0
function Check([string]$name, $got, $want = $true) { if ("$got" -ceq "$want") { "ok    $name" } else { "FAIL  $name`n      got:  $got`n      want: $want"; $script:bad++ } }

$real = Get-MediaVolume
Check "the real volume can be read ($($real.Level), sound off: $($real.Mute))" ($real.Level -ge 0 -and $real.Level -le 100 -and $real.Mute -is [bool])
$found = @(Get-MediaPlayers)
Check "Windows' list of players can be read ($($found.Count) now)" (@($found | Where-Object { -not $_.Name }).Count) 0

# From here on everything is made up.
$script:sound = [pscustomobject]@{ Level = 45; Mute = $false }; $script:players = @(); $script:orders = @(); $script:deaf = $false
function Get-MediaVolume { $script:sound }
function Set-MediaVolume([int]$Level) { $script:sound.Level = $Level }
function Set-MediaMute([bool]$Mute) { $script:sound.Mute = $Mute }
function Get-MediaPlayers { $script:players }
function Send-MediaOrder($Player, [string]$What) { $script:orders += "$($Player.Name) $What"; -not $script:deaf }
function P($name, $playing) { [pscustomobject]@{ Name = $name; Playing = $playing } }
function Order($do, $program, $players) { $script:orders = @(); $script:players = @($players); $r = Invoke-Media -Do $do -Program $program; "$($script:orders -join ',')|$($r.Message)|$($r.Left -join ',')" }

Check 'louder' (Order 'volume +10') '|The volume is 55.|'
Check 'quieter' (Order 'volume -10') '|The volume is 45.|'
Check 'a number' (Order 'volume 30') '|The volume is 30.|'
Check 'never above 100' (Order 'volume +90') '|The volume is 100.|'
Check 'never below 0' (Order 'volume -100') '|The volume is 0.|'
Check 'sound off' "$(Order 'mute') $($script:sound.Mute)" '|The sound of the laptop is off.| True'
Check 'louder turns the sound on again' "$(Order 'volume +20') $($script:sound.Mute)" '|The volume is 20.| False'
Check 'quieter does not' "$(Order 'mute','volume -10')" '|The sound of the laptop is off. The volume is 10, and the sound is off.|'
$script:apps = @([pscustomobject]@{ Level = 60; Mute = $false }); function Get-AppSound($Program) { if ($Program -eq 'Spotify') { $script:apps } }
function OrderApp($what, $program) { $before = "$($script:sound.Level) $($script:sound.Mute)"; $r = Invoke-Media -Do $what -Program $program -Title $program; "$($r.Message -replace '\. .*', '.') app $($script:apps[0].Level) $($script:apps[0].Mute), laptop $(if ($before -eq "$($script:sound.Level) $($script:sound.Mute)") { 'as before' } else { 'CHANGED' })" }
Check 'mute one app' (OrderApp 'mute' 'Spotify') 'The sound of Spotify is off. app 60 True, laptop as before'
Check 'and on again' (OrderApp 'unmute' 'Spotify') 'The sound of Spotify is on. app 60 False, laptop as before'
Check 'mute one app again' (OrderApp 'mute' 'Spotify') 'The sound of Spotify is off. app 60 True, laptop as before'
Check 'a plain unmute turns it on too' "$(Order 'unmute') $($script:apps[0].Mute) $($script:appsOff.Count)" '|The sound of the laptop is on, volume 10.| False 0'
$script:apps[0].Level = 100; Check 'an app at its loudest says how to go on' "$((Invoke-Media -Do 'volume +10' -Program 'Spotify' -Title 'Spotify').Message)" 'Spotify is at its loudest already. To make the whole laptop louder, say "Jupiter, volume up".'
$script:apps[0].Level = 60
Check 'one app at 0' (OrderApp 'volume 0' 'Spotify') 'The volume of Spotify is 0. app 0 False, laptop as before'
Check 'unmute after 0 is heard' (OrderApp 'unmute' 'Spotify') 'The sound of Spotify is on. app 100 False, laptop as before'
Check 'one app quieter' (OrderApp 'volume -10' 'Spotify') 'The volume of Spotify is 90. app 90 False, laptop as before'
Check 'an app without sound: never the laptop instead' (OrderApp 'mute' 'brave') 'brave makes no sound now, so I changed nothing. app 90 False, laptop as before'
Check 'sound on' "$(Order 'unmute') $($script:sound.Mute)" '|The sound of the laptop is on, volume 10.| False'
$two = (P 'Brave' $false), (P 'SpotifyAB.SpotifyMusic!Spotify' $true)
Check 'pause goes to the one that plays' (Order 'pause' '' $two) 'SpotifyAB.SpotifyMusic!Spotify pause|Paused.|'
Check 'pause Brave leaves Spotify alone' (Order 'pause' 'brave' $two) '|Nothing is playing.|'
Check 'play while something plays' (Order 'play' '' $two) '|It is already playing.|'
Check 'continue in Brave' (Order 'play' 'brave' $two) 'Brave play|It plays again.|'
Check 'next goes to the one that plays' (Order 'next' '' $two) 'SpotifyAB.SpotifyMusic!Spotify next|Next one.|'
Check 'continue uses the last player' (Order 'play' '' @((P 'Brave' $false), (P 'Spotify' $false))) 'Brave play|It plays again.|'
# A player that tells its place only now and then, with the real Get-MediaTime
$script:told = [pscustomobject]@{ Position = [timespan]::FromSeconds(100); EndTime = [timespan]::FromSeconds(4000); LastUpdatedTime = [DateTimeOffset]::Now.AddSeconds(-20) }
$script:status = 'Playing'; $script:asked = @(); $script:answers = $null
$session = New-Object psobject
$session | Add-Member ScriptMethod GetTimelineProperties { $script:told }
$session | Add-Member ScriptMethod GetPlaybackInfo { [pscustomobject]@{ PlaybackStatus = $script:status; PlaybackRate = 1.0 } }
$slow = [pscustomobject]@{ Name = 'Slow'; Playing = $true; Session = $session }
function Set-MediaTime($Player, [double]$Seconds) { $script:asked += [math]::Round($Seconds); if ($null -ne $script:answers) { $script:told = [pscustomobject]@{ Position = [timespan]::FromSeconds($script:answers); EndTime = $script:told.EndTime; LastUpdatedTime = [DateTimeOffset]::Now.AddMilliseconds(5) } }; $true }
Check 'the place now: what it told, and the time since then' ([math]::Round((Get-MediaTime $slow).At)) '120'
$script:status = 'Paused'; Check 'paused, no time goes by' ([math]::Round((Get-MediaTime $slow).At)) '100'; $script:status = 'Playing'
Check 'a jump it has not told yet is no mistake' (Move-Media $slow 'seek +30') 'Going to 2:30.'
[void](Move-Media $slow 'seek +30')
Check 'the next jump counts from the new place, not from the old one' "$($script:asked[0]) $($script:asked[1] -in 181, 182, 183)" '150 True'
$script:answers = 600; Check 'told at once' (Move-Media $slow 'seek 600') 'Now at 10:00.'
Check 'and what it tells counts again' ([math]::Round((Get-MediaTime $slow).At)) '600'
$script:answers = 5; Check 'it told another place: it did not jump' "$(Move-Media $slow 'seek 900')" ''
# Another place in the video, shuffle and repeat
$script:time = [pscustomobject]@{ At = 100.0; Length = 4000.0 }; $script:stuck = $false
function Get-MediaTime { $script:time }
function Set-MediaTime($Player, [double]$Seconds) { $script:orders += "$($Player.Name) at $Seconds"; if (-not $script:stuck) { $script:time.At = $Seconds }; $true }
function Test-MediaMove($Player, $What) { $What -match '^seek' -or $Player.Name -match 'Spotify' }
function Set-MediaMode($Player, $What) { $script:orders += "$($Player.Name) $What"; -not $script:deaf }
Check 'a clock never runs ahead' "$(Get-ClockText 59.7) $(Get-ClockText 3599.9)" '0:59 59:59'
Check 'go to 1 hour' (Order 'seek 3600' '' $two) 'SpotifyAB.SpotifyMusic!Spotify at 3600|Now at 1:00:00.|'
Check 'skip 30 seconds, in Brave' (Order 'seek +30' 'brave' $two) 'Brave at 3630|Now at 1:00:30.|'
Check 'back' (Order 'seek -10' 'brave' $two) 'Brave at 3620|Now at 1:00:20.|'
Check 'never past the end' (Order 'seek +900' 'brave' $two) 'Brave at 3998|Now at 1:06:38.|'
Check 'longer than the video' (Order 'seek 7200' 'brave' $two) '|This is only 1:06:40 long, so I stayed where it was.|'
Check 'from the beginning, and it plays again' (Order 'seek 0' 'brave' $two) 'Brave at 0,Brave play|From the beginning.|'
Check 'never before the beginning' (Order 'seek -10' 'brave' $two) 'Brave at 0|Now at 0:00.|'
$script:stuck = $true; Check 'a player that says yes and stays' (Order 'seek 600' 'brave' $two) 'Brave at 600||seek 600'; $script:stuck = $false
Check 'nothing plays' (Order 'seek 600' '' @()) '||seek 600'
$other = (P 'Brave' $true), (P 'Spotify' $false)
Check 'shuffle goes to the player that can' (Order 'shuffle on' '' $other) 'Spotify shuffle on|Shuffle is on.|'
Check 'repeat this song' (Order 'repeat one' 'Spotify' $other) 'Spotify repeat one|This one plays again and again now.|'
Check 'nobody can repeat' (Order 'repeat one' 'brave' $other) '||repeat one'
Check 'two orders' (Order 'play','volume +10' '' @(P 'Brave' $false)) 'Brave play|It plays again. The volume is 20.|'
Check 'no player: left for the AI' (Order 'pause','volume 40' 'spotify' @(P 'Brave' $true)) '|The volume of That app is 40.|pause'
$script:deaf = $true; Check 'a player that does not obey: left too' (Order 'next' '' $two) 'SpotifyAB.SpotifyMusic!Spotify next||next'
$script:AssistantDryRun = $true; Check 'a dry run changes nothing' "$(Order 'volume 5') $($script:sound.Level)" '|Would do: volume 5.| 20'
foreach ($c in @(@('red', 'Red', 'Seedhe Maut', $true), @('read by Seedhe Maut', 'Red', 'Seedhe Maut', $true), @('believer', 'Believer', 'Imagine Dragons', $true), @('kesariya', 'Kesariya (From "Brahmastra")', 'Arijit Singh', $true),
        @('namastute', 'Namastute - Live', 'Seedhe Maut', $true), @('seedhe maut', 'Red', 'Seedhe Maut', $true), @('song by seedhe maut', 'Red', 'Seedhe Maut', $true), @('believer', 'Red', 'Seedhe Maut', $false), @('thunder', 'Believer', 'Imagine Dragons', $false), @('', 'Red', 'x', $false),
        @('step by step by whitney houston', 'Step', 'Vampire Weekend', $false), @('steps by abba', 'Step By Me', 'Someone', $false), @('perfect day', 'Perfect', 'Ed Sheeran', $false), @('perfect ed sheeran', 'Perfect', 'Ed Sheeran', $true), @('perfect by ed shearan', 'Perfect', 'Ed Sheeran', $true), @('the song perfect', 'Perfect', 'Ed Sheeran', $true), @('hello', 'Yellow', 'Coldplay', $false))) {
    Check "the same song: '$($c[0])' and '$($c[1])'" (Test-SameSong $c[0] $c[1] $c[2]) $c[3]
}
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
