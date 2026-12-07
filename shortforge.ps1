param([Parameter(ValueFromRemainingArguments = $true)][string[]]$StudioArguments)

$ErrorActionPreference = 'Stop'
$StudioData = if ($env:SHORTFORGE_HOME) { $env:SHORTFORGE_HOME } else { Join-Path $env:LOCALAPPDATA 'ShortForge' }
$StudioPython = Join-Path $StudioData 'runtime/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $StudioPython)) { throw 'Run setup.ps1 first.' }
$env:PYTHONUTF8 = '1'
& $StudioPython (Join-Path $PSScriptRoot 'shortforge.py') @StudioArguments
exit $LASTEXITCODE
