# Jupiter's brain: for a request that the fixed rules do not understand, Google Gemini says what was meant.
# It gets the words of that request and of the last few ones as text, and nothing else: no sound, no window titles, no
# messages, no dictated words (grammar.py keeps those back). It can only choose from the list below; what it chooses is
# checked here and goes the same way as every other command. It cannot say yes, type, or send anything.
# When it does not answer in time, the fixed rules decide, as before.

$script:BrainModels = @('gemini-3.1-flash-lite', 'gemini-3.5-flash-lite')   # the second one helps when the first is slow or full
$script:BrainUrl = 'https://generativelanguage.googleapis.com/v1beta/models/'
$script:BrainMs = 7000          # longest wait for an answer
$script:BrainNextMs = 1500      # after this time the second model is asked too, and the first good answer counts
$script:brainRest = 0.0         # no calls before this time: the free limit was reached
$script:brainPast = New-Object System.Collections.ArrayList   # the last requests, in memory only
$script:brainAsked = $null      # the question that it asked last
$script:BrainDo = @('play', 'search', 'open', 'close', 'pause', 'resume', 'next', 'previous', 'mute', 'unmute', 'volume_to', 'louder', 'quieter',
    'fullscreen_on', 'fullscreen_off', 'lyrics', 'current_song', 'date_time', 'channel', 'screen_task', 'answer', 'ask', 'cannot', 'nothing')

$script:BrainRules = @'
You are Jupiter, a voice assistant on one person's Windows laptop. Work out what the person wants and reply with 1 to 3 steps, in order.
The words come from speech recognition: they can be English, Hindi or a mix, and can have hearing mistakes. Fix obvious ones.
"Before" lists the last requests and what you did, oldest first. Use it for "another", "it", "that", "the same", "the other one", "wahi", "uska", "and what about ...".
Each step has "do", and when needed "app", "words", "level":
- play: app youtube, spotify, hotstar, netflix or primevideo; words = what to look for, like a good search: title and artist. Songs go to spotify and videos to youtube unless said otherwise. For "something else by them", "another song", "a random song by X", a mood or a vague wish choose one real, well-known song or video yourself, never one from Before; then words = its exact title and the artist, never the artist alone. For somebody's newest video, words = "<name> latest video".
- search: app youtube, brave (Google) or spotify; words = what to search for. Use brave for news, weather, scores, prices and everything that changes.
- open, close: app = an id from the list. close only when the person wants something closed; for "both", one step each. To close a web page: app brave, words = the name of the page or website. For a website or program that is not in the list: search in brave with its name. No open before a search or play in the same app.
- channel: opens somebody's YouTube channel or page; words = the name of the channel.
- pause, resume, next, previous, fullscreen_on, fullscreen_off: the player.
- mute, unmute, volume_to, louder, quieter: app = only when the person wants the sound of that one app changed ("mute Spotify", "not the system", "in-app sound"), otherwise left out for the whole laptop.
- volume_to: level 0 to 100. louder, quieter: level = by how much, usually 10.
- lyrics: app spotify; words = the song, or empty for the one that plays now.
- current_song: the person asks which song or video plays now, or who sings it.
- date_time: the person asks for the time or date now.
- screen_task: something to click or do inside an open app that no other step covers, such as "skip the ad" or "scroll down", also a button or feature of an app by its name: the queue, a jam (Spotify: listening together), shuffle, repeat, liked songs, history; app = where, left out when you do not know it (never ask for it); words = the whole task as one clear English instruction with the names filled in.
- answer: a question about knowledge that does not change, or small talk; words = a short, correct answer, at most 2 sentences, in the language of the question.
- ask: only when you really cannot tell what is meant; words = one short question.
- cannot: this assistant has no such ability (wifi, bluetooth, timers, alarms, reminders, sleep, shutdown, calls, files, brightness); words = one short sentence that says so.
- nothing: it was not meant for you.
Your own name is Jupiter: when it is in the words they talk to you, it is never an artist ("another song by Jupiter" = another song).
You cannot see the screen. Never say that something is done. If the words need the title of what plays now, write {song} for it.
App ids:
'@

function Test-Brain { [bool](Get-EngineKey) }

# What was asked and done, for "another one like that". Kept for 15 minutes, never written to a file.
function Add-BrainPast([string]$Text) {
    $Text = ($Text -replace '\s+', ' ').Trim()
    if ($script:brainPast.Count -and $script:brainPast[-1].Text -ceq $Text) { return }   # two steps of one sentence
    [void]$script:brainPast.Add([pscustomobject]@{ At = Get-Now; Text = $Text })
    while ($script:brainPast.Count -gt 8) { $script:brainPast.RemoveAt(0) }
}
function Get-BrainPast { @($script:brainPast | Where-Object { (Get-Now) - $_.At -lt 900 } | ForEach-Object { $_.Text }) }

# Starts one call and does not wait for it. The key goes into a header, never into the address or a message.
function Start-BrainCall([string]$Model, [string]$Body) {
    if (-not $script:brainClient) {
        Add-Type -AssemblyName System.Net.Http
        $script:brainClient = New-Object Net.Http.HttpClient
        $script:brainClient.Timeout = [TimeSpan]::FromSeconds(10)
        $point = [Net.ServicePointManager]::FindServicePoint([uri]$script:BrainUrl)
        $point.ConnectionLimit = 8; $point.MaxIdleTime = 90000   # a call that hangs must not hold up the next one
    }
    $m = New-Object Net.Http.HttpRequestMessage 'POST', "$($script:BrainUrl)$($Model):generateContent"
    $m.Headers.Add('x-goog-api-key', (Get-EngineKey))
    $m.Content = New-Object Net.Http.StringContent $Body, ([Text.Encoding]::UTF8), 'application/json'
    $script:brainClient.SendAsync($m)
}

function Get-BrainBody([string]$Said) {
    $data = Get-AppData
    $ids = @($data.apps | Where-Object { -not $_.chat } | ForEach-Object { $_.id }) + @($data.sites | ForEach-Object { $_.id })
    $past = @(Get-BrainPast)
    $text = "Before:`n$(if ($past) { ($past | ForEach-Object { "- $_" }) -join "`n" } else { '- nothing' })`n"
    if ($script:brainAsked) { $text += "You asked: $($script:brainAsked.Question)`n" }
    $text += "Now the person says: $Said"
    $step = @{ type = 'OBJECT'; required = @('do'); propertyOrdering = @('do', 'app', 'words', 'level'); properties = @{
        do = @{ type = 'STRING'; enum = $script:BrainDo }; app = @{ type = 'STRING'; enum = @($ids | Where-Object { $_ }) }; words = @{ type = 'STRING' }; level = @{ type = 'INTEGER' } } }
    @{
        systemInstruction = @{ parts = @(@{ text = "$($script:BrainRules)$($ids -join ', ')" }) }
        contents = @(@{ role = 'user'; parts = @(@{ text = $text }) })
        generationConfig = @{ responseMimeType = 'application/json'; maxOutputTokens = 1000; thinkingConfig = @{ thinkingLevel = 'low' }
            responseSchema = @{ type = 'OBJECT'; required = @('steps'); properties = @{ steps = @{ type = 'ARRAY'; minItems = 1; maxItems = 3; items = $step } } } }
    } | ConvertTo-Json -Depth 12 -Compress
}

# The steps in one finished call, or nothing. $script:brainWhy says why.
function Read-BrainCall($Call) {
    try {
        if ($Call.Status -ne 'RanToCompletion') { $script:brainWhy = 'no connection to Google'; return }
        $code = [int]$Call.Result.StatusCode
        $text = [Text.Encoding]::UTF8.GetString($Call.Result.Content.ReadAsByteArrayAsync().Result)
        $Call.Result.Dispose()
        if ($code -ne 200) {
            $script:brainWhy = "Google answered $code"
            if ($code -in 400, 401, 403) { $script:brainRest = (Get-Now) + 300 }   # the key or the request is wrong: asking again does not help
            return
        }
        $answer = @(($text | ConvertFrom-Json).candidates[0].content.parts | Where-Object { -not $_.thought } | ForEach-Object { $_.text }) -join ''
        $steps = @(($answer | ConvertFrom-Json).steps | Where-Object { $_.do -in $script:BrainDo } | Select-Object -First 3)
        if (-not $steps) { $script:brainWhy = 'the answer was empty' }
        $steps
    } catch { $script:brainWhy = 'the answer was not usable' }
}

# The steps it chose, or nothing when no model gave a good answer in time.
function Get-BrainSteps([string]$Said) {
    $script:brainWhy = ''
    if ((Get-Now) -lt $script:brainRest) { $script:brainWhy = 'Google did not accept the last calls'; return }
    $body = Get-BrainBody $Said
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $calls = New-Object System.Collections.ArrayList
    $asked = 0; $full = 0; $next = 0
    while ($clock.ElapsedMilliseconds -lt $script:BrainMs) {
        if ($asked -lt $script:BrainModels.Count -and (-not $calls.Count -or $clock.ElapsedMilliseconds -ge $next)) {
            [void]$calls.Add((Start-BrainCall $script:BrainModels[$asked] $body)); $asked++
            $next = $clock.ElapsedMilliseconds + $script:BrainNextMs
        }
        if (-not $calls.Count) { break }
        $until = if ($asked -lt $script:BrainModels.Count) { [math]::Min($next, $script:BrainMs) } else { $script:BrainMs }
        $done = [Threading.Tasks.Task]::WaitAny([Threading.Tasks.Task[]]$calls.ToArray(), [int][math]::Max(1, $until - $clock.ElapsedMilliseconds))
        if ($done -lt 0) { continue }
        $steps = @(Read-BrainCall $calls[$done])
        if ($steps) { return $steps }
        $calls.RemoveAt($done)
        if ($script:brainWhy -match '429') { $full++ }
        if ((Get-Now) -lt $script:brainRest) { return }
    }
    if ($calls.Count) { $script:brainWhy = "no answer in $($script:BrainMs / 1000) seconds" }
    elseif ($full -eq $script:BrainModels.Count) { $script:brainRest = (Get-Now) + 30; $script:brainWhy = 'the free limit was reached' }
}

# Is this the page in front? "FotMob" and "FotMob - Live Scores": yes. The title stays on this computer.
function Test-SamePage([string]$Words, [string]$Title) {
    $a = $Words.ToLowerInvariant() -replace '[^\w]|\b(the|page|tab|website|site|app)\b', ''
    if ($a.Length -lt 3 -or -not $Title) { return $false }
    foreach ($part in @($Title -split '\s[-|:]\s|\s\W\s') + ($Title -split '\s')[0]) {
        $b = $part.ToLowerInvariant() -replace '[^\w]', ''
        if ($b -eq $a -or ($a.Length -ge 5 -and $b.Contains($a)) -or (Get-Likeness $a $b) -ge 0.75) { return $true }
    }
    $false
}

# Its steps as commands of the usual form (CONTRACT.md), or as "show": a text for the person. Whatever does not fit is left out.
function ConvertTo-BrainCommands($Steps, [string]$Said, $Rules, [double]$At) {
    $data = Get-AppData
    # "Open YouTube, search YouTube": the search opens it.
    $Steps = @($Steps); $Steps = @(for ($i = 0; $i -lt $Steps.Count; $i++) { $s = $Steps[$i]; if (-not ($s.do -eq 'open' -and $i + 1 -lt $Steps.Count -and $Steps[$i + 1].do -in 'search', 'play', 'channel' -and "$($Steps[$i + 1].app)" -in "$($s.app)", $(if ($Steps[$i + 1].do -eq 'channel') { '' } else { "$($s.app)" }))) { $s } })
    foreach ($s in $Steps) {
        $words = (([string]$s.words) -replace '[\x00-\x1f]+', ' ').Trim()
        $raw = $words   # for the next request: Google's own words, without the song that is put in here
        if ($words.Contains('{song}')) {
            $song = Get-MediaSong 'spotify'; if (-not $song.Title) { $song = Get-MediaSong '' }
            if (-not $song.Title) { [pscustomobject]@{ action = 'show'; kind = 'cannot'; text = 'No song or video is playing now, so I do not know which one you mean.'; at = $At }; continue }
            $words = $words.Replace('{song}', "$($song.Title) $($song.Artist)".Trim())
        }
        if ($words.Length -gt 300) { $words = $words.Substring(0, 300) }
        $id = [string]$s.app
        $site = $data.sites | Where-Object { $_.id -eq $id } | Select-Object -First 1
        $app = $data.apps | Where-Object { $_.id -eq $id -and -not $_.chat } | Select-Object -First 1
        $c = @{ at = $At; brain = $true; said = $Said }
        $of = if ($app) { $id } elseif ($site) { [string]$site.in } else { '' }   # whose sound
        $level = if ($null -ne $s.level) { [math]::Max(0, [math]::Min(100, [int]$s.level)) }
        switch ([string]$s.do) {
            'play' {
                if (-not $words) { break }
                if ($site) { $c += @{ action = 'task'; task = "play $words on $($site.title)"; app = $site.in; site = $id; query = $words } }
                else {
                    if ($id -notin 'youtube', 'spotify') { $id = 'youtube' }
                    $c += @{ action = 'task'; task = "play $words on $(if ($id -eq 'spotify') { 'Spotify' } else { 'YouTube' })"; app = $id; query = $words }
                }
            }
            'search' { if ($words) { $c += @{ action = 'open'; app = $(if ($id -in 'youtube', 'spotify') { $id } else { 'brave' }); query = $words } } }
            'open' { if ($site) { $c += @{ action = 'open'; app = $site.in; site = $id } } elseif ($app) { $c += @{ action = 'open'; app = $id } } }
            'close' {
                # Only when the person used a word for it, and never the whole browser with all its tabs.
                $asked = $Said -match '(?i)\b(clos\w*|quit|exit|shut|end|band|bandh)\b|\u092C\u0902\u0926|\u092C\u0928\u094D\u0926'
                # "don't", "never", "without", and the Hindi words mat, nahi, bina
                $not = $Said -match '(?i)\b(don.?t|do not|never|without|not|mat|na|nahi|nahin|bina)\b|\u092E\u0924|\u0928\u0939\u0940\u0902|\u092C\u093F\u0928\u093E'
                if (-not $asked -or $not) { break }
                if ($site) { $c += @{ action = 'close'; app = $site.in; site = $id } }
                elseif ($id -eq 'brave' -and $words -and (Test-SamePage $words (Get-FrontPage))) { $c += @{ action = 'close'; app = 'tab' } }
                elseif ($id -eq 'brave') { $c += @{ action = 'show'; kind = 'cannot'; text = 'To close all of Brave, say "Jupiter, close Brave". For the page in front, say "Jupiter, close this tab".' } }
                elseif ($app) { $c += @{ action = 'close'; app = $id } }
            }
            'channel' { if ($words) { $c += @{ action = 'task'; task = "open the channel of $words on YouTube"; app = 'youtube'; query = $words; channel = $true } } }
            { $_ -in 'mute', 'unmute' } { $c += @{ action = 'media'; do = @([string]$s.do); app = $of; task = $Said } }
            { $_ -in 'pause', 'next', 'previous' } { $c += @{ action = 'media'; do = @([string]$s.do); app = ''; task = $Said } }
            'resume' { $c += @{ action = 'media'; do = @('play'); app = ''; task = $Said } }
            'volume_to' { if ($null -ne $level) { $c += @{ action = 'media'; do = @("volume $level"); app = $of; task = $Said } } }
            { $_ -in 'louder', 'quieter' } {
                $by = if ($level) { [math]::Min(50, $level) } else { 10 }
                $c += @{ action = 'media'; do = @("volume $(if ($s.do -eq 'louder') { '+' } else { '-' })$by"); app = $of; task = $Said }
            }
            'fullscreen_on' { $c += @{ action = 'screen'; on = $true; app = '' } }
            'fullscreen_off' { $c += @{ action = 'screen'; on = $false; app = '' } }
            'lyrics' { $c += @{ action = 'lyrics'; app = ''; song = $words; query = $(if ($words) { "$words lyrics" } else { '' }) } }
            'current_song' {
                $song = Get-MediaSong 'spotify'; if (-not $song.Playing) { $other = Get-MediaSong ''; if ($other.Title -and ($other.Playing -or -not $song.Title)) { $song = $other } }
                $c += @{ action = 'show'; kind = 'song'; text = $(if ($song.Title) { "$($song.Title)$(if ($song.Artist) { ", by $($song.Artist)" })" } else { 'Nothing is playing now.' }) }
            }
            'date_time' { $c += @{ action = 'show'; kind = 'time'; text = (Get-Date).ToString("h:mm tt, dddd d MMMM yyyy", [Globalization.CultureInfo]::InvariantCulture) } }
            'screen_task' {
                $first = @($Rules)[0]
                if (-not $words) { $words = $Said }
                $strict = @($data.apps | Where-Object { $_.ai -and -not $_.whole })[0].id   # what the brain makes up may not name any blocked app
                if (Get-EngineRefusal $words $strict $data) { break }
                $where = if ($app -and $app.ai) { $id } elseif ($site) { [string]$site.in } elseif ($first -and $first.action -eq 'task') { [string]$first.app } else { '' }
                $c += @{ action = 'task'; task = $words; app = $where; query = '' }
            }
            { $_ -in 'answer', 'ask', 'cannot' } { if ($words) { $c += @{ action = 'show'; kind = [string]$s.do; text = $words } } }
            'nothing' { $c += @{ action = 'show'; kind = 'nothing'; text = 'I did not understand that. Please say it another way.' } }
        }
        if ($c.action) {
            $c.past = switch ([string]$c.kind) { 'song' { 'you told them what plays now' } 'time' { 'you told them the time' } 'nothing' { '' } 'ask' { "you asked: $raw" } 'answer' { "you said: $raw" }
                default { "you did: $($s.do) $($s.app) $raw$(if ($null -ne $s.level) { $s.level })".Trim() } }
            [pscustomobject]$c
        }
    }
}
