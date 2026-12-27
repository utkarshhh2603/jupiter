# Tests for media.ps1. No player is touched. The volume is only read, never changed.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'media.ps1')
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
Check 'sound on' "$(Order 'unmute') $($script:sound.Mute)" '|The sound of the laptop is on, volume 10.| False'
$two = (P 'Brave' $false), (P 'SpotifyAB.SpotifyMusic!Spotify' $true)
Check 'pause goes to the one that plays' (Order 'pause' '' $two) 'SpotifyAB.SpotifyMusic!Spotify pause|Paused.|'
Check 'pause Brave leaves Spotify alone' (Order 'pause' 'brave' $two) '|Nothing is playing.|'
Check 'play while something plays' (Order 'play' '' $two) '|It is already playing.|'
Check 'continue in Brave' (Order 'play' 'brave' $two) 'Brave play|It plays again.|'
Check 'next goes to the one that plays' (Order 'next' '' $two) 'SpotifyAB.SpotifyMusic!Spotify next|Next one.|'
Check 'continue uses the last player' (Order 'play' '' @((P 'Brave' $false), (P 'Spotify' $false))) 'Brave play|It plays again.|'
Check 'two orders' (Order 'play','volume +10' '' @(P 'Brave' $false)) 'Brave play|It plays again. The volume is 20.|'
Check 'no player: left for the AI' (Order 'pause','volume 40' 'spotify' @(P 'Brave' $true)) '|The volume is 40.|pause'
$script:deaf = $true; Check 'a player that does not obey: left too' (Order 'next' '' $two) 'SpotifyAB.SpotifyMusic!Spotify next||next'
$script:AssistantDryRun = $true; Check 'a dry run changes nothing' "$(Order 'volume 5') $($script:sound.Level)" '|Would do: volume 5.| 40'
foreach ($c in @(@('red', 'Red', 'Seedhe Maut', $true), @('read by Seedhe Maut', 'Red', 'Seedhe Maut', $true), @('believer', 'Believer', 'Imagine Dragons', $true), @('kesariya', 'Kesariya (From "Brahmastra")', 'Arijit Singh', $true),
        @('namastute', 'Namastute - Live', 'Seedhe Maut', $true), @('seedhe maut', 'Red', 'Seedhe Maut', $true), @('song by seedhe maut', 'Red', 'Seedhe Maut', $true), @('believer', 'Red', 'Seedhe Maut', $false), @('thunder', 'Believer', 'Imagine Dragons', $false), @('', 'Red', 'x', $false),
        @('step by step by whitney houston', 'Step', 'Vampire Weekend', $false), @('steps by abba', 'Step By Me', 'Someone', $false), @('perfect day', 'Perfect', 'Ed Sheeran', $false), @('perfect ed sheeran', 'Perfect', 'Ed Sheeran', $true), @('perfect by ed shearan', 'Perfect', 'Ed Sheeran', $true), @('the song perfect', 'Perfect', 'Ed Sheeran', $true), @('hello', 'Yellow', 'Coldplay', $false))) {
    Check "the same song: '$($c[0])' and '$($c[1])'" (Test-SameSong $c[0] $c[1] $c[2]) $c[3]
}
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
