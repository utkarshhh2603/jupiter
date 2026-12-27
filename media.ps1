# The player and the volume, without the AI: the same controls that Windows shows next to the clock.
# Dot-source it. Invoke-Media -Do pause,'volume +10' [-App spotify] returns Ok, Message and Left: what no player did.

$script:mediaTypes = $null

# Windows' list of players (Spotify, a browser tab with a video ...).
function Initialize-Media {
    if ($script:mediaTypes) { return }
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $manager = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
    $wait = @([WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
    $script:mediaTypes = @{ Manager = $manager; Wait = $wait }
}
function Wait-Media($Operation, [type]$Type) {
    $task = $script:mediaTypes.Wait.MakeGenericMethod($Type).Invoke($null, @($Operation))
    if (-not $task.Wait(2000)) { throw 'the player did not answer' }
    $task.Result
}

# Every player: Name (the program's own name), Playing, and Session. The one Windows would use comes first.
function Get-MediaPlayers {
    Initialize-Media
    $m = Wait-Media ($script:mediaTypes.Manager::RequestAsync()) $script:mediaTypes.Manager
    $first = $m.GetCurrentSession()
    $all = @($m.GetSessions())
    if ($first) { $all = @($all | Where-Object { $_.SourceAppUserModelId -eq $first.SourceAppUserModelId }) + @($all | Where-Object { $_.SourceAppUserModelId -ne $first.SourceAppUserModelId }) }
    foreach ($s in $all) { [pscustomobject]@{ Name = [string]$s.SourceAppUserModelId; Playing = "$($s.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing'; Session = $s } }
}
# The song a player has now: Title, Artist and Playing, or nothing. Never logged.
function Get-MediaSong([string]$Program) {
    try {
        $p = @(Get-MediaPlayers | Where-Object { $_.Name -match $Program })[0]
        if (-not $p) { return }
        $type = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType = WindowsRuntime]
        $i = Wait-Media ($p.Session.TryGetMediaPropertiesAsync()) $type
        [pscustomobject]@{ Title = [string]$i.Title; Artist = [string]$i.Artist; Playing = $p.Playing }
    } catch { }
}
# How alike two texts are, from 0 to 1: letters in common, in order.
function Get-Likeness([string]$A, [string]$B) {
    if (-not $A -or -not $B) { return 0 }
    $row = New-Object 'int[]' ($B.Length + 1)
    foreach ($c in $A.ToCharArray()) {
        $last = 0
        for ($k = 1; $k -le $B.Length; $k++) { $old = $row[$k]; $row[$k] = if ($B[$k - 1] -eq $c) { $last + 1 } else { [math]::Max($row[$k], $row[$k - 1]) }; $last = $old }
    }
    2 * $row[$B.Length] / ($A.Length + $B.Length)
}
# Whether the words that were said can mean this song: "read by see the mout" is "Red" by Seedhe Maut.
function Test-SameSong([string]$Said, [string]$Title, [string]$Artist) {
    $plain = { param($t) ((($t -replace '\(.*?\)|\[.*?\]| - .*$', '').ToLowerInvariant() -replace "[^\w\u0900-\u097F]+", ' ') -replace '^(the|a) ', '').Trim() }
    $song = & $plain $Title
    $s = & $plain $Said
    $by = & $plain $Artist
    $all = @($s)
    # Without the singer, but a title can have the word "by" in it too.
    if ($s -match '^(.+) by (.+)$' -and (-not $by -or (Get-Likeness $Matches[2] $by) -ge 0.55)) { $all += $Matches[1] }
    foreach ($a in $all) {
        if (-not $a -or -not $song) { continue }
        if (" $song " -match " $([regex]::Escape($a)) ") { return $true }
        if (" $a " -match " $([regex]::Escape($song)) ") {
            # Other words next to the title must be the singer's: "Yellow Submarine" is not "Yellow".
            $rest = (" $a " -replace " $([regex]::Escape($song)) ", ' ').Trim() -split ' ' | Where-Object { $_ -and " $by song songs lyrics the of by from video " -notmatch " $([regex]::Escape($_)) " }
            if (-not $rest) { return $true }
            continue
        }
        # With "by" and another singer it must be closer.
        if ((Get-Likeness $a $song) -ge $(if ($a -match ' by ' -and $all.Count -eq 1) { 0.85 } else { 0.8 })) { return $true }
    }
    $s -match '^(songs? (by|of) )?(\S.*)$' -and $Artist -and $by -eq $Matches[3]
}
# Gives one player one order. $true when it took it.
function Send-MediaOrder($Player, [string]$What) {
    $s = $Player.Session
    $can = $s.GetPlaybackInfo().Controls
    if (($What -eq 'next' -and -not $can.IsNextEnabled) -or ($What -eq 'previous' -and -not $can.IsPreviousEnabled)) { return $false }
    $order = switch ($What) { 'play' { $s.TryPlayAsync() } 'pause' { $s.TryPauseAsync() } 'next' { $s.TrySkipNextAsync() } 'previous' { $s.TrySkipPreviousAsync() } }
    if (-not (Wait-Media $order ([bool]))) { return $false }
    if ($What -notin 'play', 'pause') { return $true }
    $clock = [Diagnostics.Stopwatch]::StartNew()   # some say yes and do nothing
    do {
        if (("$($s.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing') -eq ($What -eq 'play')) { return $true }
        Start-Sleep -Milliseconds 50
    } while ($clock.ElapsedMilliseconds -lt 1000)
    $false
}

# Where the player is now, in seconds, and how long the video or song is. Windows tells the place only from the last change, so the
# time since then is added.
# Some players tell their place only every 5 seconds. After a jump that is not told yet, it is counted from where the jump went.
$script:mediaJump = $null
function Get-MediaTime($Player) {
    $t = $Player.Session.GetTimelineProperties()
    $i = $Player.Session.GetPlaybackInfo()
    $at = $t.Position.TotalSeconds; $length = $t.EndTime.TotalSeconds
    if ("$($i.PlaybackStatus)" -eq 'Playing') {
        $since = ([DateTimeOffset]::Now - $t.LastUpdatedTime).TotalSeconds
        if ($since -gt 0 -and $since -lt 86400) { $at += $since * $(if ($i.PlaybackRate) { $i.PlaybackRate } else { 1 }) }
    }
    $j = $script:mediaJump
    if ($j -and $j.Name -eq $Player.Name -and $t.LastUpdatedTime -lt $j.When) { $at = $j.To + $(if ("$($i.PlaybackStatus)" -eq 'Playing') { ([DateTimeOffset]::Now - $j.When).TotalSeconds } else { 0 }) }
    if ($length -gt 0) { $at = [math]::Min($at, $length) }
    [pscustomobject]@{ At = $at; Length = $length; Told = $t.LastUpdatedTime }
}
function Set-MediaTime($Player, [double]$Seconds) { Wait-Media ($Player.Session.TryChangePlaybackPositionAsync([long]($Seconds * 10000000))) ([bool]) }
# What a player lets others do: seek, shuffle, repeat.
function Test-MediaMove($Player, [string]$What) {
    $can = $Player.Session.GetPlaybackInfo().Controls
    [bool]$(switch -Regex ($What) { '^seek' { $can.IsPlaybackPositionEnabled } '^shuffle' { $can.IsShuffleEnabled } '^repeat' { $can.IsRepeatEnabled } })
}
function Set-MediaMode($Player, [string]$What) {
    if ($What -match '^shuffle (on|off)$') { return Wait-Media ($Player.Session.TryChangeShuffleActiveAsync($Matches[1] -eq 'on')) ([bool]) }
    $mode = [Windows.Media.MediaPlaybackAutoRepeatMode, Windows.Media, ContentType = WindowsRuntime]
    Wait-Media ($Player.Session.TryChangeAutoRepeatModeAsync([enum]::Parse($mode, @{ 'repeat off' = 'None'; 'repeat one' = 'Track'; 'repeat on' = 'List' }[$What]))) ([bool])
}
function Get-ClockText([double]$Seconds) {
    $s = [int][math]::Floor([math]::Max([double]0, $Seconds))
    if ($s -ge 3600) { '{0}:{1:00}:{2:00}' -f [math]::Floor($s / 3600), ([math]::Floor($s / 60) % 60), ($s % 60) } else { '{0}:{1:00}' -f [math]::Floor($s / 60), ($s % 60) }
}
# "seek 3600", "seek +30", "seek -10", "shuffle on", "repeat one". What to tell the person, or nothing when the player did not do it.
function Move-Media($Player, [string]$What) {
    if ($What -notmatch '^seek ([+-]?)(\d+)$') {
        if (-not (Set-MediaMode $Player $What)) { return }
        return @{ 'shuffle on' = 'Shuffle is on.'; 'shuffle off' = 'Shuffle is off.'; 'repeat one' = 'This one plays again and again now.'; 'repeat on' = 'Repeat is on.'; 'repeat off' = 'Repeat is off.' }[$What]
    }
    $sign = $Matches[1]; $to = [double]$Matches[2]
    $now = Get-MediaTime $Player
    if (-not $sign -and $now.Length -gt 0 -and $to -ge $now.Length) { return "This is only $(Get-ClockText $now.Length) long, so I stayed where it was." }
    if ($sign) { $to = if ($sign -eq '-') { $now.At - $to } else { $now.At + $to } }
    if ($now.Length -gt 0) { $to = [math]::Min($to, $now.Length - 2) }
    $to = [math]::Max([double]0, [double]$to)
    $script:mediaJump = $null; $when = [DateTimeOffset]::Now
    if (-not (Set-MediaTime $Player $to)) { return }
    if ($What -eq 'seek 0' -and -not $Player.Playing) { [void](Send-MediaOrder $Player 'play') }
    $clock = [Diagnostics.Stopwatch]::StartNew()   # some say yes and do nothing
    do {
        $now = Get-MediaTime $Player
        if ([math]::Abs($now.At - $to) -lt 4) { return $(if ($What -eq 'seek 0') { 'From the beginning.' } else { "Now at $(Get-ClockText $to)." }) }
        Start-Sleep -Milliseconds 100
    } while ($clock.ElapsedMilliseconds -lt 1500)
    # It said yes and has not told its place since then: it goes there. When it did tell, and it is another place, it did not jump.
    if ($now.Told -and $now.Told -lt $when) {
        $script:mediaJump = @{ Name = $Player.Name; To = $to; When = $when }
        if ($What -eq 'seek 0') { 'Going to the beginning.' } else { "Going to $(Get-ClockText $to)." }
    }
}

function Initialize-MediaVolume {
    if ('VoiceMedia.Volume' -as [type]) { return }
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace VoiceMedia {
    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class DeviceEnumerator { }
    [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDeviceEnumerator { int EnumAudioEndpoints(int flow, int mask, out IntPtr devices); int GetDefaultAudioEndpoint(int flow, int role, out IDevice device); }
    [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDevice { int Activate(ref Guid id, int context, IntPtr settings, [MarshalAs(UnmanagedType.IUnknown)] out object found); }
    [ComImport, Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IEndpointVolume {
        int RegisterControlChangeNotify(IntPtr n); int UnregisterControlChangeNotify(IntPtr n); int GetChannelCount(out uint n);
        int SetMasterVolumeLevel(float level, ref Guid context); int SetMasterVolumeLevelScalar(float level, ref Guid context);
        int GetMasterVolumeLevel(out float level); int GetMasterVolumeLevelScalar(out float level);
        int SetChannelVolumeLevel(uint n, float level, ref Guid context); int SetChannelVolumeLevelScalar(uint n, float level, ref Guid context);
        int GetChannelVolumeLevel(uint n, out float level); int GetChannelVolumeLevelScalar(uint n, out float level);
        int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, ref Guid context); int GetMute([MarshalAs(UnmanagedType.Bool)] out bool mute);
    }
    [ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISessionManager { int GetAudioSessionControl(IntPtr a, int b, out IntPtr c); int GetSimpleAudioVolume(IntPtr a, int b, out IntPtr c); int GetSessionEnumerator(out ISessions sessions); }
    [ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISessions { int GetCount(out int count); int GetSession(int n, [MarshalAs(UnmanagedType.IUnknown)] out object session); }
    [ComImport, Guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISession {
        int GetState(out int state); int GetDisplayName(out IntPtr name); int SetDisplayName(IntPtr name, IntPtr context); int GetIconPath(out IntPtr path); int SetIconPath(IntPtr path, IntPtr context);
        int GetGroupingParam(out Guid group); int SetGroupingParam(IntPtr group, IntPtr context); int RegisterAudioSessionNotification(IntPtr n); int UnregisterAudioSessionNotification(IntPtr n);
        int GetSessionIdentifier(out IntPtr id); int GetSessionInstanceIdentifier(out IntPtr id); int GetProcessId(out uint id);
    }
    [ComImport, Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISimpleVolume { int SetMasterVolume(float level, ref Guid context); int GetMasterVolume(out float level); int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, ref Guid context); int GetMute([MarshalAs(UnmanagedType.Bool)] out bool mute); }
    // The sound of one program, as in the volume mixer of Windows. The laptop's own volume stays as it is.
    public class AppSound {
        ISimpleVolume sound; static Guid none = Guid.Empty;
        public static AppSound[] Find(string program) {
            var found = new System.Collections.Generic.List<AppSound>();
            IDevice device; object manager; ISessions all; int count; Guid id = typeof(ISessionManager).GUID;
            Marshal.ThrowExceptionForHR(((IDeviceEnumerator)new DeviceEnumerator()).GetDefaultAudioEndpoint(0, 1, out device));
            Marshal.ThrowExceptionForHR(device.Activate(ref id, 23, IntPtr.Zero, out manager));
            Marshal.ThrowExceptionForHR(((ISessionManager)manager).GetSessionEnumerator(out all));
            Marshal.ThrowExceptionForHR(all.GetCount(out count));
            for (int i = 0; i < count; i++) {
                object one; uint pid;
                if (all.GetSession(i, out one) != 0 || ((ISession)one).GetProcessId(out pid) != 0 || pid == 0) continue;
                try { using (var p = System.Diagnostics.Process.GetProcessById((int)pid)) if (System.Text.RegularExpressions.Regex.IsMatch(p.ProcessName, "^(?:" + program + ")$", System.Text.RegularExpressions.RegexOptions.IgnoreCase)) found.Add(new AppSound { sound = (ISimpleVolume)one }); }
                catch (ArgumentException) { }   // that program has ended
            }
            return found.ToArray();
        }
        public int Level { get { float x; Marshal.ThrowExceptionForHR(sound.GetMasterVolume(out x)); return (int)Math.Round(x * 100); }
            set { Marshal.ThrowExceptionForHR(sound.SetMasterVolume(Math.Max(0, Math.Min(100, value)) / 100f, ref none)); } }
        public bool Mute { get { bool x; Marshal.ThrowExceptionForHR(sound.GetMute(out x)); return x; }
            set { Marshal.ThrowExceptionForHR(sound.SetMute(value, ref none)); } }
    }
    // The volume of whatever plays the sound right now: the speakers, or a headset.
    public static class Volume {
        static IEndpointVolume Now() {
            IDevice device; object found; Guid id = typeof(IEndpointVolume).GUID;
            Marshal.ThrowExceptionForHR(((IDeviceEnumerator)new DeviceEnumerator()).GetDefaultAudioEndpoint(0, 1, out device));
            Marshal.ThrowExceptionForHR(device.Activate(ref id, 23, IntPtr.Zero, out found));
            return (IEndpointVolume)found;
        }
        static Guid none = Guid.Empty;
        public static int Level { get { float x; Marshal.ThrowExceptionForHR(Now().GetMasterVolumeLevelScalar(out x)); return (int)Math.Round(x * 100); }
            set { Marshal.ThrowExceptionForHR(Now().SetMasterVolumeLevelScalar(Math.Max(0, Math.Min(100, value)) / 100f, ref none)); } }
        public static bool Mute { get { bool x; Marshal.ThrowExceptionForHR(Now().GetMute(out x)); return x; }
            set { Marshal.ThrowExceptionForHR(Now().SetMute(value, ref none)); } }
    }
}
'@
}
# Small functions of their own, so the tests can put made-up ones in their place.
function Get-MediaVolume { Initialize-MediaVolume; [pscustomobject]@{ Level = [VoiceMedia.Volume]::Level; Mute = [VoiceMedia.Volume]::Mute } }
function Set-MediaVolume([int]$Level) { Initialize-MediaVolume; [VoiceMedia.Volume]::Level = $Level }
function Set-MediaMute([bool]$Mute) { Initialize-MediaVolume; [VoiceMedia.Volume]::Mute = $Mute }

# The sound of one program: objects with Level and Mute. None when it has not played anything since it was opened.
function Get-AppSound([string]$Program) { Initialize-MediaVolume; [VoiceMedia.AppSound]::Find($Program) }
$script:appsOff = @{}   # the programs that were muted by name: a plain "unmute" turns them on again too
# "Mute Spotify": only Spotify, never the whole laptop.
function Set-AppSound([string]$What, [string]$Program, [string]$Title) {
    $all = @(Get-AppSound $Program)
    if (-not $all) { return "$Title makes no sound now, so I changed nothing. For the whole laptop leave out its name, for example: `"Jupiter, mute`"." }
    if ($What -match '^volume \+' -and -not @($all | Where-Object { $_.Level -lt 100 -or $_.Mute })) {
        return "$Title is at its loudest already. To make the whole laptop louder, say `"Jupiter, volume up`"."
    }
    if ($What -match '^volume ([+-]?)(\d+)$') {
        $sign = $Matches[1]; $to = [int]$Matches[2]
        if ($sign) { $to = ($all | ForEach-Object Level | Measure-Object -Maximum).Maximum + $(if ($sign -eq '-') { -$to } else { $to }) }
        $to = [int][math]::Max(0, [math]::Min(100, $to))
        foreach ($s in $all) { $s.Level = $to; if ($sign -ne '-' -and $to) { $s.Mute = $false } }
        $told = "The volume of $Title is $to."
        if ($to) { $script:appsOff.Remove($Program) } else { $script:appsOff[$Program] = $Title }
        if (-not $to) { $told += " To hear it again, say `"Jupiter, unmute $Title`"." }
    }
    elseif ($What -eq 'mute') { foreach ($s in $all) { $s.Mute = $true }; $script:appsOff[$Program] = $Title; return "The sound of $Title is off. To hear it again, say `"Jupiter, unmute $Title`"." }
    else { foreach ($s in $all) { $s.Mute = $false; if ($s.Level -lt 5) { $s.Level = 100 } }; $script:appsOff.Remove($Program); $told = "The sound of $Title is on." }
    if ($What -ne 'volume 0' -and (Get-MediaVolume).Mute) { $told += ' The laptop itself is still silent: say "Jupiter, unmute".' }
    $told
}
# $Program: how the player's name must look, for "pause Spotify". Without it: the one that plays, or the one used last.
# $Title: the name of that program for the person.
function Invoke-Media {
    param([string[]]$Do, [string]$Program, [string]$Title = 'That app')
    if ($script:AssistantDryRun) { return [pscustomobject]@{ Ok = $true; Message = "Would do: $($Do -join ', ')."; Left = @() } }
    $told = @(); $left = @(); $ok = $true
    foreach ($what in $Do) {
        try {
            if ($Program -and $what -match '^(volume|mute|unmute)') { $told += Set-AppSound $what $Program $Title }
            elseif ($what -match '^volume ([+-]?)(\d+)$') {
                $to = [int]$Matches[2]
                $sign = $Matches[1]
                if ($sign) { $to = (Get-MediaVolume).Level + $(if ($sign -eq '-') { -$to } else { $to }) }
                $to = [math]::Max(0, [math]::Min(100, $to))
                $was = (Get-MediaVolume).Level
                Set-MediaVolume $to
                if ($was -ne $to) { $script:levelWas = @{ What = 'volume'; Level = $was } }
                if ($sign -ne '-' -and $to) { Set-MediaMute $false }   # louder, but still silent, helps nobody
                $told += "The volume is $to$(if ((Get-MediaVolume).Mute) { ', and the sound is off' })."
            }
            elseif ($what -eq 'mute') { Set-MediaMute $true; $told += 'The sound of the laptop is off.' }
            elseif ($what -eq 'unmute') { Set-MediaMute $false; foreach ($p in @($script:appsOff.Keys)) { [void](Set-AppSound 'unmute' $p $script:appsOff[$p]); $script:appsOff.Remove($p) }; $told += "The sound of the laptop is on, volume $((Get-MediaVolume).Level)." }
            elseif ($what -match '^(seek|shuffle|repeat) ') {
                $all = @(Get-MediaPlayers | Where-Object { (-not $Program -or $_.Name -match $Program) -and (Test-MediaMove $_ $what) })
                $player = @(@($all | Where-Object { $_.Playing }) + $all)[0]
                $say = if ($player) { Move-Media $player $what }
                if ($say) { $told += $say } else { $left += $what }
            }
            else {
                $players = @(Get-MediaPlayers | Where-Object { -not $Program -or $_.Name -match $Program })
                $wanted = @($players | Where-Object { $_.Playing -ne ($what -eq 'play') })   # to pause: one that plays. To play: one that does not
                if (-not $players) { $left += $what }
                elseif ($what -eq 'pause' -and -not $wanted) { $told += 'Nothing is playing.' }
                elseif ($what -eq 'play' -and @($players | Where-Object { $_.Playing })) { $told += 'It is already playing.' }
                else {
                    $player = @($wanted + $players)[0]
                    if (Send-MediaOrder $player $what) { $told += switch ($what) { 'play' { 'It plays again.' } 'pause' { 'Paused.' } 'next' { 'Next one.' } 'previous' { 'Previous one.' } } }
                    else { $left += $what }
                }
            }
        } catch {
            if ($what -match 'volume|mute') { $ok = $false; $told += "I could not change the sound: $($_.Exception.Message)" } else { $left += $what }
        }
    }
    [pscustomobject]@{ Ok = $ok; Message = $told -join ' '; Left = $left }
}
