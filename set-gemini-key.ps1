# Stores your Gemini key for Freefall. You type or paste it; it is not shown and not printed.
#   powershell -ExecutionPolicy Bypass -File set-gemini-key.ps1            store or replace the key
#   powershell -ExecutionPolicy Bypass -File set-gemini-key.ps1 -Remove    delete it from this computer
[CmdletBinding(SupportsShouldProcess = $true)]
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = 'GEMINI_API_KEY'
$where = "your Windows user environment variables ($name)"

if ($Remove) {
    if ($PSCmdlet.ShouldProcess($where, 'Remove the key')) {
        [Environment]::SetEnvironmentVariable($name, $null, 'User')
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
        Write-Host "The key was removed from $where." -ForegroundColor Green
    }
    Write-Host 'To make the key useless everywhere, also delete it at https://aistudio.google.com/api-keys'
    return
}

Write-Host 'Get a key at https://aistudio.google.com/api-keys'
Write-Host 'Free keys: Google may use what is sent to improve its products, and people may read it.' -ForegroundColor Yellow
Write-Host 'Keys of a project with billing turned on: Google says it does not use it for that.' -ForegroundColor Yellow
if ([Environment]::GetEnvironmentVariable($name, 'User')) { Write-Host 'A key is already stored. A new one replaces it.' }

$secure = Read-Host 'Paste the key and press Enter (nothing is shown; empty = change nothing)' -AsSecureString
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer).Trim() }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }

if (-not $key) { Write-Host 'Nothing was changed.'; return }
if ($key -notmatch '^[\x21-\x7e]{20,}$') {
    Write-Host 'That does not look like a Gemini key (one long word without spaces), so nothing was stored.' -ForegroundColor Yellow
    return
}
if ($PSCmdlet.ShouldProcess($where, 'Store the key')) {
    [Environment]::SetEnvironmentVariable($name, $key, 'User')
    Write-Host "The key is stored in $where." -ForegroundColor Green
    Write-Host 'Windows keeps it there as plain text: programs you run under your account can read it.'
    Write-Host 'The voice assistant finds it right away. Other programs see it after they are restarted.'
    Write-Host 'To remove it: run this file again with -Remove.'
}
$key = $null
