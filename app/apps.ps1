# Opens apps, types and edits for the voice assistant. Dot-source it: it only defines functions.
# See CONTRACT.md. Keep this file ASCII: Windows PowerShell 5.1 misreads other characters.
#
# Privacy rules carried out here:
#   - only the fixed targets in apps.json are started. Spoken words reach a command line only as the end of a web
#     address or Spotify link from apps.json, with everything but letters and digits written as %xx
#   - it types only into a window it opened itself, and checks that before every character
#   - browsers run as a guest in a folder of their own, apart from your normal browser
#   - it never types into a password box
# Apps with "whole" in apps.json (Brave with YouTube, Spotify, WhatsApp) are different:
# there it uses their own signed-in windows, also the ones that they opened.
if (-not ('VoiceApps.Native' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
namespace VoiceApps {
    [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk, wScan; public uint dwFlags, time; public IntPtr dwExtraInfo; }
    // MOUSEINPUT is the largest member, so it sets the size Windows expects (40 bytes on 64-bit).
    [StructLayout(LayoutKind.Explicit)] public struct InputUnion { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
    [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public InputUnion u; }

    public static class Native {
        public static bool Blocked = false;   // the tests set this, so that nothing can ever be sent
        const uint KEYUP = 2, UNICODE = 4, EXTENDED = 1;
        delegate bool EnumProc(IntPtr h, IntPtr p);
        [StructLayout(LayoutKind.Sequential)] struct LASTINPUT { public uint cbSize, dwTime; }
        [StructLayout(LayoutKind.Sequential)] struct GUITHREAD { public uint cbSize, flags; public IntPtr active, focus, capture, menu, move, caret; public int l, t, r, b; }
        [DllImport("user32.dll", SetLastError = true)] static extern uint SendInput(uint n, INPUT[] inputs, int size);
        [DllImport("user32.dll")] static extern uint MapVirtualKey(uint code, uint type);
        [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr p);
        [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, EnumProc cb, IntPtr p);
        [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
        [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
        [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint cmd);
        [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref LASTINPUT i);
        [DllImport("user32.dll")] static extern bool GetGUIThreadInfo(uint thread, ref GUITHREAD i);
        [DllImport("user32.dll")] static extern short GetAsyncKeyState(int vk);
        [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int attr, out int value, int size);
        [DllImport("shell32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern IntPtr CommandLineToArgvW(string s, out int n);
        [DllImport("kernel32.dll")] static extern IntPtr LocalFree(IntPtr p);
        [DllImport("shell32.dll")] static extern int SHGetKnownFolderPath([MarshalAs(UnmanagedType.LPStruct)] Guid id, uint flags, IntPtr token, out IntPtr path);
        [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
        [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
        [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
        [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
        [DllImport("user32.dll")] public static extern uint GetClipboardSequenceNumber();

        static INPUT Key(ushort vk, ushort scan, uint flags) {
            INPUT i = new INPUT(); i.type = 1; i.u.ki.wVk = vk; i.u.ki.wScan = scan; i.u.ki.dwFlags = flags; return i;
        }
        // One character: one UTF-16 unit, or the two units of a surrogate pair, each pressed and released.
        public static INPUT[] CharInputs(string unit) {
            List<INPUT> a = new List<INPUT>();
            foreach (char c in unit) { a.Add(Key(0, c, UNICODE)); a.Add(Key(0, c, UNICODE | KEYUP)); }
            return a.ToArray();
        }
        // A normal key, with Ctrl held if asked.
        public static INPUT[] KeyInputs(ushort vk, bool ctrl) {
            List<INPUT> a = new List<INPUT>();
            uint ext = vk == 0x2E || vk >= 0x21 && vk <= 0x28 ? EXTENDED : 0;   // Delete, Page Up, Page Down, End, Home and the arrows
            ushort s = (ushort)MapVirtualKey(vk, 0), cs = (ushort)MapVirtualKey(0x11, 0);
            if (ctrl) a.Add(Key(0x11, cs, 0));
            a.Add(Key(vk, s, ext)); a.Add(Key(vk, s, ext | KEYUP));
            if (ctrl) a.Add(Key(0x11, cs, KEYUP));
            return a.ToArray();
        }
        static bool Send(INPUT[] a) {
            if (Blocked) throw new InvalidOperationException("Sending keys is switched off.");
            return SendInput((uint)a.Length, a, Marshal.SizeOf(typeof(INPUT))) == a.Length;
        }
        public static bool SendChar(string unit) { return Send(CharInputs(unit)); }
        public static bool SendKey(ushort vk, bool ctrl) {
            bool ok = Send(KeyInputs(vk, ctrl));
            if (!ok && ctrl) Send(new INPUT[] { Key(0x11, (ushort)MapVirtualKey(0x11, 0), KEYUP) });  // never leave Ctrl held
            return ok;
        }
        // Shift and a key, for the speed of a YouTube video.
        public static bool SendUpperKey(ushort vk) {
            ushort s = (ushort)MapVirtualKey(0x10, 0), k = (ushort)MapVirtualKey(vk, 0);
            INPUT[] up = { Key(vk, k, KEYUP), Key(0x10, s, KEYUP) };
            if (Send(new INPUT[] { Key(0x10, s, 0), Key(vk, k, 0), up[0], up[1] })) return true;
            Send(up); return false;
        }
        // Ctrl+Shift and a key. All of them are let go, also when only some could be pressed.
        public static bool SendShiftKey(ushort vk) {
            ushort c = (ushort)MapVirtualKey(0x11, 0), s = (ushort)MapVirtualKey(0x10, 0), k = (ushort)MapVirtualKey(vk, 0);
            INPUT[] up = { Key(vk, k, KEYUP), Key(0x10, s, KEYUP), Key(0x11, c, KEYUP) };
            if (Send(new INPUT[] { Key(0x11, c, 0), Key(0x10, s, 0), Key(vk, k, 0), up[0], up[1], up[2] })) return true;
            Send(up); return false;
        }
        public static string Title(IntPtr h) { StringBuilder s = new StringBuilder(1024); GetWindowText(h, s, 1024); return s.ToString(); }
        public static string ClassOf(IntPtr h) { StringBuilder s = new StringBuilder(256); GetClassName(h, s, 256); return s.ToString(); }
        public static int Pid(IntPtr h) { uint p; GetWindowThreadProcessId(h, out p); return (int)p; }
        // Store apps live inside a frame owned by ApplicationFrameHost. This finds the app itself.
        public static int AppPid(IntPtr h) {
            int frame = Pid(h), found = frame;
            EnumChildWindows(h, delegate(IntPtr c, IntPtr p) {
                if (ClassOf(c) != "Windows.UI.Core.CoreWindow" || Pid(c) == frame) return true;
                found = Pid(c); return false;
            }, IntPtr.Zero);
            return found;
        }
        [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
        public static bool Close(IntPtr h) { return PostMessage(h, 0x10, IntPtr.Zero, IntPtr.Zero); }  // WM_CLOSE: the same as its X button
        public static bool AppCommand(IntPtr h, int command) { return PostMessage(h, 0x319, h, (IntPtr)(command << 16)); }  // WM_APPCOMMAND: 1 back, 2 forward, 3 load again
        public static IntPtr Owner(IntPtr h) { return GetWindow(h, 4); }
        // Visible main windows: no dialogs that belong to another window, and none that Windows keeps hidden.
        public static long[] TopWindows() {
            List<long> all = new List<long>();
            EnumWindows(delegate(IntPtr h, IntPtr p) {
                int cloaked;
                if (IsWindowVisible(h) && Owner(h) == IntPtr.Zero && (DwmGetWindowAttribute(h, 14, out cloaked, 4) != 0 || cloaked == 0)) all.Add(h.ToInt64());
                return true;
            }, IntPtr.Zero);
            return all.ToArray();
        }
        public static long Focus(IntPtr h) {
            uint p; GUITHREAD g = new GUITHREAD(); g.cbSize = (uint)Marshal.SizeOf(typeof(GUITHREAD));
            return GetGUIThreadInfo(GetWindowThreadProcessId(h, out p), ref g) ? g.focus.ToInt64() : 0;
        }
        public static uint LastInput() { LASTINPUT i = new LASTINPUT(); i.cbSize = 8; GetLastInputInfo(ref i); return i.dwTime; }
        // Ctrl, Alt or a Windows key held by the person would turn typed letters into shortcuts.
        public static bool ModifierHeld() { foreach (int k in new int[] { 0x11, 0x12, 0x5B, 0x5C }) if ((GetAsyncKeyState(k) & 0x8000) != 0) return true; return false; }
        public static string[] Arguments(string commandLine) {
            if (String.IsNullOrEmpty(commandLine)) return new string[0];
            int n; IntPtr p = CommandLineToArgvW(commandLine, out n);
            if (p == IntPtr.Zero) return new string[0];
            string[] a = new string[n];
            for (int i = 0; i < n; i++) a[i] = Marshal.PtrToStringUni(Marshal.ReadIntPtr(p, i * IntPtr.Size));
            LocalFree(p); return a;
        }
        public static string DownloadsFolder() {
            IntPtr p; string s = null;
            if (SHGetKnownFolderPath(new Guid("374DE290-123F-4565-9164-39C4925E467B"), 0, IntPtr.Zero, out p) == 0) s = Marshal.PtrToStringUni(p);
            Marshal.FreeCoTaskMem(p); return s;
        }
    }

    // Windows UI Automation, only the calls used here. Methods must stay in the order of
    // UIAutomationClient.idl. The .NET version is not used: inside PowerShell it does not see
    // that a classic text box holds a password.
    [ComImport, Guid("ce4ae76a-e717-4c98-81ea-47371d028eb6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IRanges { int Length(); IRange GetElement(int i); }
    [ComImport, Guid("a543cc6a-f4ae-494b-8239-c814481187a8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IRange {
        IRange Clone(); void _1(); void _2(); void _3(); void _4(); void _5(); void _6(); void _7(); void _8();
        [return: MarshalAs(UnmanagedType.BStr)] string GetText(int max);
        void _10();
        int MoveEndpointByUnit(int endpoint, int unit, int count);
        void MoveEndpointByRange(int endpoint, IRange range, int target);
    }
    [ComImport, Guid("32eba289-3583-42c9-9c59-3b6d9a1e9b6a"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ITextPattern { void _0(); void _1(); IRanges GetSelection(); }
    [ComImport, Guid("d22108aa-8ac5-49a5-837b-37bbb3d7591e"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IElement {
        void _0(); void _1(); void _2(); void _3(); void _4(); void _5(); void _6();
        [return: MarshalAs(UnmanagedType.Struct)] object GetCurrentPropertyValue(int id);
        void _8(); void _9(); void _10(); void _11(); void _12();
        [return: MarshalAs(UnmanagedType.IUnknown)] object GetCurrentPattern(int id);
    }
    [ComImport, Guid("30cbe57d-d9d0-452a-ab13-7ac5ac4825ee"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAutomation { void _0(); void _1(); void _2(); IElement ElementFromHandle(IntPtr h); void _4(); IElement GetFocusedElement(); }

    public class FocusInfo { public bool IsPassword; public int Type; public string Name; }
    public class TextInfo { public string Text; public bool Selected; }
    public static class Reader {
        static IAutomation automation;
        // Zero means: the box that has the keyboard.
        static IElement Find(IntPtr h) {
            if (automation == null) automation = (IAutomation)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("ff48dba4-60ef-4201-aa87-54103eef594e")));
            return h == IntPtr.Zero ? automation.GetFocusedElement() : automation.ElementFromHandle(h);
        }
        public static FocusInfo Focus(IntPtr h) {
            IElement e = Find(h);
            if (e == null) return null;
            FocusInfo f = new FocusInfo();
            f.IsPassword = true.Equals(e.GetCurrentPropertyValue(30019));
            f.Type = Convert.ToInt32(e.GetCurrentPropertyValue(30003));
            f.Name = e.GetCurrentPropertyValue(30005) + " " + e.GetCurrentPropertyValue(30011);
            return f;
        }
        // The text just before the caret, and whether something is selected. Null when the app does not tell.
        public static TextInfo Before(IntPtr h, int count) {
            IElement e = Find(h);
            ITextPattern p = e == null ? null : e.GetCurrentPattern(10014) as ITextPattern;
            IRanges all = p == null ? null : p.GetSelection();
            if (all == null || all.Length() != 1) return null;
            IRange selection = all.GetElement(0), range = selection.Clone();
            range.MoveEndpointByRange(1, selection, 0);
            range.MoveEndpointByUnit(0, 0, -count);
            TextInfo t = new TextInfo();
            t.Text = range.GetText(-1); t.Selected = !String.IsNullOrEmpty(selection.GetText(1));
            return t;
        }
    }
}
'@
}

$script:vaData = $null                                 # apps.json
$script:vaOwned = New-Object System.Collections.ArrayList   # the windows the assistant opened
$script:vaPending = $null                              # an app that was started but has no window yet
$script:vaLast = $null                                 # the window used last for typing
$script:vaCleanClip = $null                            # clipboard number after our own copy or cut
$script:vaCharDelay = 15                               # milliseconds between characters
$script:vaOpenSeconds = 12                             # how long to wait for a new window
$script:vaCloseSeconds = 3                             # how long to wait for a window to go away
$script:vaDataRoot = Join-Path $env:LOCALAPPDATA 'VoiceAssistant'      # guest browser folders
$script:vaNoteRoot = Join-Path $env:USERPROFILE 'Voice notes'          # not in Documents: OneDrive may copy that online
# Never started, whatever apps.json says.
$script:vaNeverStart = 'cmd|powershell|powershell_ise|pwsh|wt|windowsterminal|bash|wsl|mintty|wscript|cscript|mshta|rundll32|regsvr32|regedit|reg|mmc|msiexec|python|pythonw|py|node|mstsc|taskmgr|control|schtasks|sc|net'

# ---- Small helpers. The tests replace the ones that touch the desktop. ----

function New-VaResult([bool]$Ok, [string]$Message) { [pscustomobject]@{ Ok = $Ok; Message = $Message } }
function Get-VaData {
    if (-not $script:vaData) {
        $script:vaData = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'apps.json'), [Text.Encoding]::UTF8) | ConvertFrom-Json
    }
    $script:vaData
}
function Get-VaApp([string]$Id) { foreach ($a in (Get-VaData).apps) { if ($a.id -eq $Id) { return $a } } }
# A website from the list "sites" in apps.json, and its browser with the site's link in place of the search link.
function Get-VaSite([string]$Id) { foreach ($s in (Get-VaData).sites) { if ($s.id -eq $Id) { return $s } } }
function Get-VaSiteApp($Site, [string]$Query) {
    $app = (Get-VaApp $Site.in).PSObject.Copy()
    $app.launch = $app.launch.PSObject.Copy()
    $app.launch.search = if ($Query -and $Site.search) { $Site.search } else { $Site.url }
    $app
}
# The topmost window of the browser that shows this website right now.
function Find-VaSiteWindow($Site) {
    $app = Get-VaApp $Site.in
    foreach ($h in Get-VaTopWindows) { $w = Get-VaWindow $h; if ((Test-VaAppWindow $app $w '') -and ($w.Title -replace $app.launch.title, '') -match $Site.page) { return $w } }
}
function Get-VaBlocked([string]$ProcessName) { foreach ($b in (Get-VaData).blocked) { if ($b.windows -contains $ProcessName) { return $b } } }

function Get-VaFrontHandle { [VoiceApps.Native]::GetForegroundWindow().ToInt64() }
function Get-VaTopWindows { [VoiceApps.Native]::TopWindows() }
function Get-VaTitle([long]$Handle) { [VoiceApps.Native]::Title([IntPtr]$Handle) }
function Get-VaOwner([long]$Handle) { [VoiceApps.Native]::Owner([IntPtr]$Handle).ToInt64() }
function Get-VaFocusHandle([long]$Handle) { [VoiceApps.Native]::Focus([IntPtr]$Handle) }
function Get-VaLastInput { [VoiceApps.Native]::LastInput() }
function Get-VaClipNumber { [VoiceApps.Native]::GetClipboardSequenceNumber() }
function Test-VaModifier { [VoiceApps.Native]::ModifierHeld() }
function Send-VaChar([string]$Unit) { [VoiceApps.Native]::SendChar($Unit) }
function Send-VaClose([long]$Handle) { [VoiceApps.Native]::Close([IntPtr]$Handle) }
function Send-VaKey([int]$Vk, [bool]$Ctrl) { [VoiceApps.Native]::SendKey([uint16]$Vk, $Ctrl) }
function Start-VaProcess([string]$Exe, [string]$Arguments) {
    if ($Arguments) { Start-Process -FilePath $Exe -ArgumentList $Arguments -WorkingDirectory $env:USERPROFILE }
    else { Start-Process -FilePath $Exe -WorkingDirectory $env:USERPROFILE }
}
function Test-VaStoreApp([string]$AppId) {
    $folder = (New-Object -ComObject Shell.Application).NameSpace('shell:AppsFolder')
    [bool]($folder -and $folder.ParseName($AppId))
}
function Get-VaCommandLine([int]$ProcessId) {
    try { [string](Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -Property CommandLine -ErrorAction Stop).CommandLine } catch { '' }
}
function Test-VaOfficeSignedIn {
    $key = 'HKCU:\Software\Microsoft\Office\16.0\Common\Identity\Identities'
    (Test-Path $key) -and @(Get-ChildItem $key).Count -gt 0
}
function Test-VaGuestAllowed([string]$Policy) {
    foreach ($root in 'HKLM:', 'HKCU:') {
        $key = "$root\SOFTWARE\Policies\$Policy"
        if ((Test-Path $key) -and (Get-Item $key).GetValue('BrowserGuestModeEnabled', 1) -eq 0) { return $false }
    }
    $true
}
# What is known about one window. Null when it is gone.
function Get-VaWindow([long]$Handle) {
    $h = [IntPtr]$Handle
    if (-not $Handle -or -not [VoiceApps.Native]::IsWindow($h)) { return }
    $app = [VoiceApps.Native]::AppPid($h)
    $name = ''; $started = ''
    try { $p = [Diagnostics.Process]::GetProcessById($app); $name = $p.ProcessName + '.exe'; $started = [string]$p.StartTime.Ticks } catch { }
    [pscustomobject]@{ Handle = $Handle; ProcessId = [VoiceApps.Native]::Pid($h); AppProcessId = $app; ProcessName = $name
        Started = $started; Title = [VoiceApps.Native]::Title($h); Class = [VoiceApps.Native]::ClassOf($h) }
}
# The box that has the keyboard: what kind it is and whether it holds a password.
function Get-VaFocus {
    $f = $null
    try { $f = [VoiceApps.Reader]::Focus([IntPtr]::Zero) } catch { }
    if (-not $f) { return [pscustomobject]@{ Known = $false; IsPassword = $false; Type = ''; Name = '' } }
    $types = @{ 50003 = 'ComboBox'; 50004 = 'Edit'; 50025 = 'Custom'; 50030 = 'Document'; 50032 = 'Window'; 50033 = 'Pane' }
    [pscustomobject]@{ Known = $true; IsPassword = $f.IsPassword; Type = $(if ($types[$f.Type]) { $types[$f.Type] } else { 'Other' }); Name = $f.Name }
}
function Get-VaTextBefore([int]$Count) { try { [VoiceApps.Reader]::Before([IntPtr]::Zero, $Count) } catch { } }

# ---- Which windows belong to the assistant ----

function Test-VaBrowserOurs([string]$CommandLine, [string]$Folder, [string]$Mode) {
    $found = [VoiceApps.Native]::Arguments($CommandLine)
    ($found -contains "--user-data-dir=$Folder") -and ($found -contains $Mode)
}
# -New: the window has just come up, so a page may not have its title yet.
function Test-VaAppWindow($App, $Window, [string]$Mode, [switch]$New) {
    if (-not $Window -or -not $Window.Title -or $Window.Class -eq '#32770') { return $false }
    if ($App.windows -notcontains $Window.ProcessName) { return $false }
    if ($App.launch.tab) {   # an ordinary tab of your browser: the one that its window shows now. A new one first shows its address
        $browser = Get-VaApp $App.launch.in
        $title = $Window.Title -replace $browser.launch.title, ''
        return (Test-VaAppWindow $browser $Window '') -and ($title -match $App.launch.title -or ($New -and $title -match [regex]::Escape((([uri]$App.launch.url).Host -replace '^www\.', ''))))
    }
    if ($App.launch.kind -eq 'page') {   # one page in a browser window of its own, without tabs
        $browser = (Get-VaApp $App.launch.in).launch
        return $Window.Class -eq $browser.class -and $Window.Title -notmatch $browser.title -and ($New -or ($Window.Title -replace '\p{Cf}', '') -match $App.launch.title)
    }
    if ($App.launch.class -and $App.launch.class -ne $Window.Class) { return $false }
    if ($App.launch.own) { return $Window.Title -match $App.launch.title }   # your own browser, every window with tabs
    if ($App.launch.kind -ne 'browser') { return $true }
    # The same browser may be open with your own profile. Only the process we started has our folder.
    Test-VaBrowserOurs (Get-VaCommandLine $Window.AppProcessId) (Join-Path $script:vaDataRoot "$($App.id)-guest") $Mode
}
# The topmost open window of an app, also one that the person opened. A page can also be in a tab of their browser.
function Find-VaOpenWindow($App, [switch]$OrTab) {
    $all = @(Get-VaTopWindows | ForEach-Object { Get-VaWindow $_ })
    foreach ($w in $all) { if (Test-VaAppWindow $App $w '') { return $w } }
    if (-not $OrTab -or $App.launch.kind -ne 'page') { return }
    $browser = Get-VaApp $App.launch.in
    foreach ($w in $all) { if ((Test-VaAppWindow $browser $w '') -and ($w.Title -replace $browser.launch.title, '') -match $App.launch.title) { return $w } }
}
# $Before lists the windows from before the app was started. A window from then may also hold things of the person,
# such as other Notepad tabs, so it is marked Shared and never closed. -Found: it was not opened just now.
function Add-VaOwned($App, $Window, [string]$Token, [string]$Mode, $Before, [switch]$Found) {
    $ours = @($script:vaOwned | Where-Object { $_.Handle -eq $Window.Handle -and $_.ProcessId -eq $Window.ProcessId -and -not $_.Shared })
    foreach ($r in @($script:vaOwned)) {
        if ($r.Handle -ne $Window.Handle -or $r.Token -ne $Token) { continue }
        if ($r.ProcessId -eq $Window.ProcessId -and $r.Started -eq $Window.Started) { $r.App = $App; if (-not $Found) { $script:vaLast = $r }; return $r }
        $script:vaOwned.Remove($r)
    }
    $r = [pscustomobject]@{ App = $App; Handle = $Window.Handle; ProcessId = $Window.ProcessId; Started = $Window.Started
        Token = $Token; Mode = $Mode; Typed = (New-Object System.Collections.ArrayList); Outside = $false; Fresh = -not $Found
        Shared = $Before -contains $Window.Handle -and -not $ours }
    [void]$script:vaOwned.Add($r)
    if (-not $Found) { $script:vaLast = $r }
    $r
}
# Windows can give an old handle to a new window, so the process is compared as well.
function Test-VaOwned($Record, $Window) {
    $Window -and $Window.ProcessId -eq $Record.ProcessId -and $Window.Started -eq $Record.Started -and
        $Record.App.windows -contains $Window.ProcessName -and (-not $Record.Token -or $Window.Title.Contains($Record.Token))
}
# Whether this window shows nothing personal right now, so that the engine may see it.
function Get-VaClean($Record, $Window) {
    $a = $Record.App
    if (-not $a.ai) { return New-VaResult $false "Jupiter may not see $($a.title): $($a.why)." }
    if ($a.whole) { return New-VaResult $true '' }   # the person allowed all of it
    if ($a.launch.cleanTitle -and $Window.Title -cnotmatch $a.launch.cleanTitle) { return New-VaResult $false "this $($a.title) window no longer shows a new blank file" }
    if ($a.launch.office -and (Test-VaOfficeSignedIn)) { return New-VaResult $false 'Office is signed in, and its title bar shows your name' }
    if ($a.launch.kind -eq 'browser' -and ($Record.Mode -ne '--guest' -or -not (Test-Path (Join-Path $script:vaDataRoot "$($a.id)-guest\Guest Profile")))) {
        return New-VaResult $false "$($a.title) did not confirm that it runs as a guest"
    }
    New-VaResult $true ''
}
# A program that needed longer than Open-App waits: take its window when it shows up.
function Update-VaPending {
    $p = $script:vaPending
    if (-not $p) { return }
    if (((Get-Date) - $p.At).TotalSeconds -gt 60) { $script:vaPending = $null; return }
    $w = Find-VaNewWindow $p.App $p.Before $p.Token $p.Mode
    if ($w) { $script:vaPending = $null; [void](Add-VaOwned $p.App $w $p.Token $p.Mode $p.Before) }
}
function Find-VaNewWindow($App, $Before, [string]$Token, [string]$Mode) {
    foreach ($h in Get-VaTopWindows) {
        if (-not $Token -and $Before -contains $h) { continue }   # Notepad may put our file in a window it already had
        if ($Token -and -not (Get-VaTitle $h).Contains($Token)) { continue }
        $w = Get-VaWindow $h
        if (Test-VaAppWindow $App $w $Mode -New) { return $w }
    }
}
# A tab that was just opened: a window that is new or shows another title than before. $Titles has the old ones by handle.
function Find-VaNewTab($App, $Titles) {
    foreach ($h in Get-VaTopWindows) {
        $w = Get-VaWindow $h
        if ($w -and $Titles["$h"] -cne $w.Title -and (Test-VaAppWindow $App $w '' -New)) { return $w }
    }
}
# The assistant's window in front, or the reason why the assistant may not type there.
function Get-VaFront {
    $h = Get-VaFrontHandle
    $w = Get-VaWindow $h
    $why = 'No window is in front.'; $record = $null; $dialog = $false
    if ($w) {
        $blocked = Get-VaBlocked $w.ProcessName
        foreach ($r in $script:vaOwned) { if ($r.Handle -eq $h -and (Test-VaOwned $r $w)) { $record = $r } }
        $owner = Get-VaOwner $h
        $dialog = $w.Class -eq '#32770' -or [bool]($script:vaOwned | Where-Object { $owner -and $_.Handle -eq $owner })
        $app = (Get-VaData).apps | Where-Object { $_.windows -contains $w.ProcessName } | Select-Object -First 1
        if (-not $record -and -not $blocked -and -not $dialog) {
            # Apps that may be used as a whole: also a window that the person opened.
            $whole = (Get-VaData).apps | Where-Object { $_.whole -and (Test-VaAppWindow $_ $w '') } | Sort-Object { -not $_.launch.tab } | Select-Object -First 1
            if ($whole) { $record = Add-VaOwned $whole $w '' '' @($h) -Found }
        }
        if ($blocked) { $why = "$($blocked.title) is in front. I never type there: $($blocked.why)."; $record = $null }
        elseif ($dialog) { $why = 'A window with a question is open. Please answer it yourself.'; $record = $null }
        elseif ($record -and -not $record.App.typing) { $why = "I can open $($record.App.title), but I do not type in it."; $record = $null }
        elseif ($record) { $why = '' }
        elseif ($app -and $app.typing) { $why = "I did not open this $($app.title) window, so I do not type in it. Say `"Jupiter, open $($app.title)`" for a new one." }
        else { $why = 'I type only in windows that I opened. Say "Jupiter, open Notepad" first.' }
    }
    [pscustomobject]@{ Record = $record; Why = $why; Dialog = $dialog; App = $(if ($w -and -not $blocked -and -not $dialog) { $app }) }
}
function Set-VaFront([long]$Handle) {
    $h = [IntPtr]$Handle
    if ([VoiceApps.Native]::IsIconic($h)) { [void][VoiceApps.Native]::ShowWindow($h, 9) }
    [void][VoiceApps.Native]::SetForegroundWindow($h)
    if ((Get-VaFrontHandle) -ne $Handle) { [void](New-Object -ComObject WScript.Shell).AppActivate((Get-VaTitle $Handle)) }
}
function Wait-VaFront([long]$Handle, [double]$Seconds) {
    $until = (Get-Date).AddSeconds($Seconds)
    while ((Get-VaFrontHandle) -ne $Handle) {
        if ((Get-Date) -gt $until) { return $false }
        Set-VaFront $Handle
        Start-Sleep -Milliseconds 200
    }
    $true
}
# Fast check used before every key.
function Test-VaStillFront($Record) {
    (Get-VaFrontHandle) -eq $Record.Handle -and (-not $Record.Token -or (Get-VaTitle $Record.Handle).Contains($Record.Token))
}
# Empty when it is fine to type, otherwise the reason not to.
function Get-VaFocusProblem($Record) {
    $words = 'password|passcode|passwd|passphrase|\bpin\b|\botp\b|\bcvv\b|one.time.code|security.code|\u092A\u093E\u0938\u0935\u0930\u094D\u0921|\u0913\u091F\u0940\u092A\u0940'
    $browser = $Record.App.launch.kind -in 'browser', 'page'
    foreach ($try in 1..5) {
        $f = Get-VaFocus
        if ($f.IsPassword -or ($f.Type -in 'Edit', 'Custom', 'ComboBox' -and $f.Name -match $words)) { return 'This is a box for a password or code. Please type that yourself.' }
        # A web page needs a moment to say which box is in use, and it may hold a password box.
        if (-not $browser -or ($f.Known -and $f.Type -notin '', 'Pane', 'Window')) { return '' }
        Start-Sleep -Milliseconds 250
    }
    'I cannot tell which box is selected. Click in the box and say it again.'
}
function Wait-VaModifier {
    $until = (Get-Date).AddSeconds(2)
    while (Test-VaModifier) { if ((Get-Date) -gt $until) { return $false }; Start-Sleep -Milliseconds 50 }
    $true
}

# ---- Opening ----

function Resolve-VaFile($Paths) {
    foreach ($p in $Paths) { $full = [Environment]::ExpandEnvironmentVariables($p); if (Test-Path -LiteralPath $full -PathType Leaf) { return $full } }
}
# The link that shows the results for these words, or nothing.
function Get-VaSearchLink($App, [string]$Query) {
    $words = (Get-VaPlainText $Query).Trim()
    if (-not $words -or -not $App.launch.search) { return '' }
    if ($words.Length -gt 200) { $words = -join @(Split-VaText $words)[0..199] }
    $code = [regex]::Replace([uri]::EscapeDataString($words), "[!'()*]", { param($m) '%{0:X2}' -f [int][char]$m.Value })
    ([string]$App.launch.search).Replace('{0}', $code)
}
# The exact program and arguments for an app, all from apps.json. Nothing is started here.
function Get-VaLaunch($App, [string]$Query) {
    $l = $App.launch
    $out = [pscustomobject]@{ Exe = ''; Arguments = ''; Mode = ''; Why = '' }
    $parts = @()
    $link = Get-VaSearchLink $App $Query
    if ($l.kind -eq 'app') {
        if ("$($l.appid)" -notmatch '^[\w.\-]+(![\w.\-]+)?$' -or -not (Test-VaStoreApp $l.appid)) { $out.Why = "$($App.title) is not installed."; return $out }
        if ($link) { $out.Exe = $link; return $out }   # Windows gives the app its own kind of link
        $out.Exe = Join-Path $env:SystemRoot 'explorer.exe'
        $parts = @("shell:AppsFolder\$($l.appid)")
        $leaf = $l.appid
    } else {
        $out.Exe = Resolve-VaFile $(if ($l.kind -eq 'page') { (Get-VaApp $l.in).launch.exe } else { $l.exe })
        if (-not $out.Exe) { $out.Why = "$($App.title) is not installed."; return $out }
        $leaf = [IO.Path]::GetFileName($out.Exe)
        $parts = @(if ($l.kind -eq 'page') { "$(if (-not $l.tab) { '--app=' })$(if ($link) { $link } else { $l.url })" } else { $l.args; $link })
        if ($l.template) { $file = Resolve-VaFile $l.template; if ($file) { $parts += '/t', $file } }
        if ($l.kind -eq 'browser' -and -not $l.own) {
            $out.Mode = '--guest'
            if (-not (Test-VaGuestAllowed $l.policy)) { $out.Mode = $l.private; $parts = @($parts | ForEach-Object { if ($_ -eq '--guest') { $l.private } else { $_ } }) }
            $parts += "--user-data-dir=$(Join-Path $script:vaDataRoot "$($App.id)-guest")"
        }
    }
    if ($leaf -match "^($script:vaNeverStart)(\.exe)?$" -or (Get-VaBlocked $leaf)) { $out.Why = "$($App.title) is blocked."; return $out }
    $out.Arguments = @($parts | Where-Object { $_ } | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }) -join ' '
    $out
}
function Get-AppList {
    foreach ($a in (Get-VaData).apps) {
        [pscustomobject]@{ Id = $a.id; Title = $a.title; Typing = [bool]$a.typing; Ai = [bool]$a.ai; Installed = -not (Get-VaLaunch $a).Why }
    }
}
# Opens a link in the person's own browser without a needless tab: in the tab that already shows this kind of page ($Page, also
# when it is behind another one), or in an empty new tab. Other pages are never replaced: then it makes one new tab. $New: always a
# new tab. Without a link it only makes that tab. Nothing comes back when it cannot be done here: then the browser is started.
function Test-VaKeptPage([string]$Title) {
    $data = Get-VaData
    @(@($data.apps | Where-Object { $_.launch.kind -eq 'page' } | ForEach-Object { $_.launch.title }) + @($data.sites | ForEach-Object { $_.page }) | Where-Object { $_ -and $Title -match $_ }).Count -gt 0
}
# The name of the page that the person's Brave shows, for "close X". It stays on this computer.
function Get-FrontPage { try { $b = Get-VaApp 'brave'; $w = Find-VaOpenWindow $b; if ($w) { ($w.Title -replace $b.launch.title, '' -replace '\p{Cf}', '' -replace '^\(\d+\) ', '').Trim() } } catch { } }
function Open-VaInTab($App, $Browser, [string]$Link, [string]$Page, [string]$Words, [switch]$New, [switch]$Here) {
    $name = { param($w) ($w.Title -replace $Browser.launch.title, '' -replace '\p{Cf}', '' -replace '^\(\d+\) ', '').Trim() }
    $empty = '^(New Tab|about:blank|Untitled)$'
    $open = @(Get-VaTopWindows | ForEach-Object { Get-VaWindow $_ } | Where-Object { Test-VaAppWindow $Browser $_ '' })
    if (-not $open) { return }
    $w = $null
    if ($Page -and -not $New) {
        $w = $open | Where-Object { (& $name $_) -match $Page } | Select-Object -First 1
        if (-not $w) { $w = Show-VaHiddenTab $Browser.title $Page }
    }
    $make = $false
    if (-not $w) {
        $w = $open | Where-Object { $_.Title -notmatch '\((Private|Tor|Guest)[^)]*\)$' } | Select-Object -First 1
        if (-not $w) { return }
        $make = (& $name $w) -notmatch $empty
        # A search in Brave takes the tab in front, but a video or a chat stays where it is.
        if ($make -and $Here -and -not $New -and -not (Test-VaKeptPage (& $name $w))) { $make = $false }
    }
    $h = $w.Handle
    if (-not (Wait-VaFront $h 3) -or -not (Wait-VaModifier) -or -not (Exit-VaFullScreen $h)) { return }
    $clock = [Diagnostics.Stopwatch]::StartNew()
    if ($make) {
        [void](Send-VaKey 0x54 $true)   # Ctrl+T
        do { Start-Sleep -Milliseconds 100; $made = (& $name (Get-VaWindow $h)) -match $empty } while (-not $made -and $clock.Elapsed.TotalSeconds -lt 3)
        if (-not $made) { return }
    }
    if (-not $Link) { return Show-VaOpened (Add-VaOwned $App (Get-VaWindow $h) '' '' @($h)) ' with a new tab' }
    $old = Get-VaTitle $h
    $same = $Words -and (& $name (Get-VaWindow $h)).StartsWith($Words.Trim(), [StringComparison]::OrdinalIgnoreCase)   # the same search again: the title stays
    if (-not (Set-VaAddress $h $Link)) { return }
    $clock.Restart()
    do { Start-Sleep -Milliseconds 150; $changed = (Get-VaTitle $h) -cne $old } while (-not $changed -and $clock.Elapsed.TotalSeconds -lt $(if ($same) { 1.5 } else { $script:vaPageSeconds }))
    if (-not $changed -and -not $same) { return New-VaResult $false "$($App.title) did not open the new page. Is the internet working?" }
    Show-VaOpened (Add-VaOwned $App (Get-VaWindow $h) '' '' @($h)) "$(if ($Words) { ' with the results' }), in $(if ($make) { 'a new' } else { 'the same' }) tab"
}
$script:vaPageSeconds = 8
# $Query: what to look for in it. $Reuse: a window that is already open will do. $New: '', 'tab' or 'window', when the person asked for one.
# $SitePage: how the title of a website looks, when it is not the one of the app.
function Open-VaApp($App, [string]$Token, [string]$ExtraArgument, [string]$Query, [switch]$Reuse, [string]$New, [string]$SitePage) {
    $go = Get-VaLaunch $App $Query
    if ($go.Why) { return New-VaResult $false $go.Why }
    if ($ExtraArgument) { $go.Arguments = "`"$ExtraArgument`"" }
    $search = [bool](Get-VaSearchLink $App $Query)
    $page = $App.launch.kind -eq 'page'
    if ($script:AssistantDryRun) { return New-VaResult $true "Would open $($App.title)$(if ($search) { ' and search there' })$(if ($New) { " in a new $New" })." }
    $browser = if ($App.launch.own) { $App } elseif ($App.launch.tab) { Get-VaApp $App.launch.in }
    if ($App.whole -and -not $search -and -not $New -and ($Reuse -or $page -or $App.launch.own)) {
        $w = Find-VaOpenWindow $App -OrTab
        if (-not $w -and $page -and $App.launch.tab) { $w = Show-VaHiddenTab $browser.title $App.launch.title }
        if ($w) { return Show-VaOpened (Add-VaOwned $App $w '' '' @($w.Handle)) '' }
    }
    if ($browser -and -not $ExtraArgument -and $New -ne 'window') {
        $link = if ($search) { Get-VaSearchLink $App $Query } elseif ($page) { [string]$App.launch.url } else { '' }
        # A search in Brave itself takes the tab with the results of the last one.
        $like = if ($SitePage) { $SitePage } elseif ($page) { $App.launch.title } else { ' - (Google Search|Brave Search)$' }
        if ($link -or $New) { $r = Open-VaInTab $App $browser $link $like $(if ($search -and -not $SitePage) { $Query }) -New:([bool]$New) -Here:($search -and $App.launch.own -and -not $SitePage); if ($r) { return $r } }
    }
    if ($page -and $search -and -not $App.launch.tab) {
        # Two videos must not play at once, so the window from the last time goes first.
        foreach ($r in @($script:vaOwned)) { if ($r.App.id -eq $App.id -and -not $r.Shared -and (Test-VaOwned $r (Get-VaWindow $r.Handle))) { [void](Send-VaClose $r.Handle) } }
    }
    if ($ExtraArgument) {
        [void](New-Item -ItemType Directory -Force (Split-Path $ExtraArgument))
        [void](New-Item -ItemType File $ExtraArgument)
    }
    $before = @(Get-VaTopWindows)
    $titles = @{}
    if ($App.launch.tab) { foreach ($h in $before) { $titles["$h"] = Get-VaTitle $h } }
    $script:vaPending = $null
    Start-VaProcess $go.Exe $go.Arguments
    $w = $null
    $clock = [Diagnostics.Stopwatch]::StartNew()
    # Apps we do not type in may only bring their old window forward, so do not wait long for a new one.
    $limit = if ($App.typing) { $script:vaOpenSeconds } else { 4 }
    while (-not $w -and $clock.Elapsed.TotalSeconds -lt $limit) {
        Start-Sleep -Milliseconds 150
        $w = if ($App.launch.tab) { Find-VaNewTab $App $titles } else { Find-VaNewWindow $App $before $Token $go.Mode }
        if ($w -or $clock.Elapsed.TotalSeconds -le 2) { continue }
        if ($App.launch.tab) { if ($clock.Elapsed.TotalSeconds -gt 5) { $w = Find-VaOpenWindow $App } }   # the same page as before
        elseif ($App.whole -and $App.launch.kind -eq 'app') { $w = Find-VaOpenWindow $App }   # it has one window, which was already there
        elseif ($App.launch.adopt -or -not $App.typing) {
            $front = Get-VaWindow (Get-VaFrontHandle)
            if (Test-VaAppWindow $App $front $go.Mode) { $w = $front }
        }
    }
    if (-not $w) {
        if ($App.launch.tab) { return New-VaResult $false "I asked Brave for $($App.title), but I do not see it yet. Look at the Brave window." }
        $script:vaPending = [pscustomobject]@{ App = $App; Before = $before; Token = $Token; Mode = $go.Mode; At = Get-Date }
        if (-not $App.typing) { return New-VaResult $true "I started $($App.title)." }
        return New-VaResult $false "I started $($App.title), but its window is not here yet. Wait a moment before you say what to write."
    }
    $more = if ($search) { ' with the results' } elseif ($App.launch.kind -eq 'browser' -and -not $App.launch.own) { ' in a clean guest window' } elseif ($App.launch.cleanTitle) { ' with a new blank file' } else { '' }
    Show-VaOpened (Add-VaOwned $App $w $Token $go.Mode $before) $more
}
# Brings the window to the front and says how that went.
function Show-VaOpened($Record, [string]$More) {
    $app = $Record.App
    $inFront = Wait-VaFront $Record.Handle 3
    $Record.Fresh = -not $inFront
    if (-not $app.typing) { return New-VaResult $true "$($app.title) is open." }
    if (-not $inFront) { return New-VaResult $false "$($app.title) is open, but another window is in front. Click on it first." }
    Start-Sleep -Milliseconds 400   # the first letters get lost if the text box is not ready
    New-VaResult $true "$($app.title) is open$More."
}
# -Query opens the results for these words, in apps that have a "search" link. -Reuse takes a window that is already open.
# -Site opens a website from the list in its browser, or takes the window that already shows it. -New tab or -New window: only when asked for.
function Open-App {
    param([string]$Id, [string]$Query, [switch]$Reuse, [string]$Site, [string]$New)
    try {
        if ($Site) {
            $s = Get-VaSite $Site
            if (-not $s) { return New-VaResult $false 'That website is not in the list.' }
            if ($script:AssistantDryRun) { return New-VaResult $true "Would open $($s.title) in $((Get-VaApp $s.in).title)." }
            $w = if (-not $New) { Find-VaSiteWindow $s }
            if (-not $w -and -not $New) { $w = Show-VaHiddenTab (Get-VaApp $s.in).title $s.page }
            $r = if ($w -and ($Reuse -or -not $Query -or -not $s.search)) { Show-VaOpened (Add-VaOwned (Get-VaApp $s.in) $w '' '' @($w.Handle)) '' }
                else { Open-VaApp (Get-VaSiteApp $s $Query) '' '' $(if ($Query) { $Query } else { $s.title }) -New $New -SitePage $s.page }
            if ($r.Ok) { $r.Message = "$($s.title) is open in $((Get-VaApp $s.in).title)." }
            return $r
        }
        $app = Get-VaApp $Id
        if ($app.launch.kind -eq 'note') { return Open-NoteFile }
        if ($app) { return Open-VaApp $app '' '' $Query -Reuse:$Reuse -New $New }
        foreach ($b in (Get-VaData).blocked) {
            if ($b.title -eq $Id -or $b.say -contains $Id) { return New-VaResult $false "$($b.title) is blocked to protect your information: $($b.why)." }
        }
        New-VaResult $false 'That is not in the list of apps I may open.'
    } catch { New-VaResult $false "I could not open it: $($_.Exception.Message)" }
}
# Closes one tab with Ctrl+W: the one that a window of the browser shows now, or one behind it with this title. The others stay.
function Close-VaTab([string]$Title, [string]$Browser, $Window, [scriptblock]$Shows, [string]$TabTitle) {
    if ($script:AssistantDryRun) { return New-VaResult $true "Would close $Title." }
    if (-not $Window -and $TabTitle) { $Window = Show-VaHiddenTab $Browser $TabTitle }
    if (-not $Window) { return New-VaResult $false "$Title is not open in $Browser." }
    $h = $Window.Handle
    if (-not (Wait-VaFront $h 3)) { return New-VaResult $false "I could not bring $Title to the front, so I closed nothing. Click on it first." }
    if (-not (Wait-VaModifier)) { return New-VaResult $false 'Let go of Ctrl, Alt or the Windows key first.' }
    $now = Get-VaWindow $h
    if ((Get-VaFrontHandle) -ne $h -or -not $now -or -not (& $Shows $now)) { return New-VaResult $false "$Title is no longer in front, so I closed nothing." }
    $old = $now.Title
    [void](Send-VaKey 0x57 $true)
    $clock = [Diagnostics.Stopwatch]::StartNew()
    do { Start-Sleep -Milliseconds 150; $left = @(Get-VaTopWindows) -contains $h -and (Get-VaTitle $h) -ceq $old } while ($left -and $clock.Elapsed.TotalSeconds -lt $script:vaCloseSeconds)
    New-VaResult (-not $left) $(if ($left) { "I asked $Title to close, but it is still open." } else { "$Title is closed." })
}
# Asks a window to close, like its X button, so a program can still ask to save. Only windows the assistant opened.
# Apps with closeAny in apps.json have nothing to lose (Calculator, Spotify): there every window goes. Of your own
# browser one window goes, with its tabs: the one on top.
# "Close all Hotstar tabs": one after the other, each with the same care as one alone.
function Close-AllOf([string]$Site) {
    $n = 0
    do { $r = Close-App -Id (Get-VaSite $Site).in -Site $Site; if ($r.Ok) { $n++ } } while ($r.Ok -and $n -lt 8 -and -not $script:AssistantDryRun)
    if ($n -gt 1 -and $r.Message -match 'is not open') { return New-VaResult $true "$n tabs of $((Get-VaSite $Site).title) are closed." }
    if ($n -eq 1 -and $r.Message -match 'is not open') { return New-VaResult $true "$((Get-VaSite $Site).title) is closed." }
    $r
}
function Close-App {
    param([string]$Id, [string]$Site)
    try {
        if ($Site) {
            $s = Get-VaSite $Site
            $title = (Get-VaApp $s.in).title
            Update-VaPending
            return Close-VaTab $s.title $title (Find-VaSiteWindow $s) { param($w) $w.Title -match $s.page } $s.page
        }
        if ($Id -eq 'tab') {   # "close this tab": the one in front
            $w = Find-VaOpenWindow (Get-VaApp 'brave')
            $name = if ($w) { $w.Title }
            return Close-VaTab 'That tab' 'Brave' $w { param($w) $w.Title -ceq $name }
        }
        $app = Get-VaApp $Id
        if (-not $app) { return New-VaResult $false 'That is not in the list of apps I may close.' }
        Update-VaPending
        if ($app.launch.tab) { return Close-VaTab $app.title (Get-VaApp $app.launch.in).title (Find-VaOpenWindow $app) { param($w) Test-VaAppWindow $app $w '' } $app.launch.title }
        if ($app.closeAny) { $close = @(Get-VaTopWindows | Where-Object { Test-VaAppWindow $app (Get-VaWindow $_) '' }) }
        if ($app.launch.kind -eq 'page') {   # its own window, also when that shows another title just now
            $close = @(@($close) + @($script:vaOwned | Where-Object { $o = $_; $n = Get-VaWindow $o.Handle; $o.App.id -eq $Id -and -not $o.Shared -and $n -and $n.ProcessId -eq $o.ProcessId -and $n.Title -notmatch (Get-VaApp $app.launch.in).launch.title } | ForEach-Object Handle) | Select-Object -Unique)
        }
        elseif ($app.closeAny) { }
        elseif ($app.whole) { $top = Find-VaOpenWindow $app; $close = @(if ($top) { $top.Handle }) }
        else {
            $mine = @($script:vaOwned | Where-Object { $_.App.id -eq $Id -and (Test-VaOwned $_ (Get-VaWindow $_.Handle)) })
            if ($mine -and -not @($mine | Where-Object { -not $_.Shared })) { return New-VaResult $false "That $($app.title) window was already open before, so it may hold things of yours. Please close it yourself." }
            $all = @($mine | Where-Object { -not $_.Shared } | ForEach-Object Handle | Select-Object -Unique)
            $front = Get-VaFrontHandle
            $close = @(if ($all -contains $front) { $front } elseif ($all) { $all[-1] })   # the one in front, or the newest
        }
        if (-not $close -and $app.launch.kind -eq 'page') {
            $in = Get-VaApp $app.launch.in
            return Close-VaTab $app.title $in.title (Find-VaOpenWindow $app -OrTab) { param($w) ($w.Title -replace $in.launch.title, '' -replace '\p{Cf}', '') -match $app.launch.title } $app.launch.title
        }
        if (-not $close -and $app.closeToo) { return Close-App -Id $app.closeToo }   # "close WhatsApp" when only WhatsApp Web is open
        if (-not $close) {
            $why = if ($app.closeAny -or $app.whole) { "$($app.title) is not open." } else { "I close only windows that I opened, and I have no $($app.title) window open. Please close yours with its X." }
            return New-VaResult $false $why
        }
        if ($script:AssistantDryRun) { return New-VaResult $true "Would close $($app.title)." }
        foreach ($h in $close) { [void](Send-VaClose $h) }
        $clock = [Diagnostics.Stopwatch]::StartNew()
        do {
            Start-Sleep -Milliseconds 150
            $left = @(Get-VaTopWindows | Where-Object { $close -contains $_ })
        } while ($left -and $clock.Elapsed.TotalSeconds -lt $script:vaCloseSeconds)
        if ($left) { return New-VaResult $false "I asked $($app.title) to close, but it is still open. If it asks whether to save, please answer it yourself." }
        New-VaResult $true "$($app.title) is closed."
    } catch { New-VaResult $false "I could not close it: $($_.Exception.Message)" }
}
function Open-NoteFile {
    try {
        $name = 'voice-note-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
        $r = Open-VaApp (Get-VaApp 'notepad') $name (Join-Path $script:vaNoteRoot "$name.txt")
        if ($r.Ok -and -not $script:AssistantDryRun) { $r.Message = "Notepad is open with the new file $name in $($script:vaNoteRoot)." }
        $r
    } catch { New-VaResult $false "I could not open Notepad: $($_.Exception.Message)" }
}
function Open-Folder {
    param([string]$Name)
    try {
        $path = switch ($Name) {
            'downloads' { [VoiceApps.Native]::DownloadsFolder() }
            'documents' { [Environment]::GetFolderPath('MyDocuments') }
            'desktop' { [Environment]::GetFolderPath('DesktopDirectory') }
            'pictures' { [Environment]::GetFolderPath('MyPictures') }
            'music' { [Environment]::GetFolderPath('MyMusic') }
            'videos' { [Environment]::GetFolderPath('MyVideos') }
        }
        if (-not $path) { return New-VaResult $false 'I can open downloads, documents, desktop, pictures, music or videos.' }
        if (-not (Test-Path -LiteralPath $path -PathType Container)) { return New-VaResult $false "Your $Name folder was not found." }
        if ($script:AssistantDryRun) { return New-VaResult $true "Would open your $Name folder." }
        Start-VaProcess (Join-Path $env:SystemRoot 'explorer.exe') "`"$path`""
        New-VaResult $true "I opened your $Name folder."
    } catch { New-VaResult $false "I could not open the folder: $($_.Exception.Message)" }
}

# ---- Typing ----

function Test-FrontAllowed { try { Update-VaPending; [bool](Get-VaFront).Record } catch { $false } }
# The id of the app in front, when the assistant may use that window.
# The name of the program in front, for "which app is this": never its title, which can show what is open in it.
function Get-FrontName {
    try {
        $id = Get-FrontApp -Any
        if ($id) { return [string](Get-VaApp $id).title }
        $w = Get-VaWindow (Get-VaFrontHandle)
        if (-not $w) { return '' }
        $blocked = Get-VaBlocked $w.ProcessName
        if ($blocked) { return [string]$blocked.title }
        ([string]$w.ProcessName) -replace '\.exe$', ''
    } catch { '' }
}
# -Any: also an app that the assistant opens but does not type in, such as Settings, and one that the person opened. Only to close it or to say its name.
function Get-FrontApp([switch]$Any) { try { Update-VaPending; $f = Get-VaFront; $r = $f.Record; if (-not $r -and $Any -and $f.App) { return $f.App.id }; if ($r) { if ($r.App.launch.tab -and -not (Test-VaAppWindow $r.App (Get-VaWindow $r.Handle) '' -New)) { $r.App.launch.in } else { $r.App.id } } } catch { } }   # in a tab the person may have gone on to another page
# ---- Full screen and lyrics: the app's own buttons, found with Windows UI Automation. Nothing leaves this computer. ----

function Initialize-VaButtons {
    if ('VoiceApps.Screen' -as [type]) { return }
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace VoiceApps {
    public static class Screen {
        [StructLayout(LayoutKind.Sequential)] struct Rect { public int L, T, R, B; }
        [StructLayout(LayoutKind.Sequential)] struct Info { public int Size; public Rect Monitor, Work; public uint Flags; }
        [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out Rect r);
        [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h, uint flags);
        [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr h, ref Info i);
        [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr c);
        // A window in full screen covers its screen exactly. A maximized one does not.
        public static bool IsFull(IntPtr h) {
            IntPtr old = SetThreadDpiAwarenessContext(new IntPtr(-4));   // real pixels
            try {
                Rect r; Info i = new Info(); i.Size = Marshal.SizeOf(typeof(Info));
                return GetWindowRect(h, out r) && GetMonitorInfo(MonitorFromWindow(h, 2), ref i) && r.L == i.Monitor.L && r.T == i.Monitor.T && r.R == i.Monitor.R && r.B == i.Monitor.B;
            } finally { SetThreadDpiAwarenessContext(old); }
        }
    }
}
'@
}
function Test-VaFullScreen([long]$Handle) { Initialize-VaButtons; [VoiceApps.Screen]::IsFull([IntPtr]$Handle) }
# The first button whose name fits. A browser or Spotify lists its buttons only a moment after it was asked for them.
function Find-VaButton([long]$Handle, [string]$Pattern, [double]$Seconds) {
    Initialize-VaButtons
    $u = [Windows.Automation.AutomationElement]
    $kind = New-Object Windows.Automation.PropertyCondition $u::ControlTypeProperty, ([Windows.Automation.ControlType]::Button)
    $ask = New-Object Windows.Automation.CacheRequest
    foreach ($p in $u::NameProperty, $u::IsEnabledProperty) { $ask.Add($p) }
    $clock = [Diagnostics.Stopwatch]::StartNew()
    do {
        $in = $ask.Activate()
        try { $all = @($u::FromHandle([IntPtr]$Handle).FindAll([Windows.Automation.TreeScope]::Descendants, $kind)) } catch { $all = @() } finally { $in.Dispose() }
        foreach ($b in $all) {
            if ($b.Cached.Name -notmatch $Pattern) { continue }
            $t = $null
            $on = $b.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern, [ref]$t) -and "$($t.Current.ToggleState)" -eq 'On'
            return [pscustomobject]@{ Name = $b.Cached.Name; Enabled = $b.Cached.IsEnabled; On = $on; Element = $b }
        }
        Start-Sleep -Milliseconds 300
    } while ($clock.Elapsed.TotalSeconds -lt $Seconds)
}
function Set-VaButtonFocus($Button) { try { $Button.Element.SetFocus(); Start-Sleep -Milliseconds 200; $true } catch { $false } }
function Invoke-VaButton($Button) {
    $p = $null
    if ($Button.Element.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern, [ref]$p)) { $p.Invoke(); return $true }
    if ($Button.Element.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern, [ref]$p)) { $p.Toggle(); return $true }
    $false
}
function Wait-VaFull([long]$Handle, [bool]$Want) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    do { Start-Sleep -Milliseconds 100; if ((Test-VaFullScreen $Handle) -eq $Want) { return $true } } while ($clock.Elapsed.TotalSeconds -lt 1.5)
    $false
}
# Full screen on, or off with -Off: in the app that is named, or the one in front, or the Brave or Spotify window on top.
function Set-FullScreen {
    param([string]$Id, [switch]$Off)
    try {
        if ($script:AssistantDryRun) { return New-VaResult $true "Would do: full screen $(if ($Off) { 'off' } else { 'on' })." }
        $players = @((Get-VaData).apps | Where-Object { $_.whole -and -not $_.chat })
        $w = $null
        if ($Id) { $w = Find-VaOpenWindow (Get-VaApp $Id) }
        else {
            $r = (Get-VaFront).Record
            if ($r -and -not $r.App.chat -and ($r.App.whole -or $r.App.launch.kind -eq 'browser')) { $w = Get-VaWindow $r.Handle }
            else { foreach ($h in Get-VaTopWindows) { $x = Get-VaWindow $h; if ($players | Where-Object { Test-VaAppWindow $_ $x '' }) { $w = $x; break } } }
        }
        if (-not $w) { return Add-Member -PassThru -InputObject (New-VaResult $false "I see no window for that$(if ($Id) { " in $((Get-VaApp $Id).title)" }). Open the video first.") Idle $true }
        $h = $w.Handle
        # Idle: there was nothing to change, so "minimize it" can mean the window.
        if ((Test-VaFullScreen $h) -ne [bool]$Off) { return Add-Member -PassThru -InputObject (New-VaResult $true $(if ($Off) { 'It is not in full screen.' } else { 'It is in full screen already.' })) Idle $true }
        if (-not (Wait-VaFront $h 3) -or -not (Wait-VaModifier)) { return New-VaResult $false 'I could not bring that window to the front. Click on it first.' }
        if ($Off) {
            foreach ($key in 0x1B, 0x7A) {   # Esc, and F11 for a browser that was put in full screen with F11
                if ((Get-VaFrontHandle) -ne $h) { break }
                [void](Send-VaKey $key $false)
                if (Wait-VaFull $h $false) { return New-VaResult $true 'Full screen is off.' }
            }
            return New-VaResult $false 'It is still in full screen. Press Esc yourself.'
        }
        $b = Find-VaButton $h '^(enter |go |view )?full ?screen\b' 3
        if ($b -and $b.Enabled -and (Get-VaFrontHandle) -eq $h -and (Invoke-VaButton $b) -and (Wait-VaFull $h $true)) { return New-VaResult $true 'It is in full screen now.' }
        # F does the same in these players. Elsewhere it could mean something else, and in a box it would be typed.
        if ((Get-VaTitle $h) -match 'youtube|netflix|prime ?video|hotstar' -and (Get-VaFrontHandle) -eq $h -and (Get-VaFocus).Type -notin 'Edit', 'ComboBox', 'Custom', '') {
            [void](Send-VaKey 0x46 $false)
            if (Wait-VaFull $h $true) { return New-VaResult $true 'It is in full screen now.' }
        }
        New-VaResult $false 'I found no button for full screen here. Is a video open?'
    } catch { New-VaResult $false "Full screen did not work: $($_.Exception.Message)" }
}
# Opens the lyrics of the song that Spotify has now. -Off closes them.
function Show-Lyrics {
    param([switch]$Off)
    try {
        if ($script:AssistantDryRun) { return New-VaResult $true "Would $(if ($Off) { 'close' } else { 'open' }) the lyrics in Spotify." }
        $w = Find-VaOpenWindow (Get-VaApp 'spotify')
        if ($Off) {
            $b = if ($w) { Find-VaButton $w.Handle '^lyrics$' 2 }
            if (-not $b -or -not $b.On) { return New-VaResult $true 'No lyrics are open in Spotify. If they are on a page in Brave, say "Jupiter, close this tab".' }
            if (-not (Invoke-VaButton $b)) { return New-VaResult $false 'The lyrics button of Spotify did not react.' }
            return New-VaResult $true 'The lyrics are closed.'
        }
        if (-not $w) { $o = Open-App -Id 'spotify'; if (-not $o.Ok) { return $o }; $w = Find-VaOpenWindow (Get-VaApp 'spotify') }
        if (-not $w -or -not (Wait-VaFront $w.Handle 3)) { return New-VaResult $false 'I could not bring Spotify to the front. Click on it first.' }
        $b = Find-VaButton $w.Handle '^lyrics$' 5
        if (-not $b) { return New-VaResult $false 'Spotify shows no button for lyrics. It may have none for this song, or its window is too narrow.' }
        if (-not $b.Enabled) { return New-VaResult $false 'Spotify has no lyrics for this song.' }
        if ($b.On) { return New-VaResult $true 'The lyrics are open in Spotify already.' }
        if (-not (Invoke-VaButton $b)) { return New-VaResult $false 'The lyrics button of Spotify did not react.' }
        New-VaResult $true 'The lyrics are open in Spotify.'
    } catch { New-VaResult $false "The lyrics did not open: $($_.Exception.Message)" }
}

# ---- Tabs and videos ----

# Clicks a tab that is behind another one, found by its title. Returns its window once it shows that tab.
function Show-VaHiddenTab([string]$Browser, [string]$TabTitle) {
    $app = (Get-VaData).apps | Where-Object { $_.title -eq $Browser } | Select-Object -First 1
    foreach ($h in Get-VaTopWindows) {
        if (-not (Test-VaAppWindow $app (Get-VaWindow $h) '')) { continue }
        foreach ($t in Get-VaElements $h 'TabItem') {
            $name = $t.Name -replace '\p{Cf}', '' -replace ' - (Memory usage|Audio|Playing|Muted|Pinned|Inactive|Part of).*$', ''
            if ($name -notmatch $TabTitle -or -not (Invoke-VaElement $t)) { continue }
            $clock = [Diagnostics.Stopwatch]::StartNew()
            do { Start-Sleep -Milliseconds 100; $w = Get-VaWindow $h; $now = $w.Title -replace $app.launch.title, '' -replace '\p{Cf}', '' } while ($now -notmatch $TabTitle -and $clock.Elapsed.TotalSeconds -lt 2)
            if ($now -match $TabTitle) { return $w }
        }
    }
}
# Things of one kind in a window, with their names and links, in the order of the page.
function Get-VaElements([long]$Handle, [string]$Kind) {
    Initialize-VaButtons
    $u = [Windows.Automation.AutomationElement]; $link = [Windows.Automation.ValuePattern]::ValueProperty
    $want = New-Object Windows.Automation.PropertyCondition $u::ControlTypeProperty, ([Windows.Automation.ControlType]::$Kind)
    $ask = New-Object Windows.Automation.CacheRequest
    foreach ($p in $u::NameProperty, $link) { $ask.Add($p) }
    $in = $ask.Activate()
    try { $all = @($u::FromHandle([IntPtr]$Handle).FindAll([Windows.Automation.TreeScope]::Descendants, $want)) } catch { $all = @() } finally { $in.Dispose() }
    foreach ($e in $all) { [pscustomobject]@{ Name = [string]$e.Cached.Name; Link = [string]$e.GetCachedPropertyValue($link); Element = $e } }
}
function Invoke-VaElement($Item) {
    $p = $null
    if ($Item.Element.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern, [ref]$p)) { $p.Select(); return $true }
    if ($Item.Element.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern, [ref]$p)) { $p.Invoke(); return $true }
    $false
}
# The videos of a YouTube page, each once: no advertisements (their links go elsewhere) and no endless mixes.
# Shorts come last: the page puts them between the videos, but nobody counts them.
function Select-VaVideos($Links) {
    $seen = @{}; $shorts = @()
    foreach ($l in $Links) {
        if ($l.Link -notmatch '^(https?://)?(www\.)?youtube\.com/(watch\?v=|shorts/)(?<id>[\w-]{11})' -or $l.Link -match 'start_radio=1') { continue }
        if (-not $seen[$Matches.id]) { $seen[$Matches.id] = $true; if ($l.Link -match '/shorts/') { $shorts += $l } else { $l } }
    }
    $shorts
}
# Waits until a YouTube page has its real title. Before that, a new title could be taken for a video that opened.
function Wait-VaYouTube([long]$Handle, [double]$Seconds) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    while (-not (Test-VaAppWindow (Get-VaApp 'youtube') (Get-VaWindow $Handle) '')) {
        if ($clock.Elapsed.TotalSeconds -gt $Seconds) { return $false }
        Start-Sleep -Milliseconds 150
    }
    $true
}
# Opens a video of the YouTube page in front: number 1 is the first. -Channel: first goes to the videos of the channel that the
# results name first, so that number 1 is its newest. -Page: only opens the channel. Without the AI, and nothing leaves this computer.
function Open-Video {
    param([int]$Number = 1, [switch]$Channel, [switch]$Page)
    try {
        if ($script:AssistantDryRun -and $Page) { return New-VaResult $true 'Would open the channel.' }
        if ($script:AssistantDryRun) { return New-VaResult $true "Would open video $Number$(if ($Channel) { ' of the channel' })." }
        $youtube = Get-VaApp 'youtube'
        # A page that was just opened shows its address first. The one in front counts before any other.
        $h = @(Get-VaTopWindows | Where-Object { Test-VaAppWindow $youtube (Get-VaWindow $_) '' -New })[0]
        if (-not $h) { return New-VaResult $false 'I see no YouTube page.' }
        if (-not (Wait-VaYouTube $h 8)) { return New-VaResult $false 'The YouTube page did not load.' }
        if (-not (Wait-VaFront $h 3)) { return New-VaResult $false 'I could not bring YouTube to the front. Click on it first.' }
        if ($Channel) {
            $clock = [Diagnostics.Stopwatch]::StartNew(); $name = ''
            do {
                foreach ($l in Get-VaElements $h 'Hyperlink') { if ($l.Link -match '^(https?://)?(www\.)?youtube\.com/(?<name>@[\w.%-]{3,90})$') { $name = $Matches.name; break } }
                if (-not $name) { Start-Sleep -Milliseconds 300 }
            } while (-not $name -and $clock.Elapsed.TotalSeconds -lt 6)
            if (-not $name) { return New-VaResult $false 'I found no channel with that name.' }
            $old = Get-VaTitle $h
            if (-not (Set-VaAddress $h "https://www.youtube.com/$name$(if (-not $Page) { '/videos' })")) { return New-VaResult $false 'I could not open the videos of that channel.' }
            $clock.Restart()
            do { Start-Sleep -Milliseconds 150 } while ((Get-VaTitle $h) -ceq $old -and $clock.Elapsed.TotalSeconds -lt 8)
            if ((Get-VaTitle $h) -ceq $old -or -not (Wait-VaYouTube $h 6)) { return New-VaResult $false 'The videos of that channel did not open.' }
            if ($Page) { return New-VaResult $true 'I opened the channel.' }
        }
        $clock = [Diagnostics.Stopwatch]::StartNew(); $last = -1
        do {   # until enough are there, and their number stands still: the page fills from the top
            $found = @(Select-VaVideos (Get-VaElements $h 'Hyperlink'))
            $ready = $found.Count -ge $Number -and $found.Count -eq $last
            $last = $found.Count
            if (-not $ready) { Start-Sleep -Milliseconds 350 }
        } while (-not $ready -and $clock.Elapsed.TotalSeconds -lt 7)
        if ($found.Count -lt $Number) { return New-VaResult $false "I see no video number $Number on this page." }
        if ((Get-VaFrontHandle) -ne $h) { return New-VaResult $false 'Another window came to the front, so I stopped.' }
        $old = Get-VaTitle $h
        if (-not (Invoke-VaElement $found[$Number - 1])) { return New-VaResult $false 'That video did not react.' }
        $clock.Restart()
        do { Start-Sleep -Milliseconds 150 } while ((Get-VaTitle $h) -ceq $old -and $clock.Elapsed.TotalSeconds -lt 6)
        if ((Get-VaTitle $h) -ceq $old) { return New-VaResult $false 'That video did not open.' }
        New-VaResult $true $(if ($Channel) { 'I opened the newest video of the channel.' } else { "I opened video $Number of the page. For another one say, for example: `"Jupiter, play the second video`"." })
    } catch { New-VaResult $false "The video did not open: $($_.Exception.Message)" }
}
# Opens the video the person watched last: the first one of their own YouTube history. Without the AI.
function Open-LastVideo {
    try {
        if ($script:AssistantDryRun) { return New-VaResult $true 'Would open the video you watched last.' }
        $youtube = Get-VaApp 'youtube'
        $h = @(Get-VaTopWindows | Where-Object { Test-VaAppWindow $youtube (Get-VaWindow $_) '' -New })[0]
        if (-not $h -or -not (Wait-VaYouTube $h 8)) { return New-VaResult $false 'The YouTube page did not load.' }
        if (-not (Wait-VaFront $h 3)) { return New-VaResult $false 'I could not bring YouTube to the front. Click on it first.' }
        $old = Get-VaTitle $h
        if (-not (Set-VaAddress $h 'https://www.youtube.com/feed/history')) { return New-VaResult $false 'I could not open your YouTube history.' }
        $clock = [Diagnostics.Stopwatch]::StartNew()
        do { Start-Sleep -Milliseconds 150 } while ((Get-VaTitle $h) -ceq $old -and $clock.Elapsed.TotalSeconds -lt 8)
        if ((Get-VaTitle $h) -ceq $old) { return New-VaResult $false 'Your YouTube history did not open.' }
        $r = Open-Video -Number 1
        if ($r.Ok) { New-VaResult $true 'I opened the video you watched last.' } else { $r }
    } catch { New-VaResult $false "The video did not open: $($_.Exception.Message)" }
}
# A video in full screen hides the address bar. $true when the window is not in full screen (any more).
function Exit-VaFullScreen([long]$Handle) {
    if (-not (Test-VaFullScreen $Handle)) { return $true }
    foreach ($key in 0x1B, 0x7A) { if ((Get-VaFrontHandle) -ne $Handle) { return $false }; [void](Send-VaKey $key $false); if (Wait-VaFull $Handle $false) { return $true } }
    $false
}
# Goes to an address in the tab in front, as a person would. Only addresses of ours come here. Words to search for are in them only
# as escaped text, so they can never become another address.
function Set-VaAddress([long]$Handle, [string]$Address) {
    if (-not (Wait-VaModifier) -or (Get-VaFrontHandle) -ne $Handle -or -not (Exit-VaFullScreen $Handle)) { return $false }
    [void](Send-VaKey 0x4C $true)   # Ctrl+L
    foreach ($try in 1..6) { Start-Sleep -Milliseconds 200; $box = (Get-VaFocus).Type -in 'Edit', 'ComboBox'; if ($box) { break } }
    if (-not $box) { return $false }
    foreach ($c in Split-VaText $Address) { if ((Get-VaFrontHandle) -ne $Handle) { return $false }; [void](Send-VaChar $c) }
    [void](Send-VaKey 0x2E $false)   # Delete: what the browser added by itself
    [void](Send-VaKey 0x0D $false)
    $true
}

# Brings one of the assistant's windows back to the front. $true when it is there.
function Show-AssistantWindow([long]$Handle) { Wait-VaFront $Handle 2 }

# The windows the assistant opened and that are still open. Windows of apps that the engine may use are
# listed only while they are clean; -All lists every one. Ai and AiWhy say whether the engine may look.
function Get-AssistantWindows {
    param([switch]$All)
    Update-VaPending
    foreach ($r in @($script:vaOwned)) {
        $w = Get-VaWindow $r.Handle
        if (-not $w) { $script:vaOwned.Remove($r); continue }
        if (-not (Test-VaOwned $r $w)) { continue }
        $clean = Get-VaClean $r $w
        if ($r.App.ai -and -not $clean.Ok -and -not $All) { continue }
        [pscustomobject]@{ Handle = [IntPtr]$r.Handle; ProcessId = $w.ProcessId; ProcessName = $w.ProcessName; Title = $w.Title
            AppId = $r.App.id; Ai = $clean.Ok; AiWhy = $clean.Message }
    }
}
# Plain text only: line ends become Enter, other control characters are dropped.
function Get-VaPlainText([string]$Text) {
    $t = $Text.Replace("`r`n", "`n").Replace("`r", "`n").Replace("`t", ' ')
    $t = [regex]::Replace($t, '[\x00-\x09\x0B-\x1F\x7F-\x9F\u2028\u2029\uFFFE\uFFFF]', '')
    (-join (Split-VaText $t)).Normalize([Text.NormalizationForm]::FormC)
}
# Splits text into characters, keeping surrogate pairs together. Half pairs are dropped.
function Split-VaText([string]$Text) {
    for ($i = 0; $i -lt $Text.Length; $i++) {
        if ([char]::IsSurrogate($Text[$i])) {
            if ($i + 1 -lt $Text.Length -and [char]::IsSurrogatePair($Text[$i], $Text[$i + 1])) { $Text.Substring($i, 2); $i++ }
        } else { [string]$Text[$i] }
    }
}
# Presses one key if everything is still right. Returns the reason if not.
function Send-VaChecked($Record, [string]$Unit, [int]$Vk, [bool]$Ctrl) {
    if (-not (Wait-VaModifier)) { return 'Ctrl, Alt or the Windows key is held down, so I stopped.' }
    if (-not (Test-VaStillFront $Record)) { return 'Another window came to the front, so I stopped.' }
    $ok = if ($Unit) { Send-VaChar $Unit } else { Send-VaKey $Vk $Ctrl }
    if (-not $ok) { return 'Windows did not let me type there.' }
    ''
}
function Add-VaTyped($Record, [string]$Text, [long]$Before) {
    if (-not $Text) { return }
    Start-Sleep -Milliseconds 30
    [void]$Record.Typed.Add([pscustomobject]@{ Text = $Text; Before = $Before; After = [long](Get-VaLastInput) })
    # After Enter a browser or a sheet has moved on, so what was typed before it can no longer be removed.
    if ($Record.App.id -notin 'notepad', 'word', 'powerpoint' -and $Text.Contains("`n")) { $Record.Typed.Clear() }
}
function Send-Words {
    param([string]$Text)
    try {
        $plain = Get-VaPlainText $Text
        if (-not $plain) { return New-VaResult $false 'There is nothing to write.' }
        if ($script:AssistantDryRun) { return New-VaResult $true "Would type $($plain.Length) characters." }
        Update-VaPending
        $wait = $script:vaPending
        if ($wait -and $wait.App.typing -and ((Get-Date) - $wait.At).TotalSeconds -lt 10) { return New-VaResult $false "$($wait.App.title) is still opening, so I typed nothing. Say it again in a moment." }
        $front = Get-VaFront
        $record = $front.Record
        $last = $script:vaLast
        if ($last -and -not (Test-VaOwned $last (Get-VaWindow $last.Handle))) { $last = $script:vaLast = $null }
        # A window that was just opened but never came to the front is the one the person means.
        if ($record -and $last.Fresh -and $last -ne $record) { $record = $null; $front.Why = "$($last.App.title) is not in front. Click on it first." }
        if (-not $record -and -not $front.Dialog -and $last.App.typing) {
            # Go back to the window used last, as the first version did.
            if (Wait-VaFront $last.Handle 3) {
                Start-Sleep -Milliseconds 400
                $front = Get-VaFront; $record = $front.Record
            }
        }
        if (-not $record) { return New-VaResult $false $front.Why }
        $script:vaLast = $record
        $record.Fresh = $false
        $problem = Get-VaFocusProblem $record
        if ($problem) { return New-VaResult $false $problem }

        $before = [long](Get-VaLastInput)
        $done = New-Object Text.StringBuilder
        $focus = Get-VaFocusHandle $record.Handle
        $clock = [Diagnostics.Stopwatch]::StartNew()
        try {
            foreach ($unit in Split-VaText $plain) {
                # Look at the box again after each word, after a pause, and when the keyboard moved.
                $now = Get-VaFocusHandle $record.Handle
                if ($now -ne $focus -or $clock.ElapsedMilliseconds -gt 250) {
                    $problem = Get-VaFocusProblem $record
                    $focus = $now; $clock.Restart()
                }
                if (-not $problem) { $problem = if ($unit -eq "`n") { Send-VaChecked $record '' 0x0D $false } else { Send-VaChecked $record $unit 0 $false } }
                if ($problem) { break }
                [void]$done.Append($unit)
                if ($unit -in ' ', "`n") { $clock.Reset(); $clock.Start(); $problem = Get-VaFocusProblem $record; if ($problem) { break } }
                Start-Sleep -Milliseconds $script:vaCharDelay
            }
        } finally { Add-VaTyped $record $done.ToString() $before }
        if ($problem) { return New-VaResult $false "$problem I typed $($done.Length) of $($plain.Length) characters." }
        New-VaResult $true "Typed $($done.Length) characters in $($record.App.title)."
    } catch { New-VaResult $false "I could not type: $($_.Exception.Message)" }
}

# Types a sum such as 23*24 into Calculator and gives the answer. 81@ is the square root of 81. The answer is worked out here
# too, so there is one even when the window cannot be typed into. Nothing goes to the AI.
function Send-Sum([string]$Keys) {
    if ($Keys -notmatch '^\d+(\.\d+)?(@|([-+*/]\d+(\.\d+)?)+)$') { return New-VaResult $false 'That is not a sum I can type.' }
    try {
        $c = [Globalization.CultureInfo]::InvariantCulture
        $n = @([regex]::Matches($Keys, '[\d.]+') | ForEach-Object { [decimal]::Parse($_.Value, $c) }); $signs = @([regex]::Matches($Keys, '[-+*/]') | ForEach-Object { $_.Value })
        $answer = $n[0]
        for ($i = 0; $i -lt $signs.Count; $i++) {
            if ($signs[$i] -eq '/' -and $n[$i + 1] -eq 0) { return New-VaResult $true 'Nothing can be divided by zero.' }
            $answer = switch ($signs[$i]) { '+' { $answer + $n[$i + 1] } '-' { $answer - $n[$i + 1] } '*' { $answer * $n[$i + 1] } '/' { $answer / $n[$i + 1] } }
        }
        $root = $Keys.EndsWith('@')
        if ($root) { $answer = [decimal][math]::Sqrt([double]$answer) }
        $sum = if ($root) { "The square root of $($Keys.TrimEnd('@'))" } else { $Keys -replace '\*', ' x ' -replace '([-+/])', ' $1 ' }
        $text = "$sum = $([math]::Round($answer, 8).ToString('#,0.########', $c))"
        if ($script:AssistantDryRun) { return New-VaResult $true "Would type $Keys in Calculator: $text" }
        $record = @($script:vaOwned | Where-Object { $_.App.id -eq 'calculator' -and (Get-VaWindow $_.Handle) })[-1]
        $problem = if (-not $record -or -not (Wait-VaFront $record.Handle 3)) { 'Calculator did not come to the front.' } else {
            Start-Sleep -Milliseconds 150
            Send-VaChecked $record '' 0x1B $false   # Escape: away with what was typed there before
        }
        if (-not $problem) { $r = Send-Words -Text "$Keys$(if (-not $root) { '=' })"; if (-not $r.Ok) { $problem = $r.Message } }
        New-VaResult $true "$text$(if ($problem) { "   (I worked it out myself. $problem)" })"
    } catch { New-VaResult $false "That sum did not work: $($_.Exception.Message)" }
}

# ---- Editing ----

# Is the text before the caret still the text we typed? 'same', 'changed' or 'unknown'.
function Compare-VaText([string]$Typed, [int]$Units) {
    $flat = { param($s) ([string]$s).Replace("`r`n", "`n").Replace("`r", "`n").Replace([char]0xA0, ' ').Replace([char]0x2019, "'").Replace([char]0x2018, "'").Replace([char]0x201C, '"').Replace([char]0x201D, '"').ToLowerInvariant() }
    $state = 'unknown'
    foreach ($try in 1..3) {
        $b = Get-VaTextBefore $Units
        if ($b -and $null -ne $b.Text) {
            if (-not $b.Selected -and (& $flat $b.Text).EndsWith((& $flat $Typed), [StringComparison]::Ordinal)) { return 'same' }
            $state = 'changed'
        }
        Start-Sleep -Milliseconds 150
    }
    $state
}
function Remove-VaTyped($Record) {
    if (-not $Record.Typed.Count) { return New-VaResult $false 'There is nothing of mine to delete here. To delete what is selected, say "Jupiter, cut that".' }
    $item = $Record.Typed[$Record.Typed.Count - 1]
    # Backspace removes one character at a time, also in Hindi, where vowel signs count on their own.
    $units = @(Split-VaText $item.Text)
    $state = Compare-VaText $item.Text $units.Count
    if ($state -eq 'changed') { return New-VaResult $false 'The text here is no longer what I typed, so I deleted nothing. You can say "Jupiter, undo".' }
    if ($state -eq 'unknown' -and [long](Get-VaLastInput) -ne $item.After) {
        return New-VaResult $false 'You used the keyboard or mouse after I typed, so I cannot be sure what to delete. You can say "Jupiter, undo".'
    }
    $left = $units.Count
    $problem = ''
    while ($left -gt 0) {
        $problem = Send-VaChecked $Record '' 0x08 $false
        if ($problem) { break }
        $left--
        Start-Sleep -Milliseconds $script:vaCharDelay
    }
    Start-Sleep -Milliseconds 30
    if ($left -gt 0) {
        $item.Text = -join $units[0..($left - 1)]
        return New-VaResult $false "$problem I deleted $($units.Count - $left) of $($units.Count) characters."
    }
    $Record.Typed.Remove($item)
    if ($Record.Typed.Count) {
        $previous = $Record.Typed[$Record.Typed.Count - 1]
        if ($previous.After -eq $item.Before) { $previous.After = [long](Get-VaLastInput) }
    }
    New-VaResult $true 'Deleted what I typed last.'
}
# Copy and cut: wait for the clipboard to change, and remember that what is on it came from here.
function Send-VaCopy($Record, [int]$Vk, [string]$Done) {
    $old = Get-VaClipNumber
    $problem = Send-VaChecked $Record '' $Vk $true
    if ($problem) { return New-VaResult $false $problem }
    $new = $old
    foreach ($i in 1..10) {
        Start-Sleep -Milliseconds 100
        $now = Get-VaClipNumber
        if ($now -ne $old -and $now -eq $new) { break }
        $new = $now
    }
    if ($new -eq $old) { return New-VaResult $false 'Nothing was selected. Say "Jupiter, select all" first.' }
    $script:vaCleanClip = if ($Record.Outside) { $null } else { $new }
    New-VaResult $true $Done
}
function Send-Edit {
    param([string]$Name)
    try {
        $keys = @{ delete_word = 0x08; select_all = 0x41; copy = 0x43; cut = 0x58; paste = 0x56; undo = 0x5A; redo = 0x59; save = 0x53; newline = 0x0D; enter = 0x0D; delete_that = 0x08 }
        $says = @{ delete_word = 'Deleted a word.'; select_all = 'Selected everything.'; copy = 'Copied.'; cut = 'Cut.'; paste = 'Pasted.'; undo = 'Undone.'; redo = 'Done again.'; newline = 'New line.'; enter = 'Pressed Enter.' }
        if (-not $keys.ContainsKey($Name)) { return New-VaResult $false 'I do not know that edit.' }
        if ($script:AssistantDryRun) { return New-VaResult $true "Would do: $($Name -replace '_', ' ')." }
        Update-VaPending
        # Unlike typing, editing never switches windows by itself.
        $front = Get-VaFront
        $record = $front.Record
        if (-not $record) { return New-VaResult $false $front.Why }
        $script:vaLast = $record
        if ($Name -eq 'newline' -and $record.App.chat) { return New-VaResult $false "In $($record.App.title), Enter sends the message, so I made no new line. To send it, say `"Jupiter, press enter`"." }
        $problem = Get-VaFocusProblem $record
        if ($problem) { return New-VaResult $false $problem }

        if ($Name -eq 'delete_that') { return Remove-VaTyped $record }
        if ($Name -eq 'copy') { return Send-VaCopy $record $keys.copy $says.copy }
        if ($Name -eq 'cut') {
            $r = Send-VaCopy $record $keys.cut $says.cut
            if ($r.Ok) { $record.Typed.Clear() }
            return $r
        }
        if ($Name -eq 'paste') {
            $ours = $null -ne $script:vaCleanClip -and (Get-VaClipNumber) -eq $script:vaCleanClip
            if (-not $ours) {
                # The engine may see this app, and the clipboard may hold a password or a private message.
                if ($record.App.ai -and -not $record.App.whole) { return New-VaResult $false 'I did not paste: this was not copied by me, and Jupiter may see this app. Press Ctrl+V yourself if it is not private.' }
                $record.Outside = $true
            }
        }
        $before = [long](Get-VaLastInput)
        $problem = Send-VaChecked $record '' $keys[$Name] ($Name -notin 'newline', 'enter')
        if ($problem) { return New-VaResult $false $problem }
        if ($Name -in 'newline', 'enter') { Add-VaTyped $record "`n" $before; return New-VaResult $true $says[$Name] }
        if ($Name -eq 'save') {
            Start-Sleep -Milliseconds 30
            $last = if ($record.Typed.Count) { $record.Typed[$record.Typed.Count - 1] }
            if ($last -and $last.After -eq $before) { $last.After = [long](Get-VaLastInput) }
            if ($record.Token) { return New-VaResult $true "Saved in $($script:vaNoteRoot)." }
            return New-VaResult $true 'I pressed save. If a window asks for a name or place, please fill it in yourself.'
        }
        $record.Typed.Clear()
        New-VaResult $true $says[$Name]
    } catch { New-VaResult $false "I could not do that: $($_.Exception.Message)" }
}
