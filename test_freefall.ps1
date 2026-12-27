# Tests freefall.ps1 without touching the desktop: made-up windows, a made-up key and no way to the
# internet. Most runs use one small program as stand-in for Freefall's client, its brain and the relay.
# Freefall's real brain is started on this computer only, and its real client only in --fake mode or
# as a connection check.
#   powershell -ExecutionPolicy Bypass -File test_freefall.ps1
$ErrorActionPreference = 'Stop'
$script:failed = 0
function Check([string]$name, $ok, $detail = '') {
    if ($ok) { Write-Host "ok    $name" } else { $script:failed++; Write-Host "FAIL  $name  $detail" -ForegroundColor Red }
}
function Hush([scriptblock]$run) { & $run 6>$null }   # without the lines meant for the person

$out = . (Join-Path $PSScriptRoot 'freefall.ps1')
Check 'loading the file does nothing else' ($null -eq $out -and -not ('FreefallRun.Child' -as [type]))

$temp = Join-Path ([IO.Path]::GetTempPath()) "freefall-test-$PID"
New-Item -ItemType Directory -Path $temp, "$temp\home" | Out-Null
$oldKey = $env:GEMINI_API_KEY; $oldProxy = $env:HTTPS_PROXY
$KEY = 'not-a-real-key-' + [guid]::NewGuid().ToString('n')
$env:HTTPS_PROXY = 'http://127.0.0.1:9'     # nothing listens there: no request can leave
$s = Get-FreefallSettings
$real = $s.Clone()

try {
    # ---- the real list of apps ----
    if (Test-Path $s.Apps) {
        $list = Get-FreefallApps
        $bad = @($list.apps | Where-Object { $_.ai } | Where-Object { $e = $_; -not $e.windows -or ($e.windows | Where-Object { @($list.blocked | ForEach-Object { $_.windows }) -contains $_ }) })
        Check 'no app for Jupiter is also blocked' (-not $bad) ($bad.id -join ', ')
        Check 'Notepad is refused' ((Get-FreefallRefusal 'write hello' 'notepad' $list) -match 'personal')
        foreach ($t in 'draw two people under a tree', 'make a calendar for January', 'write a to do list for the week', 'zoom in and draw a house',
            'make a table of bank holidays', 'write about traffic signals and a stop signal', 'write a poem about a photo') {
            $why = Get-FreefallRefusal $t 'paint' $list; Check "everyday words are fine: $t" (-not $why) $why
        }
        foreach ($t in 'open people', 'check my calendar', 'open my bank', 'go to Teams and say hi', 'join on zoom', 'show me my photos', 'people kholo', 'open the terminal',
            'send a Telegram to Asha', 'read my gmail', 'log in to paytm') {
            Check "blocked app is refused: $t" ((Get-FreefallRefusal $t 'paint' $list) -match 'blocked list')
        }
        foreach ($c in @(@('brave', 'open paytm and check'), @('brave', 'check my bank'), @('brave', 'open bitwarden'), @('brave', 'type my password in facebook'), @('whatsappweb', 'send Rahul the OTP 1234'))) {
            Check "stays out of reach in $($c[0]): $($c[1])" ([bool](Get-FreefallRefusal $c[1] $c[0] $list))
        }
        foreach ($c in @(@('brave', 'read my gmail'), @('brave', 'make a list of bank holidays'), @('whatsappweb', 'tell Rahul I sent it on paytm'), @('spotify', 'play people are people'), @('youtube', 'play a video about paytm'))) {
            $why = Get-FreefallRefusal $c[1] $c[0] $list; Check "allowed in $($c[0]): $($c[1])" (-not $why) $why
        }
        Check 'Paint is allowed' (-not (Get-FreefallRefusal 'draw a circle' 'paint' $list)) (Get-FreefallRefusal 'draw a circle' 'paint' $list)
    }

    # ---- a small list of apps for the rest ----
    $hindi = -join [char[]](0x0935, 0x094D, 0x0939, 0x093E, 0x091F, 0x094D, 0x0938, 0x090F, 0x092A)   # WhatsApp
    $json = @{
        apps    = @(
            @{ id = 'paint'; title = 'Paint'; ai = $true; windows = @('mspaint.exe'); launch = @{ cleanTitle = '^\*?Untitled - Paint$' } },
            @{ id = 'chrome'; title = 'Google Chrome'; ai = $true; windows = @('chrome.exe'); launch = @{} },
            @{ id = 'brave'; title = 'Brave'; ai = $true; whole = $true; windows = @('brave.exe'); launch = @{ kind = 'browser' }; tips = @('First tip "quoted".', 'Second tip.') },
            @{ id = 'notepad'; title = 'Notepad'; ai = $false; windows = @('Notepad.exe') })
        blocked = @(@{ title = 'WhatsApp'; say = @('whatsapp', 'whats app', $hindi); windows = @('WhatsApp.exe') }, @{ title = 'Mail'; say = @('gmail', 'mail'); windows = @('olk.exe') })
    } | ConvertTo-Json -Depth 6
    [IO.File]::WriteAllText("$temp\apps.json", $json, (New-Object Text.UTF8Encoding $false))
    $s.Apps = "$temp\apps.json"
    $s.ClientHome = "$temp\home"
    $s.Notes = "$temp\notes"
    $apps = Get-FreefallApps

    Check 'unknown app refused' ((Get-FreefallRefusal 'x' 'nope' $apps) -match 'list')
    Check 'app without ai refused' ((Get-FreefallRefusal 'x' 'notepad' $apps) -match 'personal')
    foreach ($t in 'open WhatsApp and say hi', 'send a whats  app message', "$hindi kholo", 'check my Gmail', "read mail's text") {
        Check "blocked app named, case $((++$n))" ((Get-FreefallRefusal $t 'chrome' $apps) -match 'blocked list')
    }
    foreach ($t in 'type my password abc', 'enter the OTP 1234') { Check "secret named: $($t.Split()[0])" ((Get-FreefallRefusal $t 'chrome' $apps) -match 'never gets') }
    Check 'part of a word is fine' (-not (Get-FreefallRefusal 'draw a mailbox' 'paint' $apps))
    Check 'empty and very long requests refused' ((Get-FreefallRefusal '' 'paint' $apps) -and (Get-FreefallRefusal ('a ' * 400) 'paint' $apps))

    # ---- readiness, with and without a key ----
    function Get-FreefallKey { $script:fakeKey }
    $script:fakeKey = $null
    $r = Test-FreefallReady
    Check 'not ready without a key, and says how to add one' (-not $r.Ready -and $r.Why -match 'set-gemini-key') $r.Why
    $script:fakeKey = 'two words here that are long'
    Check 'a value that is no key is not ready' (-not (Test-FreefallReady).Ready)
    $script:fakeKey = $KEY
    $r = Test-FreefallReady
    Check 'ready with a key; the answer does not show it' ($r.Ready -and "$($r | Out-String)" -notmatch $KEY) $r.Why

    # ---- which windows Freefall could see ----
    Initialize-FreefallHelper
    function W($handle, $id, $title, $class = 'App', $owner = 0, [switch]$min, [switch]$hidden, [switch]$tool) {
        New-Object FreefallRun.Win -Property @{ Handle = $handle; ProcessId = $id; Exe = 'mspaint.exe'; Title = $title; Class = $class
            RootOwner = $(if ($owner) { $owner } else { $handle }); Minimized = [bool]$min; Hidden = [bool]$hidden; Tool = [bool]$tool }
    }
    function Get-FreefallAppWindows([string]$Exe) { if ($Exe -in 'mspaint.exe', 'brave.exe') { & $script:screen } }
    function Get-FreefallFrontExe { & $script:front }
    $own = W 10 5 'Untitled - Paint'
    $script:front = { 'explorer.exe' }
    $watch = @{ Title = 'Paint'; Exe = 'mspaint.exe'; Handles = @([long]10); CleanTitle = '^\*?Untitled - Paint$'; BlockedFiles = @('WhatsApp.exe') }
    $cases = @(
        @('only the assistant''s window', @($own), ''),
        @('its menu', @($own, (W 11 5 '' 'Popup' 10)), ''),
        @('its tooltip', @($own, (W 12 5 '' 'tooltips_class32' 0 -tool)), ''),
        @('a second window of the same program', @($own, (W 13 5 'me.png - Paint')), 'other windows'),
        @('a minimized second window', @($own, (W 13 5 'me.png - Paint' 'App' 0 -min)), 'other windows'),
        @('a second window on another desktop', @($own, (W 13 5 'me.png - Paint' 'App' 0 -hidden)), 'other windows'),
        @('a second program of that name', @($own, (W 14 6 'me.png - Paint')), 'other windows'),
        @('a file dialog', @($own, (W 15 5 'Open' '#32770' 10)), 'dialog'),
        @('a file opened in the window', @(W 10 5 'me.png - Paint'), 'no longer shows'),
        @('window closed', @(), 'is gone'),
        @('window of someone else only', @(W 16 5 'Untitled - Paint'), 'is gone'),
        @('window minimized at the start', @(W 10 5 'Untitled - Paint' 'App' 0 -min), 'minimized'))
    foreach ($c in $cases) {
        $script:screen = { $c[1] }.GetNewClosure()
        $p = Get-FreefallWindowProblem $watch -Starting
        Check "windows: $($c[0])" $(if ($c[2]) { $p -match $c[2] } else { -not $p }) "got '$p'"
    }
    $script:screen = { $own }
    $script:front = { 'WhatsApp.exe' }
    Check 'blocked app in front' ((Get-FreefallWindowProblem $watch) -match 'blocked app')
    $script:front = { 'explorer.exe' }
    $web = $watch.Clone(); $web.CleanTitle = ''
    $script:screen = { W 10 5 'Inbox (3) - Gmail - Google Chrome' }
    Check 'a personal page in the browser' ((Get-FreefallWindowProblem $web) -match 'personal')
    $script:screen = { W 10 5 'Python (programming language) - Wikipedia - Google Chrome' }
    Check 'an ordinary page in the browser' (-not (Get-FreefallWindowProblem $web))
    # Apps used as a whole: the person's own windows are fine, pages for money and passwords are not.
    $all = @{ Title = 'Brave'; Exe = 'brave.exe'; Handles = @([long]10); CleanTitle = ''; BlockedFiles = @('WhatsApp.exe'); Whole = $true; Browser = $true }
    foreach ($t in 'Inbox (3) - someone@gmail.com - Gmail - Brave', 'Paytm review - YouTube - Brave', 'Cheap phones - YouTube', 'paytm share price - Google Search - Brave', '(3) WhatsApp', 'Bank holidays 2026 - Brave', 'River bank - Wikipedia - Brave') {
        $script:screen = { W 10 5 'News - Brave'; W 11 5 $t }.GetNewClosure(); $p = Get-FreefallWindowProblem $all -Starting; Check "whole Brave: fine with `"$t`"" (-not $p) $p
    }
    foreach ($t in 'State Bank of India - Personal Banking - Brave', 'OnlineSBI - Brave', 'Welcome to HDFC Bank NetBanking - Brave', 'Paytm: Secure payments - Brave', 'PayPal - Brave (Private)', 'Bitwarden Web Vault - Brave', 'Settings - Password Manager - Brave') {
        $script:screen = { W 10 5 'News - Brave'; W 11 5 $t }.GetNewClosure(); $p = Get-FreefallWindowProblem $all; Check "whole Brave: stops at `"$t`"" ($p -match 'money or passwords') $p
        $script:screen = { W 10 5 'News - Brave'; W 11 5 $t 'App' 0 -min }.GetNewClosure(); $p = Get-FreefallWindowProblem $all; Check '  but not when that window is minimized' (-not $p) $p
    }
    $script:screen = { W 10 5 'News - Brave'; W 11 5 'Open' '#32770' }; Check 'whole Brave: a file dialog' ((Get-FreefallWindowProblem $all) -match 'dialog')
    $script:screen = { W 11 5 'News - Brave' }; Check 'whole Brave: the window is gone' ((Get-FreefallWindowProblem $all) -match 'is gone')
    $script:screen = { W 10 5 'News - Brave' }; $script:front = { 'WhatsApp.exe' }; Check 'whole Brave: blocked app in front' ((Get-FreefallWindowProblem $all) -match 'blocked app'); $script:front = { 'explorer.exe' }
    $script:screen = { $own }

    # ---- refusals and dry mode of Invoke-Freefall: no program may start ----
    $realBrain = ${function:Start-FreefallBrain}
    function Start-FreefallBrain { throw 'a brain was started' }
    # The small window and the app window, as made-up ones
    $script:boxes = New-Object Collections.ArrayList; $script:shown = New-Object Collections.ArrayList
    function Show-FreefallNote($Title, $Text, $Seconds, [switch]$Question) {
        $b = [pscustomobject]@{ Title = $Title; Text = $Text; Answer = ''; Open = $true }
        $b | Add-Member ScriptMethod Dispose { $this.Open = $false }
        [void]$script:boxes.Add($b); $b
    }
    function Show-AssistantWindow([long]$Handle) { [void]$script:shown.Add($Handle); $true }
    function Get-AssistantWindows([switch]$All) { if ($All) { $script:unclean } else { $script:opened } }
    $script:opened = @()
    $r = Hush { Invoke-Freefall -Task 'draw a circle' -App 'paint' }
    Check 'refused when the assistant opened no window' (-not $r.Ok -and $r.Message -match 'the assistant opened') $r.Message
    $script:unclean = [pscustomobject]@{ AppId = 'paint'; AiWhy = 'it shows a photo' }
    $r = Hush { Invoke-Freefall -Task 'draw a circle' -App 'paint' }
    Check 'refused with the reason when the window is not clean' (-not $r.Ok -and $r.Message -match 'it shows a photo') $r.Message
    $script:opened = @([pscustomobject]@{ Handle = [IntPtr]10; ProcessId = 5; ProcessName = 'mspaint'; Title = 'Untitled - Paint'; AppId = 'paint' })
    $r = Hush { Invoke-Freefall -Task 'open whatsapp' -App 'paint' }
    Check 'refused before anything starts: blocked app named' (-not $r.Ok -and $r.Message -match 'blocked list') $r.Message
    $script:screen = { $own; W 13 5 'me.png - Paint' }
    $r = Hush { Invoke-Freefall -Task 'draw a circle' -App 'paint' }
    Check 'refused before anything starts: another window' (-not $r.Ok -and $r.Message -match 'not started') $r.Message
    $script:screen = { $own }
    $script:AssistantDryRun = $true
    $r = Hush { Invoke-Freefall -Task 'draw a circle' -App 'paint' }
    Check 'dry mode only reports' ($r.Ok -and $r.Message -match '^Dry run: .*draw a circle') $r.Message
    $script:AssistantDryRun = $false

    # ---- whole runs with a stand-in for all three programs ----
    # It writes down what it was given. As the relay it says the lines of script.txt: "> 500" waits, "?" waits for an answer.
    ${function:Start-FreefallBrain} = $realBrain
    Add-Type -OutputType ConsoleApplication -OutputAssembly "$temp\stand-in.exe" -TypeDefinition @'
using System; using System.Collections; using System.IO; using System.Text; using System.Threading;
class StandIn {
    static string dir = AppDomain.CurrentDomain.BaseDirectory;
    static string Get(string name, string other) { string p = Path.Combine(dir, name); return File.Exists(p) ? File.ReadAllText(p).Trim() : other; }
    static bool Wait(string name, int ms) { for (int i = 0; i < ms / 20; i++) { if (File.Exists(Path.Combine(dir, name))) return true; Thread.Sleep(20); } return false; }
    static int Main(string[] a) {
        Console.OutputEncoding = new UTF8Encoding(false);
        string all = string.Join("|", a);
        string me = all.Contains("freefall.cli") ? "brain" : all.Contains("|-B|") ? "relay" : "client";
        var s = new StringBuilder("args " + all + "\n");
        foreach (DictionaryEntry e in Environment.GetEnvironmentVariables()) s.Append("env " + e.Key + "=" + e.Value + "\n");
        File.WriteAllText(Path.Combine(dir, me + ".txt"), s.ToString());
        var input = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false));
        if (me == "brain") {
            int p = Array.IndexOf(a, "--port"), v = Array.IndexOf(a, "--provider"), d = Array.IndexOf(a, "--decider");
            Console.WriteLine("brain listening on ws://127.0.0.1:" + a[p + 1] + "/v1/session (provider=" + a[v + 1] + " decider=" + Get("decider", a[d + 1]) + ")");
            input.ReadToEnd(); return 0;
        }
        if (me == "relay") {
            if (Get("script.txt", "") == "broken") { Console.WriteLine("Traceback: broken"); return 1; }
            Console.WriteLine("{\"event\": \"ready\", \"port\": 4321}");
            string got = input.ReadLine() + "\n";
            File.WriteAllText(Path.Combine(dir, "answers.txt"), got);
            Wait("go", 20000);
            foreach (string line in Get("script.txt", "").Split('\n')) {
                string l = line.Trim();
                if (l.StartsWith("> ")) Thread.Sleep(int.Parse(l.Substring(2)));
                else if (l == "?") File.AppendAllText(Path.Combine(dir, "answers.txt"), input.ReadLine() + "\n");
                else if (l != "") Console.WriteLine(l);
            }
            File.WriteAllText(Path.Combine(dir, "over"), "");
            return 0;
        }
        File.WriteAllText(Path.Combine(dir, "go"), "");
        string says = Get("says.txt", ""); if (says != "") Console.WriteLine(says);
        Wait("over", 25000);
        return int.Parse(Get("code", "0"));
    }
}
'@
    $s.Client = "$temp\stand-in.exe"; $s.Python = "$temp\stand-in.exe"
    function End([bool]$done, [string]$note = '') { @{ event = 'end'; done = $done; note = $note } | ConvertTo-Json -Compress; '{"event": "closed"}' }
    function Run($relaySays, [string]$task = 'choose red', [string]$app = 'paint', [scriptblock]$heard, [string]$says, [string]$code) {
        Remove-Item "$temp\go", "$temp\over", "$temp\answers.txt", "$temp\says.txt", "$temp\code" -ErrorAction SilentlyContinue
        [IO.File]::WriteAllText("$temp\script.txt", (@($relaySays | ForEach-Object { $_ }) -join "`n"))
        if ($says) { [IO.File]::WriteAllText("$temp\says.txt", $says) }; if ($code) { [IO.File]::WriteAllText("$temp\code", $code) }
        $script:boxes.Clear(); $script:shown.Clear(); $script:kids = @(); $script:heardAt = $null; $script:from = Get-Date
        $r = Hush { Invoke-Freefall -Task $task -App $app -Heard $heard }
        $script:took = ((Get-Date) - $script:from).TotalSeconds
        $r
    }
    function Get-Given([string]$who) { [IO.File]::ReadAllLines("$temp\$who.txt") }
    function Get-Answers { , [IO.File]::ReadAllLines("$temp\answers.txt") }
    # This PowerShell's own child programs and their children
    function Get-Kids {
        $list = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' or Name='stand-in.exe' or Name='freefall-windows.exe'"); $ids = @($PID)
        do { $n = $ids.Count; $ids = @($ids + @($list | Where-Object { $ids -contains $_.ParentProcessId } | ForEach-Object { $_.ProcessId }) | Select-Object -Unique) } while ($ids.Count -gt $n)
        $list | Where-Object { $ids -contains $_.ProcessId }
    }
    function Test-Gone { Start-Sleep -Milliseconds 200; -not @(Get-Kids) -and -not @(Get-ChildItem "$($s.BrainHome)\.freefall\control-*.json" -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -ge $script:from }) }

    $env:OPENAI_API_KEY = 'other-key'; $env:FREEFALL_LOG_SESSIONS = '1'; $env:FREEFALL_GEMINI_BASE_URL = 'https://example.invalid'
    $odd = 'draw "a circle" --yes & calc.exe \ ' + $hindi.Substring(0, 3)
    $r = Run @('{"event": "step", "what": "press Red"}', (End $true '8 x 8 = 64')) $odd
    Check 'the AI''s own answer is told' ($r.Ok -and $r.Message -eq 'Jupiter: 8 x 8 = 64' -and -not $r.LogAs) $r.Message
    $client = Get-Given 'client'; $brain = Get-Given 'brain'; $relay = Get-Given 'relay'
    $port = [regex]::Match($brain[0], '--port\|(\d+)').Groups[1].Value
    Check 'the client gets exactly these arguments, and not the request' ($client[0] -eq 'args --brain|ws://127.0.0.1:4321/v1/session|--mode|background|--private|mspaint|--seconds|170|--text|The voice assistant puts the request in here.') $client[0]
    Check 'the client may talk only to the relay' ($client -contains 'env FREEFALL_OWNER_BRAIN=ws://127.0.0.1:4321/v1/session')
    Check 'the relay talks only to the brain, and gets the request on its input' ($relay[0] -like "*freefall_relay.py|--brain|$port" -and ((Get-Answers)[0] | ConvertFrom-Json).task -eq $odd.Trim()) $relay[0]
    Check 'only the brain gets the key' (($brain -contains "env GEMINI_API_KEY=$KEY") -and -not (@($client) + $relay -match $KEY))
    Check 'nobody gets other settings of this computer' (-not (@($client) + $relay + $brain -match 'other-key|LOG_SESSIONS|BASE_URL'))
    Check 'the key and the secret are on no command line' (-not (@($client[0], $brain[0], $relay[0]) -match "$KEY|$(($brain -match '^env FREEFALL_OWNER_TOKEN=')[0].Split('=')[1])"))
    Check 'Jupiter asks for this assistant''s own consent' ($client -contains "env USERPROFILE=$temp\home")
    Check 'other apps: small limits, and a word list judges the steps' ($brain[0] -match '\|--decider\|local\|' -and $brain -contains 'env FREEFALL_MAX_TURNS=10' -and $brain -contains 'env FREEFALL_MAX_SECONDS=150')
    $tips = [IO.File]::ReadAllBytes("$temp\notes\app-notes.json"); $tips = @($tips[0], ([Text.Encoding]::UTF8.GetString($tips) | ConvertFrom-Json))
    Check 'tips for the AI are for this app only' ($tips[0] -eq 0x7b -and $brain -contains "env FREEFALL_DATA_DIR=$temp\notes" -and "$($tips[1].apps.PSObject.Properties.Name)" -eq 'mspaint' -and $tips[1].apps.mspaint.Count -eq 2)
    Check 'the app is in front before Jupiter starts' ("$($script:shown)" -eq '10') "$($script:shown)"
    Check 'nothing is left running' (Test-Gone)

    $script:screen = { W 10 5 'News - Brave'; W 20 5 'My mail - Brave' }
    $script:opened = @([pscustomobject]@{ Handle = [long]10; AppId = 'brave' })
    $r = Run @(End $true 'The Taj Mahal is 73 m tall.') 'find it' 'brave'
    $brain = Get-Given 'brain'; $tips = [IO.File]::ReadAllText("$temp\notes\app-notes.json") | ConvertFrom-Json
    Check 'whole apps: Google judges the steps, larger limits' ($brain[0] -match '\|--decider\|gemini:gemini-decision-2\|' -and $brain -contains 'env FREEFALL_MAX_TURNS=20' -and (Get-Given 'client')[0] -match '--private\|brave\|--seconds\|320') $brain[0]
    Check 'whole apps: what the AI read is told but not logged' ($r.Message -eq 'Jupiter: The Taj Mahal is 73 m tall.' -and $r.LogAs -and $r.LogAs -notmatch 'Taj') $r.LogAs
    $sent = @(Get-Answers)[0] | ConvertFrom-Json
    Check 'the relay is told that this is a page, not messages' ($sent.task -eq 'find it' -and $sent.page -eq $true -and $sent.chat -eq $false) $sent
    [void](Run @(End $true 'ok') 'open lyrics of red' 'brave')
    Check 'an "open ..." request goes to the AI, not to the list of programs' ((@(Get-Answers)[0] | ConvertFrom-Json).task) 'In Brave: open lyrics of red'
    Check 'whole apps: their own tips' (($tips.apps.brave -join '|') -eq 'First tip "quoted".|Second tip.')
    $later = { if ((Test-Path "$temp\go")) { W 10 5 'Paytm - Brave' } else { W 10 5 'News - Brave' } }
    $script:screen = $later; $r = Run @('> 20000') 'find it' 'brave'
    Check 'whole apps: a payment page ends the run' (-not $r.Ok -and $r.Message -match 'money or passwords' -and $script:took -lt 6) $r.Message
    $script:screen = { $own }
    $script:opened = @([pscustomobject]@{ Handle = [IntPtr]10; AppId = 'paint' })

    $r = Run @('> 2200') -says 'no window'
    Check 'Jupiter''s own question was not accepted' (-not $r.Ok -and $r.Message -match 'sent nothing: its question was not accepted') $r.Message
    [void](New-Item -ItemType Directory "$temp\home\.freefall"); [IO.File]::WriteAllText("$temp\home\.freefall\client-consent.json", '{"accepted":["Google"]}')

    # ---- what the person is told ----
    $say = '{"event": "say", "text": "Which one do you mean: Rahul Sharma or Rahul Verma?"}'
    $verified = 'verified complete by step_done (p=0.97) without another planner turn'
    foreach ($c in @(
        @('done without words', @(End $true), '^Jupiter finished\.$', $true),
        @('done, as the checker saw it', @((End $true $verified)), '^Jupiter finished\.$', $true),
        @('a question for the person', @($say, (End $true 'Which one do you mean: Rahul Sharma or Rahul Verma?')), '^Jupiter says: Which one.*Verma\? To answer, say the whole request again', $true),
        @('a password box', @('{"event": "refused", "what": "type into a password box"}', (End $false 'Task stopped: command failed or denied')), 'type into a password box.*never does that', $false),
        @('too many steps', @('{"event": "problem", "what": "no more turns", "code": "max_turns"}', (End $false '')), 'too many steps', $false),
        @('too long', @('{"event": "problem", "what": "time is up", "code": "timeout"}', (End $false '')), 'took too long', $false),
        @('free limit used up', @('{"event": "problem", "what": "429 RESOURCE_EXHAUSTED: quota", "code": "error"}', (End $false 'model error')), 'free limit', $false),
        @('key not accepted', @('{"event": "problem", "what": "HTTP 403: API key not valid", "code": "error"}', (End $false '')), 'did not accept the Gemini key', $false),
        @('Google busy', @('{"event": "problem", "what": "503 UNAVAILABLE", "code": "error"}', (End $false '')), 'did not answer', $false),
        @('no internet', @('{"event": "problem", "what": "ConnectError: getaddrinfo failed", "code": "error"}', (End $false 'model error')), 'check the internet', $false),
        @('the line broke', @('{"event": "problem", "what": "RemoteProtocolError: Server disconnected", "code": "error"}', (End $false 'model error')), 'did not answer', $false),
        @('the model is gone', @('{"event": "problem", "what": "HTTP 404: models/x is not found", "code": "error"}', (End $false 'model error')), 'replaced by a newer', $false),
        @('a number on the page is not an error of Google', @('{"event": "problem", "what": "clicked result 429 of 503"}', (End $false 'could not find it')), 'did not finish: could not find it', $false),
        @('another window over it', @('{"event": "problem", "what": "off_target_window: covered"}', (End $false '')), 'another window was over Paint', $false),
        @('not sure', @('{"event": "problem", "what": "not visible", "code": "unverified"}', (End $false 'could not verify')), 'Please check', $false),
        @('any other reason', @(End $false 'The page did not load'), 'did not finish: The page did not load\.$', $false))) {
        $r = Run $c[1]; Check "told: $($c[0])" ($r.Ok -eq $c[3] -and $r.Message -match $c[2]) $r.Message
    }

    # ---- questions and answers ----
    $ask = '{"event": "ask", "id": 7, "what": "press \"Send\". It wrote \"hi\" before", "seconds": 58}'
    $asked = '{"event": "asked", "id": 7, "approved": true}'
    # Says $script:word so many seconds ($script:after) after the question appeared.
    $answer = { if ($script:boxes.Count) {
        if (-not $script:heardAt) { $script:heardAt = Get-FreefallTime }
        if ((Get-FreefallTime) -ge $script:heardAt + $script:after) { [pscustomobject]@{ Answer = $script:word; At = $script:heardAt + $script:after } } } }
    $script:word = 'yes'; $script:after = 0.8; $r = Run @($ask, '?', $asked, (End $true 'Sent.')) -heard $answer
    Check 'a spoken yes is passed on' ($r.Message -eq 'Jupiter: Sent.' -and (Get-Answers)[1] -match '"approved":true' -and (Get-Answers)[1] -match '"answer":"?7') ((Get-Answers) -join ' ')
    Check 'the question is shown in the person''s words' ($script:boxes.Count -eq 1 -and $script:boxes[0].Title -match 'Paint' -and $script:boxes[0].Text -eq 'It wants to press "Send". It wrote "hi" before.') $script:boxes[0].Text
    Check 'its window is gone and the app in front before the yes' (-not $script:boxes[0].Open -and "$($script:shown)" -eq '10 10') "$($script:shown)"
    $script:heardNo = { if ($script:boxes.Count) { $t = Get-FreefallTime
        if (-not $script:heardAt) { $script:heardAt = $t; [pscustomobject]@{ Answer = 'yes'; At = $t + 0.2 } } elseif ($t -gt $script:heardAt + 1) { [pscustomobject]@{ Answer = 'no'; At = $t } } } }
    $r = Run @($ask, '?', '{"event": "asked", "id": 7, "approved": false}', (End $false 'Task stopped: command failed or denied')) -heard $script:heardNo
    Check 'a yes that came too early does not count, and a no refuses' (-not $r.Ok -and $r.Message -match 'you said no' -and (Get-Answers)[1] -match '"approved":false') "$($r.Message) $((Get-Answers) -join ' ')"
    $r = Run @($ask, '?', $asked, (End $true 'Sent.')) -heard { if ($script:boxes.Count) { $script:boxes[0].Answer = 'yes' } }
    Check 'a click on Yes counts' ($r.Ok -and (Get-Answers)[1] -match '"approved":true')
    $r = Run @($ask, '?', '> 100', (End $false '')) -heard { if ($script:boxes.Count) { $script:boxes[0].Answer = 'no' } }
    Check 'a click on No counts' ($r.Message -match 'you said no' -and (Get-Answers)[1] -match '"approved":false') $r.Message
    $r = Run @($ask, '> 300', '{"event": "asked", "id": 7, "approved": false}', (End $false 'Task stopped'))
    Check 'no answer in time' ($r.Message -match 'nobody answered' -and -not $script:boxes[0].Open -and (Get-Answers).Count -eq 1) $r.Message
    $script:word = 'no'; $script:after = -3; $r = Run @($ask, '> 20000') -heard $answer
    Check 'a stop from just before the question ends the run' ($r.Message -match 'you asked it to stop' -and $script:took -lt 6 -and -not $script:boxes[0].Open) $r.Message
    $script:calls = 0
    $r = Run @('> 20000') -heard { $script:calls++; if (((Get-Date) - $script:from).TotalSeconds -gt 3) { [pscustomobject]@{ Answer = 'no'; At = Get-FreefallTime } } }
    Check "a spoken stop ends the run ($([math]::Round($script:took, 1)) s, asked for at 3.0 s)" (-not $r.Ok -and $r.Message -match 'you asked' -and $script:took -lt 4.5) $r.Message
    Check "answers are looked for often enough ($($script:calls) times)" ($script:calls -ge 4 * 3)
    Check 'nothing is left running after a stop' (Test-Gone)
    $r = Run @($ask, '> 20000') -heard { if ($script:boxes.Count) { [pscustomobject]@{ Answer = 'other'; At = Get-FreefallTime } } }
    Check 'a new request ends the run, and an open question gets no yes' (-not $r.Ok -and $r.Message -match 'something else' -and $script:took -lt 6 -and (Get-Answers).Count -eq 1 -and -not $script:boxes[0].Open) $r.Message
    $r = Run @('> 20000') -heard { throw 'broken' }
    Check 'when nobody could stop it any more, it stops' (-not $r.Ok -and $r.Message -match 'you asked') $r.Message
    $r = Run @('> 300', (End $true 'ok')) -heard { [pscustomobject]@{ Answer = 'yes'; At = Get-FreefallTime } }
    Check 'a yes without a question does nothing' ($r.Ok -and (Get-Answers).Count -eq 1) $r.Message

    # ---- when something is wrong ----
    [IO.File]::WriteAllText("$temp\decider", 'openai:gpt'); $r = Run @(End $true); Remove-Item "$temp\decider"
    Check 'a brain with other settings is not used' (-not $r.Ok -and $r.Message -match 'other settings' -and -not (Test-Path "$temp\go")) $r.Message
    $r = Run @('broken'); Check 'a relay that does not start' (-not $r.Ok -and $r.Message -match 'did not start.*broken') $r.Message
    $r = Run @('> 100') -says 'stopped: Esc pressed twice'; Check 'Esc twice is not called finished' (-not $r.Ok -and $r.Message -match 'Esc twice') $r.Message
    $r = Run @('> 100') -code 3; Check 'another Jupiter is running' (-not $r.Ok -and $r.Message -match 'already running') $r.Message
    $r = Run @('> 100') -says 'no window'; Check 'an end without a result is not called finished' (-not $r.Ok -and $r.Message -match 'without doing anything') $r.Message
    $script:front = { if (Test-Path "$temp\go") { 'WhatsApp.exe' } else { 'explorer.exe' } }; $r = Run @('> 20000'); $script:front = { 'explorer.exe' }
    Check 'a blocked app coming to the front ends the run' (-not $r.Ok -and $r.Message -match 'WhatsApp' -and $script:took -lt 6) $r.Message
    $script:screen = { $own; if (Test-Path "$temp\go") { W 15 5 'Open' '#32770' 10 } }; $r = Run @('> 20000'); $script:screen = { $own }
    Check 'a file dialog ends the run' (-not $r.Ok -and $r.Message -match 'dialog') $r.Message
    $s.Small = $real.Small.Clone(); $s.Small.TotalSeconds = 2; $r = Run @('> 20000'); $s.Small = $real.Small
    Check 'the time limit ends the run' (-not $r.Ok -and $r.Message -match 'too long') $r.Message
    Check 'nothing is left running after all of these' (Test-Gone)

    # ---- the real brain, with the stand-in for the others ----
    $s.Python = $real.Python
    ${function:realRelay} = ${function:Start-FreefallRelay}
    function Start-FreefallRelay($BrainPort) { $s.Python = "$temp\stand-in.exe"; try { realRelay $BrainPort } finally { $s.Python = $real.Python } }
    $filesBefore = @(Get-ChildItem $s.Runtime -Recurse -Force).Count
    foreach ($a in 'paint', 'brave') {
        if ($a -eq 'brave') { $script:screen = { W 10 5 'News - Brave' }; $script:opened = @([pscustomobject]@{ Handle = [long]10; AppId = 'brave' }) }
        $script:lines = ''; $script:ports = @()
        $r = Run @('> 1500', (End $true 'ok')) 'x y' $a -heard { if (-not $script:lines -and (Test-Path "$temp\go")) {
            $k = @(Get-Kids | Where-Object { $_.CommandLine -match 'freefall.cli' }); $script:lines = $k.CommandLine -join "`n"
            $script:ports = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $k.ProcessId -contains $_.OwningProcess }).LocalAddress } }
        Check "$a`: Jupiter's real brain takes these settings" ($r.Ok -and $r.Message -eq 'Jupiter: ok') $r.Message
        Check "$a`: it listens on this computer only, without the key on its command line" ((@($script:ports | Select-Object -Unique) -join ',') -eq '127.0.0.1' -and $script:lines -match 'freefall.cli' -and $script:lines -notmatch $KEY) "$($script:ports)"
    }
    ${function:Start-FreefallRelay} = ${function:realRelay}
    Check 'nothing is left running after the real brain' (Test-Gone)

    # ---- everything real except the screen and the AI ----
    $s.Provider = 'fake:demo'
    $script:screen = { $own }; $script:opened = @([pscustomobject]@{ Handle = [IntPtr]10; AppId = 'paint' })
    function Start-FreefallClient($Url, $Token, $Exe, $Seconds) {
        New-Object FreefallRun.Child $real.Client, @('--brain', $Url, '--fake', '--private', 'mspaint', '--text', 'placeholder'), $s.Runtime, (Get-FreefallEnvironment $s.ClientHome @{ FREEFALL_OWNER_TOKEN = $Token; FREEFALL_OWNER_BRAIN = $Url }), $false
    }
    $script:from = Get-Date
    $r = Hush { Invoke-Freefall -Task 'show me a dry run' -App 'paint' }
    Check 'real client, relay and brain finish a made-up task' ($r.Ok -and $r.Message -match '^Jupiter') $r.Message
    Write-Host "      $($r.Message)" -ForegroundColor DarkGray
    Check 'nothing is left running after that' (Test-Gone)
    Check 'nothing is written in the runtime folder' (@(Get-ChildItem $s.Runtime -Recurse -Force).Count -eq $filesBefore)
    $s.Provider = $real.Provider

    # ---- Freefall's real client with its real brain: made-up screen and scripted model ----
    Remove-Item "$temp\home\.freefall" -Recurse
    function Get-Real($provider, $clientToken, [string[]]$arguments) {
        $port = Get-FreefallFreePort; $url = "ws://127.0.0.1:$port/v1/session"
        $token = New-FreefallToken
        $b = & $realBrain $port $token $KEY $provider $s.Small
        try {
            $said = @()
            while ($b.Running -and -not ($said -like 'brain listening on *')) { $said += @(Read-FreefallLines $b); Start-Sleep -Milliseconds 100 }
            $extra = @{ FREEFALL_OWNER_TOKEN = $(if ($clientToken) { $clientToken } else { $token }); FREEFALL_OWNER_BRAIN = $url }
            # hidden: its input is a pipe, so it cannot accept any question.
            $c = New-Object FreefallRun.Child $real.Client, (@('--brain', $url) + $arguments), $s.Runtime, (Get-FreefallEnvironment $s.ClientHome $extra), $true
            try {
                if (-not $c.WaitForExit(20000)) { throw 'the client did not end' }
                $code = $c.Finish()
                [pscustomobject]@{ Code = $code; Text = @(Read-FreefallLines $c) -join "`n"; Brain = ($said + @(Read-FreefallLines $b)) -join "`n" }
            } finally { $c.Dispose() }
        } finally {
            $b.Dispose()
            Remove-Item -LiteralPath (Join-Path $s.BrainHome ".freefall\control-$port.json") -Force -ErrorAction SilentlyContinue
        }
    }
    $r = Get-Real $real.Provider '' @()     # no --text: a connection check, no screen is read or sent
    Check 'real client: brain verified, only Google named' ($r.Code -eq 0 -and $r.Text -match 'brain verified' -and $r.Text -match 'Google' -and $r.Text -notmatch 'OpenAI|OpenRouter|Anthropic') $r.Text
    Write-Host "      $($r.Text -replace "`n", "`n      ")" -ForegroundColor DarkGray
    Check 'real brain: does not print the key' ($r.Brain -notmatch $KEY)
    $r = Get-Real $real.Provider ('0' * 64) @()
    Check 'real client: a brain that cannot prove itself is refused' ($r.Code -ne 0) $r.Text
    $r = Get-Real 'fake:demo' '' @('--fake', '--private', 'mspaint', '--text', 'show me a dry run')
    Check 'real client and brain finish a made-up task in dry-run' ($r.Code -eq 0 -and $r.Text -match 'dry run') $r.Text
    Check 'no consent was recorded' (-not (Test-Path "$temp\home\.freefall"))
} finally {
    $env:GEMINI_API_KEY = $oldKey; $env:HTTPS_PROXY = $oldProxy
    $env:OPENAI_API_KEY = $null; $env:FREEFALL_LOG_SESSIONS = $null; $env:FREEFALL_GEMINI_BASE_URL = $null
    Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
}
if ($script:failed) { Write-Host "$script:failed failed" -ForegroundColor Red; exit 1 }
Write-Host 'All passed.' -ForegroundColor Green
