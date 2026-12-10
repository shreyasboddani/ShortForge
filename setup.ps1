param([switch]$PullModels, [switch]$ReferenceTools, [string]$GodotPath, [string]$RhubarbPath)

$ErrorActionPreference = 'Stop'
$StudioData = if ($env:SHORTFORGE_HOME) { $env:SHORTFORGE_HOME } else { Join-Path $env:LOCALAPPDATA 'ShortForge' }
$StudioTools = Join-Path $StudioData 'tools'
$StudioPython = Join-Path $StudioData 'runtime/Scripts/python.exe'

if ($RhubarbPath) {
    $RhubarbPath = (Resolve-Path -LiteralPath $RhubarbPath).Path
    & $RhubarbPath --version
    if ($LASTEXITCODE -ne 0) { throw 'Select the official Rhubarb Lip Sync executable.' }
    [Environment]::SetEnvironmentVariable('SHORTFORGE_RHUBARB', $RhubarbPath, 'User')
    $env:SHORTFORGE_RHUBARB = $RhubarbPath
}

if ($GodotPath) {
    $GodotPath = (Resolve-Path -LiteralPath $GodotPath).Path
    $GodotVersion = & $GodotPath --version
    if ($LASTEXITCODE -ne 0 -or "$GodotVersion" -notmatch '^4\.') { throw 'Select the Godot 4 console executable.' }
    [Environment]::SetEnvironmentVariable('SHORTFORGE_GODOT', $GodotPath, 'User')
    $env:SHORTFORGE_GODOT = $GodotPath
}

function Download-StudioFile($Url, $Path, $Sha256) {
    if ((Test-Path -LiteralPath $Path -PathType Leaf) -and (Get-FileHash -LiteralPath $Path).Hash -eq $Sha256) { return }
    $Pending = "$Path.download"
    & curl.exe -fLsS --retry 2 $Url -o $Pending
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $Pending).Hash -ne $Sha256) {
        throw "Download or checksum failed for $([IO.Path]::GetFileName($Path))"
    }
    Move-Item -LiteralPath $Pending -Destination $Path -Force
}

New-Item -ItemType Directory -Force $StudioTools | Out-Null
if (-not (Test-Path -LiteralPath $StudioPython)) {
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        & uv venv --python 3.13 (Join-Path $StudioData runtime)
    } else {
        & py -3.13 -m venv (Join-Path $StudioData runtime)
    }
    if ($LASTEXITCODE -ne 0) { throw 'Creating the Python 3.13 environment failed.' }
}
if (Get-Command uv -ErrorAction SilentlyContinue) {
    & uv pip install --python $StudioPython -r (Join-Path $PSScriptRoot requirements.txt)
} else {
    & $StudioPython -m pip install -r (Join-Path $PSScriptRoot requirements.txt)
}
if ($LASTEXITCODE -ne 0) { throw 'Installing Python requirements failed.' }
$DesktopRequirements = Join-Path $PSScriptRoot 'requirements-desktop.txt'
$PublishingRequirements = Join-Path $PSScriptRoot 'requirements-publishing.txt'
$RequirementArgs = @('-r', $DesktopRequirements, '-r', $PublishingRequirements)
if (Get-Command uv -ErrorAction SilentlyContinue) {
    & uv pip install --python $StudioPython @RequirementArgs
} else {
    & $StudioPython -m pip install @RequirementArgs
}
if ($LASTEXITCODE -ne 0) { throw 'Installing desktop or publishing requirements failed.' }

if (-not ($env:SHORTFORGE_FFMPEG -and $env:SHORTFORGE_FFPROBE) -and
    -not ((Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command ffprobe -ErrorAction SilentlyContinue)) -and
    -not (Test-Path -LiteralPath (Join-Path $StudioTools 'ffmpeg-9.1-essentials_build/bin/ffprobe.exe'))) {
    $Zip = Join-Path $StudioTools ffmpeg.zip
    Download-StudioFile 'https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-9.1-essentials_build.zip' $Zip 'B9BBBB3ACECE000CBEEC994F856649354E52C773807841E78908374B24D658FD'
    & tar.exe -xf $Zip -C $StudioTools
    if ($LASTEXITCODE -ne 0) { throw 'Extracting FFmpeg failed.' }
}

$Voices = Join-Path $StudioData voices
New-Item -ItemType Directory -Force $Voices | Out-Null
$VoiceOrigin = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0'
Download-StudioFile "$VoiceOrigin/kokoro-v1.0.int8.onnx" (Join-Path $Voices 'kokoro-v1.0.int8.onnx') '6E742170D309016E5891A994E1CE1559C702A2CCD0075E67EF7157974F6406CB'
Download-StudioFile "$VoiceOrigin/voices-v1.0.bin" (Join-Path $Voices 'voices-v1.0.bin') 'BCA610B8308E8D99F32E6FE4197E7EC01679264EFED0CAC9140FE9C29F1FBF7D'

$env:PYTHONUTF8 = '1'
if (-not (Test-Path -LiteralPath (Join-Path $StudioData 'voice-alignment/model.bin'))) {
    & $StudioPython (Join-Path $PSScriptRoot 'scripts/install_alignment.py')
    if ($LASTEXITCODE -ne 0) { throw 'Installing the local alignment model failed.' }
}

if ($PullModels) {
    if (-not $env:SHORTFORGE_OLLAMA -and -not (Get-Command ollama -ErrorAction SilentlyContinue) -and
        -not (Test-Path -LiteralPath (Join-Path $StudioTools 'ollama-0.40.21/ollama.exe'))) {
        $Zip = Join-Path $StudioTools 'ollama-windows-amd64.zip'
        Download-StudioFile 'https://github.com/ollama/ollama/releases/download/v0.40.21/ollama-windows-amd64.zip' $Zip 'FA72024C5EFEA1161A595D09838E045F2A100FEB8AB0C01F4D5B3C9D92C64130'
        $Ollama = Join-Path $StudioTools ollama-0.40.21
        New-Item -ItemType Directory -Force $Ollama | Out-Null
        & tar.exe -xf $Zip -C $Ollama
        if ($LASTEXITCODE -ne 0) { throw 'Extracting Ollama failed.' }
    }
    $env:HF_HUB_DISABLE_TELEMETRY = '1'
    $StudioModel = & $StudioPython -c 'from story import DEFAULT_MODEL; print(DEFAULT_MODEL)'
    & $StudioPython (Join-Path $PSScriptRoot 'benchmark.py') pull $StudioModel
    if ($LASTEXITCODE -ne 0) { throw 'Installing the local writer model failed.' }
}
if ($ReferenceTools) {
    $Whisper = Join-Path $StudioTools whisper-1.8.3
    $Zip = Join-Path $StudioTools whisper-bin-x64.zip
    New-Item -ItemType Directory -Force $Whisper | Out-Null
    Download-StudioFile 'https://github.com/ggml-org/whisper.cpp/releases/download/v1.8.3/whisper-bin-x64.zip' $Zip 'D824B1E37599F882B396E73F1EE0BFD5D0529F700314C48311DCBD00B803321D'
    & tar.exe -xf $Zip -C $Whisper
    if ($LASTEXITCODE -ne 0) { throw 'Extracting whisper.cpp failed.' }
    Download-StudioFile 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.en.bin' (Join-Path $Whisper 'ggml-base.en.bin') 'A03779C86DF3323075F5E796CB2CE5029F00EC8869EEE3FDFB897AFE36C6D002'
}
if ($env:APPDATA) {
    $Programs = Join-Path $env:APPDATA 'Microsoft/Windows/Start Menu/Programs'
    if (Test-Path -LiteralPath $Programs) {
        $Shell = New-Object -ComObject WScript.Shell
        $Shortcut = $Shell.CreateShortcut((Join-Path $Programs 'ShortForge Studio.lnk'))
        $Shortcut.TargetPath = Join-Path $StudioData 'runtime/Scripts/pythonw.exe'
        $Shortcut.Arguments = '"' + (Join-Path $PSScriptRoot 'shortforge.py') + '" studio'
        $Shortcut.WorkingDirectory = $PSScriptRoot
        $Shortcut.Description = 'Launch ShortForge Studio'
        $Shortcut.Save()
    }
}
& $StudioPython (Join-Path $PSScriptRoot 'shortforge.py') doctor
