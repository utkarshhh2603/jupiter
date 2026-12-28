# Jupiter's voice: says answers and problems aloud, with a voice of Windows or with a human one (human_voice.py). Nothing leaves this laptop.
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
function Get-SpokenText([string]$Text, [int]$Max = 220) {
    if ($Text -match '[^\u0000-\u024F\u2010-\u2027\u20AC\u20B9\u00B0]') { return '' }
    if ([regex]::Matches($Text, '(?i)\b(hai|hain|nahi|kya|mein|aap|tum|ka|ki|ke|ko|se|aur|karo|raha|rahi|bhi|yeh|woh)\b').Count -ge 2) { return '' }
    $parts = @([regex]::Split($Text.Trim(), '(?<=[.?!]["'']?)\s+') | Where-Object { $_ -and $_ -notmatch '"[^"]*Jupiter|for example|\bSay "|https?:|[A-Z]:\\' })
    $said = ''
    foreach ($s in $parts) { if ($said -and ($said + $s).Length -gt $Max) { break }; $said = "$said $s".Trim() }
    # It never says its own name, so it cannot call itself.
    $said = $said -creplace '\bJupiter (is|was|has)\b', 'I $1' -creplace '\bI is\b', 'I am' -creplace '\bI has\b', 'I have' -creplace '\bJupiter\b', 'I'
    $said = $said -replace '["\u201C\u201D]', '' -replace '\s+', ' '
    $said.Trim()
}

# ---- The human voice: a small program that stays open, so that its model is loaded once. Without it, or when it fails, the voice of Windows speaks. ----
$VOICES = 'heart', 'bella', 'nicole', 'emma', 'michael', 'fenrir', 'puck', 'george', 'daniel', 'lewis'
$script:human = $null        # Process, Lines (what it told), Ready, Id, Busy, Text, At
$script:humanBroken = $false
$script:humanHome = Join-Path $env:LOCALAPPDATA 'VoiceAssistant\human-voice'
function Test-HumanVoice { (Test-Path -LiteralPath (Join-Path $script:humanHome 'kokoro-v1.0.onnx')) -and (Test-Path -LiteralPath (Join-Path $script:humanHome 'voices-v1.0.bin')) -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'voice-env\Lib\site-packages\kokoro_onnx')) }
# How fast it speaks: 0.8 to 1.5. The person changes it with "speak faster".
function Get-Pace { $p = Get-Setting 'pace' 1.1; if ($p -is [bool] -or -not ($p -as [double])) { return 1.1 }; [math]::Min(1.5, [math]::Max(0.8, [double]$p)) }
# The person's name in Hindi letters, when they gave it: how the human voice says it.
function Get-SaidNames { $n = [string](Get-Setting 'name' ''); $h = [string](Get-Setting 'hindiname' ''); if ($n -and $h -match '^[\u0900-\u097F ]+$') { @{ $n = $h } } else { @{} } }
function Get-HumanVoice { $v = [string](Get-Setting 'voice' ''); if ($v -in $VOICES) { $v } }
function Start-HumanVoice {
    if ($script:human -or $script:humanBroken -or -not (Get-HumanVoice)) { return }
    if (-not (Test-HumanVoice)) { $script:humanBroken = $true; Write-Log '   the human voice is not installed'; return }
    $i = New-Object Diagnostics.ProcessStartInfo (Join-Path $PSScriptRoot 'voice-env\Scripts\python.exe'), "-B `"$(Join-Path $PSScriptRoot 'human_voice.py')`" --home `"$($script:humanHome)`"$($script:humanMore)"
    $i.UseShellExecute = $false; $i.CreateNoWindow = $true
    $i.RedirectStandardInput = $true; $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true
    try {
        # Its lines are read in a thread of their own: ReadLineAsync waits for the next line, and with it all of Jupiter.
        if (-not ('Assistant.VoiceLines' -as [type])) {
            Add-Type @'
namespace Assistant {
    public class VoiceLines {
        public readonly System.Collections.Concurrent.ConcurrentQueue<string> Queue = new System.Collections.Concurrent.ConcurrentQueue<string>();
        public volatile bool Over;
        public VoiceLines(System.Diagnostics.Process p) {
            p.OutputDataReceived += (s, e) => { if (e.Data == null) Over = true; else Queue.Enqueue(e.Data); };
            p.ErrorDataReceived += (s, e) => { };
            p.BeginOutputReadLine(); p.BeginErrorReadLine();
        }
    }
}
'@
        }
        $p = [Diagnostics.Process]::Start($i)
        $script:human = @{ Process = $p; Lines = New-Object Assistant.VoiceLines $p; Ready = $false; Id = 0; Busy = $false; Text = ''; At = 0.0 }
    } catch { $script:humanBroken = $true; Write-Log "   the human voice did not start: $($_.Exception.Message)" }
}
function Stop-HumanVoice {
    if (-not $script:human) { return }
    $p = $script:human.Process; $script:human = $null
    try { $p.StandardInput.Close() } catch { }
    try { if (-not $p.WaitForExit(1500)) { $p.Kill() } } catch { }
}
function Send-HumanVoice($Order) {   # in ASCII: every other letter as \u....
    $script:human.Process.StandardInput.WriteLine([regex]::Replace(($Order | ConvertTo-Json -Compress), '[^\x20-\x7e]', { param($m) '\u{0:x4}' -f [int][char]$m.Value }))
    $script:human.Process.StandardInput.Flush()
}
# Reads what the human voice tells: ready, began, ended, failed. When it fails, the voice of Windows says the text instead.
function Step-HumanVoice {
    $why = ''
    if (-not ($h = $script:human)) { return }
    $line = ''
    while ($h.Lines.Queue.TryDequeue([ref]$line)) {
        $what, $id, $rest = $line -split ' ', 3
        if ($what -eq 'ready') { $h.Ready = $true }
        elseif ($what -eq 'failed') { $why = $rest; break }
        elseif ([int]$id -ne $h.Id) { continue }   # about an older text
        elseif ($what -eq 'began') { $h.Text = '' }
        elseif ($what -eq 'ended') { $h.Busy = $false }
    }
    if (-not $why -and $h.Lines.Over -and $h.Lines.Queue.IsEmpty) { $why = 'it ended' }
    if (-not $why -and $h.Busy -and $h.Text -and (Get-TalkTime) - $h.At -gt 15) { $why = 'no sound within 15 seconds' }
    if (-not $why) { return }
    $text = if ($h.Busy) { $h.Text }
    $script:humanBroken = $true; Write-Log "   the human voice failed, so the voice of Windows speaks: $why"
    Stop-HumanVoice
    if ($text) { Start-WindowsVoice $text }
}

function Test-Speaking { Step-HumanVoice; [bool](($script:human -and $script:human.Busy) -or ($script:speaker -and "$($script:speaker.State)" -eq 'Speaking')) }
function Start-Speaker([string]$Text) {
    $voice = Get-HumanVoice
    if ($voice) { Start-HumanVoice; Step-HumanVoice }
    if ($voice -and $script:human) {
        $h = $script:human
        $h.Id++; $h.Busy = $true; $h.Text = $Text; $h.At = Get-TalkTime
        try { Send-HumanVoice @{ say = $Text; voice = $voice; pace = (Get-Pace); names = (Get-SaidNames); id = $h.Id }; return } catch { $script:humanBroken = $true; Write-Log "   the human voice failed: $($_.Exception.Message)"; Stop-HumanVoice }
    }
    Start-WindowsVoice $Text
}
function Start-WindowsVoice([string]$Text) {
    if (-not $script:speaker) {
        Add-Type -AssemblyName System.Speech
        $script:speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
        try { $script:speaker.SelectVoice('Microsoft Zira Desktop') } catch { }
    }
    $script:speaker.SetOutputToDefaultAudioDevice()   # the headset may have been plugged in since the last time
    try { $script:speaker.Rate = [int][math]::Round(((Get-Pace) - 1.1) * 10) } catch { }
    [void]$script:speaker.SpeakAsync($Text)
}
function Stop-Speaking {
    if (Test-Speaking) {
        if ($script:human -and $script:human.Busy) { $script:human.Busy = $false; $script:human.Text = ''; try { Send-HumanVoice @{ stop = $true } } catch { } }
        if ($script:speaker) { try { $script:speaker.SpeakAsyncCancelAll() } catch { } }
    }
    Step-Speaking -Over
}
# Says it, unless the person turned the voice off. A new text takes the place of the old one.
$script:lastSaid = ''        # for "say that again"
function Invoke-Speech([string]$Text, [int]$Max = 220) {
    if ($script:AssistantDryRun) { return }
    $said = Get-SpokenText $Text $Max
    if (-not $said) { return }
    $script:lastSaid = $said
    if (-not (Get-Setting 'speak' $true)) { return }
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
