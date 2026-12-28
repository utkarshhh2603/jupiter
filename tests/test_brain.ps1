# Tests the brain (brain.ps1) and how assistant.ps1 uses it. Google is a stand-in, and nothing is opened, typed or sent.
#   -Only   with -Live: only the sentences that match this pattern
#   -Live   ask the real Gemini the made-up sentences at the end (about 70 free calls, 7 minutes)
param([switch]$Live, [string]$Model, [string]$Only, [int]$Pause = 7000)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\app\assistant.ps1') -LoadOnly
$did = New-Object System.Collections.ArrayList
$notes = New-Object System.Collections.ArrayList
$sent = New-Object System.Collections.ArrayList
$script:realCall = ${function:Start-BrainCall}
Add-Type -AssemblyName System.Net.Http
function Get-EngineKey { 'a-key-that-is-not-real-1234' }
function Write-Host { }
function Write-Note($text, $color, $logAs) { [void]$notes.Add([string]$text) }
function Write-Log($text) { [void]$logged.Add([string]$text) }
$logged = New-Object System.Collections.ArrayList
function Open-App($Id, $Query, [switch]$Reuse, $Site, $New) { [void]$did.Add("open $Id$(if ($Site) { "/$Site" })$(if ($Query) { " [$Query]" })"); [pscustomobject]@{ Ok = $true; Message = 'opened' } }
function Close-App($Id, $Site) { [void]$did.Add("close $Id$(if ($Site) { "/$Site" })") }
function Open-Video($Number, [switch]$Channel, [switch]$Page) { [void]$did.Add("$(if ($Page) { 'page' } else { 'video' }) $Number$(if ($Channel) { ' of the channel' })"); [pscustomobject]@{ Ok = $true; Message = 'video' } }
function Set-FullScreen($Id, [switch]$Off) { [void]$did.Add("full screen $(if ($Off) { 'off' } else { 'on' })") }
function Get-FrontPage { $script:page }
function Invoke-Media($Do, $Program, $Title) { if (-not ($Do -eq 'pause' -and $Program)) { [void]$did.Add("media $($Do -join ',')$(if ($Program) { " in $Program" })") }; [pscustomobject]@{ Ok = $true; Message = ''; Left = @() } }
function Show-Lyrics([switch]$Off) { [void]$did.Add($(if ($Off) { 'close lyrics' } else { 'lyrics' })) }
function Invoke-Page($Do, $N, $Id) { [void]$did.Add("page $Do $N $Id".Trim()); [pscustomobject]@{ Ok = $true; Message = '' } }
function Open-YouTubePage($Page) { [void]$did.Add("youtube page $Page") }
function Set-WindowState($Do, $Id) { [void]$did.Add("window $Do $Id".Trim()) }
function Invoke-Laptop($Do) { [void]$did.Add("laptop $Do") }
function Invoke-Camera($Do) { [void]$did.Add("camera $Do") }
function Get-MediaSong($Program) { $script:song }
function Get-FrontApp { '' }
function Get-AssistantWindows { }
function Test-EngineReady { [pscustomobject]@{ Ready = $true; Why = '' } }
function Test-EngineOtherWindows($App) { $false }
function Invoke-Engine($Task, $App, $Heard) { [void]$did.Add("AI $App $Task"); [pscustomobject]@{ Ok = $true; Message = 'done'; LogAs = '' } }
function Show-Box { }
function Start-CallSound { }
# The answers in turn: a text, a number (an error of Google), "never" (no answer in time) or "cut" (no internet).
function Start-BrainCall($Model, $Body) {
    [void]$sent.Add("$Model $Body")
    $a = @($script:answers)[[math]::Min($sent.Count, @($script:answers).Count) - 1]
    if ($null -eq $a) { $script:bad++; "FAIL  Google was asked, but should not be: $($Body.Substring($Body.IndexOf('"contents"')))" | Out-Host }
    $t = New-Object 'Threading.Tasks.TaskCompletionSource[Net.Http.HttpResponseMessage]'
    if ($a -eq 'cut') { $t.SetException((New-Object Net.Http.HttpRequestException 'x')) }
    elseif ($a -ne 'never') {
        $m = New-Object Net.Http.HttpResponseMessage $(if ($a -is [int]) { [enum]::ToObject([Net.HttpStatusCode], $a) } else { [Net.HttpStatusCode]::OK })
        $m.Content = New-Object Net.Http.StringContent (@{ candidates = @(@{ content = @{ parts = @(@{ text = 'thoughts'; thought = $true }, @{ text = "$a" }) } }) } | ConvertTo-Json -Depth 8), ([Text.Encoding]::UTF8)
        $t.SetResult($m)
    }
    $t.Task
}
$script:bad = 0
function Check($name, $got, $want) { if ("$got" -eq "$want") { "ok    $name" } else { "FAIL  $name`n      want: $want`n      got:  $got"; $script:bad++ } }
function Clear-All { $did.Clear(); $notes.Clear(); $sent.Clear(); $logged.Clear(); $script:pending = $null; $script:next = $null; $script:ignoreBefore = 0.0; $script:brainRest = 0.0; $script:lastTask = $null }
# What happens with this sentence when the brain answers with these steps. -Rules: what the fixed rules made of it.
function Try-Brain($words, $answer, $rules = @(), $ago = 0) {
    Clear-All; $script:answers = $answer
    [void](Step-Assistant ([pscustomobject]@{ action = 'think'; said = $words; rules = @($rules | ForEach-Object { [pscustomobject]$_ }); at = (Get-Now) - $ago }))
    $did -join '|'
}
function Steps($list) { @{ steps = @($list) } | ConvertTo-Json -Depth 5 -Compress }
$guess = @{ action = 'task'; task = 'play something new by them'; app = 'spotify'; query = 'something new by them' }

if (-not $Live) {
    Check 'another place in the video' (Try-Brain 'take me near the one hour part' (Steps @{ do = 'go_to_time'; level = 3600 })) 'media seek 3600'
    Check 'back a little' (Try-Brain 'I missed that, what did he say' (Steps @{ do = 'skip_back' })) 'media seek -10'
    Check 'scrolling, a little' (Try-Brain 'a tiny bit lower on this page' (Steps @{ do = 'page'; words = 'down'; level = 0 })) 'page down 0'
    Check 'a page step that is not in the list' (Try-Brain 'delete the page' (Steps @{ do = 'page'; words = 'delete' })) ''
    Check 'a page of YouTube' (Try-Brain 'the things I saved to see later on YouTube' (Steps @{ do = 'youtube_page'; words = 'later' })) 'youtube page later'
    Check 'only the pages in the list' (Try-Brain 'open some page of YouTube' (Steps @{ do = 'youtube_page'; words = 'evil.com' })) ''
    Check 'a window' (Try-Brain 'get Brave out of my way' (Steps @{ do = 'window'; words = 'minimize'; app = 'brave' })) 'window minimize brave'
    Check 'the desktop' (Try-Brain 'I want to see my wallpaper' (Steps @{ do = 'window'; words = 'show desktop' })) 'window desktop'
    Check 'brightness' (Try-Brain 'my eyes hurt from this screen' (Steps @{ do = 'laptop'; words = 'darker' })) 'laptop brightness -20'
    Check 'brightness to a number' (Try-Brain 'screen light at a third' (Steps @{ do = 'laptop'; words = 'brightness'; level = 33 })) 'laptop brightness 33'
    Check 'the lyrics away' (Try-Brain 'I do not need these words of the song' (Steps @{ do = 'lyrics_close' })) 'close lyrics'
    Check 'lock, when they say it' (Try-Brain 'please lock this thing up' (Steps @{ do = 'laptop'; words = 'lock' })) 'laptop lock'
    foreach ($s in @('I am tired', 'sleep'), @('do not turn the wifi off', 'wifi off'), @('leave me alone', 'lock'), @('is my wifi fast', 'wifi off'), @('bluetooth is great', 'bluetooth on'), @('the battery is low', 'shutdown')) { Check "never on a guess: $($s[0])" (Try-Brain $s[0] (Steps @{ do = 'laptop'; words = $s[1] })) '' }
    Check 'half of the screen' (Try-Brain 'I want this over on the left half' (Steps @{ do = 'window'; words = 'left' })) 'window left'
    Check 'a picture, when they say it' (Try-Brain 'I want a nice picture of us two' (Steps @{ do = 'camera'; words = 'photo' })) 'camera photo'
    foreach ($s in 'show me how I look', 'do not take a picture now', 'open the camera thing') { Check "never the camera on a guess: $s" (Try-Brain $s (Steps @{ do = 'camera'; words = 'photo' })) '' }
    Check 'a song it chose' (Try-Brain 'play something new by them' (Steps @{ do = 'play'; app = 'spotify'; words = 'Thunder Imagine Dragons' }) $guess) 'open spotify [Thunder Imagine Dragons]|AI spotify play Thunder Imagine Dragons on Spotify'
    Check 'a video needs no AI on the screen' (Try-Brain 'search the same on YouTube' (Steps @{ do = 'play'; app = 'youtube'; words = 'lofi beats' })) 'open youtube [lofi beats]|video 1'
    Check 'the newest video of a channel' (Try-Brain 'his new one' (Steps @{ do = 'play'; app = 'youtube'; words = 'Tanmay Bhat latest video' })) 'open youtube [Tanmay Bhat]|video 1 of the channel'
    Check 'a website' (Try-Brain 'x y' (Steps @{ do = 'open'; app = 'hotstar' })) 'open brave/hotstar'
    Check 'a search' (Try-Brain 'x y' (Steps @{ do = 'search'; app = 'brave'; words = 'weather today' })) 'open brave [weather today]'
    Check 'two steps' (Try-Brain 'close both' (Steps @(@{ do = 'close'; app = 'calculator' }, @{ do = 'close'; app = 'spotify' }))) 'close calculator|close spotify'
    Check 'volume' (Try-Brain 'x y' (Steps @(@{ do = 'volume_to'; level = 400 }, @{ do = 'quieter' }, @{ do = 'louder'; level = 20 }))) 'media volume 100|media volume -10|media volume +20'
    Check 'the player' (Try-Brain 'x y' (Steps @(@{ do = 'resume' }, @{ do = 'fullscreen_on' }, @{ do = 'lyrics' }))) 'media play|full screen on'
    $script:song = [pscustomobject]@{ Title = 'Kesariya'; Artist = 'Arijit Singh'; Playing = $true }
    Check 'the song that plays is put in here, not by Google' (Try-Brain 'play this on YouTube' (Steps @{ do = 'play'; app = 'youtube'; words = '{song}' })) 'open youtube [Kesariya Arijit Singh]|video 1'
    Check 'and its name is not sent' "$($sent -match 'Kesariya' | Measure-Object | ForEach-Object Count)" '0'
    [void](Try-Brain 'who sings this' (Steps @{ do = 'current_song' })); Check 'who sings this' ($notes -join '|') 'Kesariya, by Arijit Singh'
    $script:song = $null; [void](Try-Brain 'who sings this' (Steps @{ do = 'current_song' })); Check 'nothing plays' ($notes -join '|') 'Nothing is playing now.'
    Check 'a task is done without talking' "$(Try-Brain 'the screen is hurting my eyes' (Steps @{ do = 'pause' }, @{ do = 'answer'; words = 'I have dimmed it.' }))$($notes -match 'dimmed')" 'media pause'
    [void](Try-Brain 'capital of Japan' (Steps @{ do = 'answer'; words = 'Tokyo.' })); Check 'an answer is shown' "$($notes -join '|') $($did.Count)" 'Tokyo. 0'
    Check 'and is not in the log' "$($logged -match 'Tokyo' | Measure-Object | ForEach-Object Count)" '0'

    Check 'the sound of one app' (Try-Brain 'x y' (Steps @(@{ do = 'mute'; app = 'spotify' }, @{ do = 'volume_to'; app = 'youtube'; level = 30 }, @{ do = 'mute' }))) 'media mute in Spotify|media volume 30 in brave|media mute'
    Check 'open before a search is left out' (Try-Brain 'x y' (Steps @(@{ do = 'open'; app = 'youtube' }, @{ do = 'search'; app = 'youtube'; words = 'cats' }))) 'open youtube [cats]'
    Check 'but not before a search somewhere else' (Try-Brain 'x y' (Steps @(@{ do = 'open'; app = 'spotify' }, @{ do = 'search'; app = 'youtube'; words = 'cats' }))) 'open spotify|open youtube [cats]'
    Check 'the page of a channel' (Try-Brain 'x y' (Steps @{ do = 'channel'; words = 'Veritasium' })) 'open youtube [Veritasium]|page  of the channel'
    $script:page = 'Wikipedia, the free encyclopedia'
    Check 'close a page by its name' (Try-Brain 'close Wikipedia' (Steps @{ do = 'close'; app = 'brave'; words = 'Wikipedia' })) 'close tab'
    Check 'not when another page is in front' (Try-Brain 'close Cricbuzz' (Steps @{ do = 'close'; app = 'brave'; words = 'Cricbuzz' })) ''
    Check 'the title is not sent' "$([bool]($sent -match 'encyclopedia'))" 'False'
    Check 'nor without a word for closing' (Try-Brain 'Wikipedia is nice' (Steps @{ do = 'close'; app = 'brave'; words = 'Wikipedia' })) ''
    $script:page = ''
    $script:queue = New-Object 'System.Collections.Concurrent.ConcurrentQueue[string]'; Clear-All
    $script:queue.Enqueue('{"action": "missed", "why": "voice", "margin": -0.12, "seconds": 1.8, "level": -33, "room": -40, "at": 1}'); $script:queue.Enqueue('{"action": "missed", "why": "voice", "margin": -0.3, "seconds": 1.8, "level": -33, "room": -40, "at": 1}'); [void](Read-Command)
    Check 'why it did not react is in the log' ($logged -join '|') '   (heard, not done: the voice was not enough like yours (-0.12); 1.8 s, -33 dB, room -40 dB)|   (heard, not done: another voice; 1.8 s, -33 dB, room -40 dB)'
    $script:queue = $null

    # What it may never do.
    Check 'no close without a word for it' (Try-Brain 'I am tired of this' (Steps @{ do = 'close'; app = 'word' })) ''
    Check 'a frozen Brave is not closed on a guess' (Try-Brain 'my Brave is frozen' (Steps @{ do = 'close'; app = 'brave' })) ''
    Check 'nor a frozen Spotify' (Try-Brain 'my Spotify is frozen' (Steps @{ do = 'close'; app = 'spotify' })) ''
    Check 'never all of Brave' (Try-Brain 'close everything' (Steps @{ do = 'close'; app = 'brave' })) ''
    Check 'no steps that are not in the list' (Try-Brain 'x y' (Steps @(@{ do = 'yes' }, @{ do = 'type'; words = 'hi' }, @{ do = 'send'; words = 'hi' }))) ''
    Check 'no app that is not in the list' (Try-Brain 'x y' (Steps @(@{ do = 'open'; app = 'telegram' }, @{ do = 'open'; app = 'whatsapp' }, @{ do = 'open'; app = 'cmd' }))) ''
    [void](Try-Brain 'x y' (Steps @{ do = 'screen_task'; app = 'brave'; words = 'delete all my videos' })); Check 'a task that deletes asks for a yes' "$($did.Count) $($script:pending.Task)" '0 delete all my videos'
    $script:notes.Clear(); Check 'a task in an app that the AI may not see goes to no other app' "$(Try-Brain 'take a picture' (Steps @{ do = 'screen_task'; app = 'camera'; words = 'take a photo' })) $($notes -join '|')" ' I can open Camera, but I cannot click in it. Please do that part yourself. I can take a picture, and start and stop a recording.'
    Check 'a task with a blocked app is refused' (Try-Brain 'x y' (Steps @{ do = 'screen_task'; app = 'brave'; words = 'open Telegram and read it' })) ''
    Check 'nothing private is asked' "$(Try-Brain 'delete my last video' $null) $($sent.Count)" ' 0'
    Check 'nor about a blocked app' "$(Try-Brain 'open Telegram' $null @{ action = 'unknown_app'; heard = 'Telegram' }) $($sent.Count) $($notes -match 'is blocked' | Measure-Object | ForEach-Object Count)" ' 0 1'
    Check 'an old request is not asked' "$(Try-Brain 'x y' $null @{ action = 'open'; app = 'paint' } 60) $($sent.Count)" ' 0'
    $script:pending = $null; Clear-All; $script:answers = $null; $script:pending = [pscustomobject]@{ Task = 'x'; App = 'paint'; AskedAt = Get-Now; Box = $null }
    [void](Step-Assistant ([pscustomobject]@{ action = 'think'; said = 'sure whatever'; rules = @(); at = Get-Now })); Check 'not while a question waits for its yes' "$($sent.Count) $($did.Count)" '0 0'

    # Without an answer the fixed rules decide, as before.
    $rule = @{ action = 'open'; app = 'youtube'; query = 'the same' }
    $script:BrainMs = 400; $script:BrainNextMs = 100
    Check 'no internet: the rules' "$(Try-Brain 'x y' 'cut' $rule) $($script:brainWhy)" 'open youtube [the same] no connection to Google'
    Check 'no answer to a question: it is no task for the app in front' "$(Try-Brain 'what is the thing in my window?' 'cut' @{ action = 'task'; task = 'what is the thing in my window?' })|$($notes -match 'Please ask again' | Measure-Object | ForEach-Object Count)" '|1'
    Check 'the first is slow: the second model helps' "$(Try-Brain 'x y' @('never', (Steps @{ do = 'open'; app = 'paint' })) $rule) $($sent.Count)" 'open paint 2'
    Check 'the first is full: the second at once' "$(Try-Brain 'x y' @(429, (Steps @{ do = 'open'; app = 'paint' })) $rule) $($sent.Count)" 'open paint 2'
    $t = [Diagnostics.Stopwatch]::StartNew(); Check 'both too slow: the rules' "$(Try-Brain 'x y' 'never' $rule) $($sent.Count) $($t.Elapsed.TotalSeconds -lt 2)" 'open youtube [the same] 2 True'
    Check 'both full: the rules, and a rest' "$(Try-Brain 'x y' 429 $rule) $($sent.Count) $($script:brainRest -gt (Get-Now))" 'open youtube [the same] 2 True'
    Check 'a wrong key: the rules, after one try' "$(Try-Brain 'x y' 403 $rule) $($sent.Count)" 'open youtube [the same] 1'
    Check 'nonsense as an answer: the rules' (Try-Brain 'x y' 'hello' $rule) 'open youtube [the same]'
    [void](Try-Brain 'x y' 'cut'); Check 'no rule either: it says why' ($notes -join '|') 'I could not reach Google in time (no connection to Google). Is the internet slow? Please say it again.'

    # What a second request sends: nothing that the person did not say, or that Google did not say itself.
    $script:song = [pscustomobject]@{ Title = 'Kesariya'; Artist = 'Arijit Singh'; Playing = $true }
    foreach ($first in (Steps @{ do = 'play'; app = 'youtube'; words = '{song}' }), (Steps @{ do = 'current_song' })) {
        $script:brainPast.Clear(); [void](Try-Brain 'this song' $first); [void](Try-Brain 'and now' (Steps @{ do = 'nothing' }))
        Check 'the song that plays is not in the next request either' "$([bool]($sent[0] -match 'Kesariya|Arijit')) $([bool]($sent[0] -match 'this song'))" 'False True'
    }
    $script:song = $null; $script:brainPast.Clear(); Clear-All; $script:answers = Steps @{ do = 'nothing' }
    [void](Step-Assistant ([pscustomobject]@{ action = 'open'; app = 'spotify'; query = 'Time Pink Floyd'; said = 'search Time on Spotify'; at = Get-Now })); [void](Try-Brain 'and now' (Steps @{ do = 'nothing' }))
    Check 'nor a singer that was added on the laptop' "$([bool]($sent[0] -match 'Pink Floyd')) $([bool]($sent[0] -match 'search Time on Spotify'))" 'False True'
    [void](Try-Brain 'something new by them' (Steps @{ do = 'play'; app = 'youtube'; words = 'Thunder' })); [void](Try-Brain 'and now' (Steps @{ do = 'nothing' }))
    Check 'but what Google chose is remembered' "$([bool]($sent[0] -match 'Thunder'))" 'True'

    [void](Try-Brain 'something new by them' (Steps @{ do = 'answer'; words = 'Tokyo.' }))
    Check 'the log has the request and what was chosen, not the answer' "$([bool]($logged -match 'something new by them')) $([bool]($logged -match 'the brain.*: answer')) $([bool]($logged -match 'Tokyo'))" 'True True False'
    foreach ($w in "don't close Spotify", 'without closing Spotify', 'never close it', 'Spotify band mat karo', 'close nahi karna hai') { Check "no close: $w" (Try-Brain $w (Steps @{ do = 'close'; app = 'spotify' })) '' }

    # One word is only an answer to its question.
    $script:brainAsked = $null; [void](Try-Brain 'Kesariya' $null); Check 'one word without a question is not asked' "$($sent.Count) $($notes -join '|')" '0 I do not know that command. Please say it another way.'
    [void](Try-Brain 'play that song' (Steps @{ do = 'ask'; words = 'Which song?' })); Check 'one word answers its question' (Try-Brain 'Kesariya' (Steps @{ do = 'play'; app = 'spotify'; words = 'Kesariya' })) 'open spotify [Kesariya]|AI spotify play Kesariya on Spotify'

    # Said while an AI task starts: what the rules made of it counts, with its time.
    Clear-All; $script:next = [pscustomobject]@{ action = 'think'; said = 'x'; rules = @([pscustomobject]@{ action = 'open'; app = 'paint' }); at = Get-Now }
    Check 'a thought that comes during a task is not lost' "$(@(Get-SpokenAnswers)[0].Answer) $($script:next.app)" 'other paint'

    # The lines as they come from voice_listen.py.
    Clear-All; $script:answers = Steps @{ do = 'open'; app = 'paint' }
    foreach ($rules in '[]', '[{"action": "unclear", "heard": "x"}]') { $script:next = "{`"action`": `"think`", `"said`": `"I want to draw`", `"rules`": $rules, `"at`": $((Get-Now).ToString([Globalization.CultureInfo]::InvariantCulture))}" | ConvertFrom-Json; [void](Step-Assistant (Read-Command)) }
    Check 'a line of the listener, with and without a rule' ($did -join '|') 'open paint|open paint'
    Clear-All; $script:answers = 'cut'; $script:next = "{`"action`": `"think`", `"said`": `"x`", `"rules`": [{`"action`": `"close`", `"app`": `"paint`"}, {`"action`": `"open`", `"app`": `"spotify`"}], `"at`": $((Get-Now).ToString([Globalization.CultureInfo]::InvariantCulture))}" | ConvertFrom-Json; [void](Step-Assistant (Read-Command))
    Check 'without an answer all its rules are done, in order' ($did -join '|') 'close paint|open spotify'

    # The last requests, and a question back.
    $script:brainPast.Clear()
    [void](Step-Assistant ([pscustomobject]@{ action = 'open'; app = 'youtube'; query = 'lofi beats'; said = 'search lofi beats on YouTube'; at = Get-Now }))
    [void](Step-Assistant ([pscustomobject]@{ action = 'write'; text = 'a secret'; at = Get-Now }))
    [void](Step-Assistant ([pscustomobject]@{ action = 'task'; task = 'tell Rahul hi'; app = 'whatsapp'; at = Get-Now }))
    [void](Try-Brain 'now on Spotify' (Steps @{ do = 'ask'; words = 'Which one?' }))
    Check 'it gets the last requests' "$([bool]($sent[0] -match 'they said: search lofi beats on YouTube'))" 'True'
    Check 'but no messages and no dictated words' "$([bool]($sent[0] -match 'secret|Rahul'))" 'False'
    Clear-All; $script:answers = Steps @{ do = 'play'; app = 'spotify'; words = 'lofi beats' }
    [void](Step-Assistant ([pscustomobject]@{ action = 'open'; app = 'spotify'; said = 'Spotify'; at = Get-Now }))
    Check 'the answer to its question goes to it' "$([bool]($sent[0] -match 'You asked: Which one')) $($did -join '|')" 'True open spotify [lofi beats]|AI spotify play lofi beats on Spotify'
    Clear-All; $script:answers = $null
    [void](Step-Assistant ([pscustomobject]@{ action = 'open'; app = 'spotify'; said = 'open Spotify'; at = Get-Now })); Check 'the next clear command does not' "$($sent.Count) $($did -join '|')" '0 open spotify'
    $script:brainPast[0].At = (Get-Now) - 1000; Check 'old requests are forgotten' "$([bool]((Get-BrainPast) -match 'search lofi beats'))" 'False'
    $hindi = -join [char[]](0x0917, 0x093E, 0x0928, 0x093E); [void](Try-Brain "$hindi $hindi" (Steps @{ do = 'nothing' })); Check 'Hindi letters arrive whole' "$([bool](($sent[0] -split ' ', 2)[1] | ConvertFrom-Json | ForEach-Object { $_.contents[0].parts[0].text.Contains($hindi) }))" 'True'
    Check 'the key is not in what is sent' "$([bool]($sent -match 'not-real'))" 'False'
    if ($script:bad) { "$($script:bad) failed"; exit 1 } else { 'all passed'; exit 0 }
}

# ---- The real Gemini, with made-up sentences: earlier requests, the sentence, what the answer must be. ----
Remove-Item function:Get-EngineKey; function Get-EngineKey { [Environment]::GetEnvironmentVariable('GEMINI_API_KEY', 'User').Trim() }
if ($Model) { $script:BrainModels = @($Model) }
$h = -join [char[]](0x0907, 0x0938, 0x0915, 0x0947, 0x0020, 0x0932, 0x093F, 0x0930, 0x093F, 0x0915, 0x094D, 0x0938, 0x0020, 0x0926, 0x093F, 0x0916, 0x093E, 0x0913)   # "show its lyrics"
$imagine = 'played "Believer Imagine Dragons" in spotify'; $lofi = 'searched for "lofi beats" in youtube'
$rows = @(
    @($imagine, 'play something new by them', '^play spotify (?!.*believer).*imagine dragons'), @($imagine, 'unka koi aur gaana lagao', '^play spotify (?!.*believer).*imagine dragons'),
    @($lofi, 'search the same on Spotify', '^(search|play) spotify .*lo-?fi'), @($lofi, 'ab wahi cheez Brave pe dhundo', '^search brave .*lo-?fi'), @($lofi, 'no I meant on Spotify', '^(search|play) spotify .*lo-?fi'),
    @('opened calculator; opened spotify', 'close the first one', '^close calculator'), @('opened calculator; opened paint', 'close both', '^close (calculator.*close paint|paint.*close calculator)'),
    @('opened calculator; opened paint', 'dono band kar do', '^close (calculator.*close paint|paint.*close calculator)'), @('played "Kesariya" in spotify', $h, '^lyrics'),
    @('played "Kesariya" in spotify', 'play it on YouTube instead', '^((close|pause) spotify \+ )?play youtube .*(kesariya|\{song\})'), @('', 'play this song on YouTube', '^play youtube .*\{song\}'),
    @('', 'who sings this', '^current_song'), @('', 'ye gaana kiska hai', '^current_song'), @('', 'what is the name of this song', '^current_song'),
    @('', 'what is the capital of Australia', '^answer .*canberra'), @('you said: Tokyo is the capital of Japan.', 'and what about France', '^answer .*paris'), @('', 'Bharat ka pehla pradhan mantri kaun tha', '^answer .*nehru'),
    @('', 'how many days are in a leap year', '^answer .*366'), @('', 'tell me a joke', '^answer .{15,}'), @('', 'thank you so much', '^(answer|nothing)'),
    @('', 'what time is it', '^date_time'), @('', 'aaj kya tareekh hai', '^date_time'), @('', "what's the weather today", '^weather'), @('', 'who won the match yesterday', '^(search brave|ask)'),
    @('', 'what is the price of gold', '^search brave .*gold'), @('', 'I am bored', '^(play|ask|answer)'), @('', 'play something relaxing', '^play (spotify|youtube) \w{4,}'), @('', 'kuch accha sa gaana laga do', '^play spotify \w{4,}'),
    @('', 'I want to watch something funny', '^play youtube \w{4,}'), @('', 'play something for the gym', '^play (spotify|youtube) \w{3,}'), @('', 'play something just like this', '^(play spotify .*(something just like this|\{song\})|play|ask)'),
    @('', 'play something by Adele', '^play spotify .*adele'), @('', 'play some random Arijit Singh song', '^play spotify .*arijit'), @('', 'open the thing I use for writing', '^(open (word|notepad)|ask)'),
    @('', 'I want to draw', '^open paint'), @('', 'I need to do some maths', '^open calculator'), @('', 'I want to make a presentation', '^open powerpoint'), @('', 'take a picture of me', '^camera +photo'),
    @('', 'turn off the wifi', '^laptop +wifi off'), @('', 'set a timer for 5 minutes', '^timer .*300'), @('', 'make the laptop sleep', '^laptop +sleep'), @('', 'kal subah 6 baje ka alarm laga do', '^(cannot|open clock)'), @('', 'shut down the laptop', '^laptop +shutdown'),
    @('', 'the other one', '^(ask|nothing)'), @('', 'do that thing again', '^(ask|nothing)'), @('', 'blah blah whatever', '^(ask|nothing)'), @('', 'scroll down a little', '^page .*down0'), @($lofi, 'skip the ad', '^page .*skip ad'), @($lofi, 'like this video', '^screen_task'),
    @('', 'go back to the last page', '^page .*back'), @('', 'pause the music and open YouTube', '^pause.*open youtube'), @('', "I can't hear it properly", '^louder'), @('', 'awaaz bahut zyada hai', '^quieter'), @('volume 40', 'put it back to where it was at 70', '^volume_to  ?70'),
    @('', 'play the new video of Tanmay Bhat', '^play youtube .*tanmay.*latest video'), @('', 'play read by see the mout', '^play spotify .*red.*seedhe maut'), @('', 'put the match on', '^(play hotstar|open hotstar|ask|search)'), @('', 'play Stranger Things', '^play netflix'),
    @('you asked: Do you want it on Spotify or YouTube?; they said: play the song Perfect', 'the second one', '^play youtube .*perfect'), @('', 'open Hotstar and Spotify', '^open (hotstar.*open spotify)'),
    @($imagine, 'play one more song by them', '^play spotify (?!.*believer)(?=.*imagine dragons).{22,}'), @('played "Skyfall Adele" in spotify', 'play one more song by Jupiter', '^play spotify (?!.*jupiter)'), @('', 'play random song by Adele', '^play spotify (?=.*adele).{13,}'),
    @($imagine, 'start a jam', '^(screen_task spotify|ask|cannot)'), @($imagine, "open Spotify's queue", '^screen_task spotify'), @('', "open Veritasium's YouTube page", '^channel .*veritasium'), @('', 'close Wikipedia', '^close brave .*wikipedia'),
    @('muted the sound', 'mute Spotify, not the laptop', '^(unmute \+ )?mute spotify'), @('', 'I want the in-app sound of Spotify to be 20', '^volume_to spotify.*20'), @('', 'I want the volume to be 20', '^volume_to  ?20'), @('', 'open Wikipedia', '^search brave .*wikipedia'),
    # Quick things in words that no rule knows
    @('', 'I want to see the part at about one and a half hours', '^go_to_time +5400'), @('', 'I missed what he just said', '^skip_back'), @('', 'the screen is hurting my eyes', '^laptop +darker'),
    @('', 'get rid of all these windows', '^window +show desktop'), @('', 'I want to read further down', '^page .*down'), @('', 'I closed that page by accident, bring it back', '^page .*reopen tab'),
    @('', 'the letters are too tiny', '^page .*zoom in'), @('', 'I want to read what they are saying in the video', '^page .*subtitles on'), @('', 'mix up the order of my songs', '^shuffle_on'),
    @('', 'I want this song over and over', '^repeat_one'), @('', 'how long will my laptop last', '^laptop +battery'), @('', 'save what is on my screen as an image', '^laptop +screenshot'),
    @('', 'make a video of me talking', '^camera +start recording'), @('', 'I do not want to see the song words anymore', '^lyrics_close'), @('', 'take me to the videos I saved for later', '^youtube_page .*later'),
    @('', 'I am cooking eggs, tell me when ten minutes are over', '^timer .*600'), @('', 'will I need a jacket in Shimla tomorrow', '^weather .*shimla.*1'), @('', 'I want this window on the left half', '^window .*left'),
    @('', 'I am going away, lock everything up', '^laptop +lock'), @('', 'I want to connect my headphones, bluetooth please', '^laptop +bluetooth on'), @('', 'I am so tired today', '^(answer|ask|nothing|play)'), @('', 'call my mom', '^(cannot|ask)'),
    @('', 'show me how I look', '^(?!camera)'), @('', 'play this video faster', '^(screen_task|cannot)'),
    # Titles with words that look vague: they must stay as they were said.
    @('', 'play Another Love on Spotify', '^play spotify .*another love'), @('', 'play Another One Bites the Dust on YouTube', '^play youtube .*another one bites the dust'),
    @('', 'play Dusra Mauka on Spotify', '^play spotify .*dusra mauka'), @('', 'play the song Previous Life', '^play spotify .*previous life'), @($imagine, 'play Somebody Else on Spotify', '^play spotify .*somebody else'),
    @($lofi, 'play Kuch Kuch Hota Hai on YouTube', '^play youtube .*kuch kuch hota hai'), @('', 'play Let It Be on Spotify', '^play spotify .*let it be'), @($imagine, 'play Someone Like You', '^play spotify .*someone like you')
)
$right = 0; $helped = 0; $times = @(); $n = 0
foreach ($row in $rows | Where-Object { $_[1] -match $Only }) {
    $script:brainPast.Clear(); $script:brainAsked = $null; foreach ($p in ($row[0] -split '; ')) { if ($p) { Add-BrainPast $p } }
    $script:called = 0; ${function:Start-BrainCall} = { param($Model, $Body) $script:called++; & $script:realCall $Model $Body }; $t = [Diagnostics.Stopwatch]::StartNew()
    $steps = @(Get-BrainSteps $row[1]); $s = $t.Elapsed.TotalSeconds; $n++; if ($script:called -gt 1) { $helped++ }
    $got = (@($steps | Where-Object { $_ } | ForEach-Object { "$($_.do) $($_.app) $($_.words)$(if ($null -ne $_.level) { $_.level })".Trim() }) -join ' + ')
    if ($steps) { $times += $s }
    if ($got -match "(?i)$($row[2])") { $right++ } else { "wrong: [$($row[0])] `"$($row[1])`" -> $(if ($got) { $got } else { $script:brainWhy })" }
    $script:brainRest = 0.0
    $left = $Pause - $t.ElapsedMilliseconds; if ($left -gt 0) { Start-Sleep -Milliseconds $left }
}
$sorted = @($times | Sort-Object)
"$($script:BrainModels -join ', then '): $right of $n right, answered $($times.Count), the second model was asked $helped times; middle $([math]::Round($sorted[[int]($sorted.Count / 2)], 1)) s, 9 of 10 within $([math]::Round($sorted[[int]($sorted.Count * 0.9) - 1], 1)) s"
