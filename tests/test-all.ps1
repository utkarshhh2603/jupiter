# Runs all tests, a few at a time. No microphone, and nothing is opened or sent.
#   powershell -ExecutionPolicy Bypass -File tests\test-all.ps1
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$voice = Join-Path $PSScriptRoot '..\app\voice-env\Scripts\python.exe'
$engine = Join-Path $PSScriptRoot '..\app\engine\env\Scripts\python.exe'
$names = 'test_whole.ps1 -Front none', 'test_whole.ps1 -Front youtube', 'test_whole.ps1 -Front brave', 'test_whole.ps1 -Front spotify', 'test_together.ps1', 'test_whatsapp.ps1', 'test_message.py', 'test_apps.ps1', 'test_people.py', 'test_log.ps1', 'test_assistant.ps1', 'test_engine.ps1', 'test_hearing.py', 'test_library.py', 'test_media.ps1', 'test_relay.py',
    'test_grammar.py', 'test_brain.ps1', 'test_quick.ps1', 'test_helper.ps1', 'test_speak.ps1', 'test_learn.py', 'test_record.py', 'test_manner.py'   # the slow ones first
$bad = 0
$left = New-Object System.Collections.Queue (, [object[]]$names)
$runs = @()
while ($left.Count -or $runs) {
    while ($left.Count -and $runs.Count -lt 5) {   # five at a time
        $name = $left.Dequeue()
        $out = [IO.Path]::GetTempFileName()
        $file, $more = $name -split ' ', 2
        $exe, $before = if ($file -like '*.ps1') { 'powershell', '-NoProfile -ExecutionPolicy Bypass -File' } elseif ($name -eq 'test_relay.py') { $engine, '-B' } else { $voice, '-B' }
        $p = Start-Process $exe "$before `"$(Join-Path $PSScriptRoot $file)`" $more" -WorkingDirectory $PSScriptRoot -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError "$out.err"
        [void]$p.Handle   # without this, Windows PowerShell 5.1 forgets the exit code
        $runs += [pscustomobject]@{ Name = $name; Process = $p; Out = $out }
    }
    Start-Sleep -Milliseconds 200
    foreach ($r in @($runs | Where-Object { $_.Process.HasExited })) {
        $ok = $r.Process.ExitCode -eq 0
        Write-Host ("{0,-30} {1}" -f $r.Name, $(if ($ok) { 'passed' } else { "FAILED (code $($r.Process.ExitCode))" })) -ForegroundColor $(if ($ok) { 'Green' } else { 'Red' })
        if (-not $ok) { $bad++; Get-Content $r.Out, "$($r.Out).err" -Encoding UTF8 | Select-Object -Last 25 }
        Remove-Item $r.Out, "$($r.Out).err" -ErrorAction SilentlyContinue
        $runs = @($runs | Where-Object { $_ -ne $r })
    }
}
if ($bad) { Write-Host "$bad failed." -ForegroundColor Red; exit 1 }
Write-Host 'All passed.' -ForegroundColor Green
