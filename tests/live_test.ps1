# Live test of apps.ps1 on the real desktop: opens apps in new windows, types into them, closes them.
# No microphone, no screenshots, no AI, nothing sent anywhere. It closes only windows it opened.
#   -Apps word,excel     test only these     -EvenIfBusy   do not wait for a quiet keyboard and mouse
# It stops by itself when the person uses the keyboard or mouse, or another window comes to the front.
param([string[]]$Apps = @('calculator', 'paint', 'chrome', 'brave', 'edge', 'word', 'excel', 'powerpoint'), [switch]$SkipNote, [switch]$EvenIfBusy)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\apps.ps1')
$script:AssistantDryRun = $false
Add-Type -Namespace LiveTest -Name Win -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
[StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
[DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
'@
function Get-Mouse { $p = New-Object LiveTest.Win+POINT; [void][LiveTest.Win]::GetCursorPos([ref]$p); "$($p.X),$($p.Y)" }
$idle = ([uint32][Environment]::TickCount - [VoiceApps.Native]::LastInput()) / 60000
if (-not $EvenIfBusy -and $idle -lt 10) { "The keyboard or mouse was used $([math]::Round($idle, 1)) minutes ago. Not testing now."; exit 3 }
if (Get-Process LogonUI -ErrorAction SilentlyContinue) { 'The screen is locked. Not testing now.'; exit 3 }

$script:bad = 0
$mouse = Get-Mouse
function Test-Person { if ((Get-Mouse) -ne $mouse) { 'STOPPED: the mouse moved, so someone is using the laptop.'; exit 4 } }
function Check([string]$name, [bool]$ok, [string]$detail = '') {
    if ($ok) { "ok    $name  $detail" } else { "FAIL  $name  $detail"; $script:bad++ }
}
$startWindows = @(Get-VaTopWindows)
# Asks a window to close, only if it was not there when the test began.
function Close-Ours([long]$handle) {
    if ($startWindows -contains $handle) { return $false }
    [void][LiveTest.Win]::PostMessage([IntPtr]$handle, 0x10, [IntPtr]::Zero, [IntPtr]::Zero)
    foreach ($i in 1..25) { Start-Sleep -Milliseconds 200; if (-not [VoiceApps.Native]::IsWindow([IntPtr]$handle) -or (Get-VaTopWindows) -notcontains $handle) { return $true } }
    $false
}

if (-not $SkipNote) {
    $r = Open-NoteFile
    Check 'note opens' $r.Ok $r.Message
    if ($r.Ok) {
        $rec = $script:vaLast
        $file = Join-Path $script:vaNoteRoot "$($rec.Token).txt"
        Test-Person
        # Hindi written as codes, because this file is ASCII: "namaste duniya".
        $hindi = -join (0x928, 0x92E, 0x938, 0x94D, 0x924, 0x947, 0x20, 0x926, 0x941, 0x928, 0x93F, 0x92F, 0x93E | ForEach-Object { [char]$_ })
        $steps = @(
            @('types English', { Send-Words 'Hello world, this is (a) test + 100% {ok} ~ ^. ' }, 'Hello world, this is (a) test + 100% {ok} ~ ^. '),
            @('types Hindi', { Send-Words "$hindi " }, "Hello world, this is (a) test + 100% {ok} ~ ^. $hindi "),
            @('delete that removes only the Hindi', { Send-Edit 'delete_that' }, 'Hello world, this is (a) test + 100% {ok} ~ ^. '),
            @('new line, then more', { Send-Edit 'newline'; Send-Words 'second line' }, "Hello world, this is (a) test + 100% {ok} ~ ^. `r`nsecond line"),
            @('delete word', { Send-Edit 'delete_word' }, "Hello world, this is (a) test + 100% {ok} ~ ^. `r`nsecond "),
            @('undo brings it back', { Send-Edit 'undo' }, "Hello world, this is (a) test + 100% {ok} ~ ^. `r`nsecond line")
        )
        foreach ($s in $steps) {
            Test-Person
            $out = @(& $s[1])
            Start-Sleep -Milliseconds 300
            $save = Send-Edit 'save'
            Start-Sleep -Milliseconds 700
            $got = [IO.File]::ReadAllText($file)
            $detail = ($out | ForEach-Object { $_.Message }) -join ' '
            if ($got -cne $s[2]) { $detail += "`n      want: $($s[2] | ConvertTo-Json)`n      got:  $($got | ConvertTo-Json)" }
            Check $s[0] ($got -ceq $s[2] -and $save.Ok) $detail
        }
        Check 'note window closes' (Close-Ours $rec.Handle) '(a note opened as a tab in an older window is left open)'
    }
}

foreach ($id in $Apps) {
    Test-Person
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $r = Open-App -Id $id
    $took = [math]::Round($clock.Elapsed.TotalSeconds, 1)
    Check "$id opens" $r.Ok "$($r.Message) ($took s)"
    if (-not $r.Ok) {
        Start-Sleep -Seconds 6
        Update-VaPending
        $new = Get-VaTopWindows | Where-Object { $startWindows -notcontains $_ } | ForEach-Object { $x = Get-VaWindow $_; "$($x.ProcessName) [$($x.Class)]" }
        "      new windows now: $($new -join ', ')"
    }
    Start-Sleep -Seconds 2
    $w = Get-AssistantWindows -All | Where-Object { $_.AppId -eq $id } | Select-Object -Last 1
    if (-not $w) { Check "$id window is known" $false; continue }
    $ours = $startWindows -notcontains $w.Handle.ToInt64()
    # The title is shown only for a window this test opened.
    Check "$id is clean, so Jupiter may see it" $w.Ai "$(if ($ours) { "title: '$($w.Title)', class: $((Get-VaWindow $w.Handle.ToInt64()).Class)" }) $($w.AiWhy)"
    Check "$id may be typed in" (Test-FrontAllowed)
    Check "$id closes" (Close-Ours $w.Handle.ToInt64())
}
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
