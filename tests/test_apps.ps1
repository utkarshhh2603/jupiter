# Tests for apps.json and apps.ps1. Run:
#   powershell -ExecutionPolicy Bypass -File test_apps.ps1
# Nothing is opened, typed, copied or photographed: sending keys is switched off in the code itself,
# starting programs is replaced by a recorder, and the desktop is a pretend one.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\apps.ps1')
[VoiceApps.Native]::Blocked = $true
$script:bad = 0; $script:good = 0
function Check([string]$Name, $Got, $Want = $true) {
    if ("$Got" -ceq "$Want") { $script:good++; Write-Host "  ok    $Name" }
    else { $script:bad++; Write-Host "  FAIL  $Name`n        got:  $Got`n        want: $Want" -ForegroundColor Red }
}
$started = New-Object System.Collections.ArrayList
function Start-VaProcess([string]$Exe, [string]$Arguments) { [void]$started.Add("$Exe $Arguments"); if ($script:onStart) { & $script:onStart $Arguments } }

Write-Host 'apps.json'
$bytes = [IO.File]::ReadAllBytes((Join-Path $PSScriptRoot '..\app\apps.json'))
Check 'no byte order mark, so Python can read it' ($bytes[0] -eq [byte][char]'{')
$data = Get-VaData
$ids = @($data.apps.id)
Check 'app ids are unique' (@($ids | Select-Object -Unique).Count) $ids.Count
$names = @($data.apps.say) + @($data.blocked.say) + @($data.sites.say)
Check 'no spoken name is used twice' (($names | Group-Object | Where-Object Count -gt 1).Name -join ',') ''
Check 'spoken names are lower case' (($names | Where-Object { $_ -cne $_.ToLowerInvariant() }) -join ',') ''
$needed = 'id', 'title', 'say', 'launch', 'typing', 'ai', 'windows'
Check 'every app has every field' (($data.apps | Where-Object { $a = $_; $needed | Where-Object { -not $a.PSObject.Properties[$_] } }).id -join ',') ''
Check 'every app hidden from Jupiter says why' (($data.apps | Where-Object { -not $_.ai -and -not $_.why }).id -join ',') ''
Check 'every blocked entry has a title, names, reason and process' (($data.blocked | Where-Object { -not ($_.title -and $_.say -and $_.why -and $_.windows) }).title -join ',') ''
Check 'no allowed program is also blocked' (($data.apps.windows | Where-Object { Get-VaBlocked $_ }) -join ',') ''
Check 'Jupiter may see only these' (($data.apps | Where-Object ai).id -join ' ') 'calculator paint chrome brave youtube edge word excel powerpoint spotify whatsapp whatsappweb'
Check 'typing is allowed only in these' (($data.apps | Where-Object typing).id -join ' ') 'notepad calculator paint chrome brave youtube edge word excel powerpoint spotify whatsapp whatsappweb'
Check 'only these may be used as a whole, with your own account' (($data.apps | Where-Object whole).id -join ' ') 'brave youtube spotify whatsapp whatsappweb'
Check 'these stay blocked inside them too' (($data.blocked | Where-Object always).title -join ', ') 'Password manager, Authenticator, Banking and payments'
Check 'the tips fit into Jupiter''s notes (5 lines of 200 letters)' (($data.apps | Where-Object { $_.tips -and ($_.tips.Count -gt 5 -or ($_.tips | Where-Object { $_.Length -gt 200 })) }).id -join ',') ''
Check 'words of chats are marked, so that they are not logged' (($data.apps | Where-Object chat).id -join ' ') 'whatsapp whatsappweb'
Check 'every website is a safe link in a browser the AI may use' (($data.sites | Where-Object { $s = $_; -not (Get-VaApp $s.in).whole -or @($s.url, $s.search | Where-Object { $_ -and $_ -notmatch '^https://(www\.[a-z]+\.com|claude\.ai)/' }) -or -not $s.page }).id -join ',') ''
Check 'Hindi names were read correctly' ([int][char]$data.apps[0].say[2][0]) 0x0928

Write-Host 'Launch targets on this computer (found, not started)'
foreach ($a in $data.apps) {
    $l = Get-VaLaunch $a
    Write-Host ("        {0,-14} {1}" -f $a.id, $(if ($l.Why) { $l.Why } else { "$(Split-Path $l.Exe -Leaf) $($l.Arguments)" }))
    Check "$($a.id) can be started" $l.Why ''
}
foreach ($b in 'chrome', 'edge') {
    $l = Get-VaLaunch (Get-VaApp $b)
    $argv = [VoiceApps.Native]::Arguments("`"$($l.Exe)`" $($l.Arguments)")
    Check "$b starts as a guest in its own folder" (($argv -contains '--guest') -and ($argv -contains "--user-data-dir=$env:LOCALAPPDATA\VoiceAssistant\$b-guest"))
}
$x = Get-VaLaunch (Get-VaApp 'excel')
Check 'Excel gets its blank file as an argument of its own' (([VoiceApps.Native]::Arguments("x $($x.Arguments)")[1..2] | ForEach-Object { Split-Path $_ -Leaf }) -join '|') 't|EXCEL12.XLSX'
Check 'Brave opens with your own profile' (Get-VaLaunch (Get-VaApp 'brave')).Arguments '--new-window'
Check 'YouTube opens in Brave itself, never in a window like an app' "$(Split-Path (Get-VaLaunch (Get-VaApp 'youtube')).Exe -Leaf) $((Get-VaLaunch (Get-VaApp 'youtube')).Arguments)" 'brave.exe https://www.youtube.com/'
Check 'WhatsApp Web too' (Get-VaLaunch (Get-VaApp 'whatsappweb')).Arguments '--app=https://web.whatsapp.com/'
$nasty = "a`" --x & calc.exe | %PATH% 'q' (y) * ; ``n \ / # `r`n $([char]0x0915)"
foreach ($a in 'brave', 'youtube', 'spotify') {
    $l = Get-VaLaunch (Get-VaApp $a) $nasty
    $link = if ($a -eq 'spotify') { $l.Exe } else { @([VoiceApps.Native]::Arguments("x $($l.Arguments)"))[-1] }
    Check "$a`: spoken words are only letters, digits and %xx in the link" ($link -match '^(--app=)?(https://[a-z.]+/[a-z]+\?[a-z_]+=|spotify:search:)[A-Za-z0-9%._~-]+$')
    Check "$a`: and arrive as they were said" ([uri]::UnescapeDataString(($link -replace '^.*(=|search:)', ''))) "a`" --x & calc.exe | %PATH% 'q' (y) * ; ``n \ / # `n $([char]0x0915)"
    Check "$a`: and add no argument of their own" @([VoiceApps.Native]::Arguments("x $($l.Arguments)")).Count $(if ($a -eq 'brave') { 3 } elseif ($a -eq 'youtube') { 2 } else { 1 })
}
Check 'very long words are cut' ((Get-VaSearchLink (Get-VaApp 'spotify') ('a' * 5000)).Length) 215
Check 'an app without a search link opens as usual' (Get-VaLaunch (Get-VaApp 'whatsappweb') 'hello').Arguments '--app=https://web.whatsapp.com/'
Check 'a website opens at its own link' (Get-VaLaunch (Get-VaSiteApp (Get-VaSite 'hotstar') 'the match') 'the match').Arguments '--new-window https://www.hotstar.com/in'
Check 'or at its results' (Get-VaLaunch (Get-VaSiteApp (Get-VaSite 'netflix') 'Dark & co') 'Dark & co').Arguments '--new-window https://www.netflix.com/search?q=Dark%20%26%20co'
Check 'and Brave itself keeps its own search' (Get-VaApp 'brave').launch.search 'https://www.google.com/search?q={0}'
$real = ${function:Test-VaGuestAllowed}
function Test-VaGuestAllowed { $false }
Check 'without guest mode Chrome opens a private window' ((Get-VaLaunch (Get-VaApp 'chrome')).Arguments -match '^--incognito ')
Check 'without guest mode Edge opens a private window' ((Get-VaLaunch (Get-VaApp 'edge')).Arguments -match '^--inprivate ')
Set-Item function:Test-VaGuestAllowed $real
$fake = [pscustomobject]@{ id = 'x'; title = 'X'; launch = [pscustomobject]@{ kind = 'exe'; exe = @('%SystemRoot%\System32\cmd.exe'); args = @() } }
Check 'a shell is refused even if apps.json lists it' (Get-VaLaunch $fake).Why 'X is blocked.'
$fake.launch = [pscustomobject]@{ kind = 'app'; appid = 'a b" & calc' }
Check 'a strange app name is refused' (Get-VaLaunch $fake).Why 'X is not installed.'

Write-Host 'Dry run'
$script:AssistantDryRun = $true
foreach ($a in $data.apps) { Check "open $($a.id)" (Open-App -Id $a.id).Message "Would open $($a.title)." }
foreach ($s in @(@('23*24', '23 x 24 = 552'), @('1200/4.5', '1200 / 4.5 = 266.66666667'), @('5+6-3', '5 + 6 - 3 = 8'), @('81@', 'The square root of 81 = 9'), @('15*200/100', '15 x 200 / 100 = 30'), @('73*24', '73 x 24 = 1,752'))) {
    Check "the sum $($s[0])" (Send-Sum $s[0]).Message "Would type $($s[0]) in Calculator: $($s[1])"
}
Check 'dividing by zero' (Send-Sum '7/0').Message 'Nothing can be divided by zero.'
Check 'only sums are typed there' (Send-Sum 'calc.exe').Ok False
Check 'open a folder' (Open-Folder -Name 'downloads').Message 'Would open your downloads folder.'
Check 'an unknown folder is refused' (Open-Folder -Name '..\..\Windows').Ok False
Check 'open with a search does not repeat the words' (Open-App -Id 'youtube' -Query 'secret song').Message 'Would open YouTube and search there.'
Check 'a blocked app is refused' (Open-App -Id 'telegram').Message 'Telegram is blocked to protect your information: private messages.'
Check 'an unknown name is refused' (Open-App -Id 'cmd.exe /c calc').Ok False
Check 'typing' (Send-Words -Text 'hello').Message 'Would type 5 characters.'
Check 'editing' (Send-Edit -Name 'select_all').Message 'Would do: select all.'
Check 'an unknown edit is refused' (Send-Edit -Name 'format').Ok False
Check 'nothing was started' $started.Count 0
$script:AssistantDryRun = $false

Write-Host 'Keys (built, never sent)'
$size = [Runtime.InteropServices.Marshal]::SizeOf([type][VoiceApps.INPUT])
Check 'the size of INPUT is what Windows expects' $size $(if ([IntPtr]::Size -eq 8) { 40 } else { 28 })
function Show-Keys($a) { ($a | ForEach-Object { '{0}:{1:X}/{2:X}/{3}' -f $_.type, $_.u.ki.wVk, $_.u.ki.wScan, $_.u.ki.dwFlags }) -join ' ' }
$ka = [string][char]0x0915; $smile = [char]::ConvertFromUtf32(0x1F600)
Check 'a letter' (Show-Keys ([VoiceApps.Native]::CharInputs('a'))) '1:0/61/4 1:0/61/6'
Check 'a Hindi letter' (Show-Keys ([VoiceApps.Native]::CharInputs($ka))) '1:0/915/4 1:0/915/6'
Check 'a surrogate pair stays together' (Show-Keys ([VoiceApps.Native]::CharInputs($smile))) '1:0/D83D/4 1:0/D83D/6 1:0/DE00/4 1:0/DE00/6'
Check 'Ctrl+S presses and releases in order' ((@([VoiceApps.Native]::KeyInputs(0x53, $true)) | ForEach-Object { "$($_.u.ki.wVk):$($_.u.ki.dwFlags)" }) -join ' ') '17:0 83:0 83:2 17:2'
$threw = $false; try { [void][VoiceApps.Native]::SendChar('a') } catch { $threw = $true }
Check 'sending is really switched off in this test' $threw
Check 'half pairs and control characters are dropped' ((Split-VaText (Get-VaPlainText "a$([char]0xD83D)b`t$([char]7)c`r`nd")) -join '|') "a|b| |c|`n|d"
Check 'command lines are split as Windows does' ([VoiceApps.Native]::Arguments('"C:\a b\c.exe" --guest "--user-data-dir=C:\x y"') -join '|') 'C:\a b\c.exe|--guest|--user-data-dir=C:\x y'

Write-Host 'Reading real windows (only looking)'
Check 'this process can be read' ((Get-VaCommandLine $PID) -match 'test_apps')
$front = Get-VaWindow (Get-VaFrontHandle)
Check 'the front window has a process' ([bool](-not $front -or $front.ProcessName))
$whole = [bool]($data.apps | Where-Object { $_.whole -and (Test-VaAppWindow $_ $front '') })
Check "of what the person opened, only Brave, Spotify and WhatsApp may be typed into (in front now: $whole)" (Test-FrontAllowed) $whole
$script:vaOwned.Clear()
Check 'no windows are claimed' @(Get-AssistantWindows -All).Count 0
$yours = @(Get-VaTopWindows | ForEach-Object { Get-VaWindow $_ } | Where-Object { $_.ProcessName -in 'chrome.exe', 'msedge.exe', 'brave.exe' })
$claimed = @($yours | Where-Object { $w = $_; $data.apps | Where-Object { -not $_.whole -and (Test-VaAppWindow $_ $w '--guest') } })
Check "none of your $($yours.Count) open browser windows is taken for a guest window" $claimed.Count 0
$brave = @($yours | Where-Object { $_.ProcessName -eq 'brave.exe' })
Check "each of your $($brave.Count) Brave windows belongs to an entry of the list" @($brave | Where-Object { $w = $_; @($data.apps | Where-Object { Test-VaAppWindow $_ $w '' }).Count -ge 1 -or $w.Title -notmatch ' - Brave' }).Count $brave.Count

Write-Host 'Password boxes and text, read from boxes of our own that are never shown'
Add-Type -AssemblyName System.Windows.Forms
$shared = [hashtable]::Synchronized(@{})
$ui = [PowerShell]::Create()
$ui.Runspace = [RunspaceFactory]::CreateRunspace(); $ui.Runspace.ApartmentState = 'STA'; $ui.Runspace.Open()
$ui.Runspace.SessionStateProxy.SetVariable('shared', $shared)
[void]$ui.AddScript({
    Add-Type -AssemblyName System.Windows.Forms
    # RICHEDIT50W is the text box of current Windows programs.
    Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @'
using System.Windows.Forms; using System.Runtime.InteropServices;
public class NewRichBox : RichTextBox {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern System.IntPtr LoadLibrary(string s);
    protected override CreateParams CreateParams { get { LoadLibrary("msftedit.dll"); CreateParams c = base.CreateParams; c.ClassName = "RICHEDIT50W"; return c; } }
}
'@
    $secret = New-Object System.Windows.Forms.TextBox; $secret.UseSystemPasswordChar = $true
    $plain = New-Object System.Windows.Forms.TextBox
    $rich = New-Object NewRichBox; $rich.Text = $shared.text
    $shared.secret = $secret.Handle; $shared.plain = $plain.Handle; $shared.rich = $rich.Handle
    $rich.Select($rich.TextLength, 0)
    $shared.context = New-Object System.Windows.Forms.ApplicationContext
    $shared.ready = $true
    [System.Windows.Forms.Application]::Run($shared.context)
})
$hindi = -join [char[]](0x0928, 0x092E, 0x0938, 0x094D, 0x0924, 0x0947)   # namaste: 6 code points, fewer visible letters
$shared.text = "before $hindi"
$job = $ui.BeginInvoke()
try {
    $n = 0; while (-not $shared.ready -and $n++ -lt 100) { Start-Sleep -Milliseconds 50 }
    if (-not $shared.ready) { throw 'the test boxes did not start' }
    Check 'a password box is recognised' ([VoiceApps.Reader]::Focus($shared.secret).IsPassword)
    Check 'a normal box is not' ([VoiceApps.Reader]::Focus($shared.plain).IsPassword) False
    Check 'the text before the caret can be read back' ([VoiceApps.Reader]::Before($shared.rich, 6).Text) $hindi
    # A backspace message goes straight to our own hidden box. It is not keyboard input.
    Add-Type -Namespace VoiceTest -Name Msg -MemberDefinition '[DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);'
    foreach ($i in 1..6) { [void][VoiceTest.Msg]::SendMessage($shared.rich, 0x100, [IntPtr]8, [IntPtr]0x0E0001) }
    Check 'six backspaces remove exactly the six Hindi characters' ([VoiceApps.Reader]::Before($shared.rich, 50).Text) 'before '
} finally {
    if ($shared.context) { $shared.context.ExitThread() }
    [void]$ui.EndInvoke($job); $ui.Dispose()
}

# ---- A pretend desktop. From here on every function that touches the real one is replaced. ----
Write-Host 'Typing and editing on a pretend desktop'
$desk = @{ Windows = [ordered]@{}; Front = 0; Tick = 1000; Clip = 50; Held = $false; Focus = 'Edit'; Password = $false; FocusName = ''; Reads = $true; Command = @{}; OnKey = $null }
function New-Window([long]$h, [string]$process, [string]$title, [string]$class = '') { $desk.Windows["$h"] = [pscustomobject]@{ Handle = $h; ProcessId = 100 + $h; AppProcessId = 100 + $h; ProcessName = $process; Started = "s$h"; Title = $title; Class = $class; Text = ''; Owner = 0 } }
function Get-VaFrontHandle { $desk.Front }
function Send-VaClose([long]$Handle) { [void]$closed.Add($Handle); if (-not $desk.AsksToSave) { $desk.Windows.Remove("$Handle") } }
$closed = New-Object System.Collections.ArrayList
function Get-VaTopWindows { $all = @($desk.Windows.Values | Where-Object { -not $_.Owner } | ForEach-Object Handle); @($all | Where-Object { $_ -eq $desk.Front }) + @($all | Where-Object { $_ -ne $desk.Front }) }
function Get-VaTitle([long]$Handle) { [string]$desk.Windows["$Handle"].Title }
function Get-VaOwner([long]$Handle) { [long]$desk.Windows["$Handle"].Owner }
function Get-VaFocusHandle([long]$Handle) { 1 }
function Get-VaWindow([long]$Handle) { $desk.Windows["$Handle"] }
function Get-VaLastInput { $desk.Tick }
function Get-VaClipNumber { $desk.Clip }
function Test-VaModifier { $desk.Held }
function Get-VaCommandLine([int]$ProcessId) { [string]$desk.Command["$ProcessId"] }
function Set-VaFront([long]$Handle) { if (-not $desk.Stuck) { $desk.Front = $Handle } }
function Get-VaFocus { [pscustomobject]@{ Known = $true; IsPassword = $desk.Password; Type = $desk.Focus; Name = $desk.FocusName } }
function Get-VaTextBefore([int]$Count) { if ($desk.Reads) { [pscustomobject]@{ Text = [string]$desk.Windows["$($desk.Front)"].Text; Selected = $false } } }
function Test-VaOfficeSignedIn { [bool]$desk.Office }
function Send-VaChar([string]$Unit) { $desk.Tick++; $desk.Windows["$($desk.Front)"].Text += $Unit; if ($desk.OnKey) { & $desk.OnKey }; $true }
$pressed = New-Object System.Collections.ArrayList
function Send-VaKey([int]$Vk, [bool]$Ctrl) {
    $desk.Tick++
    [void]$pressed.Add($(if ($Ctrl) { 'Ctrl+' } else { '' }) + $Vk)
    $w = $desk.Windows["$($desk.Front)"]
    if ($Vk -eq 8 -and -not $Ctrl) { $w.Text = $w.Text.Substring(0, $w.Text.Length - $(if ([char]::IsLowSurrogate($w.Text[$w.Text.Length - 1])) { 2 } else { 1 })) }
    if ($Vk -eq 13) { $w.Text += "`n" }
    if ($Ctrl -and $Vk -in 0x43, 0x58) { $desk.Clip++ }
    if ($desk.OnKey) { & $desk.OnKey }
    $true
}
$script:vaNoteRoot = Join-Path $env:TEMP "voice-assistant-test-$PID\notes"
$script:vaDataRoot = Join-Path $env:TEMP "voice-assistant-test-$PID\data"
$script:vaCharDelay = 0
$script:vaOpenSeconds = 2
try {
    New-Window 1 'Notepad.exe' 'my diary.txt - Notepad'
    New-Window 2 'Telegram.exe' 'Telegram'
    New-Window 3 'WINWORD.EXE' 'my letter - Word' 'OpusApp'
    New-Window 4 'chrome.exe' 'My bank - Google Chrome' 'Chrome_WidgetWin_1'
    $desk.Command['104'] = '"C:\Program Files\Google\Chrome\Application\chrome.exe"'
    foreach ($h in 1..4) { $desk.Front = $h; Check "your own window is not allowed: $($desk.Windows["$h"].ProcessName)" (Test-FrontAllowed) False }
    $desk.Front = 2
    Check 'Telegram in front is refused with a reason' (Send-Words -Text 'hi').Message 'Telegram is in front. I never type there: private messages.'
    $desk.Front = 4
    Check 'your own Chrome is refused with a reason' (Send-Words -Text 'hi').Message 'I did not open this Google Chrome window, so I do not type in it. Say "Jupiter, open Google Chrome" for a new one.'

    # Notepad puts our file in a tab of the window that is already open.
    $script:onStart = { param($a) $desk.Windows['1'].Title = [IO.Path]::GetFileName($a.Trim('"')) + ' - Notepad'; $desk.Front = 1 }
    $r = Open-NoteFile
    Check 'Notepad opens with our own file' $r.Ok
    Check 'one empty file was made' @(Get-ChildItem $script:vaNoteRoot).Count 1
    Check 'now typing is allowed' (Test-FrontAllowed)
    $note = $desk.Windows['1']; $title = $note.Title
    $r = Send-Words -Text 'hello '
    Check 'typed' "$($r.Message)|$($note.Text)" 'Typed 6 characters in Notepad.|hello '
    [void](Send-Words -Text "$hindi $smile ")
    Check 'Hindi and an emoji are typed' $note.Text "hello $hindi $smile "
    [void](Send-Edit -Name 'newline')
    [void](Send-Edit -Name 'delete_that'); Check 'delete that: the new line' $note.Text "hello $hindi $smile "
    [void](Send-Edit -Name 'delete_that'); Check 'delete that: the Hindi words' $note.Text 'hello '
    [void](Send-Edit -Name 'delete_that'); Check 'delete that: the first words' $note.Text ''
    $count = $pressed.Count
    Check 'delete that: nothing left, nothing pressed' "$((Send-Edit -Name 'delete_that').Ok) $($pressed.Count - $count)" 'False 0'

    [void](Send-Words -Text 'one two'); $note.Text = 'one twx'
    Check 'delete that: refused when the text changed' "$((Send-Edit -Name 'delete_that').Ok) $($note.Text)" 'False one twx'
    $desk.Reads = $false; $desk.Tick += 5
    Check 'delete that: refused when unsure' "$((Send-Edit -Name 'delete_that').Ok) $($note.Text)" 'False one twx'
    [void](Send-Edit -Name 'select_all')
    [void](Send-Words -Text 'abc'); $before = $note.Text
    Check 'delete that: works without reading if nothing was touched' "$((Send-Edit -Name 'delete_that').Ok) $($note.Text)" 'True one twx'
    $desk.Reads = $true

    $note.Title = 'my diary.txt - Notepad'
    Check 'another Notepad tab is not ours' (Test-FrontAllowed) False
    $note.Title = $title
    $script:keys = 0
    $desk.OnKey = { if (++$script:keys -eq 3) { $desk.Front = 2 } }
    $r = Send-Words -Text 'secret words'; $desk.OnKey = $null
    Check 'typing stops the moment another window is in front' "$($r.Message)|$($desk.Windows['2'].Text)" 'Another window came to the front, so I stopped. I typed 3 of 12 characters.|'
    Check 'edits never switch windows' "$((Send-Edit -Name 'delete_that').Ok) $($desk.Front)" 'False 2'
    [void](Send-Words -Text '!')
    Check 'typing goes back to our own window' "$($desk.Front) $($note.Text.EndsWith('sec!'))" '1 True'
    $desk.Password = $true
    Check 'a password box is refused' (Send-Words -Text 'x').Message 'This is a box for a password or code. Please type that yourself.'
    Check 'edits in a password box are refused' (Send-Edit -Name 'paste').Ok False
    $desk.Password = $false; $desk.FocusName = 'Enter OTP'
    Check 'a box for a code is refused' (Send-Words -Text 'x').Ok False
    $desk.FocusName = -join [char[]](0x092A, 0x093E, 0x0938, 0x0935, 0x0930, 0x094D, 0x0921)
    Check 'a box named password in Hindi is refused' (Send-Words -Text 'x').Ok False
    $desk.FocusName = ''; $desk.Held = $true
    Check 'a held Ctrl key stops typing' (Send-Words -Text 'x').Ok False
    $desk.Held = $false
    New-Window 9 'Notepad.exe' 'Save as' '#32770'; $desk.Windows['9'].Owner = 1; $desk.Front = 9
    Check 'a question window is left to the person' (Send-Words -Text 'x').Message 'A window with a question is open. Please answer it yourself.'
    $desk.Windows.Remove('9'); $desk.Front = 1
    Check 'save in our note' (Send-Edit -Name 'save').Message "Saved in $($script:vaNoteRoot)."

    # Chrome: a new guest window next to the person's own one.
    $guest = '"C:\Program Files\Google\Chrome\Application\chrome.exe" ' + (Get-VaLaunch (Get-VaApp 'chrome')).Arguments
    $script:onStart = { New-Window 5 'chrome.exe' 'New Tab - Google Chrome' 'Chrome_WidgetWin_1'; $desk.Command['105'] = $guest; $desk.Front = 5 }
    $r = Open-App -Id 'chrome'
    Check 'Chrome opens' $r.Message 'Google Chrome is open in a clean guest window.'
    Check 'Jupiter may not see it before guest mode is confirmed' @(Get-AssistantWindows | Where-Object AppId -eq 'chrome').Count 0
    [void](New-Item -ItemType Directory -Force (Join-Path $script:vaDataRoot 'chrome-guest\Guest Profile'))
    $w = @(Get-AssistantWindows | Where-Object AppId -eq 'chrome')
    Check 'then only that window is listed' "$($w.Count) $($w[0].Handle) $($w[0].ProcessId) $($w[0].ProcessName) $($w[0].Ai)" '1 5 105 chrome.exe True'
    $desk.Front = 4; Check 'your own Chrome is still not allowed' (Test-FrontAllowed) False
    $desk.Front = 5; $desk.Focus = 'Pane'
    Check 'a page that hides its boxes is refused' (Send-Words -Text 'x').Message 'I cannot tell which box is selected. Click in the box and say it again.'
    $desk.Focus = 'Edit'

    # Paste
    Check 'paste of a foreign clipboard into Chrome is refused' (Send-Edit -Name 'paste').Ok False
    $desk.Front = 1; [void](Send-Edit -Name 'copy'); $desk.Front = 5
    Check 'paste of our own copy is fine' (Send-Edit -Name 'paste').Ok
    $desk.Clip++
    Check 'and refused again after the clipboard changed' (Send-Edit -Name 'paste').Ok False
    $desk.Front = 1
    Check 'paste into Notepad is fine, Jupiter never sees it' (Send-Edit -Name 'paste').Ok
    [void](Send-Edit -Name 'copy'); $desk.Front = 5
    Check 'but that text does not travel on to Chrome' (Send-Edit -Name 'paste').Ok False

    # A normal Chrome window that appears instead of a guest one is never taken.
    $desk.Windows.Remove('5')
    $script:onStart = { New-Window 6 'chrome.exe' 'New Tab - Google Chrome' 'Chrome_WidgetWin_1'; $desk.Command['106'] = 'chrome.exe'; $desk.Front = 6 }
    Check 'a normal window is not taken for a guest window' "$((Open-App -Id 'chrome').Ok) $(Test-FrontAllowed)" 'False False'
    Check 'nothing is typed while Chrome is still opening' (Send-Words -Text 'x').Message 'Google Chrome is still opening, so I typed nothing. Say it again in a moment.'
    $script:vaPending = $null

    # Word
    $script:onStart = { New-Window 7 'WINWORD.EXE' 'Document1 - Word' 'OpusApp'; $desk.Front = 7 }
    Check 'Word opens' (Open-App -Id 'word').Message 'Word is open with a new blank file.'
    Check 'Jupiter may see the blank document' @(Get-AssistantWindows | Where-Object AppId -eq 'word').Count 1
    $desk.Windows['7'].Title = 'my letter - Word'
    Check 'but not another document in that window' @(Get-AssistantWindows | Where-Object AppId -eq 'word').Count 0
    $desk.Windows['7'].Title = 'Document1 - Word'; $desk.Office = $true
    Check 'and not when Office shows an account' (Get-AssistantWindows -All | Where-Object AppId -eq 'word').AiWhy 'Office is signed in, and its title bar shows your name'
    $desk.Windows['7'].Started = 'other'
    Check 'a reused window handle is not trusted' (Test-FrontAllowed) False
    $script:onStart = { New-Window 8 'Time.exe' 'Clock'; $desk.Front = 8 }
    Check 'Clock opens' (Open-App -Id 'clock').Message 'Clock is open.'
    Check 'but is not typed into' (Test-FrontAllowed) False

    # Brave, YouTube, Spotify and WhatsApp: the person's own windows too
    $script:vaPending = $null; $script:vaOwned.Clear(); $script:vaLast = $null; $closed.Clear(); $started.Clear(); $script:vaCloseSeconds = 0.4
    $script:onStart = $null
    New-Window 30 'brave.exe' 'Some news - Brave' 'Chrome_WidgetWin_1'; New-Window 31 'brave.exe' 'Cats - YouTube - Brave' 'Chrome_WidgetWin_1'
    $desk.Front = 30; $script:had = $desk.Windows.Count
    Check 'your own Brave window may be typed into' "$((Send-Words -Text 'hi ').Message)|$($desk.Windows['30'].Text)|$(Get-FrontApp)" 'Typed 3 characters in Brave.|hi |brave'
    $desk.Clip++
    Check 'and anything you copied can be pasted there' (Send-Edit -Name 'paste').Ok
    $desk.Password = $true; Check 'but never a password box' (Send-Words -Text 'x').Ok False; $desk.Password = $false
    Check 'Jupiter may see it' ((Get-AssistantWindows | Where-Object AppId -eq 'brave').Handle) 30
    $desk.Front = 4; Check 'your own Chrome is still not allowed' (Test-FrontAllowed) False
    Check 'a YouTube tab in your own window is used when nothing is to be searched' "$((Open-App -Id 'youtube' -Reuse).Message) $($desk.Front) $($started.Count)" 'YouTube is open. 31 0'
    # The browser of these tests: Ctrl+T makes an empty tab, and Enter opens the address that was typed after Ctrl+L.
    function Test-VaFullScreen([long]$Handle) { [bool]$desk.Full }
    function Wait-VaFull([long]$Handle, [bool]$Want) { [bool]$desk.Full -eq $Want }
    function Get-VaElements([long]$Handle, [string]$Kind) { @($desk.Tabs["$Handle"] | Where-Object { $_ } | ForEach-Object { [pscustomobject]@{ Name = $_; Handle = $Handle } }) }
    function Invoke-VaElement($Item) { $desk.Windows["$($Item.Handle)"].Title = "$($Item.Name) - Brave"; $true }
    function Test-Went { "$(($desk.Windows["$($desk.Front)"].Text -split "`n")[-2]) $($desk.Front) $($pressed -join ',') $($started.Count)" }
    $desk.Tabs = @{}; $desk.Full = $false; $desk.Goes = $true; $script:vaPageSeconds = 0.5
    $browse = { $w = $desk.Windows["$($desk.Front)"]
        if ($pressed[-1] -eq '27') { $desk.Full = $false }
        if ($pressed[-1] -eq 'Ctrl+84') { $w.Title = 'New Tab - Brave' }
        if ($pressed[-1] -eq '13' -and $desk.Goes -and $w.Text -match '(youtube|google)\.com/\w+\?\w+=(.*)\n$') { $w.Title = "$([uri]::UnescapeDataString($Matches[2])) - $(if ($Matches[1] -eq 'google') { 'Google Search' } else { 'YouTube' }) - Brave" } }
    $go = { param($id, $words, $front, $new) $desk.Windows['30'].Text = $desk.Windows['31'].Text = ''; $desk.Front = $front; $pressed.Clear(); $r = Open-App -Id $id -Query $words -New $new; "$($r.Message) $(Test-Went)" }
    $desk.OnKey = $browse; $titles = "$($desk.Windows['30'].Title)|$($desk.Windows['31'].Title)"; $yt = 'https://www.youtube.com/results?search_query='
    Check 'another video: in the YouTube tab that is open' (& $go 'youtube' 'dogs' 31) "YouTube is open with the results, in the same tab. ${yt}dogs 31 Ctrl+76,46,13 0"
    Check 'also when another window is in front, and that one stays' "$(& $go 'youtube' 'birds' 4) $($desk.Windows['30'].Title)" "YouTube is open with the results, in the same tab. ${yt}birds 31 Ctrl+76,46,13 0 Some news - Brave"
    $desk.Full = $true; Check 'a video in full screen leaves it first' (& $go 'youtube' 'fish' 31) "YouTube is open with the results, in the same tab. ${yt}fish 31 27,Ctrl+76,46,13 0"
    $desk.Windows['31'].Title = 'cats - YouTube - Brave'; Check 'the same search again is fine' (& $go 'youtube' 'Cats' 31) "YouTube is open with the results, in the same tab. ${yt}Cats 31 Ctrl+76,46,13 0"
    $desk.Goes = $false; Check 'a page that does not come is said plainly' (& $go 'youtube' 'dogs' 31) "YouTube did not open the new page. Is the internet working? ${yt}dogs 31 Ctrl+76,46,13 0"
    $desk.Goes = $true; Check 'a new tab when it was asked for' (& $go 'youtube' 'dogs' 31 'tab') "YouTube is open with the results, in a new tab. ${yt}dogs 31 Ctrl+84,Ctrl+76,46,13 0"
    $desk.Windows['31'].Title = 'My form - Brave'; $desk.Tabs['31'] = 'My form', 'Old - YouTube'
    Check 'a YouTube tab behind another page is used' (& $go 'youtube' 'dogs' 31) "YouTube is open with the results, in the same tab. ${yt}dogs 31 Ctrl+76,46,13 0"
    $desk.Windows['31'].Title = 'My form - Brave'; $desk.Tabs['31'] = 'My form'
    Check 'without one a page of yours is not replaced: one new tab' (& $go 'youtube' 'dogs' 31) "YouTube is open with the results, in a new tab. ${yt}dogs 31 Ctrl+84,Ctrl+76,46,13 0"
    $desk.Windows['31'].Title = 'New Tab - Brave'; $desk.Tabs.Clear(); $desk.Windows['30'].Text = ''
    Check 'an empty tab is used' (& $go 'youtube' 'dogs' 31) "YouTube is open with the results, in the same tab. ${yt}dogs 31 Ctrl+76,46,13 0"
    $desk.Windows['31'].Title = 'My form - Brave'
    Check 'a search in Brave stays in the tab in front' (& $go 'brave' 'old phones' 31) 'Brave is open with the results, in the same tab. https://www.google.com/search?q=old%20phones 31 Ctrl+76,46,13 0'
    $desk.Windows['31'].Title = 'My form - Brave'
    Check 'unless a new one was asked for' (& $go 'brave' 'old phones' 31 'tab') 'Brave is open with the results, in a new tab. https://www.google.com/search?q=old%20phones 31 Ctrl+84,Ctrl+76,46,13 0'
    foreach ($t in 'Cats - YouTube - Brave', 'WhatsApp - Brave') { $desk.Windows['31'].Title = $t; Check "nor over a video or a chat: $t" (& $go 'brave' 'old phones' 31) 'Brave is open with the results, in a new tab. https://www.google.com/search?q=old%20phones 31 Ctrl+84,Ctrl+76,46,13 0' }
    $desk.Windows['31'].Title = 'My form - Brave'
    Check 'and the next search takes the same tab' (& $go 'brave' 'new phones' 31) 'Brave is open with the results, in the same tab. https://www.google.com/search?q=new%20phones 31 Ctrl+76,46,13 0'
    $desk.Front = 31; $pressed.Clear(); Check 'open Brave brings the open window back' "$((Open-App -Id 'brave').Message) $($desk.Front) $($pressed.Count) $($started.Count)" 'Brave is open. 31 0 0'
    Check 'open a new tab' "$((Open-App -Id 'brave' -New 'tab').Message) $($pressed -join ',') $($started.Count)" 'Brave is open with a new tab. Ctrl+84 0'
    $desk.OnKey = $null; $desk.Windows['30'].Title, $desk.Windows['31'].Title = $titles -split '\|'; $desk.Windows['30'].Text = $desk.Windows['31'].Text = ''; $desk.Front = 31; [void](Open-App -Id 'youtube')

    # When the address bar cannot be reached, Brave itself is asked, as before.
    $desk.Focus = 'Document'
    $script:onStart = { $desk.Windows['30'].Title = 'www.youtube.com/results?search_query=lo-fi - Brave'; $desk.Front = 30 }
    Check 'a search opens a tab in your own Brave window' "$((Open-App -Id 'youtube' -Query 'lo-fi & more').Message) $($desk.Front) $($desk.Windows.Count - $script:had)" 'YouTube is open with the results. 30 0'
    Check 'with the words in the link' "$($started[0])" "$((Get-VaLaunch (Get-VaApp 'youtube')).Exe) https://www.youtube.com/results?search_query=lo-fi%20%26%20more"
    Check 'Jupiter sees it, and the other window with YouTube' "$(@(Get-AssistantWindows | Where-Object AppId -eq 'youtube').Count) $(Get-FrontApp)" '2 youtube'
    $was = $desk.Windows["$($desk.Front)"].Title; $desk.Windows["$($desk.Front)"].Title = '(3) YouTube - Brave'; Check 'also with a number of notifications in its name' (Get-FrontApp) 'youtube'; $desk.Windows["$($desk.Front)"].Title = $was
    $desk.Windows['30'].Title = 'lo-fi & more - YouTube - Brave'; $desk.Front = 4
    Check 'without a search the open tab comes back' "$((Open-App -Id 'youtube').Message) $($desk.Front) $($started.Count)" 'YouTube is open. 30 1'
    $desk.Windows['30'].Title = 'Some news - Brave'
    Check 'the same window on another page is Brave again' (Get-FrontApp) 'brave'
    $desk.Windows['30'].Title = 'lo-fi & more - YouTube - Brave'; $pressed.Clear()
    $desk.OnKey = { if ($pressed[-1] -eq 'Ctrl+87') { $desk.Windows["$($desk.Front)"].Title = 'Some news - Brave' } }
    Check 'closing YouTube closes only that tab' "$((Close-App -Id 'youtube').Message) $($pressed -join ',') $($closed.Count) $([bool]$desk.Windows['30'])" 'YouTube is closed. Ctrl+87 0 True'
    [void](Close-App -Id 'youtube'); $pressed.Clear()
    Check 'when no window shows YouTube nothing is closed' "$((Close-App -Id 'youtube').Ok) $($pressed.Count) $($closed.Count)" 'False 0 0'
    $desk.Windows['31'].Title = 'Cats - YouTube - Brave'; $desk.Front = 30; $desk.Stuck = $true; $script:realWait = ${function:Wait-VaFront}
    function Wait-VaFront([long]$Handle, [double]$Seconds) { (Get-VaFrontHandle) -eq $Handle }
    Check 'nor when it cannot come to the front' "$((Close-App -Id 'youtube').Ok) $($pressed.Count)" 'False 0'
    $desk.Stuck = $false; $desk.OnKey = $null; Set-Item function:Wait-VaFront $script:realWait
    $script:onStart = { New-Window 34 'brave.exe' 'New Tab - Brave' 'Chrome_WidgetWin_1'; $desk.Front = 34 }
    Check 'a new window of Brave has your profile' "$((Open-App -Id 'brave' -New 'window').Message) $($started[-1] -match 'brave.exe --new-window$')" 'Brave is open. True'
    Check 'close Brave closes the one on top and no other' "$((Close-App -Id 'brave').Message) $($closed[-1]) $([bool]$desk.Windows['30']) $([bool]$desk.Windows['31'])" 'Brave is closed. 34 True True'
    $desk.Windows.Remove('30'); $desk.Windows.Remove('31'); Check 'no Brave window is said plainly' (Close-App -Id 'brave').Message 'Brave is not open.'

    New-Window 35 'Spotify.exe' 'Artist - Song'; $desk.Front = 4
    $script:onStart = $null; $script:vaOpenSeconds = 3
    Check 'Spotify that was already open comes to the front with the search' "$((Open-App -Id 'spotify' -Query 'tum hi ho').Message) $($desk.Front) $($started[-1])" 'Spotify is open with the results. 35 spotify:search:tum%20hi%20ho '
    Check 'and is closed completely' "$((Close-App -Id 'spotify').Message) $($closed[-1])" 'Spotify is closed. 35'
    $script:vaOpenSeconds = 2

    New-Window 36 'WhatsApp.Root.exe' 'WhatsApp'; $desk.Front = 36
    [void](Send-Words -Text 'on my way')
    Check 'WhatsApp may be typed into' $desk.Windows['36'].Text 'on my way'
    Check 'a new line there would send, so it is not made' "$((Send-Edit -Name 'newline').Message)|$($desk.Windows['36'].Text)" 'In WhatsApp, Enter sends the message, so I made no new line. To send it, say "Jupiter, press enter".|on my way'
    Check 'press enter does it' "$((Send-Edit -Name 'enter').Message)|$($desk.Windows['36'].Text)" "Pressed Enter.|on my way`n"
    foreach ($c in @(@('WhatsApp', 'True True'), @('(12) WhatsApp', 'True True'), @('WhatsApp - Brave', 'False True'), @('(3) WhatsApp Web - Brave (Private)', 'False True'), @('WhatsApp tricks - YouTube', 'False False'), @('My WhatsApp notes', 'False False'))) {
        $desk.Windows.Clear(); New-Window 40 'brave.exe' $c[0] 'Chrome_WidgetWin_1'; $app = Get-VaApp 'whatsappweb'
        Check "WhatsApp Web by its title: $($c[0])" "$([bool](Find-VaOpenWindow $app)) $([bool](Find-VaOpenWindow $app -OrTab))" $c[1]
    }
    $desk.Windows.Clear()
    New-Window 1 'Notepad.exe' $title; New-Window 4 'chrome.exe' 'My bank - Google Chrome' 'Chrome_WidgetWin_1'

    # Websites
    $script:vaOwned.Clear(); $script:vaCloseSeconds = 0.4; $script:onStart = { New-Window 45 'brave.exe' 'JioHotstar - Brave' 'Chrome_WidgetWin_1'; $desk.Front = 45 }; $n = $started.Count
    Check 'a website opens in Brave' "$((Open-App -Id 'brave' -Site 'hotstar').Message) $($started.Count - $n) $((Get-FrontApp))" 'Hotstar is open in Brave. 1 brave'
    Check 'the window that shows it is used again' "$((Open-App -Id 'brave' -Site 'hotstar' -Query 'the match' -Reuse).Ok) $($started.Count - $n)" 'True 1'
    $pressed.Clear(); $desk.OnKey = { $desk.Windows["$($desk.Front)"].Title = 'New Tab - Brave' }
    Check 'its tab is closed, the window stays' "$((Close-App -Id 'brave' -Site 'hotstar').Message) $($pressed -join ',') $([bool]$desk.Windows['45'])" 'Hotstar is closed. Ctrl+87 True'
    $desk.OnKey = $null
    $script:tabs = 3; $desk.Windows['45'].Title = 'JioHotstar - Brave'; $desk.OnKey = { $script:tabs--; $desk.Windows["$($desk.Front)"].Title = $(if ($script:tabs) { "JioHotstar $($script:tabs) - Brave" } else { 'New Tab - Brave' }) }
    Check 'all tabs of a website' "$((Close-AllOf 'hotstar').Message) $($script:tabs)" '3 tabs of Hotstar are closed. 0'
    $desk.OnKey = $null
    Check 'no such window' "$((Close-App -Id 'brave' -Site 'hotstar').Message)" 'Hotstar is not open in Brave.'

    # Tabs behind other ones, WhatsApp Web, and "close this tab"
    $script:tabs = @{}; $script:clicked = @()
    function Get-VaElements([long]$Handle, [string]$Kind) { if ($Kind -eq 'TabItem') { @($script:tabs["$Handle"] | ForEach-Object { [pscustomobject]@{ Name = $_; Link = ''; Element = $null } }) } else { $script:links } }
    function Invoke-VaElement($Item) { $script:clicked += $Item.Name; if ($Item.Link) { $desk.Windows["$($desk.Front)"].Title = 'The video - YouTube - Brave' } else { $desk.Windows['45'].Title = ($Item.Name -replace ' - Memory.*$', '') + ' - Brave' }; $true }
    $desk.Windows['45'].Title = 'Some news - Brave'; $script:tabs['45'] = 'Some news', '(2) WhatsApp - Memory usage - 200 MB', 'Cats - YouTube'; $pressed.Clear(); $closed.Clear(); $desk.OnKey = { $desk.Windows["$($desk.Front)"].Title = 'New Tab - Brave' }
    Check 'WhatsApp in a tab behind another one is closed, nothing else' "$((Close-App -Id 'whatsappweb').Message)|$($script:clicked -join ',')|$($pressed -join ',')|$($closed.Count)" 'WhatsApp Web is closed.|(2) WhatsApp - Memory usage - 200 MB|Ctrl+87|0'
    $script:tabs['45'] = 'Some news', 'WhatsApp tricks'; $pressed.Clear()
    Check 'a page about WhatsApp is left alone' "$((Close-App -Id 'whatsapp').Message)|$($pressed.Count)" 'WhatsApp Web is not open in Brave.|0'
    New-Window 48 'brave.exe' 'web.whatsapp.com' 'Chrome_WidgetWin_1'; [void](Add-VaOwned (Get-VaApp 'whatsappweb') $desk.Windows['48'] '' '' @())
    Check 'the window that Jupiter opened for it is closed, whatever its title' "$((Close-App -Id 'whatsappweb').Message) $($closed -join ',')" 'WhatsApp Web is closed. 48'
    $desk.Windows['45'].Title = 'Some news - Brave'; Check 'close this tab' "$((Close-App -Id 'tab').Message) $($pressed -join ',')" 'That tab is closed. Ctrl+87'
    # With notifications YouTube's first page is called "(3) YouTube": also in front, also behind another tab.
    foreach ($t in 'YouTube', '(3) YouTube', '(12) Cats - YouTube') { $desk.Windows['45'].Title = "$t - Brave"; $script:tabs['45'] = @(); $pressed.Clear(); Check "YouTube is closed: $t" "$((Close-App -Id 'youtube').Message) $($pressed -join ',')" 'YouTube is closed. Ctrl+87' }
    $desk.Windows['45'].Title = 'Some news - Brave'; $script:tabs['45'] = 'Some news', '(3) YouTube'; $pressed.Clear(); Check 'also behind another tab' "$((Close-App -Id 'youtube').Message) $($pressed -join ',')" 'YouTube is closed. Ctrl+87'
    $desk.Windows['45'].Title = 'Some news - Brave'; $script:tabs['45'] = 'How to use YouTube', '3 YouTube tips'; $pressed.Clear(); Check 'a page about YouTube is left alone' "$((Close-App -Id 'youtube').Message)|$($pressed.Count)" 'YouTube is not open in Brave.|0'
    $script:tabs['45'] = @(); $desk.Windows['45'].Title = 'Some news - Brave'
    $desk.OnKey = $null
    # Videos
    function L($id, $more = '', $site = 'https://www.youtube.com/watch?v=') { [pscustomobject]@{ Name = $id; Link = "$site$id$more"; Element = $null } }
    $script:links = @((L 'x' '' 'https://www.googleadservices.com/pagead/aclk?sa='), (L 'AAAAAAAAAAA' '&pp=1'), (L 'AAAAAAAAAAA' '&t=5'), (L 'MMMMMMMMMMM' '&list=RDx&start_radio=1'), (L 'SSSSSSSSSSS' '' 'https://www.youtube.com/shorts/'), (L 'BBBBBBBBBBB'), (L '@tanmay' '' 'https://www.youtube.com/'))
    Check 'videos of a page: each once, no advertisement, no mix, Shorts last' ((Select-VaVideos $script:links).Name -join ',') 'AAAAAAAAAAA,BBBBBBBBBBB,SSSSSSSSSSS'
    $desk.Windows['45'].Title = 'cats - YouTube - Brave'; $script:clicked = @()
    Check 'the second one opens' "$((Open-Video -Number 2).Ok) $($script:clicked -join ',') $($desk.Front)" 'True BBBBBBBBBBB 45'
    $desk.Windows['45'].Title = 'cats - YouTube - Brave'; $script:clicked = @(); $script:went = ''; $script:realGo = ${function:Set-VaAddress}
    function Set-VaAddress([long]$Handle, [string]$Address) { $script:went = $Address; $desk.Windows["$Handle"].Title = 'Tanmay - YouTube - Brave'; $true }
    Check 'the newest one of a channel' "$((Open-Video -Channel).Ok) $script:went $($script:clicked -join ',')" 'True https://www.youtube.com/@tanmay/videos AAAAAAAAAAA'
    Set-Item function:Set-VaAddress $script:realGo; $desk.Focus = 'Document'; $before = $pressed.Count
    Check 'an address is typed only into the address bar' "$(Set-VaAddress 45 'https://www.youtube.com/') $($pressed.Count - $before)" 'False 1'

    # Full screen and the lyrics button
    $desk.Windows['45'].Title = 'Cats - YouTube - Brave'; $desk.Front = 4; $desk.Focus = 'Document'; $script:full = @{}; $script:button = $null; $script:invoked = 0; $pressed.Clear()
    function Test-VaFullScreen([long]$Handle) { [bool]$script:full["$Handle"] }
    function Wait-VaFull([long]$Handle, [bool]$Want) { (Test-VaFullScreen $Handle) -eq $Want }
    function Find-VaButton([long]$Handle, [string]$Pattern, [double]$Seconds) { if ($script:button -and $script:button.Name -match $Pattern) { $script:button } }
    function Invoke-VaButton($Button) { $script:invoked++; if ($Button.Name -match 'full') { $script:full["$($desk.Front)"] = $true }; $true }
    function B($name, $enabled = $true, $on = $false) { [pscustomobject]@{ Name = $name; Enabled = $enabled; On = $on } }
    $desk.OnKey = { if ($pressed[-1] -eq '70') { $script:full["$($desk.Front)"] = $true }; if ($pressed[-1] -eq $script:leaves) { $script:full.Clear() } }; $script:leaves = '27'
    $script:button = B 'Full screen (f)'
    Check 'full screen: the button of the video' "$((Set-FullScreen).Message) $($desk.Front) $script:invoked $($pressed.Count)" 'It is in full screen now. 45 1 0'
    Check 'said twice it stays on' "$((Set-FullScreen).Message) $script:invoked" 'It is in full screen already. 1'
    Check 'remove full screen: Esc' "$((Set-FullScreen -Off).Message) $($pressed -join ',')" 'Full screen is off. 27'
    Check 'it tells when there was nothing to leave, for "minimize it"' "$((Set-FullScreen -Off).Idle)" 'True'
    Check 'said twice nothing is pressed' "$((Set-FullScreen -Off).Message) $($pressed.Count)" 'It is not in full screen. 1'
    $script:full['45'] = $true; $script:leaves = '27'; Check 'but not when it did leave' "$([bool](Set-FullScreen -Off).Idle)" 'False'
    $script:full['45'] = $true; $script:leaves = '122'; $pressed.Clear()
    Check 'a browser that was put there with F11 leaves too' "$((Set-FullScreen -Off).Ok) $($pressed -join ',')" 'True 27,122'
    $script:button = $null; $pressed.Clear()
    Check 'without a button: the F key on YouTube' "$((Set-FullScreen -Id 'youtube').Ok) $($pressed -join ',')" 'True 70'
    $script:full.Clear(); $pressed.Clear(); $desk.Focus = 'Edit'
    Check 'but never in a box, where it would be typed' "$((Set-FullScreen).Ok) $($pressed.Count)" 'False 0'
    $desk.Focus = 'Document'; $desk.Windows['45'].Title = 'Some news - Brave'
    Check 'nor on another page' "$((Set-FullScreen).Ok) $($pressed.Count)" 'False 0'
    New-Window 47 'Spotify.exe' 'Artist - Song'; $script:button = B 'Lyrics'; $script:invoked = 0
    Check 'lyrics: the button of Spotify' "$((Show-Lyrics).Message) $($desk.Front) $script:invoked" 'The lyrics are open in Spotify. 47 1'
    $script:button = B 'Lyrics' $true $true; Check 'open already: not pressed again' "$((Show-Lyrics).Ok) $script:invoked" 'True 1'
    $script:button = B 'Lyrics' $false; Check 'a song without lyrics' "$((Show-Lyrics).Message) $script:invoked" 'Spotify has no lyrics for this song. 1'
    $script:button = B 'Lyrics' $true $true; Check 'close the lyrics: the same button' "$((Show-Lyrics -Off).Message) $script:invoked" 'The lyrics are closed. 2'
    $script:button = B 'Lyrics'; Check 'closed already: not opened by mistake' "$((Show-Lyrics -Off).Message -replace ' If.*') $script:invoked" 'No lyrics are open in Spotify. 2'; $script:invoked = 1
    $script:AssistantDryRun = $true; Check 'a dry run presses nothing' "$((Show-Lyrics).Message) $((Set-FullScreen -Off).Message) $script:invoked" 'Would open the lyrics in Spotify. Would do: full screen off. 1'; $script:AssistantDryRun = $false
    $desk.OnKey = $null; $desk.Focus = 'Edit'; $desk.Windows.Remove('45'); $desk.Windows.Remove('47')
    $script:vaOwned.Clear(); $closed.Clear()

    # A window that was just opened, and is not in front yet, is the one that is meant.
    $script:vaOwned.Clear(); $script:vaLast = $null
    New-Window 41 'brave.exe' 'Some news - Brave' 'Chrome_WidgetWin_1'; $desk.Front = 41; $desk.Stuck = $true
    $script:onStart = { New-Window 42 'mspaint.exe' 'Untitled - Paint' }
    [void](Open-App -Id 'paint')
    Check 'then nothing is typed into Brave' "$((Send-Words -Text 'x').Message)|$($desk.Windows['41'].Text)" 'Paint is not in front. Click on it first.|'
    $desk.Stuck = $false; $desk.Windows.Remove('41'); $desk.Windows.Remove('42')
    # Closing
    $script:vaCloseSeconds = 0.4; $script:vaPending = $null; $script:vaOwned.Clear(); $closed.Clear()
    $all = $desk.Windows.Count
    Check 'your own Chrome is never closed' "$((Close-App -Id 'chrome').Ok) $((Close-App -Id 'word').Ok) $((Close-App -Id 'notepad').Ok) $($closed.Count) $($desk.Windows.Count - $all)" 'False False False 0 0'
    $desk.Windows.Remove('5'); $script:onStart = { New-Window 21 'chrome.exe' 'New Tab - Google Chrome' 'Chrome_WidgetWin_1'; $desk.Command['121'] = "chrome.exe --guest `"--user-data-dir=$(Join-Path $script:vaDataRoot 'chrome-guest')`""; $desk.Front = 21 }
    [void](Open-App -Id 'chrome'); $desk.Front = 4
    Check 'the Chrome window the assistant opened is closed' (Close-App -Id 'chrome').Message 'Google Chrome is closed.'
    Check 'and only that one' "$($closed -join ',') $([bool]$desk.Windows['4'])" '21 True'
    $script:onStart = { New-Window 22 'WINWORD.EXE' 'Document1 - Word' 'OpusApp'; $desk.Front = 22 }
    [void](Open-App -Id 'word'); $desk.AsksToSave = $true
    Check 'a program that asks to save is left to you' (Close-App -Id 'word').Message 'I asked Word to close, but it is still open. If it asks whether to save, please answer it yourself.'
    $desk.AsksToSave = $false; $closed.Clear()
    New-Window 23 'CalculatorApp.exe' 'Calculator'; New-Window 24 'CalculatorApp.exe' 'Calculator'
    Check 'every Calculator goes, also one you opened' "$((Close-App -Id 'calculator').Message) $($closed -join ',')" 'Calculator is closed. 23,24'
    Check 'nothing to close is said plainly' (Close-App -Id 'calculator').Message 'Calculator is not open.'
    $closed.Clear(); New-Window 25 'Microsoft.Media.Player.exe' 'My holiday - Media Player'; $desk.Front = 25; $script:vaOwned.Clear()
    Check 'Media Player in front: its name, never its title' "$(Get-FrontName)|$(Get-FrontApp)|$(Get-FrontApp -Any)" 'Media Player||mediaplayer'
    Check 'Media Player goes, also one you opened' "$((Close-App -Id 'mediaplayer').Message) $($closed -join ',')" 'Media Player is closed. 25'
    $closed.Clear(); $script:onStart = { $desk.Windows['1'].Title = "$([IO.Path]::GetFileName(@($started)[-1].Trim('`"', ' '))) - Notepad"; $desk.Front = 1 }
    $script:vaOwned.Clear(); [void](Add-VaOwned (Get-VaApp 'notepad') $desk.Windows['1'] '' '' @(1))
    Check 'a Notepad window that was already open is not closed' "$((Close-App -Id 'notepad').Message) $($closed.Count)" 'That Notepad window was already open before, so it may hold things of yours. Please close it yourself. 0'
    $script:AssistantDryRun = $true; New-Window 25 'CalculatorApp.exe' 'Calculator'
    Check 'a dry run closes nothing' "$((Close-App -Id 'calculator').Message) $($closed.Count)" 'Would close Calculator. 0'
    $script:AssistantDryRun = $false
    Check 'no spoken text was ever put on a command line' (@($started | Where-Object { $_ -match 'hello|secret|one two' }).Count) 0
} finally {
    Remove-Item -Recurse -Force (Join-Path $env:TEMP "voice-assistant-test-$PID") -ErrorAction SilentlyContinue
}
Write-Host "$script:good passed, $script:bad failed"
exit [int]($script:bad -gt 0)
