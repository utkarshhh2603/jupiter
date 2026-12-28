# WhatsApp messages in the desktop app, without a browser and without the AI. Loaded by assistant.ps1. Keep this file ASCII.
# The app shows other programs none of its chats. So Jupiter takes a picture of WhatsApp's own window, and Windows itself reads
# the words in it: on this computer, in memory only. Nothing of it is saved, logged or sent anywhere.
# A message is written only when the name at the top of the chat is the one that was looked for, and sent only after a yes.

$script:chatWait = 6.0        # seconds to wait for a page or the results
$script:chatResults = 4.0     # and for the results of a search
$script:chatReader = $null

function Initialize-ChatReader {
    if ($script:chatReader) { return }
    Add-Type -AssemblyName System.Drawing, System.Runtime.WindowsRuntime
    [void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
    [void][Windows.Graphics.Imaging.SoftwareBitmap, Windows.Foundation, ContentType = WindowsRuntime]
    [void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
    [void][Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
    if (-not ('ChatWindow.Native' -as [type])) {
        Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System; using System.Drawing; using System.Runtime.InteropServices;
namespace ChatWindow {
    public static class Native {
        [StructLayout(LayoutKind.Sequential)] struct Rect { public int L, T, R, B; }
        [StructLayout(LayoutKind.Sequential)] struct Pt { public int X, Y; }
        [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out Rect r);
        [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
        [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr c);
        [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
        [DllImport("user32.dll")] static extern bool GetCursorPos(out Pt p);
        [DllImport("user32.dll")] static extern void mouse_event(uint f, uint x, uint y, uint d, UIntPtr e);
        [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Pt p);
        [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint f);
        // The window's own picture, also when something lies on top of it. Never another window.
        public static Bitmap Picture(IntPtr h) {
            IntPtr old = SetThreadDpiAwarenessContext(new IntPtr(-4));
            try {
                Rect r; if (!GetWindowRect(h, out r) || r.R - r.L < 200 || r.B - r.T < 200) return null;
                var b = new Bitmap(r.R - r.L, r.B - r.T);
                using (var g = Graphics.FromImage(b)) { IntPtr dc = g.GetHdc(); bool ok = PrintWindow(h, dc, 2); g.ReleaseHdc(dc); if (!ok) { b.Dispose(); return null; } }
                return b;
            } finally { if (old != IntPtr.Zero) SetThreadDpiAwarenessContext(old); }
        }
        // One click on a place of this window, only while it is in front and nothing covers that place.
        public static bool Click(IntPtr h, int x, int y) {
            IntPtr old = SetThreadDpiAwarenessContext(new IntPtr(-4));
            try {
                Rect r; Pt was, at; if (GetForegroundWindow() != h || !GetWindowRect(h, out r)) return false;
                at.X = r.L + x; at.Y = r.T + y;
                if (x < 0 || y < 0 || at.X >= r.R || at.Y >= r.B || GetAncestor(WindowFromPoint(at), 2) != h) return false;
                GetCursorPos(out was); SetCursorPos(at.X, at.Y); System.Threading.Thread.Sleep(40);
                mouse_event(2, 0, 0, 0, UIntPtr.Zero); mouse_event(4, 0, 0, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(40);
                SetCursorPos(was.X, was.Y); return true;
            } finally { if (old != IntPtr.Zero) SetThreadDpiAwarenessContext(old); }
        }
    }
}
'@
    }
    $script:chatTask = [WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
    foreach ($tag in 'en-US', 'en-GB', 'en-IN') { if (-not $script:chatReader) { $script:chatReader = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage((New-Object Windows.Globalization.Language $tag)) } }
    if (-not $script:chatReader) { throw 'Windows cannot read English text on this laptop. Add English in the settings of Windows, under Language' }
}
function Wait-ChatTask($Operation, $Type) {
    $t = $script:chatTask.MakeGenericMethod($Type).Invoke($null, @($Operation))
    if (-not $t.Wait(8000)) { throw 'reading the window took too long' }
    $t.Result
}
# The words in a picture with their places.
function Read-ChatPicture($Picture) {
    $m = New-Object IO.MemoryStream
    $Picture.Save($m, [Drawing.Imaging.ImageFormat]::Bmp); $m.Position = 0
    $d = Wait-ChatTask ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync([IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($m))) ([Windows.Graphics.Imaging.BitmapDecoder])
    $s = Wait-ChatTask ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    foreach ($l in (Wait-ChatTask ($script:chatReader.RecognizeAsync($s)) ([Windows.Media.Ocr.OcrResult])).Lines) {
        $x = 1e9; $y = 1e9; $r = 0; $b = 0
        foreach ($w in $l.Words) { $q = $w.BoundingRect; $x = [math]::Min($x, $q.X); $y = [math]::Min($y, $q.Y); $r = [math]::Max($r, $q.X + $q.Width); $b = [math]::Max($b, $q.Y + $q.Height) }
        [pscustomobject]@{ X = [int]$x; Y = [int]$y; R = [int]$r; B = [int]$b; Text = [string]$l.Text }
    }
}
function Get-ChatPage([long]$Handle) {
    Initialize-ChatReader
    $p = [ChatWindow.Native]::Picture([IntPtr]$Handle)
    if (-not $p) { return [pscustomobject]@{ W = 0; H = 0; Lines = @() } }
    try { [pscustomobject]@{ W = $p.Width; H = $p.Height; Lines = @(Read-ChatPicture $p) } } finally { $p.Dispose() }
}
function Invoke-ChatClick([long]$Handle, [int]$X, [int]$Y) { [ChatWindow.Native]::Click([IntPtr]$Handle, $X, $Y) }

# ---- What is where ----

function Get-ChatWords([string]$Name) {   # "Neha Sharma (You)" -> neha, sharma. Letters that look alike in a picture count as the same: l, I, 1 and O, 0
    @((($Name -replace '\((?:You|Vou|Yau)\)', '').Normalize([Text.NormalizationForm]::FormD) -replace '\p{Mn}', '').ToLowerInvariant() -replace '[i1|]', 'l' -replace '0', 'o' -split '[^\p{L}\p{Nd}]+' | Where-Object { $_ })
}
function Test-ChatNear([string]$A, [string]$B) {   # one letter more, less or different in a longer word: Ishan, Ishaan
    if ($A -ceq $B) { return $true }
    if ([math]::Min($A.Length, $B.Length) -lt 4 -or [math]::Abs($A.Length - $B.Length) -gt 1 -or $A[0] -ne $B[0]) { return $false }
    $i = 0; while ($i -lt $A.Length -and $i -lt $B.Length -and $A[$i] -ceq $B[$i]) { $i++ }
    $a1 = $A.Substring($i); $b1 = $B.Substring($i)
    if ($a1.Length -eq $b1.Length) { return $a1.Substring(1) -ceq $b1.Substring(1) }
    if ($a1.Length -gt $b1.Length) { $a1.Substring(1) -ceq $b1 } else { $a1 -ceq $b1.Substring(1) }
}
# 4: exactly this name. 3: these words and more ("Neha" for Neha Sharma). 2 and 1: the same, but a word is only nearly right. 0: another one.
function Compare-ChatName([string]$Said, [string]$Shown) {
    $a = @(Get-ChatWords $Said); $b = @(Get-ChatWords $Shown)
    if (-not $a -or -not $b) { return 0 }
    foreach ($near in $false, $true) {
        $k = 0; $all = $true
        foreach ($w in $a) {
            while ($k -lt $b.Count -and -not $(if ($near) { Test-ChatNear $w $b[$k] } else { $w -ceq $b[$k] })) { $k++ }
            if ($k -ge $b.Count) { $all = $false; break }; $k++
        }
        if ($all) { return $(if ($a.Count -eq $b.Count) { 4 } else { 3 }) - $(if ($near) { 2 } else { 0 }) }
    }
    0
}
# The names in the list under the search box: first lines of the rows, in one column. Not the lines under "Messages": those are texts that hold the word.
function Get-ChatNames($Page, [string]$Said) {
    # The list begins under the row "All, Unread, Favourites". The words in the search box are no good sign: its blinking cursor often spoils them.
    $upper = @($Page.Lines | Where-Object { $_.Y -lt $Page.H * 0.3 -and $_.X -lt $Page.W * 0.4 } | Sort-Object Y)
    $box = $upper | Where-Object { $_.Text -match '^\W*(Unread|Favou?rites)\b' } | Select-Object -First 1
    if (-not $box) { $box = $upper | Where-Object { Compare-ChatName $Said $_.Text } | Select-Object -First 1 }
    if (-not $box) { return }
    $under = @($Page.Lines | Where-Object { $_.Y -gt $box.B -and $_.X -lt $Page.W * 0.4 } | Sort-Object Y)
    $end = $under | Where-Object { $_.Text -match '^(Messages|Photos|Links|Docs|Audio|Videos)$' } | Select-Object -First 1
    if ($end) { $under = @($under | Where-Object { $_.Y -lt $end.Y }) }
    $column = $under | Group-Object { [math]::Round($_.X / 12) } | Sort-Object { ($_.Group | Where-Object { Compare-ChatName $Said $_.Text } | Measure-Object).Count }, Count -Descending | Select-Object -First 1
    if (-not $column) { return }
    $x = ($column.Group | Measure-Object X -Minimum).Minimum
    $rows = @($under | Where-Object { [math]::Abs($_.X - $x) -le 14 })
    $gaps = @(for ($i = 1; $i -lt $rows.Count; $i++) { $rows[$i].Y - $rows[$i - 1].Y } ) | Where-Object { $_ -gt 8 } | Sort-Object
    $small = if ($gaps) { @($gaps)[0] } else { 0 }
    for ($i = 0; $i -lt $rows.Count; $i++) {
        if ($i -and $small -and $rows[$i].Y - $rows[$i - 1].Y -le $small * 1.4) { continue }   # the second line of a row
        $rows[$i]
    }
}
# The one chat that is meant. An exact name wins. Otherwise only one may fit at all: "Ankit" with Ankita and Ankit Sharma is a question.
$script:chatYou = '\((?:You|Vou|Yau)\)'   # so WhatsApp marks the chat with yourself
function Select-Chat($Page, [string]$Said, [switch]$Self) {
    $fits = @(Get-ChatNames $Page $Said | ForEach-Object { $n = Compare-ChatName $Said $_.Text; if ($n -and (-not $Self -or $_.Text -match $script:chatYou)) { [pscustomobject]@{ Line = $_; Fit = $n } } })
    $exact = @($fits | Where-Object { $_.Fit -eq 4 })
    $one = if ($exact.Count -eq 1) { $exact[0].Line } elseif ($fits.Count -eq 1) { $fits[0].Line }
    [pscustomobject]@{ Line = $one; Many = @(if (-not $one) { $fits | ForEach-Object { $_.Line.Text } }); All = @($fits | ForEach-Object { (Get-ChatWords $_.Line.Text) -join ' ' }) -join '|' }
}
# The results come in bit by bit, so the same names must be there twice in a row.
function Wait-ChatResults([long]$Handle, [string]$Said, [switch]$Self) {
    $end = (Get-Date).AddSeconds($script:chatResults); $before = $null; $looks = 0; $seen = $false
    do {
        $now = Select-Chat (Get-ChatPage $Handle) $Said -Self:$Self; $looks++
        if ($now.All -and $now.All -ceq $before) { return $now }
        if ($now.All) { $seen = $true }
        $before = $now.All; Start-Sleep -Milliseconds 350
    } while ((Get-Date) -lt $end -or $looks -lt 4)   # on a busy laptop one look can take a second
    if ($seen) { [pscustomobject]@{ Line = $null; Many = @(); All = '' } }
}
# The name at the top of the open chat, when it is exactly this one. A long name can be cut off in the list ("College Group of ...").
function Get-ChatTitle($Page, [string]$Name, [int]$RightOf) {
    $want = -join (Get-ChatWords $Name); $cut = $Name -match '(\.\.+|\u2026)\s*$'
    if (-not $want) { return }
    $Page.Lines | Where-Object { $_.Y -lt $Page.H * 0.16 -and $_.X -gt $RightOf } | Sort-Object Y | Where-Object { $t = -join (Get-ChatWords $_.Text); $t -ceq $want -or ($cut -and $t.StartsWith($want, [StringComparison]::Ordinal)) } | Select-Object -First 1 | ForEach-Object { $_.Text }
}
function Test-ChatOpen($Page, [string]$Name, [int]$RightOf) { [bool](Get-ChatTitle $Page $Name $RightOf) }
# The empty message box at the bottom. Its blinking cursor can hide the first letter.
function Get-ChatBox($Page) { $Page.Lines | Where-Object { $_.Y -gt $Page.H * 0.75 -and $_.Text -match '^\W*\w{0,2} ?\w?ype a mess?age\W*$' } | Sort-Object Y -Descending | Select-Object -First 1 }
# Whether the beginning of the text stands in the lower part. Other letters than English ones cannot be read, so then only the empty box is looked for.
function Test-ChatWritten($Page, [string]$Text) {
    if (Get-ChatBox $Page) { return $false }
    if ($Text -match '[^\x00-\x7F]') { return $true }
    $flat = { param($t) $t.ToLowerInvariant() -replace '[^a-z0-9]', '' -replace '[il1]', 'l' -replace '0', 'o' }
    $want = & $flat $Text; if (-not $want) { return $true }
    $have = & $flat (-join ($Page.Lines | Where-Object { $_.Y -gt $Page.H * 0.6 } | Sort-Object Y, X | ForEach-Object { $_.Text }))
    $part = $want.Substring(0, [math]::Min(6, $want.Length))
    $have.Contains($part) -or $have.Contains($want.Substring([math]::Max(0, $want.Length - 6)))
}

# ---- Doing it ----

function Send-ChatKeys($Record, [string]$Text, [int]$Key, [bool]$Ctrl) {   # returns the reason when it did not work
    if ($Key) { return Send-VaChecked $Record '' $Key $Ctrl }
    foreach ($u in Split-VaText $Text) { $why = Send-VaChecked $Record $u 0 $false; if ($why) { return $why }; Start-Sleep -Milliseconds $script:vaCharDelay }
    ''
}
function Wait-ChatPage([long]$Handle, [scriptblock]$Until, [double]$Seconds = $script:chatWait) {
    $end = (Get-Date).AddSeconds($Seconds)
    do { $p = Get-ChatPage $Handle; if (& $Until $p) { return $p }; Start-Sleep -Milliseconds 250 } while ((Get-Date) -lt $end)
    $null
}
# Finds and opens one chat in the app. Name holds how WhatsApp writes it.
function Open-Chat([string]$To, $Also, [switch]$Self) {   # -Self: only the chat with yourself
    $no = { param($why, $log) [pscustomobject]@{ Ok = $false; Message = $why; Log = $log; Name = ''; Record = $null; Right = 0 } }   # Log: the reason without names
    $opened = @(Open-App -Id 'whatsapp' -Reuse)
    if (-not $opened -or -not $opened[-1].Ok) { return & $no $(if ($opened) { $opened[-1].Message } else { 'WhatsApp did not open.' }) 'it did not open' }
    $record = (Get-VaFront).Record
    if (-not $record -or $record.App.id -ne 'whatsapp') { return & $no 'WhatsApp is not in front. Click on it and ask again.' 'not in front' }
    $h = $record.Handle
    $page = Wait-ChatPage $h { param($p) $p.Lines.Count -ge 5 } 12
    if (-not $page) { return & $no 'WhatsApp shows nothing I can read yet. Please ask again in a moment.' 'nothing to read' }
    # Only when the usual page is missing: a message in the list can have such words too.
    if (-not ($page.Lines | Where-Object { $_.Text -match '^\W*(Search|Ask Meta AI|Unread|Favou?rites)\b' }) -and ($page.Lines | Where-Object { $_.Text -match 'QR code|Link(ed)? (a|with) |Log in|Get started' })) { return & $no 'WhatsApp is not connected with your phone yet. Please do that in the app first.' 'not connected with the phone' }
    foreach ($name in @($To) + @($Also | Where-Object { $_ })) {
        foreach ($k in @(@(0x46, $true), @(0x41, $true))) { $why = Send-ChatKeys $record '' $k[0] $k[1]; if ($why) { return & $no $why 'stopped while looking for the chat' }; Start-Sleep -Milliseconds 250 }   # Ctrl+F: the search box, Ctrl+A: over what is in it
        $why = Send-ChatKeys $record $name; if ($why) { return & $no $why 'stopped while looking for the chat' }
        Start-Sleep -Milliseconds 700
        $found = Wait-ChatResults $h $name -Self:$Self
        if (-not $found) { continue }
        if (-not $found.Line -and -not $found.Many) { return & $no 'The list in WhatsApp kept changing, so I opened nothing. Please ask again.' 'the results kept changing' }
        if (-not $found.Line) {
            return & $no "More than one chat fits: $((@($found.Many | Select-Object -Unique -First 4)) -join ', '). Say the whole name, or open the chat yourself and say `"Jupiter, write`" and the words." 'more than one chat fits'
        }
        $shown = $found.Line.Text
        if (-not (Invoke-ChatClick $h ([int](($found.Line.X + $found.Line.R) / 2)) ([int](($found.Line.Y + $found.Line.B) / 2)))) { return & $no 'I could not click on that chat: another window is over it.' 'something covers the chat' }
        $right = $found.Line.X + 60
        $page = Wait-ChatPage $h { param($p) Test-ChatOpen $p $shown $right }
        if (-not $page) { return & $no 'I could not make sure that the right chat is open, so I wrote nothing.' 'the name at the top is not the one in the list' }
        if ($Self -and (Get-ChatTitle $page $shown $right) -notmatch $script:chatYou) { return & $no 'I could not make sure that this is your own chat, so I wrote nothing.' 'the open chat is not marked as your own' }
        return [pscustomobject]@{ Ok = $true; Message = ''; Log = ''; Name = (Get-ChatTitle $page $shown $right); Box = $null; Record = $record; Right = $right }
    }
    [void](Send-ChatKeys $record '' 0x1B $false)
    if ($Self) { return & $no "I found no chat with yourself under the name $To in WhatsApp." 'no own chat with this name' }
    & $no "I found no chat called $To in WhatsApp." 'no chat with this name'
}
# Writes the text into the open chat, which must have an empty box.
function Write-Chat($Chat, [string]$Text) {
    $h = $Chat.Record.Handle
    $page = Wait-ChatPage $h { param($p) (Test-ChatOpen $p $Chat.Name $Chat.Right) -and (Get-ChatBox $p) } 3
    if (-not $page) { return 'There is no empty box to write in: something is already written there, or this chat allows no messages.' }
    $box = Get-ChatBox $page
    $Chat.Box = @([int](($box.X + $box.R) / 2), [int]($page.H - ($box.Y + $box.B) / 2))   # from the left, and from the bottom
    if (-not (Invoke-ChatClick $h $Chat.Box[0] ($page.H - $Chat.Box[1]))) { return 'I could not click into the message box: another window is over it.' }
    Start-Sleep -Milliseconds 200
    $why = Send-ChatKeys $Chat.Record $Text
    if ($why) { return $why }
    if (-not (Wait-ChatPage $h { param($p) (Test-ChatOpen $p $Chat.Name $Chat.Right) -and (Test-ChatWritten $p $Text) } 3)) { return 'I am not sure that the words are in the right place, so please look at it yourself. Nothing was sent.' }
    ''
}
# Into the box once more, at the end of the words: after the question another place can have the keyboard.
function Set-ChatBox($Chat, $Page) {
    if (-not (Invoke-ChatClick $Chat.Record.Handle $Chat.Box[0] ($Page.H - $Chat.Box[1]))) { return $false }
    Start-Sleep -Milliseconds 120
    -not (Send-ChatKeys $Chat.Record '' 0x23 $true)   # Ctrl+End
}
# One line, and no ":x": that opens WhatsApp's list of smileys, and Enter would choose one of them.
function Get-ChatText([string]$Text) { ((Get-VaPlainText $Text) -replace '\s*\n\s*', ' ' -replace ':(?=[A-Za-z])', ': ').Trim() }

# "Tell Neha that I am late": up to the question. Returns the chat that waits for a yes, or $null.
function Start-ChatMessage([string]$To, [string]$Text, $Also, [switch]$Self) {
    if ($script:AssistantDryRun) { return [pscustomobject]@{ Would = "Would $(if ($Text) { "write '$Text' to" } else { 'open the chat with' }) $To in the WhatsApp app." } }
    $chat = Open-Chat $To $Also -Self:$Self
    if (-not $chat.Ok) { return $chat }
    $chat | Add-Member Text (Get-ChatText $Text)
    if ($chat.Text -and ($why = Write-Chat $chat $chat.Text)) { $chat.Ok = $false; $chat.Message = $why; $chat.Log = 'the words could not be written' }
    $chat
}
# After the yes. Everything is looked at once more: the window, the name at the top, the words in the box.
function Send-ChatMessage($Chat) {
    $h = $Chat.Record.Handle
    if (-not (Wait-VaFront $h 3)) { return New-VaResult $false 'WhatsApp did not come to the front, so I sent nothing.' }
    $page = Get-ChatPage $h
    if (-not (Test-ChatOpen $page $Chat.Name $Chat.Right)) { return New-VaResult $false "Another chat is open now, so I sent nothing. The words are still in the chat with $($Chat.Name)." }
    if (-not (Test-ChatWritten $page $Chat.Text)) { return New-VaResult $false 'The words in the box have changed, so I sent nothing.' }
    if (-not (Set-ChatBox $Chat $page)) { return New-VaResult $false 'Something covers the message box, so I sent nothing.' }
    $why = Send-ChatKeys $Chat.Record '' 0x0D $false
    if ($why) { return New-VaResult $false $why }
    if (-not (Wait-ChatPage $h { param($p) Get-ChatBox $p } 4)) { return New-VaResult $false 'I pressed Enter, but I cannot see that it was sent. Please look at the chat.' }
    New-VaResult $true "Sent to $($Chat.Name)."
}
# After a no: takes the words away again. The box was empty before.
function Clear-ChatMessage($Chat) {
    $h = $Chat.Record.Handle
    if ((Get-VaFrontHandle) -ne $h) { return New-VaResult $false "Nothing was sent. The words are still in the box in WhatsApp." }
    $page = Get-ChatPage $h
    if (-not (Test-ChatOpen $page $Chat.Name $Chat.Right) -or -not (Test-ChatWritten $page $Chat.Text)) { return New-VaResult $false 'Nothing was sent. The words may still be in the box in WhatsApp.' }
    if (-not (Set-ChatBox $Chat $page)) { return New-VaResult $false 'Nothing was sent. The words are still in the box in WhatsApp.' }
    foreach ($u in Split-VaText $Chat.Text) { if (Send-ChatKeys $Chat.Record '' 0x08 $false) { return New-VaResult $false 'Nothing was sent. Some words are still in the box in WhatsApp.' } }
    if (-not (Wait-ChatPage $h { param($p) Get-ChatBox $p } 2)) { return New-VaResult $false 'Nothing was sent. Please look at the box in WhatsApp: some words may still be there.' }
    New-VaResult $true 'Nothing was sent, and the words are gone again.'
}
