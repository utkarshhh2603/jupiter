# Installs what Jupiter needs, into this folder only. Safe to run again: finished parts are skipped.
#   powershell -ExecutionPolicy Bypass -File setup.ps1
#   -NoGpu   leave out the large speech model (2.2 GB, needs an NVIDIA card); the smaller one is used
#   -NoAI    leave out Freefall: everything works except the bigger tasks for the AI
param([switch]$NoGpu, [switch]$NoAI)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # a progress bar makes downloads very slow in PowerShell 5.1
Set-Location -LiteralPath $PSScriptRoot

# The version of https://github.com/walidboulanouar/freefall that Jupiter was tested with.
$freefall = 'a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a'
$voiceModel = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx'
$voiceModelSum = '53cab20ba8f2eb2f6e2d89ecc18e88ef3222169b61b4419cbc13666744a4574b'
$speechModel = @('mobiuslabsgmbh/faster-whisper-large-v3-turbo', '0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf')

function Say([string]$text) { Write-Host "`n$text" -ForegroundColor Cyan }
function Need([string]$name, [string]$where) { if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "$name is missing. Install it from $where, open a new PowerShell window and run this again." } }
function Run([string]$exe, [string[]]$arguments) { & $exe @arguments; if ($LASTEXITCODE) { throw "$exe $($arguments[0..2] -join ' ') ended with code $LASTEXITCODE" } }

Need 'py' 'https://www.python.org/downloads/release/python-31210/ (Python 3.12, with the launcher)'
if (-not $NoAI) { Need 'git' 'https://git-scm.com/download/win'; Need 'cargo' 'https://rustup.rs' }

Say '1. Python packages'
$python = Join-Path $PSScriptRoot 'voice-env\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { Run 'py' @('-3.12', '-m', 'venv', 'voice-env') }
Run $python @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '-r', 'requirements.txt')

Say '2. The model that knows your voice (27 MB)'
$file = Join-Path $PSScriptRoot 'speaker\campplus.onnx'
if (-not (Test-Path -LiteralPath $file)) {
    [Net.ServicePointManager]::SecurityProtocol = 'Tls12'
    Invoke-WebRequest $voiceModel -OutFile "$file.new" -UseBasicParsing
    if ((Get-FileHash -LiteralPath "$file.new" -Algorithm SHA256).Hash -ne $voiceModelSum) { Remove-Item -LiteralPath "$file.new"; throw 'The downloaded voice model is not the expected file. Nothing was installed from it.' }
    Move-Item -LiteralPath "$file.new" $file
}

if ($NoGpu -or -not (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) {
    Say '3. No NVIDIA card is used. The smaller speech model (about 500 MB) is downloaded at the first start.'
} else {
    Say '3. The large speech model and NVIDIA''s library (2.2 GB, this takes a while)'
    if (-not (Test-Path 'gpu\libs\nvidia')) { Run $python @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '--no-deps', '--target', 'gpu\libs', 'nvidia-cublas-cu12==12.9.2.10') }
    if (-not (Test-Path 'gpu\large-v3-turbo\model.bin')) {
        Run $python @('-c', "import sys, huggingface_hub as h; h.snapshot_download(sys.argv[1], revision=sys.argv[2], local_dir='gpu/large-v3-turbo', allow_patterns=['*.json', 'model.bin', 'vocabulary.*'])", $speechModel[0], $speechModel[1])
    }
}

if ($NoAI) { Say '4. Freefall is left out.' } else {
    Say '4. Freefall, which does the clicking in bigger tasks (building it takes a few minutes)'
    if (-not (Test-Path 'freefall\.git')) { Run 'git' @('clone', '--quiet', '--no-checkout', 'https://github.com/walidboulanouar/freefall.git', 'freefall') }
    Run 'git' @('-C', 'freefall', 'checkout', '--quiet', $freefall)
    if (-not (Test-Path 'freefall\.venv\Scripts\python.exe')) { Run 'py' @('-3.12', '-m', 'venv', 'freefall\.venv') }
    Run 'freefall\.venv\Scripts\python.exe' @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '.\freefall')
    if (-not (Test-Path 'freefall-runtime\freefall-windows.exe')) {
        Push-Location 'freefall\clients'
        try { Run 'cargo' @('build', '--release', '--locked', '-p', 'freefall-windows') } finally { Pop-Location }
        Copy-Item 'freefall\clients\target\release\freefall-windows.exe' 'freefall-runtime\'
    }
}

Say 'Done.'
if (-not $NoAI) { Write-Host 'Bigger tasks need a Gemini key: powershell -ExecutionPolicy Bypass -File set-gemini-key.ps1' }
Write-Host 'Start Jupiter with a double-click on "Start voice assistant.cmd".'
