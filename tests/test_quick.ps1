# Tests for quick.ps1: pages, windows, the laptop and the camera. Everything is made up: no window is moved, no key is sent, the
# brightness stays, and the camera is never opened.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\apps.ps1')
. (Join-Path $PSScriptRoot '..\app\quick.ps1')
[VoiceApps.Native]::Blocked = $true
$script:bad = 0
$did = New-Object System.Collections.ArrayList
function Did($what) { [void]$did.Add("$what") }
function Check([string]$Name, $Got, $Want) { if ("$Got" -ceq "$Want") { "ok    $Name" } else { "FAIL  $Name`n      got:  $Got`n      want: $Want"; $script:bad++ } }
# What it did, and what it says.
function Try-It([scriptblock]$Do) { $did.Clear(); $r = & $Do; "$($did -join ',')|$(if (-not $r.Ok) { 'NO ' })$($r.Message)" }

Check 'the pages of YouTube have fixed, safe addresses' ((Get-VaApp 'youtube').launch.pages.PSObject.Properties | Where-Object { $_.Value -notmatch '^https://www\.youtube\.com/[\w/?=]*$' } | Measure-Object).Count 0

# ---- A pretend desktop ----
function W($handle, $title, $process = 'brave.exe', $class = 'Chrome_WidgetWin_1') { [pscustomobject]@{ Handle = $handle; Title = $title; ProcessName = $process; Class = $class; AppProcessId = 0; ProcessId = 0 } }
$script:all = @{}; $script:order = @(); $script:front = 0; $script:small = @{}; $script:deaf = $false
function Desk($windows, $front) { $script:all = @{}; $script:order = @($windows | ForEach-Object { $_.Handle }); foreach ($w in $windows) { $script:all[[long]$w.Handle] = $w }; $script:front = $front; $script:small = @{} }
function Get-VaWindow([long]$Handle) { $script:all[$Handle] }
function Get-VaTopWindows { $script:order }
function Get-VaFrontHandle { $script:front }
function Get-VaTitle([long]$Handle) { $script:all[$Handle].Title }
function Get-VaOwner { 0 }
function Get-VaCommandLine { '' }
function Wait-VaFront([long]$Handle) { if ($script:front -ne $Handle) { Did "front $Handle" }; $script:front = $Handle; $true }
function Wait-VaModifier { $true }
function Test-VaFullScreen { $false }
function Test-VaMinimized([long]$Handle) { [bool]$script:small[$Handle] }
function Set-VaShow([long]$Handle, [int]$How) { Did "show $Handle $How"; if (-not $script:deaf) { $script:small[$Handle] = $How -eq 6 } }
function Set-VaDesktop([bool]$Show) { Did "desktop $Show" }
function Send-VaKey([int]$Vk, [bool]$Ctrl) { Did ("key {0:X2}{1}" -f $Vk, $(if ($Ctrl) { ' ctrl' })) }
function Send-VaShiftKey([int]$Vk) { Did ("key {0:X2} ctrl shift" -f $Vk) }
function Send-VaUpperKey([int]$Vk) { Did $(if ($Vk -eq 0xBE) { '>' } elseif ($Vk -eq 0xBC) { '<' } else { "shift $Vk" }) }
function Send-VaChar { Did 'LETTER' }
function Send-VaAppCommand([long]$Handle, [int]$Command) { Did "command $Command to $Handle" }
function Get-VaFocus { [pscustomobject]@{ Type = $script:focus } }
function Get-VaScroll([long]$Handle) { $script:scroll }
function Set-VaScroll($Scroll, [double]$Percent) { Did "scroll $([math]::Round($Percent, 1))" }
$script:buttons = @()   # Name, Enabled, On, and what pressing it does
function B($name, $press = { }, $on = $false, $enabled = $true) { [pscustomobject]@{ Name = $name; Enabled = $enabled; On = $on; Press = $press } }
function Find-VaButton([long]$Handle, [string]$Pattern, [double]$Seconds) { $script:buttons | Where-Object { $_.Name -match $Pattern } | Select-Object -First 1 }
function Invoke-VaButton($Button) { Did "press $($Button.Name)"; & $Button.Press; $true }
function Get-VaTabs { $script:tabs }
function Invoke-VaElement($Item) { Did "tab $($Item.Name)"; $true }
$brave = W 1 'Some page - Brave'; $tube = W 2 'A video - YouTube - Brave'; $spot = W 3 'Spotify Premium' 'Spotify.exe'
$console = W 9 'Jupiter' 'WindowsTerminal.exe' 'CASCADIA'; $bank = W 8 'Vault' (Get-VaData).blocked[0].windows[0]; $script:focus = 'Document'

$script:scroll = [pscustomobject]@{ Percent = 50; View = 5 }
Desk @($brave) 1
Check 'scroll down: nearly one screen' (Try-It { Invoke-Page 'down' }) 'scroll 54.5|Scrolled down.'
Check 'a little' (Try-It { Invoke-Page 'down' 0 }) 'scroll 51.8|Scrolled down.'
Check 'three screens up' (Try-It { Invoke-Page 'up' 3 }) 'scroll 36.6|Scrolled up.'
Check 'to the top' (Try-It { Invoke-Page 'top' }) 'scroll 0|At the top.'
Check 'to the end' (Try-It { Invoke-Page 'bottom' }) 'scroll 100|At the end.'
$script:scroll.Percent = 98; Check 'never past the end' (Try-It { Invoke-Page 'down' }) 'scroll 100|Scrolled down.'
$script:scroll.Percent = 100; Check 'at the end already' (Try-It { Invoke-Page 'down' }) '|This is the end already.'
$script:scroll.Percent = 0; Check 'at the top already' (Try-It { Invoke-Page 'up' }) '|This is the top already.'
$script:scroll.Percent = 10
Desk @($console, $brave) 9; Check 'with my own window in front: the page behind it comes forward and is scrolled' (Try-It { Invoke-Page 'down' }) 'front 1,scroll 14.5|Scrolled down.'
Desk @($bank, $brave) 8; Check 'never in a blocked app' ((Try-It { Invoke-Page 'down' }) -replace 'scroll.*', 'scroll') 'front 1,scroll'
Desk @($console) 9; Check 'no page at all' (Try-It { Invoke-Page 'down' }) '|NO I see no open page.'
Desk @($brave, $spot) 1; Check 'an app that was named' ((Try-It { Invoke-Page 'down' 1 'spotify' }) -replace ',scroll.*', '') 'front 3'
$script:scroll = $null
Desk @($brave) 1; Check 'a page that does not tell: Page Down' (Try-It { Invoke-Page 'down' 2 }) 'key 22,key 22|Scrolled down.'
Check 'and Ctrl+Home' (Try-It { Invoke-Page 'top' }) 'key 24 ctrl|At the top.'
$script:focus = 'Edit'; Check 'but no key in a box to type in' (Try-It { Invoke-Page 'down' }) '|NO I see nothing to scroll here. Click on the page first.'; $script:focus = 'Document'

$script:buttons = @((B 'Back'), (B 'Forward' { } $false $false))
Check 'back' (Try-It { Invoke-Page 'back' }) 'command 1 to 1|I went back.'
Check 'forward, but there is none' (Try-It { Invoke-Page 'forward' }) '|NO There is no page to go forward to in this tab.'
Check 'refresh' (Try-It { Invoke-Page 'refresh' }) 'command 3 to 1|I loaded the page again.'
$script:buttons = @(B 'Go back'); Desk @($spot, $brave) 3
Check 'back in Spotify is its own button' (Try-It { Invoke-Page 'back' }) 'press Go back|I went back.'
Desk @($console, $brave) 9
Check 'the closed tab' (Try-It { Invoke-Page 'reopen tab' }) 'front 1,key 54 ctrl shift|I opened the tab again that was closed last.'
Check 'bigger' (Try-It { Invoke-Page 'zoom in' 2 }) 'key BB ctrl,key BB ctrl|Bigger.'
Check 'smaller, a little' (Try-It { Invoke-Page 'zoom out' 0 }) 'key BD ctrl|Smaller.'
Check 'normal' (Try-It { Invoke-Page 'zoom normal' }) 'key 30 ctrl|The normal size again.'
$script:tabs = @('a', 'b', 'c' | ForEach-Object { [pscustomobject]@{ Name = $_; On = $_ -eq 'c' } })
Check 'the next tab after the last is the first' (Try-It { Invoke-Page 'next tab' }) 'tab a|Tab 1 of 3.'
Check 'the tab before' (Try-It { Invoke-Page 'previous tab' }) 'tab b|Tab 2 of 3.'
Check 'tab 2' (Try-It { Invoke-Page 'tab 2' }) 'tab b|Tab 2 of 3.'
Check 'the last tab' (Try-It { Invoke-Page 'tab last' }) 'tab c|Tab 3 of 3.'
Check 'tab 7' (Try-It { Invoke-Page 'tab 7' }) '|NO There are only 3 tabs.'
$script:tabs = @($script:tabs[2]); Check 'one tab only' (Try-It { Invoke-Page 'next tab' }) '|NO There is only one tab.'

# ---- The buttons of a video ----
$script:vaAdSeconds = 0
Desk @($tube) 2; $script:buttons = @((B 'Skip navigation'), (B 'Skip'))
Check 'skip the ad: the right button' (Try-It { Invoke-Page 'skip ad' }) 'press Skip|I skipped the ad.'
$script:buttons = @(B 'Skip navigation'); Check 'no ad' (Try-It { Invoke-Page 'skip ad' }) '|NO I see no button to skip an ad. Some ads cannot be skipped.'
$script:buttons = @(B 'Subtitles/closed captions (c)' { $script:buttons[0].On = -not $script:buttons[0].On })
Check 'subtitles on' (Try-It { Invoke-Page 'subtitles on' }) 'press Subtitles/closed captions (c)|The subtitles are on.'
Check 'on already: not off again' (Try-It { Invoke-Page 'subtitles on' }) '|The subtitles are on already.'
Check 'subtitles off' (Try-It { Invoke-Page 'subtitles off' }) 'press Subtitles/closed captions (c)|The subtitles are off.'
$script:buttons = @(B 'Subtitles/closed captions unavailable'); Check 'a video without subtitles' (Try-It { Invoke-Page 'subtitles on' }) '|NO This video has no subtitles.'
$script:buttons = @((B 'Next video'), (B 'Previous video')); Check 'the next Short' (Try-It { Invoke-Page 'next short' }) 'press Next video|The next Short.'
Check 'the Short before' (Try-It { Invoke-Page 'previous short' }) 'press Previous video|The Short before.'
Desk @($brave) 1; Check 'without YouTube' (Try-It { Invoke-Page 'skip ad' }) '|NO I see no YouTube page.'

# ---- The speed of a video ----
$script:focus = 'Document'; Desk @($tube, $brave) 2; $script:buttons = @(B 'Pause (k)')
Check 'faster' (Try-It { Invoke-Page 'faster' }) '>|A step faster.'
Check 'slower' (Try-It { Invoke-Page 'slower' }) '<|A step slower.'
Check 'normal' (Try-It { Invoke-Page 'normal speed' }) '<,<,<,<,<,<,<,<,>,>,>|Normal speed.'
Check 'one and a half' (Try-It { Invoke-Page 'speed 1.5' }) '<,<,<,<,<,<,<,<,>,>,>,>,>|Speed 1.5.'
Check 'never more than YouTube can' (Try-It { Invoke-Page 'speed 9' }) '<,<,<,<,<,<,<,<,>,>,>,>,>,>,>|Speed 2.'
Check 'between two steps' (Try-It { Invoke-Page 'speed 1.3' }) '<,<,<,<,<,<,<,<,>,>,>,>|Speed 1.25.'
$script:focus = 'Edit'; Check 'not into a text box' (Try-It { Invoke-Page 'faster' }) '|NO A text box is in use on that page. Click on the video first, then say it again.'
$script:focus = 'Document'; $script:buttons = @(B 'Search'); Check 'a page without a video' (Try-It { Invoke-Page 'faster' }) '|NO I see no video on this YouTube page. Open one first.'
Desk @($brave) 1; Check 'no YouTube, no key' (Try-It { Invoke-Page 'faster' }) '|NO I can change the speed only of a YouTube video, and I see none.'

# ---- YouTube's own pages ----
$script:opens = $true
function Open-App($Id, [switch]$Reuse) { Did "open $Id"; if ($Id -eq 'camera' -and $script:opens) { $script:all[[long]5] = $cam; $script:order += 5 }; New-VaResult $script:opens "$Id" }
function Set-VaAddress([long]$Handle, [string]$Address) { Did "go $Address"; if ($script:loads) { $script:all[$Handle].Title = 'Watch later - YouTube - Brave' }; $true }
$script:vaPageSeconds = 0.3; $script:loads = $true
Desk @($tube) 2; Check 'Watch later' (Try-It { Open-YouTubePage 'later' }) 'open youtube,go https://www.youtube.com/playlist?list=WL|Your Watch later list is open.'
$tube.Title = '(3) YouTube - Brave'; Check 'home, when it is there already' (Try-It { Open-YouTubePage 'home' }) 'open youtube|The home page of YouTube is open.'
$script:loads = $false; $tube.Title = 'A video - YouTube - Brave'
Check 'a page that does not come' (Try-It { Open-YouTubePage 'shorts' }) 'open youtube,go https://www.youtube.com/shorts/|NO YouTube Shorts did not open. Is the internet working?'
Check 'a page that is not in the list' (Try-It { Open-YouTubePage 'evil.com' }) '|NO I do not know that page of YouTube.'

# ---- Windows ----
Desk @($console, $brave, $spot) 9
Check 'minimize Brave' (Try-It { Set-WindowState 'minimize' 'brave' }) 'show 1 6|Brave is minimized.'
Check 'again' (Try-It { Set-WindowState 'minimize' 'brave' }) '|Brave is minimized already.'
Check 'restore it' (Try-It { Set-WindowState 'restore' 'brave' }) 'show 1 9,front 1|Brave has its normal size.'
Check 'maximize Spotify' (Try-It { Set-WindowState 'maximize' 'spotify' }) 'show 3 3,front 3|Spotify is big now.'
Check 'an app that is not open' (Try-It { Set-WindowState 'minimize' 'paint' }) '|NO Paint is not open.'
Desk @((W 4 'My own page - Google Chrome' 'chrome.exe'), $brave) 1; Check 'also a window of Chrome that I did not open' (Try-It { Set-WindowState 'minimize' 'chrome' }) 'show 4 6|Google Chrome is minimized.'
Check 'the window in front' (Try-It { Set-WindowState 'minimize' }) 'show 1 6|The window is minimized.'
Desk @($bank) 8; Check 'a blocked app may be minimized' ((Try-It { Set-WindowState 'minimize' }) -replace '\|.*', '') 'show 8 6'
$script:small = @{}; Check 'but not made bigger' (Try-It { Set-WindowState 'maximize' }) '|NO I leave that window alone.'
Desk @((W 7 'Program Manager' 'explorer.exe' 'Progman')) 7; Check 'the desktop is no window' (Try-It { Set-WindowState 'minimize' }) '|NO No window is in front.'
Check 'show the desktop' ((Try-It { Set-WindowState 'desktop' }) -replace '\|.*', '') 'desktop True'
Check 'and the windows back' ((Try-It { Set-WindowState 'undo' }) -replace '\|.*', '') 'desktop False'
Desk @($brave) 1; $script:deaf = $true; Check 'a window that does not react' (Try-It { Set-WindowState 'minimize' 'brave' }) 'show 1 6|NO Brave did not react.'; $script:deaf = $false

# Half of the screen, the front, and the window from before
function Set-VaHalf([long]$Handle, [bool]$Right) { Did "half $Handle $(if ($Right) { 'right' } else { 'left' })"; -not $script:deaf }
$realOpen = ${function:Open-App}
function Open-App($Id, [switch]$Reuse) { Did "open $Id"; if ($script:opens) { $script:all[[long]3] = $spot; $script:order += 3 }; New-VaResult $script:opens "$Id" }
Desk @($console, $brave, $spot) 9
Check 'on the left' (Try-It { Set-WindowState 'left' 'brave' }) 'show 1 9,front 1,half 1 left|Brave is on the left.'
Check 'on the right' (Try-It { Set-WindowState 'right' 'spotify' }) 'show 3 9,front 3,half 3 right|Spotify is on the right.'
Desk @($brave) 1; $script:opens = $true; Check 'not open yet: opened first' (Try-It { Set-WindowState 'right' 'spotify' }) 'open spotify,show 3 9,front 3,half 3 right|Spotify is on the right.'
Desk @($brave) 1; $script:opens = $false; Check 'it does not open' (Try-It { Set-WindowState 'right' 'spotify' }) 'open spotify|NO spotify'; $script:opens = $true
$script:deaf = $true; Check 'a window that does not move' (Try-It { Set-WindowState 'left' }) 'show 1 9,half 1 left|NO The window did not go to the left.'; $script:deaf = $false
Desk @($bank) 8; Check 'a blocked window stays where it is' (Try-It { Set-WindowState 'left' }) '|NO I leave that window alone.'
Desk @($brave, $spot) 1; Check 'to the front' (Try-It { Set-WindowState 'front' 'spotify' }) 'front 3|Spotify is in front.'
Desk @($brave, $bank, $spot) 1; Check 'the other window, never a blocked one' (Try-It { Set-WindowState 'other' }) 'front 3|This is the other window.'
Desk @($brave) 1; Check 'no other window' (Try-It { Set-WindowState 'other' }) '|NO I see no other window.'
Set-Item function:Open-App $realOpen

# ---- The laptop ----
$script:light = 50
function Get-Brightness { if ($null -eq $script:light) { throw 'none' }; $script:light }
function Set-Brightness([int]$Level) { Did "light $Level"; $script:light = $Level }
Check 'brighter' (Try-It { Invoke-Laptop 'brightness +20' }) 'light 70|The brightness is 70.'
Check 'to a number' (Try-It { Invoke-Laptop 'brightness 95' }) 'light 95|The brightness is 95.'
Check 'never above 100' (Try-It { Invoke-Laptop 'brightness +20' }) 'light 100|The brightness is 100.'
Check 'at the highest' (Try-It { Invoke-Laptop 'brightness +20' }) '|The brightness is 100, the highest there is.'
Check 'never black' (Try-It { Invoke-Laptop 'brightness 0' }) 'light 5|The brightness is 5, the lowest I set, so that you can still see the screen.'
$script:light = $null; Check 'a screen that does not allow it' (Try-It { Invoke-Laptop 'brightness +20' }) '|NO This screen does not let me change its brightness.'
function Get-Battery { $script:battery }
$script:battery = [pscustomobject]@{ EstimatedChargeRemaining = 64; BatteryStatus = 1 }; Check 'battery' (Try-It { Invoke-Laptop 'battery' }) '|The battery is at 64%, and the charger is not in.'
$script:battery.BatteryStatus = 2; Check 'charging' (Try-It { Invoke-Laptop 'battery' }) '|The battery is at 64%, and the charger is in.'
function Get-VaRadio($Kind) { $script:radio }
function Set-VaRadio($Radio, [bool]$On) { Did "radio $On"; $script:allowed }
function Invoke-VaPower($Do) { Did "POWER $Do"; $true }
$script:allowed = $true; $script:radio = [pscustomobject]@{ State = 'On' }
Check 'Wi-Fi off' ((Try-It { Invoke-Laptop 'wifi off' }) -replace 'off\..*', 'off.') 'radio False|Wi-Fi is off.'
Check 'it tells how to turn it on again' ((Try-It { Invoke-Laptop 'wifi off' }) -match 'Jupiter, Wi-Fi on') 'True'
Check 'on already' (Try-It { Invoke-Laptop 'bluetooth on' }) '|Bluetooth is on already.'
Check 'is it on' (Try-It { Invoke-Laptop 'wifi' }) '|Wi-Fi is on.'
$script:allowed = $false; Check 'Windows does not allow it' (Try-It { Invoke-Laptop 'bluetooth off' }) 'radio False|NO Windows did not let me turn Bluetooth off.'
$script:radio.State = 'Disabled'; Check 'switched off by a key' ((Try-It { Invoke-Laptop 'wifi on' }) -match '^\|NO Wi-Fi is switched off by a key') 'True'
$script:radio = $null; Check 'no such radio' (Try-It { Invoke-Laptop 'bluetooth on' }) '|NO I see no Bluetooth in this laptop.'
Check 'lock' (Try-It { Invoke-Laptop 'lock' }) 'POWER lock|The laptop is locked.'
$script:battery = $null; Check 'a computer without one' (Try-It { Invoke-Laptop 'battery' }) '|NO I see no battery in this computer.'
Check 'time' ((Try-It { Invoke-Laptop 'time' }) -match '^\|It is \d{1,2}:\d\d [AP]M\.$') 'True'
Check 'date' ((Try-It { Invoke-Laptop 'date' }) -match '^\|Today is \w+day, \d{1,2} \w+ \d{4}\.$') 'True'
function Get-PictureFolder($Name) { "X:\$Name" }
function Join-Path($Path, $ChildPath) { "$Path\$ChildPath" }
function Save-Screen($File) { Did ($File -replace '\d', '0') }
Check 'screenshot' (Try-It { Invoke-Laptop 'screenshot' }) 'X:\Screenshots\Screenshot 0000-00-00 000000.png|I took a screenshot. It is in Pictures, in the folder Screenshots.'

# ---- The camera ----
$cam = W 5 'Camera' 'WindowsCamera.exe' 'ApplicationFrameWindow'
$script:vaCameraSeconds = 0.4; $script:newest = 'old.jpg'
function Get-VaNewestCapture { $script:newest }
$photo = @((B 'Take photo' { $script:newest = 'new.jpg' }), (B 'Switch to video mode' { $script:buttons = $video }))
$video = @((B 'Switch to photo mode' { $script:buttons = $photo }), (B 'Take video' { $script:buttons = $recording }))
$recording = @((B 'Pause video recording'), (B 'Stop taking video' { $script:buttons = $video }))
Desk @($brave) 1; $script:buttons = $photo
Check 'stop, but Camera is not open: it stays closed' (Try-It { Invoke-Camera 'stop' }) '|NO The camera is not recording now.'
Check 'a picture' (Try-It { Invoke-Camera 'photo' }) 'open camera,press Take photo|I took a picture. It is in Pictures, in the folder Camera Roll.'
Check 'a recording: changes to videos first' (Try-It { Invoke-Camera 'record' }) 'press Switch to video mode,press Take video|The camera is recording, with sound. To end it, say "Jupiter, stop recording".'
Check 'recording already' (Try-It { Invoke-Camera 'record' }) '|The camera is recording a video already. To end it, say "Jupiter, stop recording".'
Check 'no picture while it records' (Try-It { Invoke-Camera 'photo' }) '|NO The camera is recording a video, so I took no picture. To end it, say "Jupiter, stop recording".'
Check 'stop' (Try-It { Invoke-Camera 'stop' }) 'press Stop taking video|The recording is over. The video is in Pictures, in the folder Camera Roll.'
Check 'a picture after videos' (Try-It { $script:newest = 'old.jpg'; Invoke-Camera 'photo' }) 'press Switch to photo mode,press Take photo|I took a picture. It is in Pictures, in the folder Camera Roll.'
Check 'only the mode' (Try-It { Invoke-Camera 'video mode' }) 'press Switch to video mode|Camera is ready for a video.'
Check 'the mode is right already' (Try-It { Invoke-Camera 'video mode' }) '|Camera is ready for a video.'
function Set-VaButtonFocus($Button) { Did "focus $($Button.Name)"; $true }
$realKey = ${function:Send-VaKey}; $space = $false
function Send-VaKey($Vk, $Ctrl) { Did "key $Vk"; if ($script:space) { $script:buttons = $recording }; $true }
$script:buttons = @((B 'Take video' { throw 'Unrecognized error.' })); $script:space = $true
Check 'the button fails: once more with the space bar' (Try-It { Invoke-Camera 'record' }) 'press Take video,front 5,focus Take video,key 32|The camera is recording, with sound. To end it, say "Jupiter, stop recording".'
$script:buttons = @((B 'Take video' { })); $script:space = $false
Check 'nothing helps: he says so in plain words' (Try-It { Invoke-Camera 'record' }) 'press Take video,focus Take video,key 32|NO Camera does not start to record. Please press its red button yourself, or close Camera and ask again.'
$script:buttons = @((B 'Take video' { $script:buttons = $recording; throw 'Unrecognized error.' }))
Check 'it failed but records: no second press' (Try-It { Invoke-Camera 'record' }) 'press Take video|The camera is recording, with sound. To end it, say "Jupiter, stop recording".'
Set-Item function:Send-VaKey $realKey
$script:buttons = @(B 'Take photo'); Check 'it says so when no new picture is there' ((Try-It { Invoke-Camera 'photo' }) -match '\|NO I pressed the button of Camera, but I see no new picture yet') 'True'
$script:buttons = @(); Check 'a covered camera' ((Try-It { Invoke-Camera 'photo' }) -match '^\|NO Camera shows no button to take a photo') 'True'

# ---- The screen as a video. The tests record a moving test picture, never the screen ----
$films = [IO.Path]::Combine([IO.Path]::GetTempPath(), "jupiter-films-$PID"); function Get-RecordFolder { $films }
$script:recordTest = ' --test-picture'; $realJoin = ${function:Join-Path}; Remove-Item function:Join-Path
Check 'no recording: nothing to stop' (Try-It { Invoke-Laptop 'stop recording screen' }) '|NO I am not recording the screen now.'
Check 'a screen recording' (Try-It { Invoke-Laptop 'record screen' }) '|I am recording the screen, without sound. To end it, say "Jupiter, stop recording".'
Check 'only one at a time' (Try-It { Invoke-Laptop 'record screen' }) '|I am recording the screen already. To end it, say "Jupiter, stop recording".'
Start-Sleep -Milliseconds 1500
Check '"stop recording" ends it' ((Try-It { Invoke-Camera 'stop' }) -match '^\|The screen recording is saved\. It is in Videos, in the folder Screen recordings: [1-5] seconds, 1 MB\.$') 'True'
$made = @(Get-ChildItem $films -Filter '*.mp4'); Check 'one film, not empty' "$($made.Count) $($made[0].Length -gt 20000)" '1 True'
Check 'a time limit' (Try-It { Invoke-Laptop 'record screen 0.05' }) '|I am recording the screen, without sound, for 3 seconds. To end it, say "Jupiter, stop recording".'
Check 'not over yet' (Step-ScreenRecording) ''
$clock = [Diagnostics.Stopwatch]::StartNew(); do { Start-Sleep -Milliseconds 200; $ended = Step-ScreenRecording } while (-not $ended -and $clock.Elapsed.TotalSeconds -lt 15)
Check 'it ends by itself and says so once' "$($ended.Message -match 'is saved') $([bool](Step-ScreenRecording))" 'True False'
Remove-Item -LiteralPath $films -Recurse -Force; Set-Item function:Join-Path $realJoin
$script:opens = $false; Desk @($brave) 1; Check 'Camera that does not open' (Try-It { Invoke-Camera 'photo' }) 'open camera|NO camera'
Check 'no letter was ever typed' ($did -contains 'LETTER') 'False'

$script:AssistantDryRun = $true
Check 'a dry run does nothing' "$(Try-It { Invoke-Page 'down' })$(Try-It { Set-WindowState 'minimize' 'brave' })$(Try-It { Invoke-Laptop 'screenshot' })$(Try-It { Invoke-Laptop 'lock' })$(Try-It { Invoke-Laptop 'wifi off' })$(Try-It { Invoke-Camera 'photo' })$(Try-It { Open-YouTubePage 'shorts' })" '|Would do on the page: down.|Would do with the window: minimize brave.|Would do: screenshot.|Would do: lock.|Would do: wifi off.|Would do with the camera: photo.|Would open: YouTube Shorts.'
if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed' }
