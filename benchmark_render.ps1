param(
    [int]$Frames = 30,
    [int]$Samples = 20,
    [ValidateSet('opengl', 'vulkan', 'metal')][string]$Backend
)
$StudioArgs = @('benchmark', 'render', '--frames', $Frames, '--samples', $Samples)
if ($Backend) { $StudioArgs += @('--backend', $Backend) }
& (Join-Path $PSScriptRoot 'shortforge.ps1') @StudioArgs
exit $LASTEXITCODE
