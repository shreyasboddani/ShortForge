param([switch]$SkipMotion,[switch]$SkipVoice,[switch]$SkipAsset,[switch]$Vision,[switch]$FullHD)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Data = if ($env:SHORTFORGE_HOME) { $env:SHORTFORGE_HOME } else { Join-Path $env:LOCALAPPDATA 'ShortForge' }
$Py = Join-Path $Data 'runtime/Scripts/python.exe'
if (-not (Test-Path $Py)) { throw "Existing runtime not found: $Py" }
$Logs = Join-Path $Data ('validation/renderers-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Force $Logs | Out-Null
$Preset = if ($FullHD) { 'balanced' } else { 'preview' }
function Gate($Name,$ArgsList) {
    $log = Join-Path $Logs "$Name.log"
    "START $Name" | Tee-Object -FilePath (Join-Path $Logs 'SUMMARY.txt') -Append
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { & $Py @ArgsList 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log; $code = $LASTEXITCODE }
    finally { $ErrorActionPreference = $prev }
    if ($code -ne 0) { "FAIL $Name : $log" | Tee-Object -FilePath (Join-Path $Logs 'SUMMARY.txt') -Append; throw "Failed $Name" }
    "PASS $Name" | Tee-Object -FilePath (Join-Path $Logs 'SUMMARY.txt') -Append
}
Push-Location $Root
$OldHome = $env:SHORTFORGE_HOME
$OldSchema = $env:SHORTFORGE_CLOUD_SCHEMA
try {
    Gate 'source-audit' @('scripts/audit_sources.py')
    $env:SHORTFORGE_HOME = Join-Path $Logs 'isolated-test-home'
    New-Item -ItemType Directory -Force $env:SHORTFORGE_HOME | Out-Null
    $env:SHORTFORGE_CLOUD_SCHEMA = 'legacy'
    Gate 'unit-tests' @('-m','unittest','discover','-s','tests')
    $env:SHORTFORGE_HOME = $Data
    Gate 'native-blender-stills' @('render_spike.py','tests/fixtures/manifest-v2-porch.json','--timing','tests/fixtures/manifest-v2-porch-timing.json','--stills','--require-framing','--preset',$Preset)
    if (-not $SkipMotion) { Gate 'native-blender-motion' @('render_spike.py','tests/fixtures/manifest-v2-motion.json','--timing','tests/fixtures/manifest-v2-motion-timing.json','--preset',$Preset) }
    if (-not $SkipAsset) { Gate 'asset-import' @('scripts/smoke_asset.py','--preset',$Preset) }
    if (-not $SkipVoice) {
        $v = @('render_spike.py','tests/fixtures/manifest-v2-porch.json','--voice','--preset',$Preset)
        if ($Vision) { $v += '--vision' }
        Gate 'narrated-blender' $v
    }
    Write-Host 'Blender gates completed. Inspect actual images and motion before production. Studio preview is a separate interactive gate.'
} finally { $env:SHORTFORGE_HOME = $OldHome; $env:SHORTFORGE_CLOUD_SCHEMA = $OldSchema; Pop-Location; Write-Host "Logs: $Logs" }
