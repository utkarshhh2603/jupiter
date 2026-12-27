# Runs all tests, a few at a time. No microphone, and nothing is opened or sent.
#   powershell -ExecutionPolicy Bypass -File test-all.ps1
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$voice = Join-Path $PSScriptRoot 'voice-env\Scripts\python.exe'
$engine = Join-Path $PSScriptRoot 'engine\env\Scripts\python.exe'
$groups = @(
    @('test_together.ps1', 'test_assistant.ps1', 'test_engine.ps1', 'test_media.ps1', 'test_library.py'),
    @('test_apps.ps1', 'test_hearing.py', 'test_relay.py', 'test_grammar.py', 'test_people.py'),
    @('test_whole.ps1', 'test_log.ps1', 'test_brain.ps1'))
$bad = 0
foreach ($group in $groups) {
    $runs = foreach ($name in $group) {
        $out = [IO.Path]::GetTempFileName()
        $exe, $before = if ($name -like '*.ps1') { 'powershell', '-NoProfile -ExecutionPolicy Bypass -File' } elseif ($name -eq 'test_relay.py') { $engine, '-B' } else { $voice, '-B' }
        $p = Start-Process $exe "$before `"$(Join-Path $PSScriptRoot $name)`"" -WorkingDirectory $PSScriptRoot -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError "$out.err"
        [void]$p.Handle   # without this, Windows PowerShell 5.1 forgets the exit code
        [pscustomobject]@{ Name = $name; Process = $p; Out = $out }
    }
    foreach ($r in $runs) {
        $r.Process.WaitForExit()
        $ok = $r.Process.ExitCode -eq 0
        Write-Host ("{0,-20} {1}" -f $r.Name, $(if ($ok) { 'passed' } else { "FAILED (code $($r.Process.ExitCode))" })) -ForegroundColor $(if ($ok) { 'Green' } else { 'Red' })
        if (-not $ok) { $bad++; Get-Content $r.Out, "$($r.Out).err" -Encoding UTF8 | Select-Object -Last 25 }
        Remove-Item $r.Out, "$($r.Out).err" -ErrorAction SilentlyContinue
    }
}
if ($bad) { Write-Host "$bad failed." -ForegroundColor Red; exit 1 }
Write-Host 'All passed.' -ForegroundColor Green
