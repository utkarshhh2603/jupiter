# Jupiter's voice: says answers and problems aloud, with a voice of Windows. Nothing leaves this laptop.
# Never read aloud: messages, dictated words, and what the AI saw in Brave, Spotify or WhatsApp. Loaded by assistant.ps1.

$script:speaker = $null      # the voice of Windows, made when it is first needed
$script:talkFile = $null     # tells the listener when Jupiter speaks or rings: "began ended ringing asking", in seconds since 1970
$script:talk = @{ Began = 0.0; Ended = 0.0; Ringing = $false }

function Get-TalkTime { ([DateTime]::UtcNow - [DateTime]'1970-01-01').TotalSeconds }
function Write-TalkFile {
    if (-not $script:talkFile) { return }
    $c = [Globalization.CultureInfo]::InvariantCulture
    try { [IO.File]::WriteAllText($script:talkFile, "$($script:talk.Began.ToString('F3', $c)) $($script:talk.Ended.ToString('F3', $c)) $([int]$script:talk.Ringing) $([int][bool]$script:talk.Asking)") } catch { }
}

# What of a text is said. Hints with an example, Hindi (there is no Hindi voice here) and long lists stay on the screen.
function Get-SpokenText([string]$Text) {
    if ($Text -match '[^\u0000-\u024F\u2010-\u2027\u20AC\u20B9\u00B0]') { return '' }
    if ([regex]::Matches($Text, '(?i)\b(hai|hain|nahi|kya|mein|aap|tum|ka|ki|ke|ko|se|aur|karo|raha|rahi|bhi|yeh|woh)\b').Count -ge 2) { return '' }
    $parts = @([regex]::Split($Text.Trim(), '(?<=[.?!]["'']?)\s+') | Where-Object { $_ -and $_ -notmatch '"[^"]*Jupiter|for example|\bSay "|https?:|[A-Z]:\\' })
    $said = ''
    foreach ($s in $parts) { if ($said -and ($said + $s).Length -gt 220) { break }; $said = "$said $s".Trim() }
    # It never says its own name, so it cannot call itself.
    $said = $said -creplace '\bJupiter (is|was|has)\b', 'I $1' -creplace '\bI is\b', 'I am' -creplace '\bI has\b', 'I have' -creplace '\bJupiter\b', 'I'
    $said = $said -replace '["\u201C\u201D]', '' -replace '\s+', ' '
    $said.Trim()
}

function Test-Speaking { [bool]($script:speaker -and "$($script:speaker.State)" -eq 'Speaking') }
function Start-Speaker([string]$Text) {
    if (-not $script:speaker) {
        Add-Type -AssemblyName System.Speech
        $script:speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
        try { $script:speaker.SelectVoice('Microsoft Zira Desktop') } catch { }
    }
    $script:speaker.SetOutputToDefaultAudioDevice()   # the headset may have been plugged in since the last time
    [void]$script:speaker.SpeakAsync($Text)
}
function Stop-Speaking {
    if (Test-Speaking) { try { $script:speaker.SpeakAsyncCancelAll() } catch { } }
    Step-Speaking -Over
}
# Says it, unless the person turned the voice off. A new text takes the place of the old one.
function Invoke-Speech([string]$Text) {
    if ($script:AssistantDryRun -or -not (Get-Setting 'speak' $true)) { return }
    $said = Get-SpokenText $Text
    if (-not $said) { return }
    try {
        Stop-Speaking
        $script:talk.Began = Get-TalkTime; $script:talk.Ended = 0.0; Write-TalkFile
        Start-Speaker $said
    } catch { $script:talk.Ended = Get-TalkTime; Write-TalkFile; Write-Log "   the voice did not work: $($_.Exception.Message)" }
}
# Called all the time by the main loop: notes when it has finished speaking.
function Step-Speaking([switch]$Over) {
    if ($script:talk.Began -gt $script:talk.Ended -and ($Over -or -not (Test-Speaking))) { $script:talk.Ended = Get-TalkTime; Write-TalkFile }
}
# A question or a countdown is open: then "yes do it", "no" and "stop" need no name.
function Set-Asking([bool]$On) { if ([bool]$script:talk.Asking -ne $On) { $script:talk.Asking = $On; Write-TalkFile } }
function Set-Ringing([bool]$On) { if ($script:talk.Ringing -ne $On) { $script:talk.Ringing = $On; Write-TalkFile } }
