param([string]$GodotPath, [switch]$SkipVoice, [switch]$Vision, [switch]$SkipMotion, [string]$RhubarbPath, [switch]$SkipAsset)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Data = if ($env:SHORTFORGE_HOME) { $env:SHORTFORGE_HOME } else { Join-Path $env:LOCALAPPDATA 'ShortForge' }
$Py = Join-Path $Data 'runtime/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $Py)) { throw "ShortForge Python not found: $Py. Run setup.ps1 first." }
if (-not $GodotPath) { $GodotPath = $env:SHORTFORGE_GODOT }
if (-not $GodotPath) { $GodotPath = [Environment]::GetEnvironmentVariable('SHORTFORGE_GODOT','User') }
if (-not $GodotPath) {
    $cmd = Get-Command godot,godot4 -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { $GodotPath = $cmd.Source }
}
if (-not $GodotPath) {
    $locations = @((Join-Path $env:USERPROFILE 'Downloads'),(Join-Path $env:USERPROFILE 'Desktop'),(Join-Path $Data 'tools'),'C:\Tools')
    $candidates = foreach ($loc in $locations) {
        if (Test-Path -LiteralPath $loc) {
            Get-ChildItem -LiteralPath $loc -Filter '*godot*console.exe' -File -Recurse -Depth 3 -ErrorAction SilentlyContinue
        }
    }
    $candidate = $candidates | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($candidate) { $GodotPath = $candidate.FullName }
}
if (-not $GodotPath -or -not (Test-Path -LiteralPath $GodotPath -PathType Leaf)) {
    throw 'Godot 4 executable not found. Pass -GodotPath "C:\path\Godot_v4.x-stable_win64_console.exe".'
}
$GodotPath = (Resolve-Path -LiteralPath $GodotPath).Path
$env:SHORTFORGE_GODOT = $GodotPath
if ($RhubarbPath) {
    $env:SHORTFORGE_RHUBARB = (Resolve-Path -LiteralPath $RhubarbPath).Path
    $env:SHORTFORGE_LIP_SYNC = 'rhubarb'
}
$Logs = Join-Path $Data ('validation/godot-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Force $Logs | Out-Null
$Summary = Join-Path $Logs 'SUMMARY.txt'
function Note($Message) { $Message | Tee-Object -FilePath $Summary -Append }
function Gate($Name,$Exe,$Arguments) {
    Note "START $Name"
    $Log = Join-Path $Logs "$Name.log"
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $Exe @Arguments 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $Log
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previous }
    if ($code -ne 0) { Note "FAIL $Name (exit $code): $Log"; throw "Validation failed: $Name. Read $Log." }
    if (Select-String -Path $Log -Pattern 'SCRIPT ERROR|Parse Error|Shader compilation failed' -Quiet) {
        Note "FAIL $Name (Godot script/shader error): $Log"; throw "Validation failed: $Name. Read $Log."
    }
    Note "PASS $Name"
}
Push-Location $Root
$OldHome = $env:SHORTFORGE_HOME
$OldSchema = $env:SHORTFORGE_CLOUD_SCHEMA
try {
    Note "Repo: $Root"
    Note "Commit: $(git rev-parse HEAD)"
    Note "Godot: $GodotPath"
    Gate 'godot-version' $GodotPath @('--version')
    if (-not (Select-String -Path (Join-Path $Logs 'godot-version.log') -Pattern '^4\.' -Quiet)) { throw 'Expected Godot 4.x' }
    if ($RhubarbPath) { Gate 'rhubarb-version' $env:SHORTFORGE_RHUBARB @('--version') }
    Gate 'python-source-audit' $Py @('scripts/audit_sources.py')
    $env:SHORTFORGE_HOME = Join-Path $Logs 'isolated-test-home'
    New-Item -ItemType Directory -Force $env:SHORTFORGE_HOME | Out-Null
    $env:SHORTFORGE_CLOUD_SCHEMA = 'legacy'
    Gate 'unit-tests' $Py @('-m','unittest','discover','-s','tests')
    $env:SHORTFORGE_HOME = $Data
    Gate 'godot-parse' $GodotPath @('--headless','--path',(Join-Path $Root 'godot'),'--script','res://director.gd','--check-only')
    Gate 'porch-geometry' $Py @('render_spike.py','tests/fixtures/manifest-v2-porch.json','--timing','tests/fixtures/manifest-v2-porch-timing.json','--godot',$GodotPath)
    if (-not $SkipMotion) {
        Gate 'motion-geometry' $Py @('render_spike.py','tests/fixtures/manifest-v2-motion.json','--timing','tests/fixtures/manifest-v2-motion-timing.json','--godot',$GodotPath)
    }
    if (-not $SkipAsset) {
        Gate 'asset-geometry' $Py @('scripts/smoke_asset.py','--godot',$GodotPath)
    }
    if (-not $SkipVoice) {
        $VoiceArgs = @('render_spike.py','tests/fixtures/manifest-v2-porch.json','--voice','--godot',$GodotPath)
        if ($Vision) { $VoiceArgs += '--vision' }
        Gate 'real-voice' $Py $VoiceArgs
    }
    Note 'Automated checks passed. Manually inspect preview MP4s, sync report and geometry warnings before enabling production.'
} finally {
    $env:SHORTFORGE_HOME = $OldHome
    $env:SHORTFORGE_CLOUD_SCHEMA = $OldSchema
    Pop-Location
    Write-Host "Validation logs: $Logs"
}
