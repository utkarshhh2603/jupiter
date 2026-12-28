# Tests whatsapp.ps1 with a WhatsApp window that is only drawn in memory. Windows really reads the words in the drawing;
# the keys and clicks go to the drawing. The person's own WhatsApp is never opened or looked at.
#   powershell -ExecutionPolicy Bypass -File test_whatsapp.ps1
param([switch]$Show, [string]$Part)
$ErrorActionPreference = 'Stop'
if (-not $Part -and -not $Show) {   # both halves at the same time
    $jobs = foreach ($p in 'a', 'b') {
        $i = New-Object Diagnostics.ProcessStartInfo 'powershell.exe', "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Part $p"
        $i.UseShellExecute = $false; $i.RedirectStandardOutput = $true; $i.CreateNoWindow = $true
        $j = [Diagnostics.Process]::Start($i); [pscustomobject]@{ Process = $j; Text = $j.StandardOutput.ReadToEndAsync() }
    }
    $failed = 0
    foreach ($j in $jobs) { $j.Process.WaitForExit(); $j.Text.Result -split '\r?\n' | Where-Object { $_ -and $_ -ne 'all passed' }; if ($j.Process.ExitCode) { $failed++ } }
    if ($failed) { "$failed half failed"; exit 1 } else { 'all passed'; exit 0 }
}
. (Join-Path $PSScriptRoot '..\app\apps.ps1')
. (Join-Path $PSScriptRoot '..\app\whatsapp.ps1')
$script:bad = 0
function Check([string]$name, $ok, $detail = '') { if ($ok) { "ok    $name" } else { "FAIL  $name  $detail"; $script:bad++ } }
Initialize-ChatReader

$record = [pscustomobject]@{ Handle = 77; App = [pscustomobject]@{ id = 'whatsapp' } }
$SHARP = 1.0
function Reset([string[]]$Chats, [string]$Open = '', [switch]$Light) {
    $script:w = @{ Chats = $Chats; Open = $Open; Search = ''; In = 'box'; Draft = ''; Sent = @(); Front = 77; Light = [bool]$Light; Texts = @(); Wrong = ''; Changes = ''; Boxed = $true; Marked = $false; Late = 0; Slow = 0; Restless = $false; Looks = 0; Says = 'ok see you there then' }
}
function Get-Shown {
    $s = $script:w.Search.ToLowerInvariant()
    if ($s -and $script:w.Looks -lt $script:w.Late) { return @($script:w.Chats)[0..1] }   # not all results are there yet
    if ($s) { @($script:w.Chats | Where-Object { @($_.ToLowerInvariant() -split '[ (]+' | Where-Object { $_.StartsWith(($s -split ' ')[0]) }) -and $_.ToLowerInvariant().Contains($s) }) } else { $script:w.Chats }
}
function Open-App([string]$Id, [switch]$Reuse) { $script:opened = $Id; [pscustomobject]@{ Ok = $true; Message = 'WhatsApp is open.' } }
function Get-VaFront { [pscustomobject]@{ Record = $(if ($script:w.Front -eq 77) { $record }) } }
function Get-VaFrontHandle { $script:w.Front }
function Wait-VaFront($h, $s) { $script:w.Front -eq $h }
function Send-VaChecked($r, [string]$unit, [int]$vk, [bool]$ctrl) {
    $w = $script:w
    if ($w.Front -ne 77) { return 'Another window came to the front, so I stopped.' }
    $field = if ($w.In -eq 'search') { 'Search' } else { 'Draft' }
    if ($unit) { if ($w.Marked) { $w[$field] = ''; $w.Marked = $false }; $w[$field] += $unit }
    elseif ($ctrl -and $vk -eq 0x46) { $w.In = 'search' } elseif ($ctrl -and $vk -eq 0x41) { $w.Marked = $true }
    elseif ($w.In -eq 'nowhere') { }
    elseif ($vk -eq 0x08) { if ($w[$field]) { $w[$field] = $w[$field].Substring(0, $w[$field].Length - 1) } }
    elseif ($vk -eq 0x0D -and $w.In -eq 'box' -and $w.Draft) { $w.Sent += "$($w.Open): $($w.Draft)"; $w.Draft = '' }
    elseif ($ctrl -and $vk -eq 0x23) { }
    elseif ($vk -eq 0x1B) { $w.Search = ''; $w.In = 'box' }
    ''
}
$script:vaCharDelay = 0
function Invoke-ChatClick([long]$Handle, [int]$X, [int]$Y) {
    $w = $script:w
    if ($w.Front -ne 77) { return $false }
    if ($X -lt 690) { $i = [math]::Floor(($Y - $script:top) / 90); $all = @(Get-Shown); if ($i -ge 0 -and $i -lt $all.Count) { $w.Open = if ($w.Wrong) { $w.Wrong } else { $all[$i] }; $w.In = 'box' } }
    elseif ($Y -gt 900) { $w.In = 'box' }
    $true
}
# The window as WhatsApp draws it: icons, list with search box, chat with its name at the top and the box at the bottom.
function New-Drawing {
    $w = $script:w
    $b = New-Object Drawing.Bitmap 1938, 1038; $g = [Drawing.Graphics]::FromImage($b); $g.TextRenderingHint = 'ClearTypeGridFit'
    $c = { param($s) [Drawing.ColorTranslator]::FromHtml($s) }
    $back, $ink, $soft, $field = if ($w.Light) { '#FFFFFF', '#0A0A0A', '#636261', '#F6F5F4' } else { '#161717', '#FAFAFA', '#A5A5A5', '#2E2F2F' }
    $g.Clear((& $c $back))
    $f20 = New-Object Drawing.Font 'Segoe UI', 20, 'Regular', 'Pixel'; $f17 = New-Object Drawing.Font 'Segoe UI', 17, 'Regular', 'Pixel'; $f27 = New-Object Drawing.Font 'Segoe UI', 27, 'Bold', 'Pixel'
    $i = New-Object Drawing.SolidBrush (& $c $ink); $s = New-Object Drawing.SolidBrush (& $c $soft); $x = New-Object Drawing.SolidBrush (& $c $field); $green = New-Object Drawing.SolidBrush (& $c '#1DAA61')
    $g.DrawString('WhatsApp', $f27, $i, 100, 45)
    $g.FillRectangle($x, 100, 105, 560, 50); $g.DrawString($(if ($w.Search) { if ($w.Looks % 2) { '|,' } else { $w.Search } } else { 'Search or start a new chat' }), $f20, $(if ($w.Search) { $i } else { $s }), 160, 115)
    $g.DrawString('All', $f17, $s, 131, 175); $g.DrawString('Unread 107', $f17, $s, 195, 175); $g.DrawString('Favourites', $f17, $s, 325, 175)
    $script:top = 225; $y = 225
    if ($w.Search) { $g.DrawString('Chats', $f20, $green, 118, 220); $script:top = 265; $y = 265 }
    foreach ($n in @(Get-Shown)) { $g.FillEllipse($x, 112, $y + 12, 60, 60); $g.DrawString($n, $f20, $i, 190, $y + 14); $g.DrawString($w.Says, $f17, $s, 190, $y + 44); $g.DrawString('Yesterday', $f17, $s, 575, $y + 16); $y += 90 }
    if ($w.Search -and -not @(Get-Shown)) { $g.DrawString('No chats, contacts or messages found', $f20, $s, 200, 330) }
    if ($w.Search -and $w.Texts) { $g.DrawString('Messages', $f20, $green, 118, $y + 5); $y += 45; foreach ($t in $w.Texts) { $g.DrawString($t, $f20, $i, 190, $y + 14); $g.DrawString("I met $($w.Search) today", $f17, $s, 190, $y + 44); $y += 90 } }
    if ($w.Open) {
        $g.FillEllipse($x, 715, 40, 50, 50); $g.DrawString($w.Open, $f20, $i, 785, 42); $g.DrawString('online', $f17, $s, 785, 68)
        $k = 200; foreach ($t in 'Neha told me about it', 'are you coming tomorrow?', 'yes I think so') { $g.DrawString($t, $f20, $i, 800, $k); $k += 70 }
        $k = 560; foreach ($t in $w.Sent) { $g.DrawString(($t -replace '^.*?: '), $f20, $i, 1300, $k); $k += 60 }
        if ($w.Boxed) {
            $g.FillRectangle($x, 715, 955, 1180, 58)
            if ($w.Draft) { $g.DrawString($w.Draft, $f20, $i, (New-Object Drawing.RectangleF 830, 968, 980, 60)) } else { $g.DrawString('Type a message', $f20, $s, 830, 968) }
        } else { $g.DrawString('Only admins can send messages', $f20, $s, 1100, 970) }
    } else { $g.DrawString('Download WhatsApp for Windows', $f27, $i, 1050, 500) }
    $g.Dispose(); $b
}
function Get-ChatPage([long]$Handle) {
    if ($script:w.Slow) { Start-Sleep -Milliseconds $script:w.Slow }
    if ($script:w.Restless -and $script:w.Search) { $script:w.Chats = if ($script:w.Looks % 2) { 'Neha Sharma', 'Neha Gupta' } else { 'Neha Sharma', 'Rohit' } }
    $b = New-Drawing; if ($script:w.Search) { $script:w.Looks++ }
    if ($Show) { $b.Save("$env:TEMP\whatsapp-drawing.png") }
    try { [pscustomobject]@{ W = $b.Width; H = $b.Height; Lines = @(Read-ChatPicture $b) } } finally { $b.Dispose() }
}
$script:chatWait = 1.5; $script:chatResults = 1.5
$people = 'Neha Sharma', 'Rahul Verma', 'Mummy', 'College Group 2026', 'Ishaan', 'Aman (You)', 'Priya Office', 'Neha Gupta', 'Rohit'

# Two halves at the same time: this takes a while.
if ($Part -ne 'b') {
# The whole way, dark and light.
foreach ($light in $false, $true) {
    Reset $people 'Rohit' -Light:$light
    $c = Start-ChatMessage 'Rahul' 'I am late' $null
    Check "light=$light`: the right chat, the words in the box, nothing sent" ($c.Ok -and $c.Name -eq 'Rahul Verma' -and $w.Open -eq 'Rahul Verma' -and $w.Draft -eq 'I am late' -and -not $w.Sent) "$($c.Message) open=$($w.Open) draft=$($w.Draft)"
    $r = Send-ChatMessage $c
    Check "light=$light`: sent once after the yes" ($r.Ok -and ($w.Sent -join '|') -eq 'Rahul Verma: I am late' -and -not $w.Draft) "$($r.Message) $($w.Sent -join '|')"
}
Reset $people; $c = Start-ChatMessage 'Neha' 'hi' $null
Check 'two with this name: asks, opens none, writes nothing' (-not $c.Ok -and $c.Message -match 'Neha Sharma' -and $c.Message -match 'Neha Gupta' -and -not $w.Open -and -not $w.Draft) $c.Message
Reset $people; $c = Start-ChatMessage 'Neha Sharma' 'hi' $null
Check 'the whole name finds the one' ($c.Ok -and $w.Open -eq 'Neha Sharma') $c.Message
Reset ($people + 'Neha'); $c = Start-ChatMessage 'Neha' 'hi' $null
Check 'exactly this name comes before longer ones' ($c.Ok -and $w.Open -eq 'Neha') "$($c.Message) $($w.Open)"
Reset $people; $c = Start-ChatMessage 'mom' 'I reached' @('mummy', 'maa')
Check 'mom is saved as Mummy' ($c.Ok -and $w.Open -eq 'Mummy') $c.Message
Reset $people; $c = Start-ChatMessage 'Aman' 'note to me' $null
Check 'the own chat, with (You)' ($c.Ok -and $w.Open -eq 'Aman (You)') $c.Message
Reset $people 'Rohit'; $c = Start-ChatMessage 'Sandeep' 'hi' $null
Check 'nobody with this name: nothing written' (-not $c.Ok -and $c.Message -match 'no chat called Sandeep' -and -not $w.Draft -and $w.Open -eq 'Rohit') $c.Message
Reset $people; $w.Texts = 'College Group 2026', 'Rohit'; $c = Start-ChatMessage 'Rahul' 'hi' $null
Check 'messages that hold the name are no chats' ($c.Ok -and $w.Open -eq 'Rahul Verma') $c.Message
Reset $people; $w.Wrong = 'Rohit'; $c = Start-ChatMessage 'Rahul' 'hi' $null
Check 'another chat opened: nothing written' (-not $c.Ok -and -not $w.Draft -and -not $w.Sent) $c.Message
Reset $people; $w.Boxed = $false; $c = Start-ChatMessage 'College Group' 'hi' $null
Check 'a group where only admins write' (-not $c.Ok -and -not $w.Draft) $c.Message
Reset $people; $w.Draft = 'half a message'; $c = Start-ChatMessage 'Ishaan' 'hi' $null
Check 'something is already written there: it stays' (-not $c.Ok -and $w.Draft -eq 'half a message') "$($c.Message) $($w.Draft)"
Reset $people; $c = Start-ChatMessage 'Rohit' '' $null
Check 'only the chat' ($c.Ok -and -not $c.Text -and $w.Open -eq 'Rohit' -and -not $w.Draft) $c.Message

# Names that are nearly the same.
$near = 'Ankita', 'Ankit Sharma', 'Rohit', 'Mummy'
Reset $near; $c = Start-ChatMessage 'Ankit' 'hi' $null
Check 'Ankita and Ankit Sharma for "Ankit": asks' (-not $c.Ok -and $c.Message -match 'Ankita' -and -not $w.Open -and -not $w.Draft) $c.Message
Reset ($near + 'Ankit'); $c = Start-ChatMessage 'Ankit' 'hi' $null
Check 'Ankit is there too: that one' ($c.Ok -and $w.Open -ceq 'Ankit' -and $c.Name -ceq 'Ankit') "$($c.Message) $($w.Open)"
Reset ($near + 'Ankit'); $w.Wrong = 'Ankita'; $c = Start-ChatMessage 'Ankit' 'hi' $null
Check 'Ankita opened instead of Ankit: nothing written' (-not $c.Ok -and -not $w.Draft) $c.Message
Reset $people; $c = Start-ChatMessage 'Ishaan' 'hi' $null; $w.Open = 'Ishan'; $r = Send-ChatMessage $c
Check 'Ishan is open instead of Ishaan after the question: not sent' ($c.Ok -and -not $r.Ok -and -not $w.Sent) $r.Message
# The chat with yourself, and only that one.
$mine = 'Aman Rao', 'Aman Rao (You)', 'Rohit', 'Mummy', 'Ishaan'
Reset $mine; $c = Start-ChatMessage 'Aman' 'buy milk' $null -Self
Check 'myself: the chat with (You)' ($c.Ok -and $w.Open -ceq 'Aman Rao (You)' -and $w.Draft -eq 'buy milk') "$($c.Message) $($w.Open)"
Reset ('Aman Rao', 'Rohit', 'Mummy', 'Ishaan', 'Neha Gupta'); $c = Start-ChatMessage 'Aman' 'buy milk' $null -Self
Check 'myself, but no chat has (You): nothing opened' (-not $c.Ok -and -not $w.Open -and -not $w.Draft) $c.Message
Reset $mine; $w.Wrong = 'Aman Rao'; $c = Start-ChatMessage 'Aman' 'buy milk' $null -Self
Check 'myself, but the open chat is another Aman: nothing written' (-not $c.Ok -and -not $w.Draft) $c.Message
}
if ($Part -ne 'a') {
# What the list shows meanwhile.
Reset (@('Neha Sharma', 'Rahul Verma') + 'Neha Gupta'); $w.Late = 1; $c = Start-ChatMessage 'Neha' 'hi' $null
Check 'the second Neha comes later: asks' (-not $c.Ok -and $c.Message -match 'Gupta' -and -not $w.Draft) $c.Message
foreach ($t in 'Use this code to Log in', 'scan the QR code', 'Linked with your bank') { Reset $people; $w.Says = $t; $c = Start-ChatMessage 'Rahul' 'hi' $null; Check "a chat that says '$t' stops nothing" $c.Ok $c.Message }
Check 'the reason for the log has no name' ((& { Reset $people; Start-ChatMessage 'Sandeep' 'hi' $null }).Log -eq 'no chat with this name')

Reset $people; $w.Slow = 1500; $c = Start-ChatMessage 'Rahul' '' $null
Check 'a busy laptop, where every look takes long' ($c.Ok -and $w.Open -eq 'Rahul Verma') $c.Message
Reset $people; $w.Restless = $true; $c = Start-ChatMessage 'Neha' 'hi' $null
Check 'a list that does not come to rest: nothing opened, and he says why' (-not $c.Ok -and $c.Log -eq 'the results kept changing' -and -not $w.Open -and -not $w.Draft) "$($c.Message) $($w.Open)"

# Between the question and the answer.
Reset $people; $c = Start-ChatMessage 'Rohit' 'see you at five' $null; $w.In = 'nowhere'; $r = Send-ChatMessage $c
Check 'the box lost the keyboard: it is clicked again, then sent' ($r.Ok -and $w.Sent.Count -eq 1) $r.Message
Reset $people; $c = Start-ChatMessage 'Rohit' 'see you at five' $null; $w.In = 'nowhere'; $r = Clear-ChatMessage $c
Check 'also before the words are taken away' ($r.Ok -and -not $w.Draft) "$($r.Message) $($w.Draft)"
Reset $people; $c = Start-ChatMessage 'Rohit' 'see you at five' $null; $w.Open = 'Ishaan'; $r = Send-ChatMessage $c
Check 'another chat was opened meanwhile: not sent' (-not $r.Ok -and -not $w.Sent) $r.Message
Reset $people; $c = Start-ChatMessage 'Rohit' 'see you at five' $null; $w.Draft = 'something else entirely'; $r = Send-ChatMessage $c
Check 'other words in the box: not sent' (-not $r.Ok -and -not $w.Sent) $r.Message
Reset $people; $c = Start-ChatMessage 'Rohit' 'see you at five' $null; $w.Front = 5; $r = Send-ChatMessage $c
Check 'another window in front: not sent' (-not $r.Ok -and -not $w.Sent) $r.Message
Reset $people; $c = Start-ChatMessage 'Rohit' 'see you at five' $null; $r = Clear-ChatMessage $c
Check 'after a no the words are gone' ($r.Ok -and -not $w.Draft -and -not $w.Sent) "$($r.Message) $($w.Draft)"
Reset $people; $c = Start-ChatMessage 'Rohit' "$([char]0x092E)$([char]0x0948)$([char]0x0902) $([char]0x0906) $([char]0x0930)$([char]0x0939)$([char]0x093E)" $null; $r = Send-ChatMessage $c
Check 'Hindi letters' ($c.Ok -and $r.Ok -and $w.Sent.Count -eq 1) "$($c.Message) $($r.Message)"
Reset $people; $c = Start-ChatMessage 'Rohit' 'I will be there in ten minutes because the train is late, please order something for me and keep a seat free, thank you so much' $null; $r = if ($c.Ok) { Send-ChatMessage $c }
Check 'a long message' ($r.Ok -and $w.Sent.Count -eq 1) "$($c.Message) $($r.Message)"

# Names.
foreach ($t in @('Neha', 'Neha Sharma', 3), @('Neha Sharma', 'Neha Sharma', 4), @('Ishan', 'Ishaan', 2), @('Ankit', 'Ankita', 2), @('Ankit', 'Ankita Rao', 1), @('Ankit', 'Ankit Rao', 3), @('Ali', 'AIi', 4), @('Aman', 'Aman (You)', 4), @('Rahul', 'Rahul Verma', 3), @('Neha', 'Sneha', 0), @('Ram', 'Raj', 0), @('Rohit', 'Mohit', 0), @('Sharma', 'Neha Sharma', 3), @('Neha Gupta', 'Neha Sharma', 0), @('', 'Neha', 0)) {
    Check "'$($t[0])' and '$($t[1])'" ((Compare-ChatName $t[0] $t[1]) -eq $t[2]) (Compare-ChatName $t[0] $t[1])
}
foreach ($t in @('Type a message', $true), @('|Type a message', $true), @('I ype a message', $true), @('lype a message', $true), @('please type a message to me', $false), @('hi', $false)) {
    Check "empty box: '$($t[0])'" ([bool](Get-ChatBox ([pscustomobject]@{ W = 1900; H = 1000; Lines = @([pscustomobject]@{ X = 700; Y = 950; R = 830; B = 965; Text = $t[0] }) })) -eq $t[1])
}
Check 'one line, no smiley list' ((Get-ChatText "a`nb at:five 10:30") -eq 'a b at: five 10:30') (Get-ChatText "a`nb at:five 10:30")
}
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
