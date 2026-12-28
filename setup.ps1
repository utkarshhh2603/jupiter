# Installs what Jupiter needs, into the folder app next to this file. Safe to run again: finished parts are skipped.
#   powershell -ExecutionPolicy Bypass -File setup.ps1
#   -NoGpu   leave out the large speech model (2.2 GB, needs an NVIDIA card); the smaller one is used
#   -NoAI    leave out the engine: everything works except the bigger tasks for the AI
#   -NoVoice leave out the human voices (350 MB); Jupiter then speaks with a voice of Windows
param([switch]$NoGpu, [switch]$NoAI, [switch]$NoVoice)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # a progress bar makes downloads very slow in PowerShell 5.1
$app = Join-Path $PSScriptRoot 'app'
Set-Location -LiteralPath $app

# The engine: the version of https://github.com/walidboulanouar/freefall that Jupiter was tested with.
$engine = 'a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a'
$voiceModel = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx'
$voiceModelSum = '53cab20ba8f2eb2f6e2d89ecc18e88ef3222169b61b4419cbc13666744a4574b'
$humanVoice = @{ 'kokoro-v1.0.onnx' = 'beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a'; 'voices-v1.0.bin' = 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d' }
$speechModel = @('mobiuslabsgmbh/faster-whisper-large-v3-turbo', '0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf')

function Say([string]$text) { Write-Host "`n$text" -ForegroundColor Cyan }
function Need([string]$name, [string]$where) { if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "$name is missing. Install it from $where, open a new PowerShell window and run this again." } }
function Run([string]$exe, [string[]]$arguments) { & $exe @arguments; if ($LASTEXITCODE) { throw "$exe $($arguments[0..2] -join ' ') ended with code $LASTEXITCODE" } }

Need 'py' 'https://www.python.org/downloads/release/python-31210/ (Python 3.12, with the launcher)'
if (-not $NoAI) { Need 'git' 'https://git-scm.com/download/win'; Need 'cargo' 'https://rustup.rs' }

Say '1. Python packages'
$python = Join-Path $app 'voice-env\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { Run 'py' @('-3.12', '-m', 'venv', 'voice-env') }
Run $python @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '-r', 'requirements.txt')

Say '2. The model that knows your voice (27 MB)'
$file = Join-Path $app 'speaker\campplus.onnx'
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

if ($NoAI) { Say '4. The engine for bigger tasks is left out.' } else {
    Say '4. The engine, which does the clicking in bigger tasks (building it takes a few minutes)'
    $source = 'engine\src\freefall\cli.py'; $program = 'engine\runtime\engine.exe'
    if (-not (Test-Path 'engine\env\Scripts\python.exe')) { Run 'py' @('-3.12', '-m', 'venv', 'engine\env') }
    Run 'engine\env\Scripts\python.exe' @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '-r', 'engine\requirements.txt')
    if (-not (Test-Path $source) -or -not (Test-Path $program)) {
        if (-not (Test-Path 'engine\download\.git')) { Run 'git' @('clone', '--quiet', '--no-checkout', 'https://github.com/walidboulanouar/freefall.git', 'engine\download') }
        Run 'git' @('-C', 'engine\download', 'checkout', '--quiet', $engine)
        if (-not (Test-Path $source)) {
            [void](New-Item -ItemType Directory -Force 'engine\src')
            Copy-Item 'engine\download\src\freefall' 'engine\src' -Recurse -Force
        }
        if (-not (Test-Path $program)) {
            Push-Location 'engine\download\clients'
            try { Run 'cargo' @('build', '--release', '--locked', '--target-dir', 'target', '-p', 'freefall-windows') } finally { Pop-Location }
            Copy-Item 'engine\download\clients\target\release\freefall-windows.exe' $program
        }
        Write-Host 'The folder app\engine\download is not needed any more. You can delete it.'
    }
}

if ($NoVoice) { Say '5. The human voices are left out.' } else {
    Say '5. The human voices (350 MB), in your own app data folder'
    $folder = Join-Path $env:LOCALAPPDATA 'VoiceAssistant\human-voice'
    [void](New-Item -ItemType Directory -Force $folder)
    [Net.ServicePointManager]::SecurityProtocol = 'Tls12'
    foreach ($name in $humanVoice.Keys) {
        $file = Join-Path $folder $name
        if (Test-Path -LiteralPath $file) { continue }
        Invoke-WebRequest "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/$name" -OutFile "$file.new" -UseBasicParsing
        if ((Get-FileHash -LiteralPath "$file.new" -Algorithm SHA256).Hash -ne $humanVoice[$name]) { Remove-Item -LiteralPath "$file.new"; throw "The downloaded $name is not the expected file. It was deleted." }
        Move-Item -LiteralPath "$file.new" $file
    }
}

Say 'Done.'
if (-not $NoAI) { Write-Host 'Bigger tasks need a Gemini key: powershell -ExecutionPolicy Bypass -File app\set-gemini-key.ps1' }
Write-Host 'Start Jupiter with a double-click on "Start Jupiter.cmd".'
