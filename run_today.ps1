param(
    [ValidateSet(1, 3, 5, 10, 20)][int]$Count = 1,
    [ValidateSet('block_story', 'comedy')][string]$Mode = 'block_story',
    [ValidateSet('preview', 'fast', 'balanced', 'premium')][string]$Preset = 'balanced',
    [string]$Idea = '',
    [string]$ScriptFile,
    [string]$Model,
    [int]$Seconds = 115,
    [double]$MaxMinutes,
    [ValidateSet('cpu', 'amf')][string]$Encoder = 'cpu',
    [switch]$DryRun,
    [switch]$WriteOnly
)

$StudioArgs = @('run', '--count', $Count, '--mode', $Mode, '--preset', $Preset, '--seconds', $Seconds, '--encoder', $Encoder)
if ($Idea) { $StudioArgs += @('--idea', $Idea) }
if ($ScriptFile) { $StudioArgs += @('--script-file', $ScriptFile) }
if ($Model) { $StudioArgs += @('--model', $Model) }
if ($MaxMinutes -gt 0) { $StudioArgs += @('--max-minutes', "$MaxMinutes") }
if ($DryRun) { $StudioArgs += '--dry-run' }
if ($WriteOnly) { $StudioArgs += '--write-only' }
& (Join-Path $PSScriptRoot 'shortforge.ps1') @StudioArgs
exit $LASTEXITCODE
