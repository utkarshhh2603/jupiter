# Recorded speech drives the real desktop: sound -> Whisper -> command -> apps open and text is typed.
# No microphone, no screenshots, no AI, nothing sent anywhere. It types only into windows it opened and closes only those.
#   -EvenIfBusy   do not wait for a quiet keyboard and mouse
param([switch]$EvenIfBusy)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\assistant.ps1') -LoadOnly
Add-Type -Namespace SpeechTest -Name Win -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
[StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
[DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
'@
function Get-Mouse { $p = New-Object SpeechTest.Win+POINT; [void][SpeechTest.Win]::GetCursorPos([ref]$p); "$($p.X),$($p.Y)" }
$idle = ([uint32][Environment]::TickCount - [VoiceApps.Native]::LastInput()) / 60000
if (-not $EvenIfBusy -and $idle -lt 10) { "The keyboard or mouse was used $([math]::Round($idle, 1)) minutes ago. Not testing now."; exit 3 }
if (Get-Process LogonUI -ErrorAction SilentlyContinue) { 'The screen is locked. Not testing now.'; exit 3 }

$script:bad = 0
function Check([string]$name, [bool]$ok, [string]$detail = '') { if ($ok) { "ok    $name  $detail" } else { "FAIL  $name  $detail"; $script:bad++ } }
$mouse = Get-Mouse
$startWindows = @(Get-VaTopWindows)
# Before every command: stop when a person moves the mouse.
$realStep = ${function:Step-Assistant}
function Step-Assistant($cmd) {
    if ((Get-Mouse) -ne $mouse) { Write-Host 'STOPPED: the mouse moved, so someone is using the laptop.'; $script:bad++; return 'quit' }
    & $realStep $cmd
    Start-Sleep -Milliseconds 300
}

$lines = 'open notepad and write hello world', 'new line', 'write this was typed by voice', 'save the file',
    'open word and write good morning everyone', 'open calculator', 'open telegram', 'stop listening' | ForEach-Object { "jupiter, $_" }
$dir = Join-Path $env:TEMP ('speech-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $dir | Out-Null
try {
    Add-Type -AssemblyName System.Speech
    $speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $speaker.SelectVoice('Microsoft David Desktop')
    $files = for ($i = 0; $i -lt $lines.Count; $i++) {
        $f = Join-Path $dir ('{0:00}.wav' -f $i)
        $speaker.SetOutputToWaveFile($f); $speaker.Speak($lines[$i]); $speaker.SetOutputToNull()
        "`"$f`""
    }
    $speaker.Dispose()
    Start-Assistant "-u `"$(Join-Path $PSScriptRoot '..\app\voice_listen.py')`" --wav $($files -join ' ')"
} finally { Remove-Item -Recurse -Force $dir }
Start-Sleep -Milliseconds 700

try {
$mine = @(Get-AssistantWindows -All | Where-Object { $startWindows -notcontains $_.Handle.ToInt64() })
$note = Get-ChildItem $script:vaNoteRoot -Filter 'voice-note-*.txt' | Sort-Object LastWriteTime | Select-Object -Last 1
$text = [IO.File]::ReadAllText($note.FullName)
Check 'the note was written by voice and saved' ($text.Trim() -eq "hello world `r`nthis was typed by voice") ($text | ConvertTo-Json)
$word = $mine | Where-Object { $_.AppId -eq 'word' } | Select-Object -Last 1
if ($word) {
    # Read and close only the document in the window this test opened.
    $w = [Runtime.InteropServices.Marshal]::GetActiveObject('Word.Application')
    $doc = @($w.Documents | Where-Object { $_.ActiveWindow.Hwnd -eq $word.Handle.ToInt64() })
    if ($doc.Count -eq 1) {
        $got = $doc[0].Content.Text
        Check 'Word opened and was typed in by voice' ($got.Trim() -eq 'good morning everyone') ($got | ConvertTo-Json)
        $doc[0].Close([ref]0)   # without saving
        if ($w.Documents.Count -eq 0) { $w.Quit([ref]0) }
    } else { Check 'Word opened and was typed in by voice' $false 'the document was not found' }
} else { Check 'Word opened by voice' $false }
Check 'Calculator opened by voice' ([bool]($mine | Where-Object { $_.AppId -eq 'calculator' }))
} catch { Check 'the results could be read' $false $_.Exception.Message }
foreach ($m in $mine) { if ([VoiceApps.Native]::IsWindow($m.Handle)) { [void][SpeechTest.Win]::PostMessage($m.Handle, 0x10, [IntPtr]::Zero, [IntPtr]::Zero) } }
Start-Sleep -Seconds 3
$left = @(Get-VaTopWindows | Where-Object { $startWindows -notcontains $_ } | ForEach-Object { (Get-VaWindow $_).ProcessName })
Check 'every window it opened is closed again' (-not $left) ($left -join ', ')
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
