# Jupiter, a voice assistant for Windows. Start it from PowerShell:
#   powershell -ExecutionPolicy Bypass -File assistant.ps1
#
#   -ListMics    show the microphones and their numbers
#   -Mic 2       use microphone number 2 (without it: the laptop's own microphone)
#   -LearnVoice  learn your voice again. It answers only to that voice, and only after its name, "Jupiter"
#   -AnyVoice    answer to everybody who says its name
#   -AskFirst    ask for a yes before every AI task (without it: only before sending, deleting, buying and the like)
#   -NoBrain     never ask Google Gemini what a sentence means (AI tasks on the screen still use it)
#   -DryRun      listen, but only say what would be done
#   -LoadOnly    define the functions and stop (used by test_assistant.ps1)
#
# Speech is recognized on this computer. The engine's own questions before a step that sends, deletes or pays always stay.
param([switch]$ListMics, [int]$Mic = -1, [switch]$DryRun, [switch]$LearnVoice, [switch]$AnyVoice, [switch]$AskFirst, [switch]$NoBrain, [switch]$LoadOnly)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot

. (Join-Path $here 'apps.ps1')
. (Join-Path $here 'quick.ps1')
. (Join-Path $here 'engine.ps1')
. (Join-Path $here 'whatsapp.ps1')
. (Join-Path $here 'media.ps1')
. (Join-Path $here 'brain.ps1')
. (Join-Path $here 'speak.ps1')
. (Join-Path $here 'helper.ps1')
$script:AssistantDryRun = [bool]$DryRun

$YES_SECONDS = 25   # how long a question waits for its yes
$OLD_SECONDS = 20   # a command older than this is dropped

$script:pending = $null      # the task that waits for a yes
$script:resultBox = $null    # the small window with the last result
$script:ignoreBefore = 0.0   # words spoken before this time are dropped
$script:queue = $null        # the listener's output lines
$script:next = $null         # a request that came while the engine worked, and takes its place
$script:working = $null      # the task the engine works on now
$script:after = $null        # full screen or lyrics, asked for while Jupiter worked: done when it has finished
$script:lastTask = $null     # the one before that
$script:quietFile = $null    # while this file exists the listener prints no "Listening..." lines

$script:logFile = $null      # what was asked and what happened, on this computer only

# Never the words that were typed, and never talk that was not a command.
function Write-Log([string]$text) {
    if (-not $script:logFile) { return }
    try { [IO.File]::AppendAllText($script:logFile, "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $text`r`n", [Text.Encoding]::UTF8) } catch { }
}
function Get-CommandText($cmd) {
    switch ([string]$cmd.action) {
        'open' { "open $(if ($cmd.site) { $cmd.site } else { $cmd.app })$(if ($cmd.page) { ", page $($cmd.page)" })$(if ($cmd.query) { ' and search (words not saved)' })" }
        'close' { "close $(if ($cmd.site) { $cmd.site } else { $cmd.app })" }
        'media' { "$($cmd.do -join ', ')$(if ($cmd.app) { " ($($cmd.app))" })" }
        'screen' { "full screen $(if ($cmd.on) { 'on' } else { 'off' })$(if ($cmd.app) { " ($($cmd.app))" })" }
        'page' { "on the page: $($cmd.do)$(if ($cmd.app) { " ($($cmd.app))" })" }
        'window' { "window: $($cmd.do)$(if ($cmd.app) { " $($cmd.app)" })" }
        'laptop' { "laptop: $($cmd.do)" }
        'camera' { "camera: $($cmd.do)" }
        'timer' { "$(if ($cmd.kind) { $cmd.kind } else { 'timer' }): $($cmd.do)$(if ($cmd.label) { ' (words not saved)' })" }
        'note' { "list: $($cmd.do) (words not saved)" }
        'file' { "file: $($cmd.do) (name not saved)" }
        'weather' { "weather: $($cmd.do)" }
        'routine' { "routine: $($cmd.do)" }
        'own' { "$($cmd.do)" }
        'learn' { "learn: $($cmd.do) (words not saved)" }
        'setting' { "setting: $($cmd.what) $(if ($cmd.what -eq 'name') { '(not saved here)' } else { $cmd.value })" }
        'lyrics' { "$(if ($cmd.off) { 'close the ' })lyrics$(if ($cmd.app) { " in $($cmd.app)" }) (words not saved)" }
        'pick' { "play video $($cmd.n) of the page" }
        'unclear' { "not clear: $($cmd.heard)" }
        'openwrite' { "open $($cmd.app) and write (words not saved)" }
        'folder' { "open folder $($cmd.folder)" }
        'write' { 'write (words not saved)' }
        'edit' { "$($cmd.edit)" -replace '_', ' ' }
        'task' { 'a Jupiter task' }
        'unknown_app' { "open $($cmd.heard)" }
        'think' { "what was meant: $($cmd.said)" }
        'show' { "$($cmd.kind) (words not saved)" }
        default { "$($cmd.action)" }
    }
}

function Get-Now { ([DateTime]::UtcNow - [DateTime]'1970-01-01').TotalSeconds }
# $logAs: what the log gets instead, when the text has words from the person's own apps.
# Yellow is a problem or a question: that is also said aloud, but never such words. -Quiet: only on the screen.
function Write-Note([string]$text, [string]$color = 'Gray', [string]$logAs, [switch]$Quiet) {
    Write-Host "  $text" -ForegroundColor $color
    Write-Log "   $(if ($logAs) { $logAs } else { $text })"
    if ($color -eq 'Yellow' -and -not $logAs -and -not $Quiet) { Invoke-Speech (Get-Regret $text) }
}

# The other files answer with text, or with an object that has Ok and Message, and Say when other words are said aloud.
# -Answer: the person asked for this, so it is said aloud too.
function Show-Result($result, [switch]$Answer) {
    foreach ($r in @($result)) {
        if ($null -eq $r) { continue }
        if ($r -is [string]) { Write-Note $r }
        elseif ($r.PSObject.Properties['Message']) {
            Write-Note $r.Message $(if ($r.Ok) { 'Green' } else { 'Yellow' }) $r.LogAs -Quiet:([bool]$r.Say)
            if ($r.Say) { $say = if ($r.Ok) { $r.Say } else { Get-Regret $r.Say }; if ($r.Long) { Invoke-Speech $say 600 } else { Invoke-Speech $say } } elseif ($Answer -and $r.Ok) { Invoke-Speech $r.Message }
        }
    }
}

function Get-AppData {
    if (-not $script:appData) {
        $script:appData = [IO.File]::ReadAllText((Join-Path $here 'apps.json'), [Text.Encoding]::UTF8) | ConvertFrom-Json
    }
    $script:appData
}
function Get-AppEntry([string]$id) { (Get-AppData).apps | Where-Object { $_.id -eq $id } | Select-Object -First 1 }

# The next command from the listener, or $null. Lines that are not valid commands are skipped.
# Why it did not react to something it heard: never the words, only the reason and how loud it was.
function Write-Missed($cmd) {
    $why = switch ([string]$cmd.why) {
        'voice' { if ($cmd.margin -gt -0.25) { "the voice was not enough like yours ($($cmd.margin))" } else { 'another voice' } }
        'maybe' { "perhaps your voice ($($cmd.margin)), asked to say it again" }
        'noise' { 'no clear words' }
        'name' { 'without the name' }
        'unclear' { 'not clear enough, asked to say it again' }
        'soft' { 'too soft' }
        default { return }
    }
    Write-Log "   (heard, not done: $why; $($cmd.seconds) s, $($cmd.level) dB, room $($cmd.room) dB)"
}
function Read-Command {
    if ($script:next) { $c = $script:next; $script:next = $null; return $c }
    $line = $null
    while ($script:queue -and $script:queue.TryDequeue([ref]$line)) {
        try { $cmd = $line | ConvertFrom-Json } catch { continue }
        if ($cmd.action -eq 'missed') { Write-Missed $cmd; continue }
        if ($cmd -and $cmd.PSObject.Properties['action'] -and $cmd.PSObject.Properties['at']) { return $cmd }
    }
    $null
}

# Every yes and no spoken since the last look, with its time. "Stop" is a no. Engine.ps1 decides what they answer.
# A new request ends the run and comes next. The player and the volume do not disturb it. What is typed into the window in
# front waits: the engine may be in the middle of something there.
$TOLD = 'time', 'date', 'battery', 'wifi', 'bluetooth'   # of the laptop: an answer, so it is said aloud
$POWER = 'sleep', 'shutdown', 'restart'   # only after a yes, and then after a countdown
$INSTEAD = 'open', 'close', 'openwrite', 'folder', 'task', 'pick', 'file', 'routine'
function Get-PlainTask([string]$task) { ($task.ToLowerInvariant() -replace "[^\w\u0900-\u097F]+", ' ').Trim() }
function Get-SpokenAnswers {
    Step-Speaking; Step-Timers -Busy
    while ($cmd = Read-Command) {
        if ($cmd.action -eq 'guest') { continue }   # not while the AI works
        if ($cmd.action -eq 'think') {   # there is no time to think in the middle of a task: what the rules made of it counts
            $first = @($cmd.rules | Where-Object { $_ })[0]
            if (-not $first) { Write-Note "Jupiter is still working, so I skipped: $($cmd.said). Say it again when it has finished." 'Yellow'; continue }
            $first | Add-Member at $cmd.at -Force; $first | Add-Member said $cmd.said -Force
            $cmd = $first
        }
        if ($cmd.action -in $INSTEAD) {
            if ((Get-Now) - $cmd.at -gt $OLD_SECONDS) { continue }
            if ($cmd.action -eq 'task' -and $script:working -and (Get-PlainTask $cmd.task) -eq (Get-PlainTask $script:working)) {
                Write-Note 'Jupiter is already working on that.' 'Cyan'
                continue
            }
            $script:next = $cmd
            [pscustomobject]@{ Answer = 'other'; At = [double]$cmd.at }
            return
        }
        if ($cmd.action -eq 'media') { Write-Log (Get-CommandText $cmd); Invoke-Player $cmd -Busy }
        elseif ($cmd.action -eq 'unclear') { Write-Unclear $cmd }
        elseif ($cmd.action -eq 'unknown_app') { Write-Unknown $cmd }
        elseif ($cmd.action -eq 'laptop' -and $cmd.do -in $POWER) { $script:after = $cmd; Write-Note 'I ask you about that when Jupiter has finished.' 'Cyan' }
        elseif ($cmd.action -eq 'laptop') { Write-Log (Get-CommandText $cmd); Show-Result (Invoke-Laptop -Do $cmd.do) -Answer:($cmd.do -in $TOLD) }
        elseif ($cmd.action -eq 'timer') { Write-Log (Get-CommandText $cmd); Show-Result (Invoke-Timer $cmd) }
        elseif ($cmd.action -in 'note', 'weather') { Write-Log (Get-CommandText $cmd); Show-Result $(if ($cmd.action -eq 'note') { Invoke-Note $cmd } else { Invoke-Weather $cmd }) }
        elseif ($cmd.action -eq 'setting') { Write-Log (Get-CommandText $cmd); Show-Result (Set-AssistantSetting $cmd.what $cmd.value) }
        elseif ($cmd.action -in 'screen', 'lyrics', 'page', 'window', 'camera') { $script:after = $cmd; Write-Note "I do that when Jupiter has finished: $(Get-CommandText $cmd)." 'Cyan' }
        elseif ($cmd.action -in 'stop', 'no') { $script:stopped = $true; [void](Stop-Ringing); [pscustomobject]@{ Answer = 'no'; At = [double]$cmd.at } }
        elseif ($cmd.action -eq 'yes') { [pscustomobject]@{ Answer = 'yes'; At = [double]$cmd.at } }
        elseif ($cmd.action -ne 'called') { Write-Note "Jupiter is still working, so I skipped: $(Get-CommandText $cmd). Say it again when it has finished." 'Yellow' }
    }
}

# Pause, next, volume: done at once. What no player answered to, the AI may do on the screen, if there is a window for it.
function Invoke-Player($cmd, [switch]$Busy) {
    $id = [string]$cmd.app
    $entry = if ($id) { Get-AppEntry $id }
    $program = if ($entry) { @($entry.windows | ForEach-Object { [regex]::Escape([IO.Path]::GetFileNameWithoutExtension($_)) }) -join '|' }
    # The sound of a page is the sound of its browser.
    $title = if ($entry.launch.in) { (Get-AppEntry $entry.launch.in).title } else { [string]$entry.title }
    $r = Invoke-Media -Do $cmd.do -Program $program -Title $title
    if ($r.Message) { Write-Note $r.Message $(if ($r.Ok) { 'Green' } else { 'Yellow' }) }
    if (-not $r.Left) { return }
    if (-not $Busy -and @($r.Left).Count -eq 1 -and $r.Left[0] -in 'next', 'previous' -and $id -in '', 'youtube', 'brave') {   # Shorts have buttons of their own
        $s = Invoke-Page -Do "$($r.Left[0]) short"
        if ($s.Ok) { Show-Result $s; return }
    }
    $open = @(Get-AssistantWindows | Where-Object { (Get-AppEntry $_.AppId).whole -and (-not $id -or $_.AppId -eq $id) })
    if ($Busy -or -not $open) { Write-Note 'I found no player for that.' 'Yellow'; return }
    $say = @{ play = 'continue playing'; pause = 'pause it'; next = 'go to the next one'; previous = 'go back to the previous one' }
    # What a jump in the video needs is a player that allows it. The AI would only guess on the bar.
    if (@($r.Left) -match '^seek') { Write-Note 'I found no video or song that lets me jump to another place.' 'Yellow'; return }
    $task = if (@($cmd.do).Count -eq 1) { [string]$cmd.task } else { @($r.Left | ForEach-Object { if ($say[$_]) { $say[$_] } else { $_ } }) -join ' and ' }
    Write-Note 'No player answered, so the AI looks for the button.' 'Cyan'
    Request-Engine ([pscustomobject]@{ action = 'task'; task = $task; app = $id; query = ''; at = $cmd.at })
}
# Lyrics open in Spotify when it plays, or when it is named. Spotify shows them only for the song that it has now.
function Open-Lyrics($cmd) {
    $song = Get-MediaSong 'spotify'
    $said = [string]$cmd.song
    if ($cmd.app -eq 'brave') { $query = if ($song.Title) { "$($song.Title) $($song.Artist) lyrics" } else { '' } }   # "open the lyrics in Brave"
    else {
        $here = $cmd.app -eq 'spotify' -or $song.Playing -or (-not $said -and $song.Title)
        if ($here -and (-not $said -or ($song.Title -and (Test-SameSong $said $song.Title $song.Artist)))) { Show-Result (Show-Lyrics); return }
        if ($here) { Write-Note 'Spotify shows lyrics only for the song it plays now, and that is another one. So I search for them in Brave.' 'Cyan' }
        $query = [string]$cmd.query
    }
    if (-not $query -or (-not $said -and $cmd.app -ne 'brave')) { Write-Note 'No song is playing in Spotify. Say which one, for example: "Jupiter, open lyrics of Believer".' 'Yellow'; return }
    Show-Result (Open-App -Id 'brave' -Query $query)
}
function Write-Unknown($cmd) {
    $name = [string]$cmd.heard
    $blocked = (Get-AppData).blocked | Where-Object { $_.title -eq $name -or $_.say -contains $name.ToLowerInvariant() } | Select-Object -First 1
    if ($blocked) { Write-Note "$($blocked.title) is blocked to protect your information: $($blocked.why)." 'Yellow' }
    else { Write-Note "`"$name`" is not in the list of apps I may open." 'Yellow' }
}
# "Play X on YouTube" without the AI: the results, then the first video. "X's latest video": the newest one of X's channel.
# $true when it is done. Otherwise the AI goes on from the page that is open.
function Start-Video($cmd) {
    $words = [string]$cmd.query
    if ($cmd.app -ne 'youtube' -or $cmd.site -or -not $words) { return $false }
    if ($cmd.channel) {   # "open X's YouTube page"
        $o = Open-App -Id 'youtube' -Query $words -New ([string]$cmd.new)
        if (-not $o.Ok) { Show-Result $o; return $true }
        Show-Result (Open-Video -Channel -Page)
        return $true
    }
    $rest = ([string]$cmd.task).Replace($words, ' ')
    # Words to look up on YouTube always mean playing here ("watch", "open", "put on", Hindi), unless there is more to do. The last two are "aur" and "phir".
    if ($rest -match '(?i)\b(and|aur|then|phir|second|third|full|tell|read|find|search|look|comment|comments|like|subscribe)\b|\u0914\u0930|\u092B\u093F\u0930') { return $false }
    $new = "(?i)('s|\u2019s| ka| ki| ke)?\s+(most )?(recent|latest|newest|new|naya|nayi)( (video|videos|episode|upload|vlog))?\s*$"
    $channel = $words -match $new
    if ($channel) { $words = $words -replace $new, '' }
    $words = $words.Trim(' ', ',', '.')
    Write-Log "   in YouTube, without the AI: $(if ($channel) { 'newest video of ' })$words"
    if (-not $script:AssistantDryRun) { try { [void](Invoke-Media -Do 'pause' -Program 'brave') } catch { } }
    $o = Open-App -Id 'youtube' -Query $words -New ([string]$cmd.new)
    if (-not $o.Ok) { Show-Result $o; return $true }
    Write-Log "   $($o.Message)"
    $r = Open-Video -Number 1 -Channel:$channel
    Show-Result $r
    [bool]$r.Ok
}
# A plain sum, and "the last video I was watching": without the AI. $true when it is done.
function Start-Quick($cmd) {
    if (-not $cmd.sum -and -not $cmd.last) { return $false }
    Write-Log "   without the AI: $(if ($cmd.sum) { $cmd.sum } else { 'the video watched last' })"
    if ($cmd.last -and -not $script:AssistantDryRun) { try { [void](Invoke-Media -Do 'pause' -Program 'brave') } catch { } }
    $o = Open-App -Id $(if ($cmd.sum) { 'calculator' } else { 'youtube' }) -Reuse
    if (-not $o.Ok) { Show-Result $o; return $true }
    $r = if ($cmd.sum) { Send-Sum $cmd.sum } else { Open-LastVideo }
    Show-Result $r -Answer:([bool]$cmd.sum)
    [bool]$r.Ok
}
function Write-Unclear($cmd) {
    Write-Note "I heard `"$($cmd.heard)`", but I know no app with that name. Please say it again, for example: `"Jupiter, close Spotify`"." 'Yellow'
}

# A soft sound, so that the person knows it listens without looking at the window.
function Start-CallSound { try { [Media.SystemSounds]::Asterisk.Play() } catch { } }

# Drawing means holding the mouse button while moving. The engine's Windows client cannot do that in background mode.
function Test-Drawing([string]$task) {
    $banao = -join [char[]](0x092C, 0x0928, 0x093E, 0x0913)   # "make" in Hindi
    $task -match "(?i)\b(draw|drawing|sketch|doodle|scribble|banao|bana do)\b|$banao"
}

function Test-OwnWords([string]$task, $app) {
    # Words for somebody else, or words to write, never go into the log. The last ones are "write" and "send" in Hindi letters.
    [bool]$app.chat -or $task -match '(?i)\b(?:send|reply|message|e-?mail|mail|post|comment|write|type|text|tell|say|saying|dm|likh\w*|bhej\w*|bol\w*)\b|\u0932\u093F\u0916|\u092D\u0947\u091C'
}

# Does this task need a yes before it starts? Not for ordinary tasks. What cannot be
# undone, such as a message to somebody, still gets one: the words may have been misheard.
function Test-AskFirst([string]$task, $app, [switch]$WordsOnly) {
    $english = 'send|reply|message|e-?mail|mail|post|comment|share|delete|remove|erase|buy|order|purchase|pay|book (?:a|an|the|me|my)|subscribe|unsubscribe|follow|unfollow|submit|sign|upload|transfer|donate|cancel'
    $hinglish = 'bhej\w*|kharid\w*|hata\w*|mita\w*'
    # The same in Hindi letters: send, buy, remove, erase, message, delete, order.
    $hindi = '\u092D\u0947\u091C|\u0916\u0930\u0940\u0926|\u0939\u091F\u093E|\u092E\u093F\u091F\u093E|\u092E\u0948\u0938\u0947\u091C|\u0921\u093F\u0932\u0940\u091F|\u0911\u0930\u094D\u0921\u0930'
    ($AskFirst -and -not $WordsOnly) -or [bool]$app.chat -or $task -match "(?i)\b(?:$english|$hinglish)\b|$hindi"
}

# "Switch to video" and "start the video" mean the camera only while Camera is in front.
function Start-CameraWords([string]$Said) {
    $s = ($Said -replace '(?i)\b(please|jupiter|try again|again|now|can you|and)\b', ' ' -replace '[^\w ]', ' ' -replace '\s+', ' ').Trim()
    $do = switch -Regex ($s) {
        '(?i)^(switch|change|go) (it )?(to|into) (the )?(video|photo|picture)( mode)?$' { if ($Matches[5] -eq 'video') { 'video mode' } else { 'photo mode' }; break }
        '(?i)^(start|begin|take|record|make) (taking |recording |making )?(a |the |another )?(new )?(video|recording)$' { 'record'; break }
        '(?i)^(stop|end|finish) (taking |recording )?(a |the )?(video|recording)$' { 'stop'; break }
    }
    if (-not $do -or (Get-FrontApp -Any) -ne 'camera') { return $false }
    Write-Log "   camera is in front: $do"
    Show-Result (Invoke-Camera -Do $do)
    $true
}
function Request-Engine($cmd) {
    # "Play X" without a place means Spotify, but not while the person is on a YouTube page.
    if ($cmd.app -eq 'spotify' -and $cmd.query -and $cmd.task -notmatch '(?i)spotify|\b(songs?|music|gaana|gana|album|playlist)\b|\u0938\u094D\u092A\u0949' -and (Get-FrontApp) -eq 'youtube') {
        $cmd = [pscustomobject]@{ action = 'task'; task = [string]$cmd.task; app = 'youtube'; query = [string]$cmd.query; site = ''; at = $cmd.at }
    }
    if (-not $cmd.site -and (Start-CameraWords ([string]$cmd.task))) { return }
    if (Start-Quick $cmd) { return }
    if (Start-Video $cmd) { return }
    $ready = Test-EngineReady
    if (-not $ready.Ready) { Write-Note "Jupiter cannot run: $($ready.Why)" 'Yellow'; return }
    $id = [string]$cmd.app
    if (-not $id) {
        # No app was named: use the one in front, or the last one the assistant opened that the engine may see. Never WhatsApp: it stays there after closing.
        $id = [string](Get-FrontApp)
        if (-not $id -or $id -eq 'whatsapp' -or -not (Get-AppEntry $id).ai) {
            $open = @(Get-AssistantWindows | Where-Object { $_.AppId -ne 'whatsapp' -and (Get-AppEntry $_.AppId).ai })
            $id = if ($open) { [string]$open[-1].AppId } else { '' }
        }
    }
    if ($id -eq 'whatsapp') { Request-Chat $cmd; return }   # in the app, without the AI
    # Say no before asking anything, for example when the request names a blocked app.
    $any = @((Get-AppData).apps | Where-Object { $_.ai })[0].id
    $refusal = Get-EngineRefusal ([string]$cmd.task) $(if ($id) { $id } else { $any }) (Get-AppData)
    if ($refusal) { Write-Note $refusal 'Yellow'; return }
    if (-not $id) { Write-Log "   no app for: $(if (Test-OwnWords ([string]$cmd.task) $null) { '(words not saved)' } else { $cmd.task })"; Write-Note 'Say which app, for example: "Jupiter, work out 12 times 7 in calculator".' 'Yellow'; return }
    # Nothing is ever opened only to close something in it.
    if ($cmd.task -match '(?i)^(please )?(close|quit|exit)\b|\bband (karo|kar do)\W*$' -and -not @(Get-AssistantWindows | Where-Object { $_.AppId -eq $id })) {
        Write-Note "$((Get-AppEntry $id).title) is not open, so there is nothing to close." 'Yellow'
        return
    }
    $app = Get-AppEntry $id
    if (-not $app -or -not $app.ai) { Write-Note 'Jupiter may not use that app, because it can show personal information.' 'Yellow'; return }
    if ($id -eq 'paint' -and (Test-Drawing $cmd.task)) {
        Write-Note 'Jupiter cannot draw in Paint: here it can click and type, but not hold the mouse button and move it.' 'Yellow'
        return
    }
    if (Test-EngineOtherWindows $id) {
        $why = "You have another $($app.title) window open, and Jupiter could show it to Gemini."
        $free = if ($app.launch.kind -eq 'browser') { (Get-AppData).apps | Where-Object { $_.ai -and $_.launch.kind -eq 'browser' -and $_.id -ne $id -and -not (Test-EngineOtherWindows $_.id) } | Select-Object -First 1 }
        if ($free) { Write-Note "$why Close it first, or ask for the same thing in $($free.title)." 'Yellow' }
        elseif ($app.closeAny) { Write-Note "$why Say `"Jupiter, close $($app.title)`" first." 'Yellow' }
        else { Write-Note "$why Close it first." 'Yellow' }
        return
    }
    $ask = Test-AskFirst ([string]$cmd.task) $app
    Write-Log "   $(if ($ask) { 'asked for a yes' } else { 'started at once' }), in $($app.title): $(if (Test-OwnWords ([string]$cmd.task) $app) { '(words not saved)' } else { $cmd.task })"
    $seen = if (-not $app.whole) { 'that window' } elseif ($app.launch.kind -eq 'app') { $app.title } else { 'your open Brave windows' }
    if (-not $ask) {
        Write-Host "`n  Jupiter does this in $($app.title):" -ForegroundColor Cyan
        Write-Host "    $($cmd.task)" -ForegroundColor White
        Write-Host "  Pictures of $seen go to Google Gemini.`n" -ForegroundColor Cyan
        $script:pending = [pscustomobject]@{ Task = [string]$cmd.task; App = $id; Title = $app.title; Query = [string]$cmd.query; Site = [string]$cmd.site; New = [string]$cmd.new; Box = $null; AskedAt = Get-Now }
        Start-Pending
        return
    }
    $box = Show-Box "Start Jupiter in $($app.title)?" "$($cmd.task)`n`nPictures of $seen go to Google Gemini." ($YES_SECONDS + 5) -Question
    Write-Host "`n  Jupiter wants to do this in $($app.title):" -ForegroundColor Cyan
    Write-Host "    $($cmd.task)" -ForegroundColor White
    Write-Host "  Pictures of $seen go to Google Gemini. Say `"yes do it`" or `"no`", or click in the small window.`n" -ForegroundColor Cyan
    $script:pending = [pscustomobject]@{ Task = [string]$cmd.task; App = $id; Title = $app.title; Query = [string]$cmd.query; Site = [string]$cmd.site; New = [string]$cmd.new; Box = $box; AskedAt = Get-Now }
    Invoke-Speech "Shall I do that in $($app.title)?"
}

# A WhatsApp message in the desktop app: the words are written first, so the person sees them in the right chat. Then the question.
# The log gets neither the name nor the words.
# The log keeps 15 days. A line without a date belongs to the one before it.
function Remove-OldLog([string]$File, [int]$Days = 15) {
    if (-not (Test-Path -LiteralPath $File)) { return }
    try {
        $all = [IO.File]::ReadAllLines($File, [Text.Encoding]::UTF8); $from = (Get-Date).AddDays(-$Days).ToString('yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture)
        $old = $false
        $keep = @(foreach ($l in $all) { if ($l -match '^\W?(\d{4}-\d\d-\d\d) \d\d:') { $old = [string]::CompareOrdinal($Matches[1], $from) -lt 0 }; if (-not $old) { $l } })
        if ($keep.Count -gt 40000) { $keep = $keep[-30000..-1] }   # about 2 MB, only if something writes far too much
        if ($keep.Count -lt $all.Count) { [IO.File]::WriteAllLines($File, [string[]]$keep, [Text.Encoding]::UTF8) }
    } catch { }
}
$script:lastChat = $null   # the chat that was opened last, for "text him": the name stays in memory only
function Request-Chat($cmd) {
    $to = [string]$cmd.to; $self = $cmd.who -eq 'self'
    if ($self) {
        $to = [string](Get-Setting 'name' '')
        if (-not $to) { Write-Note 'To find your own chat I need your name as it is in WhatsApp. Say, for example: "Jupiter, my name is Sam".' 'Yellow' '(WhatsApp: the own chat, but no name is set)'; Invoke-Speech 'Please tell me your name first.'; return }
    }
    if ($cmd.who -eq 'last' -and $script:lastChat -and (Get-Now) - $script:lastChat.At -lt 300) { $to = $script:lastChat.Name; $self = $script:lastChat.Self }
    if (-not $to -and $cmd.who) {
        Write-Note 'To whom? Say it in one go. For example: "Jupiter, tell Neha on WhatsApp that I am late", or "Jupiter, message myself buy milk".' 'Yellow' $(if ($cmd.who -eq 'last') { '(WhatsApp: "him", "her" or no name, and no chat was open)' } else { '(WhatsApp: a message, but not to whom and what)' })
        Invoke-Speech 'To whom? Please say the name and the message in one go.'
        return
    }
    if (-not $to) {
        Write-Note 'In WhatsApp I can write to one person and open a chat. For example: "Jupiter, tell Neha on WhatsApp that I am late", or "Jupiter, open the chat with Neha".' 'Yellow' '(WhatsApp: this way of asking is not known)'
        Invoke-Speech 'In WhatsApp I can write to one person, or open a chat.'
        return
    }
    $text = [string]$cmd.text
    if (-not $script:AssistantDryRun) { Write-Note 'I am looking for the chat. Please leave the mouse and the keyboard for a moment.' 'Cyan' }
    try { $chat = Start-ChatMessage $to $text $cmd.also -Self:$self } catch { $chat = [pscustomobject]@{ Ok = $false; Message = "I could not do that in WhatsApp: $($_.Exception.Message)" } }
    if ($chat.Would) { Write-Note $chat.Would 'Cyan' '(a WhatsApp message; words not saved)'; return }
    $script:ignoreBefore = Get-Now
    if (-not $chat.Ok) { Write-Note $chat.Message 'Yellow' "(WhatsApp: $(if ($chat.Log) { $chat.Log } else { 'an error' }); name and words not saved)"; Show-Box 'WhatsApp' $chat.Message 10 | Out-Null; Invoke-Speech $chat.Message; return }
    $script:lastChat = [pscustomobject]@{ Name = ([string]$chat.Name -replace '\s*\(\w{3}\)\s*$', ''); Self = $self; At = Get-Now }
    $whom = if ($self) { 'yourself' } else { $chat.Name }
    if (-not $chat.Text) {
        $t = if ($cmd.call) { "The chat with $whom is open. To call, click the phone at the top." } else { "The chat with $whom is open." }
        Write-Note $t 'Green' '(WhatsApp: a chat is open)'; Invoke-Speech $t; return
    }
    $box = Show-Box "Send this to ${whom}?" $chat.Text ($YES_SECONDS + 5) -Question
    Write-Note "Send this to ${whom}? Say `"yes`" or `"no`", or click in the small window." 'Cyan' '(WhatsApp: written, asked for a yes; name and words not saved)'
    $script:pending = [pscustomobject]@{ Chat = $chat; Title = 'WhatsApp'; Box = $box; AskedAt = Get-Now }
    Invoke-Speech "Send this to ${whom}?"
}
function Send-Pending($Chat) {
    try { $r = Send-ChatMessage $Chat } catch { $r = [pscustomobject]@{ Ok = $false; Message = "I could not send it: $($_.Exception.Message)" } }
    Write-Note $r.Message $(if ($r.Ok) { 'Green' } else { 'Yellow' }) $(if ($r.Ok) { '(WhatsApp: sent)' } else { '(WhatsApp: not sent)' })
    Invoke-Speech $r.Message
}
# What is said when the question got a no, or no answer. A message is taken out of the box again.
function Write-Dropped($p, [switch]$Quiet) {
    if (-not $p.Chat) { Write-Note $(if ($p.Power) { 'The laptop stays on.' } else { 'Jupiter was not started.' }) 'Yellow' -Quiet:$Quiet; return }
    try { $r = Clear-ChatMessage $p.Chat } catch { $r = [pscustomobject]@{ Message = 'Nothing was sent. The words may still be in the box in WhatsApp.' } }
    Write-Note $r.Message 'Yellow' '(WhatsApp: not sent)'
}

# The small window in the corner. It is only a help, so the assistant also works without it.
function Show-Box([string]$title, [string]$text, [int]$seconds, [switch]$Question) {
    if ($script:AssistantDryRun) { return }
    try { Show-EngineNote $title $text $seconds -Question:$Question } catch { }
}
function Clear-Pending {
    if ($script:pending -and $script:pending.Box) { $script:pending.Box.Dispose() }
    $script:pending = $null
}
# A click in the small window counts like a spoken yes or no. True when there was one.
function Test-Click {
    $answer = if ($script:pending -and $script:pending.Box) { $script:pending.Box.Answer }
    if ($answer -eq 'yes') { Write-Log 'yes (clicked)'; [void](Start-Answered) }
    elseif ($answer -eq 'no') { Write-Log 'no (clicked)'; $p = $script:pending; Clear-Pending; Write-Dropped $p -Quiet }
    [bool]$answer
}

# Sleep, shut down, restart: a yes first, then ten seconds in which "stop" still ends it.
$script:countdown = $null
$PowerWords = @{ sleep = 'put the laptop to sleep'; shutdown = 'shut down the laptop'; restart = 'restart the laptop' }
function Request-Power([string]$Do) {
    $what = $PowerWords[$Do]
    $more = if ($Do -ne 'sleep') { ' Save your work first.' }
    $box = Show-Box "$($what.Substring(0, 1).ToUpper())$($what.Substring(1))?" "Timers do not ring then.$more" ($YES_SECONDS + 5) -Question
    Write-Note "Shall I $what`?$more Say `"yes do it`" or `"no`", or click in the small window." 'Cyan'
    $script:pending = [pscustomobject]@{ Power = $Do; Box = $box; AskedAt = Get-Now }
    Invoke-Speech "Shall I $what`?$more"
}
function Start-Countdown([string]$Do) {
    Write-Note "I $($PowerWords[$Do]) in 10 seconds. To end this, say `"stop`"." 'Cyan'
    $script:countdown = @{ Do = $Do; At = (Get-Now) + 10; Box = Show-Box "I $($PowerWords[$Do]) in 10 seconds" 'To end this, say "stop", or click here.' 11 }
    Invoke-Speech "I $($PowerWords[$Do]) in 10 seconds. Say stop to end this."
}
# $true when a countdown was ended.
function Stop-Countdown {
    if (-not $script:countdown) { return $false }
    if ($script:countdown.Box) { $script:countdown.Box.Dispose() }
    $script:countdown = $null
    $true
}
function Step-Countdown {
    if (-not ($c = $script:countdown)) { return }
    if ((Get-Now) -ge $c.At) {
        [void](Stop-Countdown)
        if ($c.Do -eq 'sleep') { try { [void](Invoke-Media -Do 'pause') } catch { }
            Invoke-Speech 'Good night.'   # said to the end first, or it is cut off, and goes on when the laptop wakes up
            for ($i = 0; $i -lt 30 -and (Test-Speaking); $i++) { Start-Sleep -Milliseconds 100 }
        }
        Show-Result (Invoke-Laptop -Do $c.Do)
    }
    elseif ($c.Box -and $c.Box.Gone) { [void](Stop-Countdown); Write-Note 'The laptop stays on.' }
}

function Start-Pending {
    $p = $script:pending
    Clear-Pending
    if ($p.Power) { Start-Countdown $p.Power; return }
    if ($p.Chat) { Send-Pending $p.Chat; return }
    if ($script:resultBox) { $script:resultBox.Dispose(); $script:resultBox = $null }   # it could cover what the engine has to click
    if ((Get-AppEntry $p.App).whole) {
        # A new video must not start while the old one still plays.
        if (($p.Query -and (Get-AppEntry $p.App).launch.tab -or $p.Site) -and -not $script:AssistantDryRun) { try { [void](Invoke-Media -Do 'pause' -Program 'brave') } catch { } }
        # The window that is open will do, unless there is something to look for: then its results open.
        $opened = @(Open-App -Id $p.App -Query $p.Query -Site $p.Site -New $p.New -Reuse)
        Show-Result $opened
        if (-not $opened -or -not $opened[-1].Ok) { return }
    }
    elseif (-not (Get-AssistantWindows | Where-Object { $_.AppId -eq $p.App })) {
        Show-Result (Open-App -Id $p.App)
        if (-not $script:AssistantDryRun) { Start-Sleep -Milliseconds 1500 }
    }
    Write-Note 'Jupiter is working. Say "stop" to stop it, or press Esc twice.' 'Cyan'
    if ($script:quietFile) { Set-Content -LiteralPath $script:quietFile '' }
    $script:working = $p.Task; Set-DotWorking $true
    try {
        $result = Invoke-Engine -Task $p.Task -App $p.App -Heard { Get-SpokenAnswers }
        Show-Result $result
        if ($result.Message -like 'Jupiter was stopped*') { $script:stopped = $true }   # also by Esc
        if ($script:next) { $script:after = $null; return }   # the new request says how it goes on
        if (-not $script:AssistantDryRun) { Start-CallSound }
        $script:resultBox = Show-Box "Jupiter, in $($p.Title)" ($result.Message -replace '^Jupiter: ', '') 10
    } finally {
        $script:lastTask = $script:working
        $script:working = $null; Set-DotWorking $false
        $script:ignoreBefore = Get-Now
        if ($script:quietFile) { Remove-Item -LiteralPath $script:quietFile -ErrorAction SilentlyContinue }
        if ($script:after -and -not $script:next) { $script:next = $script:after; $script:next | Add-Member at (Get-Now) -Force }   # it waited, so it is not old
        $script:after = $null
    }
}

# A text for the person from the brain: an answer, a question, or that something is not possible.
# What Jupiter knows about itself: its last words, the loudness or brightness before the last change, the person's name, the day.
function Invoke-Own([string]$Do) {
    switch ($Do) {
        'again' {
            if (-not $script:lastSaid) { Write-Note 'I have not said anything yet.' 'Yellow'; return }
            Write-Note $script:lastSaid 'Green' '(said again; words not saved)'
            if ($script:resultBox) { $script:resultBox.Dispose() }
            $script:resultBox = Show-Box 'Jupiter' $script:lastSaid 12
            Invoke-Speech $script:lastSaid 600
        }
        'undo level' {
            $was = $script:levelWas
            if (-not $was) { Write-Note 'I have not changed the volume or the brightness yet.' 'Yellow'; return }
            $script:lastLevel = @{ What = $was.What; At = Get-Now }
            if ($was.What -eq 'brightness') { Show-Result (Invoke-Laptop -Do "brightness $($was.Level)") } else { Show-Result (Invoke-Media -Do "volume $($was.Level)") }
        }
        'ask name' { $n = Get-Setting 'name' ''; if ($n) { Write-Note "You are $n." 'Green' '(the name; not saved)'; Invoke-Speech "You are $n." } else { Write-Note 'You have not told me. Say, for example: "Jupiter, my name is Sam".' 'Yellow' -Quiet; Invoke-Speech 'You have not told me your name yet.' } }
        'brief' { Show-Result (Get-Briefing) }
        'app' { $n = Get-FrontName; Show-Words ([pscustomobject]@{ kind = 'answer'; text = $(if ($n) { "This is $n." } else { 'No app is in front now.' }) }) }
        'song' { Show-Words ([pscustomobject]@{ kind = 'song'; text = (Get-SongText) }) }
        'redo nothing' { Write-Note 'There is nothing to repeat yet.' 'Yellow' }
        'redo no' { Write-Note 'By myself I repeat only simple things, such as the volume or "next". Please say it again in full.' 'Yellow' }
    }
}

# The person's name, where a sentence of talk.py has a place for it. Without a name the place goes.
function Get-Named([string]$Text) {
    $n = [string](Get-Setting 'name' '')
    $call = [string](Get-Setting 'title' ''); if (-not $call) { $call = $n }   # "call me sir"
    $Text = $Text -replace '(?<=\w)(?<!\b(for|to|of|with|is|are|and|by|from|about)) \{name\}(?=[.?!]|$)', ', {name}'   # Google forgets the comma, and then it is said without a pause
    $Text = if ($call) { $Text.Replace('{name}', $call) } else { $Text -replace ',? ?\{name\}', '' }
    $Text.Replace('{owner}', $(if ($n) { $n } else { 'one person' }))
}
# A problem, said politely: "I cannot ..." becomes "I am afraid I cannot ...". Only aloud; the screen and the log keep the plain text.
function Get-Regret([string]$Text) {
    if ($Text -cnotmatch '^(I (cannot|can not|could not|do not|did not|have no|have not|am not)\b|There (is|was) no\b|No (?!yes)[a-z]+ (is|was) )') { return $Text }
    $said = if ($Text -cmatch '^I ') { "I am afraid $Text" } else { "I am afraid $($Text.Substring(0, 1).ToLowerInvariant())$($Text.Substring(1))" }
    $call = [string](Get-Setting 'title' '')
    if ($call -and $said -match '^[^.?!,:"]{1,70}\.(\s|$)') { $said = "$($said.Substring(0, $said.IndexOf('.'))), $call$($said.Substring($said.IndexOf('.')))" }
    $said
}
# Once, when it hears for the first time.
function Step-Greeting {
    if ($script:greeted -or -not [Assistant.Dot]::State) { return }
    $script:greeted = $true
    $t = Get-Named "$(Get-DayHello), {name}. I am at your service."
    Write-Note $t 'Cyan' '(said hello at the start)'; Invoke-Speech $t
}
# Somebody else spoke to Jupiter. It answers and does nothing: a question that is open, and what is running, stay as they are.
function Show-Guest([string]$Do) {
    $n = [string](Get-Setting 'name' '')
    $text = switch ($Do) {
        'hi' { if ($n) { "Hi! I am Jupiter, $n's personal assistant." } else { 'Hi! I am Jupiter, a personal assistant.' } }
        'no' { if ($n) { "You are not $n. I only take $n's orders." } else { 'I do not know your voice. I only take orders from my owner.' } }
        'unsure' { "I am not sure who is speaking. $(if ($n) { "$n, if" } else { 'If' }) that is you, please say it again." }
        default { return }
    }
    Write-Note $text 'Cyan' "somebody else spoke: $Do (words not saved)"
    Invoke-Speech $text
}
function Show-Words($cmd) {
    $raw = [string]$cmd.text   # this one may go back to the brain, so without the name
    if ($cmd.kind -in 'talk', 'answer', 'ask', 'cannot') { $cmd.text = Get-Named $raw }
    $color = if ($cmd.kind -in 'answer', 'song', 'time', 'talk') { 'Green' } else { 'Yellow' }
    Write-Note $cmd.text $color "($($cmd.kind); words not saved)"
    if ($cmd.kind -eq 'talk') { Invoke-Speech $cmd.text 600 } else { Invoke-Speech $(if ($cmd.kind -eq 'cannot') { Get-Regret $cmd.text } else { $cmd.text }) }   # the help in an emergency is never cut
    if ($cmd.kind -eq 'ask') { $script:brainAsked = [pscustomobject]@{ Question = $raw; At = Get-Now }; Start-CallSound }
    if ($script:resultBox) { $script:resultBox.Dispose() }
    $script:resultBox = Show-Box 'Jupiter' $cmd.text $(if ($cmd.kind -in 'answer', 'ask', 'talk') { 15 } else { 8 })
}

# The fixed rules were not sure. The brain says what was meant; without an answer the rules decide.
$QUESTION = '(?i)^\W*(and |so |but )?(what|whats|who|whos|whom|which|when|where|why|how|is (this|that|it|the|there|my)|are|was|were|does|do you|did)\b'
function Step-Think($cmd) {
    if ($cmd.said -match '^\W*(open|close|play|search|find|start)\W*$') { $w = $Matches[1].Substring(0, 1).ToUpper() + $Matches[1].Substring(1).ToLower(); Write-Log "only: $w"; Write-Note "$w what? Please say it in one go." 'Yellow'; return }
    $at = [double]$cmd.at
    $said = [string]$cmd.said
    $rules = @($cmd.rules | Where-Object { $_ })
    foreach ($r in $rules) { $r | Add-Member at $at -Force; $r | Add-Member said $said -Force }
    $steps = @()
    $script:brainWhy = ''
    Write-Log "what was meant: $said"
    if (Start-CameraWords $said) { return }
    # One word alone is only asked about when it can be the answer to its question.
    $asked = $script:brainAsked -and (Get-Now) - $script:brainAsked.At -le 60
    if (-not $asked) { $script:brainAsked = $null }
    $old = (Get-Now) - $at -gt $OLD_SECONDS -or $at -le $script:ignoreBefore
    # What the engine would refuse, and what needs a yes, is decided here on the person's own words.
    $any = @((Get-AppData).apps | Where-Object { $_.ai })[0].id
    if (($asked -or $said.Trim() -match '\s') -and -not $NoBrain -and -not $script:AssistantDryRun -and -not $old -and -not $script:pending -and -not (Get-EngineRefusal $said $any (Get-AppData)) -and -not (Test-AskFirst $said $null -WordsOnly) -and (Test-Brain)) {
        Write-Host '  Thinking...' -ForegroundColor DarkGray
        $clock = [Diagnostics.Stopwatch]::StartNew()
        $chosen = @(Get-BrainSteps $said)
        $steps = @(ConvertTo-BrainCommands $chosen $said $rules $at)
        Write-Log "   the brain, $([math]::Round($clock.Elapsed.TotalSeconds, 1)) s: $(if ($steps) { @($chosen | ForEach-Object { "$($_.do) $($_.app)".Trim() }) -join ', ' } elseif ($script:brainWhy) { $script:brainWhy } else { 'nothing usable' })"
    }
    $script:brainAsked = $null
    if ($steps) { Add-BrainPast "they said: $said" }
    elseif ($script:brainWhy -and $rules.Count -eq 1 -and $rules[0].action -eq 'task' -and -not $rules[0].app -and $said -match $QUESTION) { Write-Note "I could not find that out ($($script:brainWhy)). Please ask again." 'Yellow'; return }   # a question is no task for the app in front
    elseif ($rules) { $steps = $rules }
    else { Write-Note $(if ($script:brainWhy -match 'no answer|no connection|limit') { "I could not reach Google in time ($($script:brainWhy)). Is the internet slow? Please say it again." } else { 'I do not know that command. Please say it another way.' }) 'Yellow'; return }
    foreach ($s in $steps) {
        $script:lastTask = $null
        if ((Step-Assistant $s) -contains 'quit') { return 'quit' }
        if ($script:next -or $script:pending) { return }
    }
}

# "Study mode": the steps that the person wrote, one after the other. A new request ends it. After a question it goes on when the answer is yes.
function Start-Routine($cmd) {
    if ($cmd.do -eq 'show') {
        $names = @($cmd.names | Where-Object { $_ })
        Write-Note $(if ($names) { "Your routines: $($names -join ', ')." } else { 'You have no routines yet. Write them in the file that is open now.' }) 'Green'
        foreach ($w in @($cmd.wrong | Where-Object { $_ })) { Write-Note "I do not understand this step: $w" 'Yellow' -Quiet }
        if (-not $script:AssistantDryRun) { Open-RoutineFile }
        return
    }
    Write-Note "Routine: $($cmd.name)" 'Cyan'
    Step-Routine @($cmd.steps | Where-Object { $_ })
}
# After a yes, spoken or clicked: what was asked about, and then the rest of the routine that it was a part of.
function Start-Answered {
    $rest = @($script:pending.Rest | Where-Object { $_ })
    $script:stopped = $false
    Start-Pending
    if ($rest -and -not $script:next -and -not $script:countdown -and -not $script:stopped) { Step-Routine $rest }
}
$script:stopped = $false     # the person said stop, or pressed Esc twice: the rest of a routine does not happen either
function Test-StopWaiting {
    $line = ''
    [bool]($script:queue -and $script:queue.TryPeek([ref]$line) -and $line -match '"action": ?"(no|stop)"')
}
# What was planned for now ("pause in 20 minutes"). helpers.py lets only harmless things in; they are looked at once more here, because they come from a file.
$PLANNED = 'media', 'screen', 'window', 'laptop', 'open', 'setting'
function Test-MayAct { -not ($script:pending -or $script:countdown -or $script:working) }
function Invoke-Planned($Steps) {
    $bad = @($Steps | Where-Object { $_.action -notin $PLANNED -or ($_.action -eq 'laptop' -and $_.do -notmatch '^(time|date|battery|brightness)') -or ($_.action -eq 'open' -and $_.query) -or ($_.action -eq 'setting' -and $_.what -ne 'speak') })
    if ($bad -or -not $Steps) { Write-Log '   a plan with something else in it: left out'; return }
    Step-Routine $Steps
}
function Step-Routine($Steps) {
    $script:stopped = $false
    $script:inRoutine = $true   # one step does not cut off what the step before says aloud
    try {
        for ($i = 0; $i -lt $Steps.Count; $i++) {
            if ($script:stopped -or (Test-StopWaiting)) { Write-Note 'The routine ends here.' 'Cyan'; return }
            $s = $Steps[$i]
            $s | Add-Member at ((Get-Now) + 0.1) -Force   # not from before the last run
            $script:lastTask = $null
            [void](Step-Assistant $s)
            if ($script:next) { return }
            if ($script:pending) { $script:pending | Add-Member Rest @($Steps | Select-Object -Skip ($i + 1)) -Force; return }
        }
    } finally { $script:inRoutine = $false }
}

# Carries out one command. Returns 'quit' when the assistant should end.
function Step-Assistant($cmd) {
    if ($cmd.action -eq 'guest') { Show-Guest $cmd.do; return }
    if ($cmd.action -eq 'think') { return Step-Think $cmd }
    # The answer to a question of the brain can look like a command: "Spotify".
    if ($script:brainAsked -and $cmd.said -and -not $cmd.brain) {
        if ((Get-Now) - $script:brainAsked.At -gt 60 -or $cmd.action -in 'media', 'screen', 'pick', 'page', 'window', 'laptop', 'camera', 'timer', 'setting', 'note', 'file', 'weather', 'routine', 'learn', 'own') { $script:brainAsked = $null }
        else { return Step-Think ([pscustomobject]@{ action = 'think'; said = $cmd.said; rules = @($cmd); at = $cmd.at }) }
    }
    $at = [double]$cmd.at
    # "Stop" first ends what rings, or what Jupiter is saying.
    if ($cmd.action -eq 'no') {
        if (Stop-Countdown) { Write-Log 'stop'; Write-Note 'The laptop stays on.' 'Green'; Invoke-Speech 'The laptop stays on.'; return }
        if (Stop-Ringing) { Write-Log 'stop'; Write-Note 'It is off.'; return }
        if ((Test-Speaking) -and -not $script:pending) { Stop-Speaking; return }
    }
    # A yes or no without the name answers a question. When there is none, it was ordinary talk.
    if ($cmd.named -eq $false -and -not $script:pending) { return }
    if (-not $script:inRoutine) { Stop-Speaking }
    Write-Log "$(Get-CommandText $cmd)"
    if ($cmd.action -ne 'yes' -and (Stop-Countdown)) { Write-Note 'You asked for something else, so the laptop stays on.' }
    # A new request from the last moment of a run still counts, but not the same one again.
    $new = $cmd.action -in ($INSTEAD + 'media' + 'unclear' + 'screen' + 'lyrics' + 'page' + 'window' + 'laptop' + 'camera' + 'timer' + 'setting' + 'note' + 'weather' + 'learn' + 'own') -and -not ($cmd.action -eq 'task' -and $script:lastTask -and (Get-PlainTask $cmd.task) -eq (Get-PlainTask $script:lastTask))
    if ($at -le $script:ignoreBefore -and -not $new) {
        if ($cmd.action -notin 'yes', 'no') { Write-Note "That was said while Jupiter was still working, so I skipped: $(Get-CommandText $cmd). Please say it again." 'Yellow' }
        return
    }
    if ((Get-Now) - $at -gt $OLD_SECONDS) { Write-Note 'That was said a while ago, so it was skipped.'; return }

    if ($cmd.brain) { if ($cmd.past) { Add-BrainPast $cmd.past } } elseif ($cmd.said) { Add-BrainPast "they said: $($cmd.said)" }   # only their own words, never what was added on this laptop
    if ($cmd.action -eq 'show') { Show-Words $cmd; return }
    if ($cmd.action -eq 'called') {
        if ($cmd.text) { $t = Get-Named $cmd.text; Write-Note $t 'Cyan' '(said hello back)'; Invoke-Speech $t; return }
        Start-CallSound; Write-Note 'Yes? Go on.' 'Cyan'; return
    }

    # "Make it 10%": the brightness, when that was changed last, and otherwise the volume. "Make it back to 100" needs one of them just before.
    $wasLevel = $script:didLevel; $script:didLevel = ($cmd.action -eq 'media' -and "$($cmd.do)" -match '\bvolume' -and -not $cmd.app) -or ($cmd.action -eq 'laptop' -and $cmd.do -like 'brightness*')
    if ($cmd.action -eq 'media' -and $null -ne $cmd.level) {
        $last = if ($script:lastLevel -and (Get-Now) - $script:lastLevel.At -lt 180) { $script:lastLevel.What }
        if ($cmd.back -and -not $last) { Write-Note "Do you mean the volume or the brightness? Say, for example: ""Jupiter, volume $($cmd.level)""." 'Yellow'; return }
        if ($last -eq 'brightness') { $cmd = [pscustomobject]@{ action = 'laptop'; do = "brightness $($cmd.level)"; at = $cmd.at } }
    }
    if ($cmd.action -eq 'laptop' -and $cmd.do -like 'brightness*') { $script:lastLevel = @{ What = 'brightness'; At = Get-Now } }
    elseif ($cmd.action -eq 'media' -and "$($cmd.do)" -match '\bvolume|mute') { $script:lastLevel = @{ What = 'volume'; At = Get-Now } }
    elseif ($cmd.action -eq 'page' -and $cmd.do -like 'zoom*') { $script:lastLevel = $null }
    if ($cmd.action -eq 'media') { Invoke-Player $cmd; return }
    if ($cmd.action -eq 'screen') {
        $r = Set-FullScreen -Id $cmd.app -Off:(-not $cmd.on)
        if ($cmd.else -eq 'minimize' -and $r.Idle) { $r = Set-WindowState -Do 'minimize' }   # "minimize it" with nothing in full screen
        Show-Result $r; return
    }
    if ($cmd.action -eq 'lyrics') { if ($cmd.off) { Show-Result (Show-Lyrics -Off) } else { Open-Lyrics $cmd }; return }
    if ($cmd.action -eq 'page') { Show-Result (Invoke-Page -Do $cmd.do -N $cmd.n -Id $cmd.app); return }
    if ($cmd.action -eq 'window') { Show-Result (Set-WindowState -Do $cmd.do -Id $cmd.app); return }
    if ($cmd.action -eq 'laptop' -and $cmd.do -in $POWER) { Clear-Pending; Request-Power $cmd.do; return }
    if ($cmd.action -eq 'laptop') { Show-Result (Invoke-Laptop -Do $cmd.do) -Answer:($cmd.do -in $TOLD); return }
    if ($cmd.action -eq 'timer') { Show-Result (Invoke-Timer $cmd); return }
    if ($cmd.action -eq 'note') { Show-Result (Invoke-Note $cmd); return }
    if ($cmd.action -eq 'weather') { Show-Result (Invoke-Weather $cmd); return }
    if ($cmd.action -eq 'learn') { Show-Result (Invoke-Learn $cmd); return }
    if ($cmd.action -eq 'own' -and $cmd.do -eq 'world') { Show-Words ([pscustomobject]@{ kind = 'answer'; text = (Get-WorldTime $cmd.zone $cmd.place ([DateTimeOffset]::Now)) }); return }
    if ($cmd.action -eq 'own') { Invoke-Own $cmd.do; return }
    if ($cmd.action -eq 'edit' -and $cmd.edit -eq 'undo' -and $wasLevel) { Invoke-Own 'undo level'; return }   # "undo" right after "volume 80"
    if ($cmd.action -eq 'pick' -and ($r = Open-FileNumber $cmd.n)) { Show-Result $r; return }
    if ($cmd.action -eq 'pick' -and $cmd.file) { Write-Note 'There is no list of files now. Say, for example: "Jupiter, find the file resume".' 'Yellow'; return }
    if ($cmd.action -eq 'setting') { Show-Result (Set-AssistantSetting $cmd.what $cmd.value); return }
    if ($cmd.action -eq 'camera') { Show-Result (Invoke-Camera -Do $cmd.do); return }
    if ($cmd.action -eq 'unclear') { Write-Unclear $cmd; Show-Box 'Please say that again' "I heard: $($cmd.heard)" 6 | Out-Null; return }

    if ($script:pending) {
        $p = $script:pending
        if ($cmd.action -eq 'yes' -or ($p.Chat -and $cmd.action -eq 'edit' -and $cmd.edit -eq 'enter')) {   # "send it"
            # Only a yes spoken after the question, and soon after it, counts.
            if ($at -gt $p.AskedAt -and $at - $p.AskedAt -le $YES_SECONDS) {
                Start-Answered
                return
            }
            Write-Note 'That yes did not come right after the question. Please ask again.' 'Yellow'
            Clear-Pending
            if ($p.Chat) { Write-Dropped $p -Quiet }
            return
        }
        Clear-Pending
        Write-Dropped $p -Quiet
        if ($cmd.action -eq 'no') { return }
    }

    switch ([string]$cmd.action) {
        'open' {
            if ($cmd.page) { Show-Result (Open-YouTubePage -Page $cmd.page); return }
            Show-Result (Open-App -Id $cmd.app -Query ([string]$cmd.query) -Site ([string]$cmd.site) -New ([string]$cmd.new))
        }
        'close' {
            $id = [string]$cmd.app
            if ($id -eq 'front') {   # "close it": the app in front, if it is one that I may use. In Brave only the tab.
                $id = [string](Get-FrontApp -Any)
                if (-not $id) { Write-Note 'Which app? For example: "Jupiter, close calculator".' 'Yellow'; return }
                if ($id -eq 'brave') { $id = 'tab' }
            }
            Show-Result $(if ($cmd.all -and $cmd.site) { Close-AllOf ([string]$cmd.site) } else { Close-App -Id $id -Site ([string]$cmd.site) })
        }
        'openwrite' {
            # Type only into the window that was just opened, never into whatever else is there.
            $new = if ($cmd.app -eq 'notepad') { @(Open-NoteFile) } else { @(Open-App -Id $cmd.app -New $(if ($cmd.app -eq 'brave') { 'tab' } else { '' })) }   # never into the page that is open
            Show-Result $new
            if ($new -and $new[-1].Ok) { Show-Result (Send-Words -Text "$($cmd.text) ") }
        }
        'folder' { Show-Result (Open-Folder -Name $cmd.folder) }
        'write' { Show-Result (Send-Words -Text "$($cmd.text) ") }
        'edit' { Show-Result (Send-Edit -Name $cmd.edit) }
        'file' { Show-Result (Invoke-File $cmd) }
        'routine' { Start-Routine $cmd }
        'task' { Request-Engine $cmd }
        'pick' {
            $front = [string](Get-FrontApp)
            if ($front -ne 'spotify') {   # also when another window is in front, such as this one: Open-Video finds the YouTube page
                $r = Open-Video -Number $cmd.n
                Show-Result $r
                if ($r.Ok -or -not $front) { return }
            }
            Request-Engine ([pscustomobject]@{ action = 'task'; task = [string]$cmd.task; app = ''; query = ''; at = $cmd.at })
        }
        'unknown_app' { Write-Unknown $cmd }
        'yes' { Write-Note 'There is nothing to say yes to right now.' }
        'no' { Write-Note 'Nothing is running. To end me, say "Jupiter, stop listening".' }
        'stop' { 'quit' }
    }
}

function Set-DotWorking([bool]$On) { if ('Assistant.Dot' -as [type]) { [Assistant.Dot]::Working = $On } }

if (-not ('Assistant.Listener' -as [type])) {
    Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition @'
using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;
namespace Assistant {
    // The small dot in the corner: grey ready, blue hearing, yellow thinking, green working, red no sound from the microphone.
    // It has a thread of its own, takes no keyboard, and clicks go through it to the window below.
    public static class Dot {
        public static volatile string State = "";   // from voice_listen.py; empty: not ready yet
        public static volatile bool Working, Visible = true;
        [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
        [DllImport("user32.dll")] static extern bool SetLayeredWindowAttributes(IntPtr h, uint key, byte alpha, uint flags);
        [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int t, uint flags);
        static Thread thread;
        static Round round;
        class Round : Form {
            protected override bool ShowWithoutActivation { get { return true; } }
            protected override CreateParams CreateParams { get { CreateParams p = base.CreateParams; p.ExStyle |= 0x08000000 | 0x80000 | 0x80 | 0x20 | 8; return p; } }   // never active, see-through, not in Alt+Tab, clicks go through, on top
        }
        public static Color Now() {
            if (State == "silent") return Color.FromArgb(234, 67, 53);
            if (Working) return Color.FromArgb(52, 168, 83);
            if (State == "thinking") return Color.FromArgb(251, 188, 4);
            if (State == "hearing") return Color.FromArgb(66, 133, 244);
            return Color.FromArgb(128, 134, 139);
        }
        public static void Start() {
            if (thread != null) return;
            thread = new Thread(delegate() { try { Run(); } catch { } });
            thread.SetApartmentState(ApartmentState.STA); thread.IsBackground = true; thread.Start();
        }
        static void Run() {
            SetThreadDpiAwarenessContext(new IntPtr(-4));
            round = new Round { FormBorderStyle = FormBorderStyle.None, StartPosition = FormStartPosition.Manual, AutoScaleMode = AutoScaleMode.None, ShowInTaskbar = false, Text = "Jupiter" };
            IntPtr h = round.Handle;
            SetLayeredWindowAttributes(h, 0, 220, 2);
            int ticks = 0;
            System.Windows.Forms.Timer t = new System.Windows.Forms.Timer { Interval = 100 };
            t.Tick += delegate {
                bool show = Visible && State != "";
                if (show && (ticks++ % 20 == 0 || !round.Visible)) {   // the screen can change its size
                    Rectangle area = Screen.PrimaryScreen.WorkingArea;
                    int size = Math.Max(12, Screen.PrimaryScreen.Bounds.Height / 70);
                    if (round.Width != size || round.Region == null) {
                        round.Size = new Size(size, size);
                        using (GraphicsPath path = new GraphicsPath()) { path.AddEllipse(0, 0, size, size); round.Region = new Region(path); }
                    }
                    if (!round.Visible) round.Show();
                    SetWindowPos(h, new IntPtr(-1), area.Right - size - size / 2, area.Bottom - size - size / 2, 0, 0, 0x0011);
                }
                if (!show && round.Visible) round.Hide();
                Color c = Now(); if (round.BackColor != c) round.BackColor = c;
            };
            t.Start();
            Application.Run();
        }
    }

    // Runs the listener and collects its lines, so commands still arrive while something else runs.
    public class Listener : IDisposable {
        public readonly ConcurrentQueue<string> Queue = new ConcurrentQueue<string>();
        readonly Process process = new Process();
        public Listener(string exe, string arguments) {
            process.StartInfo = new ProcessStartInfo(exe, arguments) {
                UseShellExecute = false, RedirectStandardOutput = true, StandardOutputEncoding = Encoding.UTF8
            };
            process.OutputDataReceived += delegate(object s, DataReceivedEventArgs e) { 
                if (e.Data == null) return;
                if (e.Data.StartsWith("{\"dot\": \"")) Dot.State = e.Data.Substring(9).TrimEnd('"', '}');
                else Queue.Enqueue(e.Data);
            };
            process.Start();
            process.BeginOutputReadLine();
        }
        public bool Running { get { return !process.HasExited; } }
        public int Finish() { process.WaitForExit(); return process.ExitCode; }
        public void Dispose() { try { if (!process.HasExited) process.Kill(); } catch { } process.Dispose(); }
    }
}
'@
}

function Start-Assistant([string]$arguments) {
    $python = Join-Path $here 'voice-env\Scripts\python.exe'
    $listener = New-Object Assistant.Listener $python, $arguments
    Start-HumanVoice   # it needs a few seconds before its first words
    $script:queue = $listener.Queue
    try {
        while ($true) {
            try { Set-Asking ([bool]($script:pending -or $script:countdown)); Step-Speaking; Step-Countdown; Step-Timers; $ended = Step-ScreenRecording; if ($ended) { Show-Result $ended } } catch { Write-Log "   timers: $($_.Exception.Message)" }
            if (-not $LearnVoice) { try { Step-Greeting } catch { $script:greeted = $true } }
            $running = $listener.Running
            if (-not $running) { $code = $listener.Finish() }
            $cmd = Read-Command
            if ($cmd) {
                try { if ((Step-Assistant $cmd) -contains 'quit') { break } }
                catch { Write-Note "That did not work: $($_.Exception.Message)" 'Yellow' }
                continue
            }
            try { if (Test-Click) { continue } }
            catch { Write-Note "That did not work: $($_.Exception.Message)" 'Yellow' }
            if ($script:pending -and (Get-Now) - $script:pending.AskedAt -gt $YES_SECONDS + 5) {
                $p = $script:pending; Clear-Pending
                if ($p.Chat) { Write-Dropped $p -Quiet } else { Write-Note 'No yes was heard, so I did nothing.' 'Yellow' -Quiet }
            }
            if (-not $running) {
                if ($code) { Write-Note "The listener ended with code $code." 'Yellow' }
                break
            }
            Start-Sleep -Milliseconds 50
        }
    } finally {
        $listener.Dispose(); [Assistant.Dot]::State = ''
        Clear-Pending
        [void](Stop-Countdown); [void](Stop-Ringing); Stop-Speaking; Stop-HumanVoice
        if ($script:talkFile) { Remove-Item -LiteralPath $script:talkFile -ErrorAction SilentlyContinue }
        Write-Host 'Stopped listening.' -ForegroundColor Cyan
    }
}

if ($LoadOnly) { return }
# Only one Jupiter: two of them would do everything twice.
$one = New-Object Threading.Mutex $false, 'Local\Jupiter-voice-assistant'
if (-not $ListMics -and -not $DryRun) {
    $free = try { $one.WaitOne(0) } catch [Threading.AbandonedMutexException] { $true }
    if (-not $free) { Write-Host "Jupiter is running already: its window is in the taskbar.`nTo end that one, say `"Jupiter, stop listening`" or close its window. Then start this again." -ForegroundColor Yellow; return }
    $arguments = ' --dot'
    [Assistant.Dot]::Visible = [bool](Get-Setting 'dot' $true)
    [Assistant.Dot]::Start()
} else { $arguments = '' }
$arguments = "-u `"$(Join-Path $here 'voice_listen.py')`"$arguments"
if ($ListMics) { $arguments += ' --list-mics' } elseif ($Mic -ge 0) { $arguments += " --mic $Mic" }
if ($LearnVoice) { $arguments += ' --learn' } elseif ($AnyVoice) { $arguments += ' --any-voice' }
if (-not $DryRun -and -not $ListMics) {
    $script:logFile = Join-Path $env:LOCALAPPDATA 'VoiceAssistant\log.txt'
    [void](New-Item -ItemType Directory -Force (Split-Path $script:logFile))
    Remove-OldLog $script:logFile
    Write-Log '---- started ----'
}
$script:quietFile = Join-Path $env:TEMP "voice-assistant-quiet-$PID"
Remove-Item -LiteralPath $script:quietFile -ErrorAction SilentlyContinue
if (-not $NoBrain -and (Test-Brain)) { $arguments += ' --think' }
if ($script:logFile) { $arguments += ' --why' }
$script:talkFile = Join-Path $env:TEMP "voice-assistant-talk-$PID"
Remove-Item -LiteralPath $script:talkFile -ErrorAction SilentlyContinue
$arguments += " --quiet-file `"$($script:quietFile)`" --talk-file `"$($script:talkFile)`""
Start-Assistant $arguments
