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

# $Program: how the player's name must look, for "pause Spotify". Without it: the one that plays, or the one used last.
function Invoke-Media {
    param([string[]]$Do, [string]$Program)
    if ($script:AssistantDryRun) { return [pscustomobject]@{ Ok = $true; Message = "Would do: $($Do -join ', ')."; Left = @() } }
    $told = @(); $left = @(); $ok = $true
    foreach ($what in $Do) {
        try {
            if ($what -match '^volume ([+-]?)(\d+)$') {
                $to = [int]$Matches[2]
                $sign = $Matches[1]
                if ($sign) { $to = (Get-MediaVolume).Level + $(if ($sign -eq '-') { -$to } else { $to }) }
                $to = [math]::Max(0, [math]::Min(100, $to))
                Set-MediaVolume $to
                if ($sign -ne '-' -and $to) { Set-MediaMute $false }   # louder, but still silent, helps nobody
                $told += "The volume is $to$(if ((Get-MediaVolume).Mute) { ', and the sound is off' })."
            }
            elseif ($what -eq 'mute') { Set-MediaMute $true; $told += 'The sound of the laptop is off.' }
            elseif ($what -eq 'unmute') { Set-MediaMute $false; $told += "The sound of the laptop is on, volume $((Get-MediaVolume).Level)." }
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
