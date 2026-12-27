# Hands one request to the real Freefall agent, with Google Gemini as the model.
#
#   Test-FreefallReady                          -> Ready, Why
#   Invoke-Freefall -Task <text> -App <id> [-Heard <scriptblock>]  -> Ok, Message, LogAs
#
# How it works: Freefall's Python brain runs on this computer only (127.0.0.1, with a new secret
# for every run). Freefall's Windows client runs in Private mode: it captures the windows of ONE
# program and nothing else on the screen. freefall_relay.py stands between them: it hands
# Freefall's questions ("may I press Send?") to the person and passes on only what they answer.
#
# Private mode takes every window of that program. So for most apps this file refuses to start,
# and stops, when the program has a window the assistant did not open. Apps with "whole" in
# apps.json (Brave, YouTube, Spotify, WhatsApp) are used with the person's own windows, because
# they decided that. There only pages of banks, payments and password managers stop a run.
#
# The Gemini key is read from GEMINI_API_KEY and given only to the brain, in its environment.
# Nothing here writes a log. Freefall's own safety checks stay on.
#
# Dot-sourcing this file only defines functions.

function Get-FreefallSettings {
    if (-not $script:FreefallSettings) {
        $runtime = Join-Path $PSScriptRoot 'freefall-runtime'
        $script:FreefallSettings = @{
            Python        = Join-Path $PSScriptRoot 'freefall\.venv\Scripts\python.exe'
            Source        = Join-Path $PSScriptRoot 'freefall\src'
            Client        = Join-Path $runtime 'freefall-windows.exe'
            Config        = Join-Path $runtime 'assistant.toml'
            Relay         = Join-Path $PSScriptRoot 'freefall_relay.py'
            Notes         = Join-Path $env:LOCALAPPDATA 'VoiceAssistant\freefall'   # tips for the AI, written again for every run
            Runtime       = $runtime
            ClientHome    = Join-Path $runtime 'home'                # Freefall keeps this assistant's consent here
            BrainHome     = [Environment]::GetFolderPath('UserProfile')
            Apps          = Join-Path $PSScriptRoot 'apps.json'
            Provider      = 'gemini:gemini-3.5-flash-lite'
            BrainSeconds  = 30       # longest wait for the brain to start
            # What one request may use: calls to the AI, its seconds, after how long Freefall's client gives up, and
            # everything together. The decider is what judges each step before it runs. "local" is a list of words on
            # this computer. For "send hi to Priya" it would ask about every single step, so in whole apps Google's
            # decision model does it, with the same key. Freefall's fixed rules (Send, Enter in a message, payments,
            # sign-in) ask in both cases.
            Small         = @{ Decider = 'local'; Turns = 10; AiSeconds = 150; TaskSeconds = 170; TotalSeconds = 300 }
            Whole         = @{ Decider = 'gemini:gemini-decision-2'; Turns = 20; AiSeconds = 300; TaskSeconds = 320; TotalSeconds = 480 }
        }
    }
    $script:FreefallSettings
}

# $LogAs: what the log gets instead of the message, when that has words from the person's own apps.
function New-FreefallResult([bool]$Ok, [string]$Message, [string]$LogAs) { [pscustomobject]@{ Ok = $Ok; Message = $Message; LogAs = $LogAs } }

# The key, from this process or the user's environment. Never print the result.
function Get-FreefallKey {
    foreach ($scope in 'Process', 'User') {
        $key = [Environment]::GetEnvironmentVariable('GEMINI_API_KEY', $scope)
        if ($key -and $key.Trim()) { return $key.Trim() }
    }
}

function Get-FreefallApps {
    [IO.File]::ReadAllText((Get-FreefallSettings).Apps, [Text.Encoding]::UTF8) | ConvertFrom-Json
}

function Test-FreefallReady {
    $why = ''
    try {
        $s = Get-FreefallSettings
        $missing = @('Client', 'Python', 'Source', 'Config', 'Relay', 'Apps' | Where-Object { -not (Test-Path -LiteralPath $s[$_]) })
        $key = Get-FreefallKey
        if ($missing) { $why = "part of it is missing: $($s[$missing[0]])" }
        elseif (-not $key) { $why = "no Gemini key is set yet. Run set-gemini-key.ps1 in $PSScriptRoot once" }
        elseif ($key -notmatch '^[\x21-\x7e]{20,}$') { $why = 'the value in GEMINI_API_KEY does not look like a key. Run set-gemini-key.ps1 again' }
    } catch { $why = "its files could not be checked ($($_.Exception.Message))" }
    [pscustomobject]@{ Ready = -not $why; Why = $why }
}

# ---- what may be asked ----

# True when the text has one of the words as a word of its own (English or Hindi).
function Find-FreefallWord([string]$Text, [string[]]$Words) {
    $t = $Text.Normalize('FormC')
    foreach ($w in $Words) {
        if (-not $w) { continue }
        $pattern = [regex]::Escape($w.Normalize('FormC')) -replace '\\ ', '\s+'
        if ($t -match "(?i)(?<![\p{L}\p{M}\p{N}])$pattern(?:'?s)?(?![\p{L}\p{M}\p{N}])") { return $w }
    }
}

# Names of blocked apps that are also everyday words. "Draw two people" is fine, "open People" is not.
$script:FreefallEverydayWords = @('signal', 'teams', 'zoom', 'people', 'contacts', 'photo', 'photos', 'gallery', 'calendar',
    'office files', 'journal', 'whiteboard', 'notion', 'to do', 'bank', 'wallet', 'proton', 'registry', 'terminal', 'bash',
    'python', 'idle', 'node', 'firewall', 'services')

# True when an everyday word is used as the name of an app or of the person's own things.
function Test-FreefallAppUse([string]$Text, [string]$Word) {
    $w = [regex]::Escape($Word) -replace '\\ ', '\s+'
    $before = '(?:open|launch|start|use|using|check|read|show(?: me)?|visit|go to|log ?in(?: to)?|sign ?in(?: to)?|my|our|in|on|from|via)'
    # The last ones are Hindi: kholo, khol, par, mein.
    $hindi = @((0x0916, 0x094B, 0x0932, 0x094B), (0x0916, 0x094B, 0x0932), (0x092A, 0x0930), (0x092E, 0x0947, 0x0902) | ForEach-Object { -join [char[]]$_ }) -join '|'
    $after = "(?:app|application|site|website|account|messages?|chats?|kholo|khol|pe|par|mein|$hindi)"
    $Text -match "(?i)\b$before\s+(?:(?:the|my|our|a)\s+)?$w\b" -or $Text -match "(?i)\b$w\s+$after(?![\p{L}\p{M}])"
}

# Why this task may not go to Freefall in this app, or nothing when it may.
function Get-FreefallRefusal([string]$Task, [string]$App, $Apps) {
    $entry = $Apps.apps | Where-Object { $_.id -eq $App } | Select-Object -First 1
    if (-not $entry) { return 'Jupiter may only use apps from the assistant''s list.' }
    if ($entry.ai -ne $true) { return "Jupiter may not use $($entry.title), because it can show personal information." }
    $blockedFiles = @($Apps.blocked | ForEach-Object { $_.windows })
    foreach ($file in $entry.windows) { if ($blockedFiles -contains $file) { return "$($entry.title) is on the blocked list." } }
    if (-not $Task) { return 'Say what Jupiter should do.' }
    if ($Task.Length -gt 600) { return 'That request is too long for Jupiter. Say it in fewer words.' }
    $secret = Find-FreefallWord $Task @('password', 'passcode', 'otp', 'cvv', 'pin number', 'pin code', 'card number',
        'account number', 'api key', 'aadhaar', 'aadhar', 'pan number',
        (-join [char[]](0x092A, 0x093E, 0x0938, 0x0935, 0x0930, 0x094D, 0x0921)))   # "password" in Hindi
    if ($secret) { return "The request mentions `"$secret`". Jupiter never gets passwords or numbers like that. Please do that part yourself." }
    if ($entry.whole) {
        # A message or a song may mention anything. In the browser, places for money and passwords stay out of reach.
        if ($entry.launch.kind -ne 'browser') { return }
        foreach ($b in $Apps.blocked | Where-Object { $_.always }) {
            foreach ($name in @($b.title) + @($b.say)) {
                if (Test-FreefallAppUse $Task $name) { return "Jupiter does nothing with `"$name`", also not in $($entry.title): $($b.why). Please do that part yourself." }
            }
        }
        return
    }
    foreach ($b in $Apps.blocked) {
        $names = @(@($b.title) + @($b.say) | Where-Object { $script:FreefallEverydayWords -notcontains $_ -or (Test-FreefallAppUse $Task $_) })
        $word = Find-FreefallWord $Task $names
        if ($word) { return "The request mentions `"$word`", which is on the blocked list ($($b.title)). Say it without that word, or do it yourself." }
    }
}

# ---- what is on the screen ----

function Initialize-FreefallHelper {
    if ('FreefallRun.Child' -as [type]) { return }
    Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition @'
using System;
using System.Collections;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;
namespace FreefallRun {
    public class Win {
        public long Handle, RootOwner; public uint ProcessId;
        public string Exe, Class, Title; public bool Minimized, Hidden, Tool;
    }

    // Reads window lists the way Freefall's client does (clients/windows/src/winlist.rs, owner()).
    public static class Desktop {
        delegate bool EnumProc(IntPtr h, IntPtr p);
        [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr p);
        [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
        [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
        [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr FindWindowEx(IntPtr parent, IntPtr after, string cls, string title);
        [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint flags);
        [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int index);
        [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out Rect r);
        [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
        [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int attr, out int value, int size);
        [DllImport("kernel32.dll")] static extern IntPtr GetConsoleWindow();
        [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
        [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool QueryFullProcessImageName(IntPtr p, uint flags, StringBuilder s, ref int n);
        struct Rect { public int L, T, R, B; }
        const uint RootOwnerFlag = 3;

        static string ClassOf(IntPtr h) { var s = new StringBuilder(256); GetClassName(h, s, 256); return s.ToString(); }
        static string ExeOf(uint pid) {
            IntPtr p = OpenProcess(0x1000, false, pid);
            if (p == IntPtr.Zero) return "";
            try { var s = new StringBuilder(1024); int n = 1024; return QueryFullProcessImageName(p, 0, s, ref n) ? Path.GetFileName(s.ToString()) : ""; }
            finally { CloseHandle(p); }
        }
        // The process a window belongs to: for a Store app frame, the app inside it.
        static uint OwnerOf(IntPtr h, string cls) {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (cls != "ApplicationFrameWindow" || !ExeOf(pid).Equals("ApplicationFrameHost.exe", StringComparison.OrdinalIgnoreCase)) return pid;
            for (IntPtr c = IntPtr.Zero; (c = FindWindowEx(h, c, "Windows.UI.Core.CoreWindow", null)) != IntPtr.Zero; ) {
                uint inner; GetWindowThreadProcessId(c, out inner);
                if (inner != pid) return inner;
            }
            return pid;
        }
        // The visible windows of every running program with this file name. Titles of other programs are not read.
        public static Win[] WindowsOf(string exe) {
            var found = new List<Win>();
            var names = new Dictionary<uint, string>();
            EnumWindows(delegate(IntPtr h, IntPtr p) {
                if (!IsWindowVisible(h)) return true;
                string cls = ClassOf(h);
                uint pid = OwnerOf(h, cls);
                string name;
                if (!names.TryGetValue(pid, out name)) { name = ExeOf(pid); names[pid] = name; }
                if (!name.Equals(exe, StringComparison.OrdinalIgnoreCase)) return true;
                Rect r; GetWindowRect(h, out r);
                if (r.R <= r.L || r.B <= r.T) return true;
                int cloaked; if (DwmGetWindowAttribute(h, 14, out cloaked, 4) != 0) cloaked = 0;
                var title = new StringBuilder(512); GetWindowText(h, title, 512);
                found.Add(new Win { Handle = h.ToInt64(), RootOwner = GetAncestor(h, RootOwnerFlag).ToInt64(), ProcessId = pid, Exe = name, Class = cls,
                    Title = title.ToString(), Minimized = IsIconic(h), Hidden = cloaked != 0, Tool = (GetWindowLong(h, -20) & 0x80) != 0 });
                return true;
            }, IntPtr.Zero);
            return found.ToArray();
        }
        // The file name of the program in front; empty for the console this assistant itself runs in.
        public static string FrontExe() {
            IntPtr h = GetForegroundWindow();
            if (h == IntPtr.Zero) return "";
            IntPtr own = GetConsoleWindow();
            if (own != IntPtr.Zero && (h == own || h == GetAncestor(own, RootOwnerFlag))) return "";
            return ExeOf(OwnerOf(h, ClassOf(h)));
        }
    }

    // A program that ends with this one: it is in a job that Windows closes when PowerShell goes away.
    public class Child : IDisposable {
        [StructLayout(LayoutKind.Sequential)] struct Basic { public long A, B; public uint Flags; public UIntPtr C, D; public uint E; public UIntPtr F; public uint G, H; }
        [StructLayout(LayoutKind.Sequential)] struct Io { public ulong A, B, C, D, E, F; }
        [StructLayout(LayoutKind.Sequential)] struct Extended { public Basic Limits; public Io Counters; public UIntPtr A, B, C, D; }
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr CreateJobObject(IntPtr security, string name);
        [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr job, int kind, ref Extended info, int size);
        [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
        [DllImport("kernel32.dll")] static extern bool TerminateJobObject(IntPtr job, uint code);
        [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);

        public readonly ConcurrentQueue<string> Lines = new ConcurrentQueue<string>();
        readonly Process process = new Process();
        IntPtr job;

        // hidden: no window, output and errors collected in memory. Otherwise the program shares
        // this console, so it can ask the person questions there; only its normal output is collected.
        public Child(string exe, string[] args, string folder, IDictionary environment, bool hidden) {
            var parts = new List<string>();
            foreach (string a in args) parts.Add(Quote(a));
            var info = new ProcessStartInfo(exe, string.Join(" ", parts.ToArray())) {
                UseShellExecute = false, WorkingDirectory = folder, CreateNoWindow = hidden,
                RedirectStandardOutput = true, RedirectStandardError = hidden, RedirectStandardInput = hidden,
                StandardOutputEncoding = Encoding.UTF8
            };
            if (hidden) info.StandardErrorEncoding = Encoding.UTF8;
            info.EnvironmentVariables.Clear();
            foreach (DictionaryEntry e in environment) info.EnvironmentVariables[e.Key.ToString()] = e.Value.ToString();
            process.StartInfo = info;
            process.OutputDataReceived += Collect;
            process.ErrorDataReceived += Collect;
            job = CreateJobObject(IntPtr.Zero, null);
            var limits = new Extended(); limits.Limits.Flags = 0x2000; // KILL_ON_JOB_CLOSE
            SetInformationJobObject(job, 9, ref limits, Marshal.SizeOf(typeof(Extended)));
            process.Start();
            AssignProcessToJobObject(job, process.Handle);
            process.BeginOutputReadLine();
            if (hidden) process.BeginErrorReadLine();
        }
        void Collect(object sender, DataReceivedEventArgs e) {
            if (e.Data == null) return;
            Lines.Enqueue(e.Data);
            string old; while (Lines.Count > 500 && Lines.TryDequeue(out old)) { }
        }
        // One line for the program's input. Only for hidden programs.
        public void Send(string line) {
            byte[] b = Encoding.UTF8.GetBytes(line + "\n");
            process.StandardInput.BaseStream.Write(b, 0, b.Length);
            process.StandardInput.BaseStream.Flush();
        }
        public int Id { get { return process.Id; } }
        public bool Running { get { return !process.HasExited; } }
        public bool WaitForExit(int ms) { return process.WaitForExit(ms); }
        // The exit code, once all output has arrived.
        public int Finish() { process.WaitForExit(); return process.ExitCode; }
        public void Dispose() {
            if (job == IntPtr.Zero) return;
            TerminateJobObject(job, 1);
            try { if (!process.HasExited) process.Kill(); } catch { }
            try { process.WaitForExit(3000); } catch { }
            CloseHandle(job); job = IntPtr.Zero;
            process.Dispose();
        }
        // Quotes one argument so the program receives exactly this text.
        public static string Quote(string a) {
            var s = new StringBuilder("\"");
            int slashes = 0;
            foreach (char c in a) {
                if (c == '\\') { slashes++; continue; }
                s.Append('\\', c == '"' ? slashes * 2 + 1 : slashes).Append(c);
                slashes = 0;
            }
            return s.Append('\\', slashes * 2).Append('"').ToString();
        }
    }

    // A small window in the corner, above the others. It never takes the keyboard, so the app stays in front.
    public class Note : IDisposable {
        [StructLayout(LayoutKind.Sequential)] struct MonitorInfo { public int Size, L, T, R, B, WorkL, WorkT, WorkR, WorkB; public uint Flags; }
        [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
        [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h, uint flags);
        [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr m, ref MonitorInfo info);
        [DllImport("shcore.dll")] static extern int GetDpiForMonitor(IntPtr m, int kind, out uint x, out uint y);
        class Box : Form {
            protected override bool ShowWithoutActivation { get { return true; } }
            protected override CreateParams CreateParams {
                get { CreateParams p = base.CreateParams; p.ExStyle |= 0x08000000 | 0x80 | 8; return p; }   // never active, not in Alt+Tab, on top
            }
        }
        readonly ManualResetEvent shown = new ManualResetEvent(false);
        readonly Thread thread;
        Box box;
        volatile string answer = "";
        public string Answer { get { return answer; } }   // "yes" or "no" once a button was pressed

        public Note(string title, string text, int seconds, bool question) {
            thread = new Thread(delegate() { try { Run(title, text, seconds, question); } catch { } shown.Set(); });
            thread.SetApartmentState(ApartmentState.STA);
            thread.IsBackground = true;
            thread.Start();
            shown.WaitOne(3000);
        }
        void Run(string title, string text, int seconds, bool question) {
            // Real pixels. Otherwise, with two screens of different scale, the window can land outside both.
            SetThreadDpiAwarenessContext(new IntPtr(-4));
            IntPtr screen = MonitorFromWindow(GetForegroundWindow(), 1);
            MonitorInfo area = new MonitorInfo(); area.Size = Marshal.SizeOf(typeof(MonitorInfo)); GetMonitorInfo(screen, ref area);
            uint dpi, same; if (GetDpiForMonitor(screen, 0, out dpi, out same) != 0) dpi = 96;
            Func<int, int> px = delegate(int n) { return (int)(n * dpi / 96); };
            int wide = px(440), edge = px(16), y = edge;
            box = new Box { FormBorderStyle = FormBorderStyle.None, StartPosition = FormStartPosition.Manual, AutoScaleMode = AutoScaleMode.None,
                ShowInTaskbar = false, TopMost = true, BackColor = Color.FromArgb(32, 33, 36), Text = title };
            foreach (bool head in new bool[] { true, false }) {
                Font font = new Font("Segoe UI", px(head ? 16 : 15), head ? FontStyle.Bold : FontStyle.Regular, GraphicsUnit.Pixel);
                string words = head ? title : text;
                Size size = TextRenderer.MeasureText(words, font, new Size(wide - 2 * edge, 0), TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
                Label label = new Label { Text = words, Font = font, UseMnemonic = false, ForeColor = head ? Color.Gold : Color.White, Location = new Point(edge, y), Size = new Size(wide - 2 * edge, size.Height + px(4)) };
                if (!question) label.Click += delegate { box.Close(); };
                box.Controls.Add(label);
                y += size.Height + px(10);
            }
            DateTime from = DateTime.MaxValue;
            if (question) {
                int x = wide - edge;
                foreach (string name in new string[] { "no", "yes" }) {
                    string n = name;
                    x -= px(130);
                    Button b = new Button { Text = n == "yes" ? "Yes, do it" : "No", Font = new Font("Segoe UI", px(15), GraphicsUnit.Pixel), Location = new Point(x, y + px(4)), Size = new Size(px(130), px(36)),
                        FlatStyle = FlatStyle.Flat, ForeColor = Color.White, BackColor = n == "yes" ? Color.FromArgb(24, 128, 56) : Color.FromArgb(95, 99, 104) };
                    // A click that was already on its way to something else does not count.
                    b.Click += delegate { if (from != DateTime.MaxValue && (DateTime.UtcNow - from).TotalMilliseconds > 700) { answer = n; box.Close(); } };
                    box.Controls.Add(b);
                    x -= px(10);
                }
                y += px(50);
            }
            box.ClientSize = new Size(wide, y + edge - px(6));
            box.Location = new Point(area.WorkR - box.Width - edge, area.WorkB - box.Height - edge);
            box.Shown += delegate { from = DateTime.UtcNow; shown.Set(); };
            System.Windows.Forms.Timer end = new System.Windows.Forms.Timer { Interval = Math.Max(1, seconds) * 1000 };
            end.Tick += delegate { box.Close(); };
            end.Start();
            Application.Run(box);
            end.Dispose();
        }
        public void Dispose() {
            try { if (box != null && box.IsHandleCreated) box.BeginInvoke(new MethodInvoker(box.Close)); } catch (InvalidOperationException) { }
            thread.Join(2000);
        }
    }
}
'@
}

# Two small functions of their own, so the tests can put made-up windows in their place.
function Get-FreefallAppWindows([string]$Exe) { [FreefallRun.Desktop]::WindowsOf($Exe) }
function Get-FreefallFrontExe { [FreefallRun.Desktop]::FrontExe() }

# Pages for money and passwords, by the title of a browser window. Videos and search results about them are fine.
$script:FreefallMoneyPages = '(?i)\b(net ?banking|internet banking|online ?banking|mobile banking|onlinesbi|yono|state bank of india|bank of (baroda|india|maharashtra)' +
    '|(hdfc|icici|axis|kotak( mahindra)?|indusind|yes|idfc first|idbi|canara|union|federal|bandhan|punjab national|central|indian( overseas)?|uco|rbl) bank' +
    '|paytm|phonepe|google pay|gpay|paypal|razorpay|digilocker|password manager|bitwarden|1password|lastpass|dashlane|nordpass|proton pass|keepass(xc)?|authenticator|brave wallet)\b'
$script:FreefallOtherPages = '(^|- )YouTube( - Brave.*)?$| - (Google|Brave|Bing) Search( - Brave.*)?$|^(\(\d+\) )?WhatsApp'

# Checks that Freefall would see only windows it may see. Returns the reason not to go on, or
# nothing. $Watch holds Title, Exe, Handles, CleanTitle, BlockedFiles, and Whole for apps that
# may be used with all their windows.
function Get-FreefallWindowProblem($Watch, [switch]$Starting) {
    $front = Get-FreefallFrontExe
    if ($front -and $Watch.BlockedFiles -contains $front) { return "a blocked app ($front) is in front" }

    if ($Watch.Whole) {
        $all = @(Get-FreefallAppWindows $Watch.Exe)
        if (-not @($all | Where-Object { $Watch.Handles -contains $_.Handle })) { return "the $($Watch.Title) window is gone" }
        foreach ($w in $all | Where-Object { -not $_.Minimized -and -not $_.Hidden }) {
            if ($w.Class -eq '#32770') { return "$($Watch.Title) opened a dialog, which can show the names of your files" }
            if ($Watch.Browser -and $w.Title -notmatch $script:FreefallOtherPages -and $w.Title -match $script:FreefallMoneyPages) {
                return "a page for money or passwords is open in the browser (`"$($Matches[1])`"), and Jupiter never works there"
            }
        }
        return
    }

    $others = "$($Watch.Title) has other windows open, also counting minimized ones, and Jupiter could show them to Gemini. Close them first, or use another app"
    $all = @(Get-FreefallAppWindows $Watch.Exe)
    $mine = @($all | Where-Object { $Watch.Handles -contains $_.Handle })
    if (-not $mine) { return "the $($Watch.Title) window the assistant opened is gone" }
    if (@($all | Select-Object -ExpandProperty ProcessId -Unique).Count -gt 1) {
        return $others
    }
    foreach ($w in $all) {
        if ($Watch.Handles -contains $w.Handle) { continue }
        if ($w.Class -eq '#32770') { return "$($Watch.Title) opened a dialog, which can show the names of your files" }
        if ($Watch.Handles -contains $w.RootOwner) { continue }                  # a menu or popup of our window
        if (-not $w.Title -and ($w.Tool -or $w.Hidden)) { continue }             # a tooltip or an empty helper window
        if ($w.Hidden -and $w.Class -eq 'Windows.UI.Core.CoreWindow') { continue } # the inside of a minimized Store app
        return $others
    }
    foreach ($w in $mine) {
        if ($Watch.CleanTitle -and $w.Title -notmatch $Watch.CleanTitle) { return "the $($Watch.Title) window no longer shows a new, empty file" }
        $page = Find-FreefallWord $w.Title @('whatsapp', 'telegram', 'discord', 'slack', 'messenger', 'instagram', 'facebook', 'linkedin',
            'gmail', 'inbox', 'outlook', 'google drive', 'google photos', 'google calendar', 'google contacts', 'google account', 'onedrive',
            'icloud', 'dropbox', 'paytm', 'phonepe', 'paypal', 'net banking', 'netbanking', 'digilocker')
        if ($page) { return "the page in $($Watch.Title) looks personal (`"$page`")" }
    }
    if ($Starting -and -not @($mine | Where-Object { -not $_.Minimized -and -not $_.Hidden })) {
        return "the $($Watch.Title) window is minimized. Bring it back first"
    }
}

# True when this app shows windows the assistant did not open. Freefall would refuse to start then.
function Test-FreefallOtherWindows([string]$App) {
    Initialize-FreefallHelper
    $entry = (Get-FreefallApps).apps | Where-Object { $_.id -eq $App } | Select-Object -First 1
    if ($entry.whole) { return $false }   # there they may be seen
    $opened = @(Get-AssistantWindows -All | Where-Object { $_.AppId -eq $App } | ForEach-Object { [long]$_.Handle })
    foreach ($exe in $entry.windows) {
        foreach ($w in @(Get-FreefallAppWindows $exe)) {
            if ($opened -contains $w.Handle -or $opened -contains $w.RootOwner) { continue }
            if (-not $w.Title -and ($w.Tool -or $w.Hidden)) { continue }
            if ($w.Hidden -and $w.Class -eq 'Windows.UI.Core.CoreWindow') { continue }
            return $true
        }
    }
    $false
}

# ---- running it ----

# A short list of Windows' own variables. Everything else, such as other keys or FREEFALL_
# settings, stays out of Freefall's programs.
function Get-FreefallEnvironment([string]$HomeFolder, [hashtable]$Extra) {
    $e = @{}
    foreach ($n in 'SystemRoot', 'windir', 'SystemDrive', 'TEMP', 'TMP', 'APPDATA', 'LOCALAPPDATA', 'ProgramData',
        'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY') {
        $v = [Environment]::GetEnvironmentVariable($n)
        if ($v) { $e[$n] = $v }
    }
    $e['PATH'] = "$env:SystemRoot\System32;$env:SystemRoot"
    $e['USERPROFILE'] = $HomeFolder
    foreach ($n in $Extra.Keys) { $e[$n] = $Extra[$n] }
    $e
}

function New-FreefallToken {
    $bytes = New-Object byte[] 32
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($bytes) } finally { $random.Dispose() }
    -join ($bytes | ForEach-Object { $_.ToString('x2') })
}

function Get-FreefallFreePort {
    $listener = New-Object Net.Sockets.TcpListener ([Net.IPAddress]::Loopback), 0
    $listener.Start()
    try { $listener.LocalEndpoint.Port } finally { $listener.Stop() }
}

# Tips for the AI about this app, in the file where Freefall keeps its users' notes per app.
function Write-FreefallTips([string]$Exe, $Tips) {
    $folder = (Get-FreefallSettings).Notes
    [void](New-Item -ItemType Directory -Force $folder)
    if (-not $Tips) {
        $Tips = 'Shortcuts with ctrl, alt or shift do not work here. Use the listed elements and clicks.',
            'In done "..." write the result itself in one short sentence, for example: 8 x 8 = 64.'
    }
    $notes = @{ version = 1; apps = @{ [IO.Path]::GetFileNameWithoutExtension($Exe) = @($Tips) } }
    [IO.File]::WriteAllText((Join-Path $folder 'app-notes.json'), ($notes | ConvertTo-Json -Depth 4), (New-Object Text.UTF8Encoding $false))
}

# Starts the brain on this computer only. It ends when its input closes or this process ends.
function Start-FreefallBrain([int]$Port, [string]$Token, [string]$Key, [string]$Provider, $Plan) {
    $s = Get-FreefallSettings
    $extra = @{
        PYTHONPATH = $s.Source; PYTHONDONTWRITEBYTECODE = '1'; PYTHONUTF8 = '1'; PYTHONUNBUFFERED = '1'
        FREEFALL_OWNER_TOKEN = $Token; FREEFALL_EXIT_WITH_APP = '1'
        FREEFALL_MAX_TURNS = "$($Plan.Turns)"; FREEFALL_MAX_SECONDS = "$($Plan.AiSeconds)"
        FREEFALL_DATA_DIR = $s.Notes; FREEFALL_APP_NOTES = 'true'
        FREEFALL_RISK_TIMEOUT_S = '8'   # the decider's first answer takes longer than the usual 2.5 seconds
    }
    if ($Key) { $extra['GEMINI_API_KEY'] = $Key }
    # The model and the decider are one company, so nobody else gets anything. off: no speech.
    $arguments = @('-s', '-P', '-m', 'freefall.cli', 'serve', '--host', '127.0.0.1', '--port', "$Port", '--config', $s.Config,
        '--provider', $Provider, '--decider', $Plan.Decider, '--stt', 'off', '--only-named-hosted')
    New-Object FreefallRun.Child $s.Python, $arguments, $s.Runtime, (Get-FreefallEnvironment $s.BrainHome $extra), $true
}

# Stands between the client and the brain. It gets no key. The request goes to its input, never on a command line.
function Start-FreefallRelay([int]$BrainPort) {
    $s = Get-FreefallSettings
    New-Object FreefallRun.Child $s.Python, @('-s', '-P', '-B', $s.Relay, '--brain', "$BrainPort"), $s.Runtime, (Get-FreefallEnvironment $s.BrainHome @{ PYTHONUTF8 = '1' }), $true
}

# Freefall's client for one program, in this console. It gets no key, and not the request: the relay puts that in.
function Start-FreefallClient([string]$Url, [string]$Token, [string]$Exe, [int]$Seconds) {
    $s = Get-FreefallSettings
    $extra = @{ FREEFALL_OWNER_TOKEN = $Token; FREEFALL_OWNER_BRAIN = $Url }
    $arguments = @('--brain', $Url, '--mode', 'background', '--private', [IO.Path]::GetFileNameWithoutExtension($Exe),
        '--seconds', "$Seconds", '--text', 'The voice assistant puts the request in here.')
    New-Object FreefallRun.Child $s.Client, $arguments, $s.Runtime, (Get-FreefallEnvironment $s.ClientHome $extra), $false
}

function Read-FreefallLines($Child) {
    $line = $null
    while ($Child.Lines.TryDequeue([ref]$line)) { $line }
}

# ---- questions, answers and the result ----

function Get-FreefallTime { ([DateTime]::UtcNow - [DateTime]'1970-01-01').TotalSeconds }

# A small window in the corner that never takes the keyboard. With -Question it has the buttons "Yes, do it" and "No",
# and Answer is "yes" or "no" once one was pressed. Dispose closes it.
function Show-FreefallNote([string]$Title, [string]$Text, [int]$Seconds, [switch]$Question) {
    Initialize-FreefallHelper
    New-Object FreefallRun.Note $Title, $Text, $Seconds, ([bool]$Question)
}

# Takes in what the relay reports. $Run holds one run: Title, Handle, Relay, Said, End, Problems, Refused, Ask, Answer.
function Read-FreefallEvents($Run) {
    foreach ($line in @(Read-FreefallLines $Run.Relay)) {
        try { $e = $line | ConvertFrom-Json } catch { continue }
        switch ([string]$e.event) {
            'step' { Write-Host "    $($e.what)" -ForegroundColor DarkGray }
            'say' { $Run.Said += [string]$e.text }
            'problem' { $Run.Problems += $e; Write-Host "    that did not work: $($e.what)" -ForegroundColor DarkGray }
            'refused' { $Run.Refused = [string]$e.what }
            'end' { $Run.End = $e }
            'closed' { $Run.Closed = $true }
            'asked' { if ($Run.Ask -and $Run.Ask.Id -eq $e.id) { $Run.Ask.Box.Dispose(); $Run.Ask = $null; $Run.Answer = 'late' } }   # no answer in time
            'ask' {
                Write-Host "`n  Jupiter asks. It wants to:" -ForegroundColor Yellow
                Write-Host "    $($e.what)" -ForegroundColor White
                Write-Host "  Say `"yes do it`" or `"no`", or click in the small window. No answer in $($e.seconds) seconds means no.`n" -ForegroundColor Yellow
                $box = Show-FreefallNote "Jupiter asks, in $($Run.Title)" "It wants to $($e.what)." ($e.seconds + 5) -Question
                $Run.Ask = @{ Id = [string]$e.id; At = Get-FreefallTime; Box = $box }
                try { [Media.SystemSounds]::Exclamation.Play() } catch { }
            }
        }
    }
}

# Passes the person's answer on. The small window goes first and the app comes back to the front: Freefall cannot
# click what is covered, and its typing arrives only in the window in front.
function Send-FreefallAnswer($Run, [bool]$Yes) {
    $ask = $Run.Ask
    $Run.Ask = $null
    $ask.Box.Dispose()
    if ($Yes) { [void](Show-AssistantWindow $Run.Handle) }
    $Run.Relay.Send((@{ answer = $ask.Id; approved = $Yes } | ConvertTo-Json -Compress))
    $Run.Answer = if ($Yes) { 'yes' } else { 'no' }
    Write-Host "  You said $($Run.Answer)." -ForegroundColor $(if ($Yes) { 'Green' } else { 'Yellow' })
}

# What the person clicked or said since the last look. Returns the reason to stop the run, or nothing.
# $Heard gives objects with Answer ("yes", "no", also for "stop", or "other" for a new request) and At, the time when it was said.
function Read-FreefallAnswers($Run, [scriptblock]$Heard) {
    if ($Run.Ask -and $Run.Ask.Box.Answer) { Send-FreefallAnswer $Run ($Run.Ask.Box.Answer -eq 'yes') }
    if (-not $Heard) { return }
    try { $said = @(& $Heard) } catch { return 'you asked it to stop' }   # when this breaks, nobody could stop it any more
    foreach ($a in $said) {
        if ($a.Answer -eq 'other') { return 'you asked for something else' }   # also with a question open: that is then not answered
        if ($a.Answer -eq 'no') {
            if (-not $Run.Ask -or $a.At -le $Run.Ask.At) { return 'you asked it to stop' }
            Send-FreefallAnswer $Run $false
        }
        elseif ($a.Answer -eq 'yes') {
            # Saying it takes half a second. One that ended earlier was not meant for this question.
            if ($Run.Ask -and $a.At -gt $Run.Ask.At + 0.5) { Send-FreefallAnswer $Run $true }
            elseif ($Run.Consent) { Write-Host '  Jupiter''s own question needs the keyboard: click this window and press Enter.' -ForegroundColor Yellow }
            else { Write-Host '  There is no question to say yes to right now.' -ForegroundColor Yellow }
        }
    }
}

# What to tell the person, from how the run ended.
function Get-FreefallOutcome($Run) {
    $note = "$($Run.End.note)".Trim()
    $said = if ($Run.Said) { $Run.Said[-1].Trim() } else { '' }
    $log = if ($Run.Private) { 'Jupiter finished. (Its words are not saved.)' } else { '' }
    if ($Run.End.done) {
        if ($said -and $note -eq $said) {   # it ended on words to the person, and does not wait for an answer
            $more = if ($said.EndsWith('?')) { ' To answer, say the whole request again with that in it.' } else { '' }
            return New-FreefallResult $true "Jupiter says: $said$more" $log
        }
        if ($note -and $note -notlike 'verified complete by *') { return New-FreefallResult $true "Jupiter: $note" $log }
        return New-FreefallResult $true "Jupiter finished. $said".Trim() $log
    }
    $codes = @($Run.Problems | ForEach-Object { [string]$_.code })
    $texts = @($Run.Problems | ForEach-Object { [string]$_.what }) + $note
    $last = @($texts | Where-Object { $_ -and $_ -ne $note })[-1]
    $http = '(?:HTTP |^|error:? |status:? |code:? )'   # a bare number can also be something on the page
    $why = if ($Run.Refused) { "it wanted to $($Run.Refused). It never does that, so please do that part yourself" }
        elseif ($Run.Answer -eq 'no') { 'you said no to its question' }
        elseif ($Run.Answer -eq 'late') { 'nobody answered its question' }
        elseif ($texts -match "${http}429\b|quota|RESOURCE_EXHAUSTED|rate.?limit") { 'the free limit of your Gemini key is used up for now. Try again in a minute, and if that does not help, tomorrow' }
        elseif ($texts -match "${http}40[13]\b|API.key|PERMISSION_DENIED|UNAUTHENTICATED") { 'Google did not accept the Gemini key. Run set-gemini-key.ps1 again' }
        elseif ($texts -match "${http}404\b") { 'Google does not know the Gemini model that is set. It may have been replaced by a newer one' }
        elseif ($texts -match 'ConnectError|ConnectTimeout|getaddrinfo') { 'Google could not be reached. Please check the internet connection' }
        elseif ($texts -match "${http}50\d\b|overloaded|UNAVAILABLE|DEADLINE_EXCEEDED|ReadTimeout|ReadError|RemoteProtocolError|Server disconnected|Timeout") { 'Google''s Gemini did not answer. Try again in a moment' }
        elseif ($codes -contains 'max_turns') { 'it needed too many steps. Try a smaller request' }
        elseif ($codes -contains 'timeout') { 'it took too long. Try a smaller request' }
        elseif ($last -match 'off_target_window') { "another window was over $($Run.Title). Leave $($Run.Title) in front while it works" }
        elseif ($codes -contains 'stuck') { 'the same step did not work several times' }
        elseif ($codes -contains 'unverified') { 'it thinks it is done, but the window does not show that. Please check' }
        elseif ($note) { $note } else { 'it ended without a reason' }
    New-FreefallResult $false "Jupiter did not finish: $why.$(if ($said) { " It said: $said" })" $(if ($Run.Private) { "Jupiter did not finish. ($(@($codes | Where-Object { $_ }) -join ', '))" })
}

# Freefall prints its question itself, but its other lines land on top of it. This says clearly that it waits.
function Show-FreefallQuestion([string]$Title) {
    $bar = '  ' + '=' * 66
    Write-Host "`n$bar`n  FREEFALL IS WAITING FOR YOUR ANSWER" -ForegroundColor Yellow
    Write-Host "  May it send pictures and text of the $Title window to Google Gemini?" -ForegroundColor White
    Write-Host '    To accept:  click this window and press ENTER' -ForegroundColor White
    Write-Host '    To refuse:  click this window, type n and press ENTER' -ForegroundColor White
    Write-Host "  You are asked only once. Nothing is sent before you accept.`n$bar" -ForegroundColor Yellow
    try { [Media.SystemSounds]::Exclamation.Play() } catch { }
}

function Invoke-Freefall {
    param([string]$Task, [string]$App, [scriptblock]$Heard)
    $ErrorActionPreference = 'Stop'
    $brain = $null; $relay = $null; $client = $null; $port = 0; $key = $null
    $run = @{ Title = ''; Handle = 0; Relay = $null; Said = @(); End = $null; Problems = @(); Refused = ''; Ask = $null; Answer = ''; Closed = $false; Consent = $false; Private = $false }
    $started = Get-Date
    try {
        $s = Get-FreefallSettings
        $Task = ($Task -replace '[\p{Cc}\p{Z}\s]+', ' ').Trim()
        $apps = Get-FreefallApps
        $refusal = Get-FreefallRefusal $Task $App $apps
        if ($refusal) { return New-FreefallResult $false $refusal }
        $entry = $apps.apps | Where-Object { $_.id -eq $App } | Select-Object -First 1
        $plan = if ($entry.whole) { $s.Whole } else { $s.Small }
        $run.Title = $entry.title; $run.Private = [bool]$entry.whole
        $model = $s.Provider -replace '^[^:]*:', ''
        if ($script:AssistantDryRun) {
            return New-FreefallResult $true "Dry run: would ask Jupiter ($model) to do this in $($entry.title): $Task" "Dry run: would ask Jupiter in $($entry.title)"
        }
        $ready = Test-FreefallReady
        if (-not $ready.Ready) { return New-FreefallResult $false "Jupiter cannot run: $($ready.Why)." }
        Initialize-FreefallHelper

        # Only a window the assistant opened or was allowed to take. Get-AssistantWindows lists it only
        # while it shows nothing personal, except for whole apps.
        $opened = @(Get-AssistantWindows | Where-Object { $_ -and $_.AppId -eq $App } | ForEach-Object { [long]$_.Handle })
        if (-not $opened -and (Get-Command Get-AssistantWindows).Parameters.ContainsKey('All')) {
            $why = @(Get-AssistantWindows -All | Where-Object { $_.AppId -eq $App -and $_.AiWhy })[0].AiWhy
            if ($why) { return New-FreefallResult $false "Jupiter was not started: $why." }
        }
        if (-not $opened) { return New-FreefallResult $false "There is no$(if (-not $entry.whole) { ' clean' }) $($entry.title) window that the assistant opened, and Jupiter uses only those. Say `"Jupiter, open $($entry.title)`" first." }
        $exe = @($entry.windows | Where-Object { @(Get-FreefallAppWindows $_ | Where-Object { $opened -contains $_.Handle }) }) | Select-Object -First 1
        if (-not $exe) { return New-FreefallResult $false "The $($entry.title) window the assistant opened is gone. Say `"Jupiter, open $($entry.title)`" again." }
        # The windows come topmost first, so this is the one that Freefall will use.
        $run.Handle = [long]@(Get-FreefallAppWindows $exe | Where-Object { $opened -contains $_.Handle })[0].Handle
        $clean = if ($entry.launch -and $entry.launch.PSObject.Properties['cleanTitle']) { [string]$entry.launch.cleanTitle } else { '' }
        $watch = @{ Title = $entry.title; Exe = $exe; Handles = $opened; CleanTitle = $clean; BlockedFiles = @($apps.blocked | ForEach-Object { $_.windows })
            Whole = [bool]$entry.whole; Browser = $entry.launch.kind -in 'browser', 'page' }
        $problem = Get-FreefallWindowProblem $watch -Starting
        if ($problem) { return New-FreefallResult $false "Jupiter was not started: $problem." }

        $sees = if (-not $entry.whole) { "only the $($entry.title) window the assistant opened" } elseif ($watch.Browser) { 'your open Brave windows, and no other program' } else { "$($entry.title), and no other program" }
        Write-Host "  Jupiter will see $sees. Pictures of it, its text and your request go to Google Gemini ($model)." -ForegroundColor Cyan
        Write-Host "  With a free Gemini key, Google may use them to improve its products and people may read them.$(if (-not $entry.whole) { ' Keep personal things out of that window.' })" -ForegroundColor Cyan
        Write-Host "  Leave $($entry.title) in front while it works. To stop: press Esc twice quickly, say `"stop`", or press Ctrl+C here." -ForegroundColor Cyan

        $consent = Join-Path $s.ClientHome '.freefall\client-consent.json'   # Freefall writes it when the person accepts
        $run.Consent = -not (Test-Path -LiteralPath $consent)
        $asked = $false

        # The reason to stop now, or nothing. Used the whole time from here on.
        $check = {
            $stop = Read-FreefallAnswers $run $Heard
            if ($stop) { $stop }
            elseif (((Get-Date) - $started).TotalSeconds -gt $plan.TotalSeconds) { 'it took too long' }
            else { Get-FreefallWindowProblem $watch }
        }

        Write-FreefallTips $exe $entry.tips
        $port = Get-FreefallFreePort
        $token = New-FreefallToken
        $key = Get-FreefallKey
        $brain = Start-FreefallBrain $port $token $key $s.Provider $plan
        $relay = $run.Relay = Start-FreefallRelay $port
        # Freefall takes "open ..." at the start for the name of a program ("open lyrics of ..."). With the place first the AI gets it.
        $words = if ($Task -match '(?i)^\W*(?:\w+ ){0,3}open\b') { "In $($entry.title): $Task" } else { $Task }
        $relay.Send((@{ task = $words; page = [bool]$entry.whole; chat = [bool]$entry.chat } | ConvertTo-Json -Compress))
        $said = @(); $first = @(); $listening = $null; $front = $null
        $waited = [Diagnostics.Stopwatch]::StartNew()
        while (-not $listening -or -not $front) {
            $said += @(Read-FreefallLines $brain)
            $listening = $said | Where-Object { $_ -like 'brain listening on *' } | Select-Object -First 1
            if (-not $front) {
                $first += @(Read-FreefallLines $relay)
                $front = @($first | Where-Object { $_ -match '^\{"event": "ready", "port": (\d+)\}$' } | ForEach-Object { [int]$Matches[1] })[0]
            }
            if ($listening -and $front) { break }
            $stop = & $check
            if ($stop) { return New-FreefallResult $false "Jupiter was stopped: $stop." }
            if (-not $brain.Running -or -not $relay.Running -or $waited.Elapsed.TotalSeconds -gt $s.BrainSeconds) {
                $why = (@(@($said) + $first | Where-Object { $_ })[-1] -replace [regex]::Escape($key), '[key]')
                return New-FreefallResult $false "Jupiter's brain did not start. It said: $why"
            }
            Start-Sleep -Milliseconds 100
        }
        # The brain names its model and safety checker. Anything else than asked for: no run.
        if ($listening -ne "brain listening on ws://127.0.0.1:$port/v1/session (provider=$($s.Provider) decider=$($plan.Decider))") {
            return New-FreefallResult $false 'Jupiter''s brain started with other settings than asked for, so nothing was sent.'
        }

        $stop = & $check
        if ($stop) { return New-FreefallResult $false "Jupiter was stopped: $stop." }
        [void](Show-AssistantWindow $run.Handle)
        # An Enter pressed earlier must not answer Freefall's question.
        try { $Host.UI.RawUI.FlushInputBuffer() } catch { }
        $client = Start-FreefallClient "ws://127.0.0.1:$front/v1/session" $token $exe $plan.TaskSeconds
        $lines = @()
        $next = (Get-Date).AddSeconds(1.5)   # by then Freefall's own lines and question are there
        while ($client.Running) {
            Read-FreefallEvents $run
            $stop = & $check
            if ($stop) { return New-FreefallResult $false "Jupiter was stopped: $stop." }
            [void](Read-FreefallLines $brain)   # thrown away: kept nowhere
            $lines += @(Read-FreefallLines $client)
            if ($run.Consent) {
                if (Test-Path -LiteralPath $consent) { $run.Consent = $false; Write-Host '  Accepted. Jupiter is working now.' -ForegroundColor Green }
                elseif ((Get-Date) -ge $next) { Show-FreefallQuestion $entry.title; $asked = $true; $next = (Get-Date).AddSeconds(25) }
            }
            Start-Sleep -Milliseconds 100
        }
        $code = $client.Finish()
        $lines += @(Read-FreefallLines $client)
        $waited.Restart()
        do { Read-FreefallEvents $run; if ($run.Closed) { break }; Start-Sleep -Milliseconds 50 } while ($relay.Running -and $waited.Elapsed.TotalSeconds -lt 2)

        if ($lines -contains 'stopped: Esc pressed twice') { return New-FreefallResult $false 'Jupiter was stopped: you pressed Esc twice.' }
        if ($code -eq 3) { return New-FreefallResult $false 'Another Freefall program is already running. Close it first.' }
        if ($run.End) { return Get-FreefallOutcome $run }
        if ($asked -and -not (Test-Path -LiteralPath $consent)) { return New-FreefallResult $false 'Jupiter did nothing and sent nothing: its question was not accepted.' }
        foreach ($l in $lines) { Write-Host "    $($l.Replace($key, '[key]'))" -ForegroundColor DarkGray }
        return New-FreefallResult $false 'Jupiter ended without doing anything. The lines above say why.'
    } catch {
        $why = $_.Exception.Message
        if ($key) { $why = $why -replace [regex]::Escape($key), '[key]' }
        return New-FreefallResult $false "Jupiter could not run: $why"
    } finally {
        # Also runs after Ctrl+C. The brain goes first: from then on nothing can reach Google.
        # The client then notices, lets go of the app and ends; if not, it is ended too.
        if ($brain) { $brain.Dispose() }
        if ($run.Ask) { $run.Ask.Box.Dispose() }
        if ($client) {
            if ($client.Running) { [void]$client.WaitForExit(300) }
            $client.Dispose()
        }
        if ($relay) { $relay.Dispose() }
        if ($port) {
            # The brain's own note about its port, which it cannot remove when it is ended.
            $file = Join-Path (Get-FreefallSettings).BrainHome ".freefall\control-$port.json"
            if ((Test-Path -LiteralPath $file) -and (Get-Item -LiteralPath $file).LastWriteTime -ge $started) { Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue }
        }
    }
}
