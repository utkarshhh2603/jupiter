# Quick things without the AI: pages, YouTube's own pages, windows, the laptop (brightness, battery, time, screenshot) and the camera.
# Dot-source it after apps.ps1. Every function returns Ok and Message. Keep this file ASCII. Nothing here leaves this computer.
#
#   - a button is found by its name with Windows UI Automation, and pressed without the mouse
#   - keys go only to a window that is in front, checked right before each one, and never letters
#   - the camera is used only when the person's own words ask for it (grammar.py, and ConvertTo-BrainCommands in brain.ps1)

# ---- Pages ----

# The window to scroll or to go back in: the one of the app that was named, else the one in front, else the topmost of Brave,
# YouTube and Spotify. Never a blocked app.
function Get-VaPageWindow([string]$Id, [switch]$Browser) {
    $apps = @((Get-VaData).apps)
    if ($Id) {
        $app = Get-VaApp $Id
        $w = Find-VaOpenWindow $app -OrTab
        if (-not $w -and $app.launch.tab) { $w = Show-VaHiddenTab (Get-VaApp $app.launch.in).title $app.launch.title }
        return $w
    }
    $fits = { param($w) $w -and $w.Class -ne '#32770' -and -not (Get-VaBlocked $w.ProcessName) -and ($apps | Where-Object { $_.windows -contains $w.ProcessName -and (-not $Browser -or $_.launch.kind -eq 'browser') }) }
    $front = Get-VaWindow (Get-VaFrontHandle)
    if (& $fits $front) { return $front }
    foreach ($h in Get-VaTopWindows) {
        $w = Get-VaWindow $h
        if ((& $fits $w) -and -not (Test-VaMinimized $h) -and ($apps | Where-Object { $_.whole -and -not $_.chat -and $_.windows -contains $w.ProcessName })) { return $w }
    }
}
function Test-VaMinimized([long]$Handle) { [VoiceApps.Native]::IsIconic([IntPtr]$Handle) }
function Send-VaAppCommand([long]$Handle, [int]$Command) { [VoiceApps.Native]::AppCommand([IntPtr]$Handle, $Command) }

# The largest part of the window that can be scrolled, or nothing. Percent: where it is. View: how much of it is seen, in percent.
function Get-VaScroll([long]$Handle) {
    Initialize-VaButtons
    $u = [Windows.Automation.AutomationElement]; $s = [Windows.Automation.ScrollPattern]
    $want = New-Object Windows.Automation.PropertyCondition $s::VerticallyScrollableProperty, $true
    $best = $null; $size = 0
    foreach ($e in @($u::FromHandle([IntPtr]$Handle).FindAll([Windows.Automation.TreeScope]::Descendants, $want))) {
        $r = $e.Current.BoundingRectangle; $p = $null
        if ($e.Current.IsOffscreen -or $r.IsEmpty -or $r.Width * $r.Height -le $size -or -not $e.TryGetCurrentPattern($s::Pattern, [ref]$p)) { continue }
        $best = $p; $size = $r.Width * $r.Height
    }
    if ($best) { [pscustomobject]@{ Percent = $best.Current.VerticalScrollPercent; View = $best.Current.VerticalViewSize; Pattern = $best } }
}
function Set-VaScroll($Scroll, [double]$Percent) { $Scroll.Pattern.SetScrollPercent(-1, $Percent) }

function Move-VaPage([long]$Handle, [string]$Do, [int]$N) {
    [void](Wait-VaFront $Handle 1)   # it is what the person looks at from now on
    $s = Get-VaScroll $Handle
    if ($s) {
        $screens = if ($N) { 0.85 * $N } else { 0.35 }   # a little less than a screen, so that the last line is still there
        $step = if ($s.View -lt 100) { 100 * $screens * $s.View / (100 - $s.View) } else { 0 }
        $to = switch ($Do) { 'top' { 0 } 'bottom' { 100 } 'up' { $s.Percent - $step } 'down' { $s.Percent + $step } }
        $to = [math]::Max([double]0, [math]::Min([double]100, [double]$to))   # never rounded: one percent of a long page is many screens
        if ($Do -in 'top', 'up' -and $s.Percent -le 0.01) { return New-VaResult $true 'This is the top already.' }
        if ($Do -in 'bottom', 'down' -and $s.Percent -ge 99.99) { return New-VaResult $true 'This is the end already.' }
        Set-VaScroll $s $to
        return New-VaResult $true $(switch ($Do) { 'top' { 'At the top.' } 'bottom' { 'At the end.' } default { "Scrolled $Do." } })
    }
    # A window that does not tell where it can be scrolled: the keys for it, but never in a box to type in.
    if (-not (Wait-VaFront $Handle 3) -or -not (Wait-VaModifier)) { return New-VaResult $false 'I could not bring that window to the front. Click on it first.' }
    if ((Get-VaFocus).Type -in 'Edit', 'ComboBox', 'Custom', '') { return New-VaResult $false 'I see nothing to scroll here. Click on the page first.' }
    $key = @{ up = 0x21; down = 0x22; top = 0x24; bottom = 0x23 }[$Do]
    foreach ($i in 1..[math]::Max(1, $N)) { if ((Get-VaFrontHandle) -ne $Handle) { return New-VaResult $false 'Another window came to the front, so I stopped.' }; [void](Send-VaKey $key ($Do -in 'top', 'bottom')) }
    New-VaResult $true $(if ($Do -in 'up', 'down') { "Scrolled $Do." } else { "At the $Do." })
}

# The tabs of a browser window in their order, not what a page calls a tab. On: the one that is shown.
function Get-VaTabs([long]$Handle) {
    foreach ($t in Get-VaElements $Handle 'TabItem') {
        try { if ($t.Element.Current.ClassName -cnotmatch '^\w*Tab$') { continue } } catch { continue }
        $p = $null
        $on = $t.Element.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern, [ref]$p) -and $p.Current.IsSelected
        [pscustomobject]@{ On = $on; Element = $t.Element }
    }
}
function Switch-VaTab([long]$Handle, [string]$Which) {
    $tabs = @(Get-VaTabs $Handle)
    if (-not $tabs) { return New-VaResult $false 'I see no tabs. Is a video in full screen?' }
    if ($tabs.Count -eq 1) { return New-VaResult $false 'There is only one tab.' }
    $now = [Array]::IndexOf(@($tabs | ForEach-Object { [bool]$_.On }), $true)
    $to = switch -Regex ($Which) { '^next' { ($now + 1) % $tabs.Count } '^previous' { ($now - 1 + $tabs.Count) % $tabs.Count } 'last$' { $tabs.Count - 1 } '(\d+)$' { [int]$Matches[1] - 1 } }
    if ($to -lt 0 -or $to -ge $tabs.Count) { return New-VaResult $false "There are only $($tabs.Count) tabs." }
    if (-not (Invoke-VaElement $tabs[$to])) { return New-VaResult $false 'That tab did not react.' }
    [void](Wait-VaFront $Handle 2)
    New-VaResult $true "Tab $($to + 1) of $($tabs.Count)."
}

# $Do: up, down, top, bottom, back, forward, refresh, "next tab", "previous tab", "tab 2", "tab last", "reopen tab", "zoom in", "zoom out",
# "zoom normal", "skip ad", "subtitles on", "subtitles off", "next short", "previous short". $N: how far; 0 is a little.
function Invoke-Page {
    param([string]$Do, [int]$N = 1, [string]$Id)
    try {
        if ($script:AssistantDryRun) { return New-VaResult $true "Would do on the page: $Do." }
        if ($Do -match '^(faster|slower|normal speed|speed [\d.]+)$') { return Set-VideoSpeed $Do $N $Id }
        if ($Do -match ' (ad|short)$|^subtitles') { return Invoke-VideoButton $Do $Id }
        $scroll = $Do -in 'up', 'down', 'top', 'bottom'
        $w = Get-VaPageWindow $Id -Browser:(-not $scroll -and $Do -notmatch '^zoom')
        if ($Do -eq 'back' -and (-not $w -or -not $Id) -and (Get-FrontApp) -eq 'spotify') { $w = Get-VaPageWindow 'spotify' }
        if (-not $w) { return New-VaResult $false "I see no open page$(if ($Id) { " in $((Get-VaApp $Id).title)" })." }
        $h = $w.Handle
        if ($scroll) { return Move-VaPage $h $Do $N }
        if ($Do -match 'tab' -and $Do -ne 'reopen tab') { return Switch-VaTab $h $Do }
        if ($w.ProcessName -eq 'Spotify.exe' -and $Do -in 'back', 'forward') {
            $b = Find-VaButton $h "^go $Do$" 2
            if (-not $b -or -not $b.Enabled -or -not (Invoke-VaButton $b)) { return New-VaResult $false "Spotify has no page to go $Do to." }
            return New-VaResult $true "I went $Do."
        }
        if ($Do -in 'back', 'forward', 'refresh') {
            if ($Do -ne 'refresh') {
                $b = Find-VaButton $h "^$Do$" 1
                if ($b -and -not $b.Enabled) { return New-VaResult $false "There is no page to go $Do to in this tab." }
            }
            # The same message as from the back key of a keyboard, only for this window.
            [void](Send-VaAppCommand $h @{ back = 1; forward = 2; refresh = 3 }[$Do])
            return New-VaResult $true $(if ($Do -eq 'refresh') { 'I loaded the page again.' } else { "I went $Do." })
        }
        if (-not (Wait-VaFront $h 3) -or -not (Wait-VaModifier)) { return New-VaResult $false 'I could not bring that window to the front. Click on it first.' }
        if ($Do -eq 'reopen tab') { [void](Send-VaShiftKey 0x54); return New-VaResult $true 'I opened the tab again that was closed last.' }
        $key = @{ 'zoom in' = 0xBB; 'zoom out' = 0xBD; 'zoom normal' = 0x30 }[$Do]
        if (-not $key) { return New-VaResult $false 'I do not know that.' }
        foreach ($i in 1..[math]::Max(1, $N)) { if ((Get-VaFrontHandle) -ne $h) { return New-VaResult $false 'Another window came to the front, so I stopped.' }; [void](Send-VaKey $key $true) }
        New-VaResult $true $(switch ($Do) { 'zoom in' { 'Bigger.' } 'zoom out' { 'Smaller.' } default { 'The normal size again.' } })
    } catch { New-VaResult $false "That did not work on this page: $($_.Exception.Message)" }
}
# Ctrl+Shift with a key, for the tab that was closed last.
function Send-VaShiftKey([int]$Vk) { [VoiceApps.Native]::SendShiftKey([uint16]$Vk) }

# The speed of a YouTube video, with YouTube's own keys: > is one step of 0.25 faster, < one slower. Nothing tells the speed of now,
# so a certain speed goes down to the slowest (0.25) first and up from there. Never while a text box is in use: the keys would be typed.
function Send-VaUpperKey([int]$Vk) { [VoiceApps.Native]::SendUpperKey([uint16]$Vk) }
function Set-VideoSpeed([string]$Do, [int]$N, [string]$Id) {
    $w = Find-VaOpenWindow (Get-VaApp 'youtube')
    if (-not $w) { return New-VaResult $false 'I can change the speed only of a YouTube video, and I see none.' }
    $h = $w.Handle
    if (-not (Find-VaButton $h '^(play|pause|replay)\b' 1.5)) { return New-VaResult $false 'I see no video on this YouTube page. Open one first.' }
    if (-not (Wait-VaFront $h 3) -or -not (Wait-VaModifier)) { return New-VaResult $false 'I could not bring that window to the front. Click on it first.' }
    if ((Get-VaFocus).Type -in 'Edit', 'ComboBox') { return New-VaResult $false 'A text box is in use on that page. Click on the video first, then say it again.' }
    $down = 0xBC; $up = 0xBE
    $speed = if ($Do -eq 'normal speed') { 1.0 } elseif ($Do -match '^speed ([\d.]+)$') { [math]::Min(2.0, [math]::Max(0.25, [math]::Round([double]::Parse($Matches[1], [Globalization.CultureInfo]::InvariantCulture) * 4) / 4)) }
    $keys = if ($null -ne $speed) { @($down) * 8 + @($up) * [int](($speed - 0.25) * 4) } else { @($(if ($Do -eq 'faster') { $up } else { $down })) * [math]::Min(4, [math]::Max(1, $N)) }
    foreach ($k in $keys) {
        if ((Get-VaFrontHandle) -ne $h) { return New-VaResult $false 'Another window came to the front, so I stopped. The speed may be wrong now: say "normal speed".' }
        [void](Send-VaUpperKey $k); Start-Sleep -Milliseconds 40
    }
    New-VaResult $true $(if ($null -ne $speed) { if ($speed -eq 1) { 'Normal speed.' } else { "Speed $($speed.ToString([Globalization.CultureInfo]::InvariantCulture))." } } else { "A step $Do." })
}

# The buttons of the YouTube page: skip the ad, subtitles, the next Short.
$script:vaAdSeconds = 6   # an ad can be skipped after about 5 seconds
function Invoke-VideoButton([string]$Do, [string]$Id) {
    $w = if ($Id) { Get-VaPageWindow $Id } else { Find-VaOpenWindow (Get-VaApp 'youtube') }
    if (-not $w -and $Do -match '^subtitles') { $w = Get-VaPageWindow '' -Browser }
    if (-not $w) { return New-VaResult $false 'I see no YouTube page.' }
    $h = $w.Handle
    if ($Do -eq 'skip ad') {
        $b = Find-VaButton $h '^skip( ads?)?$' $script:vaAdSeconds
        if (-not $b -or -not (Invoke-VaButton $b)) { return New-VaResult $false 'I see no button to skip an ad. Some ads cannot be skipped.' }
        return New-VaResult $true 'I skipped the ad.'
    }
    if ($Do -match '^(next|previous) short$') {
        $b = Find-VaButton $h "^$($Matches[1]) video$" 1.5
        if (-not $b -or -not $b.Enabled -or -not (Invoke-VaButton $b)) { return New-VaResult $false 'I see no other Short here. Say "Jupiter, open YouTube Shorts" first.' }
        return New-VaResult $true $(if ($Do -match '^next') { 'The next Short.' } else { 'The Short before.' })
    }
    $on = $Do -eq 'subtitles on'
    $names = '^(subtitles|closed captions|captions)'
    $b = Find-VaButton $h $names 2
    if (-not $b) { return New-VaResult $false 'I see no button for subtitles here. Is a video open?' }
    if (-not $b.Enabled -or $b.Name -match 'unavailable') { return New-VaResult $false 'This video has no subtitles.' }
    if ($b.On -eq $on) { return New-VaResult $true "The subtitles are $(if ($on) { 'on' } else { 'off' }) already." }
    if (-not (Invoke-VaButton $b)) { return New-VaResult $false 'The button for subtitles did not react.' }
    $clock = [Diagnostics.Stopwatch]::StartNew()
    do { Start-Sleep -Milliseconds 150; $b = Find-VaButton $h $names 0 } while ((-not $b -or $b.On -ne $on) -and $clock.Elapsed.TotalSeconds -lt 1.5)
    if (-not $b -or $b.On -ne $on) { return New-VaResult $false 'I pressed the button for subtitles, but nothing changed.' }
    New-VaResult $true "The subtitles are $(if ($on) { 'on' } else { 'off' })."
}

# YouTube's own pages: home, shorts, subscriptions, history, later, liked. The addresses are fixed in apps.json.
function Open-YouTubePage {
    param([string]$Page)
    try {
        $youtube = Get-VaApp 'youtube'
        $address = [string]$youtube.launch.pages.$Page
        if (-not $address) { return New-VaResult $false 'I do not know that page of YouTube.' }
        $name = @{ home = 'The home page of YouTube'; shorts = 'YouTube Shorts'; subscriptions = 'The page of your subscriptions'; history = 'Your YouTube history'; later = 'Your Watch later list'; liked = 'The list of your liked videos' }[$Page]
        if ($script:AssistantDryRun) { return New-VaResult $true "Would open: $name." }
        $o = Open-App -Id 'youtube' -Reuse
        if (-not $o.Ok) { return $o }
        $h = @(Get-VaTopWindows | Where-Object { Test-VaAppWindow $youtube (Get-VaWindow $_) '' -New })[0]
        if (-not $h -or -not (Wait-VaYouTube $h 8) -or -not (Wait-VaFront $h 3)) { return New-VaResult $false 'The YouTube page did not load.' }
        $title = { (Get-VaTitle $h) -replace (Get-VaApp $youtube.launch.in).launch.title, '' -replace '\p{Cf}', '' -replace '^\(\d+\) ', '' }
        $old = & $title
        if ($Page -eq 'home' -and $old -eq 'YouTube') { return New-VaResult $true "$name is open." }
        if (-not (Set-VaAddress $h $address)) { return New-VaResult $false 'I could not go to that page. Click on the YouTube window first.' }
        $clock = [Diagnostics.Stopwatch]::StartNew()
        do { Start-Sleep -Milliseconds 150; $now = & $title } while ($now -ceq $old -and $clock.Elapsed.TotalSeconds -lt $script:vaPageSeconds)
        # The same page again keeps its title.
        if ($now -ceq $old -and $old -notmatch @{ home = '^YouTube$'; shorts = 'shorts|^YouTube$'; subscriptions = '^Subscriptions'; history = 'history'; later = '^Watch later'; liked = '^Liked' }[$Page]) { return New-VaResult $false "$name did not open. Is the internet working?" }
        New-VaResult $true "$name is open."
    } catch { New-VaResult $false "That page did not open: $($_.Exception.Message)" }
}

# ---- Windows ----

function Set-VaShow([long]$Handle, [int]$How) { [void][VoiceApps.Native]::ShowWindow([IntPtr]$Handle, $How) }
function Set-VaDesktop([bool]$Show) { $s = New-Object -ComObject Shell.Application; if ($Show) { $s.MinimizeAll() } else { $s.UndoMinimizeALL() } }

# Half of the screen that the window is on. Windows gives windows an invisible border, so that is taken into account.
function Initialize-VaHalf {
    if ('VoiceApps.Half' -as [type]) { return }
    Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
namespace VoiceApps {
    public static class Half {
        [StructLayout(LayoutKind.Sequential)] struct Rect { public int L, T, R, B; }
        [StructLayout(LayoutKind.Sequential)] struct Info { public int Size; public Rect Monitor, Work; public uint Flags; }
        [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out Rect r);
        [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int t, uint flags);
        [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h, uint flags);
        [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr h, ref Info i);
        [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr c);
        [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int attr, out Rect value, int size);
        // True when the window is where it should be. It can be wider: some programs have a smallest size.
        public static bool Put(IntPtr h, bool right) {
            IntPtr old = SetThreadDpiAwarenessContext(new IntPtr(-4));
            try {
                Info i = new Info(); i.Size = Marshal.SizeOf(typeof(Info));
                if (!GetMonitorInfo(MonitorFromWindow(h, 2), ref i)) return false;
                Rect w, seen;
                if (!GetWindowRect(h, out w) || DwmGetWindowAttribute(h, 9, out seen, Marshal.SizeOf(typeof(Rect))) != 0) return false;
                int half = (i.Work.R - i.Work.L) / 2, x = right ? i.Work.L + half : i.Work.L, l = seen.L - w.L, t = seen.T - w.T;
                SetWindowPos(h, IntPtr.Zero, x - l, i.Work.T - t, half + l + (w.R - seen.R), i.Work.B - i.Work.T + t + (w.B - seen.B), 0x0014);   // stays where it is in the pile, takes no keyboard
                System.Threading.Thread.Sleep(150);
                if (DwmGetWindowAttribute(h, 9, out seen, Marshal.SizeOf(typeof(Rect))) != 0) return false;
                if (right && seen.R > i.Work.R + 8) { SetWindowPos(h, IntPtr.Zero, i.Work.R - (seen.R - seen.L) - l, i.Work.T - t, 0, 0, 0x0015); System.Threading.Thread.Sleep(100); DwmGetWindowAttribute(h, 9, out seen, Marshal.SizeOf(typeof(Rect))); }
                return Math.Abs(right ? seen.R - i.Work.R : seen.L - i.Work.L) <= 8;
            } finally { if (old != IntPtr.Zero) SetThreadDpiAwarenessContext(old); }
        }
    }
}
'@
}
function Set-VaHalf([long]$Handle, [bool]$Right) { Initialize-VaHalf; [VoiceApps.Half]::Put([IntPtr]$Handle, $Right) }

# $Do: left, right: half of the screen; front: brings it to the front; other: the window that was in front before; minimize, maximize, restore; desktop: all windows away; undo: all of them back. $Id: an app, or '' for the window in front.
function Set-WindowState {
    param([string]$Do, [string]$Id)
    try {
        if ($script:AssistantDryRun) { return New-VaResult $true "Would do with the window: $Do$(if ($Id) { " $Id" })." }
        if ($Do -eq 'desktop') { Set-VaDesktop $true; return New-VaResult $true 'This is the desktop. For your windows say "Jupiter, bring back the windows".' }
        if ($Do -eq 'undo') { Set-VaDesktop $false; return New-VaResult $true 'The windows are back.' }
        if ($Do -eq 'other') {
            $front = Get-VaFrontHandle
            $w = Get-VaTopWindows | Where-Object { $_ -ne $front -and -not (Test-VaMinimized $_) } | ForEach-Object { Get-VaWindow $_ } |
                Where-Object { $_ -and $_.Title -and $_.Class -notin 'Progman', 'WorkerW', 'Shell_TrayWnd' -and -not (Get-VaBlocked $_.ProcessName) } | Select-Object -First 1
            if (-not $w) { return New-VaResult $false 'I see no other window.' }
            if (Wait-VaFront $w.Handle 2) { return New-VaResult $true 'This is the other window.' }
            return New-VaResult $false 'The other window did not come to the front.'
        }
        if ($Id) {
            $app = Get-VaApp $Id
            $title = $app.title
            $w = Find-VaOpenWindow $app -OrTab
            if (-not $w -and $Do -in 'left', 'right', 'front') {   # opened first, like any other app
                $o = Open-App -Id $Id -Reuse
                if (-not $o.Ok -or $Do -eq 'front') { return $o }
                $w = Find-VaOpenWindow $app -OrTab
            }
            # Also a window that I may not use otherwise: here it is only moved out of the way.
            if (-not $w) { $w = Get-VaTopWindows | ForEach-Object { Get-VaWindow $_ } | Where-Object { $app.launch.kind -ne 'page' -and $app.windows -contains $_.ProcessName -and $_.Title } | Select-Object -First 1 }
            if (-not $w) { return New-VaResult $false "$title is not open." }
        } else {
            $w = Get-VaWindow (Get-VaFrontHandle); $title = 'The window'
            if (-not $w -or $w.Class -in 'Progman', 'WorkerW', 'Shell_TrayWnd') { return New-VaResult $false 'No window is in front.' }
            if ($Do -ne 'minimize' -and (Get-VaBlocked $w.ProcessName)) { return New-VaResult $false 'I leave that window alone.' }
        }
        $h = $w.Handle
        if ($Do -eq 'front') {
            if (Wait-VaFront $h 2) { return New-VaResult $true "$title is in front." }
            return New-VaResult $false "$title did not come to the front."
        }
        if ($Do -in 'left', 'right') {
            Set-VaShow $h 9   # out of its full size, or up from the taskbar
            [void](Wait-VaFront $h 2)
            if (Set-VaHalf $h ($Do -eq 'right')) { return New-VaResult $true "$title is on the $Do." }
            return New-VaResult $false "$title did not go to the $Do."
        }
        if ($Do -eq 'minimize' -and (Test-VaMinimized $h)) { return New-VaResult $true "$title is minimized already." }
        Set-VaShow $h @{ minimize = 6; maximize = 3; restore = 9 }[$Do]
        if ($Do -ne 'minimize') { [void](Wait-VaFront $h 2) }
        if ((Test-VaMinimized $h) -ne ($Do -eq 'minimize')) { return New-VaResult $false "$title did not react." }
        New-VaResult $true $(switch ($Do) { 'minimize' { "$title is minimized." } 'maximize' { "$title is big now." } default { "$title has its normal size." } })
    } catch { New-VaResult $false "That did not work with the window: $($_.Exception.Message)" }
}

# ---- The laptop ----

function Get-Brightness { [int](Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness -ErrorAction Stop | Where-Object Active | Select-Object -First 1).CurrentBrightness }
function Set-Brightness([int]$Level) {
    $m = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods -ErrorAction Stop | Where-Object Active | Select-Object -First 1
    [void](Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{ Timeout = [uint32]0; Brightness = [byte]$Level } -ErrorAction Stop)
}
function Get-Battery { Get-CimInstance Win32_Battery -ErrorAction Stop | Select-Object -First 1 }
$script:darkest = 5   # so that the screen can still be read

# A known folder of the person, such as "Screenshots" or "Camera Roll". It can be inside OneDrive.
function Get-PictureFolder([string]$Name) {
    $f = (New-Object -ComObject Shell.Application).NameSpace("shell:$Name")
    $path = if ($f) { [string]$f.Self.Path } else { Join-Path ([Environment]::GetFolderPath('MyPictures')) $Name }
    if (-not (Test-Path -LiteralPath $path)) { [void](New-Item -ItemType Directory -Force $path) }
    $path
}
# The whole screen as a picture, in real pixels.
function Save-Screen([string]$File) {
    Add-Type -AssemblyName System.Drawing
    if (-not ('VoiceApps.Pixels' -as [type])) {
        Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; namespace VoiceApps { public static class Pixels {
            [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr c); [DllImport("user32.dll")] public static extern int GetSystemMetrics(int n); } }'
    }
    $old = [VoiceApps.Pixels]::SetThreadDpiAwarenessContext([IntPtr]-4)
    try {
        $x, $y, $width, $height = 76, 77, 78, 79 | ForEach-Object { [VoiceApps.Pixels]::GetSystemMetrics($_) }
        $b = New-Object Drawing.Bitmap $width, $height
        $g = [Drawing.Graphics]::FromImage($b)
        try { $g.CopyFromScreen($x, $y, 0, 0, $b.Size); $b.Save($File, [Drawing.Imaging.ImageFormat]::Png) } finally { $g.Dispose(); $b.Dispose() }
    } finally { if ($old -ne [IntPtr]::Zero) { [void][VoiceApps.Pixels]::SetThreadDpiAwarenessContext($old) } }
}

# The screen as a video, without sound: screen_record.py, with what is installed for the voice anyway. It ends when it is asked to, when
# Jupiter closes, after an hour, or when the disk gets full. The file stays in Videos on this laptop.
$script:recorder = $null
$script:recordTest = ''      # the tests record a test picture instead of the screen
function Get-RecordFolder { Join-Path ([Environment]::GetFolderPath('MyVideos')) 'Screen recordings' }
function Start-ScreenRecording([double]$Minutes = 60) {
    if ($script:recorder -and -not $script:recorder.Process.HasExited) { return New-VaResult $true 'I am recording the screen already. To end it, say "Jupiter, stop recording".' }
    $folder = Get-RecordFolder
    if (-not (Test-Path -LiteralPath $folder)) { [void](New-Item -ItemType Directory -Force $folder) }
    $file = Join-Path $folder "Screen $((Get-Date).ToString('yyyy-MM-dd HHmmss', [Globalization.CultureInfo]::InvariantCulture)).mp4"
    $Minutes = [math]::Max(0.05, [math]::Min(60, $Minutes))
    $i = New-Object Diagnostics.ProcessStartInfo (Join-Path $PSScriptRoot 'voice-env\Scripts\python.exe'), "-W ignore `"$(Join-Path $PSScriptRoot 'screen_record.py')`" `"$file`" --minutes $($Minutes.ToString([Globalization.CultureInfo]::InvariantCulture))$($script:recordTest)"
    $i.UseShellExecute = $false; $i.RedirectStandardInput = $true; $i.RedirectStandardOutput = $true; $i.CreateNoWindow = $true
    $p = [Diagnostics.Process]::Start($i)
    $first = $p.StandardOutput.ReadLineAsync()
    if (-not $first.Wait(15000) -or $first.Result -ne 'recording') {
        $why = if ($first.IsCompleted) { [string]$first.Result }
        try { $p.Kill() } catch { }
        return New-VaResult $false $(if ($why -match 'disk is almost full') { 'The disk is almost full, so I do not record. Please free some space first.' } else { 'I could not record the screen.' })
    }
    $script:recorder = [pscustomobject]@{ Process = $p; File = $file; Last = $p.StandardOutput.ReadLineAsync() }
    New-VaResult $true "I am recording the screen, without sound$(if ($Minutes -lt 60) { ", for $(if ($Minutes -lt 1) { "$([int]($Minutes * 60)) seconds" } else { "$Minutes minutes" -replace '^1 minutes', '1 minute' })" }). To end it, say `"Jupiter, stop recording`"."
}
function Get-RecordedText($Recorder) {
    if ("$($Recorder.Last.Result)" -notmatch '^saved (\d+) ([\d.]+) (\w+)') { return New-VaResult $false 'The screen recording ended with an error. Please look in Videos, in the folder Screen recordings.' }
    $s = [int]$Matches[1]; $mb = [math]::Max(1, [math]::Round([double]::Parse($Matches[2], [Globalization.CultureInfo]::InvariantCulture))); $why = $Matches[3]
    $long = if ($s -lt 60) { "$s seconds" } else { "$([math]::Floor($s / 60)) min $($s % 60) s" }
    New-VaResult $true "$(if ($why -eq 'full') { 'The disk is almost full, so I ended the screen recording.' } else { 'The screen recording is saved.' }) It is in Videos, in the folder Screen recordings: $long, $mb MB."
}
function Stop-ScreenRecording {
    $r = $script:recorder; $script:recorder = $null
    if (-not $r) { return New-VaResult $false 'I am not recording the screen now.' }
    try { $r.Process.StandardInput.WriteLine('stop'); $r.Process.StandardInput.Close() } catch { }
    if (-not $r.Last.Wait(20000)) { return New-VaResult $false 'The screen recording is still being saved. Please look in Videos, in the folder Screen recordings.' }
    Get-RecordedText $r
}
# Called again and again: says so when a recording ended by itself.
function Step-ScreenRecording { if ($script:recorder -and $script:recorder.Last.IsCompleted) { $r = $script:recorder; $script:recorder = $null; Get-RecordedText $r } }

# Wi-Fi and Bluetooth: Windows' own switches, the same ones as in Settings.
function Initialize-VaRadio {
    if ($script:vaWaitRadio) { return }
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    [void][Windows.Devices.Radios.Radio, Windows.System.Devices, ContentType = WindowsRuntime]
    $script:vaWaitRadio = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
}
function Wait-VaRadio($Operation, [type]$Type) {
    $t = $script:vaWaitRadio.MakeGenericMethod($Type).Invoke($null, @($Operation))
    if (-not $t.Wait(6000)) { throw 'Windows did not answer' }
    $t.Result
}
function Get-VaRadio([string]$Kind) {
    Initialize-VaRadio
    Wait-VaRadio ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]]) | Where-Object { "$($_.Kind)" -eq $Kind } | Select-Object -First 1
}
function Set-VaRadio($Radio, [bool]$On) {
    [void](Wait-VaRadio ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus]))
    "$(Wait-VaRadio ($Radio.SetStateAsync($(if ($On) { 'On' } else { 'Off' }))) ([Windows.Devices.Radios.RadioAccessStatus]))" -eq 'Allowed'
}

function Initialize-VaPower {
    if ('VoiceApps.Power' -as [type]) { return }
    Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
namespace VoiceApps {
    public static class Power {
        [DllImport("user32.dll")] static extern bool LockWorkStation();
        [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
        [DllImport("powrprof.dll")] static extern bool GetPwrCapabilities([Out] byte[] all);
        [DllImport("powrprof.dll")] static extern byte SetSuspendState(byte hibernate, byte force, byte noWake);
        public static bool Lock() { return LockWorkStation(); }
        // Newer laptops have no "S3" sleep: they sleep when the screen goes off (Microsoft: Modern Standby).
        public static bool OldSleep { get { byte[] all = new byte[256]; return GetPwrCapabilities(all) && all[5] != 0; } }
        public static bool Sleep() {
            if (OldSleep) return SetSuspendState(0, 0, 0) != 0;
            return PostMessage(new IntPtr(0xFFFF), 0x0112, new IntPtr(0xF170), new IntPtr(2));
        }
    }
}
'@
}
function Invoke-VaPower([string]$Do) {
    Initialize-VaPower
    switch ($Do) {
        'lock' { [VoiceApps.Power]::Lock() }
        'sleep' { [VoiceApps.Power]::Sleep() }
        # Without /f, and with /t 0, which does not force either: a program with unsaved work can still hold it up.
        'shutdown' { & "$env:windir\System32\shutdown.exe" /s /t 0 | Out-Null; $LASTEXITCODE -eq 0 }
        'restart' { & "$env:windir\System32\shutdown.exe" /r /t 0 | Out-Null; $LASTEXITCODE -eq 0 }
    }
}

# $Do: "brightness 50", "brightness +20", "brightness -20", battery, time, date, screenshot, lock, "wifi off", "bluetooth on", wifi, bluetooth.
# sleep, shutdown and restart come here only after a yes and a countdown (assistant.ps1).
function Invoke-Laptop {
    param([string]$Do)
    try {
        if ($script:AssistantDryRun) { return New-VaResult $true "Would do: $Do." }
        $english = [Globalization.CultureInfo]::InvariantCulture
        if ($Do -match '^brightness ([+-]?)(\d+)$') {
            $sign = $Matches[1]; $to = [int]$Matches[2]
            try {
                $now = Get-Brightness
                if ($sign) { $to = if ($sign -eq '-') { $now - $to } else { $now + $to } }
                $to = [math]::Max($script:darkest, [math]::Min(100, $to))
                if ($to -eq $now) { return New-VaResult $true "The brightness is $now$(if ($now -eq 100) { ', the highest there is' } elseif ($now -eq $script:darkest) { ', the lowest I set, so that you can still see the screen' })." }
                Set-Brightness $to
                $script:levelWas = @{ What = 'brightness'; Level = $now }
            } catch { return New-VaResult $false 'This screen does not let me change its brightness.' }
            return New-VaResult $true "The brightness is $to$(if ($to -eq $script:darkest) { ', the lowest I set, so that you can still see the screen' })."
        }
        if ($Do -match '^(wifi|bluetooth)(?: (on|off))?$') {
            $kind = @{ wifi = 'WiFi'; bluetooth = 'Bluetooth' }[$Matches[1]]; $name = @{ wifi = 'Wi-Fi'; bluetooth = 'Bluetooth' }[$Matches[1]]; $want = $Matches[2]
            $r = Get-VaRadio $kind
            if (-not $r) { return New-VaResult $false "I see no $name in this laptop." }
            $is = "$($r.State)".ToLower()
            if ($is -eq 'disabled') { return New-VaResult $false "$name is switched off by a key of the laptop or by Windows, so I cannot change it." }
            if (-not $want) { return New-VaResult $true "$name is $is." }
            if ($is -eq $want) { return New-VaResult $true "$name is $want already." }
            if (-not (Set-VaRadio $r ($want -eq 'on'))) { return New-VaResult $false "Windows did not let me turn $name $want." }
            return New-VaResult $true "$name is $want.$(if ("$kind $want" -eq 'WiFi off') { ' Without internet I cannot ask the AI or play YouTube. To turn it on again, say "Jupiter, Wi-Fi on".' })"
        }
        if ($Do -in 'lock', 'sleep', 'shutdown', 'restart') {
            if (Invoke-VaPower $Do) { return New-VaResult $true @{ lock = 'The laptop is locked.'; sleep = 'Good night.'; shutdown = 'The laptop shuts down.'; restart = 'The laptop restarts.' }[$Do] }
            return New-VaResult $false 'Windows did not do that.'
        }
        switch ($Do) {
            'battery' {
                $b = Get-Battery
                if (-not $b) { return New-VaResult $false 'I see no battery in this computer.' }
                New-VaResult $true "The battery is at $($b.EstimatedChargeRemaining)%$(if ($b.BatteryStatus -eq 1) { ', and the charger is not in' } else { ', and the charger is in' })."
            }
            'time' { New-VaResult $true "It is $((Get-Date).ToString('h:mm tt', $english))." }
            'date' { New-VaResult $true "Today is $((Get-Date).ToString('dddd, d MMMM yyyy', $english))." }
            'screenshot' {
                $file = Join-Path (Get-PictureFolder 'Screenshots') "Screenshot $((Get-Date).ToString('yyyy-MM-dd HHmmss', $english)).png"
                Save-Screen $file
                New-VaResult $true 'I took a screenshot. It is in Pictures, in the folder Screenshots.'
            }
            { $_ -match '^record screen ?([\d.]*)$' } { $n = $Do -replace '^record screen ?', ''; if ($n) { Start-ScreenRecording ([double]::Parse($n, $english)) } else { Start-ScreenRecording } }
            'stop recording screen' { Stop-ScreenRecording }
            default { New-VaResult $false 'I do not know that.' }
        }
    } catch { New-VaResult $false "That did not work: $($_.Exception.Message)" }
}

# ---- The camera: only its own buttons in Windows' Camera app, and only when asked for ----

$script:vaCameraSeconds = 8
# The newest picture or video of Camera, to see whether there is a new one.
function Get-VaNewestCapture { Get-ChildItem -LiteralPath (Get-PictureFolder 'Camera Roll') -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc | Select-Object -Last 1 -ExpandProperty FullName }
function Wait-VaCapture([string]$Before) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    do { $now = Get-VaNewestCapture; if ($now -and $now -ne $Before) { return $true }; Start-Sleep -Milliseconds 300 } while ($clock.Elapsed.TotalSeconds -lt $script:vaCameraSeconds)
    $false
}
# $Do: photo, record, stop.
function Invoke-Camera {
    param([string]$Do)
    try {
        if ($script:AssistantDryRun) { return New-VaResult $true "Would do with the camera: $Do." }
        if ($Do -eq 'stop' -and $script:recorder) { return Stop-ScreenRecording }   # "stop recording" while the screen is recorded
        $camera = Get-VaApp 'camera'
        $stop = '^stop (taking|recording) (a )?video|^stop video recording'
        $w = Find-VaOpenWindow $camera
        if ($Do -eq 'stop') {
            $b = if ($w) { Find-VaButton $w.Handle $stop 1.5 }
            if (-not $b) { return New-VaResult $false 'The camera is not recording now.' }
            $before = Get-VaNewestCapture
            if (-not (Invoke-VaButton $b)) { return New-VaResult $false 'The camera did not react. Please stop it yourself: the red button.' }
            Start-Sleep -Milliseconds 500
            if (Find-VaButton $w.Handle $stop 0) { return New-VaResult $false 'It is still recording. Please stop it yourself: the red button.' }
            if ($before) { return New-VaResult $true 'The recording is over. The video is in Pictures, in the folder Camera Roll.' }
            return New-VaResult $true 'The recording is over.'
        }
        if (-not $w) {
            $o = Open-App -Id 'camera'
            if (-not $o.Ok) { return $o }
            $clock = [Diagnostics.Stopwatch]::StartNew()
            do { $w = Find-VaOpenWindow $camera; if (-not $w) { Start-Sleep -Milliseconds 300 } } while (-not $w -and $clock.Elapsed.TotalSeconds -lt $script:vaCameraSeconds)
            if (-not $w) { return New-VaResult $false 'Camera did not open.' }
        }
        $h = $w.Handle
        if (Test-VaMinimized $h) { [void](Wait-VaFront $h 3) }
        $kind = if ($Do -in 'photo', 'photo mode') { 'photo' } else { 'video' }
        $all = "^take (a )?$kind$|^(switch to )?$kind mode$|$stop"
        $b = Find-VaButton $h $all $script:vaCameraSeconds
        if ($b -and $b.Name -match $stop) { return New-VaResult $($Do -eq 'record') "The camera is recording a video$(if ($Do -eq 'photo') { ', so I took no picture' } else { ' already' }). To end it, say `"Jupiter, stop recording`"." }
        if ($b -and $b.Name -notmatch '^take') {   # the other button changes from pictures to videos and back
            if (-not (Invoke-VaButton $b)) { $b = $null } else { $b = Find-VaButton $h "^take (a )?$kind$" 4 }
        }
        if ($Do -like '* mode') { return New-VaResult ([bool]$b) $(if ($b) { "Camera is ready for a $kind." } else { 'I could not change that in Camera.' }) }
        if (-not $b -or -not $b.Enabled) { return New-VaResult $false "Camera shows no button to take a $kind. Is the camera covered, or used by another app?" }
        if ($Do -eq 'photo') {
            $before = Get-VaNewestCapture
            if (-not (Invoke-VaButton $b)) { return New-VaResult $false 'The button of Camera did not react.' }
            if (Wait-VaCapture $before) { return New-VaResult $true 'I took a picture. It is in Pictures, in the folder Camera Roll.' }
            return New-VaResult $false 'I pressed the button of Camera, but I see no new picture yet. Please look in Camera.'
        }
        # Right after a change to videos, Camera sometimes takes no press, or fails. So look whether it records, and try once more, with the space bar.
        $on = $null
        try { $on = (Invoke-VaButton $b) -and (Find-VaButton $h $stop 4) } catch { }
        if (-not $on -and -not (Find-VaButton $h $stop 1)) {
            $b = Find-VaButton $h '^take (a )?video$' 3
            if ($b -and $b.Enabled -and (Wait-VaFront $h 3) -and (Set-VaButtonFocus $b) -and (Get-VaFrontHandle) -eq $h) { [void](Send-VaKey 0x20 $false) }
            if (-not (Find-VaButton $h $stop 4)) { return New-VaResult $false 'Camera does not start to record. Please press its red button yourself, or close Camera and ask again.' }
        }
        New-VaResult $true 'The camera is recording, with sound. To end it, say "Jupiter, stop recording".'
    } catch { New-VaResult $false 'Camera did not react. Please close Camera and ask again.' }
}
