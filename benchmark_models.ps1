param(
    [string[]]$Models = @('qwen3.5:9b', 'gemma4:12b'),
    [switch]$Quick
)
$StudioArgs = @('benchmark', 'models') + $Models
if ($Quick) { $StudioArgs += '--quick' }
& (Join-Path $PSScriptRoot 'shortforge.ps1') @StudioArgs
exit $LASTEXITCODE
